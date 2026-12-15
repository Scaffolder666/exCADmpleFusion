"""P0-B: feature-based reconstruction, stage 1 (Extrude only, 2026-12-15).

A second, independent workflow generator next to decompose.py (P0-A, Boolean
decomposition), which it does not change. It recognises a part that is ONE
constant section pushed along one direction (a single extrude) and writes the
same computed-lesson shape decompose.py writes, so the existing P1 tools
(workflow.from_computed, validation, rule_content, tutorial_content) take it
unchanged.

How the section (profile) is made is recorded separately, because it decides
what a learner learns:
  imported     the exact outline is placed in as a starting mesh, then one
               Extrude. Geometry only; nothing about drawing the profile is
               taught. Kept as the geometric baseline.
  constructed  the outline is built with operations a learner performs in
               Blender (rectangle + Bisect, circle, Spin, Spin-duplicate for a
               repeated tooth, Boolean), then Extrude. Recognised shapes:
                 polygon   lines only: rectangle with corners cut by Bisect
                 segment   one circle and straight cuts: block ∩ cylinder
                 strip     constant-width band along lines and arcs: push
                           the end edge forward (Extrude) and round bends (Spin)
                 pattern   N-fold repeated tooth on a circle: one tooth,
                           Spin-duplicate, root cylinder, Union
               Anything else is not constructed (no fallback is invented).

The Blender frame: the extrude direction becomes +Z (the compiler extrudes
along global Z), the longest straight profile edge lies along X, the part is
centred and scaled to TARGET_SPAN like decompose.py.
"""
from __future__ import annotations

import math

import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Cylinder

FORMAT = 'excadmple.native-ops.v1'
TARGET_SPAN = 4.0
ANG = math.radians(.5)
SAGITTA = .001 * 4.0                # arcs become straight segments bowing at most 0.1 % of the span


def segments(r, angle=2 * math.pi):
    """How many straight pieces an arc of radius r (Blender units) needs."""
    step = 2 * math.acos(max(-1.0, 1 - SAGITTA / max(r, 1e-9)))
    n = max(2, math.ceil(abs(angle) / step))
    return n if angle != 2 * math.pi else max(8, 8 * math.ceil(n / 8))


# ---------------------------------------------------------------- B-rep reading
def _v(p):
    return np.array([p.X(), p.Y(), p.Z()], float)


def _par(a, b):
    return abs(abs(float(np.dot(a, b))) - 1) < 1 - math.cos(ANG)


def extrude_direction(solid):
    """The direction every face fits (caps: planes with normal along it; sides:
    planes across it, cylinders along it). None if no direction fits all."""
    faces = []
    for f in solid.Faces():
        s = BRepAdaptor_Surface(f.wrapped)
        t = s.GetType()
        if t == GeomAbs_Plane:
            faces.append(('plane', _v(s.Plane().Axis().Direction()), f))
        elif t == GeomAbs_Cylinder:
            faces.append(('cyl', _v(s.Cylinder().Axis().Direction()), f))
        else:
            return None, None
    cands = [d for k, d, _ in faces]
    for d in sorted(cands, key=lambda d: 0):
        d = d / np.linalg.norm(d)
        ok = all((k == 'plane' and (_par(n, d) or abs(np.dot(n, d)) < math.sin(ANG))) or (k == 'cyl' and _par(n, d))
                 for k, n, _ in faces)
        if ok:
            caps = [f for k, n, f in faces if k == 'plane' and _par(n, d)]
            return d, caps
    return None, None


def ordered_edges(wire):
    """Edges of a wire in walking order: (kind, start, end, extra)."""
    ex = BRepTools_WireExplorer(wire.wrapped)
    out = []
    while ex.More():
        e = cq.Edge(ex.Current())
        c = BRepAdaptor_Curve(e.wrapped)
        a, b = np.array(e.startPoint().toTuple()), np.array(e.endPoint().toTuple())
        if ex.Orientation().name == 'TopAbs_REVERSED' or ex.Orientation() == 1:
            a, b = b, a
        if c.GetType() == GeomAbs_Line:
            out.append({'kind': 'line', 'a': a, 'b': b})
        elif c.GetType() == GeomAbs_Circle:
            ci = c.Circle()
            mid = np.array(e.positionAt(.5).toTuple())
            out.append({'kind': 'arc', 'a': a, 'b': b, 'c': _v(ci.Location()), 'r': ci.Radius(), 'm': mid})
        else:
            out.append({'kind': 'other', 'a': a, 'b': b})
        ex.Next()
    # make the chain continuous (edge orientation in the wire is not reliable)
    if len(out) > 1:
        e0, e1 = out[0], out[1]
        if min(np.linalg.norm(e0['a'] - e1['a']), np.linalg.norm(e0['a'] - e1['b'])) < \
           min(np.linalg.norm(e0['b'] - e1['a']), np.linalg.norm(e0['b'] - e1['b'])):
            e0['a'], e0['b'] = e0['b'], e0['a']
        for prev, cur in zip(out, out[1:]):
            if np.linalg.norm(prev['b'] - cur['b']) < np.linalg.norm(prev['b'] - cur['a']):
                cur['a'], cur['b'] = cur['b'], cur['a']
    return out


class Frame:
    """World mm -> Blender units: rotate (u, v, d) onto (X, Y, Z), centre, scale."""

    def __init__(self, solid, d, u):
        u = u - np.dot(u, d) * d
        self.R = np.array([u / np.linalg.norm(u), np.cross(d, u / np.linalg.norm(u)), d])
        # centre/scale from the tessellated part (arcs bulge past vertices)
        vs, _ = solid.tessellate(.05)
        tp = np.array([[p.x, p.y, p.z] for p in vs]) @ self.R.T
        lo, hi = tp.min(0), tp.max(0)
        self.c = (lo + hi) / 2
        self.span = float(max(hi - lo))
        self.f = TARGET_SPAN / self.span

    def P(self, p):
        return [round(float(x), 5) for x in (self.R @ np.asarray(p, float) - self.c) * self.f]

    def P2(self, p):
        return np.array(self.P(p)[:2])

    def L(self, x):
        return round(float(x) * self.f, 5)


# ---------------------------------------------------------------- lesson building
class Lesson:
    def __init__(self):
        self.steps = []

    def add(self, group, op, args, title, select='keep'):
        self.steps.append({'operator': op, 'args': args, 'title': title, 'select': select,
                           'mode': 'EDIT_MESH', 'duration': 6, 'id': f's{len(self.steps) + 1}', 'group': group})


def _plane_rect(L, group, lo, hi, z, title):
    """Default plane (2 x 2 at the origin) -> rectangle lo..hi at height z."""
    size = [round((hi[0] - lo[0]) / 2, 5), round((hi[1] - lo[1]) / 2, 5), 1.0]
    L.add(group, 'transform.resize', {'value': size}, title, 'all_faces')
    L.steps[-1]['starting_shape'] = 'plane'
    move = [round((hi[0] + lo[0]) / 2, 5), round((hi[1] + lo[1]) / 2, 5), round(z, 5)]
    if max(abs(x) for x in move) > 1e-6:
        L.add(group, 'transform.translate', {'value': move}, 'Move into place')


def _cut_line(L, group, a, b, inside, z):
    """Bisect along line a-b, removing the side away from `inside`."""
    t = b - a
    n = np.array([t[1], -t[0]]) / np.linalg.norm(t)
    if np.dot(inside - a, n) > 0:
        n = -n                       # clear_outer removes the side the normal points to
    L.add(group, 'mesh.bisect', {'plane_co': [round(float(a[0]), 5), round(float(a[1]), 5), round(z, 5)],
                                 'plane_no': [round(float(n[0]), 6), round(float(n[1]), 6), 0.0],
                                 'clear_outer': True, 'use_fill': False}, 'Cut along the edge', 'all_faces')


def _x2(a, b):
    return float(a[0] * b[1] - a[1] * b[0])


def _poly_area(P):
    x, y = P[:, 0], P[:, 1]
    return .5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _sample(edges, F, n=0):
    """Outline points: every arc in at least n pieces (and fine enough to
    bow under SAGITTA), every line by its start point."""
    pts = []
    for e in edges:
        if e['kind'] == 'arc':
            c, a = F.P2(e['c']), F.P2(e['a'])
            b, m = F.P2(e['b']), F.P2(e['m'])
            t0 = math.atan2(*(a - c)[::-1]); tm = math.atan2(*(m - c)[::-1]); t1 = math.atan2(*(b - c)[::-1])
            sw = _sweep(t0, tm, t1)
            r = np.linalg.norm(a - c)
            k = max(n, segments(r, sw))
            pts += [c + r * np.array([math.cos(t0 + sw * i / k), math.sin(t0 + sw * i / k)]) for i in range(k)]
        else:
            pts.append(F.P2(e['a']))
    return np.array(pts)


def _sweep(t0, tm, t1):
    """Signed angle from t0 to t1 passing through tm."""
    s = (t1 - t0) % (2 * math.pi)
    sm = (tm - t0) % (2 * math.pi)
    return s if sm < s else s - 2 * math.pi


# ---- recognisers: each returns a list of steps or None ----------------------
def polygon(L, edges, F, z0, h):
    if any(e['kind'] != 'line' for e in edges):
        return None
    P = np.array([F.P2(e['a']) for e in edges])
    if len(P) < 3:
        return None
    lo, hi = P.min(0), P.max(0)
    _plane_rect(L, 'outline', lo, hi, z0, 'Rectangle around the outline')
    inside = P.mean(0)
    # a convex outline only: every edge cut keeps the inside
    cross = [_x2(P[(i + 1) % len(P)] - P[i], P[(i + 2) % len(P)] - P[(i + 1) % len(P)]) for i in range(len(P))]
    if not (all(c > -1e-9 for c in cross) or all(c < 1e-9 for c in cross)):
        return None
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        on_box = any(abs(a[k] - b[k]) < 1e-5 and (abs(a[k] - lo[k]) < 1e-5 or abs(a[k] - hi[k]) < 1e-5) for k in (0, 1))
        if not on_box:
            _cut_line(L, 'outline', a, b, inside, z0)
    return 'polygon'


def segment(L, edges, F, z0, h):
    arcs = [e for e in edges if e['kind'] == 'arc']
    if not arcs or any(e['kind'] not in ('arc', 'line') for e in edges):
        return None
    c, r = arcs[0]['c'], arcs[0]['r']
    if any(np.linalg.norm(e['c'] - c) > 1e-4 * F.span or abs(e['r'] - r) > 1e-4 * F.span for e in arcs):
        return None
    P = _sample(edges, F)
    lo, hi = P.min(0), P.max(0)
    lines = [e for e in edges if e['kind'] == 'line']
    # every straight edge must lie on the bounding box: then box ∩ cylinder is the outline
    for e in lines:
        a, b = F.P2(e['a']), F.P2(e['b'])
        if not any(abs(a[k] - b[k]) < 1e-4 and min(abs(a[k] - lo[k]), abs(a[k] - hi[k])) < 1e-4 for k in (0, 1)):
            return None
    g = 'block and circle'
    size = [round((hi[0] - lo[0]) / 2, 5), round((hi[1] - lo[1]) / 2, 5), round(h / 2, 5)]
    L.add(g, 'transform.resize', {'value': size}, 'Size the block', 'all_faces')
    L.steps[-1]['starting_shape'] = 'cube'
    L.add(g, 'transform.translate', {'value': [round((hi[0] + lo[0]) / 2, 5), round((hi[1] + lo[1]) / 2, 5), round(z0 + h / 2, 5)]},
          'Move into place')
    cc = F.P(c)
    L.add(g, 'mesh.primitive_cylinder_add', {'radius': F.L(r), 'depth': round(h * 1.2, 5),
                                             'location': [cc[0], cc[1], round(z0 + h / 2, 5)], 'rotation': [0.0, 0.0, 0.0],
                                             'vertices': segments(F.L(r))}, 'Add cylinder')
    L.add(g, 'mesh.intersect_boolean', {'operation': 'INTERSECT', 'solver': 'EXACT'}, 'Intersect')
    return 'segment'


def strip(L, edges, F, z0, h):
    """Constant-width band: pair every edge with an offset partner."""
    if any(e['kind'] not in ('line', 'arc') for e in edges):
        return None
    E = []
    for e in edges:
        d = {'kind': e['kind'], 'a': F.P2(e['a']), 'b': F.P2(e['b'])}
        if e['kind'] == 'arc':
            d['c'], d['m'] = F.P2(e['c']), F.P2(e['m'])
            d['r'] = float(np.linalg.norm(d['a'] - d['c']))
        E.append(d)
    n = len(E)
    partner = [None] * n
    for i, a in enumerate(E):
        for j, b in enumerate(E):
            if i == j or a['kind'] != b['kind']:
                continue
            if a['kind'] == 'arc' and np.linalg.norm(a['c'] - b['c']) < 1e-3 and abs(a['r'] - b['r']) > 1e-3:
                partner[i] = (j, abs(a['r'] - b['r']))
            if a['kind'] == 'line':
                ta, tb = a['b'] - a['a'], b['b'] - b['a']
                if np.linalg.norm(ta) < 1e-6 or np.linalg.norm(tb) < 1e-6:
                    continue
                ua = ta / np.linalg.norm(ta)
                if abs(np.dot(ua, tb / np.linalg.norm(tb)) + 1) < 1e-4:       # antiparallel
                    off = abs(_x2(ua, b['a'] - a['a']))
                    s = sorted([np.dot(b['a'] - a['a'], ua), np.dot(b['b'] - a['a'], ua)])
                    if off > 1e-4 and s[1] > 1e-4 and s[0] < np.linalg.norm(ta) - 1e-4:
                        partner[i] = (j, off)
    widths = [p[1] for p in partner if p]
    if len(widths) < 4:
        return None
    w = float(np.median(widths))
    if sum(1 for x in widths if abs(x - w) < 1e-3 * TARGET_SPAN) < .7 * len(widths):
        return None
    # side = longest run of partnered edges in walking order
    best, run = (0, 0), None
    for s in range(n):
        if partner[s] and not partner[(s - 1) % n]:
            k = s
            while partner[k % n] and k - s < n:
                k += 1
            if k - s > best[1] - best[0]:
                best = (s, k)
    if best[1] - best[0] < 3:
        return None
    side = [E[k % n] for k in range(*best)]
    # walking along this side, the band lies to one side: the partner's offset
    first = side[0]
    j, _ = partner[best[0] % n]
    if first['kind'] == 'line':
        t = (first['b'] - first['a']) / np.linalg.norm(first['b'] - first['a'])
        left = np.array([-t[1], t[0]])
        sgn = 1 if np.dot(E[j]['a'] - first['a'], left) > 0 else -1
    else:
        sgn = None
    # start from the longest straight piece: a rectangle w wide
    lines = [(np.linalg.norm(e['b'] - e['a']), i) for i, e in enumerate(side) if e['kind'] == 'line']
    if not lines:
        return None
    _, i0 = max(lines)
    e0 = side[i0]
    t = (e0['b'] - e0['a']) / np.linalg.norm(e0['b'] - e0['a'])
    left = np.array([-t[1], t[0]])
    pj = E[partner[best[0] + i0 if False else (best[0] + i0) % n][0]]
    sgn = 1 if np.dot(pj['a'] - e0['a'], left) > 0 else -1
    off = sgn * w * left                      # from this side across the band
    g = 'band'
    a, b = e0['a'], e0['b']
    if abs(t[1]) > 1e-6:                      # the frame puts the longest line along X
        return None
    quad = np.array([a, b, b + off, a + off])
    _plane_rect(L, g, quad.min(0), quad.max(0), z0, 'Rectangle for the straight part')

    def edge_sel(p, q):
        return {'edges_on': [[[round(float(p[0]), 5), round(float(p[1]), 5), round(z0, 5)],
                              [round(float(q[0]), 5), round(float(q[1]), 5), round(z0, 5)]]]}

    def grow(seq, start_p, start_q):
        sel = edge_sel(start_p, start_q)
        for e in seq:
            if e['kind'] == 'line':
                v = e['b'] - e['a']
                L.add(g, 'mesh.extrude_region_move', {}, 'Extrude the end edge', sel)
                L.add(g, 'transform.translate', {'value': [round(float(v[0]), 5), round(float(v[1]), 5), 0.0]}, 'Pull it along')
            else:
                c = e['c']
                t0 = math.atan2(*(e['a'] - c)[::-1]); tm = math.atan2(*(e['m'] - c)[::-1]); t1 = math.atan2(*(e['b'] - c)[::-1])
                sw = _sweep(t0, tm, t1)
                L.add(g, 'mesh.spin', {'angle': round(-sw, 6), 'axis': [0.0, 0.0, 1.0],   # Blender's Spin turns clockwise about +Z for a positive angle (measured)
                                  
                                       'center': [round(float(c[0]), 5) + 0.0, round(float(c[1]), 5) + 0.0, round(z0, 5)],
                                       'steps': segments(float(np.linalg.norm(e['a'] - c)), sw), 'dupli': False},
                      'Spin the end edge round the bend', sel)
            sel = 'keep'
    grow(side[i0 + 1:], b, b + off)
    back = [dict(e, a=e['b'], b=e['a']) for e in reversed(side[:i0])]
    grow(back, a, a + off)
    return 'strip'


def pattern(L, edges, F, z0, h):
    """N-fold repeated tooth on a circle (gear): one tooth, Spin-duplicate, root disk."""
    P = _sample(edges, F, 12)
    c = P.mean(0)             # equal samples on every tooth: the mean is the centre
    rad = np.linalg.norm(P - c, axis=1)
    ang = np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0])
    r_root, r_tip = float(rad.min()), float(rad.max())
    if r_tip - r_root < .02 * r_tip:
        return None
    for N in range(40, 2, -1):
        if len(edges) % N:
            continue
        rot = np.array([[math.cos(2 * math.pi / N), -math.sin(2 * math.pi / N)], [math.sin(2 * math.pi / N), math.cos(2 * math.pi / N)]])
        Q = (P - c) @ rot.T + c
        dist = np.min(np.linalg.norm(Q[:, None] - P[None], axis=2), axis=1)
        if dist.max() < .01 * r_tip:
            break
    else:
        return None
    # one tooth: points in the sector around the tooth whose tip is nearest +Y
    tip_angles = ang[rad > r_tip - .02 * (r_tip - r_root)]
    off = lambda a: (a - math.pi / 2 + math.pi) % (2 * math.pi) - math.pi      # angle from +Y
    near = float(tip_angles[np.argmin(np.abs(off(tip_angles)))])
    tip = tip_angles[np.abs((tip_angles - near + math.pi) % (2 * math.pi) - math.pi) < math.pi / N]
    phi = near + float(np.mean((tip - near + math.pi) % (2 * math.pi) - math.pi))   # centre of that tooth's tip
    # tooth-local coordinates: x across the tooth, y along its radius
    rot = phi - math.pi / 2
    if abs(rot) > 1e-4:
        raise _Turn(rot)      # rebuild the frame so this tooth points along +Y
    Rm = np.array([[math.cos(-rot), -math.sin(-rot)], [math.sin(-rot), math.cos(-rot)]])
    T = (P - c) @ Rm.T
    sec = np.abs(np.arctan2(T[:, 0], T[:, 1])) < math.pi / N
    T = T[sec]
    flank = T[(np.linalg.norm(T, axis=1) > r_root + .05 * (r_tip - r_root)) & (np.linalg.norm(T, axis=1) < r_tip - .05 * (r_tip - r_root))]
    right, leftp = flank[flank[:, 0] > 0], flank[flank[:, 0] < 0]
    if len(right) < 3 or len(leftp) < 3:
        return None
    # straight flank through the flank points (least squares x = a*y + b)
    fits = []
    for pts in (right, leftp):
        A = np.c_[pts[:, 1], np.ones(len(pts))]
        fits.append(np.linalg.lstsq(A, pts[:, 0], rcond=None)[0])
    half_tip = max(abs(fits[0][0] * r_tip + fits[0][1]), abs(fits[1][0] * r_tip + fits[1][1]))
    y0 = r_root - .5 * (r_tip - r_root)           # reach well into the root disk
    half_bot = max(abs(fits[0][0] * y0 + fits[0][1]), abs(fits[1][0] * y0 + fits[1][1]))
    while math.hypot(half_bot, y0) > r_root * .999:
        y0 -= .05 * (r_tip - r_root)
        half_bot = max(abs(fits[0][0] * y0 + fits[0][1]), abs(fits[1][0] * y0 + fits[1][1]))
    if y0 <= 0:
        return None
    g = 'one tooth'
    # rectangle in tooth coordinates, then rotated into place
    _plane_rect(L, g, c + np.array([-half_bot, y0]), c + np.array([half_bot, r_tip]), z0, 'Rectangle for one tooth')
    for (aa, bb_) in fits:
        p0 = c + np.array([aa * y0 + bb_, y0]); p1 = c + np.array([aa * r_tip + bb_, r_tip])
        _cut_line(L, g, p0, p1, c + np.array([0.0, (y0 + r_tip) / 2]), z0)
    L.add(g, 'mesh.extrude_region_move', {'distance': round(h, 5)}, 'Extrude the tooth', 'all_faces')
    g = f'{N} teeth'
    L.add(g, 'mesh.spin', {'angle': round(2 * math.pi * (N - 1) / N, 6), 'axis': [0.0, 0.0, 1.0],
                           'center': [round(float(c[0]), 5) + 0.0, round(float(c[1]), 5) + 0.0, round(z0, 5)],
                           'steps': N - 1, 'dupli': True}, f'Copy the tooth round the circle ({N} in all)', 'linked')
    g = 'root disk'
    # The disk is made 0.2 % taller than the teeth: with flush top and bottom
    # faces Blender's Boolean drops a tooth (measured on V27, 2026-12-15).
    L.add(g, 'mesh.primitive_cylinder_add', {'radius': round(r_root, 5), 'depth': round(h * 1.002, 5),
                                             'location': [round(float(c[0]), 5), round(float(c[1]), 5), round(z0 + h / 2, 5)],
                                             'rotation': [0.0, 0.0, 0.0], 'vertices': N * math.ceil(segments(r_root) / N)}, 'Add the root cylinder')
    L.add(g, 'mesh.intersect_boolean', {'operation': 'UNION', 'solver': 'EXACT'}, 'Join teeth and disk (Union)')
    return f'pattern {N}'


def trace(L, edges, F, z0, h):
    # Make Face (F) on a drawn outline points its normal away from the object
    # origin (measured on R_56793: drawn at z<0 it faced down, at z>0 up,
    # whichever way the outline was drawn). Extrusion must follow the normal or
    # the solid is inside out, so: draw on the bottom cap, extrude down by the
    # height, then move the solid up by the height into place.
    return _trace(L, edges, F, z0, h)


def _trace(L, edges, F, z0, h):
    """Any outline of lines and arcs, drawn the way one draws in Blender:
    one vertex, then Extrude (E) along each straight edge and Spin round each
    arc, then Make Face (F) closes the outline. Sketch-like: every outline
    edge is one learner action, so it teaches tracing, not structure."""
    if any(e['kind'] not in ('line', 'arc') for e in edges):
        return None
    k = max((i for i, e in enumerate(edges) if e['kind'] == 'line'),
            key=lambda i: np.linalg.norm(edges[i]['b'] - edges[i]['a']), default=None)
    if k is None:
        return None
    seq = edges[k + 1:] + edges[:k]          # the longest line is left for Make Face to close
    E = [{'kind': e['kind'], 'a': F.P2(e['a']), 'b': F.P2(e['b']),
          **({'c': F.P2(e['c']), 'm': F.P2(e['m'])} if e['kind'] == 'arc' else {})} for e in seq]
    g = 'outline'
    L.add(g, 'mesh.merge', {'type': 'CENTER'}, 'Merge the plane to one vertex', 'all_verts')
    s0 = E[0]['a']
    L.add(g, 'transform.translate', {'value': [round(float(s0[0]), 5), round(float(s0[1]), 5), round(z0, 5)]},
          'Move it to the first corner')
    for e in E:
        if e['kind'] == 'line':
            v = e['b'] - e['a']
            if np.linalg.norm(v) < 1e-5:
                continue
            L.add(g, 'mesh.extrude_vertices_move', {}, 'Extrude the vertex')
            L.add(g, 'transform.translate', {'value': [round(float(v[0]), 5), round(float(v[1]), 5), 0.0]}, 'Along the edge')
        else:
            c = e['c']
            t0 = math.atan2(*(e['a'] - c)[::-1]); tm = math.atan2(*(e['m'] - c)[::-1]); t1 = math.atan2(*(e['b'] - c)[::-1])
            sw = _sweep(t0, tm, t1)
            L.add(g, 'mesh.spin', {'angle': round(-sw, 6), 'axis': [0.0, 0.0, 1.0],   # Blender's Spin turns clockwise about +Z for a positive angle (measured)
                                  
                                   'center': [round(float(c[0]), 5) + 0.0, round(float(c[1]), 5) + 0.0, round(z0, 5)],
                                   'steps': segments(float(np.linalg.norm(e['a'] - c)), sw), 'dupli': False},
                  'Spin the vertex round the arc')
    L.add(g, 'mesh.edge_face_add', {}, 'Close the outline into a face (F)', 'all_verts')
    return 'trace'


RECOGNISERS = (polygon, segment, strip, pattern, trace)


class _Turn(Exception):
    def __init__(self, angle):
        self.angle = angle


def recognise(path, mode='constructed'):
    """Returns (lesson, part, frame, info) or raises ValueError (not a single extrude)."""
    part = cq.importers.importStep(path).val()
    solid = max(part.Solids(), key=lambda s: s.Volume())
    d, caps = extrude_direction(solid)
    if d is None:
        raise ValueError('not a single-direction extrude: some face fits no extrude')
    heights = sorted({round(float(np.dot(np.array(f.Center().toTuple()), d)), 6) for f in caps})
    if len(heights) != 2:
        raise ValueError(f'stepped extrude ({len(heights) - 1} slabs): not in stage 1')
    bottom = min(caps, key=lambda f: float(np.dot(np.array(f.Center().toTuple()), d)))
    if len([f for f in caps if abs(float(np.dot(np.array(f.Center().toTuple()), d)) - heights[0]) < 1e-6]) != 1:
        raise ValueError('several separate sections: not in stage 1')
    if bottom.innerWires():
        raise ValueError('section with holes: not in stage 1')
    raw = ordered_edges(bottom.outerWire())
    lines = [e for e in raw if e['kind'] == 'line']
    if lines:
        e = max(lines, key=lambda e: np.linalg.norm(e['b'] - e['a']))
        u = (e['b'] - e['a']) / np.linalg.norm(e['b'] - e['a'])
    else:
        u = np.eye(3)[int(np.argmin(np.abs(d)))]
    F = Frame(solid, d, u)
    z0 = F.P(bottom.Center().toTuple())[2]
    h = F.L(heights[1] - heights[0])
    L = Lesson()
    info = {'direction_mm': [round(float(x), 6) for x in d], 'height': h, 'profile_edges': len(raw),
            'profile_kinds': {k: sum(1 for e in raw if e['kind'] == k) for k in ('line', 'arc', 'other')}}
    base = {'kind': 'plane'}
    if mode == 'imported':
        P = _sample(raw, F)
        if _poly_area(P) < 0:
            P = P[::-1]
        base = {'kind': 'mesh', 'vertices': [[round(float(x), 5), round(float(y), 5), round(z0, 5)] for x, y in P],
                'faces': [list(range(len(P)))]}
        L.add('extrude', 'mesh.extrude_region_move', {'distance': round(h, 5)}, 'Extrude the outline', 'all_faces')
        info['profile'] = 'imported'
        info['recogniser'] = None
    else:
        kind = None
        for rec in RECOGNISERS:
            L.steps = []
            try:
                kind = rec(L, raw, F, z0, h)
            except _Turn as t:        # turn the frame about Z, then try again
                u2 = math.cos(t.angle) * F.R[0] + math.sin(t.angle) * F.R[1]
                F = Frame(solid, d, u2)
                z0 = F.P(bottom.Center().toTuple())[2]
                L.steps = []
                kind = rec(L, raw, F, z0, h)
            if kind:
                break
        if not kind:
            raise ValueError('outline shape not recognised: no learnable construction')
        if kind in ('polygon', 'strip', 'trace'):
            L.add('extrude', 'mesh.extrude_region_move', {'distance': round(-h if kind == 'trace' else h, 5)},
                  'Extrude the outline', 'all_faces')
            if kind == 'trace':
                L.add('extrude', 'transform.translate', {'value': [0.0, 0.0, round(h, 5)]}, 'Move the solid up into place', 'all_faces')
        if kind == 'segment':
            base = {'kind': 'cube'}
        info['profile'] = 'constructed'
        info['recogniser'] = kind
    lesson = {'format': FORMAT, 'title': path.rsplit('/', 1)[-1].rsplit('.', 1)[0], 'base': base,
              'unit': f'1 Blender unit = {1 / F.f:.3g} mm', 'steps': L.steps,
              'source_scale': {'center_mm': [round(float(x), 5) for x in F.R.T @ F.c], 'mm_per_unit': 1 / F.f,
                               'rotation_rows': F.R.round(6).tolist()},
              'simplified': [], 'not_removed': {'holes': 0, 'blends': 0}}
    return lesson, solid, F, info


def reference_mesh(solid, F, tol=.05):
    vs, ts = solid.tessellate(tol)
    return {'vertices': [F.P((v.x, v.y, v.z)) for v in vs], 'faces': [list(t) for t in ts]}
