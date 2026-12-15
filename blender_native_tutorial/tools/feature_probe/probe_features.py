"""B-rep feature probe: can a part be explained by Extrude / Revolve / Sweep?

Measurement only. Reads STEP files, never writes anything outside OUT.
For every solid it reports, by surface area:
  * face-type mix (plane, cylinder, cone, sphere, torus, bspline, ...)
  * revolve fit:  share of area that is a surface of revolution about one
                  common axis (planes count only when perpendicular to it)
  * extrude fit:  best single direction d; share of area that is a cap
                  (plane, normal parallel d) or a side (plane normal perp d,
                  cylinder/extrusion surface with axis parallel d)
  * extrude-3:    share explained by extrusions along up to 3 directions
                  (a part made of several extrude+boolean features)
  * sweep fit:    share of area on tubes: tori and cylinders sharing one
                  minor radius, with at least one torus (bent pipe)
  * blends:       small-radius cylinders/tori (fillet candidates)
usage: probe_features.py OUT.json STEP...
"""
import json, sys, math
from collections import Counter
import numpy as np
import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone,
                         GeomAbs_Sphere, GeomAbs_Torus, GeomAbs_SurfaceOfRevolution,
                         GeomAbs_SurfaceOfExtrusion, GeomAbs_BSplineSurface,
                         GeomAbs_BezierSurface, GeomAbs_OffsetSurface)

KIND = {GeomAbs_Plane: 'plane', GeomAbs_Cylinder: 'cylinder', GeomAbs_Cone: 'cone',
        GeomAbs_Sphere: 'sphere', GeomAbs_Torus: 'torus',
        GeomAbs_SurfaceOfRevolution: 'revolution', GeomAbs_SurfaceOfExtrusion: 'extrusion',
        GeomAbs_BSplineSurface: 'bspline', GeomAbs_BezierSurface: 'bezier',
        GeomAbs_OffsetSurface: 'offset'}
ANG = math.radians(0.5)


def v(p):
    return np.array([p.X(), p.Y(), p.Z()], float)


def face_info(f):
    s = BRepAdaptor_Surface(f.wrapped)
    k = KIND.get(s.GetType(), 'other')
    d = {'kind': k, 'area': f.Area()}
    if k == 'plane':
        ax = s.Plane().Axis()
        d['n'], d['p'] = v(ax.Direction()), v(ax.Location())
    elif k in ('cylinder', 'cone', 'torus'):
        g = {'cylinder': s.Cylinder, 'cone': s.Cone, 'torus': s.Torus}[k]()
        ax = g.Axis()
        d['a'], d['p'] = v(ax.Direction()), v(ax.Location())
        if k == 'cylinder':
            d['r'] = g.Radius()
        if k == 'torus':
            d['R'], d['r'] = g.MajorRadius(), g.MinorRadius()
    elif k == 'sphere':
        d['c'], d['r'] = v(s.Sphere().Location()), s.Sphere().Radius()
    elif k == 'revolution':
        ax = s.AxeOfRevolution()
        d['a'], d['p'] = v(ax.Direction()), v(ax.Location())
    elif k == 'extrusion':
        d['e'] = v(s.Direction())
    return d


def parallel(a, b):
    return abs(abs(float(np.dot(a, b))) - 1) < 1 - math.cos(ANG)


def perp(a, b):
    return abs(float(np.dot(a, b))) < math.sin(ANG)


def on_axis(p, a, q, tol):
    w = p - q
    return np.linalg.norm(w - np.dot(w, a) * a) < tol


# ---------- revolve
def revolve_fit(F, total, tol):
    cands = [f for f in F if 'a' in f and f['kind'] in ('cylinder', 'cone', 'torus', 'revolution')]
    best = (0.0, None)
    seen = []
    for c in cands:
        a, q = c['a'] / np.linalg.norm(c['a']), c['p']
        if any(parallel(a, s[0]) and on_axis(q, s[0], s[1], tol) for s in seen):
            continue
        seen.append((a, q))
        area = 0.0
        for f in F:
            k = f['kind']
            if k == 'plane' and parallel(f['n'], a):
                area += f['area']
            elif 'a' in f and k != 'plane' and parallel(f['a'], a) and on_axis(f['p'], a, q, tol):
                area += f['area']
            elif k == 'sphere' and on_axis(f['c'], a, q, tol):
                area += f['area']
        if area > best[0]:
            best = (area, a)
    return best[0] / total, best[1]


# ---------- extrude
def extrude_ok(f, d):
    k = f['kind']
    if k == 'plane':
        return parallel(f['n'], d) or perp(f['n'], d)
    if k == 'cylinder':
        return parallel(f['a'], d)
    if k == 'extrusion':
        return parallel(f['e'], d)
    return False


def directions(F):
    out = []
    for f in sorted(F, key=lambda f: -f['area']):
        for key in ('n', 'a', 'e'):
            if key in f and f['kind'] in ('plane', 'cylinder', 'extrusion'):
                d = f[key] / np.linalg.norm(f[key])
                if not any(parallel(d, o) for o in out):
                    out.append(d)
    return out[:40]


def extrude_fit(F, total):
    dirs = directions(F)
    cover = {i: {j for j, f in enumerate(F) if extrude_ok(f, d)} for i, d in enumerate(dirs)}
    area = lambda S: sum(F[j]['area'] for j in S)
    if not dirs:
        return 0.0, 0.0, 0
    best = max(cover, key=lambda i: area(cover[i]))
    one = area(cover[best]) / total
    got, used = set(), 0          # greedy cover with up to 3 directions
    for _ in range(3):
        i = max(cover, key=lambda i: area(cover[i] - got))
        if area(cover[i] - got) <= 1e-9 * total:
            break
        got |= cover[i]; used += 1
    return one, area(got) / total, used


# ---------- sweep (bent pipe)
def sweep_fit(F, total, span):
    tori = [f for f in F if f['kind'] == 'torus']
    best = 0.0
    for r in {round(t['r'], 4) for t in tori}:
        if r < 0.03 * span:        # a fillet, not a pipe
            continue
        a = sum(f['area'] for f in F if f['kind'] in ('torus', 'cylinder') and abs(f['r'] - r) < 1e-3 * max(r, 1))
        best = max(best, a)
    return best / total


def blends(F, span):
    return sum(1 for f in F if f['kind'] in ('cylinder', 'torus') and f['r'] < 0.03 * span)


def probe(path):
    shape = cq.importers.importStep(path).val()
    solids = shape.Solids()
    rows = []
    for s in solids:
        bb = s.BoundingBox()
        span = max(bb.xlen, bb.ylen, bb.zlen)
        F = [face_info(f) for f in s.Faces()]
        total = sum(f['area'] for f in F) or 1.0
        mix = Counter()
        for f in F:
            mix[f['kind']] += f['area'] / total
        rev, _ = revolve_fit(F, total, 1e-4 * span)
        e1, e3, nd = extrude_fit(F, total)
        rows.append({'faces': len(F), 'mix': {k: round(x, 3) for k, x in mix.most_common()},
                     'revolve': round(rev, 3), 'extrude1': round(e1, 3),
                     'extrude3': round(e3, 3), 'extrude_dirs': nd,
                     'sweep': round(sweep_fit(F, total, span), 3),
                     'blends': blends(F, span), 'volume': s.Volume()})
    return {'file': path.rsplit('/', 1)[-1], 'solids': len(solids), 'rows': rows}


def main():
    out, paths = sys.argv[1], sys.argv[2:]
    res = []
    for p in paths:
        try:
            r = probe(p)
        except Exception as e:  # report, keep going
            r = {'file': p.rsplit('/', 1)[-1], 'error': repr(e)[:200]}
        res.append(r)
        if 'rows' in r and r['rows']:
            m = max(r['rows'], key=lambda x: x['volume'])
            print(f"{r['file'][:28]:28} sol={r['solids']:2} faces={m['faces']:4} "
                  f"rev={m['revolve']:.2f} ext1={m['extrude1']:.2f} ext3={m['extrude3']:.2f}/{m['extrude_dirs']} "
                  f"sweep={m['sweep']:.2f} blends={m['blends']:3} "
                  f"mix={','.join(f'{k}:{x:.2f}' for k, x in list(m['mix'].items())[:4])}", flush=True)
        else:
            print(r['file'], r.get('error'), flush=True)
    json.dump(res, open(out, 'w'), indent=1)


if __name__ == '__main__':
    main()
