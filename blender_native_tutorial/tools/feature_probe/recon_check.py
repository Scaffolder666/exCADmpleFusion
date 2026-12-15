"""Kernel-level check: rebuild a solid with extrude / revolve and measure the miss.

stepped extrude along d: cut the part at every cap height (planes with normal
parallel d); each slab between two heights is replaced by a prism of its
mid-height section.  revolve about axis a: the section in a half-plane through
a, revolved 360 deg.  miss = vol(part XOR rebuild) / vol(part).
Measurement only. usage: recon_check.py OUT.json STEP...
"""
import json, sys, math, signal
import numpy as np
import cadquery as cq
from OCP.gp import gp_Pln, gp_Pnt, gp_Dir, gp_Vec, gp_Ax1, gp_Ax3
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE
sys.path.insert(0, __import__('os').path.dirname(__file__))
from probe_features import face_info, revolve_fit, directions, extrude_ok, parallel


def vol(s):
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(s, g); return abs(g.Mass())


def common(a, b):
    op = BRepAlgoAPI_Common(a, b); op.Build(); return op.Shape()


def nfaces(s):
    e, n = TopExp_Explorer(s, TopAbs_FACE), 0
    while e.More(): n += 1; e.Next()
    return n


def plane_face(p, n, R, half_axis=None):
    ax = gp_Ax3(gp_Pnt(*p), gp_Dir(*n), gp_Dir(*half_axis)) if half_axis is not None else gp_Ax3(gp_Pnt(*p), gp_Dir(*n))
    if half_axis is None:
        return BRepBuilderAPI_MakeFace(gp_Pln(ax), -R, R, -R, R).Face()
    return BRepBuilderAPI_MakeFace(gp_Pln(ax), 0, R, -R, R).Face()   # half plane: u>=0 (x dir = radial)


def any_perp(a):
    t = np.array([1, 0, 0]) if abs(a[0]) < .9 else np.array([0, 1, 0])
    u = np.cross(a, t); return u / np.linalg.norm(u)


def stepped_extrude(sol, d, F, R, V):
    c = np.array(sol.Center().toTuple())
    hs = sorted({round(float(np.dot(f['p'], d)), 6) for f in F if f['kind'] == 'plane' and parallel(f['n'], d)})
    pts = [np.array(v.toTuple()) for v in sol.Vertices()]
    lo, hi = min(np.dot(p, d) for p in pts), max(np.dot(p, d) for p in pts)
    hs = sorted({lo, hi, *[h for h in hs if lo - 1e-6 <= h <= hi + 1e-6]})
    hs = [h for i, h in enumerate(hs) if i == 0 or h - hs[i - 1] > 1e-6 * R]
    rec, com, slabs, loops = 0.0, 0.0, 0, 0
    base = c - np.dot(c, d) * d
    for a, b in zip(hs, hs[1:]):
        m = (a + b) / 2
        sec = common(sol.wrapped, plane_face(base + m * d, d, R))
        if nfaces(sec) == 0:
            continue
        slabs += 1; loops += nfaces(sec)
        sec0 = sec  # translate the section to height a and extrude b-a
        from OCP.gp import gp_Trsf
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        t = gp_Trsf(); t.SetTranslation(gp_Vec(*((a - m) * d)))
        s0 = BRepBuilderAPI_Transform(sec0, t, True).Shape()
        pr = BRepPrimAPI_MakePrism(s0, gp_Vec(*((b - a) * d))).Shape()
        rec += vol(pr); com += vol(common(sol.wrapped, pr))
    return (V + rec - 2 * com) / V, slabs, loops


def revolve(sol, a, q, R, V):
    u = any_perp(a)
    # half plane containing the axis: normal = a x u, x-dir = u
    n = np.cross(a, u)
    sec = common(sol.wrapped, plane_face(q, n, R, half_axis=u))
    if nfaces(sec) == 0:
        return 1.0, 0
    rv = BRepPrimAPI_MakeRevol(sec, gp_Ax1(gp_Pnt(*q), gp_Dir(*a)), 2 * math.pi).Shape()
    r = vol(rv)
    return (V + r - 2 * vol(common(sol.wrapped, rv))) / V, nfaces(sec)


class TO(Exception): pass
def alarm(*_): raise TO()


def check(path):
    shape = cq.importers.importStep(path).val()
    sol = max(shape.Solids(), key=lambda s: s.Volume())
    F = [face_info(f) for f in sol.Faces()]
    if len(F) > 1200:
        return {'skip': f'{len(F)} faces'}
    bb = sol.BoundingBox(); span = max(bb.xlen, bb.ylen, bb.zlen); R = 4 * span
    V = sol.Volume(); total = sum(f['area'] for f in F)
    out = {'faces': len(F)}
    # revolve: best axis
    cands = [f for f in F if 'a' in f and f['kind'] != 'plane']
    best = None
    for f in cands:
        a = f['a'] / np.linalg.norm(f['a'])
        sc = sum(g['area'] for g in F if 'a' in g and g['kind'] != 'plane' and parallel(g['a'], a))
        if best is None or sc > best[0]: best = (sc, a, f['p'])
    if best:
        out['revolve_miss'], out['revolve_profile_faces'] = revolve(sol, best[1], best[2], R, V)
    # extrude: try the 3 best directions
    dirs = directions(F)
    dirs.sort(key=lambda d: -sum(f['area'] for f in F if extrude_ok(f, d)))
    res = []
    for d in dirs[:3]:
        miss, slabs, loops = stepped_extrude(sol, d, F, R, V)
        res.append((miss, slabs, loops, [round(x, 3) for x in d]))
    m = min(res)
    out.update(extrude_miss=m[0], extrude_slabs=m[1], extrude_section_faces=m[2], extrude_dir=m[3])
    return out


def main():
    out, paths = sys.argv[1], sys.argv[2:]
    signal.signal(signal.SIGALRM, alarm)
    res = {}
    for p in paths:
        name = p.rsplit('/', 1)[-1]
        signal.alarm(120)
        try:
            r = check(p)
        except TO:
            r = {'error': 'timeout'}
        except Exception as e:
            r = {'error': repr(e)[:160]}
        signal.alarm(0)
        res[name] = r
        f = lambda k: f"{r[k]*100:6.1f}%" if k in r else '     —'
        print(f"{name[:28]:28} faces={r.get('faces','?'):>4} revolve_miss={f('revolve_miss')} "
              f"extrude_miss={f('extrude_miss')} slabs={r.get('extrude_slabs','-')} {r.get('error','')}{r.get('skip','')}", flush=True)
    json.dump(res, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
