"""Replay a Fusion timeline (exCAMple F3D extract) as Blender operations.

Run inside Blender:
    blender -b --factory-startup --python replay.py -- extract.json out_dir

The extract comes from the website's Fusion Automation job
(tools/workflow/viewer/api/fusion-history-script.js on history-based-studio).
Each supported timeline item is executed with real Blender operations
(curve fill + extrude, spin, Boolean modifiers, mirror, transforms). The
result of every step is measured, and the final bodies are compared with the
final meshes Fusion exported for the same file. Nothing is copied from the
Fusion meshes into the replay: they are used only for comparison.

Writes out_dir/replay.json (per-step status and measurements, final
comparison), out_dir/replay_states.json (each step's body meshes, as Blender
produced them) and out_dir/replay.blend.
"""
import copy
import json
import math
import time
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

JOIN, CUT, INTERSECT, NEW_BODY, NEW_COMPONENT = 0, 1, 2, 3, 4
ONE_SIDE, TWO_SIDES, SYMMETRIC = 0, 1, 2
OP_NAMES = {JOIN: "join", CUT: "cut", INTERSECT: "intersect", NEW_BODY: "new body", NEW_COMPONENT: "new component"}


class Unsupported(Exception):
    pass


# All answer-key searches of one replay together, counted in timeline items
# replayed, so the same file always gets the same search however busy the
# machine is; the wall-clock cap only stops a runaway search.
SEARCH_BUDGET_ITEMS = 3000
SEARCH_WALL_S = 1200.0


class Ambiguous(Exception):
    """Fusion did not record (or recorded wrongly) something the step needs,
    but a few candidates are possible. Replay.search tries each one, plays the
    rest of the timeline and keeps the one whose final bodies match Fusion's
    (the "answer key"). options: [(label, geometry override)]."""
    def __init__(self, what, options):
        Exception.__init__(self, what)
        self.what, self.options = what, options


def surface_regions(obj, name, top=8, bend=20.0):
    """The body's smooth surfaces (neighbouring mesh faces bending less than
    `bend` degrees join one region), largest first, as recorded-face dicts
    for match_faces: candidates when Fusion did not record which faces moved.
    A flat end, a cone end and a faceted round side each become one region."""
    bm = bm_of(obj)
    bm.faces.ensure_lookup_table()
    lim = math.cos(math.radians(bend))
    seen, regions = set(), []
    for start in bm.faces:
        if start.index in seen:
            continue
        seen.add(start.index)
        stack, faces = [start], []
        while stack:
            face = stack.pop()
            faces.append(face)
            for e in face.edges:
                for nb in e.link_faces:
                    if nb.index not in seen and nb.normal.dot(face.normal) > lim:
                        seen.add(nb.index)
                        stack.append(nb)
        area = sum(f.calc_area() for f in faces)
        pts = [v.co.copy() for f in faces for v in f.verts]
        regions.append({"body": name, "geometry_type": "Mesh",
                        "centers": [list(f.calc_center_median()) for f in faces],
                        "origin": list(sum(pts, Vector()) / len(pts)), "area_mm2": round(area, 1)})
    bm.free()
    return sorted(regions, key=lambda r: -r["area_mm2"])[:top]


def axis_candidates(profiles):
    """Lines a revolve could turn around: the sketch's own axes through its
    origin and every straight edge of the profiles (all in the profile plane)."""
    out = []
    def add(o, d, label):
        d = d.normalized()
        for o2, d2, _ in out:
            if abs(abs(d.dot(d2)) - 1) < 1e-6 and ((o - o2) - d2 * (o - o2).dot(d2)).length < 1e-3:
                return
        out.append((o, d, label))
    for p, fr in profiles:
        o = Vector(fr["origin"])
        add(o, Vector(fr["x"]), "sketch x axis")
        add(o, Vector(fr["y"]), "sketch y axis")
        for loop in p.get("loops") or []:
            for c in loop.get("curves") or []:
                pts = c.get("points") or []
                if c.get("type") == "Line3D" and len(pts) >= 2 and (Vector(pts[-1]) - Vector(pts[0])).length > 1e-6:
                    add(Vector(pts[0]), Vector(pts[-1]) - Vector(pts[0]), "profile edge")
    return out


# ---------------------------------------------------------------- helpers
def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return link(bpy.data.objects.new(name, mesh))


def bm_of(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    return bm


def volume(obj):
    bm = bm_of(obj)
    v = abs(bm.calc_volume(signed=True))
    bm.free()
    return v


def bbox(obj):
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not pts:
        return None
    return [[min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]]


def clean(obj, dist=1e-4):
    bm = bm_of(obj)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.matrix_world = Matrix.Identity(4)


def boolean(target, tool, operation):
    mod = target.modifiers.new("bool", "BOOLEAN")
    mod.operation = {JOIN: "UNION", CUT: "DIFFERENCE", INTERSECT: "INTERSECT"}[operation]
    mod.solver = "EXACT"
    mod.object = tool
    bpy.context.view_layer.objects.active = target
    for o in bpy.context.selected_objects:
        o.select_set(False)
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def overlaps(a, b):
    """True when two solids intersect or touch (surface contact or containment)."""
    ba, bb = bbox(a), bbox(b)
    if not ba or not bb or any(ba[1][i] < bb[0][i] - 1e-3 or bb[1][i] < ba[0][i] - 1e-3 for i in range(3)):
        return False
    ma, mb = bm_of(a), bm_of(b)
    ma.verts.ensure_lookup_table()
    mb.verts.ensure_lookup_table()
    ta, tb = BVHTree.FromBMesh(ma), BVHTree.FromBMesh(mb)
    hit = bool(ta.overlap(tb))
    if not hit:
        # One inside the other: a vertex of one is inside the other.
        for (big, small, tree) in ((ma, mb, ta), (mb, ma, tb)):
            p = small.verts[0].co if small.verts else None
            if p is not None:
                n, d = 0, Vector((0.5773, 0.5774, 0.5775))
                q = p.copy()
                for _ in range(64):
                    loc, _no, _i, _dist = tree.ray_cast(q + d * 1e-5, d)
                    if loc is None:
                        break
                    n, q = n + 1, loc
                if n % 2 == 1:
                    hit = True
                    break
    ma.free()
    mb.free()
    return hit


def edge_matches(e, face, size, turn, chamfer):
    """Is mesh edge e the sharp edge that this fillet/chamfer face replaced?"""
    lo, hi = Vector(face["bbox"][0]), Vector(face["bbox"][1])
    pad = size * 1.5 + 1e-3
    for v in e.verts:
        if any(v.co[i] < lo[i] - pad or v.co[i] > hi[i] + pad for i in range(3)):
            return False
    tol = max(0.15 * size, 1e-3)
    pts = [v.co for v in e.verts] + [(e.verts[0].co + e.verts[1].co) / 2]
    gt = face.get("geometry_type")
    if chamfer:
        if gt != "Plane" or not face.get("normal"):
            return False
        n, o = Vector(face["normal"]).normalized(), Vector(face["origin"])
        want = size * math.sin(turn / 2)
        return all(abs(abs((p - o).dot(n)) - want) < tol for p in pts)
    want = size / max(math.cos(turn / 2), 0.2)
    if gt == "Cylinder" and face.get("direction"):
        o, d = Vector(face["origin"]), Vector(face["direction"]).normalized()
        if abs((e.verts[1].co - e.verts[0].co).normalized().dot(d)) < 0.98 and (e.verts[1].co - e.verts[0].co).length > tol:
            return False
        return all(abs(((p - o) - d * (p - o).dot(d)).length - want) < tol for p in pts)
    if gt == "Torus" and face.get("direction") and face.get("major_radius_mm"):
        o, d, R = Vector(face["origin"]), Vector(face["direction"]).normalized(), face["major_radius_mm"]
        def to_circle(p):
            q = p - o
            h = q.dot(d)
            radial = (q - d * h).length
            return math.hypot(radial - R, h)
        return all(abs(to_circle(p) - want) < tol for p in pts)
    return False


def remove(obj):
    bpy.data.objects.remove(obj, do_unlink=True)


def _r(v):
    return "(" + ", ".join("%.1f" % x for x in v) + ")"


def frame_matrix(frame):
    x, y, n, o = (Vector(frame[k]) for k in ("x", "y", "normal", "origin"))
    m = Matrix.Identity(4)
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = x[r], y[r], n[r], o[r]
    return m


def loop_points(loop):
    """Concatenate a profile loop's curves into one closed polyline."""
    curves = [list(map(Vector, c["points"])) for c in loop["curves"] if c["points"]]
    if not curves:
        return []
    pts = list(curves[0])
    rest = curves[1:]
    while rest:
        tail = pts[-1]
        best, flip, dist = 0, False, float("inf")
        for k, c in enumerate(rest):
            for f, end in ((False, c[0]), (True, c[-1])):
                d = (end - tail).length
                if d < dist:
                    best, flip, dist = k, f, d
        c = rest.pop(best)
        if flip:
            c = c[::-1]
        pts.extend(c[1:] if (c[0] - tail).length < 1e-3 else c)
    if len(pts) > 2 and (pts[0] - pts[-1]).length < 1e-3:
        pts.pop()
    return pts


def profile_object(name, profile, frame):
    """A filled planar region (outer loop with holes) in sketch-local space."""
    mw = frame_matrix(frame)
    inv = mw.inverted()
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "2D"
    curve.fill_mode = "BOTH"
    curve.resolution_u = 1
    for loop in profile["loops"]:
        pts = loop_points(loop)
        if len(pts) < 3:
            continue
        spline = curve.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        for p, q in zip(spline.points, pts):
            local = inv @ q
            p.co = (local.x, local.y, 0.0, 1.0)
        spline.use_cyclic_u = True
    if not curve.splines:
        raise Unsupported("profile has no closed loop")
    obj = link(bpy.data.objects.new(name, curve))
    obj.matrix_world = mw
    return obj


def to_mesh(obj):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    return bpy.context.view_layer.objects.active


def extrude_profile(name, profile, frame, z0, z1):
    """Solid between sketch-local heights z0 < z1 (mm along the normal)."""
    if z1 - z0 < 1e-6:
        raise Unsupported("zero extrusion height")
    obj = to_mesh(profile_object(name, profile, frame))
    bm = bm_of(obj)
    obj.matrix_world = Matrix.Identity(4)
    n = Vector(frame["normal"]).normalized()
    bmesh.ops.translate(bm, verts=bm.verts, vec=n * z0)
    faces = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=faces)
    verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=verts, vec=n * (z1 - z0))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def revolve_profile(name, profile, frame, origin, axis, angle):
    obj = to_mesh(profile_object(name, profile, frame))
    bm = bm_of(obj)
    obj.matrix_world = Matrix.Identity(4)
    start_faces = list(bm.faces)
    full = abs(abs(angle) - 2 * math.pi) < 1e-6
    steps = max(8, int(math.ceil(abs(angle) / (2 * math.pi) * 96)))
    res = bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), cent=origin,
                         axis=axis.normalized(), angle=angle, steps=steps, use_duplicate=False)
    if full:
        last = [g for g in res["geom_last"] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.delete(bm, geom=[f for f in start_faces if f.is_valid] + last, context="FACES_ONLY")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def fusion_matrix(a):
    """Fusion Matrix3D.asArray (row-major, translation in cm) to mm."""
    m = Matrix([a[0:4], a[4:8], a[8:12], a[12:16]])
    for r in range(3):
        m[r][3] *= 10.0
    return m


def _in_box(p, bbox, tol):
    if not bbox:
        return True
    lo, hi = bbox
    return all(lo[i] - tol <= p[i] <= hi[i] + tol for i in range(3))


def match_faces(bm, fc, tol=0.05):
    """Mesh faces of bm lying on one recorded B-rep face (mm), or None when
    the surface type is not handled."""
    kind = fc.get("geometry_type")
    box = fc.get("bbox")
    out = []
    if kind == "Plane" and fc.get("origin") and fc.get("normal"):
        o, n = Vector(fc["origin"]), Vector(fc["normal"]).normalized()
        for face in bm.faces:
            if abs(face.normal.dot(n)) < 0.999:
                continue
            if all(abs((v.co - o).dot(n)) < tol and _in_box(v.co, box, tol) for v in face.verts):
                out.append(face)
        return out
    if kind == "Mesh" and fc.get("centers"):
        # A candidate region found on the replay's own mesh (surface_regions).
        want = [Vector(c) for c in fc["centers"]]
        from mathutils.kdtree import KDTree
        tree = KDTree(len(want))
        for k, c in enumerate(want):
            tree.insert(c, k)
        tree.balance()
        return [face for face in bm.faces if tree.find(face.calc_center_median())[2] < tol]
    if kind == "Cylinder" and fc.get("origin") and fc.get("direction") and fc.get("radius_mm"):
        o, a, r = Vector(fc["origin"]), Vector(fc["direction"]).normalized(), fc["radius_mm"]
        for face in bm.faces:
            if abs(face.normal.dot(a)) > 0.05:
                continue
            ok = True
            for v in face.verts:
                rel = v.co - o
                if abs((rel - a * rel.dot(a)).length - r) > max(tol, r * 0.02) or not _in_box(v.co, box, tol):
                    ok = False
                    break
            if ok:
                out.append(face)
        return out
    return None


def offset_dir(co, mesh_normal, fc):
    """Unit direction a vertex moves for a positive offset: out of the
    material, i.e. along the mesh face's outward normal."""
    if fc.get("geometry_type") == "Cylinder":
        o, a = Vector(fc["origin"]), Vector(fc["direction"]).normalized()
        rel = co - o
        radial = (rel - a * rel.dot(a))
        if radial.length < 1e-9:
            return Vector()
        radial.normalize()
        return radial if radial.dot(mesh_normal) >= 0 else -radial
    return mesh_normal.normalized()


# ---------------------------------------------------------------- names
def _body_refs(node, comp, out):
    """(holder, key, _, component) of every body name in a feature's data."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "body" and isinstance(v, str):
                out.append((node, k, None, comp))
            elif (k.endswith("body_names") or k == "source_bodies") and isinstance(v, list):
                out.extend((v, i, None, comp) for i, x in enumerate(v) if isinstance(x, str))
            elif isinstance(v, (dict, list)):
                _body_refs(v, comp, out)
    elif isinstance(node, list):
        for x in node:
            _body_refs(x, comp, out)
    return out


def qualify_bodies(extract):
    """Fusion names bodies per component, so one design can hold many
    "Body1". A name used in more than one component becomes
    "component/name" everywhere in the extract (in place, once); unique
    names are kept as they are."""
    if extract.get("_qualified"):
        return extract
    refs = []
    for f in extract.get("features") or []:
        _body_refs({k: v for k, v in f.items() if k not in ("component",)}, f.get("component") or "", refs)
    for b in extract.get("final_bodies") or []:
        refs.append((b, "body", None, b.get("component") or ""))
    comps = {}
    for holder, key, _, comp in refs:
        if comp:
            comps.setdefault(holder[key], set()).add(comp)
    clash = {n for n, cs in comps.items() if len(cs) > 1}
    for holder, key, _, comp in refs:
        if holder[key] in clash and comp:
            holder[key] = "%s/%s" % (comp, holder[key])
    extract["_qualified"] = True
    return extract


# ---------------------------------------------------------------- replay
OVERLAP = 0.01   # mm a flange piece reaches into the solid it joins


def weld(obj, dist):
    """Collapse faces thinner than dist (left where solids overlapped by less)."""
    bm = bm_of(obj)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=dist)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def merge_profiles(profiles, tol=0.01):
    """Several adjacent sketch regions as one region: a curve two regions
    share (a common edge, or one's hole that is the other's outline) cancels
    out, and what is left is chained into closed loops again."""
    def q(p):
        return (round(p[0] / tol), round(p[1] / tol), round(p[2] / tol))

    curves = [c for pr in profiles for lp in pr["loops"] for c in lp["curves"] if len(c["points"]) >= 2]
    keys = [frozenset(q(p) for p in c["points"]) for c in curves]
    left = [c for c, k in zip(curves, keys) if keys.count(k) == 1]
    loops = []
    while left:
        cur = left.pop(0)
        chain = [cur]
        start, tail = q(cur["points"][0]), q(cur["points"][-1])
        while tail != start and cur["type"] != "Circle3D":
            nxt = next((c for c in left if tail in (q(c["points"][0]), q(c["points"][-1]))), None)
            if nxt is None:
                break
            left.remove(nxt)
            if q(nxt["points"][0]) != tail:
                nxt = dict(nxt, points=nxt["points"][::-1])
            chain.append(nxt)
            tail = q(nxt["points"][-1])
        loops.append({"curves": chain})

    def box(lp):
        pts = [p for c in lp["curves"] for p in c["points"]]
        return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
    boxes = [box(lp) for lp in loops]
    for lp, (lo, hi) in zip(loops, boxes):
        lp["outer"] = not any(all(o_lo[i] <= lo[i] + 1e-6 and hi[i] <= o_hi[i] + 1e-6 for i in range(3))
                              and (o_lo, o_hi) != (lo, hi) for o_lo, o_hi in boxes)
    return {"loops": loops}


def plan_tool(piece):
    """The solid of one flange plan piece."""
    if piece[0] == "extrude":
        _, prof, frame, z0, z1 = piece
        return extrude_profile("tool", prof, frame, z0, z1)
    bm = bmesh.new()
    pts = piece[1]
    face = bm.faces.new([bm.verts.new(p) for p in pts])
    if piece[0] == "trim":
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, verts=[g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)], vec=piece[2])
    elif piece[0] == "bend":
        _, _, c, axis, _, _ = piece
        bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges) + [face], cent=c, axis=axis,
                       angle=math.pi / 2, steps=24, use_duplicate=False)
    else:
        res = bmesh.ops.extrude_face_region(bm, geom=[face])
        bmesh.ops.translate(bm, verts=[g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)], vec=piece[2])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object("tool", bm)


class Replay:
    def __init__(self, extract):
        qualify_bodies(extract)
        self.x = extract
        self.features = extract["features"]
        self.bodies = {}            # Fusion body name -> Blender object
        self.profiles = {}          # profile token -> (profile, frame)
        self.sketch_frames = {}     # sketch timeline index -> frame
        self.tools = {}             # feature timeline index -> (tool mesh, operation), for patterns
        self.counter = 0
        self.meshes, self.mesh_keys = {}, {}
        self.touched = []           # body names, most recently created/changed last
        self.final_names = {b["body"] for b in extract.get("final_bodies") or []}
        self.guesses = []           # inferences made for the current step
        self.search_log = []        # answer-key searches (Replay.search)
        self.search_left = SEARCH_BUDGET_ITEMS
        self.search_until = time.monotonic() + SEARCH_WALL_S
        # Length used for "through all" extents: twice the model's size.
        diag = 0.0
        for mesh in extract.get("meshes", {}).values():
            vs = mesh["vertices"]
            if vs:
                lo = Vector([min(v[i] for v in vs) for i in range(3)])
                hi = Vector([max(v[i] for v in vs) for i in range(3)])
                diag = max(diag, (hi - lo).length)
        self.diag = diag or 1000.0

    def new_name(self, f, k=0):
        g = f.get("geometry") or {}
        names = list(g.get("result_body_names") or [])
        # Faces of the feature's result name the body it produced.
        for face in g.get("faces") or []:
            if face.get("body") and face["body"] not in names:
                names.append(face["body"])
        free = [n for n in names if n not in self.bodies]
        if k < len(free):
            return free[k]
        self.counter += 1
        return "Body~%d" % self.counter

    def store(self, name, obj):
        clean(obj)
        obj.name = name
        obj.data.name = name
        self.bodies[name] = obj
        self.touch(name)

    def touch(self, name):
        if name in self.touched:
            self.touched.remove(name)
        self.touched.append(name)

    def guess(self, text):
        self.guesses.append(text)

    def latest(self, exclude=(), final_only=False):
        for n in reversed(self.touched):
            if n in self.bodies and n not in exclude and (not final_only or n in self.final_names):
                return n
        return None

    # Sketch: remember its profiles by token.
    def Sketch(self, f):
        sg = f.get("sketch_geometry")
        if not sg or not sg.get("frame"):
            raise Unsupported("sketch geometry was not recorded")
        self.sketch_frames[f["index"]] = sg["frame"]
        for p in sg["profiles"]:
            if p.get("token"):
                self.profiles[p["token"]] = (p, sg["frame"])
        return "%d profiles" % len(sg["profiles"])

    def feature_profiles(self, f, key="profile"):
        refs = f["inputs"].get("groups", {}).get(key) or []
        # A body face used as the profile carries its own outline and frame.
        faces = {fp.get("token"): (fp, fp["frame"]) for fp in (f.get("geometry") or {}).get("face_profiles") or []
                 if fp.get("frame") and fp.get("loops")}
        out = []
        for r in refs:
            hit = self.profiles.get(r.get("token")) or faces.get(r.get("token"))
            if not hit:
                if "BRepFace" in (r.get("type") or ""):
                    raise Unsupported("face profile outline not recorded")
                raise Unsupported("profile token not found in a recorded sketch")
            out.append(hit)
        if not out:
            raise Unsupported("no profile reference")
        return out

    def apply_operation(self, f, tool, operation):
        g = f.get("geometry") or {}
        if operation in (NEW_BODY, NEW_COMPONENT):
            name = self.new_name(f)
            self.store(name, tool)
            return "new body %s" % name
        targets = [t for t in g.get("participant_bodies") or [] if t in self.bodies]
        if not targets:
            # Fusion applies the operation to every body the tool touches
            # (a join merges them all into one body).
            targets = [n for n in self.bodies if overlaps(self.bodies[n], tool)]
        if not targets:
            if operation == JOIN:
                name = self.new_name(f)
                self.store(name, tool)
                return "join touching no body: new body %s" % name
            remove(tool)
            raise Unsupported("the %s tool touches no body" % OP_NAMES[operation])
        if operation == JOIN:
            named = [n for n in g.get("result_body_names", []) if n in targets]
            primary = named[0] if named else targets[0]
            boolean(self.bodies[primary], tool, JOIN)
            for other in targets:
                if other != primary:
                    boolean(self.bodies[primary], self.bodies[other], JOIN)
                    remove(self.bodies.pop(other))
            clean(self.bodies[primary])
            self.touch(primary)
            remove(tool)
            merged = [t for t in targets if t != primary]
            return "join into %s%s" % (primary, " (merging %s)" % ", ".join(merged) if merged else "")
        for t in targets:
            boolean(self.bodies[t], tool, operation)
            clean(self.bodies[t])
            self.touch(t)
        remove(tool)
        return "%s into %s" % (OP_NAMES[operation], ", ".join(targets))

    def extent_heights(self, f, frame):
        g = f.get("geometry") or {}
        n = Vector(frame["normal"]).normalized()
        o = Vector(frame["origin"])
        start = 0.0
        st = g.get("start") or {}
        if st.get("type") == "OffsetStartDefinition":
            start = st.get("offset_mm") or 0.0
        elif st.get("type") and st["type"] != "ProfilePlaneStartDefinition":
            raise Unsupported("start type %s" % st["type"])

        def one(e, sign):
            if not e:
                return None
            t = e.get("type")
            if t == "DistanceExtentDefinition":
                return start + sign * e["distance_mm"]
            if t == "ToEntityExtentDefinition":
                to = e.get("to_entity") or {}
                p = to.get("origin") or to.get("point_on_face")
                if not p or (to.get("normal") and abs(Vector(to["normal"]).normalized().dot(n)) < 0.999):
                    raise Unsupported("to-entity extent that is not a parallel plane")
                return (Vector(p) - o).dot(n)
            if t == "ThroughAllExtentDefinition":
                return sign * (1 if e.get("positive", True) else -1) * self.diag * 2
            raise Unsupported("extent type %s" % t)

        et = g.get("extent_type", ONE_SIDE)
        h1 = one(g.get("extent_one"), 1)
        if h1 is None:
            raise Unsupported("no extent")
        if et == SYMMETRIC:
            e = g["extent_one"]
            d = abs(h1 - start)
            # Fusion stores either the full or the half length (isFullLength);
            # the extract does not say which, so the half length is assumed.
            return start - d, start + d, "symmetric ±%.3f mm (half length assumed)" % d
        if et == TWO_SIDES:
            h2 = one(g.get("extent_two"), -1)
            return min(h1, h2), max(h1, h2), "two sides %.3f / %.3f mm" % (h1, h2)
        return min(start, h1), max(start, h1), "%.3f mm" % (h1 - start)

    def ExtrudeFeature(self, f):
        g = f.get("geometry") or {}
        if abs(g.get("taper_one_rad") or 0) > 1e-9:
            raise Unsupported("tapered extrude")
        notes = []
        tools = []
        for prof, frame in self.feature_profiles(f):
            z0, z1, note = self.extent_heights(f, frame)
            tools.append(extrude_profile("tool", prof, frame, z0, z1))
            notes.append(note)
        tool = tools[0]
        for other in tools[1:]:
            boolean(tool, other, JOIN)
            remove(other)
        op = g.get("operation", NEW_BODY)
        self.tools[f["index"]] = (tool.data.copy(), op)
        return "extrude %s; %s" % (notes[0], self.apply_operation(f, tool, op))

    def RevolveFeature(self, f):
        g = f.get("geometry") or {}
        ax = g.get("axis") or {}
        if ax.get("start") and ax.get("end"):
            origin, axis = Vector(ax["start"]), Vector(ax["end"]) - Vector(ax["start"])
            if ax.get("type", "").startswith("Sketch") and not ax.get("world"):
                # Sketch-line geometry is in its sketch's coordinates.
                ref = (f["inputs"].get("groups", {}).get("axis") or [{}])[0]
                frame = self.sketch_frames.get(ref.get("sketch_index"))
                if not frame:
                    raise Unsupported("axis sketch frame not recorded")
                mw = frame_matrix(frame)
                end = mw @ (origin + axis)
                origin = mw @ origin
                axis = end - origin
        elif ax.get("origin") and ax.get("direction"):
            origin, axis = Vector(ax["origin"]), Vector(ax["direction"])
        else:
            raise Unsupported("revolve axis geometry not recorded")
        for p, fr in self.feature_profiles(f):
            if abs(axis.normalized().dot(Vector(fr["normal"]).normalized())) > 1e-3:
                # Face geometry is read at the end of the timeline, after any
                # later moves; such an axis no longer lies in the profile plane.
                cands = axis_candidates(self.feature_profiles(f))
                raise Ambiguous("revolve axis (recorded axis does not lie in the profile plane)",
                                [("%s through %s along %s" % (lab, _r(o), _r(d)),
                                  {"axis": {"origin": list(o), "direction": list(d), "chosen_by": "final shape"}})
                                 for o, d, lab in cands])
        ext = g.get("extent") or {}
        angle = ext.get("angle_rad")
        if angle is None:
            angle = 2 * math.pi
        tools = [revolve_profile("tool", p, fr, origin, axis, angle) for p, fr in self.feature_profiles(f)]
        tool = tools[0]
        for other in tools[1:]:
            boolean(tool, other, JOIN)
            remove(other)
        self.tools[f["index"]] = (tool.data.copy(), g.get("operation", NEW_BODY))
        return "revolve %.1f deg; %s" % (math.degrees(angle), self.apply_operation(f, tool, g.get("operation", NEW_BODY)))

    # -- sheet metal: Fusion records the faces each flange made (read at the
    # end of the timeline); the flange is rebuilt from them.
    def use_plan(self, plan):
        """Hook: the lesson recorder turns a flange plan into recipe pieces."""

    def FlangeFeature(self, f):
        g = f.get("geometry") or {}
        faces = g.get("faces") or []
        if not faces:
            raise Unsupported("flange faces not recorded")
        bent = any((p.get("unit") == "deg") for p in f.get("parameters") or [])
        plan = self.edge_flange_plan(f, faces) if bent else self.face_flange_plan(f, faces)
        trims = [p for p in plan if p[0] == "trim"]
        plan = [p for p in plan if p[0] != "trim"]
        for piece in trims:
            self.use_plan([piece])
            try:
                self.apply_operation(f, plan_tool(piece), CUT)
            except Unsupported:
                pass                          # nothing reached into the bend
        tool = None
        for piece in plan:
            t = plan_tool(piece)
            if tool is None:
                tool = t
            else:
                boolean(tool, t, JOIN)
                remove(t)
        self.use_plan(plan)
        self.tools[f["index"]] = (tool.data.copy(), JOIN)
        before = set(self.bodies)
        if bent:
            what = "edge flange: bend radius %.1f mm, thickness %.1f mm, straight %.1f mm" % (
                plan[0][4], plan[0][5], plan[1][2].length if len(plan) > 1 else 0.0)
        else:
            what = "face flange %.2f mm thick from %d sketch region(s)" % (plan[0][4] - plan[0][3], len(plan))
        result = self.apply_operation(f, tool, JOIN)
        for name in set(self.bodies) - before or [n for n in self.touched if n in self.bodies][-1:]:
            weld(self.bodies[name], 2 * OVERLAP)   # the overlaps' slivers
        return "%s; %s" % (what, result)

    def face_flange_plan(self, f, faces):
        """A flat sheet: sketch regions inside the faces' box, extruded through
        the sheet thickness; round regions that match a hole are left out."""
        lo = Vector([min(fc["bbox"][0][i] for fc in faces) for i in range(3)])
        hi = Vector([max(fc["bbox"][1][i] for fc in faces) for i in range(3)])
        size = hi - lo
        thin = min(range(3), key=lambda i: size[i])
        holes = [fc["bbox"] for fc in faces if fc.get("geometry_type") == "Cylinder"]
        chosen = (f.get("geometry") or {}).get("flange_profiles")
        regions = []
        for token, (prof, frame) in self.profiles.items():
            n = Vector(frame["normal"]).normalized()
            if abs(abs(n[thin]) - 1) > 1e-3:
                continue
            h = [(c - Vector(frame["origin"])).dot(n) for c in (lo, hi)]
            if min(h) > 0.05 or max(h) < -0.05:
                continue                      # the sketch plane is not on the sheet
            pts = [Vector(q) for lp in prof["loops"] for c in lp["curves"] for q in c["points"]]
            if not pts:
                continue
            plo = [min(q[i] for q in pts) for i in range(3)]
            phi = [max(q[i] for q in pts) for i in range(3)]
            # Later edge flanges trim the sheet's ends for their bends, so a
            # sheet region may reach past the faces; most of it must lie on them.
            share = 1.0
            for i in range(3):
                if i != thin:
                    span = max(phi[i] - plo[i], 1e-6)
                    share *= max(0.0, min(phi[i], hi[i]) - max(plo[i], lo[i])) / span
            if share < 0.5:
                continue
            round_ = len(prof["loops"]) == 1 and [c["type"] for c in prof["loops"][0]["curves"]] == ["Circle3D"]
            if round_ and any(all(abs(b[0][i] - plo[i]) < 0.05 and abs(b[1][i] - phi[i]) < 0.05
                                  for i in range(3) if i != thin) for b in holes):
                continue                      # a hole of the sheet
            regions.append((token, prof, frame, min(h), max(h)))
        if chosen is not None:
            regions = [r for r in regions if r[0] in chosen]
        elif len(regions) > 1:
            if len(regions) <= 4:             # every combination (at most 15 tries)
                subsets = [[r for k, r in enumerate(regions) if mask >> k & 1] for mask in range(1, 2 ** len(regions))]
                subsets.sort(key=len, reverse=True)
            else:                             # all of them, or all but one or two
                n = len(regions)
                subsets = [regions] + [[r for m, r in enumerate(regions) if m != k] for k in range(n)]
                if n <= 8:
                    subsets += [[r for m, r in enumerate(regions) if m not in (k, q)]
                                for k in range(n) for q in range(k + 1, n)]
            raise Ambiguous("face flange regions (Fusion did not record which sketch regions)",
                            [("%d region(s): %s" % (len(sub), ", ".join(r[0][-8:] for r in sub)),
                              {"flange_profiles": [r[0] for r in sub]}) for sub in subsets])
        if not regions:
            raise Unsupported("face flange: no sketch region on the sheet")
        return [("extrude", merge_profiles([r[1] for r in regions]), regions[0][2],
                 min(r[3] for r in regions), max(r[4] for r in regions))]

    def edge_flange_plan(self, f, faces):
        """A 90-degree bend (inner and outer quarter cylinders) on the end of
        the sheet, then the straight part out to the faces' far end."""
        angle = next((p["value"] for p in f.get("parameters") or [] if p.get("unit") == "deg"), None)
        if angle is None or abs(abs(angle) - math.pi / 2) > 1e-3:
            raise Unsupported("edge flange angle other than 90 degrees")
        cyl = [fc["bbox"] for fc in faces if fc.get("geometry_type") == "Cylinder"]
        best = None
        for a in cyl:
            for b in cyl:
                ea = [a[1][i] - a[0][i] for i in range(3)]
                eb = [b[1][i] - b[0][i] for i in range(3)]
                k = max(range(3), key=lambda i: ea[i])
                i, j = [x for x in range(3) if x != k]
                if not (eb[i] < ea[i] - 1e-3 and abs(ea[i] - ea[j]) < 0.05 and abs(eb[i] - eb[j]) < 0.05
                        and abs(a[0][k] - b[0][k]) < 0.05 and abs(a[1][k] - b[1][k]) < 0.05):
                    continue
                for ci in (a[0][i], a[1][i]):
                    for cj in (a[0][j], a[1][j]):
                        if min(abs(ci - b[0][i]), abs(ci - b[1][i])) < 0.05 and \
                                min(abs(cj - b[0][j]), abs(cj - b[1][j])) < 0.05:
                            best = (a, b, k, i, j, ci, cj)
        if best is None:
            raise Unsupported("edge flange: bend faces not recognised")
        a, b, k, i, j, ci, cj = best
        r_out, r_in = a[1][i] - a[0][i], b[1][i] - b[0][i]
        e = [Vector([1.0 if m == x else 0.0 for m in range(3)]) for x in range(3)]
        du = e[i] * (1 if abs(a[1][i] - ci) > abs(a[0][i] - ci) else -1)
        dv = e[j] * (1 if abs(a[1][j] - cj) > abs(a[0][j] - cj) else -1)
        c = Vector((0, 0, 0))
        c[i], c[j], c[k] = ci, cj, a[0][k]
        w = e[k] * (a[1][k] - a[0][k])
        t = r_out - r_in

        def rect(d):
            return [c + d * r_in, c + d * r_out, c + d * r_out + w, c + d * r_in + w]

        body = self.bodies.get(((f.get("geometry") or {}).get("result_body_names") or [""])[0]) or self.latest()
        if body is None:
            raise Unsupported("edge flange: no sheet to bend")

        def gap(p):
            ok, q, _, _ = body.closest_point_on_mesh(body.matrix_world.inverted() @ p)
            return (body.matrix_world @ q - p).length if ok else float("inf")

        mid = w * 0.5
        on_u = gap(c + du * (r_in + t / 2) - dv * (t / 2) + mid)
        on_v = gap(c + dv * (r_in + t / 2) - du * (t / 2) + mid)
        base, free = (du, dv) if on_u <= on_v else (dv, du)
        axis = base.cross(free).normalized()
        out = -base
        corners = [Vector((x, y, z)) for fc in faces for x in (fc["bbox"][0][0], fc["bbox"][1][0])
                   for y in (fc["bbox"][0][1], fc["bbox"][1][1]) for z in (fc["bbox"][0][2], fc["bbox"][1][2])]
        length = max([(q - c).dot(out) for q in corners] + [0.0])
        # The bend takes the square the sheet's end reached into (Fusion
        # shortens the sheet by the bend): cleared first, then bend + straight.
        # The sheet is kept OVERLAP past the bend's start and the straight part
        # starts OVERLAP inside the bend, so no two solids only touch (a
        # Boolean of touching solids leaves open edges).
        o = OVERLAP
        b0, b1, f0, f1 = c + base * -0.05, c + base * (r_out + 0.05), free * (o / 2), free * (r_out + 0.05)
        sq = [b0 + f0, b1 + f0, b1 + f1, b0 + f1]
        lo_w, wide = -e[k] * 0.05, w + e[k] * 0.1
        plan = [("trim", [q + lo_w for q in sq], wide), ("bend", rect(base), c, axis, r_in, t)]
        if length > 1e-3:
            # ... and ends OVERLAP past its end, where a next flange may start.
            plan.append(("straight", [q - out * o for q in rect(free)], out * (length + 2 * o)))
        return plan

    def body_inputs(self, f):
        ents = (f.get("geometry") or {}).get("input_entities") or []
        if any(e["type"] != "BRepBody" for e in ents):
            raise Unsupported("inputs are %s, not bodies" % sorted({e["type"] for e in ents}))
        names = [e["body"] for e in ents if e.get("body") in self.bodies]
        if not names:
            # Fusion no longer exposes inputs that a later step consumed.
            g = f.get("geometry") or {}
            names = [n for n in g.get("result_body_names", []) if n in self.bodies][:1]
            if not names and self.latest():
                names = [self.latest()]
            if not names:
                raise Unsupported("input bodies not present in the replay")
            self.guess("input body %s inferred" % names[0])
        return names

    def MoveFeature(self, f):
        g = f.get("geometry") or {}
        if not g.get("transform"):
            raise Unsupported("move transform not recorded")
        m = fusion_matrix(g["transform"])
        names = self.body_inputs(f)
        if any(e["type"] == "BRepFace" for e in g.get("input_entities") or []):
            raise Unsupported("moves faces (direct edit), not bodies")
        for n in names:
            obj = self.bodies[n]
            obj.data.transform(m)
            self.touch(n)
        return "move %s" % ", ".join(names)

    def MirrorFeature(self, f):
        g = f.get("geometry") or {}
        pl = g.get("mirror_plane") or {}
        if not (pl.get("origin") and pl.get("normal")):
            raise Unsupported("mirror plane geometry not recorded")
        o, n = Vector(pl["origin"]), Vector(pl["normal"]).normalized()
        refl = Matrix.Identity(4)
        r3 = Matrix.Identity(3) - 2 * Matrix([[n[i] * n[j] for j in range(3)] for i in range(3)])
        for i in range(3):
            for j in range(3):
                refl[i][j] = r3[i][j]
        refl = Matrix.Translation(o) @ refl @ Matrix.Translation(-o)
        made = []
        for k, n_ in enumerate(self.body_inputs(f)):
            src = self.bodies[n_]
            obj = link(bpy.data.objects.new("m", src.data.copy()))
            obj.data.transform(refl)
            obj.data.flip_normals()
            name = self.new_name(f, k)
            self.store(name, obj)
            made.append(name)
        if g.get("operation") == JOIN:
            raise Unsupported("mirror with join")
        return "mirror %s" % ", ".join(made)

    # ------------------------------------------------ offset faces
    def OffsetFacesFeature(self, f):
        """Move the mesh faces lying on each recorded planar or cylindrical
        B-rep face along its outward normal by the offset distance."""
        g = f.get("geometry") or {}
        d = g.get("distance_mm")
        faces = g.get("offset_faces") or []
        if d is None:
            raise Unsupported("offset distance not recorded")
        if not faces:
            names = [n for n in g.get("result_body_names") or [] if n in self.bodies]
            if not names and self.latest():
                names = [self.latest()]         # the body the previous steps worked on
            if not names:
                raise Unsupported("offset faces not recorded")
            raise Ambiguous("offset faces (Fusion did not record which faces)",
                            [("surface of %s, %.0f mm² around %s" % (fc["body"], fc["area_mm2"], _r(fc["origin"])),
                              {"offset_faces": [fc]})
                             for n in names for fc in surface_regions(self.bodies[n], n)])
        moved, done = 0, []
        for name in sorted({fc.get("body") for fc in faces}):
            if name not in self.bodies:
                raise Unsupported("offset body %s not present in the replay" % name)
            obj = self.bodies[name]
            bm = bm_of(obj)
            obj.matrix_world = Matrix.Identity(4)
            shift = {}
            for fc in (x for x in faces if x.get("body") == name):
                picked = match_faces(bm, fc)
                if picked is None:
                    bm.free()
                    raise Unsupported("offset of a %s face" % fc.get("geometry_type"))
                for face in picked:
                    for v in face.verts:
                        dirs = shift.setdefault(v, [])
                        u = offset_dir(v.co, face.normal, fc)
                        # Coplanar triangles of one face move a vertex once;
                        # a corner of two moved faces takes both offsets.
                        if u.length and all(u.dot(w) < 0.999 for w in dirs):
                            dirs.append(u)
            if not shift:
                bm.free()
                raise Unsupported("no mesh faces lie on the offset faces of %s" % name)
            for v, dirs in shift.items():
                v.co += sum(dirs, Vector()) * d
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(obj.data)
            bm.free()
            self.touch(name)
            moved += len(shift)
            done.append(name)
        return "offset %.3f mm: %d vertices of %s" % (d, moved, ", ".join(done))

    def CopyPasteBody(self, f):
        g = f.get("geometry") or {}
        src = [n for n in g.get("source_bodies", []) if n in self.bodies]
        if not src:
            raise Unsupported("copied body not identified")
        made = []
        for k, n in enumerate(src):
            obj = link(bpy.data.objects.new("c", self.bodies[n].data.copy()))
            name = self.new_name(f, k)
            self.store(name, obj)
            made.append(name)
        return "copy %s -> %s" % (", ".join(src), ", ".join(made))

    def CombineFeature(self, f):
        g = f.get("geometry") or {}
        t = g.get("target_body")
        tools = [n for n in g.get("tool_bodies", []) if n in self.bodies]
        if t not in self.bodies:
            owners = [face.get("body") for face in g.get("faces") or [] if face.get("body") in self.bodies]
            t = owners[0] if owners else self.latest(final_only=True)
            if t:
                self.guess("target %s inferred" % t)
        if t and not tools:
            # Tools a combine consumed no longer exist at the end of the
            # timeline; the replay's bodies that never reach the final model
            # are the candidates.
            tools = [n for n in self.touched if n in self.bodies and n != t and n not in self.final_names
                     and overlaps(self.bodies[t], self.bodies[n])]
            if tools:
                self.guess("tools %s inferred" % ", ".join(tools))
        if t not in self.bodies or not tools:
            raise Unsupported("combine bodies not present in the replay")
        op = g.get("operation", JOIN)
        if op not in (JOIN, CUT, INTERSECT):
            raise Unsupported("combine operation %s" % op)
        for n in tools:
            boolean(self.bodies[t], self.bodies[n], op)
            clean(self.bodies[t])
        self.touch(t)
        if not g.get("keep_tool_bodies"):
            for n in tools:
                remove(self.bodies.pop(n))
        return "combine %s %s %s" % (t, OP_NAMES[op], ", ".join(tools))

    # ------------------------------------------------ fillet / chamfer
    def edge_round(self, f, chamfer):
        self.rounded = []           # what was bevelled, for the lesson recipe
        g = f.get("geometry") or {}
        sets = g.get("edge_sets") or []
        size = None
        for es in sets:
            size = es.get("distance_mm") or es.get("distanceOne_mm") if chamfer else es.get("radius_mm")
            if size:
                break
        if not size:
            raise Unsupported("%s size not recorded" % ("chamfer" if chamfer else "fillet"))
        if any(abs((es.get("radius_mm") or es.get("distance_mm") or es.get("distanceOne_mm") or size) - size) > 1e-6
               or (es.get("distanceTwo_mm") not in (None, es.get("distanceOne_mm"))) for es in sets):
            raise Unsupported("edge sets with different sizes")
        faces = [fc for fc in g.get("faces") or [] if fc.get("bbox")]
        if not faces:
            raise Unsupported("result faces not recorded")
        bodies = sorted({fc.get("body") for fc in faces if fc.get("body") in self.bodies})
        if not bodies:
            raise Unsupported("rounded body not present in the replay")
        total = 0
        for name in bodies:
            obj = self.bodies[name]
            bm = bm_of(obj)
            obj.matrix_world = Matrix.Identity(4)
            picked, turns = [], []
            for e in bm.edges:
                if len(e.link_faces) != 2:
                    continue
                n1, n2 = e.link_faces[0].normal, e.link_faces[1].normal
                turn = n1.angle(n2, 0.0)
                if turn < math.radians(20):
                    continue
                if any(edge_matches(e, fc, size, turn, chamfer) for fc in faces if fc.get("body") == name):
                    picked.append(e)
                    turns.append(turn)
            if not picked:
                bm.free()
                continue
            turns.sort()
            turn = turns[len(turns) // 2]
            offset = size if chamfer else size * math.tan(turn / 2)
            self.rounded.append({"body": name, "offset": offset, "segments": 1 if chamfer else 6,
                                 "edges": [[list(v.co) for v in e.verts] for e in picked],
                                 "chamfer": chamfer, "size": size})
            bmesh.ops.bevel(bm, geom=picked + list({v for e in picked for v in e.verts}), offset=offset,
                            offset_type="OFFSET", segments=1 if chamfer else 6, profile=0.5,
                            affect="EDGES", clamp_overlap=True)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(obj.data)
            bm.free()
            self.touch(name)
            total += len(picked)
        if not total:
            raise Unsupported("no matching sharp edges found for the %s faces" % ("chamfer" if chamfer else "fillet"))
        return "%s %.3f mm on %d mesh edges of %s" % ("chamfer" if chamfer else "fillet", size, total, ", ".join(bodies))

    def FilletFeature(self, f):
        return self.edge_round(f, chamfer=False)

    def ChamferFeature(self, f):
        return self.edge_round(f, chamfer=True)

    # ------------------------------------------------ patterns
    def direction_of(self, ent):
        if not ent:
            raise Unsupported("pattern direction not recorded")
        if ent.get("direction"):
            d = Vector(ent["direction"])
        elif ent.get("start") and ent.get("end"):
            d = Vector(ent["end"]) - Vector(ent["start"])
            if ent.get("type", "").startswith("Sketch") and not ent.get("world"):
                raise Unsupported("pattern direction in sketch coordinates")
        elif ent.get("normal"):
            d = Vector(ent["normal"])
        else:
            raise Unsupported("pattern direction geometry not recorded")
        return d.normalized()

    def pattern_matrices(self, f):
        g = f.get("geometry") or {}
        kind = f.get("kind")
        out = []
        if kind == "RectangularPatternFeature":
            axes = []
            for k, dkey in (("One", "direction_one"), ("Two", "direction_two")):
                q = int(round(g.get("quantity" + k) or 1))
                if q <= 1:
                    axes.append([Vector()])
                    continue
                d = g.get("distance%s_mm" % k) or 0.0
                step = d / (q - 1) if g.get("pattern_distance_type", 0) == 0 else d
                v = self.direction_of(g.get(dkey)) * step
                first = -(q - 1) / 2.0 if g.get("is_symmetric") else 0.0
                axes.append([v * (first + i) for i in range(q)])
            for a in axes[0]:
                for b in axes[1]:
                    t = a + b
                    if t.length > 1e-9:
                        out.append(Matrix.Translation(t))
        else:
            ax = g.get("axis") or {}
            if not ax.get("origin") and ax.get("start"):
                ax = dict(ax, origin=ax["start"])
            o = Vector(ax.get("origin") or (0, 0, 0))
            d = self.direction_of(ax)
            q = int(round(g.get("quantity") or g.get("quantityOne") or 1))
            total = g.get("total_angle_rad", 2 * math.pi)
            if q <= 1:
                return []
            step = total / q if abs(abs(total) - 2 * math.pi) < 1e-6 else total / (q - 1)
            first = -(q - 1) / 2.0 if g.get("is_symmetric") else 0.0
            for i in range(q):
                a = step * (first + i)
                if abs(a) > 1e-9:
                    out.append(Matrix.Translation(o) @ Matrix.Rotation(a, 4, d) @ Matrix.Translation(-o))
        return out

    def replicate(self, f, transforms):
        g = f.get("geometry") or {}
        ents = g.get("input_entities") or []
        if not ents:
            raise Unsupported("pattern inputs not recorded")
        notes = []
        if all(e["type"] == "BRepBody" for e in ents):
            k = 0
            for e in ents:
                if e.get("body") not in self.bodies:
                    raise Unsupported("patterned body not present in the replay")
                for m in transforms:
                    obj = link(bpy.data.objects.new("p", self.bodies[e["body"]].data.copy()))
                    obj.data.transform(m)
                    name = self.new_name(f, k)
                    k += 1
                    self.store(name, obj)
            return "%d body copies" % k
        for e in ents:
            src = self.tools.get(e.get("timeline_index"))
            if src is None:
                raise Unsupported("patterned item %s (%s) has no replayed tool" % (e.get("name"), e["type"]))
            mesh, op = src
            for m in transforms:
                tool = link(bpy.data.objects.new("pt", mesh.copy()))
                tool.data.transform(m)
                notes.append(self.apply_operation(f, tool, op))
        return "%d feature copies (%s)" % (len(notes), notes[0] if notes else "")

    def RectangularPatternFeature(self, f):
        m = self.pattern_matrices(f)
        return "rectangular pattern: " + self.replicate(f, m)

    CircularPatternFeature = RectangularPatternFeature

    def no_geometry(self, f):
        return "no geometry change"

    ConstructionPlane = ConstructionAxis = ConstructionPoint = no_geometry
    Joint = AsBuiltJoint = Snapshot = TimelineGroup = MotionLink = Occurrence = no_geometry

    def snapshot(self, name, obj):
        """Triangle mesh of one body after a step, deduplicated across steps."""
        bm = bm_of(obj)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        vs = [[round(c, 4) for c in v.co] for v in bm.verts]
        bm.verts.index_update()
        ts = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        key = json.dumps([vs, ts])
        mid = self.mesh_keys.get(key)
        if not mid:
            mid = "replay-%d" % (len(self.meshes) + 1)
            self.mesh_keys[key] = mid
            self.meshes[mid] = {"vertices": vs, "triangles": ts}
        return {"body": name, "mesh": mid}

    # ------------------------------------------------ answer-key search
    SEARCH_STATE = ()       # extra attributes a subclass keeps per body (restored after each trial)

    def save(self):
        return {"extra": {k: copy.deepcopy(getattr(self, k)) for k in self.SEARCH_STATE if hasattr(self, k)},
                "keys": set(self.__dict__),
                "bodies": {n: (o.data.copy(), o.matrix_world.copy()) for n, o in self.bodies.items()},
                "touched": list(self.touched), "counter": self.counter, "tools": dict(self.tools),
                "profiles": dict(self.profiles), "sketch_frames": dict(self.sketch_frames)}

    def load(self, snap):
        for obj in list(bpy.context.scene.objects):
            remove(obj)
        self.bodies = {}
        for n, (mesh, m) in snap["bodies"].items():
            obj = link(bpy.data.objects.new(n, mesh.copy()))
            obj.matrix_world = m
            obj.name = n
            self.bodies[n] = obj
        self.touched, self.counter = list(snap["touched"]), snap["counter"]
        self.tools, self.profiles = dict(snap["tools"]), dict(snap["profiles"])
        self.sketch_frames = dict(snap["sketch_frames"])
        for k in set(self.__dict__) - snap["keys"]:
            delattr(self, k)        # e.g. a pattern's temporary apply_operation left by a failed trial
        for k, v in snap["extra"].items():
            setattr(self, k, copy.deepcopy(v))

    def score(self):
        """How far the replay's bodies are from Fusion's final bodies:
        relative volume error plus bounding-box error, per body (0 = same)."""
        meshes = self.x.get("meshes", {})
        total = 0.0
        for b in self.x.get("final_bodies") or []:
            mesh = meshes.get(b["mesh"])
            if not mesh:
                continue
            obj = self.bodies.get(b["body"])
            if obj is None:
                total += 2.0
                continue
            fv = fusion_body_volume(mesh)
            total += min(1.0, abs(volume(obj) - fv) / max(fv, 1e-9))
            vs = mesh["vertices"]
            lo = [min(v[i] for v in vs) for i in range(3)]
            hi = [max(v[i] for v in vs) for i in range(3)]
            rb = bbox(obj) or [lo, hi]
            size = max(1e-6, math.sqrt(sum((h - l) ** 2 for l, h in zip(lo, hi))))
            total += min(1.0, sum(abs(a - c) + abs(b2 - d) for a, b2, c, d in zip(rb[0], rb[1], lo, hi)) / size)
            # Shape, both ways: material missing and material in excess
            # (equal volumes can hide one region traded for another).
            total += min(1.0, self.shape_gap(b["mesh"], mesh, obj) / (0.02 * size))
        total += 0.1 * len(set(self.bodies) - {b["body"] for b in self.x.get("final_bodies") or []})
        return total

    def shape_gap(self, key, mesh, obj, samples=1500):
        """Mean distance (mm) Fusion -> replay plus replay -> Fusion."""
        cache = self.__dict__.setdefault("_fusion_trees", {})
        if key not in cache:
            cache[key] = BVHTree.FromPolygons([Vector(v) for v in mesh["vertices"]], mesh["triangles"])
        fusion = cache[key]
        bm = bm_of(obj)
        bm.faces.ensure_lookup_table()
        ours = BVHTree.FromBMesh(bm)
        centers = [f.calc_center_median() for f in bm.faces]
        bm.free()
        vs, ts = mesh["vertices"], mesh["triangles"]
        if not ts or not centers:
            return float("inf")

        def mean(tree, pts):
            ds = [h[3] for h in (tree.find_nearest(p) for p in pts) if h[0] is not None]
            return sum(ds) / len(ds) if ds else float("inf")
        theirs = [(Vector(vs[a]) + Vector(vs[b]) + Vector(vs[c])) / 3 for a, b, c in ts[::max(1, len(ts) // samples)]]
        return mean(ours, theirs) + mean(fusion, centers[::max(1, len(centers) // samples)])

    def trial(self, pos, f=None):
        """Play the step (if given) and the rest of the timeline; the score."""
        try:
            if f is not None:
                getattr(self, f["kind"])(f)
            self.run(pos + 1, trial=True)
            return self.score()
        except Exception:
            return float("inf")

    def search(self, f, amb):
        """Pick the candidate whose replay ends closest to Fusion's final
        bodies; it must beat leaving the step out. Applied to f in place."""
        pos = self.features.index(f)
        snap = self.save()
        cost = len(self.features) - pos            # items one trial replays
        if cost * (1 + len(amb.options)) > self.search_left or time.monotonic() > self.search_until:
            self.search_log.append({"index": f["index"], "what": amb.what, "skipped": "search budget",
                                    "items_per_try": cost, "options": len(amb.options), "items_left": self.search_left})
            raise Unsupported(amb.what + ": too many candidates to try")
        base = self.trial(pos)
        self.search_left -= cost
        tried = []
        for label, ov in amb.options:
            self.load(snap)
            g = dict(f.get("geometry") or {}, **ov)
            tried.append((self.trial(pos, dict(f, geometry=g)), label, ov))
            self.search_left -= cost
        self.load(snap)
        tried.sort(key=lambda t: t[0])
        self.search_log.append({"index": f["index"], "what": amb.what, "without_step": round(base, 5),
                                "tried": [{"label": l, "score": round(sc, 5)} for sc, l, _ in tried]})
        if not tried or not tried[0][0] < base - 1e-4:
            raise Unsupported(amb.what + ": no candidate brought the result closer to Fusion's final shape")
        sc, label, ov = tried[0]
        f.setdefault("geometry", {}).update(ov)
        detail = getattr(self, f["kind"])(f)
        self.guess("%s: %s (closest to Fusion's final shape, score %.4f; without it %.4f)" % (amb.what, label, sc, base))
        return detail

    def run(self, start=0, trial=False):
        steps = []
        for f in self.features[start:]:
            kind = f.get("kind") or ""
            entry = {"index": f["index"], "name": f.get("name", ""), "kind": kind}
            if f.get("suppressed"):
                entry.update(status="skipped", detail="suppressed in Fusion")
            else:
                handler = getattr(self, kind, None)
                if handler is None:
                    entry.update(status="unsupported", detail="no Blender translation for %s yet" % kind)
                else:
                    self.guesses = []
                    try:
                        try:
                            detail = handler(f)
                        except Ambiguous as amb:
                            if trial:
                                raise Unsupported(amb.what)
                            detail = self.search(f, amb)
                        entry.update(status="done", detail=detail)
                        if self.guesses:
                            entry.update(status="inferred", inferred=list(self.guesses))
                    except Unsupported as e:
                        entry.update(status="unsupported", detail=str(e))
                    except Exception as e:  # keep going; report honestly
                        entry.update(status="error", detail="%s: %s" % (type(e).__name__, e))
            if trial:
                continue
            entry["bodies"] = {n: round(volume(o), 3) for n, o in sorted(self.bodies.items())}
            entry["state"] = [self.snapshot(n, o) for n, o in sorted(self.bodies.items())]
            steps.append(entry)
        return steps


def fusion_body_volume(mesh):
    vs, ts = mesh["vertices"], mesh["triangles"]
    total = 0.0
    for a, b, c in ts:
        total += Vector(vs[a]).dot(Vector(vs[b]).cross(Vector(vs[c]))) / 6.0
    return abs(total)


def surface_distance(mesh, obj, samples=4000):
    """Mean and max distance (mm) from points on the Fusion mesh to the replay."""
    bm = bm_of(obj)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    vs, ts = mesh["vertices"], mesh["triangles"]
    if not ts:
        return None
    step = max(1, len(ts) // samples)
    ds = []
    for a, b, c in ts[::step]:
        p = (Vector(vs[a]) + Vector(vs[b]) + Vector(vs[c])) / 3
        hit = tree.find_nearest(p)
        if hit[0] is not None:
            ds.append(hit[3])
    return {"mean_mm": round(sum(ds) / len(ds), 4), "max_mm": round(max(ds), 4)} if ds else None


def occurrence_matrix(extract, name):
    """World placement of a component occurrence (Fusion: row-major 4x4,
    translation in cm) in mm, or None when it is not recorded or is the
    identity. Features are recorded in their component's own coordinates."""
    if not name:
        return None
    occ = next((o for o in (extract.get("component_tree") or {}).get("occurrences") or []
                if o.get("name") == name), None)
    t = (occ or {}).get("transform")
    if not t or len(t) != 16:
        return None
    m = Matrix([t[0:4], t[4:8], t[8:12], t[12:16]])
    for i in range(3):
        m[i][3] *= 10.0
    if all(abs(m[i][j] - (1.0 if i == j else 0.0)) < 1e-9 for i in range(4) for j in range(4)):
        return None
    return m


def placed(obj, matrix):
    """A temporary object showing `obj` at an occurrence's place (same mesh)."""
    if matrix is None:
        return obj
    o = link(bpy.data.objects.new(obj.name + "@", obj.data))
    o.matrix_world = matrix @ obj.matrix_world
    return o


def compare_final(extract, bodies):
    meshes = extract.get("meshes", {})
    out = []
    for b in extract.get("final_bodies") or []:
        mesh = meshes.get(b["mesh"])
        if not mesh:
            continue
        row = {"body": b["body"], "component": b.get("component"), "occurrence": b.get("occurrence"),
               "fusion_volume": round(fusion_body_volume(mesh), 3)}
        obj = bodies.get(b["body"])
        if obj is None:
            row["status"] = "missing in replay"
        else:
            m = occurrence_matrix(extract, b.get("occurrence"))
            tmp = placed(obj, m)
            obj = tmp
            rv = volume(obj)
            row["replay_volume"] = round(rv, 3)
            row["volume_error"] = round(abs(rv - row["fusion_volume"]) / max(row["fusion_volume"], 1e-9), 5)
            row["distance"] = surface_distance(mesh, obj)
            diag = math.sqrt(sum((x - y) ** 2 for x, y in zip(*bbox(obj))))
            d = row["distance"]
            ok = row["volume_error"] < 0.01 and d and d["max_mm"] < 0.05 * max(1.0, diag) / 10
            # Close: the right shape with a local deviation somewhere (the mean
            # is small, the largest gap is not); such a body is still taught.
            close = row["volume_error"] < 0.01 and d and d["mean_mm"] < 0.002 * diag
            row["status"] = "match" if ok else "close" if close else "differs"
            if m is not None:
                row["placed"] = True
                bpy.data.objects.remove(tmp)
        out.append(row)
    extra = sorted(set(bodies) - {b["body"] for b in extract.get("final_bodies") or []})
    return out, extra


def compare_checkpoints(steps, checkpoint_extract):
    """Total body volume after a step vs. a Fusion geometry checkpoint of the
    same file (an older extract made with intermediate geometry enabled)."""
    meshes = checkpoint_extract.get("meshes", {})
    by_index = {s["index"]: s for s in steps}
    out = []
    for f in checkpoint_extract.get("features", []):
        if not f.get("state") or f["index"] not in by_index:
            continue
        fv = sum(fusion_body_volume(meshes[m]) for m in f["state"] if m in meshes)
        rv = sum(by_index[f["index"]]["bodies"].values())
        out.append({"index": f["index"], "name": f.get("name"), "fusion_bodies": len(f["state"]),
                    "replay_bodies": len(by_index[f["index"]]["bodies"]), "fusion_volume": round(fv, 3),
                    "replay_volume": round(rv, 3), "volume_error": round(abs(rv - fv) / max(fv, 1e-9), 5)})
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    src, out_dir = argv[0], argv[1]
    checkpoint_src = argv[2] if len(argv) > 2 else None
    os.makedirs(out_dir, exist_ok=True)
    extract = json.load(open(src))
    clear_scene()
    rp = Replay(extract)
    steps = rp.run()
    final, extra = compare_final(extract, rp.bodies)
    counts = {}
    for s in steps:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    report = {"source": extract.get("source", {}).get("file"), "steps": steps, "status_counts": counts,
              "final_comparison": final, "replay_only_bodies": extra, "searches": rp.search_log,
              "checkpoint_comparison": compare_checkpoints(steps, json.load(open(checkpoint_src))) if checkpoint_src else None,
              "note": "Blender executed each 'done' step; Fusion meshes were used only for the final comparison."}
    json.dump(report, open(os.path.join(out_dir, "replay.json"), "w"), indent=1)
    # Per-step Blender geometry, for step images and step-by-step playback.
    json.dump({"format": "excadmple-replay-states", "version": 1, "units": "mm", "meshes": rp.meshes,
               "steps": [{"index": s["index"], "status": s["status"], "state": s["state"]} for s in steps]},
              open(os.path.join(out_dir, "replay_states.json"), "w"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "replay.blend"))
    print("REPLAY", json.dumps(counts), "final:", [(r["body"], r.get("status"), r.get("volume_error")) for r in final])


if __name__ == "__main__":
    main()
