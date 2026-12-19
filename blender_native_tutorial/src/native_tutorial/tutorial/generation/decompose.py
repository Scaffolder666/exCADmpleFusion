"""Exact STEP B-rep -> native Blender build steps, computed (no AI guessing).

Run with the CAD environment (cadquery/OCP):

  python decompose.py PART.step OUT_lesson.json

The part is rebuilt the way a CAD user thinks about it:
  1. stock block (bounding box);
  2. main body by alternating cut/add of envelopes (box, box trimmed by
     planes, cylinder) until the residual is empty (Alternating Sum of
     Volumes);
  3. edge blends (fillets, chamfers) as Bevel on the exact sharp edges;
  4. holes, countersinks and slots as cylinder/cone/box Boolean cuts.

Every size and position comes from the B-rep. Features below the size limit
are listed in 'simplified', never silently dropped. The AI only groups these
steps into design decisions and explains them.
"""
import itertools
import json
import math
import sys

import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Defeaturing, BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.Bnd import Bnd_Box
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepPrimAPI import BRepPrimAPI_MakeHalfSpace
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Torus
from OCP.gp import gp_Pnt, gp_Vec, gp_Pln, gp_Dir

FORMAT = 'excadmple.native-ops.v1'
TARGET_SPAN = 4.0          # Blender units for the largest part dimension
CYL_VERTICES = 32
FILLET_SEGMENTS = 6
MAX_DEPTH = 4
MIN_PIECE = 1e-4         # pieces smaller than this share of the box are listed as simplified
SMALL_ROUND = .05        # rounds this small (share of the part size) left on a piece are squared off
CHUNK_FILL = .7          # a block this full of material is carved; sparser parts are split into blocks
MAX_BLENDS = 60          # blends tried one by one when they cannot go all at once


# --- face geometry -------------------------------------------------------------

def _v(p):
    return np.array([p.X(), p.Y(), p.Z()], float)


def _mid_normal(face):
    """Point and outward normal at the face's UV midpoint (orientation-aware)."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face.wrapped)
    p, n = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face.wrapped).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
    n = _v(n)
    return _v(p), n / (np.linalg.norm(n) or 1.)


def _points(face, tol=.05):
    vs, _ = face.tessellate(tol)
    return np.array([[v.x, v.y, v.z] for v in vs], float).reshape(-1, 3)   # a degenerate face has none


def describe(face):
    s = BRepAdaptor_Surface(face.wrapped)
    t = s.GetType()
    u0, u1, _, _ = BRepTools.UVBounds_s(face.wrapped)
    p, n = _mid_normal(face)
    d = {'face': face, 'point': p, 'normal': n}
    if t == GeomAbs_Plane:
        d['kind'] = 'plane'
    elif t in (GeomAbs_Cylinder, GeomAbs_Cone):
        g = s.Cylinder() if t == GeomAbs_Cylinder else s.Cone()
        ax = g.Axis() if t == GeomAbs_Cylinder else g.Axis()
        loc, dr = _v(ax.Location()), _v(ax.Direction())
        radial = p - loc - np.dot(p - loc, dr) * dr
        d.update(kind='cylinder' if t == GeomAbs_Cylinder else 'cone', loc=loc, dir=dr,
                 span=u1 - u0, concave=float(np.dot(n, radial)) < 0,
                 radius=g.Radius() if t == GeomAbs_Cylinder else None)
    elif t == GeomAbs_Torus:
        d.update(kind='torus', span=u1 - u0)
    else:
        d['kind'] = 'other'
    return d


def _edges(face):
    return set(face.Edges())


def _axis_aligned(n, tol=1e-6):
    return max(abs(n)) > 1 - tol


# --- feature recognition ---------------------------------------------------------

def blend_faces(infos, span):
    """Fillets (partial cylinders/tori) and chamfers (narrow planes between
    two non-parallel faces). Returns {index: 'fillet'|'chamfer'}."""
    out = {}
    for i, d in enumerate(infos):
        if d['kind'] == 'torus' or (d['kind'] == 'cylinder' and d['span'] < math.pi * .99
                                    and d['radius'] < .3 * span):   # designers use big soft radii
            out[i] = 'fillet'
    for i, d in enumerate(infos):
        if d['kind'] != 'plane' or _axis_aligned(d['normal']):
            continue
        edges = sorted(d['face'].Edges(), key=lambda e: -e.Length())
        if len(edges) != 4:
            continue
        width = d['face'].Area() / edges[0].Length()
        if width > .08 * span:
            continue
        nbr = []
        for e in edges[:2]:
            for j, o in enumerate(infos):
                if j != i and e in _edges(o['face']):
                    nbr.append(o)
        if len(nbr) == 2 and all(o['kind'] == 'plane' for o in nbr) and abs(np.dot(nbr[0]['normal'], nbr[1]['normal'])) < .9:
            out[i] = 'chamfer'
    return out


def hole_groups(infos, blends):
    """Concave cylinders/cones (holes, countersinks, slot ends), joined through
    shared edges and tangent planes (slot sides); closed bottoms included."""
    cand = [i for i, d in enumerate(infos) if d['kind'] in ('cylinder', 'cone') and d['concave'] and i not in blends]
    parent = {i: i for i in cand}

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    edges = {i: _edges(infos[i]['face']) for i in range(len(infos))}
    for a in cand:
        for b in cand:
            if a < b and edges[a] & edges[b]:
                parent[find(a)] = find(b)
    extra = {}
    for i, d in enumerate(infos):
        if d['kind'] != 'plane' or i in blends:
            continue
        touching = [c for c in cand if edges[i] & edges[c]]
        if not touching:
            continue
        if edges[i] <= set().union(*(edges[c] for c in touching)):
            extra.setdefault(find(touching[0]), []).append(i)      # closed bottom
            continue
        tangent = [c for c in touching if abs(np.dot(d['normal'], _normal_near(infos[c], edges[i] & edges[c]))) > .999]
        if len(tangent) >= 2:                                        # slot side wall
            for c in tangent[1:]:
                parent[find(c)] = find(tangent[0])
            extra.setdefault(tangent[0], []).append(i)
    groups = {}
    for c in cand:
        groups.setdefault(find(c), set()).add(c)
    for k, planes in extra.items():
        groups[find(k)].update(planes)
    for g in groups.values():   # planar floors bounded only by the feature's own faces
        own = set().union(*(edges[i] for i in g))
        for i, d in enumerate(infos):
            if d['kind'] == 'plane' and i not in g and i not in blends and edges[i] <= own:
                g.add(i)
    return list(groups.values())


def _normal_near(info, shared):
    """Surface normal of a cylinder/cone face at the midpoint of a shared edge."""
    e = next(iter(shared))
    p = e.positionAt(.5)
    p = np.array([p.x, p.y, p.z])
    loc, dr = info['loc'], info['dir']
    r = p - loc - np.dot(p - loc, dr) * dr
    return r / (np.linalg.norm(r) or 1.)


def _blend_volume(info):
    """Material this blend face adds or removes (quarter-round fillet or chamfer)."""
    r = info.get('radius') or 0.
    if not r:       # 45 degree chamfer: face width s along length L removes s^2 L / 4
        length = max(e.Length() for e in info['face'].Edges())
        return (info['face'].Area() / length) ** 2 * length / 4
    length = info['face'].Area() / (r * math.pi / 2)
    return (1 - math.pi / 4) * r * r * length


def remove_blends(body, binfos, idx):
    """Defeature blend faces, all at once if OCC keeps the volume sensible,
    else one by one. OCC sometimes fills a whole pocket when asked to remove its
    corner fillets; such a removal is rejected (the fillet stays in the body)."""
    def sane(result, faces):
        if result is None or not result.isValid():
            return False
        expected = sum(_blend_volume(binfos[i]) for i in faces)
        return abs(result.Volume() - body.Volume()) <= 2 * expected + 1e-6 * body.Volume()
    trial = defeature(body, [binfos[i]['face'] for i in idx])
    if sane(trial, idx):
        return trial, list(idx)
    # One at a time, keeping each blend whose removal still leaves a sane body
    # together with those already kept.
    kept, result = [], body
    for i in idx[:MAX_BLENDS]:
        trial = defeature(body, [binfos[j]['face'] for j in kept + [i]])
        if sane(trial, kept + [i]):
            kept, result = kept + [i], trial
    return result, kept


def defeature(shape, faces):
    d = BRepAlgoAPI_Defeaturing()
    d.SetShape(shape.wrapped)
    for f in faces:
        d.AddFaceToRemove(f.wrapped)
    d.SetRunParallel(False)
    d.Build()
    if not d.IsDone():
        return None
    return cq.Shape.cast(d.Shape())


# --- primitive fitting ----------------------------------------------------------

def _axial(info, pts):
    loc, dr = info['loc'], info['dir']
    t = (pts - loc) @ dr
    r = np.linalg.norm(pts - loc - np.outer(t, dr), axis=1)
    return t, r


def segments(infos, idx):
    """Coaxial (axis point, dir, t0, t1, r0, r1) for each cylinder/cone face."""
    segs = []
    for i in idx:
        d = infos[i]
        if d['kind'] not in ('cylinder', 'cone'):
            continue
        t, r = _axial(d, _points(d['face']))
        t0, t1 = float(t.min()), float(t.max())
        if t1 - t0 < 1e-6:
            continue
        if d['kind'] == 'cylinder':
            r0 = r1 = float(d['radius'])
        else:
            r0, r1 = float(r[np.argmin(t)]), float(r[np.argmax(t)])
        merged = False
        for s in segs:   # same surface split into several faces
            if (s['kind'] == d['kind'] and abs(abs(np.dot(s['dir'], d['dir'])) - 1) < 1e-6
                    and np.linalg.norm(np.cross(d['loc'] - s['loc'], s['dir'])) < 1e-4
                    and abs(s['r0'] - r0) < 1e-4 and abs(s['r1'] - r1) < 1e-4):
                merged = True
        if not merged:
            segs.append({'kind': d['kind'], 'loc': d['loc'], 'dir': d['dir'], 't0': t0, 't1': t1, 'r0': r0, 'r1': r1})
    return segs


def is_revolution(solid):
    infos = [describe(f) for f in solid.Faces()]
    curved = [d for d in infos if d['kind'] != 'plane']
    if not curved or any(d['kind'] not in ('cylinder', 'cone') for d in curved):
        return None
    a = curved[0]
    for d in curved:
        if abs(abs(np.dot(d['dir'], a['dir'])) - 1) > 1e-6 or np.linalg.norm(np.cross(d['loc'] - a['loc'], a['dir'])) > 1e-4:
            return None
    for d in infos:
        if d['kind'] == 'plane' and abs(abs(np.dot(d['normal'], a['dir'])) - 1) > 1e-6:
            return None
    return segments(infos, range(len(infos)))


def supporting_planes(solid):
    """Non-axis planar faces with the whole solid on their inner side."""
    pts = np.vstack([_points(f) for f in solid.Faces()])
    planes = []
    for f in solid.Faces():
        d = describe(f)
        if d['kind'] != 'plane' or _axis_aligned(d['normal']):
            continue
        n, c = d['normal'], float(np.dot(d['normal'], d['point']))
        if (pts @ n <= c + 1e-5).all() and not any(np.allclose(n, q[0], atol=1e-6) and abs(c - q[1]) < 1e-5 for q in planes):
            planes.append((n, c))
    return planes


def _halfspace_cut(solid, n, c):
    """Keep the part of solid with n.x <= c."""
    p = n * c
    face = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*p), gp_Dir(*n))).Face()
    inner = p - n
    hs = BRepPrimAPI_MakeHalfSpace(face, gp_Pnt(*inner)).Solid()
    return cq.Shape.cast(BRepAlgoAPI_Common(solid.wrapped, hs).Shape())


def _bbox(shape):
    """Tight box: OCC's quick box can keep the extent of the faces a piece was
    cut from, which makes envelopes far too big (and ASV cycle)."""
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.wrapped, b, False, False)
    x0, y0, z0, x1, y1, z1 = b.Get()
    return np.array([x0, y0, z0]), np.array([x1, y1, z1])


# --- the decomposition -----------------------------------------------------------

class Builder:
    def __init__(self, part, title):
        self.part = part
        self.lo, self.hi = _bbox(part)
        self.span = float(max(self.hi - self.lo))
        self.center = (self.lo + self.hi) / 2
        self.f = TARGET_SPAN / self.span
        self.eps = .015 * self.span
        self.min_volume = MIN_PIECE * float(np.prod(self.hi - self.lo))
        self.steps, self.simplified, self.groups = [], [], []
        self.title = title
        self.rounds, self.rounds_used = [], []     # full cylinders lying inside the part
        self.round_groups = 0
        self.cavities, self.cavities_cut = [], []  # full cylinders lying outside it

    # normalized coordinates (Blender units)
    def P(self, p):
        return [round(float(x), 5) for x in (np.asarray(p) - self.center) * self.f]

    def L(self, x):
        return round(float(x) * self.f, 5)

    def add(self, group, step):
        step.setdefault('mode', 'EDIT_MESH')
        step.setdefault('select', 'keep')
        step.setdefault('duration', 6)
        step['id'] = f's{len(self.steps) + 1}'
        step['group'] = group
        self.steps.append(step)

    # -- primitives
    def placed(self, step):
        """Blender adds a shape at the 3D cursor (origin); G then moves it into
        place. Returns [add at origin, move] (no move if already there)."""
        loc = step['args']['location']
        add = dict(step, args=dict(step['args'], location=[0.0, 0.0, 0.0]))
        if max(abs(c) for c in loc) < 1e-6:
            return [add]
        return [add, {'operator': 'transform.translate', 'title': 'Move into place', 'args': {'value': list(loc)}}]

    def _extend(self, point, op):
        """Reach past a face into empty space (cut) or into material (add), so
        the Boolean never meets exactly coplanar faces."""
        inside = self.part.isInside(cq.Vector(*point), 1e-6)
        return inside if op == 'UNION' else not inside

    def _extended(self, lo, hi, op):
        lo, hi = lo.copy(), hi.copy()
        mid = (lo + hi) / 2
        for axis in range(3):
            for side, bound in ((-1, lo), (1, hi)):
                probe = mid.copy();probe[axis] = bound[axis] + side * self.eps / 2
                if self._extend(probe, op):
                    bound[axis] += side * self.eps
        return lo, hi

    def cube_steps(self, lo, hi, title='Add cube'):
        size = [self.L(x) for x in hi - lo]
        add, *move = self.placed({'operator': 'mesh.primitive_cube_add', 'title': title,
                                  'args': {'size': 1.0, 'location': self.P((lo + hi) / 2)}})
        return [add] + axis_scales(size, 'Size the cube') + move

    def cube(self, group, lo, hi, title='Add cube'):
        for st in self.cube_steps(lo, hi, title):
            self.add(group, st)

    def emit_pieces(self, pieces, op, name, after=None):
        """Emit pieces in order; identical plain boxes (the same size, only
        moved) are made once and copied with Shift+D, like repeated holes."""
        same = {}
        for piece in pieces:
            lo, hi = _bbox(piece)
            if piece.Volume() < .999 * float(np.prod(hi - lo)) or (op == 'DIFFERENCE' and self._covers_stock(lo, hi)):
                continue
            lo, hi = self._extended(lo, hi, op)
            same.setdefault(tuple(round(self.L(x), 4) for x in hi - lo), []).append((piece, lo, hi))
        copied = {id(m[0]): key for key, ms in same.items() if len(ms) > 1 for m in ms}
        done, n = set(), 0
        for piece in pieces:
            key = copied.get(id(piece))
            if key in done:
                continue
            n += 1
            if key is None:
                self.emit(piece, op, f'{name}{n}')
            else:
                done.add(key)
                ms = sorted(same[key], key=lambda m: [round(c, 3) for c in self.P((m[1] + m[2]) / 2)])
                self.array(f'{name}{n} copies', self.cube_steps(ms[0][1], ms[0][2]),
                           [self.P((lo + hi) / 2) for _, lo, hi in ms], op)
            if after:
                after()

    def box(self, group, lo, hi, op, planes=()):
        lo, hi = self._extended(lo, hi, op)
        self.cube(group, lo, hi)
        for n, c in planes:
            self.add(group, {'operator': 'mesh.bisect', 'title': 'Trim with a plane',
                             'args': {'plane_co': self.P(n * c), 'plane_no': [round(float(x), 6) for x in n],
                                      'clear_outer': True, 'use_fill': True}})
        self.boolean(group, op, 'linked' if planes else 'keep')

    def boolean(self, group, op, select='keep'):
        # Fast solver: in Edit Mode, Exact leaves a cut-through cavity inside-out.
        self.add(group, {'operator': 'mesh.intersect_boolean', 'title': op.title(), 'select': select,
                         'args': {'operation': op, 'solver': 'FLOAT'}})

    def primitive(self, s, op):
        """Exact cylinder/cone add step for a coaxial segment (not yet emitted)."""
        d = s['dir'];t0, t1, r0, r1 = s['t0'], s['t1'], s['r0'], s['r1']
        slope = (r1 - r0) / (t1 - t0)
        # Probe the axis and near the rim: past a step the axis may be inside
        # a thinner neighbour while the rim is not.
        e1 = np.cross(d, [1., 0., 0.] if abs(d[0]) < .9 else [0., 1., 0.]);e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)

        def reach(t, r):
            rim = .95 * max(r, 0.)
            return all(self._extend(s['loc'] + t * d + rim * u, op) for u in (0 * e1, e1, -e1, e2, -e2))
        if reach(t0 - self.eps / 2, r0):
            t0 -= self.eps;r0 -= slope * self.eps
        if reach(t1 + self.eps / 2, r1):
            t1 += self.eps;r1 += slope * self.eps
        center = s['loc'] + d * (t0 + t1) / 2
        rot = [math.acos(max(-1., min(1., d[2]))), math.atan2(d[1], d[0])]
        rotation = [0.0, round(rot[0], 6), round(rot[1], 6)]
        if s['kind'] == 'cylinder' or abs(r0 - r1) < 1e-6:
            return {'operator': 'mesh.primitive_cylinder_add', 'title': 'Add cylinder',
                    'args': {'radius': self.L(r0), 'depth': self.L(t1 - t0), 'location': self.P(center),
                             'rotation': rotation, 'vertices': CYL_VERTICES}}
        return {'operator': 'mesh.primitive_cone_add', 'title': 'Add cone',
                'args': {'radius1': self.L(max(r0, 0)), 'radius2': self.L(max(r1, 0)),
                         'depth': self.L(t1 - t0), 'location': self.P(center),
                         'rotation': rotation, 'vertices': CYL_VERTICES}}

    def revolve(self, group, s, op):
        for st in self.placed(self.primitive(s, op)):
            self.add(group, st)
        self.boolean(group, op)

    def array(self, group, firsts, locations, op, select='keep'):
        """Blender habit for repeated features: build ONE cutter (steps in
        `firsts`), Shift+D copies to the other places, then select all the
        loose cutters and run a single Boolean. A full grid is copied a row
        at a time, and a row doubles itself by selecting every cutter so far
        (1 → 2 → 4 …), so 200 holes take a dozen copies, not 199."""
        for step in firsts:
            self.add(group, dict(step))
        plan = _grid_plan(locations, firsts)
        if plan is None:
            prev = locations[0]
            for k, loc in enumerate(locations[1:]):
                self.add(group, {'operator': 'mesh.duplicate_move', 'title': 'Duplicate and move',
                                 'select': select if k == 0 else 'keep',
                                 'args': {'value': [round(b - a, 5) for a, b in zip(prev, loc)]}})
                prev = loc
        else:
            first = True
            for kind, value in plan:
                if kind == 'extra':
                    for step in value:
                        self.add(group, dict(step))
                    continue
                every = kind == 'all' and not first
                self.add(group, {'operator': 'mesh.duplicate_move',
                                 'title': 'Duplicate all cutters and move' if every else 'Duplicate and move',
                                 'select': 'loose_parts' if every else (select if first else 'keep'),
                                 'args': {'value': [round(v, 5) for v in value]}})
                first = False
        self.add(group, {'operator': 'mesh.intersect_boolean', 'title': op.title(), 'select': 'loose_parts',
                         'args': {'operation': op, 'solver': 'FLOAT'}})

    # -- volumes
    def emit(self, solid, op, group, depth=0):
        if solid.Volume() < self.min_volume:
            self.simplified.append(f'{solid.Volume():.2f} mm³ sliver ({group})')
            return
        if depth > MAX_DEPTH:
            self.simplified.append(f'unresolved region ({group})')
            return
        rev = is_revolution(solid)
        if rev:
            for s in rev:
                self.revolve(group, s, op)
            return
        if op == 'UNION' and self._take_rounds(solid, group, depth):
            return
        if op == 'DIFFERENCE' and self._take_cavities(solid, group, depth):
            return
        solid = self._square_small_rounds(solid, group)
        lo, hi = _bbox(solid)
        if op == 'DIFFERENCE' and self._covers_stock(lo, hi):
            self._split(solid, op, group, depth)
            return
        planes = supporting_planes(solid)
        env = cq.Solid.makeBox(*(hi - lo), pnt=cq.Vector(*lo))
        for n, c in planes:
            env = _halfspace_cut(env, n, c)
        self.box(group, lo, hi, op, planes)
        residual = env.intersect(self.part) if op == 'DIFFERENCE' else env.cut(self.part)
        flip = 'UNION' if op == 'DIFFERENCE' else 'DIFFERENCE'
        for k, piece in enumerate(residual.Solids()):
            self.emit(piece, flip, f'{group}.{k + 1}', depth + 1)

    def _take_rounds(self, solid, group, depth):
        """Material to add back that a round of the part covers (a disc, a boss,
        the round end of a plate): add that whole cylinder once, later, instead
        of carving its outline with boxes. Only what the rounds leave is carved."""
        touching = [k for k, (_, cyl) in enumerate(self.rounds)
                    if solid.intersect(cyl).Volume() > 1e-3 * solid.Volume()]
        if not touching:
            return False
        for k in touching:
            if k not in self.rounds_used:
                self.rounds_used.append(k)
        rest = solid
        for k in touching:
            rest = rest.cut(self.rounds[k][1])
        for j, piece in enumerate(rest.Solids()):
            self.emit(piece, 'UNION', f'{group}.{j + 1}', depth + 1)
        return True

    def _square_small_rounds(self, solid, group):
        """A small round left on a piece (a pocket corner OCC could not remove
        from the part) makes box envelopes overshoot and re-add forever. Square
        it off on the piece; the change is tiny and listed as simplified."""
        small = [f for f in solid.Faces()
                 if (lambda d: d['kind'] == 'cylinder' and d['span'] < math.pi * .99
                     and d['radius'] < SMALL_ROUND * self.span)(describe(f))]
        if not small:
            return solid
        trial = defeature(solid, small)
        if trial is None or not trial.isValid() or abs(trial.Volume() - solid.Volume()) > .02 * solid.Volume():
            return solid
        self.simplified.append(f'{len(small)} small round(s) squared off ({group})')
        # The target changes the same way, so later envelopes agree with it.
        grown, shrunk = trial.cut(solid), solid.cut(trial)
        piece_is_part = self.part.intersect(solid).Volume() > .5 * solid.Volume()
        if piece_is_part:
            self.part = self.part.fuse(grown).cut(shrunk).clean()
        else:
            self.part = self.part.cut(grown).fuse(shrunk).clean()
        return trial

    def _take_cavities(self, solid, group, depth):
        """Material to remove that a round cavity of the part covers: cut that
        whole cylinder once (removing what the part never has is always safe),
        then carve only what is left."""
        touching = [k for k, (_, cyl) in enumerate(self.cavities)
                    if solid.intersect(cyl).Volume() > 1e-3 * solid.Volume()]
        if not touching:
            return False
        rest = solid
        for k in touching:
            if k not in self.cavities_cut:
                self.cavities_cut.append(k)
                self.revolve(f'{group} round cut', self.cavities[k][0], 'DIFFERENCE')
            rest = rest.cut(self.cavities[k][1])
        for j, piece in enumerate(rest.Solids()):
            self.emit(piece, 'DIFFERENCE', f'{group}.{j + 1}', depth + 1)
        return True

    def _covers_stock(self, lo, hi):
        """A cut whose box takes the whole stock would leave an empty mesh."""
        tol = 1e-3 * self.span
        return bool((lo <= self.stock_lo + tol).all() and (hi >= self.stock_hi - tol).all())

    def _split(self, solid, op, group, depth):
        """Cut such a region in two halves (across its longest side) instead."""
        lo, hi = _bbox(solid)
        axis = int(np.argmax(hi - lo))
        n = np.zeros(3);n[axis] = 1.
        c = float((lo[axis] + hi[axis]) / 2)
        for j, piece in enumerate(list(_halfspace_cut(solid, n, c).Solids()) + list(_halfspace_cut(solid, -n, -c).Solids())):
            self.emit(piece, op, f'{group}{"ab"[min(j, 1)]}{j if j > 1 else ""}', depth)

    def add_rounds(self):
        """The rounds used by the body, one cylinder each (identical ones as copies)."""
        used, self.rounds_used = self.rounds_used, []
        prims = [self.primitive(self.rounds[k][0], 'UNION') for k in used]
        overlap = any(self.rounds[a][1].intersect(self.rounds[b][1]).Volume() > 1e-6 * self.rounds[a][1].Volume()
                      for i, a in enumerate(used) for b in used[i + 1:])
        if overlap:       # one Boolean takes loose parts that must not overlap each other
            for k, prim in enumerate(prims):
                self.round_groups += 1
                group = f'round {self.round_groups}'
                for st in self.placed(prim):
                    self.add(group, st)
                self.boolean(group, 'UNION')
        elif prims:
            self.round_groups += 1
            _emit_patterns(self, prims, 'UNION', f'rounds {self.round_groups}')

    def bevel(self, group, edges, offset, segments):
        self.add(group, {'operator': 'mesh.bevel', 'title': 'Fillet' if segments > 1 else 'Chamfer',
                         'select': {'edges_on': edges}, 'args': {'offset': self.L(offset), 'segments': segments}})


def inside_rounds(part, span, concave=False):
    """Convex cylinder faces whose whole cylinder (over the face's length) lies
    inside the part: discs, bosses, round ends and big outer rounds. With
    concave=True: round cavities (U-slot ends, half bores) whose whole cylinder
    lies outside the part."""
    out = []
    infos = [describe(f) for f in part.Faces()]
    for s in segments(infos, [i for i, d in enumerate(infos) if d['kind'] == 'cylinder' and d['concave'] == concave]):
        if s['r0'] < 1e-3 * span or any(abs(abs(np.dot(s['dir'], o['dir'])) - 1) < 1e-6
                                        and np.linalg.norm(np.cross(s['loc'] - o['loc'], o['dir'])) < 1e-4
                                        and abs(s['r0'] - o['r0']) < 1e-4 and abs(s['t0'] - o['t0']) < 1e-4
                                        and abs(s['t1'] - o['t1']) < 1e-4 for o, _ in out):
            continue
        cyl = cq.Solid.makeCylinder(s['r0'], s['t1'] - s['t0'], cq.Vector(*(s['loc'] + s['dir'] * s['t0'])), cq.Vector(*s['dir']))
        stray = cyl.intersect(part).Volume() if concave else cyl.cut(part).Volume()
        if stray <= 1e-3 * cyl.Volume():
            out.append((s, cyl))
    return out


def _fill(solid):
    lo, hi = _bbox(solid)
    return solid.Volume() / max(float(np.prod(hi - lo)), 1e-12)


def chunks(solid, span, depth=0):
    """A sparse part (an L bracket, a frame) is modelled in Blender as blocks
    put together, not dug out of one big block. Split it along the plane of one
    of its own axis-aligned faces where that makes the blocks fullest, until
    each block fills at least half of its box."""
    fill = _fill(solid)
    if fill >= CHUNK_FILL or depth >= 3:
        return [solid]
    lo, hi = _bbox(solid)
    tol = 1e-3 * span
    best, seen = None, set()
    for f in solid.Faces():
        d = describe(f)
        if d['kind'] != 'plane' or not _axis_aligned(d['normal']):
            continue
        axis = int(np.argmax(np.abs(d['normal'])))
        c = float(d['point'][axis])
        if not lo[axis] + tol < c < hi[axis] - tol or (axis, round(c, 4)) in seen:
            continue
        seen.add((axis, round(c, 4)))
        n = np.zeros(3);n[axis] = 1.
        pieces = list(_halfspace_cut(solid, n, c).Solids()) + list(_halfspace_cut(solid, -n, -c).Solids())
        pieces = [q for q in pieces if q.Volume() > 1e-6 * solid.Volume()]
        if len(pieces) < 2:
            continue
        score = sum(q.Volume() for q in pieces) / sum(float(np.prod(np.subtract(*_bbox(q)[::-1]))) for q in pieces)
        if score > fill + .1 and (best is None or score > best[0]):
            best = (score, pieces)
    if best is None:
        return [solid]
    return [c for q in best[1] for c in chunks(q, span, depth + 1)]


def _connected_order(blocks, span):
    """Largest block first, then always the largest block touching what is
    already built: the model grows as one piece, never as floating parts."""
    blocks = sorted(blocks, key=lambda q: -q.Volume())
    tol = 1e-3 * span

    def touch(a, b):
        (alo, ahi), (blo, bhi) = _bbox(a), _bbox(b)
        if ((alo > bhi + tol) | (blo > ahi + tol)).any():
            return False
        return a.distance(b) <= tol
    order, rest = blocks[:1], blocks[1:]
    while rest:
        nxt = next((q for q in rest if any(touch(q, o) for o in order)), rest[0])
        order.append(nxt)
        rest = [q for q in rest if q is not nxt]
    return order


def _revolution_base(B, base):
    """A turned part (shaft, disc, knob): size the cube around its largest
    cylinder, Intersect with that cylinder, then add the other steps."""
    infos = [describe(f) for f in base.Faces()]
    if any(d['kind'] in ('cylinder', 'cone') and d['concave'] for d in infos):
        return False
    segs = is_revolution(base)
    if not segs or not _axis_aligned(segs[0]['dir']):
        return False
    segs = sorted(segs, key=lambda s: -(max(s['r0'], s['r1']) ** 2 * (s['t1'] - s['t0'])))
    main = segs[0]
    d = np.abs(main['dir']);r = max(main['r0'], main['r1'])
    a, b = main['loc'] + main['dir'] * main['t0'], main['loc'] + main['dir'] * main['t1']
    lo = np.minimum(a, b) - (1 - d) * (r + B.eps);hi = np.maximum(a, b) + (1 - d) * (r + B.eps)
    for st in axis_scales([round(float(x) * B.f / 2, 5) for x in hi - lo], 'Size the block', 'all_faces'):
        B.add('turned body', st)
    move = B.P((lo + hi) / 2)
    if max(abs(c) for c in move) > 1e-6:
        B.add('turned body', {'operator': 'transform.translate', 'title': 'Move into place', 'args': {'value': move}})
    for st in B.placed(B.primitive(main, 'DIFFERENCE')):    # longer than the block: its ends come from the block
        B.add('turned body', st)
    B.boolean('turned body', 'INTERSECT')
    others = [B.primitive(s, 'UNION') for s in segs[1:]]
    if others:
        _emit_patterns(B, others, 'UNION', 'steps')
    return True


def _sharp_edge(base, faces, info):
    """The straight edge a blend face rounded off: where the planes of its two
    neighbours meet. Returns (endpoints, offset along the faces) or (None, None)."""
    face = info['face']
    lines = sorted((e for e in face.Edges() if e.geomType() == 'LINE'), key=lambda e: -e.Length())
    if len(lines) < 2:
        return None, None
    e1, e2 = lines[:2]
    planes = []
    for e in (e1, e2):
        nb = [f for f in faces if not f.isSame(face) and e in set(f.Edges())]
        if not nb:
            return None, None
        d = describe(nb[0])
        if d['kind'] != 'plane':
            return None, None
        p = np.array(e.positionAt(.5).toTuple())
        planes.append((d['normal'], p))
    a, b = (np.array(v.toTuple()) for v in (e1.startPoint(), e1.endPoint()))
    axis = (b - a) / np.linalg.norm(b - a)
    (n1, p1), (n2, p2) = planes
    # Solve n1.x=n1.p1, n2.x=n2.p2, axis.x=axis.p1
    A = np.array([n1, n2, axis]);rhs = np.array([n1 @ p1, n2 @ p2, axis @ p1])
    if abs(np.linalg.det(A)) < 1e-9:
        return None, None
    x = np.linalg.solve(A, rhs)
    offset = float(np.linalg.norm(x - p1))
    t = sorted(float((q - x) @ axis) for q in (a, b))
    # Where two blends meet, each face stops short of the corner; the sharp
    # edge on the blend-free body runs the whole way, and Bevel needs it all.
    tol = 1e-3
    for e in base.Edges():
        if e.geomType() != 'LINE':
            continue
        ends = [np.array(v.toTuple()) for v in (e.startPoint(), e.endPoint())]
        if all(np.linalg.norm(np.cross(q - x, axis)) < tol for q in ends):
            u = sorted(float((q - x) @ axis) for q in ends)
            if u[0] <= t[1] + tol and u[1] >= t[0] - tol:
                t = [min(t[0], u[0]), max(t[1], u[1])]
    return (x + axis * t[0], x + axis * t[1]), offset


# --- Blender modeling habits (recipes) --------------------------------------------
# The same exact features, built the way a Blender user models them: a floor
# plan extruded up, a wall made by Inset + Extrude down, one cutter copied with
# Shift+D and a single Boolean. Anything that does not fit falls back to the
# general alternating box/cylinder Booleans above.

SLOT_SEGMENTS = 8
FULL_ROUND = .995      # a bevel of exactly half the width leaves doubled vertices


def _tray(B, removed, blend_edges):
    """An open box: one pocket from the top with equal wall thickness."""
    if len(removed) != 1:
        return None
    lo, hi = B.lo, B.hi
    plo, phi = _bbox(removed[0])
    tol = 1e-3 * B.span
    if abs(phi[2] - hi[2]) > tol or plo[2] < lo[2] + tol:
        return None
    margins = [plo[0] - lo[0], hi[0] - phi[0], plo[1] - lo[1], hi[1] - phi[1]]
    w = margins[0]
    if w < tol or max(abs(m - w) for m in margins) > tol:
        return None

    def vertical_at(edge, a, b):
        p, q = edge[2]
        if np.linalg.norm((q - p)[:2]) > tol:
            return False
        return (min(abs(p[0] - a[0]), abs(p[0] - b[0])) < tol and min(abs(p[1] - a[1]), abs(p[1] - b[1])) < tol)
    outer = [e for e in blend_edges if vertical_at(e, lo, hi)]
    inner = [e for e in blend_edges if vertical_at(e, plo, phi)]
    if len({(e[0], e[1]) for e in outer}) > 1 or len({(e[0], e[1]) for e in inner}) > 1:
        return None
    natural = bool(outer and inner and outer[0][0] == inner[0][0] == 'fillet'
                   and abs(inner[0][1] - (outer[0][1] - w)) < tol)
    if outer and inner and not natural:
        return None      # Inset would round the inner corners to a different radius
    return {'plo': plo, 'phi': phi, 'wall': w, 'outer': outer, 'inner': inner, 'natural': natural}


AXIS_TITLES = 'XYZ'


def axis_scales(value, title, select='keep'):
    """Blender scales one axis at a time (S, X, factor): one step per axis
    whose factor is not 1. The first keeps the given selection."""
    steps = []
    for i, f in enumerate(value):
        if abs(float(f) - 1) < 1e-6:
            continue
        v = [1.0, 1.0, 1.0];v[i] = f
        steps.append({'operator': 'transform.resize', 'title': f'{title} along {AXIS_TITLES[i]}',
                      'select': select if not steps else 'keep', 'args': {'value': v}})
    return steps


def _build_tray(B, base, t, blend_edges):
    B.center = np.array([B.center[0], B.center[1], B.lo[2]])    # the plane sits on the floor
    dx, dy, dz = B.hi - B.lo
    for st in axis_scales([round(float(dx) * B.f / 2, 5), round(float(dy) * B.f / 2, 5), 1.0], 'Size the floor plan', 'all_faces'):
        B.add('floor plan', st)
    B.add('floor plan', {'operator': 'mesh.extrude_region_move', 'title': 'Extrude to full height',
                         'args': {'distance': B.L(dz)}})
    used = t['outer'] + t['inner']
    if t['outer']:
        kind, offset = t['outer'][0][:2]
        B.bevel(f'{kind} {offset:g}', [[B.P(a), B.P(b)] for _, _, (a, b) in t['outer']], offset,
                FILLET_SEGMENTS if kind == 'fillet' else 1)
    B.add('wall', {'operator': 'mesh.inset', 'title': 'Inset the wall thickness', 'select': 'top_face',
                   'args': {'thickness': B.L(t['wall'])}})
    B.add('wall', {'operator': 'mesh.extrude_region_move', 'title': 'Extrude down to the floor',
                   'args': {'distance': -B.L(t['phi'][2] - t['plo'][2])}})
    if t['inner'] and not t['natural']:
        kind, offset = t['inner'][0][:2]
        B.bevel(f'{kind} {offset:g}', [[B.P(a), B.P(b)] for _, _, (a, b) in t['inner']], offset,
                FILLET_SEGMENTS if kind == 'fillet' else 1)
    blend_edges[:] = [e for e in blend_edges if not any(e is u for u in used)]
    env = cq.Solid.makeBox(*(t['phi'] - t['plo']), pnt=cq.Vector(*t['plo']))
    if t['outer'] and t['outer'][0][0] == 'fillet' and t['outer'][0][1] > t['wall'] and not t['inner']:
        # Inset rounds the pocket corners to r_out - wall by itself
        t['implicit_inner'] = True
        env = env.fillet(t['outer'][0][1] - t['wall'], [e for e in env.Edges() if abs(e.tangentAt(0).z) > .99])
    _repeated(B, env.intersect(base).Solids(), 'UNION', 'boss')


def _signature(step):
    return (step['operator'], tuple(sorted((k, str(v)) for k, v in step['args'].items() if k != 'location')))


def _grid(locations):
    """An axis-aligned grid: evenly spaced values on each axis whose every
    combination is one of the locations. Returns [(axis, count, pitch)] for
    the axes with more than one value, or None."""
    P = np.array(locations, float)
    tol = 1e-3 * (float(np.ptp(P, axis=0).max()) or 1.0)
    axes, corner = [], P.min(axis=0)
    for a in range(3):
        v = np.sort(P[:, a]);rows = [[v[0]]]
        for x in v[1:]:
            (rows[-1].append(x) if x - rows[-1][-1] <= tol else rows.append([x]))
        c = np.array([np.mean(r) for r in rows])
        if len(c) > 1:
            d = np.diff(c)
            if d.max() - d.min() > max(tol, .02 * d.mean()):
                return None
            axes.append((a, len(c), float(d.mean())))
    if not axes or math.prod(n for _, n, _ in axes) != len(P):
        return None
    cells = {tuple(int(round((p[a] - corner[a]) / pitch)) for a, _, pitch in axes) for p in P}
    if len(cells) != len(P) or np.linalg.norm(P[0] - corner) > tol:
        return None
    return axes


def _doubling(count):
    """Fewest Shift+D steps for a row of `count` copies when each step either
    copies the newest copies again (they stay selected) or first selects
    every cutter so far. Returns [('keep'|'all', pitches moved)]."""
    best, todo = {(1, 1): []}, [(1, 1)]
    while todo:
        nxt = []
        for t, b in todo:
            for kind, state, move in (('keep', (t + b, b), b), ('all', (2 * t, t), t)):
                if state[0] <= count and state not in best:
                    best[state] = best[(t, b)] + [(kind, move)];nxt.append(state)
        todo = nxt
    return min((v for (t, _), v in best.items() if t == count), key=len)


def _grid_plan(locations, firsts):
    """Row-by-row copy plan for a full grid, cheapest axis order first.
    Returns [('keep'|'all', offset) | ('extra', steps)] or None."""
    axes = _grid(locations)
    if axes is None or len(locations) < 3:
        return None
    moves = [i for i, st in enumerate(firsts) if st['operator'] == 'transform.translate']
    if any(isinstance(st.get('select'), dict) for st in firsts):
        moves = []            # edges picked by position belong to the first cutter only
    best = None
    for order in itertools.permutations(axes):
        plan = []
        for k, (a, n, pitch) in enumerate(order):
            unit = np.eye(3)[a] * pitch
            row = [(kind, unit * m) for kind, m in _doubling(n)]
            if k == 0 and moves and n > 2:
                # one more cutter added by hand can beat copying an odd row
                shorter = [(kind, unit * m) for kind, m in _doubling(n - 1)]
                extra = [dict(st) for st in firsts]
                i = moves[-1]
                extra[i] = dict(extra[i], args={'value': [round(v, 5) for v in
                                np.array(firsts[i]['args']['value']) + unit * (n - 1)]})
                if len(shorter) + len(extra) < len(row):
                    row = shorter + [('extra', extra)]
            plan += [(kind, v) if kind == 'extra' else ('all' if (k and not j) else kind, v)
                     for j, (kind, v) in enumerate(row)]
        cost = sum(len(v) if kind == 'extra' else 1 for kind, v in plan)
        if best is None or cost < best[0]:
            best = (cost, plan)
    return best[1] if best[0] < len(locations) - 1 else None


def _emit_patterns(B, steps, op, name, place=None):
    """Group identical primitives; one cutter + Shift+D copies per group."""
    groups = {}
    for st in steps:
        groups.setdefault(_signature(st), []).append(st)
    for k, same in enumerate(groups.values()):
        group = name if len(groups) == 1 else f'{name} {k + 1}'
        same.sort(key=lambda st: [round(c, 3) for c in st['args']['location']])
        if len(same) == 1:
            for st in B.placed(same[0]):
                B.add(group, st)
            B.boolean(group, op)
        else:
            B.array(group, B.placed(same[0]), [st['args']['location'] for st in same], op)


def _repeated(B, solids, op, name):
    prims, rest = [], []
    for solid in solids:
        if solid.Volume() < B.min_volume:
            B.simplified.append(f'{solid.Volume():.2f} mm³ sliver ({name})');continue
        rev = is_revolution(solid)
        if rev and len(rev) == 1:
            prims.append(B.primitive(rev[0], op))
        else:
            rest.append(solid)
    _emit_patterns(B, prims, op, name)
    for k, solid in enumerate(rest):
        B.emit(solid, op, f'{name} {len(prims) + k + 1}')


def _slot_cutter(B, a, b):
    """Rounded-end cutter (cube + full-round bevel) for two parallel equal
    cylinders. Returns (cube steps + bevel step, location) or None."""
    d = a['dir'];off = float(np.dot(b['loc'] - a['loc'], d))
    bt = (b['t0'] + off, b['t1'] + off) if np.dot(a['dir'], b['dir']) > 0 else (off - b['t1'], off - b['t0'])
    t0, t1 = min(a['t0'], bt[0]), max(a['t1'], bt[1])
    pa = a['loc'] + d * (t0 + t1) / 2
    pb = b['loc'] - off * d + d * (t0 + t1) / 2
    across = pb - pa
    unit = across / np.linalg.norm(across)
    if not (_axis_aligned(d) and _axis_aligned(unit)):
        return None
    third = np.cross(d, unit);r = a['r0']
    c = (pa + pb) / 2
    half = np.abs(d) * (t1 - t0) / 2 + np.abs(unit) * (np.linalg.norm(across) / 2 + r) + np.abs(third) * r
    lo, hi = B._extended(c - half, c + half, 'DIFFERENCE')
    mid, ext = (lo + hi) / 2, (hi - lo) / 2
    ue, te, de = abs(ext @ unit), abs(ext @ third), abs(ext @ d)
    edges = []
    for s1 in (-1, 1):
        for s2 in (-1, 1):
            p = mid + s1 * unit * ue + s2 * third * te
            edges.append([B.P(p - d * de), B.P(p + d * de)])
    size = [B.L(x) for x in hi - lo]
    add, *move = B.placed({'operator': 'mesh.primitive_cube_add', 'title': 'Add slot cutter',
                           'args': {'size': 1.0, 'location': B.P(mid)}})
    steps = [add] + axis_scales(size, 'Size the cutter') + move + [
             {'operator': 'mesh.bevel', 'title': 'Round the ends', 'select': {'edges_on': edges},
              'args': {'offset': B.L(r * FULL_ROUND), 'segments': SLOT_SEGMENTS}}]
    return steps, B.P(mid)


def _holes(B, infos, kept_holes):
    singles, slots, other = [], {}, []
    for k, g in enumerate(kept_holes):
        segs = segments(infos, sorted(g))
        cyl = [s for s in segs if s['kind'] == 'cylinder']
        if len(cyl) == 2 and len(segs) == 2 and abs(cyl[0]['r0'] - cyl[1]['r0']) < 1e-4 \
                and abs(abs(np.dot(cyl[0]['dir'], cyl[1]['dir'])) - 1) < 1e-6:
            made = _slot_cutter(B, *cyl)
            if made:
                steps, loc = made
                rel = sorted(sorted([round(x - l, 3) + 0. for x, l in zip(p, loc)] for p in e)
                             for e in steps[-1]['select']['edges_on'])
                key = (str(steps[1]['args']), str(steps[-1]['args']), str(rel))
                slots.setdefault(key, []).append(made)
                continue
        if len(segs) == 1:
            singles.append(B.primitive(segs[0], 'DIFFERENCE'))
        else:
            other.append(segs)
    for k, same in enumerate(slots.values()):
        group = 'slots' if len(slots) == 1 else f'slots {k + 1}'
        same.sort(key=lambda m: [round(c, 3) for c in m[1]])
        if len(same) == 1:
            for st in same[0][0]:
                B.add(group, dict(st))
            B.boolean(group, 'DIFFERENCE', 'linked')
        else:
            B.array(group, same[0][0], [m[1] for m in same], 'DIFFERENCE', select='linked')
    _emit_patterns(B, singles, 'DIFFERENCE', 'holes')
    for k, segs in enumerate(other):
        for s in segs:
            B.revolve(f'hole{k + 1}', s, 'DIFFERENCE')


def decompose(path, title=None):
    part = cq.importers.importStep(path).val()
    if len(part.Solids()) != 1:
        part = part.Solids()[0] if part.Solids() else part
    B = Builder(part, title or 'Part')
    infos = [describe(f) for f in part.Faces()]
    blends = blend_faces(infos, B.span)
    holes = hole_groups(infos, blends)

    # Remove holes first, then blends; anything OCC cannot remove stays in the body.
    body, kept_holes = part, []
    trial = defeature(part, [infos[i]['face'] for g in holes for i in g])
    if trial is not None and trial.isValid():
        body, kept_holes = trial, holes
    else:       # one at a time on the original part, keep those that work alone
        kept_holes = [g for g in holes if (lambda t: t is not None and t.isValid())(defeature(part, [infos[i]['face'] for i in g]))]
        trial = defeature(part, [infos[i]['face'] for g in kept_holes for i in g])
        body = trial if trial is not None and trial.isValid() else part
        kept_holes = kept_holes if body is not part else []
    # Blend faces are found again on the hole-free body (defeaturing makes new faces).
    binfos = [describe(f) for f in body.Faces()]
    bblends = blend_faces(binfos, B.span)
    base, kept_blends = remove_blends(body, binfos, sorted(bblends))

    # Sharp edges of the blends, in mm (normalized later: the origin may move).
    blend_edges = []
    for i in kept_blends:
        ends, offset = _sharp_edge(base, body.Faces(), binfos[i])
        if offset is None:
            B.simplified.append(f'blend face {i}: no straight sharp edge');continue
        blend_edges.append((bblends[i], round(offset, 3), ends))
    stock = cq.Solid.makeBox(*(B.hi - B.lo), pnt=cq.Vector(*B.lo))
    removed = sorted(stock.cut(base).Solids(), key=lambda s: -s.Volume())
    B.part = base
    B.stock_lo, B.stock_hi = B.lo, B.hi
    B.rounds = inside_rounds(base, B.span)
    B.cavities = inside_rounds(base, B.span, concave=True)
    tray = _tray(B, removed, blend_edges)
    if tray:
        base_kind = 'plane'
        _build_tray(B, base, tray, blend_edges)
        B.add_rounds()
    elif _revolution_base(B, base):
        base_kind = 'cube'
    else:
        base_kind = 'cube'
        blocks = _connected_order(chunks(base, B.span), B.span)
        # 1. stock: the bounding box, or for a sparse part the box of its main block
        # (the blend-free body: a pointed end whose tip a big round cut off
        # sticks out of the part's box, and Bevel needs that tip to round)
        slo, shi = _bbox(blocks[0]) if len(blocks) > 1 else _bbox(base)
        for st in axis_scales([round(float(x) * B.f / 2, 5) for x in shi - slo], 'Size the starting block', 'all_faces'):
            B.add('stock', st)
        move = B.P((slo + shi) / 2)
        if max(abs(c) for c in move) > 1e-6:
            B.add('stock', {'operator': 'transform.translate', 'title': 'Move into place', 'args': {'value': move}})
        B.stock_lo, B.stock_hi = slo, shi
        if len(blocks) > 1 or not (np.allclose(slo, B.lo) and np.allclose(shi, B.hi)):
            removed = sorted(cq.Solid.makeBox(*(shi - slo), pnt=cq.Vector(*slo)).cut(blocks[0]).Solids(), key=lambda q: -q.Volume())
        # 2. body: alternating cut/add from the stock; rounds added whole
        B.emit_pieces(removed, 'DIFFERENCE', 'body', after=B.add_rounds)   # rounds now, so later cuts never leave an empty mesh
        # 3. the other blocks of a sparse part, added on
        for k, block in enumerate(blocks[1:]):
            B.emit(block, 'UNION', f'block{k + 2}')
            B.add_rounds()
    # 3. edge blends, grouped by size
    bevels = {}
    for kind, offset, ends in blend_edges:
        bevels.setdefault((kind, offset), []).append([B.P(ends[0]), B.P(ends[1])])
    for (kind, offset), edges in sorted(bevels.items(), key=lambda kv: -kv[0][1]):
        B.bevel(f'{kind} {offset:g}', edges, offset, FILLET_SEGMENTS if kind == 'fillet' else 1)
    # 4. holes, countersinks, slots (measured against the finished part)
    B.part = part
    _holes(B, infos, kept_holes)
    lesson = {'format': FORMAT, 'title': B.title, 'base': {'kind': base_kind},
              'unit': f'1 Blender unit = {1 / B.f:.3g} mm', 'steps': B.steps,
              'source_scale': {'center_mm': B.center.round(5).tolist(), 'mm_per_unit': 1 / B.f},
              'simplified': B.simplified,
              'not_removed': {'holes': len(holes) - len(kept_holes), 'blends': len(bblends) - len(kept_blends) - (4 if tray and tray.get('implicit_inner') else 0)}}
    return lesson, part, B


def reference_mesh(part, B, tol=.05):
    vs, ts = part.tessellate(tol)
    return {'vertices': [B.P((v.x, v.y, v.z)) for v in vs], 'faces': [list(t) for t in ts]}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        raise SystemExit('usage: decompose.py PART.step OUT_lesson.json [OUT_reference.json]')
    src, out = argv[0], argv[1]
    lesson, part, B = decompose(src)
    with open(out, 'w', encoding='utf8') as fh:
        json.dump(lesson, fh, indent=1)
    if len(argv) > 2:
        with open(argv[2], 'w', encoding='utf8') as fh:
            json.dump(reference_mesh(part, B), fh)
    groups = {}
    for s in lesson['steps']:
        groups.setdefault(s['group'], []).append(s['operator'].split('.')[1])
    for g, ops in groups.items():
        print(f'  {g:14s} {", ".join(ops)}')
    print(f"[decompose] {len(lesson['steps'])} steps; simplified={lesson['simplified']}; not removed={lesson['not_removed']}")


if __name__ == '__main__':
    main()
