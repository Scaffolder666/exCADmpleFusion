"""CSG first, then an order of steps: our own version of the Boolean search described in ABRA-CAD (arXiv 2611.37420, sec. 3.3).
Tools come from the faces of the STEP part; + and - combinations are tested on points; the best one is rebuilt with a CAD kernel.
usage: python csgfirst.py part.step out.json [seconds] [seed: other test points find other ways]"""
import sys, json, time, math, warnings
import numpy as np
warnings.filterwarnings("ignore")
import cadquery as cq
from matplotlib.path import Path as MPath
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Defeaturing
from OCP.TopTools import TopTools_ListOfShape

T0 = time.time()
rng = np.random.default_rng(int(sys.argv[4]) if __name__ == "__main__" and len(sys.argv) > 4 else 1)
V3 = cq.Vector


def arr(v): return np.array([v.x, v.y, v.z])
def left(limit): return limit - (time.time() - T0)


def basis(n):
    n = n / np.linalg.norm(n)
    a = np.eye(3)[np.argmin(abs(n))]
    x = np.cross(a, n); x /= np.linalg.norm(x)
    return x, np.cross(n, x), n


def pts_of_wire(w, tol):
    """ordered points along a closed wire"""
    out = []
    from OCP.BRepTools import BRepTools_WireExplorer
    ex = BRepTools_WireExplorer(w.wrapped)
    while ex.More():
        e = cq.Edge(ex.Current())
        n = 2 if e.geomType() == "LINE" else 48
        p = [arr(q) for q in e.positions(np.linspace(0, 1, n))]
        if ex.Orientation() == TopAbs_REVERSED: p = p[::-1]
        out += p[:-1]
        ex.Next()
    return np.array(out)


MESH = {}
def tri_of(shape):
    k = shape.hashCode()
    if k not in MESH:
        bb = shape.BoundingBox().DiagonalLength
        v, t = shape.tessellate(bb * 3e-4, .15)
        v = np.array([arr(q) for q in v]); MESH[k] = (v[np.array(t)] @ ROT if len(t) else np.zeros((0, 3, 3)), shape)
    return MESH[k][0]


ROT = np.linalg.qr(np.random.default_rng(7).normal(size=(3, 3)))[0]


def inside(shape, P, tol):
    """odd number of faces above the point = inside (on a fine mesh of the part)"""
    if not len(P): return np.zeros(0, bool)
    t = tri_of(shape); Q = P @ ROT; n = np.zeros(len(P), int)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]; d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    ok = abs(d) > 1e-300; a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    order = np.argsort(Q[:, 0]); step = 256
    for s0 in range(0, len(P), step):
        o = order[s0:s0 + step]; q = Q[o]
        lo, hi = q[:, 0].min(), q[:, 0].max(); mx = np.maximum(np.maximum(a[:, 0], b[:, 0]), c[:, 0]); mn = np.minimum(np.minimum(a[:, 0], b[:, 0]), c[:, 0])
        k = (mx >= lo) & (mn <= hi) & (np.maximum(np.maximum(a[:, 2], b[:, 2]), c[:, 2]) >= q[:, 2].min())
        A, B, C, D = a[k], b[k], c[k], d[k]; x, y, z = q[:, :1], q[:, 1:2], q[:, 2:]
        u = ((x - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (y - A[:, 1])) / D
        v = ((B[:, 0] - A[:, 0]) * (y - A[:, 1]) - (x - A[:, 0]) * (B[:, 1] - A[:, 1])) / D
        n[o] = ((u >= 0) & (v >= 0) & (u + v <= 1) & (A[:, 2] + u * (B[:, 2] - A[:, 2]) + v * (C[:, 2] - A[:, 2]) > z)).sum(1)
    return n % 2 == 1


def blends(solid, size):
    """rounded edges: small cylinder / torus / sphere faces that run on smoothly into their neighbours"""
    faces = solid.Faces(); got = []
    owner = {}
    for i, f in enumerate(faces):
        for e in f.Edges(): owner.setdefault(e.hashCode(), []).append(i)
    for i, f in enumerate(faces):
        t = f.geomType()
        if t not in ("CYLINDER", "TORUS", "SPHERE"): continue
        s = BRepAdaptor_Surface(f.wrapped)
        r = s.Cylinder().Radius() if t == "CYLINDER" else s.Torus().MinorRadius() if t == "TORUS" else s.Sphere().Radius()
        if r > .2 * size: continue
        if t == "CYLINDER" and (s.LastUParameter() - s.FirstUParameter()) > math.pi * 1.02: continue
        smooth = 0
        for e in f.Edges():
            js = [j for j in owner[e.hashCode()] if j != i]
            if not js: continue
            m = e.positionAt(.5)
            try:
                a, b = arr(f.normalAt(m)), arr(faces[js[0]].normalAt(m))
            except Exception: continue
            if a @ b > .9995: smooth += 1
        if smooth >= 2: got.append((f, r))
    return got


def unround(solid, bl):
    a = BRepAlgoAPI_Defeaturing(); a.SetShape(solid.wrapped)
    l = TopTools_ListOfShape()
    for f, _ in bl: l.Append(f.wrapped)
    a.AddFacesToRemove(l); a.SetRunParallel(False); a.Build()
    if not a.IsDone(): return None
    s = cq.Shape.cast(a.Shape()).Solids()
    if len(s) != len(solid.Solids()) or not all(q.isValid() and q.Volume() > 0 for q in s): return None
    return s[0] if len(s) == 1 else cq.Compound.makeCompound(s)


def guarded(fn, secs):
    """run a kernel call in a child process: it can hang or crash without taking the search with it"""
    import os, signal, tempfile
    p = tempfile.mktemp(suffix=".brep"); pid = os.fork()
    if pid == 0:
        try:
            r = fn()
            if r is not None: r.exportBrep(p + "x"); os.rename(p + "x", p)
        except BaseException: pass
        os._exit(0)
    end = time.time() + secs
    while time.time() < end:
        if os.waitpid(pid, os.WNOHANG)[0]: break
        time.sleep(.02)
    else: os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
    if not os.path.exists(p): return None
    r = cq.Shape.importBrep(p); os.remove(p); return r


class Tool:
    """kind, a mask function and a kernel solid that is only made when needed"""
    def __init__(s, kind, desc, mask, make, drawn=None, turned=None): s.kind, s.desc, s.mask, s.make, s.drawn, s.turned, s._s = kind, desc, mask, make, drawn, turned, None
    def solid(s):
        if s._s is None: s._s = s.make()
        return s._s


def uniq(v, tol):
    out = []
    for x in sorted(v):
        if not out or x - out[-1] > tol: out.append(float(x))
    return out


MOST = 16       # more simple shapes than this is worse to follow than a drawn outline
SIMPLE = ("cube", "cylinder", "cone")      # what Blender's Add menu has


def tools_of(T, size, limit):
    tol = size * 1e-6; faces = T.Faces(); tools = []
    corners = np.array([arr(v.Center()) for v in T.Vertices()]) if T.Vertices() else np.zeros((0, 3))
    planes = [(arr(f.normalAt()), arr(f.Center()), f) for f in faces if f.geomType() == "PLANE"]
    mesh = np.array([arr(v) for v in T.tessellate(size * .002, .2)[0]])

    def levels(n):
        lv = [c @ n for m, c, _ in planes if abs(m @ n) > 1 - 1e-7]
        lv += [(mesh @ n).min(), (mesh @ n).max()]
        if len(corners) and len(corners) < 60: lv += list(corners @ n)
        return uniq(lv, size * 1e-5)

    seen = set()
    # 1. every flat face outline pushed to every other level
    for n, c, f in planes:
        x, y, z = basis(n); h0 = c @ z; lv = levels(z)
        outer, inner = f.outerWire(), f.innerWires()
        shapes = [("outline", outer, [])] + ([("face", outer, inner)] if inner else []) + [("hole", w, []) for w in inner]
        for nm, w, holes in shapes:
            P = pts_of_wire(w, tol)
            if len(P) < 3: continue
            P2 = np.c_[P @ x, P @ y]; H2 = [pts_of_wire(h, tol) for h in holes]; H2 = [np.c_[h @ x, h @ y] for h in H2]
            sig = tuple(np.round(np.r_[P2.min(0), P2.max(0), P2.mean(0)] / size, 5)) + tuple(np.round(abs(z), 5)) + (len(holes),)
            near = sorted(lv, key=lambda q: abs(q - h0))[:14] + [lv[0], lv[-1]]
            for h1 in set(near):
                if abs(h1 - h0) < size * 1e-5: continue
                key = sig + (round(min(h0, h1) / size, 5), round(max(h0, h1) / size, 5))
                if key in seen: continue
                seen.add(key)
                pad = 0

                def mask(Q, P2=P2, H2=H2, x=x, y=y, z=z, a=min(h0, h1), b=max(h0, h1)):
                    k = Q @ z; r = (k > a) & (k < b); q = np.c_[Q @ x, Q @ y][r]
                    i = MPath(P2).contains_points(q)
                    for h in H2: i &= ~MPath(h).contains_points(q)
                    r[np.where(r)[0]] = i; return r

                def make(w=w, holes=holes, z=z, d=h1 - h0): return cq.Solid.extrudeLinear(w, holes, V3(*(z * d)))
                tools.append(Tool("extrude", nm, mask, make, (w, holes, z * (h1 - h0))))
    # boxes, what a person starts from (Add Cube): round every flat face, pushed to every other level ...
    def box(x, y, z, lo, hi):
        if (hi - lo).min() < size * 1e-4: return
        c = (lo + hi) / 2; c = c[0] * x + c[1] * y + c[2] * z
        key = ("b",) + tuple(np.round(c / size, 5)) + tuple(np.round(np.sort(hi - lo) / size, 5)) + (round(max(abs(x)), 4),)
        if key in seen: return
        seen.add(key)

        def mask(Q):
            r = np.ones(len(Q), bool)
            for d, l, h in zip((x, y, z), lo, hi): k = Q @ d; r &= (k > l) & (k < h)
            return r

        def make():
            return cq.Workplane(cq.Plane(V3(*(lo[0] * x + lo[1] * y + lo[2] * z)), V3(*x), V3(*z))).box(*(hi - lo).tolist(), centered=False).val()
        tools.append(Tool("cube", "", mask, make))

    for n, c, f in planes:
        z = n / np.linalg.norm(n); h0 = c @ z; lv = levels(z)
        lines = [e for e in f.Edges() if e.geomType() == "LINE"]
        x = arr(max(lines, key=lambda e: e.Length()).tangentAt(.5)) if lines else basis(z)[0]
        x = x / np.linalg.norm(x); y = np.cross(z, x)
        for w in [f.outerWire()] + f.innerWires():
            P = pts_of_wire(w, tol)
            if len(P) < 3: continue
            q = np.c_[P @ x, P @ y]
            for h1 in set(sorted(lv, key=lambda q: abs(q - h0))[:14] + [lv[0], lv[-1]]):
                box(x, y, z, np.r_[q.min(0), min(h0, h1)], np.r_[q.max(0), max(h0, h1)])
    # ... and round two flat faces that meet at a right angle
    at = {}
    for n, c, f in planes:
        for e in f.Edges(): at.setdefault(e.hashCode(), []).append((n, f))
    for two in at.values():
        if len(two) != 2 or abs(two[0][0] @ two[1][0]) > 1e-6: continue
        z, x = (n / np.linalg.norm(n) for n, _ in two); y = np.cross(z, x)
        P = np.concatenate([pts_of_wire(f.outerWire(), tol) for _, f in two]); q = np.c_[P @ x, P @ y, P @ z]
        box(x, y, z, q.min(0), q.max(0))
    # 2. turned faces: axis groups
    axes = []
    def axis(p, d):
        d = d / np.linalg.norm(d)
        for a in axes:
            if abs(a[1] @ d) > 1 - 1e-7 and np.linalg.norm(np.cross(p - a[0], d)) < size * 1e-5: return a
        a = (p, d, []); axes.append(a); return a
    for f in faces:
        t = f.geomType(); s = BRepAdaptor_Surface(f.wrapped)
        g = {"CYLINDER": s.Cylinder, "CONE": s.Cone, "TORUS": s.Torus}.get(t)
        if g:
            a = g().Axis(); l, d = a.Location(), a.Direction()
            axis(np.array([l.X(), l.Y(), l.Z()]), np.array([d.X(), d.Y(), d.Z()]))[2].append((t, f, s))
        elif t == "REVOLUTION":
            a = s.AxeOfRevolution(); l, d = a.Location(), a.Direction()
            axis(np.array([l.X(), l.Y(), l.Z()]), np.array([d.X(), d.Y(), d.Z()]))[2].append((t, f, s))
    axes.sort(key=lambda a: -sum(f.Area() for _, f, _ in a[2]))
    for p, d, fs in axes:
        x, y, z = basis(d); lv = levels(z)
        for r in uniq([s.Cylinder().Radius() for t, _, s in fs if t == "CYLINDER"], size * 1e-5):
            own = [f for t, f, s in fs if t == "CYLINDER" and abs(s.Cylinder().Radius() - r) < size * 1e-5]
            ends = uniq([q for f in own for q in ((lambda v: (v.min(), v.max()))(np.array([arr(u) for u in f.tessellate(size * .01, .3)[0]]) @ z))], size * 1e-4)
            far = uniq(ends + [lv[0], lv[-1]] + (lv if len(lv) < 12 else []), size * 1e-4)
            for a in ends:
                for b in far:
                    if abs(a - b) < size * 1e-4: continue
                    a1, b1 = min(a, b), max(a, b)
                    key = ("c", round(r / size, 5)) + tuple(np.round((p - (p @ z) * z) / size, 5)) + tuple(np.round(abs(z), 5)) + (round(a1 / size, 5), round(b1 / size, 5))
                    if key in seen: continue
                    seen.add(key)

                    def mask(Q, a1=a1, b1=b1, r=r, p=p, x=x, y=y, z=z):
                        k = Q @ z; return (k > a1) & (k < b1) & (((Q - p) @ x) ** 2 + ((Q - p) @ y) ** 2 < r * r)

                    def make(a1=a1, b1=b1, r=r, p=p, z=z):
                        o = p - (p @ z) * z + a1 * z; return cq.Solid.makeCylinder(r, b1 - a1, V3(*o), V3(*z))
                    tools.append(Tool("cylinder", "r", mask, make))
        # cone-shaped holes and tips
        for t, f, s in fs:
            if t != "CONE" or s.LastUParameter() - s.FirstUParameter() < 6.2: continue
            v = np.array([arr(u) for u in f.tessellate(size * .002, .1)[0]]); k = v @ z; q = np.hypot((v - p) @ x, (v - p) @ y)
            a1, b1 = k.min(), k.max()
            if b1 - a1 < size * 1e-4: continue
            r1, r2 = q[k < a1 + 1e-6 * size].mean(), q[k > b1 - 1e-6 * size].mean()

            def mask(Q, a1=a1, b1=b1, r1=r1, r2=r2, p=p, x=x, y=y, z=z):
                k = Q @ z; return (k > a1) & (k < b1) & (np.hypot((Q - p) @ x, (Q - p) @ y) < r1 + (r2 - r1) * (k - a1) / (b1 - a1))

            def make(a1=a1, b1=b1, r1=r1, r2=r2, p=p, z=z):
                o = p - (p @ z) * z + a1 * z; return cq.Solid.makeCone(r1, r2, b1 - a1, V3(*o), V3(*z))
            tools.append(Tool("cone", "", mask, make))
        # a flat outline turned part of the way round: bent pipes
        spans = uniq([s.LastUParameter() - s.FirstUParameter() for t, f, s in fs if s.LastUParameter() - s.FirstUParameter() < 6.2], 1e-4)
        for n, c, f in planes:
            if not spans or abs(n @ z) > 1e-6 or abs((c - p) @ n) > size * 1e-5: continue
            for nm, w, holes in [("outline", f.outerWire(), [])] + ([("face", f.outerWire(), f.innerWires())] if f.innerWires() else []) + [("hole", q, []) for q in f.innerWires()]:
                P = pts_of_wire(w, tol)
                if len(P) < 3: continue
                e = c - p - ((c - p) @ z) * z
                if np.linalg.norm(e) < size * 1e-5: continue
                e /= np.linalg.norm(e); g = np.cross(z, e)
                if ((P - p) @ e).min() < -1e-6 * size: continue
                P2 = np.c_[(P - p) @ e, (P - p) @ z]; H2 = [np.c_[(h - p) @ e, (h - p) @ z] for h in (pts_of_wire(k, tol) for k in holes)]
                for an in spans:
                    for sg in (1, -1):
                        def mask(Q, P2=P2, H2=H2, p=p, e=e, g=g, z=z, an=an, sg=sg):
                            a, b = (Q - p) @ e, (Q - p) @ g; th = np.mod(sg * np.arctan2(b, a), 2 * math.pi); r = th < an
                            q = np.c_[np.hypot(a, b), (Q - p) @ z][r]; i = MPath(P2).contains_points(q)
                            for h in H2: i &= ~MPath(h).contains_points(q)
                            r[np.where(r)[0]] = i; return r

                        def make(w=w, holes=holes, p=p, z=z, an=an, sg=sg): return cq.Solid.revolve(w, holes, math.degrees(an), V3(*p), V3(*(p + sg * z)))
                        tools.append(Tool("spin", nm, mask, make))
    # 3. the part's own half section, turned round its axis (whole, and its outline without the holes)
    for p, d, fs in axes[:4]:
        if left(limit) < limit * .6: break
        x, y, z = basis(d); R = 3 * size
        for th in (0.13, 1.7, 3.3, 4.9):
            u = math.cos(th) * x + math.sin(th) * y
            o = p - ((p - mesh.mean(0)) @ z) * z
            c = [o - R * z, o + R * z, o + R * z + R * u, o - R * z + R * u]
            try:
                pl = cq.Face.makeFromWires(cq.Wire.makePolygon([V3(*q) for q in c], close=True))
                sec = pl.intersect(T).Faces()
            except Exception: continue
            for f in sec:
                for nm, holes in (("section", f.innerWires()), ("section outline", [])):
                    if nm == "section outline" and not f.innerWires(): continue
                    w = f.outerWire(); P = pts_of_wire(w, tol)
                    if len(P) < 3: continue
                    P2 = np.c_[(P - p) @ u, (P - p) @ z]
                    H2 = [np.c_[(h - p) @ u, (h - p) @ z] for h in (pts_of_wire(k, tol) for k in holes)]
                    key = ("r",) + tuple(np.round(np.r_[P2.min(0), P2.max(0), P2.mean(0), p] / size, 4)) + (len(holes),)
                    if key in seen: continue
                    seen.add(key)

                    def mask(Q, P2=P2, H2=H2, p=p, x=x, y=y, z=z):
                        q = np.c_[np.hypot((Q - p) @ x, (Q - p) @ y), (Q - p) @ z]
                        i = MPath(P2).contains_points(q)
                        for h in H2: i &= ~MPath(h).contains_points(q)
                        return i

                    def make(w=w, holes=holes, p=p, z=z): return cq.Solid.revolve(w, holes, 360, V3(*p), V3(*(p + z)))
                    tools.append(Tool("revolve", nm, mask, make, turned=(w, holes, p, z, u)))
    return tools


def probes(T, size, n=1500):
    bb = T.BoundingBox(); lo = np.array([bb.xmin, bb.ymin, bb.zmin]); hi = np.array([bb.xmax, bb.ymax, bb.zmax])
    c, h = (lo + hi) / 2, (hi - lo).max()
    O = rng.uniform(c - h * 1.6, c + h * 1.6, (n, 3)); O = O[((O < lo) | (O > hi)).any(1)]
    P = [rng.uniform(lo, hi, (n, 3)), O]; w = [np.ones(n), np.full(len(O), 3.)]
    fs = T.Faces(); k = 3 if len(fs) < 150 else 1
    for f in fs:
        vs, ts = f.tessellate(size * .004, .3)
        if not ts: continue
        v = np.array([arr(q) for q in vs]); t = np.array(ts); a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        nn = np.cross(b - a, c - a); ar = np.linalg.norm(nn, axis=1)
        if ar.sum() <= 0: continue
        pick = rng.choice(len(t), k, p=ar / ar.sum()); u = rng.dirichlet((2, 2, 2), k)
        q = u[:, :1] * a[pick] + u[:, 1:2] * b[pick] + u[:, 2:] * c[pick]; m = nn[pick] / ar[pick][:, None]
        for e in (size * .0015, size * .006):
            P += [q + m * e, q - m * e]; w += [np.full(k, 3.)] * 2
    return np.concatenate(P), np.concatenate(w)


def search(M, t, w, beam, depth, stop, big):
    """beam search on masks. M: tools x points"""
    F = M.astype(np.float32); full = w[t].sum()
    states = [(full, np.zeros(M.shape[1], bool), [])]; best = states[0]; seen = {states[0][1].tobytes()}; quiet = 0
    for _ in range(depth):
        cand = []
        for err, S, ops in states:
            add = err + F @ (w * (~S & ~t)) - F @ (w * (~S & t)); add[big] = 1e12
            cut = err + F @ (w * (S & t)) - F @ (w * (S & ~t))
            for op, e in ((0, add), (1, cut)):
                for i in np.argpartition(e, min(beam, len(e) - 1))[:beam]:
                    if e[i] < err - 1e-3 or (not ops and e[i] < 1e11): cand.append((float(e[i]) + .02 * len(ops), op, int(i), S, ops))
        cand.sort(key=lambda c: c[0]); states = []
        for e, op, i, S, ops in cand:
            N = S | M[i] if op == 0 else S & ~M[i]; b = N.tobytes()
            if b in seen: continue
            seen.add(b); states.append((float((w * (N ^ t)).sum()), N, ops + [(op, i)]))
            if len(states) >= beam: break
        if not states: break
        m = min(states, key=lambda s: s[0])
        if m[0] < best[0] - 1e-6: best = m
        if best[0] <= 0 or stop(): break
    return best


def prune(M, t, w, ops):
    """leave out every step that the result does not need"""
    def err(o):
        S = np.zeros(M.shape[1], bool)
        for op, i in o: S = S | M[i] if op == 0 else S & ~M[i]
        return (w * (S ^ t)).sum()
    e = err(ops); k = len(ops) - 1
    while k >= 0 and len(ops) > 1:
        o = ops[:k] + ops[k + 1:]
        if o[0][0] == 0 and err(o) <= e: ops = o
        k -= 1
    return ops


def play(tools, ops):
    """rebuild with the kernel; every result must have a possible volume, else the step is tried again with a small tolerance"""
    S = None
    for op, i in ops:
        t = tools[i].solid()
        if S is None: S = t; continue
        a, b = S.Volume(), t.Volume(); size = S.BoundingBox().DiagonalLength
        for tol in (None, size * 1e-6, size * 1e-5):
            N = S.fuse(t, tol=tol) if op == 0 else S.cut(t, tol=tol); v = N.Volume(); e = 1e-6 * (a + b)
            if N.isValid() and (max(a, b) - e <= v <= a + b + e if op == 0 else a - b - e <= v <= a + e): S = N; break
    try:
        N = S.clean()
        if N.isValid() and abs(N.Volume() - S.Volume()) < 1e-6 * S.Volume(): S = N
    except Exception: pass
    return S


def compare(S, T):
    """overlap (1 = the same) and volume difference. The kernel sometimes fails on faces that coincide, so three ways, and points as a check"""
    a, b = S.Volume(), T.Volume(); v = []
    for f in (lambda: S.intersect(T).Volume(), lambda: a - S.cut(T).Volume(), lambda: b - T.cut(S).Volume()):
        try:
            c = f()
            if -1e-6 * b <= c <= min(a, b) * (1 + 1e-6): v.append(max(c, 0) / (a + b - max(c, 0)))
        except Exception: pass
    bb = T.BoundingBox(); U = np.random.default_rng(3).uniform([bb.xmin, bb.ymin, bb.zmin], [bb.xmax, bb.ymax, bb.zmax], (3000, 3))
    p, q = inside(S, U, 0), inside(T, U, 0); m = (p & q).sum() / max(1, (p | q).sum())
    v = [x for x in v if x <= min(a, b) / max(a, b) + 1e-6]; m = min(m, min(a, b) / max(a, b))
    if not v or all(abs(x - m) > .1 for x in v): return min(m, .99999), a / b - 1      # kernel failed: never called exact
    return min(v, key=lambda x: abs(x - m)) if max(v) - min(v) > 1e-6 else max(v), a / b - 1


def plain(solid):
    """the Blender shape a person would add for this piece: a cube or a cylinder (centre, axes, sizes), else None"""
    F = solid.Faces(); kinds = sorted(f.geomType() for f in F)
    if kinds == ["PLANE"] * 6 and len(solid.Vertices()) == 8:
        ax = []
        for n in (arr(f.normalAt()) for f in F):
            if all(abs(n @ a) < 1 - 1e-6 for a in ax): ax.append(n)
        if len(ax) != 3 or any(abs(ax[i] @ ax[j]) > 1e-6 for i, j in ((0, 1), (0, 2), (1, 2))): return None
        ax.sort(key=lambda a: -abs(a[2])); z = ax[0]; x = max(ax[1:], key=lambda a: abs(a[0])); z = z * (np.sign(z[np.argmax(abs(z))])); x = x * (np.sign(x[np.argmax(abs(x))])); y = np.cross(z, x)
        P = np.array([arr(v.Center()) for v in solid.Vertices()]); q = P @ np.array([x, y, z]).T; lo, hi = q.min(0), q.max(0); c = (lo + hi) / 2
        return dict(shape="cube", center=(c[0] * x + c[1] * y + c[2] * z).tolist(), axes=[x.tolist(), y.tolist(), z.tolist()], size=(hi - lo).tolist())
    flat = [f for f in F if f.geomType() == "PLANE"]; curved = [f for f in F if f.geomType() == "CYLINDER"]
    if curved and len(flat) == 2 and len(F) == len(curved) + 2 and not any(f.innerWires() for f in flat):
        s = BRepAdaptor_Surface(curved[0].wrapped).Cylinder(); r = s.Radius(); a, b = (arr(f.Center()) for f in flat); h = np.linalg.norm(b - a)
        if h > 0 and abs(solid.Volume() - math.pi * r * r * h) < 1e-6 * solid.Volume():
            return dict(shape="cylinder", center=((a + b) / 2).tolist(), axis=((b - a) / h).tolist(), radius=r, depth=float(h))
    if kinds in (["CONE", "PLANE"], ["CONE", "PLANE", "PLANE"]):
        flat.sort(key=lambda f: -f.Area()); r = [math.sqrt(f.Area() / math.pi) for f in flat] + [0.]
        a = arr(flat[0].Center()); n = arr(flat[0].normalAt()); h = 3 * solid.Volume() / (math.pi * (r[0] ** 2 + r[0] * r[1] + r[1] ** 2))
        return dict(shape="cone", center=(a - n * h / 2).tolist(), axis=(-n).tolist(), radius=r[0], radius2=r[1], depth=float(h))
    return None


def outline(w, vec):
    """an outline that is drawn corner by corner and then pulled up: its first corner, the way round (a line to the next
    corner, or an arc round a centre), and how far it is pulled. None when a side is neither straight nor round"""
    from OCP.BRepTools import BRepTools_WireExplorer
    ex = BRepTools_WireExplorer(w.wrapped); way = []
    while ex.More():
        e = cq.Edge(ex.Current()); back = ex.Orientation() == TopAbs_REVERSED; ex.Next()
        a, m, b = (arr(q) for q in e.positions([1, .5, 0] if back else [0, .5, 1]))
        if e.geomType() == "LINE": way.append((a, b, None)); continue
        if e.geomType() != "CIRCLE" or np.linalg.norm(a - b) < 1e-9: return None
        c = arr(e.arcCenter()); n = np.cross(a - c, m - c); n /= np.linalg.norm(n); u = a - c
        ang = math.atan2(np.cross(u, b - c) @ n, u @ (b - c)) % (2 * math.pi)
        way.append((a, b, dict(center=c.tolist(), axis=n.tolist(), angle=ang)))
    if len(way) < 2: return None
    k = next((i for i, q in enumerate(way) if q[2] is None and way[i - 1][2] is None), 0); way = way[k:] + way[:k]      # start at a sharp corner
    return dict(shape="outline", start=way[0][0].tolist(), path=[dict(to=b.tolist(), **(c or {})) for _, b, c in way], vec=[float(v) for v in vec])


def half(w, p, z, u, size):
    """half an outline beside an axis, that is turned all the way round it: the way from corner to corner as (distance from the
    axis, height), "open" when it begins and ends on the axis. None when it cannot be drawn"""
    o = outline(w, [0, 0, 0])
    if o is None or any("angle" in s for s in o["path"]): return None          # straight sides only, for now
    flat = lambda q: [float((np.array(q) - p) @ u), float((np.array(q) - p) @ z)]; near = 1e-6 * size
    a = flat(o["start"]); way = []
    for s in o["path"]:
        b = flat(s["to"]); way.append((a, b)); a = b
    on = [i for i, (a, b) in enumerate(way) if abs(a[0]) < near and abs(b[0]) < near]
    touch = [i for i, (a, _) in enumerate(way) if abs(a[0]) < near]
    if min(a[0] for a, _ in way) < -near or len(on) > 1 or len(touch) != 2 * len(on): return None
    if on: way = way[on[0] + 1:] + way[:on[0]]
    lines = [way[0]]                    # sides that go straight on are one side
    for q in way[1:]:
        l = lines[-1]; d, e = np.subtract(l[1], l[0]), np.subtract(q[1], q[0])
        if abs(d[0] * e[1] - d[1] * e[0]) < 1e-6 * np.linalg.norm(d) * np.linalg.norm(e) and d @ e > 0: lines[-1] = (l[0], q[1])
        else: lines.append(q)
    return dict(shape="turned", center=p.tolist(), axis=z.tolist(), open=bool(on), start=lines[0][0], path=[dict(to=b) for _, b in lines])


def turned(k, op, size):
    """as drawn(), for a piece that is turned round an axis"""
    w, holes, p, z, u = k.turned; out = [half(q, p, z, u, size) for q in (w, *holes)]
    return None if holes and op or None in out else [(op, out[0], False)] + [(1, h, True) for h in out[1:]]


def drawn(k, op, size):
    """the shapes a learner makes for one piece: [(op, shape, only)], only = a hole in this piece alone; None when it cannot be made"""
    p = plain(k.solid())
    if p: return [(op, p, False)]
    if k.turned: return turned(k, op, size)
    if not k.drawn: return None
    w, holes, vec = k.drawn; one = lambda q: plain(cq.Solid.extrudeLinear(q, [], V3(*vec))) or outline(q, vec)
    out = [(op, one(w), False)] + [(1, one(h), True) for h in holes]
    return None if holes and op or any(p is None for _, p, _ in out) else out


def solid_of(p):
    if p["shape"] == "turned":
        c, z = np.array(p["center"]), np.array(p["axis"]); u = basis(z)[0]; at = lambda q: V3(*(c + u * q[0] + z * q[1])); a = p["start"]; es = []
        for q in p["path"]:
            es.append(cq.Edge.makeLine(at(a), at(q["to"]))); a = q["to"]
        if p["open"]: es.append(cq.Edge.makeLine(at(a), at(p["start"])))
        s = cq.Solid.revolve(cq.Wire.assembleEdges(es), [], 360, V3(*c), V3(*(c + z)))
        return s if s.Volume() > 0 else cq.Solid(s.wrapped.Reversed())
    if p["shape"] == "outline":
        a = p["start"]; es = []
        for q in p["path"]:
            if "angle" in q:
                c, n, u = np.array(q["center"]), np.array(q["axis"]), np.array(a) - np.array(q["center"]); t = q["angle"] / 2
                es.append(cq.Edge.makeThreePointArc(V3(*a), V3(*(c + u * math.cos(t) + np.cross(n, u) * math.sin(t))), V3(*q["to"])))
            else: es.append(cq.Edge.makeLine(V3(*a), V3(*q["to"])))
            a = q["to"]
        return cq.Solid.extrudeLinear(cq.Wire.assembleEdges(es), [], V3(*p["vec"]))
    c = np.array(p["center"])
    if p["shape"] == "cube":
        x, y, z = (np.array(a) for a in p["axes"]); s = np.array(p["size"]); o = c - (s[0] * x + s[1] * y + s[2] * z) / 2
        return cq.Workplane(cq.Plane(V3(*o), V3(*x), V3(*z))).box(*s.tolist(), centered=False).val()
    a = np.array(p["axis"]); o = c - a * p["depth"] / 2
    if p["shape"] == "cylinder": return cq.Solid.makeCylinder(p["radius"], p["depth"], V3(*o), V3(*a))
    return cq.Solid.makeCone(p["radius"], p["radius2"], p["depth"], V3(*o), V3(*a))


def shifted(p, d):
    q = json.loads(json.dumps(p)); at = lambda v: (np.array(v) + d).tolist()
    if "center" in q: q["center"] = at(q["center"])
    if "start" in q:
        q["start"] = at(q["start"])
        for s in q["path"]:
            s["to"] = at(s["to"])
            if "center" in s: s["center"] = at(s["center"])
    return q


def grown(p, k, g, m):
    """the shape, longer by m at one end (g = 1 or -1) along its axis k"""
    if p["shape"] == "outline":
        v = np.array(p["vec"]); u = v / np.linalg.norm(v); q = shifted(p, -u * m if g < 0 else 0 * u); q["vec"] = (v + u * m).tolist(); return q
    if p["shape"] == "turned":          # only a flat end can grow
        q = json.loads(json.dumps(p)); P = [q["start"]] + [s["to"] for s in q["path"]][:None if p["open"] else -1]; top = max(g * a[1] for a in P)
        ends = [a for a in P if abs(g * a[1] - top) < 1e-9 * max(1, abs(top))]; n = len(P)
        for i, a in enumerate(P):
            if a in ends:
                for j in (i - 1, i + 1):
                    if p["open"] and not 0 <= j < n: continue
                    b = P[j % n]
                    if b not in ends and abs(b[0] - a[0]) > 1e-6 * max(1, abs(a[0])): return p
        for a in ends: a[1] += g * m
        if not p["open"]: q["path"][-1]["to"] = list(q["start"])
        return q
    a = np.array(p["axes"][k] if p["shape"] == "cube" else p["axis"]); q = shifted(p, g * a * m / 2)
    if q["shape"] == "cube": q["size"][k] += m
    else: q["depth"] += m
    return q


def wider(p, i, m):
    """an outline with its straight side i moved out by m, the sides beside it made longer; None where that is not possible"""
    n = len(p["path"]); s = p["path"]; at = lambda k: np.array(s[k % n]["to"], float); a, b = at(i - 1), at(i); d, e = a - at(i - 2), at(i + 1) - b
    if n < 3 or any("angle" in s[k % n] for k in (i - 1, i, i + 1)) or min(np.linalg.norm(v) for v in (b - a, d, e)) < 1e-9: return None
    P = np.array([at(k) for k in range(n)]); up = sum(np.cross(P[k] - P[0], P[(k + 1) % n] - P[0]) for k in range(n))
    out = np.cross(b - a, up); out /= np.linalg.norm(out); d, e = d / np.linalg.norm(d), e / np.linalg.norm(e)
    if d @ out < .2 or e @ out > -.2: return None
    q = json.loads(json.dumps(p)); q["path"][i - 1]["to"] = (a + d * m / (d @ out)).tolist(); q["path"][i]["to"] = (b + e * m / (e @ out)).tolist()
    q["start"] = list(q["path"][-1]["to"]); return q


def stick_out(steps, size, body=None):
    """A person lets the shape that cuts stick out of the part: a cut that ends exactly in a face is hard to place, and
    unreliable in Blender. Every side of a cutter grows as long as that takes nothing more away. Each cut also learns
    which earlier shapes it goes through. steps: (op, shape, only) in order; only: a hole in the shape before it. body: what makes a
    solid of a shape, solid_of() if not given."""
    body = body or solid_of
    own = []; out = []; more = .04 * size
    for n, (op, p, only) in enumerate(steps):
        t = body(p)
        if op == 0:
            for (o2, q, own_hole) in steps[n + 1:]:
                if not own_hole: break
                t = t.cut(body(q))
            own.append([n, t]); out.append(dict(p)); continue
        if only:            # it cuts nothing but the shape before it, so it can stick out freely
            p = dict(grown(grown(p, 2, 1, more), 2, -1, more) if p["shape"] not in ("cube", "turned") else p, cuts=[own[-1][0]])
            if p["shape"] == "cube":
                v = np.array(steps[own[-1][0]][1].get("vec") or steps[own[-1][0]][1]["axes"][2]); k = max(range(3), key=lambda i: abs(np.array(p["axes"][i]) @ v))
                p = dict(grown(grown(p, k, 1, more), k, -1, more), cuts=p["cuts"])
            out.append(p); continue
        hit = [(o, v) for o in own for v in (o[1].intersect(t).Volume(),) if v > 1e-9 * o[1].Volume()]         # it cuts these and nothing beside them
        def same(q):
            s = body(q); return all(abs(o[1].intersect(s).Volume() - v) < 1e-6 * max(v, size ** 3 * 1e-9) for o, v in hit)
        p = dict(p)
        ends = [(k, g) for k in range(3) for g in (1, -1)] if p["shape"] == "cube" else [(2, 1), (2, -1)] if p["shape"] != "cone" else []
        for k, g in ends:
            for m in (more, more / 4, more / 16):              # far if there is room, a little otherwise
                q = grown(p, k, g, m)
                if same(q): p = q; break
        for i in range(len(p.get("path", ())) if p["shape"] == "outline" else 0):
            for m in (more, more / 4, more / 16):
                q = wider(p, i, m)
                if not q or same(q): p = q or p; break
        for o, _ in hit: o[1] = o[1].cut(t)
        p["cuts"] = [o[0] for o, _ in hit]; out.append(p)
    return out


def without_idle(made):
    """Leaves out each cut that goes through none of the shapes before it: a learner would only see a loose block."""
    keep = [i for i, m in enumerate(made) if not m["op"] or m["plain"].get("cuts") != []]
    for i in keep:
        if made[i]["plain"].get("cuts"): made[i]["plain"]["cuts"] = [keep.index(j) for j in made[i]["plain"]["cuts"]]
    return [made[i] for i in keep]


def works(k):
    try: s = k.solid(); return s is not None and not s.wrapped.IsNull() and s.Volume() > 0
    except Exception: return False


def lathe(T, tools, size):
    """(how many things a learner does, the tool) when the whole part is one half outline turned round, else None"""
    for k in tools:
        if not k.turned or not works(k) or abs(k.solid().Volume() - T.Volume()) > 1e-6 * T.Volume(): continue
        d = turned(k, 0, size)
        if d and len(d) == 1 and abs(compare(k.solid(), T)[0] - 1) < 1e-5: return 3 + len(d[0][1]["path"]), k
    return None


def recover(T, size, limit, info, simple=False):
    tools = tools_of(T, size, limit); info["tools"] = len(tools)
    if simple:
        if "_whole" not in info: info["_whole"] = lathe(T, tools, size)
        tools = [k for k in tools if k.kind in SIMPLE]
    if not tools: return None
    P, w = probes(T, size); t = inside(T, P, size * 1e-7)
    if left(limit) < (1 if simple else 5): info["note"] = "time"; return None
    M = np.array([k.mask(P) for k in tools]); best = None; dead = set()
    bb = T.BoundingBox(); lo, hi = np.array([bb.xmin, bb.ymin, bb.zmin]) - size * .01, np.array([bb.xmax, bb.ymax, bb.zmax]) + size * .01
    out = ((P < lo) | (P > hi)).any(1); big = M[:, out].any(1)      # reaches outside the part: may cut, never add
    for rnd in range(8):
        keep = np.arange(len(tools))
        if len(tools) > 2500:
            g = np.maximum((M * w) @ (t * 1.), (M * w) @ (~t * 1.)); keep = np.argsort(-g)[:2500]
        err, S, ops = search(M[keep], t, w, 24 if simple else 12, MOST if simple else 45, lambda: left(limit) < (1 if simple else 4), big[keep])
        ops = prune(M, t, w, [(o, int(keep[i])) for o, i in ops])
        bad = [i for _, i in ops if not works(tools[i])]
        if bad: M[bad] = False; dead |= set(bad); continue
        try: sol = play(tools, ops); iou, dv = compare(sol, T)
        except Exception as e: info["note"] = "kernel: " + type(e).__name__; break
        if best is None or (abs(iou - 1) >= 1e-5 and iou > best[0]) or (abs(iou - 1) < 1e-5 and (err, -iou) < (best[4], -best[0])): best = (iou, dv, ops, sol, err)
        if (abs(iou - 1) < 1e-5 and err <= 0) or abs(iou - 1) < 1e-7 or left(limit) < (1 if simple else 6): break
        # points where the rebuilt part is still wrong
        new = []
        for d in (lambda: sol.cut(T), lambda: T.cut(sol)):
            try:
                for q in sorted(d().Solids(), key=lambda q: -q.Volume())[:8]:
                    b = q.BoundingBox(); U = rng.uniform([b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax], (150, 3))
                    new.append(U[inside(q, U, size * 1e-7)][:12])
            except Exception: pass
        if abs(iou - 1) < 1e-5: w[S != t] *= 4
        N = np.concatenate(new) if new else np.zeros((0, 3))
        if not len(N):
            if abs(iou - 1) < 1e-5 and rnd < 3: continue
            break
        P = np.concatenate([P, N]); w = np.r_[w, np.full(len(N), 4. * (rnd + 1))]; t = np.r_[t, inside(T, N, size * 1e-7)]
        M = np.concatenate([M, np.array([k.mask(N) for k in tools])], 1)
        M[list(dead)] = False
    if best: info["_t"] = [(o, tools[i]) for o, i in best[2]]
    if best: info["ops"] = [("+" if o == 0 else "-") + tools[i].kind for o, i in best[2]]
    return best


def reround(S, bl, T):
    """put the rounded edges back on the rebuilt part, one size at a time; an edge that fails is left out"""
    groups = {}
    for f, r in bl: groups.setdefault(round(r, 4), []).append(f)
    for r in sorted(groups, reverse=True):
        fs = groups[r]; ed = []
        for e in S.Edges():
            q = [cq.Vertex.makeVertex(*p.toTuple()) for p in e.positions([.3, .5, .7])]
            if all(min(f.distance(v) for f in fs) < .5 * r for v in q): ed.append(e)
        if not ed: continue
        try: N = S.fillet(r, ed); assert N.isValid() and N.Volume() > 0; S = N
        except Exception:
            for m in [e.positionAt(.5) for e in ed]:
                try:
                    e = min(S.Edges(), key=lambda k: (k.positionAt(.5) - m).Length)
                    N = S.fillet(r, [e]); assert N.isValid() and N.Volume() > 0; S = N
                except Exception: pass
    return S


def main():
    path, out = sys.argv[1], sys.argv[2]; limit = float(sys.argv[3]) if len(sys.argv) > 3 else 60
    info = {"part": path.split("/")[-1][:-5]}
    try:
        T = cq.importers.importStep(path).val(); so = T.Solids(); info["solids"] = len(so); T = so[0] if len(so) == 1 else cq.Compound.makeCompound(so)
        size = T.BoundingBox().DiagonalLength; info["faces"] = len(T.Faces())
        bl = blends(T, size); info["rounds"] = len(bl); body = None; res = []
        if bl:
            body = guarded(lambda: unround(T, bl), 10)
        info["unrounded"] = body is not None
        for sh, way in ((T, "simple"), (body, "simple unrounded")):         # only cubes, cylinders and cones first
            if sh is None: continue
            tries = []; end = time.time() - T0 + min(limit * .5, 12)
            for k in range(5):                                  # other test points give another way: the shortest is kept
                if left(end) < 2: break
                b = recover(sh, size, min(end, time.time() - T0 + 5), info, True)
                if b and (abs(b[0] - 1) < 1e-5 and b[4] <= 0 or abs(b[0] - 1) < 1e-7) and len(b[2]) <= MOST: tries.append((len(b[2]), k, b, info["ops"], info["_t"]))
            b = None
            if tries: _, _, b, info["ops"], info["_t"] = min(tries, key=lambda q: q[:2])
            whole = info.pop("_whole", None)                    # a shape is about 4 actions, cutting with it one more
            if whole and (not b or sum(4 + o for o, _ in info["_t"]) > whole[0]):
                b = (1., 0., [(0, 0)], whole[1].solid(), 0); info["ops"] = ["+revolve"]; info["_t"] = [(0, whole[1])]
            if b: break
        if b:
            sol, ops, back = b[3], info["ops"], False
            if sh is not T:
                r = guarded(lambda: reround(sol, bl, T), 15)
                if r is not None: sol, ops, back = r, ops + ["round"], True
            i2, d2 = compare(sol, T)
            if abs(i2 - 1) < 1e-5 or sh is not T and i2 > .99: res.append((i2, d2, len(b[2]) + back, sol, ops, way, info["_t"]))
        if res: b = body = None
        else: b = recover(T, size, (time.time() - T0) + limit * (.5 if body else 1), info)          # as it is
        if b: res.append((b[0], b[1], len(b[2]), b[3], info.get("ops"), "plain", info["_t"]))
        if body and not (b and abs(b[0] - 1) < 1e-5 and b[4] <= 0):                      # without its rounded edges, which come back at the end
            b = recover(body, size, (time.time() - T0) + limit * .5, info)
            if b:
                info["body_iou"] = round(b[0], 7); sol, back = b[3], False
                try:
                    r = guarded(lambda: reround(sol, bl, T), 15); i2, d2 = compare(r, T)
                    if i2 >= compare(sol, T)[0]: sol = r; back = True
                except Exception: pass
                i2, d2 = compare(sol, T); res.append((i2, d2, len(b[2]) + back, sol, info["ops"] + ["round"] * back, "unrounded", info["_t"]))
        if res:
            iou, dv, n, sol, ops, way, tt = max(res, key=lambda r: (min(r[0], .99999), r[5] == 'unrounded'))
            info.update(iou=round(iou, 7), dv=round(dv, 6), steps=n, ops=ops, way=way)
            pieces = []
            for o, k in tt:
                v, f = k.solid().tessellate(size * 5e-4, .12); pieces.append(dict(op=o, kind=k.kind, v=[[round(float(c), 6) for c in q.toTuple()] for q in v], f=[list(q) for q in f]))
            json.dump(pieces, open(out.replace(".json", ".pieces"), "w"))
            shapes = None                # of the closest result that a learner can make: the closest of all may have a side nobody can draw
            for q in sorted(res, key=lambda q: -min(q[0], .99999)):
                each = [drawn(k, o, size) for o, k in q[6]]
                if all(each): shapes = [d for e in each for d in e]; info["shapes_iou"] = round(q[0], 7); info["shapes_way"] = q[5]; break
            if shapes:                   # what a learner makes, in order (to_blend.py)
                info["shapes"] = len(shapes)
                made = [dict(op=o, plain=q) for (o, _, _), q in zip(shapes, stick_out(shapes, size))]
                json.dump(without_idle(made), open(out.replace(".json", ".shapes"), "w"))
            sol.exportStep(out.replace(".json", ".step"))
    except Exception as e:
        info["error"] = type(e).__name__ + ": " + str(e)[:120]
    info.pop("_t", None); info.pop("_whole", None); info["seconds"] = round(time.time() - T0, 1)
    json.dump(info, open(out, "w")); print(json.dumps(info)[:400])


if __name__ == "__main__": main()
