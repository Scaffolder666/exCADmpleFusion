"""Partial revolve (Blender Spin with an angle) for bent pipes: profile = the
part's planar end face that contains the torus axis, angle from the two ends."""
import sys, math, numpy as np, cadquery as cq
sys.path.insert(0, __import__('os').path.dirname(__file__))
from probe_features import face_info, parallel, perp
from recon_check import vol, common
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir
for p in sys.argv[1:]:
    sol = max(cq.importers.importStep(p).val().Solids(), key=lambda s: s.Volume())
    F = list(zip(sol.Faces(), [face_info(f) for f in sol.Faces()]))
    tor = max((i for _, i in F if i['kind'] == 'torus'), key=lambda i: i['area'], default=None)
    if tor is None: print(p, 'no torus'); continue
    a, q = tor['a'] / np.linalg.norm(tor['a']), tor['p']
    ends = [(f, i) for f, i in F if i['kind'] == 'plane' and perp(i['n'], a)]
    if len(ends) < 2: print(p.rsplit('/',1)[-1], 'ends', len(ends)); continue
    (f0, i0), (f1, i1) = ends[:2]
    c0, c1 = np.array(f0.Center().toTuple()) - q, np.array(f1.Center().toTuple()) - q
    c0 -= np.dot(c0, a) * a; c1 -= np.dot(c1, a) * a
    ang = math.atan2(np.dot(np.cross(c0, c1), a), np.dot(c0, c1))
    V = sol.Volume(); best = 9
    for s in (ang, ang - 2 * math.pi * np.sign(ang)):
        rv = BRepPrimAPI_MakeRevol(f0.wrapped, gp_Ax1(gp_Pnt(*q), gp_Dir(*a)), s).Shape()
        best = min(best, (V + vol(rv) - 2 * vol(common(sol.wrapped, rv))) / V)
    print(f"{p.rsplit('/',1)[-1][:24]:24} spin angle={math.degrees(abs(ang)):6.1f} deg  miss={best*100:.2f}%  torus share={sum(i['area'] for _,i in F if i['kind']=='torus')/sum(i['area'] for _,i in F):.2f}")
