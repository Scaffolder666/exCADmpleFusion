"""Run an AI decomposition plan on a STEP part and check it (P0 experiment, 2026-12-16).

The AI proposes the modeling logic only: which features, in which order, add or
cut, and which faces of the original are the evidence for each. It never gives
a number. Every number (axis, profile, heights, radii) is read here from the
faces it names, so the plan can be checked against the real part.

Plan (JSON): {"part", "intent", "features": [...], "not_covered": [...]}.
Feature kinds:
  extrude   direction from a plane (normal) or cylinder (axis) face;
            heights from `from_face` / `to_face` (planes across the direction);
            profile: `profile_face` (a planar face of the part) or the part's
            section at `section_at` (a plane face), half-way between the two
            planes `section_between`, or half-way between from/to,
            optionally only inside the boxes of `within_faces`.
            For op 'cut' the profile is the empty space in that section.
  revolve   axis from `axis_face` (cylinder, cone or torus); profile
            `profile_face` turned until it reaches the plane `to_face`, or the
            part's half-section (optionally between `from_face` and `to_face`)
            turned once; `half_plane_faces` picks the half-planes (through those
            faces) whose sections are joined.
  cylinder  a cylinder face's own radius and axis, between `from_face` and
            `to_face` or over the face's own length.
  fillet    round the current result's sharp edges that lie on the listed
            rounded faces (`faces`), radius from the first of them.
The result is compared with the part (volume of the difference both ways,
by point sampling),
and each feature solid is offered to the existing P0-B recognisers, which
decide whether the Blender player can already build it.

usage: run_plan.py PART.step PLAN.json OUT.json [FEATURE_DIR]
"""
import json, math, os, sys
import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Torus, GeomAbs_Sphere
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir, gp_Vec

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'src', 'native_tutorial', 'tutorial', 'generation'))


def V(p): return np.array([p.X(), p.Y(), p.Z()], float)


def surface(face):
    s = BRepAdaptor_Surface(face.wrapped); t = s.GetType()
    if t == GeomAbs_Plane:
        a = s.Plane().Axis(); return 'plane', V(a.Direction()), V(a.Location()), None
    if t == GeomAbs_Cylinder:
        c = s.Cylinder(); return 'cylinder', V(c.Axis().Direction()), V(c.Axis().Location()), c.Radius()
    if t == GeomAbs_Cone:
        c = s.Cone(); return 'cone', V(c.Axis().Direction()), V(c.Axis().Location()), None
    if t == GeomAbs_Torus:
        c = s.Torus(); return 'torus', V(c.Axis().Direction()), V(c.Axis().Location()), c.MinorRadius()
    if t == GeomAbs_Sphere:
        c = s.Sphere(); return 'sphere', None, V(c.Location()), c.Radius()
    return 'free-form', None, None, None


class Part:
    def __init__(self, path):
        shape = cq.importers.importStep(path).val()
        self.solid = max(shape.Solids(), key=lambda s: s.Volume())
        self.faces = self.solid.Faces()
        bb = self.solid.BoundingBox()
        self.lo = np.array([bb.xmin, bb.ymin, bb.zmin]); self.hi = np.array([bb.xmax, bb.ymax, bb.zmax])
        self.span = float(np.max(self.hi - self.lo))

    def face(self, i):
        if not isinstance(i, int) or not 0 <= i < len(self.faces):
            raise ValueError(f'no face {i}')
        return self.faces[i]

    def plane_height(self, i, d):
        kind, n, p, _ = surface(self.face(i))
        if kind != 'plane':
            raise ValueError(f'face {i} is a {kind}, not a plane')
        if abs(abs(np.dot(n, d)) - 1) > 1e-3:
            raise ValueError(f'face {i} is not across the direction')
        return float(np.dot(p, d))

    def box(self, ids, pad):
        los = [];his = []
        for i in ids:
            b = self.face(i).BoundingBox()
            los.append([b.xmin, b.ymin, b.zmin]); his.append([b.xmax, b.ymax, b.zmax])
        lo = np.min(los, 0) - pad; hi = np.max(his, 0) + pad
        return cq.Solid.makeBox(*(hi - lo), cq.Vector(*lo))


def plane_face(c, n, size):
    n = n / np.linalg.norm(n)
    u = np.cross(n, [1., 0, 0])
    if np.linalg.norm(u) < .1: u = np.cross(n, [0, 1., 0])
    u /= np.linalg.norm(u); w = np.cross(n, u)
    pts = [c + size * (a * u + b * w) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*map(float, p)) for p in pts], close=True))


def direction(P, f):
    kind, d, _, _ = surface(P.face(f))
    if d is None or kind not in ('plane', 'cylinder', 'cone', 'torus'):
        raise ValueError(f'face {f} ({kind}) gives no direction')
    return d / np.linalg.norm(d)


def extrude(P, ft):
    d = direction(P, ft['direction_face'])
    h0 = P.plane_height(ft['from_face'], d) if 'from_face' in ft else float(np.min([np.dot(c, d) for c in (P.lo, P.hi)])) - .01 * P.span
    h1 = P.plane_height(ft['to_face'], d) if 'to_face' in ft else float(np.max([np.dot(c, d) for c in (P.lo, P.hi)])) + .01 * P.span
    if 'profile_face' in ft:
        prof = [P.face(ft['profile_face'])]
        hp = P.plane_height(ft['profile_face'], d)
    else:
        if 'section_at' in ft:
            hp = P.plane_height(ft['section_at'], d)
        elif 'section_between' in ft:
            hp = sum(P.plane_height(i, d) for i in ft['section_between']) / 2
        else:
            hp = (h0 + h1) / 2
        centre = (P.lo + P.hi) / 2
        cut = plane_face(centre + (hp - np.dot(centre, d)) * d, d, 2 * P.span)
        if ft['op'] == 'cut':
            region = P.box(ft['within_faces'], .002 * P.span) if ft.get('within_faces') else None
            if region is None:
                raise ValueError('a cut section needs within_faces (where the empty space is)')
            area = cut.intersect(region)
            prof = area.cut(P.solid).Faces()
        else:
            # a designer draws the outline; holes are separate cuts
            prof = [cq.Face.makeFromWires(f.outerWire()) for f in P.solid.intersect(cut).Faces()]
            if ft.get('within_faces'):
                region = P.box(ft['within_faces'], .002 * P.span)
                prof = cq.Compound.makeCompound(prof).intersect(region).Faces()
    prof = [f for f in prof if f.Area() > 1e-6 * P.span ** 2]
    if not prof:
        raise ValueError('the profile is empty')
    out = None
    for f in prof:
        moved = f.translate(cq.Vector(*map(float, (h0 - hp) * d)))
        s = cq.Shape.cast(BRepPrimAPI_MakePrism(moved.wrapped, gp_Vec(*map(float, (h1 - h0) * d))).Shape())
        out = s if out is None else out.fuse(s)
    return out, {'profile_pieces': len(prof), 'height_mm': round(h1 - h0, 3)}


def revolve(P, ft):
    kind, a, q, _ = surface(P.face(ft['axis_face']))
    if a is None:
        raise ValueError(f'face {ft["axis_face"]} ({kind}) gives no axis')
    a = a / np.linalg.norm(a)
    ax = gp_Ax1(gp_Pnt(*map(float, q)), gp_Dir(*map(float, a)))
    if 'profile_face' in ft:
        prof = P.face(ft['profile_face'])
        k2, n2, p2, _ = surface(P.face(ft['to_face']))
        k1, n1, p1, _ = surface(prof)
        if k1 != 'plane' or k2 != 'plane':
            raise ValueError('profile_face and to_face must be planes')
        best = None
        for sign in (1, -1):
            ang = math.acos(max(-1, min(1, abs(float(np.dot(n1, n2))))))
            for angle in (ang, math.pi - ang):
                s = cq.Shape.cast(BRepPrimAPI_MakeRevol(prof.wrapped, ax, sign * angle).Shape())
                common = s.intersect(P.solid).Volume() if s.Volume() > 0 else 0
                score = s.Volume() - 2 * common
                if best is None or score < best[0]:
                    best = (score, s, sign * angle)
        return best[1], {'angle_deg': round(math.degrees(best[2]), 3)}
    if ft.get('half_plane_faces'):
        faces = half_sections(P, a, q, ft['half_plane_faces'])
    else:
        from feature_recon import half_section
        faces, u = half_section(P.solid, a, q, P.span)
    if 'from_face' in ft or 'to_face' in ft:
        h0 = P.plane_height(ft['from_face'], a); h1 = P.plane_height(ft['to_face'], a)
        lo, hi = min(h0, h1), max(h0, h1)
        base = q + (lo - np.dot(q, a)) * a
        slab = cq.Shape.cast(BRepPrimAPI_MakePrism(plane_face(base, a, 3 * P.span).wrapped, gp_Vec(*map(float, a * (hi - lo)))).Shape())
        faces = cq.Compound.makeCompound(faces).intersect(slab).Faces()
    if not faces:
        raise ValueError('the half-section is empty')
    out = None
    for f in faces:
        s = cq.Shape.cast(BRepPrimAPI_MakeRevol(f.wrapped, ax, 2 * math.pi).Shape())
        out = s if out is None else out.fuse(s)
    return out, {'profile_pieces': len(faces)}


def half_sections(P, a, q, ids):
    """The union of the part's half-sections through the named faces, all
    turned into the first one's half-plane: where a hole or a cut-out breaks
    one section, another one shows the full wall."""
    from OCP.gp import gp_Trsf
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    dirs = []
    for i in ids:
        c = np.array(P.face(i).Center().toTuple()) - q
        u = c - np.dot(c, a) * a
        if np.linalg.norm(u) < 1e-6 * P.span:
            raise ValueError(f'face {i} lies on the axis: it picks no half-plane')
        dirs.append(u / np.linalg.norm(u))
    L = 3 * P.span; out = None
    for u in dirs:
        corners = [q - a * L, q - a * L + u * L, q + a * L + u * L, q + a * L]
        hp = cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*map(float, c)) for c in corners], close=True))
        sec = P.solid.intersect(hp)
        ang = math.atan2(float(np.dot(np.cross(u, dirs[0]), a)), float(np.dot(u, dirs[0])))
        t = gp_Trsf(); t.SetRotation(gp_Ax1(gp_Pnt(*map(float, q)), gp_Dir(*map(float, a))), ang)
        sec = cq.Shape.cast(BRepBuilderAPI_Transform(sec.wrapped, t, True).Shape())
        out = sec if out is None else out.fuse(sec)
    return [f for f in out.clean().Faces() if f.Area() > 1e-6 * P.span ** 2]


def cylinder(P, ft):
    kind, a, q, r = surface(P.face(ft['face']))
    if kind != 'cylinder':
        raise ValueError(f'face {ft["face"]} is a {kind}')
    a = a / np.linalg.norm(a)
    if 'from_face' in ft:
        h0 = P.plane_height(ft['from_face'], a); h1 = P.plane_height(ft['to_face'], a)
    else:
        b = P.face(ft['face']).BoundingBox()
        pts = [np.array([x, y, z]) for x in (b.xmin, b.xmax) for y in (b.ymin, b.ymax) for z in (b.zmin, b.zmax)]
        hs = [float(np.dot(p, a)) for p in pts]; h0, h1 = min(hs), max(hs)
        if ft.get('through'):
            hs = [float(np.dot(p, a)) for p in (P.lo, P.hi, np.array([P.lo[0], P.hi[1], P.lo[2]]), np.array([P.hi[0], P.lo[1], P.hi[2]]))]
            h0, h1 = min(hs) - .05 * P.span, max(hs) + .05 * P.span
    base = q + (min(h0, h1) - np.dot(q, a)) * a
    s = cq.Solid.makeCylinder(r, abs(h1 - h0), cq.Vector(*map(float, base)), cq.Vector(*map(float, a)))
    return s, {'radius_mm': round(r, 3), 'length_mm': round(abs(h1 - h0), 3)}


def _round(shape, faces, r):
    """Round the sharp edges of `shape` lying on the rounded part faces (their
    midpoint within 0.6 r of one: a sharp edge is 0.41 r from its round)."""
    chosen = []
    for e in shape.Edges():
        m = e.positionAt(.5)
        vx = BRepBuilderAPI_MakeVertex(gp_Pnt(m.x, m.y, m.z)).Vertex()
        if min(BRepExtrema_DistShapeShape(vx, f.wrapped).Value() for f in faces) < .6 * r:
            chosen.append(e)
    if not chosen:
        return None, 0
    mk = BRepFilletAPI_MakeFillet(shape.wrapped)
    for e in chosen:
        mk.Add(r, e.wrapped)
    try:
        mk.Build()
    except Exception:
        return False, len(chosen)
    if not mk.IsDone():
        return False, len(chosen)
    out = cq.Shape.cast(mk.Shape())
    return (out if out.isValid() else False), len(chosen)


def fillet(P, ft, current):
    """All listed faces at once; if the kernel refuses, one rounded face at a
    time, keeping those that work (the rest are reported)."""
    kinds = [surface(P.face(i)) for i in ft['faces']]
    radii = [k[3] for k in kinds if k[0] in ('torus', 'cylinder', 'sphere') and k[3]]
    if not radii:
        raise ValueError('no rounded face to read a radius from')
    r = radii[0]
    out, n = _round(current, [P.face(i) for i in ft['faces']], r)
    if out:
        return out, {'radius_mm': round(r, 3), 'edges': n, 'faces_done': list(ft['faces']), 'faces_refused': []}
    done, refused = [], []
    for i in ft['faces']:
        o, n = _round(current, [P.face(i)], r)
        if o:
            current = o; done.append(i)
        elif o is False:
            refused.append(i)
    if not done:
        raise ValueError(f'the kernel could not round the edges with radius {r:.3g} (faces {refused})')
    return current, {'radius_mm': round(r, 3), 'faces_done': done, 'faces_refused': refused}


class Measure:
    """Volume differences by point sampling: OpenCascade's Boolean volumes were
    wrong on this data (a cut larger than the part), so every point of a fixed
    random sample in the part's box is classified in or out instead."""
    N = 30000

    def __init__(self, P):
        rng = np.random.default_rng(0)
        self.pts = P.lo + (P.hi - P.lo) * rng.random((self.N, 3))
        self.box = float(np.prod(P.hi - P.lo))
        self.part = self.inside(P.solid)
        self.volume = self.part.mean() * self.box

    def inside(self, shape):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.TopAbs import TopAbs_IN
        cl = BRepClass3d_SolidClassifier(shape.wrapped)
        out = np.zeros(self.N, bool)
        for i, p in enumerate(self.pts):
            cl.Perform(gp_Pnt(*map(float, p)), 1e-6); out[i] = cl.State() == TopAbs_IN
        return out

    def difference(self, shape):
        """(missing, extra) as fractions of the part's volume."""
        mine = self.inside(shape)
        return (self.part & ~mine).mean() * self.box / self.volume, (mine & ~self.part).mean() * self.box / self.volume


def p0b(solid, folder, name):
    """Can the existing P0-B recognisers build this feature in Blender?"""
    if folder is None:
        return None
    path = os.path.join(folder, name + '.step')
    cq.exporters.export(cq.Workplane().add(solid), path)
    try:
        import feature_recon
        lesson, _, _, info = feature_recon.recognise(path)
        return {'ok': True, 'recogniser': info.get('recogniser', 'extrude'), 'operations': len(lesson['steps'])}
    except Exception as exc:
        return {'ok': False, 'why': str(exc)[:200]}


def run(step, plan, folder=None):
    P = Part(step); M = Measure(P)
    current = None; log = []
    for k, ft in enumerate(plan['features']):
        row = {'name': ft.get('name', f'feature {k + 1}'), 'kind': ft['kind'], 'op': ft.get('op', 'add')}
        try:
            if ft['kind'] == 'fillet':
                if current is None:
                    raise ValueError('nothing to round yet')
                current, row['numbers'] = fillet(P, ft, current)
            else:
                solid, row['numbers'] = {'extrude': extrude, 'revolve': revolve, 'cylinder': cylinder}[ft['kind']](P, ft)
                row['blender_p0b'] = p0b(solid, folder, f'{k + 1:02d}')
                if row['op'] == 'add':
                    current = solid if current is None else current.fuse(solid)
                else:
                    if current is None:
                        raise ValueError('nothing to cut from yet')
                    current = current.cut(solid)
                # merge the split faces after every Boolean: rounding an edge
                # of an unmerged result fails anywhere on the part
                current = current.clean()
                if len(current.Solids()) == 1:
                    current = current.Solids()[0]
            miss, extra = M.difference(current)
            row['after'] = {'missing_pct': round(100 * miss, 3), 'extra_pct': round(100 * extra, 3)}
            row['ok'] = True
        except Exception as exc:
            row['ok'] = False; row['why'] = str(exc)[:300]
        log.append(row)
    final = log[-1].get('after') if log else None
    if current is not None and final is None:
        miss, extra = M.difference(current)
        final = {'missing_pct': round(100 * miss, 3), 'extra_pct': round(100 * extra, 3)}
    if folder and current is not None:
        cq.exporters.export(cq.Workplane().add(current), os.path.join(folder, 'result.step'))
    return {'part': plan['part'], 'intent': plan.get('intent'), 'features': log, 'final': final,
            'not_covered': plan.get('not_covered', []), 'faces': len(P.faces)}


if __name__ == '__main__':
    step, plan, out = sys.argv[1:4]
    folder = sys.argv[4] if len(sys.argv) > 4 else None
    if folder: os.makedirs(folder, exist_ok=True)
    res = run(step, json.load(open(plan)), folder)
    json.dump(res, open(out, 'w'), indent=1)
    for r in res['features']:
        print(r['name'], r['op'], r['kind'], 'OK' if r['ok'] else 'FAIL ' + r.get('why', ''), r.get('after'), r.get('blender_p0b'))
    print('FINAL', res['final'])
