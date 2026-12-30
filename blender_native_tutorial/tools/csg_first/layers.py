"""A part the way a person draws it: outlines pulled up, one on the other, with pockets and holes cut in. Used when csgfirst.py finds no exact
way: small rounded edges, raised letters and the like are left out. The part is sliced between its flat levels; neighbours with the same
outline are one shape, and so are the same hole in neighbours."""
import math
import numpy as np
import manifold3d
import cadquery as cq
import csgfirst as C
import repeats

THIN = .012         # of the part's size: a layer thinner than this is a small detail
SAME = .985         # two outlines this alike are one
SMALL = 1e-4        # of the outline's area: a hole smaller than this is left out
WAYS = 4            # directions that are tried
ENOUGH = .97        # as close as this, no other direction is tried


def ways(solid):
    """the directions the part may be pulled in, the one with the largest flat faces first"""
    out = []
    for f in solid.Faces():
        if f.geomType() != "PLANE": continue
        n = C.arr(f.normalAt()); n = n * np.sign(n[np.abs(n).argmax()]); a = f.Area()
        for q in out:
            if q[0] @ n > 1 - 1e-5: q[1] += a; break
        else: out.append([n, a])
    return [n for n, _ in sorted(out, key=lambda q: -q[1])[:WAYS]]


def side(e, back, near):
    """[(from, to, arc)] for one edge of a slice; a curve becomes an arc, or a few straight lines"""
    at = lambda t: C.arr(e.positionAt(1 - t if back else t))
    a, m, b = at(0), at(.5), at(1)
    if e.geomType() == "LINE": return [(a, b, None)]
    def arc(a, m, b):
        u, v = m - a, b - a; n = np.cross(u, v)
        if np.linalg.norm(n) < 1e-9: return None
        c = a + (np.cross(n, u) * (v @ v) + np.cross(v, n) * (u @ u)) / (2 * n @ n); n = n / np.linalg.norm(n)
        return dict(center=c.tolist(), axis=n.tolist(), angle=math.atan2(np.cross(a - c, b - c) @ n, (a - c) @ (b - c)) % (2 * math.pi))
    if np.linalg.norm(b - a) < 1e-6: return [(a, m, arc(a, at(.25), m)), (m, b, arc(m, at(.75), b))]         # a whole circle
    k = arc(a, m, b)
    if k and all(abs(np.linalg.norm(at(t) - k["center"]) - np.linalg.norm(a - np.array(k["center"]))) < near for t in (.125, .25, .375, .625, .75, .875)): return [(a, b, k)]
    n = next((n for n in (1, 2, 4, 6) if all(np.linalg.norm((at((i + .5) / n)) - (at(i / n) + at((i + 1) / n)) / 2) < near for i in range(n))), 8)
    return [(at(i / n), at((i + 1) / n), None) for i in range(n)]


def outline(wire, near):
    """(start, path) of a closed wire: very short sides are left out, sides that go straight on are one"""
    from OCP.BRepTools import BRepTools_WireExplorer
    ex = BRepTools_WireExplorer(wire.wrapped); way = []
    while ex.More():
        way += side(cq.Edge(ex.Current()), ex.Orientation() == C.TopAbs_REVERSED, near); ex.Next()
    k = 0
    while k < len(way) and len(way) > 3:
        (a, b, c), (p, _, x) = way[k], way[k - 1]
        if np.linalg.norm(b - a) < near:
            q = way[(k + 1) % len(way)]
            if q[2] is None: way[(k + 1) % len(way)] = (a, q[1], None); way.pop(k); continue
            if x is None: way[k - 1] = (p, b, None); way.pop(k); continue
        d, e = a - p, b - a
        if c is None and x is None and np.linalg.norm(np.cross(d, e)) < near * np.linalg.norm(b - p) * .5 and d @ e > 0: way[k - 1] = (p, b, None); way.pop(k); continue
        k += 1
    return [(way[i - 1][1], b, c) for i, (_, b, c) in enumerate(way)]           # the sides of a slice may miss each other by a hair


def moved(way, v):
    return dict(start=(way[0][0] + v).tolist(), path=[dict(to=(b + v).tolist(), **(dict(c, center=(np.array(c["center"]) + v).tolist()) if c else {})) for _, b, c in way])


def taken(way, base, z, lo, hi):
    """the outline pulled from height lo to hi: a cube or a cylinder where it is one"""
    p = dict(shape="outline", **moved(way, z * (lo - base)), vec=(z * (hi - lo)).tolist())
    return C.plain(C.solid_of(p)) or p


def round_holes(solid, z, size):
    """holes that go another way than the outline: a cylinder for each"""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    out = []
    for f in solid.Faces():
        if f.geomType() != "CYLINDER": continue
        s = BRepAdaptor_Surface(f.wrapped).Cylinder(); a = np.array([getattr(s.Axis().Direction(), k)() for k in "XYZ"]); o = np.array([getattr(s.Location(), k)() for k in "XYZ"]); r = s.Radius()
        if abs(a @ z) > .999: continue
        v, _ = f.tessellate(size * 1e-3, .2); P = np.array([C.arr(q) for q in v]); h = (P - o) @ a; lo, hi = h.min(), h.max()
        q = o + a * (lo + hi) / 2
        if f.Area() < .9 * 2 * math.pi * r * (hi - lo) or solid.isInside(C.V3(*q)): continue
        for k in out:
            if abs(k["axis"] @ a) > .9999 and abs(k["radius"] - r) < 1e-3 * size and np.linalg.norm(np.cross(q - k["o"], a)) < 1e-3 * size:
                g = sorted([k["lo"], k["hi"], (q - k["o"]) @ k["axis"] - (hi - lo) / 2, (q - k["o"]) @ k["axis"] + (hi - lo) / 2])
                if g[2] - g[1] < .05 * size: k["lo"], k["hi"] = g[0], g[3]; break
        else: out.append(dict(axis=a, o=q, radius=r, lo=(lo - hi) / 2, hi=(hi - lo) / 2))
    return [dict(shape="cylinder", center=(k["o"] + k["axis"] * (k["lo"] + k["hi"]) / 2).tolist(), axis=k["axis"].tolist(), radius=k["radius"], depth=float(k["hi"] - k["lo"])) for k in out]


def along(solid, z, size):
    """[(op, shape)] for one direction, or None"""
    P = np.array([C.arr(v.Center()) for v in solid.Vertices()]) @ z; lo, hi = P.min(), P.max(); thin = THIN * size
    at = [(float(C.arr(f.Center()) @ z), f.Area()) for f in solid.Faces() if f.geomType() == "PLANE" and abs(C.arr(f.normalAt()) @ z) > 1 - 1e-5]
    levels = [lo]
    for h, _ in sorted(at):
        if h - levels[-1] > thin and hi - h > thin: levels.append(h)
    levels.append(hi); near = 1e-3 * size; x = C.basis(z)[0]; adds, cuts = [], []
    if hi - lo < 1e-6: return None
    def slice_(m):
        o = C.arr(solid.Center()); return cq.Face.makePlane(4 * size, 4 * size, C.V3(*(o + z * (m - o @ z))), C.V3(*z)).intersect(solid).Faces()
    for a, b in zip(levels, levels[1:]):                # a hole from the side would be in the outline: the plainest slice is taken
        m, faces = min(((m, slice_(m)) for m in (a + (b - a) * t for t in (.51, .33, .69, .15, .85))), key=lambda q: sum(len(f.Edges()) for f in q[1]) or 1e9)
        for f in faces:
            for w, store in [(f.outerWire(), adds)] + [(w, cuts) for w in f.innerWires()]:
                flat = cq.Face.makeFromWires(w); way = outline(w, near)
                if flat.Area() < (SMALL if store is cuts else 1e-3) * size ** 2 or len(way) < 2: continue
                def like(q):
                    if abs(q["hi"] - a) > 1e-9 or not SAME < flat.Area() / q["face"].Area() < 1 / SAME: return False
                    both = flat.moved(cq.Location(C.V3(*(z * (q["m"] - m))))).intersect(q["face"]).Area(); return both > SAME * max(flat.Area(), q["face"].Area())
                old = next((q for q in store if like(q)), None)
                if old: old["hi"] = b
                else: store.append(dict(way=way, face=flat, m=m, lo=a, hi=b))
    return [(op, taken(q["way"], q["m"], z, q["lo"], q["hi"])) for op, store in ((0, adds), (1, cuts)) for q in store] + [(1, p) for p in round_holes(solid, z, size)]


class Mesh:
    """a shape as triangles, with what stick_out() asks of a solid: outlines that lie on each other are too much for the exact kernel"""
    def __init__(self, m): self.m = m
    def cut(self, other): return Mesh(self.m - other.m)
    def fuse(self, other): return Mesh(self.m + other.m)
    def intersect(self, other): return Mesh(self.m ^ other.m)
    def Volume(self): return self.m.volume()
    def copied(self, p):
        """with its copies, in a grid (repeats.py) or round an axis"""
        if "grid" in p: every = [self.m.translate(v.tolist()) for v in repeats.spots(p)]
        elif "ring" in p: every = [self.turned(p["ring"], i).m for i in range(p["ring"]["n"])]
        else: return self
        return Mesh(manifold3d.Manifold.batch_boolean(every, manifold3d.OpType.Add))
    def turned(self, ring, i):
        """one of the copies round an axis (teeth.py)"""
        a, c, t = np.array(ring["axis"]), np.array(ring["center"]), 2 * math.pi * i / ring["n"]; K = np.cross(np.eye(3), -a)
        R = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K; return Mesh(self.m.transform(np.column_stack([R, c - R @ c])))


def mesh(solid, size):
    """a cadquery solid as Mesh, its corners welded"""
    v, f = solid.tessellate(size * 1e-3, .15); P = np.array([C.arr(q) for q in v]); f = np.array(f)
    _, at, to = np.unique(np.round(P / size, 7), axis=0, return_index=True, return_inverse=True); f = to.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; P = P[at]
    if np.einsum("ij,ij->i", P[f[:, 0]], np.cross(P[f[:, 1]], P[f[:, 2]])).sum() < 0: f = f[:, ::-1]
    m = manifold3d.Manifold(manifold3d.Mesh64(P, f.astype(np.uint64)))
    if m.status() != manifold3d.Error.NoError: raise ValueError("not a closed shape")
    return Mesh(m)


def drawn(solid, likeness):
    """(shapes as csgfirst.py writes them, how close they are) of the closest direction; None and 0 when nothing fits. The direction with
    the least to draw comes first, and is taken when it is close enough"""
    size = solid.BoundingBox().DiagonalLength; best = None, 0; every = []
    sliced = solid.copy()               # slicing leaves marks in the solid, and then it may not close as a mesh
    for z in ways(solid):
        try: steps = along(sliced, z, size)
        except Exception: continue
        if steps and not steps[0][0]: every.append(repeats.together([dict(op=o, plain=p) for o, p in steps], size))      # first: each copy would take its time
    much = lambda steps: sum(len(q["plain"].get("path", "four")) for q in steps)
    for steps in sorted(every, key=much):
        if best[1] > ENOUGH: break
        try:
            shapes = C.stick_out([(q["op"], q["plain"], False) for q in steps], size, lambda p: mesh(C.solid_of(p), size).copied(p))
            made = C.without_idle([dict(q, plain=p) for q, p in zip(steps, shapes)]); like = likeness(made, solid)
        except Exception: continue
        if like > best[1] + .005 or like > best[1] - .005 and len(made) < len(best[0]): best = made, like
    return best


def main():
    import json, sys
    import ai_program
    solid = cq.importers.importStep(sys.argv[1]).val(); shapes, like = drawn(solid, ai_program.likeness)
    json.dump([shapes, like], open(sys.argv[2], "w"))


if __name__ == "__main__": main()
