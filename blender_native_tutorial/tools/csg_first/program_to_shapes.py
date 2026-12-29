"""A CadQuery program written by CADMAGEDDON (arXiv 2611.22563) -> the shapes to_blend.py makes in Blender.
  python program_to_shapes.py reconstruction.py out.shapes
The program is run once, and every feature it builds is noted down: what is pushed or turned, added or cut, and what is copied round an
axis. A feature that a learner cannot make in Blender yet stops the program with its name."""
import json, math, sys
import numpy as np
import cadquery as cq
import csgfirst as C

W = cq.Workplane; NOTES = {}         # solid -> [(op, feature, (axis point, axis, angle) or None)]


def key(w): return [v.hashCode() if hasattr(v, "hashCode") else id(v) for v in w.vals()]


def notes(w):
    if getattr(w, "_made", None) is not None: return w._made
    out = []
    for k in key(w): out += NOTES.get(k) or stop("a shape made in another way")
    return out


def stop(what): raise SystemExit("This cannot be taught yet: %s." % what)


def mark(w, made):
    w._made = made
    if len(w.vals()) == 1: NOTES[key(w)[0]] = made
    return w


def wrap(name, how):
    old = getattr(W, name)
    def new(self, *a, **k):
        before = list(self.ctx.pendingWires); w = old(self, *a, **k); made = how(self, before, w, a, k)
        return w if made is None else mark(w, made)
    setattr(W, name, new)


DEEP = [0]
def feature(kind):
    def how(self, wires, w, a, k):
        solids = w.vals()[0].Solids() if len(w.vals()) == 1 else [s for v in w.vals() for s in v.Solids()]
        if len(solids) != 1: stop("one step that makes several pieces")
        turn = None
        if kind == "revolve":
            if a and abs(a[0] - 360) > 1e-6: stop("something turned only part of the way")
            p, q = (self.plane.toWorldCoords(tuple(v) + (0,) * (3 - len(v))) for v in (a[1:3] if len(a) > 2 else (k.get("axisStart", (0, 0, 0)), k.get("axisEnd", (0, 1, 0)))))
            turn = (C.arr(p), C.arr(q - p) / np.linalg.norm(C.arr(q - p)))
        return [(0, dict(kind=kind, solid=solids[0], wires=wires, turn=turn, vec=C.arr(self.plane.zDir) * a[0] if kind == "extrude" and a else None), None)]
    return how


def joined(self, _, w, a, k): return notes(self) + notes(a[0])


def less(self, _, w, a, k):
    if any(op for op, *_ in notes(a[0])): stop("a cut inside a cut")
    return notes(self) + [(1, f, r) for _, f, r in notes(a[0])]


def rotated(self, _, w, a, k):
    p, q = (np.array(tuple(v), float) for v in a[:2])
    return [(op, f, (p, (q - p) / np.linalg.norm(q - p), a[2])) for op, f, r in notes(self)]


for n in ("sweep", "loft", "fillet", "chamfer", "shell", "intersect", "mirror", "translate", "twistExtrude"):
    wrap(n, lambda self, w, r, a, k, n=n: stop("a step made with '%s'" % n))
wrap("extrude", feature("extrude")); wrap("revolve", feature("revolve")); wrap("union", joined); wrap("cut", less); wrap("rotate", rotated)


def corners_only(P, tol):
    """a chain of points without those that lie nearly on the line between their neighbours (Douglas and Peucker 1973)"""
    P = np.asarray(P, float)
    if len(P) < 3: return P
    d = P[-1] - P[0]; n = np.linalg.norm(d); off = np.linalg.norm(P - P[0] if n < 1e-9 else (P - P[0]) - np.outer((P - P[0]) @ (d / n), d / n), axis=1); k = int(off.argmax())
    return P[[0, -1]] if off[k] <= tol else np.concatenate([corners_only(P[:k + 1], tol)[:-1], corners_only(P[k:], tol)])


def simpler(w, tol, arcs):
    """[(corner, corner, arc or None)] round a wire, with only the corners and arcs a person would draw"""
    o = C.outline(w, [0, 0, 0])
    if o is None: return None
    runs = [[np.array(o["start"])]]; out = []
    for s in o["path"]:
        a, b = runs[-1][-1], np.array(s["to"])
        if "angle" not in s: runs[-1].append(b); continue
        c, n = np.array(s["center"]), np.array(s["axis"]); u = a - c
        if arcs and s["angle"] > 1.2: runs += [dict(a=a, b=b, center=s["center"], axis=s["axis"], angle=s["angle"]), [b]]; continue
        runs[-1] += [c + u * math.cos(t) + np.cross(n, u) * math.sin(t) for t in np.linspace(0, s["angle"], 9)[1:-1]] + [b]
    if len(runs) > 1: runs[-1] += runs[0][1:]; runs = runs[1:]                      # begin at an arc
    else:                                                                       # begin at the corner that lies farthest out
        P = runs[0][:-1]; k = max(range(len(P)), key=lambda i: np.linalg.norm(P[i] - np.mean(P, 0))); runs = [P[k:] + P[:k + 1]]
    for r in runs:
        if isinstance(r, dict): out.append((r["a"], r["b"], {k: r[k] for k in ("center", "axis", "angle")})); continue
        Q = corners_only(r, tol) if len(r) > 1 else r; out += [(a, b, None) for a, b in zip(Q, Q[1:])]
    k = next((i for i in range(len(out)) if out[i][2] is None and out[i - 1][2] is None), 0)
    return out[k:] + out[:k]


def outline(w, vec, tol):
    way = simpler(w, tol, True)
    return way and dict(shape="outline", start=way[0][0].tolist(), path=[dict(to=b.tolist(), **(c or {})) for _, b, c in way], vec=[float(v) for v in vec])


def past_the_rim(p, ring, rim):
    """a gap that is cut into a rim begins outside it, so that nothing thin is left"""
    if p["shape"] != "outline": return
    c, z = np.array(ring["center"]), np.array(ring["axis"]); far = 1.04 * rim / math.cos(math.pi / max(ring["n"], 6))
    def out(v):
        d = np.array(v) - c; h = z * (d @ z); r = np.linalg.norm(d - h)
        return (c + h + (d - h) * (far / r)).tolist() if r > .96 * rim else v
    p["start"] = out(p["start"])
    for s in p["path"]:
        s["to"] = out(s["to"])


def shapes(f, size):
    """[shape, its holes...] of one feature"""
    p = C.plain(f["solid"])
    if p: return [p]
    if f["kind"] == "extrude":
        one = lambda w: C.plain(cq.Solid.extrudeLinear(w, [], C.V3(*f["vec"]))) or outline(w, f["vec"], .006 * size)
        out = [one(w) for w in sorted(f["wires"], key=lambda w: -cq.Face.makeFromWires(w).Area())]
    else:
        c, z = f["turn"]; far = max((C.arr(v.Center()) - c for w in f["wires"] for v in w.Vertices()), key=lambda v: np.linalg.norm(v - z * (v @ z)))
        u = far - z * (far @ z); u /= np.linalg.norm(u); out = []
        for w in f["wires"]:
            way = simpler(w, .006 * size, False)
            out.append(way and C.half(cq.Wire.makePolygon([C.V3(*a) for a, _, _ in way], close=True), c, z, u, size))
    return None if None in out else out


def rounder(p):
    """a hole that a coarse mesh shows as an eight-sided one is a round hole: a cylinder"""
    if not p or p["shape"] != "outline" or len(p["path"]) < 3: return p
    w = max(C.solid_of(dict(p)).Faces(), key=lambda f: abs(C.arr(f.normalAt()) @ np.array(p["vec"]))).outerWire()
    P = np.array([C.arr(e.positionAt(t)) for e in w.Edges() for t in np.linspace(0, 1, 9)]); v = np.array(p["vec"]); h = np.linalg.norm(v); v = v / h
    c = (P.min(0) + P.max(0)) / 2; r = np.linalg.norm(np.cross(P - c, v), axis=1)
    if r.min() < .89 * r.max(): return p
    c = c + v * ((np.array(p["start"]) - c) @ v + h / 2)
    return dict(shape="cylinder", center=c.tolist(), axis=v.tolist(), radius=float((r.min() + r.max()) / 2), depth=float(h))


def filled(steps, ring_of):
    """the body without a bore that a later cut opens anyway: a plain disc is what a person begins with"""
    op, p, _ = steps[0]
    if p["shape"] != "turned" or p["open"] or len(p["path"]) != 4 or len(steps) < 2: return steps
    Q = np.array([p["start"]] + [q["to"] for q in p["path"]][:3]); lo, hi = Q.min(0), Q.max(0); a = np.array(p["axis"])
    if any(min(abs(q - lo)[i], abs(q - hi)[i]) > 1e-6 * hi[0] for q in Q for i in (0, 1)): return steps
    q = dict(shape="cylinder", center=(np.array(p["center"]) + a * (lo[1] + hi[1]) / 2).tolist(), axis=p["axis"], radius=float(hi[0]), depth=float(hi[1] - lo[1]))
    bore = C.solid_of(dict(q, radius=float(lo[0])))
    if any(op and k not in ring_of and bore.intersect(C.solid_of(t)).Volume() > .99 * bore.Volume() for k, (op, t, _) in enumerate(steps)): return [(0, q, False)] + steps[1:]
    return steps


def placed(p, M):
    """the shape where the part lies in its own file: M is turned, moved and resized, nothing else"""
    k = abs(np.linalg.det(M[:3, :3])) ** (1 / 3); R = M[:3, :3] / k; q = json.loads(json.dumps(p))
    at = lambda v: (M[:3, :3] @ np.array(v) + M[:3, 3]).tolist(); to = lambda v: (R @ np.array(v)).tolist()
    for o in [q] + (q["path"] if q["shape"] == "outline" else []) + ([q["ring"]] if "ring" in q else []):
        for n in ("center", "to", "start"):
            if n in o: o[n] = at(o[n]) if len(o[n]) == 3 else [v * k for v in o[n]]
        if "axis" in o: o["axis"] = to(o["axis"])
    if q["shape"] == "turned":
        for o in q["path"]: o["to"] = [v * k for v in o["to"]]
    if "vec" in q: q["vec"] = [v * k for v in to(q["vec"])]
    if "axes" in q: q["axes"] = [to(a) for a in q["axes"]]
    if "size" in q: q["size"] = [v * k for v in q["size"]]
    for n in ("radius", "radius2", "depth"):
        if n in q: q[n] *= k
    return q


def main():
    src, dst = sys.argv[1:3]; ns = {"show_object": lambda *a, **k: None}
    exec(compile(open(src).read(), src, "exec"), ns)
    made = notes(ns["result"]); size = ns["result"].val().BoundingBox().DiagonalLength; out = []; rings = {}
    for op, f, r in made:
        if r is not None and id(f) in rings: rings[id(f)].append(r); continue
        if id(f) in rings and r is None: stop("the same shape used twice")
        rings[id(f)] = []; out.append((op, f))
    steps = []; ring_of = {}
    for op, f in out:
        s = shapes(f, size); rs = rings[id(f)]
        if s is None: stop("an outline with a side that is neither straight nor round")
        if len(s) > 1 and (op or rs): stop("a cut or a repeated shape with a hole in it")
        if rs:
            p, z, _ = rs[0]; n = len(rs) + 1
            if any(abs((t[2] - 360 / n * (i + 1)) % 360) > .01 or np.linalg.norm(np.cross(t[1], z)) > 1e-6 for i, t in enumerate(rs)): stop("copies that are not evenly spread")
            ring_of[len(steps)] = g = dict(n=n, center=p.tolist(), axis=z.tolist())
            if op: past_the_rim(s[0], g, max(np.linalg.norm(np.cross(C.arr(v.Center()) - p, z)) for v in out[0][1]["solid"].Vertices()))
        steps += [(op, rounder(s[0]) if op else s[0], False)] + [(1, rounder(h), True) for h in s[1:]]
    steps = filled(steps, ring_of); done = C.stick_out(steps, size)
    for k, g in ring_of.items(): done[k]["ring"] = g
    if "_FRAME" in ns: back = np.linalg.inv(np.array(ns["_FRAME"], float)); done = [placed(p, back) for p in done]
    json.dump([dict(op=op, plain=p) for (op, _, _), p in zip(steps, done)], open(dst, "w"))
    print("SHAPES", len(steps), [(("cut " if op else "") + p["shape"] + (" x%d" % p["ring"]["n"] if "ring" in p else "") + (" %d sides" % len(p["path"]) if "path" in p else "")) for (op, _, _), p in zip(steps, done)])


if __name__ == "__main__": main()
