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

try:        # the repository's rule text (P1 R1); the service image carries a copy
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src",
                                    "native_tutorial", "tutorial", "generation"))
    import computed_lesson as CL  # noqa: E402
except ImportError:  # pragma: no cover
    CL = None

FORMAT = "excadmple.native-ops.v1"
MAX_BEVEL_EDGES = 64    # a Bevel whose edges the learner picks one by one
SEGMENTS = 32    # straight pieces per full turn of an arc or circle
SMALL_SEGMENTS, SMALL_RADIUS = 12, 5.0   # a round hole under 5 mm radius: 12 sides (at most 0.17 mm off)
EPS = 0.001     # Blender units a Boolean operand reaches past its end faces
TAUGHT = ("match", "close")    # replay statuses whose bodies are taught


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


def offset_revolve_end(shape, centers, d, tol_share=0.03):
    """A revolve's surface swept by one straight profile edge, moved outward by
    d (Fusion Offset Faces): the same as moving that edge by d in the profile
    plane and stretching its neighbours to meet it. Returns a new shape, or
    None when the region is not swept by one straight edge."""
    o, u = Vector(shape["origin"]), Vector(shape["axis"]).normalized()
    outer = next((l for l in shape["loops"] if l["outer"]), None)
    if not outer:
        return None
    pts = [p for _, ps in outer["curves"] for p in ps]
    radial = next(((p - o) - u * (p - o).dot(u) for p in pts if ((p - o) - u * (p - o).dot(u)).length > 1e-6), None)
    if radial is None:
        return None
    ey = radial.normalized()

    def ar(p):                       # (along the axis, from the axis): the profile's own 2D coordinates
        rel = Vector(p) - o
        a = rel.dot(u)
        return Vector((a, (rel - u * a).length))

    cs = [ar(c) for c in centers]
    size = max(1e-6, max((ar(p) - ar(q)).length for p in pts for q in pts))
    best, err = None, float("inf")
    for k, (t, ps) in enumerate(outer["curves"]):
        if t != "Line3D":
            continue
        a, b = ar(ps[0]), ar(ps[-1])
        ab = b - a
        e = 0.0
        for c in cs:
            h = max(0.0, min(1.0, (c - a).dot(ab) / max(ab.length_squared, 1e-12)))
            e += (a + ab * h - c).length
        e /= len(cs)
        if e < err:
            best, err = k, e
    if best is None or err > tol_share * size:
        return None
    curves = [(t, [ar(p) for p in ps]) for t, ps in outer["curves"]]
    t, (a, b) = curves[best][0], (curves[best][1][0], curves[best][1][-1])
    mid = sum((p for _, ps in curves for p in ps), Vector((0, 0))) / sum(len(ps) for _, ps in curves)
    n = Vector((-(b - a).y, (b - a).x)).normalized()
    if n.dot((a + b) / 2 - mid) < 0:
        n = -n
    a2, b2 = a + n * d, b + n * d

    def meet(p_fixed, p_shared, q):
        """Where the neighbour line (p_fixed -> p_shared) meets the moved edge line through q."""
        v, w = p_shared - p_fixed, b2 - a2
        den = v.x * w.y - v.y * w.x
        if abs(den) < 1e-12:
            return p_shared + n * d
        s_ = ((q - p_fixed).x * w.y - (q - p_fixed).y * w.x) / den
        return p_fixed + v * s_

    m = len(curves)
    prev, nxt = curves[(best - 1) % m], curves[(best + 1) % m]
    if prev[0] == "Line3D":
        a2 = meet(prev[1][0], prev[1][-1], a2)
    if nxt[0] == "Line3D":
        b2 = meet(nxt[1][-1], nxt[1][0], a2)
    prev[1][-1], nxt[1][0] = a2, b2
    curves[best] = (t, [a2, b2])
    back = lambda q: o + u * q.x + ey * q.y
    new_outer = {"outer": True, "curves": [(t_, [back(q) for q in ps]) for t_, ps in curves]}
    out = dict(shape, loops=[new_outer] + [l for l in shape["loops"] if l is not outer])
    return out


def shape_loops(profile):
    loops = []
    for lp in profile["loops"]:
        cs = ordered_curves(lp)
        if cs:
            loops.append({"outer": bool(lp.get("outer", True)), "curves": cs})
    loops.sort(key=lambda l: not l["outer"])
    return loops


def _same_curve(a, b, tol=1e-3):
    (_, pa), (_, pb) = a, b
    if len(pa) != len(pb):
        return False
    if all((x - y).length < tol for x, y in zip(pa, pb)):
        return True
    return all((x - y).length < tol for x, y in zip(pa, pb[::-1]))


def _join_lines(curves, tol=1e-6):
    """Consecutive straight pieces along one line become one edge."""
    out = []
    for t, ps in curves:
        if out and t == "Line3D" and out[-1][0] == "Line3D":
            a, b = out[-1][1][0], out[-1][1][-1]
            u, v = (b - a), (ps[-1] - ps[0])
            if u.length > 0 and v.length > 0 and u.normalized().cross(v.normalized()).length < tol:
                out[-1] = ("Line3D", [a, ps[-1]])
                continue
        out.append((t, ps))
    if len(out) > 2 and out[0][0] == "Line3D" and out[-1][0] == "Line3D":
        a, b = out[-1][1][0], out[-1][1][-1]
        u, v = (b - a), (out[0][1][-1] - out[0][1][0])
        if u.length > 0 and v.length > 0 and u.normalized().cross(v.normalized()).length < tol:
            out[0] = ("Line3D", [a, out[0][1][-1]])
            out.pop()
    return out


def chain_loops(curves, tol=1e-3):
    """Closed outlines from loose curves, end to end; None if one stays open."""
    rest = list(curves)
    loops = []
    while rest:
        loop = [rest.pop(0)]
        while (loop[-1][1][-1] - loop[0][1][0]).length > tol:
            tail = loop[-1][1][-1]
            k = next((k for k, (_, ps) in enumerate(rest)
                      if (ps[0] - tail).length < tol or (ps[-1] - tail).length < tol), None)
            if k is None:
                return None
            t, ps = rest.pop(k)
            loop.append((t, ps if (ps[0] - tail).length < tol else ps[::-1]))
        loops.append(loop)
    return loops


def _box_size(loop):
    pts = [p for _, ps in loop for p in ps]
    return sum(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))


def merge_regions(shapes):
    """Neighbouring regions of one sketch extruded together are one outline:
    the edges they share are dropped (Fusion splits a region wherever a
    sketch line crosses it, and a region inside a hole fills that hole)."""
    if len(shapes) < 2 or any((s["vec"] - shapes[0]["vec"]).length > 1e-6 for s in shapes):
        return shapes
    curves = [c for s in shapes for l in s["loops"] for c in l["curves"]]
    keep = [c for i, c in enumerate(curves)
            if not any(j != i and _same_curve(c, d) for j, d in enumerate(curves))]
    if len(keep) == len(curves):
        return shapes
    loops = chain_loops(keep)
    if not loops:
        return shapes
    loops.sort(key=_box_size, reverse=True)
    outer, holes = loops[0], loops[1:]
    # Every hole must lie inside the outer outline's box; otherwise the
    # regions were separate pieces: keep them as they are.
    pts = [p for _, ps in outer for p in ps]
    lo = [min(p[i] for p in pts) - 1e-3 for i in range(3)]
    hi = [max(p[i] for p in pts) + 1e-3 for i in range(3)]
    if any(not all(lo[i] <= p[i] <= hi[i] for i in range(3)) for h in holes for _, ps in h for p in ps):
        return shapes
    return [dict(shapes[0], loops=[{"outer": True, "curves": _join_lines(outer)}] +
                 [{"outer": False, "curves": _join_lines(h)} for h in holes])]


def xf_shape(shape, m, mirror=False):
    r3 = m.to_3x3()
    s = dict(shape)
    s["loops"] = [{"outer": l["outer"], "curves": [(t, [m @ p for p in pts]) for t, pts in l["curves"]]}
                  for l in shape["loops"]]
    if shape["kind"] == "bevel":
        s["edges"] = [[m @ Vector(a), m @ Vector(b)] for a, b in shape["edges"]]
    elif shape["kind"] == "extrude":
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
    SEARCH_STATE = ("rec", "missing", "tool_rec", "pending", "_pattern")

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
            base["feature"] = f.get("name", "")
            shapes.append(base)
        shapes = merge_regions(shapes)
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
                   "angle": angle, "feature": f.get("name", "")} for p, _ in self.feature_profiles(f)]
        self.pending = shapes
        self.tool_rec[f["index"]] = (shapes, g.get("operation", NEW_BODY))
        try:
            return super().RevolveFeature(f)
        finally:
            self.pending = None

    def OffsetFacesFeature(self, f):
        result = super().OffsetFacesFeature(f)
        g = f.get("geometry") or {}
        for fc in g.get("offset_faces") or []:
            name = fc.get("body")
            entries = self.rec.get(name) or []
            done = False
            if fc.get("centers") and len(entries) == 1 and entries[0]["shape"].get("kind") == "revolve":
                moved = offset_revolve_end(entries[0]["shape"], fc["centers"], g["distance_mm"])
                if moved is not None:
                    self.rec[name] = [dict(entries[0], shape=moved)]
                    done = True
            if not done:
                self.miss(name, "offset faces of %s" % f.get("name", ""))
        return result

    def use_plan(self, plan):
        """A flange plan as recipe pieces: sheet regions are extrusions, a bend
        is a quarter Spin of the sheet's end, the straight part an extrusion."""
        shapes = []
        for piece in plan:
            if piece[0] == "extrude":
                _, prof, frame, z0, z1 = piece
                n = Vector(frame["normal"]).normalized()
                sh = xf_shape({"kind": "extrude", "loops": shape_loops(prof), "vec": Vector()},
                              Matrix.Translation(n * z0))
                sh["vec"] = n * (z1 - z0)
            else:
                pts = piece[1]
                loop = {"outer": True, "curves": [("Line3D", [pts[k], pts[(k + 1) % 4]]) for k in range(4)]}
                if piece[0] == "bend":
                    sh = {"kind": "revolve", "loops": [loop], "origin": piece[2], "axis": piece[3],
                          "angle": math.pi / 2}
                else:                 # the straight part, or the square a bend clears
                    sh = {"kind": "extrude", "loops": [loop], "vec": piece[2]}
            sh["feature"] = "flange"
            shapes.append(sh)
        self.pending = shapes

    def FlangeFeature(self, f):
        try:
            return super().FlangeFeature(f)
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
        """Rule F3c: a fillet or chamfer is a Bevel (Ctrl+B) on the same
        edges, at the width the replay used."""
        result = super().edge_round(f, chamfer)
        for r in self.rounded:
            if len(r["edges"]) > MAX_BEVEL_EDGES:
                self.miss(r["body"], "%s %s (%d mesh edges: too many to pick one by one)" % (
                    "chamfer" if chamfer else "fillet", f.get("name", ""), len(r["edges"])))
                continue
            self.rec.setdefault(r["body"], []).append({"op": "bevel", "shape": {
                "kind": "bevel", "loops": [], "edges": [[Vector(a), Vector(b)] for a, b in r["edges"]],
                "offset": r["offset"], "segments": r["segments"], "chamfer": r["chamfer"], "size": r["size"],
                "feature": "chamfer" if chamfer else "fillet"}})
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
def _mm(x):
    return "%.3g" % x


def piece_title(outline, shape, op, first):
    """Rule U1: a learner turn is one piece (outline + extrude/spin + Boolean),
    titled by its outline and its measured size; no purpose is inferred."""
    kind = outline[0] if outline else "outline"
    if shape["kind"] == "revolve":
        return ("Turn a section %.0f° round an axis" % math.degrees(abs(shape["angle"]))) if first or op == "add" \
            else "Cut by turning a section round an axis"
    L = shape["vec"].length
    if kind == "circle":
        d = outline[1]
        if op == "cut":
            return "Cut a round hole Ø%s mm" % _mm(d)
        what = ("Cylinder Ø%s × %s mm" if L > d else "Disc Ø%s mm, %s mm thick") % (_mm(d), _mm(L))
    elif kind == "rect":
        w, h, r = outline[1:]
        if op == "cut":
            return "Cut %s opening %s × %s mm" % ("a rounded" if r else "an", _mm(w), _mm(h))
        what = "%s %s × %s mm, %s mm thick" % ("Rounded plate" if r else "Plate", _mm(w), _mm(h), _mm(L))
    else:
        if op == "cut":
            return "Cut away a drawn shape (%s mm deep)" % _mm(L)
        what = "Drawn outline, %s mm thick" % _mm(L)
    return what if first else "Add " + what[0].lower() + what[1:]


def newell(pts):
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    return n.normalized() if n.length > 1e-12 else None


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
        self.units = []         # (first step index, title) of each learner turn
        self.outline = None     # what the last outline was: ("rect", w, h, r) / ("circle", d) / ("outline", n)
        self.edge_mode = False  # a Bevel switched to Edge select

    def P(self, v):
        return [round(float(c) * self.s, 5) + 0.0 for c in v]

    def add(self, op, args, title, select="keep", **extra):
        st = {"id": "%s:s%d" % (self.obj, len(self.steps) + 1), "operator": op, "args": args,
              "select": select, "mode": "EDIT_MESH", "object": self.obj, "part": self.part,
              "title": title, "group": self.group}
        st.update(extra)
        self.steps.append(st)

    def rectangle(self, loop, fresh, normal, fill):
        """A rectangle, or one with four equal rounded corners, whose sides run
        along the scene axes: Add Plane, Scale it to size (and Bevel its
        corners). Returns False when the outline is not such a rectangle."""
        if not fill:
            return False
        cs = loop["curves"]
        pts = [p for _, ps in cs for p in ps]
        n = normal if normal is not None else newell(pts)
        if n is None:
            return False
        k = max(range(3), key=lambda i: abs(n[i]))
        if abs(n[k]) < 0.9999:
            return False
        i, j = [a for a in range(3) if a != k]
        lo = [min(p[a] for p in pts) for a in range(3)]
        hi = [max(p[a] for p in pts) for a in range(3)]
        size = max(hi[i] - lo[i], hi[j] - lo[j])
        tol = 1e-4 * max(size, 1.0)
        lines = [ps for t, ps in cs if t == "Line3D"]
        arcs = [ps for t, ps in cs if t != "Line3D"]
        if any(abs(ps[0][i] - ps[-1][i]) > tol and abs(ps[0][j] - ps[-1][j]) > tol for ps in lines):
            return False
        r = 0.0
        if arcs:
            if len(arcs) != 4 or len(lines) > 4 or any(t == "Circle3D" for t, _ in cs):
                return False
            rs = []
            for ps in arcs:
                c, _ = three_point_center(ps[0], ps[len(ps) // 2], ps[-1])
                if c is None:
                    return False
                rs.append((ps[0] - c).length)
                # the centre sits r inside a corner of the bounding box
                if not any(abs(c[i] - (lo[i] + r_ if si else hi[i] - r_)) < 10 * tol and
                           abs(c[j] - (lo[j] + r_ if sj else hi[j] - r_)) < 10 * tol
                           for r_ in [(ps[0] - c).length] for si in (0, 1) for sj in (0, 1)):
                    return False
            r = sum(rs) / 4
            if max(rs) - min(rs) > 10 * tol:
                return False
        elif len(lines) != 4:
            return False
        centre = Vector([(lo[a] + hi[a]) / 2 for a in range(3)])
        ext = [1.0, 1.0, 1.0]
        ext[i], ext[j] = (hi[i] - lo[i]) * self.s, (hi[j] - lo[j]) * self.s
        mm = "%.1f × %.1f mm" % (hi[i] - lo[i], hi[j] - lo[j])
        if fresh:
            # The part starts as a 2 × 2 plane at the scene centre.
            sel = "all_verts"
            if k != 2:
                self.add("transform.rotate", {"angle": round(math.pi / 2, 6), "orient_axis": "X" if k == 1 else "Y"},
                         "Stand the plane up (rotate 90°)", sel)
                sel = "keep"
            self.add("transform.resize", {"value": [round(e / 2 if a != k else 1.0, 5) for a, e in enumerate(ext)]},
                     "Scale the plane to %s" % mm, sel, how="S, then scale the plane to %s." % mm)
            self.add("transform.translate", {"value": self.P(centre)}, "Move it into place")
        else:
            rot = [0.0, 0.0, 0.0]
            if k == 1:
                rot[0] = round(math.pi / 2, 6)
            elif k == 0:
                rot[1] = round(math.pi / 2, 6)
            self.add("mesh.primitive_plane_add", {"size": 1.0, "location": self.P(centre), "rotation": rot},
                     "Add a plane where the outline goes")
            self.add("transform.resize", {"value": [round(e, 5) for e in ext]}, "Scale it to %s" % mm,
                     how="S, then scale the plane to %s." % mm)
        self.outline = ("rect", hi[i] - lo[i], hi[j] - lo[j], r)
        if r > 0:
            self.add("mesh.bevel", {"affect": "VERTICES", "offset_type": "OFFSET", "offset": round(r * self.s, 5),
                                    "segments": max(2, SEGMENTS // 4), "profile": 0.5},
                     "Round the corners (Bevel vertices, %.1f mm)" % r)
        return True

    def loop(self, loop, fresh, normal, fill=True):
        """Draw one closed outline; returns True when it is already a face."""
        cs = loop["curves"]
        p0 = cs[0][1][0]
        if self.rectangle(loop, fresh, normal, fill):
            return True
        self.outline = ("outline", len(cs))
        if not fresh and len(cs) == 1 and cs[0][0] == "Circle3D":
            # A round outline: Add > Circle at its centre, turned into its plane.
            pts = cs[0][1]
            c, n = three_point_center(pts[0], pts[len(pts) // 3], pts[2 * len(pts) // 3])
            if c is not None:
                n = normal if normal is not None else n
                rot = Vector((0, 0, 1)).rotation_difference(n).to_euler()
                self.add("mesh.primitive_circle_add",
                         {"vertices": SMALL_SEGMENTS if (pts[0] - c).length < SMALL_RADIUS else SEGMENTS,
                          "radius": round((pts[0] - c).length * self.s, 5),
                          "location": self.P(c), "rotation": [round(x, 6) + 0.0 for x in rot],
                          "fill_type": "NGON" if fill else "NOTHING"},
                         "Add a circle (radius %.1f mm)" % (pts[0] - c).length)
                self.outline = ("circle", 2 * (pts[0] - c).length)
                return fill
        if fresh:
            self.add("mesh.merge", {"type": "CENTER"}, "Merge the plane to one vertex", "all_verts")
            self.add("transform.translate", {"value": self.P(p0)}, "Move it to the first corner")
        else:
            # A Bevel leaves Edge select on; a drawn outline is made of
            # single vertices, so Vertex select (and Select All) first.
            self.add("mesh.primitive_plane_add", {"size": 0.02, "location": self.P(p0)},
                     "Add a small plane at the first corner", "all_verts" if self.edge_mode else "keep")
            self.edge_mode = False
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

    def pieces(self, shape, op, fresh):
        """The pieces of one shape in build order: (shape, loop, op, first)."""
        out, built = [], not fresh
        for k, lp in enumerate(shape["loops"]):
            this_op = op if lp["outer"] or k == 0 else ("cut" if op == "add" else "add")
            if not built and this_op == "cut":
                continue
            out.append((shape, lp, this_op, not built))
            built = True
        return out

    def build(self, pieces):
        """Rule F3b: identical holes or bosses in a row (same outline, same
        depth, apart from each other) are one learner turn: build the first
        tool, Duplicate (Shift+D) and move it to each other place, then one
        Boolean on all of them."""
        i = 0
        while i < len(pieces):
            sh, lp, op, first = pieces[i]
            if op == "bevel":
                self.bevel(sh)
                i += 1
                continue
            moves = []
            j = i + 1
            if not first and sh["kind"] == "extrude":
                boxes = [piece_box(sh, lp)]
                while j < len(pieces):
                    sh2, lp2, op2, first2 = pieces[j]
                    t = loop_offset(lp, lp2) if (op2 == op and not first2 and sh2["kind"] == "extrude"
                                                  and (sh2["vec"] - sh["vec"]).length < 1e-3) else None
                    box = piece_box(sh2, lp2) if t is not None else None
                    if t is None or t.length < 1e-6 or any(boxes_meet(box, b) for b in boxes):
                        break
                    moves.append(t)
                    boxes.append(box)
                    j += 1
            self.piece(sh, lp, op, first, moves)
            i = j

    def bevel(self, shape):
        what = "chamfer %s mm" % _mm(shape["size"]) if shape["chamfer"] else "fillet R%s mm" % _mm(shape["size"])
        start = len(self.steps)
        # Joined pieces reach EPS past their ends (see piece()), so the
        # lesson's edge can be that much longer than the replay's.
        m = 3 * EPS / self.s
        self.add("mesh.bevel", {"offset": round(shape["offset"] * self.s, 6), "segments": shape["segments"]},
                 "Round the %d edge%s (Ctrl+B, %s)" % (len(shape["edges"]), "s" if len(shape["edges"]) > 1 else "", what),
                 {"edges_on": [[self.P(a - (b - a).normalized() * m), self.P(b + (b - a).normalized() * m)]
                               for a, b in shape["edges"]]})
        self.units.append((start, "Round the edges (%s)" % what))
        self.edge_mode = True

    def piece(self, shape, lp, this_op, first, moves=()):
        """One piece; with moves, that many more copies of its tool before one Boolean."""
        built = not first
        start = len(self.steps)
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
            if abs(vec.normalized().z) > 0.9999:
                self.add("mesh.extrude_region_move", {"distance": round(vec.z * self.s, 5)},
                         "Extrude it %.1f mm (E)" % shape["vec"].length, "linked")
            else:
                self.add("mesh.extrude_region", {}, "Extrude the face (E)", "linked")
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
        prev = Vector()
        for t in moves:
            self.add("mesh.duplicate_move", {"value": self.P(t - prev)},
                     "Duplicate it (Shift+D) and move the copy %.1f mm" % (t - prev).length, "keep")
            prev = t
        if built:
            self.add("mesh.intersect_boolean", {"operation": "UNION" if this_op == "add" else "DIFFERENCE",
                                                "solver": "EXACT"},
                     ("Join them to the part (Boolean Union)" if this_op == "add" else "Cut them all away (Boolean Difference)")
                     if moves else
                     ("Join it to the part (Boolean Union)" if this_op == "add" else "Cut it away (Boolean Difference)"),
                     "copies" if moves else "linked")
        title = piece_title(self.outline, shape, this_op, not built)
        if moves:
            title = "%s (×%d)" % (title, len(moves) + 1)
        self.units.append((start, title))


def loop_offset(a, b, tol=1e-3):
    """The translation that moves outline a onto outline b, or None; b may
    start at another of its curves."""
    ca, cb = a["curves"], b["curves"]
    if len(ca) != len(cb):
        return None
    for k in range(len(cb)):
        t = _curves_offset(ca, cb[k:] + cb[:k], tol)
        if t is not None:
            return t
    return None


def _curves_offset(ca, cb, tol):
    t = None
    for (ta, pa), (tb, pb) in zip(ca, cb):
        if ta != tb or len(pa) != len(pb):
            return None
        for x, y in zip(pa, pb):
            d = y - x
            if t is None:
                t = d
            elif (d - t).length > tol:
                return None
    return t


def piece_box(shape, lp):
    pts = [p for _, ps in lp["curves"] for p in ps]
    pts += [p + shape["vec"] for p in pts]
    return ([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])


def boxes_meet(a, b, gap=1e-4):
    return all(a[0][i] - gap <= b[1][i] and b[0][i] - gap <= a[1][i] for i in range(3))


def shape_points(entries):
    out = []
    for e in entries:
        sh = e["shape"]
        out.append((e["op"], sh["kind"], tuple(len(ps) for l in sh["loops"] for _, ps in l["curves"]),
                    len(sh.get("edges") or ())))
    return out


def copy_offset(a, b, tol=1e-3):
    """The translation that turns body recipe a into b, or None."""
    if shape_points(a) != shape_points(b):
        return None
    t = None
    for ea, eb in zip(a, b):
        sa, sb = ea["shape"], eb["shape"]
        for la, lb in zip(sa["loops"], sb["loops"]):
            for (_, pa), (_, pb) in zip(la["curves"], lb["curves"]):
                for x, y in zip(pa, pb):
                    d = y - x
                    if t is None:
                        t = d
                    elif (d - t).length > tol:
                        return None
        for key in ("vec", "axis"):
            if key in sa and (sa[key] - sb[key]).length > tol:
                return None
        if "angle" in sa and abs(sa["angle"] - sb["angle"]) > 1e-6:
            return None
    return t


def same_shape(a, b, tol=1e-3):
    """The translation that moves body a onto body b (their meshes), or None."""
    va = sorted(tuple(round(c, 3) for c in v.co) for v in a.data.vertices)
    vb = sorted(tuple(round(c, 3) for c in v.co) for v in b.data.vertices)
    if len(va) != len(vb) or not va:
        return None
    ca = Vector([sum(v[i] for v in va) / len(va) for i in range(3)])
    cb = Vector([sum(v[i] for v in vb) / len(vb) for i in range(3)])
    t = cb - ca
    pb = sorted(tuple(round(c - d, 2) for c, d in zip(v, t)) for v in vb)
    pa = sorted(tuple(round(c, 2) for c in v) for v in va)
    if all(max(abs(x - y) for x, y in zip(p, q)) <= 0.011 for p, q in zip(pa, pb)):
        return t
    return None


CONTENT_VERSION = "f3d-rules-v3"
CONTENT_RULES = [
    "F1 Operation text: tool, shortcut and how-to (exact mm) come from the operator and its arguments (computed_lesson.mechanics, the P1 rule R1).",
    "F2 Key steps: Boolean, Bevel, adding a part and copying a part are key (shown longer); the rest is routine.",
    "F3 Learner turns: one per piece of a part (its outline, its extrude or spin, its Boolean), titled by the outline and its measured size.",
    "F3c Rounded edges: a Fusion fillet or chamfer is one Bevel (Ctrl+B) on the edges the replay rounded, at its width (6 segments for a fillet, 1 for a chamfer); more than 64 edges are left out.",
    "F3b Repeats: identical extruded holes or bosses in a row, apart from each other, are one turn: the first tool, Duplicate (Shift+D) and move for each other place, one Boolean on all.",
    "F4 Chapters: one per part, in the order of Fusion's final bodies; a copy of the part just built joins that part's chapter.",
    "F5 Spoken script: each chapter opens with a fixed sentence naming the part's place and its pieces; the first Boolean Union, Boolean Difference and Bevel in a chapter get one fixed sentence each.",
    "F6 No design intent, purpose or fabrication reason is inferred; the chapter reasoning names the Fusion features and the Blender operations used.",
    "F7 Given detail: a part the lesson cannot build is shown whole as Fusion meshed it (object.part_given), with the reason; given parts in a row share one chapter and need no learner turn.",
]
KEY_SPEECH = {("mesh.intersect_boolean", "UNION"): "Boolean Union joins the selected piece to the part.",
              ("mesh.intersect_boolean", "DIFFERENCE"): "Boolean Difference cuts the selected piece out of the part.",
              ("mesh.bevel", None): "Bevel rounds the selected corners."}


def object_text(step, mm):
    a = step["args"]
    if step["operator"] == "object.part_given":
        return {"tool": "Given part", "shortcut": "",
                "how": "Shown as Fusion made it, because %s. Nothing to build here." % step["given_reason"]}
    if step["operator"] == "object.part_add":
        return {"tool": "Add  ▸  Mesh  ▸  Plane", "shortcut": "Shift+A",
                "how": "In Object Mode, Shift+A ▸ Mesh ▸ Plane: a new part starts as a %s mm plane at the centre." % _mm(2 * mm)}
    return {"tool": "Duplicate Linked", "shortcut": "Alt+D",
            "how": ("Click the part to copy, press Alt+D and right-click so the copy stays put. In the sidebar (N), "
                    "Item tab, type Location %s mm." % ", ".join("%.4g" % (x * mm) for x in a["location"]))}


def add_content(W, parts, mm, title):
    """F1–F6: text, turns and chapters for the written steps (rules, no AI)."""
    steps = W.steps
    for st in steps:                                                             # F1, F2
        if st["mode"] == "OBJECT":
            st.update(object_text(st, mm))
            key = st["operator"] != "object.part_given"
        else:
            tool, short, how = CL.mechanics(st, mm) if CL else ("", "", "")
            st.setdefault("tool", tool)
            st.setdefault("shortcut", short)
            if not st.get("how"):
                st["how"] = how[:200]
            key = st["operator"] in ("mesh.intersect_boolean", "mesh.bevel")
            if st["operator"] == "mesh.bevel" and st["args"].get("affect") == "VERTICES":
                st["tool"], st["shortcut"] = "Bevel Vertices", "Ctrl+Shift+B"
        st["teaching"] = {"emphasis": "key" if key else "routine", "focus": "detail"}
        st["duration"] = 6 if key else (2 if st["operator"] == "object.part_given" else 3)
    starts = {s: t for s, t in W.units}
    # a part's Add Plane belongs to its first piece
    for p in parts:
        if not p["copy_of"] and steps[p["start"]]["operator"] == "object.part_add" and p["start"] + 1 in starts:
            starts[p["start"]] = starts.pop(p["start"] + 1)
    starts.setdefault(0, steps[0]["title"])
    order = sorted(starts)
    for n, s0 in enumerate(order):                                               # F3
        s1 = order[n + 1] if n + 1 < len(order) else len(steps)
        for st in steps[s0:s1]:
            st["follow_unit"], st["follow_title"] = "u%d" % (n + 1), starts[s0]
    chapters = []
    built = [p for p in parts if not p["copy_of"] and not p.get("given")]
    for k, p in enumerate(parts):                                                # F4
        if p["copy_of"] and chapters and chapters[-1]["_bodies"] and p["copy_of"] in chapters[-1]["_bodies"]:
            chapters[-1]["_bodies"].append(p["body"])
            continue
        if p.get("given") and chapters and chapters[-1]["_part"].get("given"):   # given parts in a row: one chapter
            chapters[-1]["_bodies"].append(p["body"])
            continue
        chapters.append({"_start": p["start"], "_bodies": [p["body"]], "_part": p})
    out = []
    for n, c in enumerate(chapters):
        s0 = c["_start"]
        s1 = chapters[n + 1]["_start"] if n + 1 < len(chapters) else len(steps)
        ids = [st["id"] for st in steps[s0:s1]]
        p = c["_part"]
        if p.get("given"):                                                       # F7
            names = c["_bodies"]
            many = len(names) > 1
            title_ = ("Given: %d parts" % len(names)) if many else steps[s0]["title"]
            speech = ("%s shown as Fusion made them; the lesson does not build them yet." % (
                "These %d parts are" % len(names)) if many else
                "This part is shown as Fusion made it: %s." % steps[s0]["given_reason"])
            out.append({"id": "c%d" % (n + 1), "title": title_[:120],
                        "reasoning": ("Given, not built: %s." % ", ".join(names))[:1800],
                        "source": "rule-generated", "step_ids": [st["id"] for st in steps[s0:s1]],
                        "script": [{"step_id": steps[s0]["id"], "phase": "TOOL", "target": "overview",
                                    "title": title_[:120], "caption": "", "speech": speech[:600], "confirm": False}]})
            continue
        turns = []
        for st in steps[s0:s1]:
            if not turns or turns[-1] != st["follow_title"]:
                turns.append(st["follow_title"])
        k = built.index(p) + 1 if p in built else n + 1
        head = "Part %d of %d" % (k, len(built))
        title_ = "%s: %s" % (head, turns[0]) if not p["copy_of"] else "Copy of %s" % p["copy_of"]
        copies = len(c["_bodies"]) - 1
        speech = "%s. It is built in %d piece%s: %s." % (head, len([t for t in turns if not t.startswith("Copy")]),
                                                        "" if len(turns) == 1 else "s",
                                                        "; then ".join(t[0].lower() + t[1:] for t in turns if not t.startswith("Copy")))
        if copies:
            speech += " The model uses it %d times, so we copy it with Alt+D." % (copies + 1)
        script = [{"step_id": ids[0], "phase": "TOOL", "target": "overview", "title": title_[:120], "caption": "",
                   "speech": speech[:600], "confirm": False}]                    # F5
        seen = set()
        for st in steps[s0:s1]:
            kind = (st["operator"], st["args"].get("operation") if st["operator"] == "mesh.intersect_boolean" else None)
            if kind in KEY_SPEECH and kind not in seen:
                seen.add(kind)
                script.append({"step_id": st["id"], "phase": "WHY", "target": "result", "title": st["tool"],
                               "caption": "", "speech": KEY_SPEECH[kind], "confirm": False})
        from collections import Counter
        used = Counter(st.get("tool") or st["operator"] for st in steps[s0:s1])
        reasoning = ("Fusion built this part with %s. " % ", ".join(p["features"]) if p["features"] else "") + \
            "Blender: %d operations (%s)." % (len(ids), ", ".join("%d× %s" % (v, t.replace("  ", " ")) for t, v in used.most_common()))
        out.append({"id": "c%d" % (n + 1), "title": title_[:120], "reasoning": reasoning[:1800],
                    "source": "rule-generated", "step_ids": ids, "script": script})   # F6
    W.chapters = out


GIVEN_BUDGET = 15000      # vertices of all given parts together (the lesson file stays under 2 MB)
GIVEN_MAX = 12000         # one part (the player's mesh limit)


def given_mesh(m, s, target):
    """A final body as Fusion meshed it, in lesson units: shared corners
    merged, flat regions joined into n-gons, and decimated to `target`
    vertices when larger. Returns (vertices, faces) or None."""
    import bmesh
    bm = bmesh.new()
    V = [bm.verts.new([c * s for c in v]) for v in m.get("vertices") or []]
    for t in m.get("triangles") or []:
        try:
            bm.faces.new([V[i] for i in t])
        except (ValueError, IndexError):
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
    obj = R.mesh_object("given", bm)
    n = len(obj.data.vertices)
    if n > target:
        mod = obj.modifiers.new("dec", "DECIMATE")
        mod.ratio = max(0.01, target / n)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    me = obj.data
    vs = [[round(c, 4) + 0.0 for c in v.co] for v in me.vertices]
    fs = [list(f.vertices) for f in me.polygons if 3 <= len(f.vertices) <= 2000]
    bpy.data.objects.remove(obj)
    if len(vs) < 3 or not fs or len(vs) > GIVEN_MAX or len(fs) > GIVEN_MAX:
        return None
    return vs, fs


def given_reason(item):
    kinds = []
    for x in item.get("left_out") or []:
        k = x.split(" ")[0]
        if k not in kinds:
            kinds.append(k)
    if kinds:
        return "its %s %s not taught yet" % (" and ".join(kinds), "is" if len(kinds) == 1 else "are")
    return "its Fusion features are not taught yet"


def write_lesson(rp, extract, mm_per_unit, title, replay_status=None):
    W = Writer(mm_per_unit)
    report = []
    finals = [b["body"] for b in extract.get("final_bodies") or []]
    first = True
    built, built_names, part_of = {}, {}, {}     # object id -> (recipe, location); -> body; copy -> its part
    parts = []                      # where each part's steps start
    fbodies = extract.get("final_bodies") or []
    meshes = extract.get("meshes") or {}
    # Given detail (user decision 2026-12-17): a body the lesson cannot build
    # is shown as Fusion has it, whole. Its size budget is shared by all.
    def teachable(name):
        return rp.rec.get(name) and name in rp.bodies and not (replay_status and replay_status.get(name) not in TAUGHT)
    given_total = sum(len((meshes.get(b.get("mesh")) or {}).get("vertices") or []) for b in fbodies
                      if not teachable(b["body"]))
    ratio = min(1.0, GIVEN_BUDGET / given_total) if given_total else 1.0

    def give(k, name, item):
        m = meshes.get(fbodies[k].get("mesh")) if k < len(fbodies) else None
        n = len((m or {}).get("vertices") or [])
        got = given_mesh(m, W.s, max(60, int(n * ratio))) if m else None
        if got is None:
            item["status"] += ", not shown (no usable mesh)"
            return
        vs, fs = got
        gid = "g%d" % (k + 1)
        reason = given_reason(item)
        W.steps.append({"id": "%s:given" % gid, "operator": "object.part_given",
                        "args": {"vertices": vs, "faces": fs, "location": [0.0, 0.0, 0.0]},
                        "select": "none", "mode": "OBJECT", "object": gid, "part": name,
                        "title": "Given: %s (%s)" % (name, reason), "group": name, "given_reason": reason})
        W.units.append((len(W.steps) - 1, W.steps[-1]["title"]))
        parts.append({"start": len(W.steps) - 1, "body": name, "copy_of": None, "given": True, "features": []})
        item["status"] += ", given"
        item["given_vertices"] = len(vs)

    for k, name in enumerate(finals):
        entries = rp.rec.get(name)
        item = {"body": name, "pieces": len(entries or []), "left_out": rp.missing.get(name, [])}
        report.append(item)
        if not entries or name not in rp.bodies:
            item["status"] = "no recipe"
            give(k, name, item)
            continue
        if replay_status and replay_status.get(name) not in TAUGHT:
            # Only bodies the Blender replay rebuilt as Fusion has them (or
            # close: a local deviation only) are taught; the others are given.
            item["status"] = "replay %s" % replay_status.get(name)
            give(k, name, item)
            continue
        W.obj, W.part, W.group = "b%d" % (k + 1), name, name
        # The same part again somewhere else: Duplicate Linked (Alt+D).
        same = next(((o, t) for o, (src_entries, loc) in built.items()
                     for t in [same_shape(rp.bodies[built_names[o]], rp.bodies[name])] if t is not None), None)
        if same and not first:
            src, t = same
            loc = Vector(built[src][1]) + t * W.s
            W.steps.append({"id": "%s:copy" % W.obj, "operator": "object.duplicate_linked",
                            "args": {"source": src, "location": [round(x, 5) + 0.0 for x in loc],
                                     "rotation": [0.0, 0.0, 0.0]},
                            "select": "none", "mode": "OBJECT", "object": W.obj,
                            # the copy shares its original's part, so the player asks for Alt+D
                            "part": part_of.get(src, built_names[src]),
                            "title": "Copy %s (Alt+D) and move it %.1f mm" % (built_names[src], t.length),
                            "group": name})
            built[W.obj] = (entries, [round(x, 5) for x in loc])
            built_names[W.obj] = name
            part_of[W.obj] = W.steps[-1]["part"]
            W.units.append((len(W.steps) - 1, W.steps[-1]["title"]))
            parts.append({"start": len(W.steps) - 1, "body": name, "copy_of": built_names[src], "features": []})
            item["status"] = "written"
            item["copy_of"] = built_names[src]
            continue
        if not first:
            st = {"id": "%s:add" % W.obj, "operator": "object.part_add",
                  "args": {"kind": "plane", "size": 2.0, "location": [0.0, 0.0, 0.0]},
                  "select": "none", "mode": "OBJECT", "object": W.obj, "part": name,
                  "title": "Add the next part: %s" % name, "group": name}
            W.steps.append(st)
        parts.append({"start": len(W.steps) - (0 if first else 1), "body": name, "copy_of": None,
                      "features": sorted({e["shape"].get("feature", "") for e in entries} - {""})})
        fresh, pieces = True, []
        for e in entries:
            if e["op"] == "bevel":
                pieces.append((e["shape"], None, "bevel", False))
                continue
            if e["op"] == "intersect" or not e["shape"]["loops"]:
                continue
            pieces += W.pieces(e["shape"], e["op"], fresh)
            fresh = False
        W.build(pieces)
        first = False
        built[W.obj] = (entries, [0.0, 0.0, 0.0])
        built_names[W.obj] = name
        item["status"] = "written"
    if W.steps:
        add_content(W, parts, mm_per_unit, title)
    lesson = {"format": FORMAT, "title": title, "base": {"kind": "plane"}, "unit": "Blender units",
              "source_scale": {"mm_per_unit": float(mm_per_unit)}, "steps": W.steps,
              "overview": "Rebuild %s in Blender from its Fusion timeline: %d parts, %d operations." % (
                  title, len(parts), len(W.steps)),
              "decisions": getattr(W, "chapters", []), "method": "fusion-replay-recipe",
              "content_generator": {"name": "rules", "version": CONTENT_VERSION, "rules": CONTENT_RULES},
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
    json.dump(lesson, open(os.path.join(out_dir, "lesson.json"), "w"), separators=(",", ":"))
    json.dump({"bodies": report, "replay_not_translated": unsupported, "steps": len(lesson["steps"]),
               "replay_final": final},
              open(os.path.join(out_dir, "lesson_report.json"), "w"), indent=1)
    print("LESSON", len(lesson["steps"]), "steps;", json.dumps(report))


if __name__ == "__main__":
    main()
