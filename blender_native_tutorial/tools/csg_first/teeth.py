"""An outline with the same tooth all the way round (a gear, a splined shaft) is not drawn side by side: a cylinder is added, and one
tooth, which is copied round it (Spin with Use Duplicates). The tooth reaches into the cylinder, so nothing has to meet exactly."""
import math
import numpy as np
import csgfirst as C

MANY = 12           # fewer teeth than this are drawn


def toothed(p):
    """(the cylinder, the tooth with its "ring") for such an outline, else None"""
    if p["shape"] != "outline" or len(p["path"]) < 2 * MANY: return None
    P = np.array([s["to"] for s in p["path"]]); v = np.array(p["vec"]); deep = np.linalg.norm(v); z = v / deep
    c = P.mean(0); x, y = C.basis(z)[:2]; r = np.hypot((P - c) @ x, (P - c) @ y); low, top = r.min(), r.max(); near = 2e-3 * top
    if any("angle" in s and np.linalg.norm(np.array(s["center"]) - c) > near and s["angle"] > .2 for s in p["path"]): return None
    turn = np.arctan2((P - c) @ y, (P - c) @ x); step = np.angle(np.exp(1j * (np.roll(turn, -1) - turn))); N = len(P)
    same = lambda m: np.abs(np.roll(r, -m) - r).max() < near and np.abs(np.roll(step, -m) - step).max() * top < near
    m = next((m for m in range(2, N // MANY + 1) if N % m == 0 and same(m)), None)
    if not m or abs(abs(step.sum()) - 2 * math.pi) > 1e-3: return None
    n = N // m; high = r > low + near; first = next((i for i in range(N) if high[i] and not high[i - 1]), None)
    if first is None: return None
    run = [i % N for i in range(first, first + m) if high[i % N]]
    if len(run) == m or run != [(first + k) % N for k in range(len(run))]: return None          # no gap between two teeth, or two kinds of tooth
    foot = P[run[0] - 1], P[(run[-1] + 1) % N]; wide = np.linalg.norm(P[run[-1]] - P[run[0]]); base = np.linalg.norm(foot[1] - foot[0])
    sink = min(top - low, .1 * low); mid = c + z * deep / 2; ring = dict(n=n, center=c.tolist(), axis=z.tolist())
    core = dict(shape="cylinder", center=mid.tolist(), axis=z.tolist(), radius=float(low), depth=float(deep))
    if (r[run] > top - near).all() and abs(wide - base) < .2 * wide:                            # straight sides: a cube
        ways = [math.cos(t) * x + math.sin(t) * y for t in (np.angle(np.exp(1j * turn[run]).sum()) + 2 * math.pi * k / n for k in range(n))]
        out = max(ways, key=lambda u: (round(np.abs(u).max(), 3), round(u[2], 3), round(u.sum(), 3)))      # the one that stands straightest
        if n >= 24:                     # so many small teeth may all be turned a little: then the first one stands quite straight
            e = np.zeros(3); k = np.abs(out).argmax(); e[k] = np.sign(out[k])
            if abs(e @ z) < 1e-6: out = e
        size = [float(deep), float((wide + base) / 2), float(top - low + sink)]
        return core, dict(shape="cube", center=(mid + out * (top + low - sink) / 2).tolist(), axes=[z.tolist(), np.cross(out, z).tolist(), out.tolist()], size=size, ring=ring)
    inner = [q + (c - q) * sink / low for q in foot]; way = [inner[0], *P[run], inner[1]]
    return core, dict(shape="outline", start=way[0].tolist(), path=[dict(to=q.tolist()) for q in way[1:] + way[:1]], vec=v.tolist(), ring=ring)


def easier(pieces):
    """the pieces with every toothed outline that is added taken as cylinder and teeth; what cuts it still does"""
    out, at = [], {}
    for k, q in enumerate(pieces):
        p = q["plain"]; two = toothed(p) if q["op"] == 0 else None; at[k] = [len(out)]
        if two: at[k].append(len(out) + 1); out += [dict(op=0, plain=s) for s in two]; continue
        if "cuts" in p:
            tool = C.solid_of(p); hit = lambda i: "ring" not in out[i]["plain"] or reaches(tool, out[i - 1]["plain"], out[i]["plain"])
            p = dict(p, cuts=[i for old in p["cuts"] for i in at[old] if hit(i)])
        out.append(dict(q, plain=p))
    return out


def reaches(tool, core, tooth):
    """whether a cut goes as far out as the teeth"""
    inside = dict(core, radius=core["radius"] * .9)
    return tool.cut(C.solid_of(inside)).intersect(C.solid_of(dict(core, radius=core["radius"] * 1.5))).Volume() > 1e-6 * tool.Volume()
