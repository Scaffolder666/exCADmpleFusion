"""Build one Fusion body in Blender from a modeling plan, and check it.

Run inside Blender:
    blender -b --factory-startup --python plan_exec.py -- extract.json plan.json out.json

The plan (written by the AI planner, see plan_prompt.md) names features and the
faces of the final Fusion body that explain them. It never gives a number:
every axis, height, radius and outline is read here from those faces, or from
the body's own cross-section. Each feature is built with Blender operations
(filled outline + extrude, spin, cylinder, Boolean, bevel), and the result is
compared with Fusion's final mesh of the body by point sampling.

Plan: {"body": "...", "intent": "...", "features": [...], "not_covered": [...]}
Feature kinds (op "add" or "cut"):
  extrude   direction_face (plane normal or cylinder axis); from_face/to_face
            (planes across the direction; leave out to go through the body);
            profile: profile_face (a plane: the body's outline just inside it),
            or the body's section at section_at / half-way between
            section_between / by default half-way between from and to;
            within_faces limits the profile to those faces' box. For a cut the
            profile is the empty space inside within_faces at that section.
  revolve   axis_face (cylinder, cone or torus); the body's half-section
            (optionally between from_face and to_face, on the side of
            half_plane_face) turned once; or profile_face turned until it
            reaches the plane to_face.
  cylinder  face (a cylinder gives radius and axis); from_face/to_face, the
            face's own length, or through: true.
  fillet    faces (rounded faces: cylinders, tori); radius from the first.
  chamfer   faces (flat chamfer faces); distance from the face's width.
The output lists, per feature, whether it was built and the remaining
difference, the faces near the largest remaining differences (feedback for a
retry), and the Blender mesh after each feature.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import CUT, JOIN, boolean, bm_of, bbox, clean, clear_scene, edge_matches, link, mesh_object, remove, volume  # noqa: E402


class PlanError(Exception):
    pass


ROUND = ("Cylinder", "Torus", "Sphere")


def V(p):
    return Vector(p)


def perpendicular(d):
    u = d.cross(Vector((1, 0, 0)))
    if u.length < 0.1:
        u = d.cross(Vector((0, 1, 0)))
    return u.normalized()


def plane_loop(centre, n, size):
    u = perpendicular(n)
    w = n.cross(u)
    return [centre + size * (a * u + b * w) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def filled(name, loops, normal):
    """A planar region from closed loops (scanfill: nested loops make holes)."""
    bm = bmesh.new()
    edges = []
    for loop in loops:
        vs = [bm.verts.new(p) for p in loop]
        edges += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges, normal=normal)
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    if not bm.faces:
        bm.free()
        raise PlanError("the profile is empty")
    return mesh_object(name, bm)


def prism(name, loops, d, shift, length):
    """Extrude the region of `loops` by `length` along d after moving it by `shift`."""
    obj = filled(name, loops, d)
    bm = bm_of(obj)
    obj.matrix_world = Matrix.Identity(4)
    if length < 0:
        shift, length = shift + length, -length
    if length < 1e-6:
        bm.free()
        remove(obj)
        raise PlanError("zero height")
    bmesh.ops.translate(bm, verts=bm.verts, vec=d * shift)
    res = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    bmesh.ops.translate(bm, verts=[g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)], vec=d * length)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def depth_of(loop, loops, n):
    """How many other loops enclose this one (projected along n)."""
    u = perpendicular(n)
    w = n.cross(u)
    p = loop[0]
    px, py = p.dot(u), p.dot(w)
    depth = 0
    for other in loops:
        if other is loop:
            continue
        inside = False
        pts = [(q.dot(u), q.dot(w)) for q in other]
        for i in range(len(pts)):
            (x1, y1), (x2, y2) = pts[i], pts[i - 1]
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
        depth += inside
    return depth


class Body:
    def __init__(self, extract, name):
        row = next((b for b in extract.get("final_bodies") or [] if b.get("body") == name), None)
        if row is None:
            raise PlanError("no final body named %r" % name)
        if not row.get("faces"):
            raise PlanError("this extract has no face list for %r (re-read the model)" % name)
        mesh = extract["meshes"][row["mesh"]]
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in mesh["vertices"]]
        for t in mesh["triangles"]:
            try:
                bm.faces.new([vs[i] for i in t])
            except ValueError:
                pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self.target = mesh_object("target", bm)
        self.target.hide_set(True)
        self.faces = row["faces"]
        lo, hi = bbox(self.target)
        self.lo, self.hi = Vector(lo), Vector(hi)
        self.span = max(self.hi - self.lo)
        self.name = name

    def face(self, i):
        if not isinstance(i, int) or not 0 <= i < len(self.faces):
            raise PlanError("no face %r (the body has faces 0-%d)" % (i, len(self.faces) - 1))
        return self.faces[i]

    def axis(self, i):
        f = self.face(i)
        d = f.get("normal") if f.get("geometry_type") == "Plane" else f.get("direction")
        if not d:
            raise PlanError("face %d (%s) gives no direction" % (i, f.get("geometry_type")))
        return V(d).normalized(), V(f.get("origin") or self.centre())

    def face_point(self, i):
        f = self.face(i)
        if f.get("point_on_face"):
            return V(f["point_on_face"])
        lo, hi = self.face_box([i], 0)
        return (lo + hi) / 2

    def centre(self):
        return (self.lo + self.hi) / 2

    def height(self, i, d):
        f = self.face(i)
        if f.get("geometry_type") != "Plane":
            raise PlanError("face %d is a %s, not a plane" % (i, f.get("geometry_type")))
        if abs(abs(V(f["normal"]).normalized().dot(d)) - 1) > 1e-3:
            raise PlanError("face %d is not across the direction" % i)
        return V(f["origin"]).dot(d)

    def extent(self, d):
        hs = [Vector((x, y, z)).dot(d) for x in (self.lo.x, self.hi.x) for y in (self.lo.y, self.hi.y)
              for z in (self.lo.z, self.hi.z)]
        return min(hs), max(hs)

    def face_box(self, ids, pad):
        los, his = [], []
        for i in ids:
            b = self.face(i).get("bbox")
            if not b:
                raise PlanError("face %d has no bounds" % i)
            los.append(V(b[0]))
            his.append(V(b[1]))
        lo = Vector([min(p[k] for p in los) - pad for k in range(3)])
        hi = Vector([max(p[k] for p in his) + pad for k in range(3)])
        return lo, hi

    def section(self, point, n):
        """Closed loops of the body's cross-section with the plane (point, n)."""
        bm = bm_of(self.target)
        res = bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-6,
                                     plane_co=point, plane_no=n)
        cut = [g for g in res["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
        nbr = {}
        for e in cut:
            a, b = e.verts
            nbr.setdefault(a, []).append(b)
            nbr.setdefault(b, []).append(a)
        loops, seen = [], set()
        for start in nbr:
            if start in seen:
                continue
            loop, prev, cur = [], None, start
            while cur is not None and cur not in seen:
                seen.add(cur)
                loop.append(cur.co.copy())
                nxt = [v for v in nbr[cur] if v is not prev and v not in seen]
                prev, cur = cur, (nxt[0] if nxt else None)
            if len(loop) >= 3:
                loops.append(loop)
        bm.free()
        return loops


class Measure:
    """Missing and extra volume (fractions of the body) by point sampling."""
    N = 20000

    def __init__(self, body):
        rnd = random.Random(0)
        lo, hi = body.lo, body.hi
        self.pts = [Vector((lo.x + (hi.x - lo.x) * rnd.random(), lo.y + (hi.y - lo.y) * rnd.random(),
                            lo.z + (hi.z - lo.z) * rnd.random())) for _ in range(self.N)]
        self.part = self.inside(body.target)
        self.count = max(1, sum(self.part))

    def inside(self, obj):
        bm = bm_of(obj)
        tree = BVHTree.FromBMesh(bm)
        bm.free()
        d = Vector((0.5773, 0.5774, 0.5775))
        out = []
        for p in self.pts:
            n, q = 0, p
            for _ in range(64):
                loc = tree.ray_cast(q, d)[0]
                if loc is None:
                    break
                n, q = n + 1, loc + d * 1e-4
            out.append(n % 2 == 1)
        return out

    def difference(self, obj):
        mine = self.inside(obj) if obj is not None else [False] * self.N
        miss = [p for p, a, b in zip(self.pts, self.part, mine) if a and not b]
        extra = [p for p, a, b in zip(self.pts, self.part, mine) if b and not a]
        return round(100 * len(miss) / self.count, 3), round(100 * len(extra) / self.count, 3), miss, extra


def extrude(B, ft):
    d, _ = B.axis(ft["direction_face"])
    e0, e1 = B.extent(d)
    h0 = B.height(ft["from_face"], d) if "from_face" in ft else e0 - 0.01 * B.span
    h1 = B.height(ft["to_face"], d) if "to_face" in ft else e1 + 0.01 * B.span
    if "profile_face" in ft:
        hp = B.height(ft["profile_face"], d)
        hp += (0.002 * B.span) * (1 if (h0 + h1) / 2 > hp else -1)
    elif "section_at" in ft:
        hp = B.height(ft["section_at"], d)
    elif "section_between" in ft:
        hp = sum(B.height(i, d) for i in ft["section_between"]) / len(ft["section_between"])
    else:
        hp = (h0 + h1) / 2
    c = B.centre()
    plane_pt = c + (hp - c.dot(d)) * d
    loops = B.section(plane_pt, d)
    if not loops:
        raise PlanError("the body has no section there")
    flat = [[p - (p.dot(d) - hp) * d for p in loop] for loop in loops]
    cut = ft.get("op") == "cut"
    if cut:
        if not ft.get("within_faces"):
            raise PlanError("a cut needs within_faces (where the empty space is)")
        lo, hi = B.face_box(ft["within_faces"], 0.002 * B.span)
        u = perpendicular(d)
        w = d.cross(u)
        corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        us, ws = [p.dot(u) for p in corners], [p.dot(w) for p in corners]
        rect = [d * hp + u * a + w * b for a, b in ((min(us), min(ws)), (max(us), min(ws)), (max(us), max(ws)), (min(us), max(ws)))]
        solid = prism("cut", [rect], d, h0 - hp, h1 - h0)
        filler = prism("material", flat, d, h0 - hp - 0.01 * B.span, h1 - h0 + 0.02 * B.span)
        boolean(solid, filler, CUT)
        remove(filler)
    else:
        outer = [l for l in flat if depth_of(l, flat, d) == 0]
        solid = prism("add", outer, d, h0 - hp, h1 - h0)
        if ft.get("within_faces"):
            lo, hi = B.face_box(ft["within_faces"], 0.002 * B.span)
            box = box_object(lo, hi)
            boolean(solid, box, 2)
            remove(box)
    clean(solid)
    return solid, {"height_mm": round(abs(h1 - h0), 3), "profile_loops": len(loops)}


def box_object(lo, hi):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    size = hi - lo
    for v in bm.verts:
        v.co = Vector(((v.co.x + 0.5) * size.x + lo.x, (v.co.y + 0.5) * size.y + lo.y, (v.co.z + 0.5) * size.z + lo.z))
    return mesh_object("box", bm)


def spin(obj, q, a, angle):
    bm = bm_of(obj)
    obj.matrix_world = Matrix.Identity(4)
    start = list(bm.faces)
    full = abs(abs(angle) - 2 * math.pi) < 1e-6
    steps = max(8, int(math.ceil(abs(angle) / (2 * math.pi) * 96)))
    res = bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), cent=q, axis=a,
                         angle=angle, steps=steps, use_duplicate=False)
    if full:
        last = [g for g in res["geom_last"] if isinstance(g, bmesh.types.BMFace)]
        bmesh.ops.delete(bm, geom=[f for f in start if f.is_valid] + last, context="FACES_ONLY")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def keep_side(obj, point, n):
    """Cut a planar region and keep the part on the +n side of the plane."""
    bm = bm_of(obj)
    obj.matrix_world = Matrix.Identity(4)
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-6,
                           plane_co=point, plane_no=n, clear_inner=True)
    empty = not bm.faces
    bm.to_mesh(obj.data)
    bm.free()
    if empty:
        raise PlanError("the half-section is empty")


def revolve(B, ft, M):
    a, q = B.axis(ft["axis_face"])
    if B.face(ft["axis_face"]).get("geometry_type") == "Plane":
        raise PlanError("axis_face must be a cylinder, cone or torus")
    if "profile_face" in ft:
        d, _ = B.axis(ft["profile_face"])
        hp = B.height(ft["profile_face"], d)
        to = B.face(ft["to_face"])
        if to.get("geometry_type") != "Plane":
            raise PlanError("to_face must be a plane")
        c = B.centre()
        loops = B.section(c + (hp - c.dot(d) - 0.002 * B.span) * d, d) or B.section(c + (hp - c.dot(d) + 0.002 * B.span) * d, d)
        if not loops:
            raise PlanError("no outline at profile_face")
        flat = [[p - (p.dot(d) - hp) * d for p in loop] for loop in loops]
        ang = math.acos(max(-1, min(1, abs(d.dot(V(to["normal"]).normalized())))))
        best = None
        for angle in (ang, -ang, math.pi - ang, ang - math.pi):
            if abs(angle) < 1e-4:
                continue
            obj = spin(filled("revolve", flat, d), q, a, angle)
            clean(obj)
            miss, extra, _, _ = M.difference(obj)
            score = extra - (100 - miss)
            if best is None or score < best[0]:
                if best:
                    remove(best[1])
                best = (score, obj, angle)
            else:
                remove(obj)
        if best is None:
            raise PlanError("profile_face is already at to_face")
        return best[1], {"angle_deg": round(math.degrees(best[2]), 3)}
    if ft.get("half_plane_face") is not None:
        u = B.face_point(ft["half_plane_face"]) - q
        u = u - a * u.dot(a)
        if u.length < 1e-6 * B.span:
            raise PlanError("half_plane_face lies on the axis")
        u.normalize()
    else:
        u = perpendicular(a)
    n = a.cross(u)
    loops = B.section(q, n)
    if not loops:
        raise PlanError("the body has no section through the axis")
    obj = filled("revolve", loops, n)
    keep_side(obj, q, u)
    if "from_face" in ft or "to_face" in ft:
        h0, h1 = sorted((B.height(ft["from_face"], a), B.height(ft["to_face"], a)))
        keep_side(obj, a * h0 + (q - a * q.dot(a)), a)
        keep_side(obj, a * h1 + (q - a * q.dot(a)), -a)
    obj = spin(obj, q, a, 2 * math.pi)
    clean(obj)
    return obj, {"profile_loops": len(loops)}


def cylinder(B, ft):
    f = B.face(ft["face"])
    if f.get("geometry_type") != "Cylinder" or not f.get("radius_mm"):
        raise PlanError("face %r is a %s, not a cylinder" % (ft["face"], f.get("geometry_type")))
    a, q = B.axis(ft["face"])
    r = f["radius_mm"]
    if "from_face" in ft and "to_face" in ft:
        h0, h1 = B.height(ft["from_face"], a), B.height(ft["to_face"], a)
    elif ft.get("through"):
        h0, h1 = B.extent(a)
        h0, h1 = h0 - 0.05 * B.span, h1 + 0.05 * B.span
    else:
        lo, hi = B.face_box([ft["face"]], 0)
        hs = [Vector((x, y, z)).dot(a) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        h0, h1 = min(hs), max(hs)
    h0, h1 = min(h0, h1), max(h0, h1)
    base = q + (h0 - q.dot(a)) * a
    circle = [base + r * (math.cos(t) * perpendicular(a) + math.sin(t) * a.cross(perpendicular(a)))
              for t in (2 * math.pi * k / 64 for k in range(64))]
    obj = prism("cylinder", [circle], a, 0, h1 - h0)
    return obj, {"radius_mm": round(r, 3), "length_mm": round(h1 - h0, 3)}


def round_edges(B, ft, current, chamfer):
    faces = [B.face(i) for i in ft["faces"]]
    if chamfer:
        size = None
        for f in faces:
            lo, hi = V(f["bbox"][0]), V(f["bbox"][1])
            ext = sorted(hi - lo)
            # a chamfer face is a strip: its width across the edge is the
            # smallest extent of its box seen along its own plane
            if f.get("area_mm2") and max(ext) > 0:
                size = f["area_mm2"] / max(ext) / math.sqrt(2)
                break
        if not size:
            raise PlanError("no flat chamfer face to read a distance from")
    else:
        sizes = [f.get("radius_mm") or f.get("minor_radius_mm") for f in faces if f.get("geometry_type") in ROUND]
        sizes = [s for s in sizes if s]
        if not sizes:
            raise PlanError("no rounded face to read a radius from")
        size = sizes[0]
    bm = bm_of(current)
    current.matrix_world = Matrix.Identity(4)
    picked, turns = [], []
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        turn = e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0)
        if turn < math.radians(20):
            continue
        if any(f.get("bbox") and edge_matches(e, f, size, turn, chamfer) for f in faces):
            picked.append(e)
            turns.append(turn)
    if not picked:
        bm.free()
        raise PlanError("no sharp edge of the current shape lies where those faces are")
    turns.sort()
    turn = turns[len(turns) // 2]
    offset = size if chamfer else size * math.tan(turn / 2)
    bmesh.ops.bevel(bm, geom=picked + list({v for e in picked for v in e.verts}), offset=offset,
                    offset_type="OFFSET", segments=1 if chamfer else 6, profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(current.data)
    bm.free()
    return {"size_mm": round(size, 3), "edges": len(picked)}


def mesh_dict(obj):
    bm = bm_of(obj)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    out = {"vertices": [[round(c, 4) for c in v.co] for v in bm.verts],
           "triangles": [[v.index for v in f.verts] for f in bm.faces]}
    bm.free()
    return out


def near_faces(B, pts, limit=6):
    """Faces whose box holds most of the given sample points."""
    pad = 0.02 * B.span
    count = {}
    for i, f in enumerate(B.faces):
        b = f.get("bbox")
        if not b:
            continue
        lo, hi = V(b[0]), V(b[1])
        n = sum(1 for p in pts if all(lo[k] - pad <= p[k] <= hi[k] + pad for k in range(3)))
        if n:
            count[i] = n / max(1e-9, f.get("area_mm2") or 1) ** 0.25
    return [i for i, _ in sorted(count.items(), key=lambda kv: -kv[1])[:limit]]


def run(extract, plan):
    clear_scene()
    B = Body(extract, plan.get("body"))
    M = Measure(B)
    current, log = None, []
    for k, ft in enumerate(plan.get("features") or []):
        row = {"name": ft.get("name") or "feature %d" % (k + 1), "kind": ft.get("kind"), "op": ft.get("op", "add")}
        try:
            kind = ft.get("kind")
            if kind in ("fillet", "chamfer"):
                if current is None:
                    raise PlanError("nothing to round yet")
                row["numbers"] = round_edges(B, ft, current, kind == "chamfer")
            elif kind in ("extrude", "revolve", "cylinder"):
                solid, row["numbers"] = extrude(B, ft) if kind == "extrude" else revolve(B, ft, M) if kind == "revolve" else cylinder(B, ft)
                if row["op"] == "cut":
                    if current is None:
                        remove(solid)
                        raise PlanError("nothing to cut from yet")
                    boolean(current, solid, CUT)
                    remove(solid)
                elif current is None:
                    current = solid
                    current.name = B.name
                else:
                    boolean(current, solid, JOIN)
                    remove(solid)
                clean(current)
            else:
                raise PlanError("unknown feature kind %r" % kind)
            miss, extra, _, _ = M.difference(current)
            row.update(ok=True, after={"missing_pct": miss, "extra_pct": extra}, mesh=mesh_dict(current))
        except (PlanError, KeyError, ValueError, TypeError) as exc:
            row.update(ok=False, why=(type(exc).__name__ + ": " if not isinstance(exc, PlanError) else "") + str(exc)[:300])
        log.append(row)
    miss, extra, mp, ep = M.difference(current)
    final = {"missing_pct": miss, "extra_pct": extra, "faces_missing": near_faces(B, mp), "faces_extra": near_faces(B, ep)}
    final["match"] = miss < 1.0 and extra < 1.0 and all(r["ok"] for r in log)
    given = None if final["match"] else given_detail(B, current, plan)
    return {"format": "excadmple-plan-result", "version": 1, "body": B.name, "intent": plan.get("intent"),
            "features": log, "final": final, "given": given, "not_covered": plan.get("not_covered") or [], "faces": len(B.faces)}


def duplicate(obj, name):
    dup = obj.copy()
    dup.data = obj.data.copy()
    dup.name = name
    link(dup)
    dup.hide_set(False)
    return dup


def given_detail(B, current, plan):
    """Detail fallback: what the taught steps could not make, as one last
    'given' step. Material still to remove (built but not in Fusion's body)
    and to add (in the body but not built) are exact Boolean differences; the
    body after this step is Fusion's own shape."""
    total = max(volume(B.target), 1e-9)
    out = {"kind": "given", "name": "Finished detail (given)",
           "why": "; ".join(n.get("why", "") for n in plan.get("not_covered") or [] if n.get("why"))[:300]
           or "These details cannot be made with the taught operations."}
    pieces = {}
    if current is None:
        pieces["add"] = duplicate(B.target, "given_add")
    else:
        rem = duplicate(current, "given_remove")
        boolean(rem, B.target, CUT)
        add = duplicate(B.target, "given_add")
        boolean(add, current, CUT)
        pieces = {"remove": rem, "add": add}
    for key, obj in pieces.items():
        clean(obj)
        pct = round(100 * volume(obj) / total, 3)
        if pct >= 0.05 and obj.data.polygons:
            out[key + "_pct"] = pct
            out[key + "_mesh"] = mesh_dict(obj)
        remove(obj)
    out["whole_body"] = current is None
    out["given_pct"] = round(out.get("remove_pct", 0) + out.get("add_pct", 0), 3)
    out["mesh"] = mesh_dict(B.target)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    extract, plan = json.load(open(argv[0])), json.load(open(argv[1]))
    res = run(extract, plan)
    json.dump(res, open(argv[2], "w"))
    for r in res["features"]:
        print("PLAN", r["name"], r["op"], r["kind"], "OK" if r["ok"] else "FAIL " + r.get("why", ""), r.get("after"))
    print("PLAN FINAL", json.dumps(res["final"]))


if __name__ == "__main__":
    main()
