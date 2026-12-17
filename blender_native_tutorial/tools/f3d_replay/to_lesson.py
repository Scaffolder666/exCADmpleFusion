"""Plan B (user decision 2026-12-17): the website's Blender replay of a Fusion
timeline, written as a lesson the Blender player plays.

Run inside Blender:
    blender -b --factory-startup --python to_lesson.py -- extract.json out_dir [mm_per_unit]

While replay.py executes the timeline, every body also keeps its RECIPE: the
sketch outlines it was built from and how (extrude along a vector, spin round
an axis, add or cut), in its final place. Fusion's moves, copies, mirrors and
combines change the recipe the way they change the body, so they do not
appear in the lesson. Each final body becomes one object of a project lesson,
built with the player's own Edit Mode operations:

    one vertex (Merge / Add Plane + Merge) -> Extrude (E) + Move along each
    straight edge, Spin round each arc -> Remove Doubles -> Make Face (F)
    -> Extrude + Move (extrude) or Spin (revolve)
    -> Select Linked + Boolean Union / Difference with what is there.

Approximations, reported per body in out_dir/lesson_report.json:
  * a profile's inner loops (holes) are cut after its outer loop is added;
  * a combine whose tool body itself had cuts uses only the tool's added
    pieces;
  * fillets/chamfers and steps the replay could not translate are not in
    the recipe (they are listed; the website's detail fallback covers them).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as R  # noqa: E402
from replay import JOIN, CUT, INTERSECT, NEW_BODY, NEW_COMPONENT, Unsupported  # noqa: E402

FORMAT = "excadmple.native-ops.v1"
SEGMENTS = 32    # straight pieces per full turn of an arc or circle
EPS = 0.001     # Blender units a Boolean operand reaches past its end faces


# ---------------------------------------------------------------- recipes
def ordered_curves(loop):
    """The loop's curves end to end, each as (type, points) in walking order."""
    curves = [(c["type"], [Vector(p) for p in c["points"]]) for c in loop["curves"] if len(c["points"]) >= 2]
    if not curves:
        return []
    out = [curves[0]]
    rest = curves[1:]
    if rest:
        # Orient the first curve so that its end meets one of the others.
        t, pts = out[0]
        d_end = min(min((pts[-1] - c[1][0]).length, (pts[-1] - c[1][-1]).length) for c in rest)
        d_start = min(min((pts[0] - c[1][0]).length, (pts[0] - c[1][-1]).length) for c in rest)
        if d_start < d_end:
            out[0] = (t, pts[::-1])
    while rest:
        tail = out[-1][1][-1]
        best, flip, dist = 0, False, float("inf")
        for k, (t, c) in enumerate(rest):
            for f, end in ((False, c[0]), (True, c[-1])):
                d = (end - tail).length
                if d < dist:
                    best, flip, dist = k, f, d
        t, c = rest.pop(best)
        out.append((t, c[::-1] if flip else c))
    return out


def shape_loops(profile):
    loops = []
    for lp in profile["loops"]:
        cs = ordered_curves(lp)
        if cs:
            loops.append({"outer": bool(lp.get("outer", True)), "curves": cs})
    loops.sort(key=lambda l: not l["outer"])
    return loops


def xf_shape(shape, m, mirror=False):
    r3 = m.to_3x3()
    s = dict(shape)
    s["loops"] = [{"outer": l["outer"], "curves": [(t, [m @ p for p in pts]) for t, pts in l["curves"]]}
                  for l in shape["loops"]]
    if shape["kind"] == "extrude":
        s["vec"] = r3 @ shape["vec"]
    else:
        s["origin"] = m @ shape["origin"]
        s["axis"] = r3 @ shape["axis"]
        if mirror:
            s["angle"] = -shape["angle"]
    return s


def xf_entries(entries, m, mirror=False):
    return [dict(e, shape=xf_shape(e["shape"], m, mirror)) for e in entries]


class Recorder(R.Replay):
    """replay.Replay that also keeps each body's recipe."""

    def __init__(self, extract):
        super().__init__(extract)
        self.rec = {}          # body name -> [{"op": "add"|"cut", "shape": {...}}]
        self.missing = {}      # body name -> [what the recipe leaves out]
        self.tool_rec = {}     # feature index -> (shapes, operation), for feature patterns
        self.pending = None    # shapes of the tool being applied

    def miss(self, name, text):
        self.missing.setdefault(name, []).append(text)

    # -- tools
    def ExtrudeFeature(self, f):
        shapes = []
        for prof, frame in self.feature_profiles(f):
            z0, z1, _ = self.extent_heights(f, frame)
            n = Vector(frame["normal"]).normalized()
            base = xf_shape({"kind": "extrude", "loops": shape_loops(prof), "vec": Vector()},
                            Matrix.Translation(n * z0))
            base["vec"] = n * (z1 - z0)
            shapes.append(base)
        self.pending = shapes
        g = f.get("geometry") or {}
        self.tool_rec[f["index"]] = (shapes, g.get("operation", NEW_BODY))
        try:
            return super().ExtrudeFeature(f)
        finally:
            self.pending = None

    def RevolveFeature(self, f):
        g = f.get("geometry") or {}
        # Same axis resolution as replay.RevolveFeature.
        ax = g.get("axis") or {}
        if ax.get("start") and ax.get("end"):
            origin, axis = Vector(ax["start"]), Vector(ax["end"]) - Vector(ax["start"])
            if ax.get("type", "").startswith("Sketch") and not ax.get("world"):
                ref = (f["inputs"].get("groups", {}).get("axis") or [{}])[0]
                frame = self.sketch_frames.get(ref.get("sketch_index"))
                if frame:
                    mw = R.frame_matrix(frame)
                    end = mw @ (origin + axis)
                    origin = mw @ origin
                    axis = end - origin
        else:
            origin, axis = Vector(ax.get("origin") or (0, 0, 0)), Vector(ax.get("direction") or (0, 0, 1))
        angle = (g.get("extent") or {}).get("angle_rad")
        if angle is None:
            angle = 2 * math.pi
        shapes = [{"kind": "revolve", "loops": shape_loops(p), "origin": origin, "axis": axis.normalized(),
                   "angle": angle} for p, _ in self.feature_profiles(f)]
        self.pending = shapes
        self.tool_rec[f["index"]] = (shapes, g.get("operation", NEW_BODY))
        try:
            return super().RevolveFeature(f)
        finally:
            self.pending = None

    def apply_operation(self, f, tool, operation):
        before = dict((n, o) for n, o in self.bodies.items())
        shapes = self.pending or []
        entries = [{"op": "add", "shape": s} for s in shapes]
        g = f.get("geometry") or {}
        result = super().apply_operation(f, tool, operation)
        if operation in (NEW_BODY, NEW_COMPONENT) or result.startswith("join touching no body"):
            name = [n for n in self.bodies if n not in before][0]
            self.rec[name] = list(entries)
            return result
        if operation == JOIN:
            primary = result.split("join into ")[1].split(" ")[0]
            merged = [n for n in before if n not in self.bodies]
            for m in merged:
                self.rec.setdefault(primary, []).extend(self.rec.pop(m, []))
                self.missing.setdefault(primary, []).extend(self.missing.pop(m, []))
            self.rec.setdefault(primary, []).extend(entries)
            return result
        targets = result.split(" into ")[1].split(", ")
        op = "cut" if operation == CUT else "intersect"
        for t in targets:
            if op == "intersect":
                self.miss(t, "intersect with a feature tool")
                continue
            self.rec.setdefault(t, []).extend({"op": "cut", "shape": s} for s in shapes)
        return result

    # -- body operations
    def MoveFeature(self, f):
        names = self.body_inputs(f)
        result = super().MoveFeature(f)
        m = R.fusion_matrix(f["geometry"]["transform"])
        for n in names:
            self.rec[n] = xf_entries(self.rec.get(n, []), m)
        return result

    def _copies(self, f, method, m=None, mirror=False, sources=None):
        before = list(self.bodies)
        result = method(f)
        made = [n for n in self.bodies if n not in before]
        for src, new in zip(sources, made):
            e = self.rec.get(src, [])
            self.rec[new] = xf_entries(e, m, mirror) if m is not None else [dict(x) for x in e]
            self.missing[new] = list(self.missing.get(src, []))
        return result

    def MirrorFeature(self, f):
        pl = (f.get("geometry") or {}).get("mirror_plane") or {}
        if not (pl.get("origin") and pl.get("normal")):
            return super().MirrorFeature(f)
        o, n = Vector(pl["origin"]), Vector(pl["normal"]).normalized()
        refl = Matrix.Identity(4)
        r3 = Matrix.Identity(3) - 2 * Matrix([[n[i] * n[j] for j in range(3)] for i in range(3)])
        for i in range(3):
            for j in range(3):
                refl[i][j] = r3[i][j]
        refl = Matrix.Translation(o) @ refl @ Matrix.Translation(-o)
        return self._copies(f, super().MirrorFeature, refl, True, self.body_inputs(f))

    def CopyPasteBody(self, f):
        src = [n for n in (f.get("geometry") or {}).get("source_bodies", []) if n in self.bodies]
        return self._copies(f, super().CopyPasteBody, None, False, src)

    def CombineFeature(self, f):
        g = f.get("geometry") or {}
        before = set(self.bodies)
        snapshot = {n: list(e) for n, e in self.rec.items()}
        result = super().CombineFeature(f)
        # "combine <target> <op> <tool, tool>"
        words = result.split(" ", 3)
        t, opname, tools = words[1], words[2], words[3].split(", ")
        for n in tools:
            pieces = snapshot.get(n, [])
            if opname == "join":
                self.rec.setdefault(t, []).extend(pieces)
            elif opname == "cut":
                adds = [e for e in pieces if e["op"] == "add"]
                if len(adds) != len(pieces):
                    self.miss(t, "cut by a tool body that had its own cuts")
                self.rec.setdefault(t, []).extend(dict(e, op="cut") for e in adds)
            else:
                self.miss(t, "intersect with body %s" % n)
            self.missing.setdefault(t, []).extend(self.missing.get(n, []))
            if n not in self.bodies:
                self.rec.pop(n, None)
        return result

    def edge_round(self, f, chamfer):
        result = super().edge_round(f, chamfer)
        for fc in (f.get("geometry") or {}).get("faces") or []:
            if fc.get("body") in self.bodies:
                self.miss(fc["body"], "%s %s" % ("chamfer" if chamfer else "fillet", f.get("name", "")))
                break
        return result

    def replicate(self, f, transforms):
        g = f.get("geometry") or {}
        ents = g.get("input_entities") or []
        if ents and all(e["type"] == "BRepBody" for e in ents):
            before = list(self.bodies)
            result = super().replicate(f, transforms)
            made = [n for n in self.bodies if n not in before]
            k = 0
            for e in ents:
                for m in transforms:
                    self.rec[made[k]] = xf_entries(self.rec.get(e["body"], []), m)
                    k += 1
            return result
        # Feature pattern: each copy of the tool goes through apply_operation.
        self._pattern = [(self.tool_rec.get(e.get("timeline_index")), m) for e in ents for m in transforms]
        orig = self.apply_operation

        def apply_copy(f_, tool, op):
            src, m = self._pattern.pop(0)
            self.pending = [xf_shape(s, m) for s in (src[0] if src else [])]
            try:
                return orig(f_, tool, op)
            finally:
                self.pending = None
        self.apply_operation = apply_copy
        try:
            return super().replicate(f, transforms)
        finally:
            del self.apply_operation


# ---------------------------------------------------------------- lesson
def three_point_center(a, m, b):
    """Centre of the circle through a, m, b."""
    ab, am = b - a, m - a
    n = ab.cross(am)
    if n.length < 1e-12:
        return None, None
    c = a + (am.length_squared * n.cross(ab) + ab.length_squared * am.cross(n)) / (2 * n.length_squared)
    return c, n.normalized()


class Writer:
    def __init__(self, mm_per_unit):
        self.s = 1.0 / mm_per_unit
        self.steps = []
        self.obj = None
        self.part = ""
        self.group = ""

    def P(self, v):
        return [round(float(c) * self.s, 5) + 0.0 for c in v]

    def add(self, op, args, title, select="keep", **extra):
        st = {"id": "%s:s%d" % (self.obj, len(self.steps) + 1), "operator": op, "args": args,
              "select": select, "mode": "EDIT_MESH", "object": self.obj, "part": self.part,
              "title": title, "group": self.group}
        st.update(extra)
        self.steps.append(st)

    def loop(self, loop, fresh, normal, fill=True):
        """Draw one closed outline; returns True when it is already a face."""
        cs = loop["curves"]
        p0 = cs[0][1][0]
        if not fresh and len(cs) == 1 and cs[0][0] == "Circle3D":
            # A round outline: Add > Circle at its centre, turned into its plane.
            pts = cs[0][1]
            c, n = three_point_center(pts[0], pts[len(pts) // 3], pts[2 * len(pts) // 3])
            if c is not None:
                n = normal if normal is not None else n
                rot = Vector((0, 0, 1)).rotation_difference(n).to_euler()
                self.add("mesh.primitive_circle_add",
                         {"vertices": SEGMENTS, "radius": round((pts[0] - c).length * self.s, 5),
                          "location": self.P(c), "rotation": [round(x, 6) + 0.0 for x in rot],
                          "fill_type": "NGON" if fill else "NOTHING"},
                         "Add a circle (radius %.1f mm)" % (pts[0] - c).length)
                return fill
        if fresh:
            self.add("mesh.merge", {"type": "CENTER"}, "Merge the plane to one vertex", "all_verts")
            self.add("transform.translate", {"value": self.P(p0)}, "Move it to the first corner")
        else:
            self.add("mesh.primitive_plane_add", {"size": 0.02, "location": self.P(p0)},
                     "Add a small plane at the first corner")
            self.add("mesh.merge", {"type": "CENTER"}, "Merge it to one vertex")
        here = p0
        for t, pts in cs:
            a, b = pts[0], pts[-1]
            if t == "Line3D" or len(pts) < 3:
                v = b - here
                if v.length * self.s < 1e-5:
                    continue
                self.add("mesh.extrude_vertices_move", {}, "Extrude the vertex")
                self.add("transform.translate", {"value": self.P(v)}, "Along the edge")
                here = b
                continue
            closed = t == "Circle3D" or (a - b).length < 1e-3
            if closed:      # a full circle
                c, n = three_point_center(pts[0], pts[len(pts) // 3], pts[2 * len(pts) // 3])
                sweep = 2 * math.pi
            else:
                c, n = three_point_center(a, pts[len(pts) // 2], b)
                if c is None:
                    continue
                n = normal if normal is not None else n
                u = (a - c).normalized()
                w = n.cross(u)

                def ang(p):
                    d = p - c
                    t_ = math.atan2(d.dot(w), d.dot(u))
                    return t_ if t_ >= 0 else t_ + 2 * math.pi
                tm, tb = ang(pts[len(pts) // 2]), ang(b)
                sweep = tb if tm < tb else tb - 2 * math.pi
            if c is None:
                continue
            if closed:
                n = normal if normal is not None else n
                b = a
            r = (a - c).length
            steps = max(4, int(math.ceil(abs(sweep) / (2 * math.pi) * SEGMENTS)))
            # Blender's Spin turns clockwise about the axis for a positive angle (measured).
            self.add("mesh.spin", {"angle": round(-sweep, 6), "axis": [round(x, 6) + 0.0 for x in n],
                                   "center": self.P(c), "steps": steps, "dupli": False},
                     "Spin the vertex round the arc (radius %.1f mm)" % r)
            here = b
        self.add("mesh.remove_doubles", {"threshold": 0.0001}, "Join the last vertex to the first", "linked")
        return False

    def shape(self, shape, op, fresh):
        """One shape into the current object; returns False when nothing was built."""
        loops = shape["loops"]
        if not loops:
            return fresh
        built = not fresh
        for k, lp in enumerate(loops):
            this_op = op if lp["outer"] or k == 0 else ("cut" if op == "add" else "add")
            if not built and this_op == "cut":
                continue
            normal = shape["vec"].normalized() if shape["kind"] == "extrude" else None
            if shape["kind"] == "revolve":
                normal = None
            vec = shape.get("vec")
            if built and shape["kind"] == "extrude":
                # A Boolean of two solids whose faces lie in one plane is
                # unreliable (EXACT solver), so a joined or cut piece reaches
                # EPS past both of its end faces (0.02 mm at 20 mm per unit).
                # Cuts reach twice as far as joins, so a cut never ends in
                # the plane a joined piece was extended to.
                ext = normal * ((EPS if this_op == "add" else 2 * EPS) / self.s)
                lp = {"outer": lp["outer"], "curves": [(t, [p - ext for p in pts]) for t, pts in lp["curves"]]}
                vec = vec + 2 * ext
            full = shape["kind"] == "revolve" and abs(abs(shape["angle"]) - 2 * math.pi) < 1e-6
            face = self.loop(lp, not built, normal, fill=not full)
            if shape["kind"] == "extrude":
                if not face:
                    self.add("mesh.edge_face_add", {}, "Close the outline into a face (F)", "linked")
                self.add("mesh.extrude_region", {}, "Extrude the face (E)", "keep")
                self.add("transform.translate", {"value": self.P(vec)},
                         "Pull it %.1f mm" % shape["vec"].length)
            else:
                ang = shape["angle"]
                full = abs(abs(ang) - 2 * math.pi) < 1e-6
                if not full and not face:
                    self.add("mesh.edge_face_add", {}, "Close the outline into a face (F)", "linked")
                self.add("mesh.spin", {"angle": round(-ang, 6), "axis": [round(x, 6) + 0.0 for x in shape["axis"]],
                                       "center": self.P(shape["origin"]),
                                       "steps": max(8, int(math.ceil(abs(ang) / (2 * math.pi) * 48))), "dupli": False},
                         "Spin the section round the axis", "linked")
                self.add("mesh.remove_doubles", {"threshold": 0.0001}, "Merge the seam", "linked")
            self.add("mesh.normals_make_consistent", {"inside": False}, "Make every face point outward", "linked")
            if built:
                self.add("mesh.intersect_boolean", {"operation": "UNION" if this_op == "add" else "DIFFERENCE",
                                                    "solver": "EXACT"},
                         "Join it to the part (Boolean Union)" if this_op == "add" else "Cut it away (Boolean Difference)",
                         "linked")
            built = True
        return False


def write_lesson(rp, extract, mm_per_unit, title, replay_status=None):
    W = Writer(mm_per_unit)
    report = []
    finals = [b["body"] for b in extract.get("final_bodies") or []]
    first = True
    for k, name in enumerate(finals):
        entries = rp.rec.get(name)
        item = {"body": name, "pieces": len(entries or []), "left_out": rp.missing.get(name, [])}
        report.append(item)
        if not entries or name not in rp.bodies:
            item["status"] = "no recipe"
            continue
        if replay_status and replay_status.get(name) != "match":
            # Only bodies the Blender replay rebuilt as Fusion has them are
            # taught; the others are left for the website's given detail.
            item["status"] = "replay %s" % replay_status.get(name)
            continue
        W.obj, W.part, W.group = "b%d" % (k + 1), name, name
        if not first:
            st = {"id": "%s:add" % W.obj, "operator": "object.part_add",
                  "args": {"kind": "plane", "size": 2.0, "location": [0.0, 0.0, 0.0]},
                  "select": "none", "mode": "OBJECT", "object": W.obj, "part": name,
                  "title": "Add the next part: %s" % name, "group": name}
            W.steps.append(st)
        fresh = True
        for e in entries:
            if e["op"] == "intersect":
                continue
            fresh = W.shape(e["shape"], e["op"], fresh)
        first = False
        item["status"] = "written"
    lesson = {"format": FORMAT, "title": title, "base": {"kind": "plane"}, "unit": "Blender units",
              "source_scale": {"mm_per_unit": float(mm_per_unit)}, "steps": W.steps,
              "overview": "Rebuild %s from its Fusion timeline, part by part, with Blender's own tools." % title,
              "method": "fusion-replay-recipe",
              "project": {"name": title, "parts": len([r for r in report if r.get("status") == "written"]),
                          "generator": "fusion-replay"}}
    return lesson, report


def auto_scale(extract):
    """Millimetres per Blender unit: a round number that makes the model about
    a dozen units across (a comfortable size in the default viewport)."""
    vs = [v for m in (extract.get("meshes") or {}).values() for v in m.get("vertices", [])]
    if not vs:
        return 10.0
    diag = math.sqrt(sum((max(v[i] for v in vs) - min(v[i] for v in vs)) ** 2 for i in range(3)))
    return min((1, 2, 5, 10, 20, 50, 100, 200, 500, 1000), key=lambda k: abs(math.log(k / max(diag / 12, 1e-6))))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    src, out_dir = argv[0], argv[1]
    os.makedirs(out_dir, exist_ok=True)
    extract = json.load(open(src))
    mm = float(argv[2]) if len(argv) > 2 else auto_scale(extract)
    R.clear_scene()
    rp = Recorder(extract)
    steps = rp.run()
    title = os.path.splitext(os.path.basename((extract.get("source") or {}).get("file") or "Fusion model"))[0]
    final, _ = R.compare_final(extract, rp.bodies)
    lesson, report = write_lesson(rp, extract, mm, title, {r["body"]: r["status"] for r in final})
    unsupported = [{"index": s["index"], "kind": s["kind"], "detail": s["detail"]} for s in steps
                   if s["status"] in ("unsupported", "error")]
    json.dump(lesson, open(os.path.join(out_dir, "lesson.json"), "w"), indent=1)
    json.dump({"bodies": report, "replay_not_translated": unsupported, "steps": len(lesson["steps"])},
              open(os.path.join(out_dir, "lesson_report.json"), "w"), indent=1)
    print("LESSON", len(lesson["steps"]), "steps;", json.dumps(report))


if __name__ == "__main__":
    main()
