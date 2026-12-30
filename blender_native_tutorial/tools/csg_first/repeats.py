"""The same shape again and again at equal distances (the holes of a grille, the pins of a plug) is one shape for a person: it is made
once and copied in a row, and the row is copied (Array). Three or more equal ones round a centre are one that is turned round it (Spin)."""
import json, math
import numpy as np
import csgfirst as C

FEW = 3             # fewer equal shapes than this are made one by one
MANY = 50           # so many copies cut last: Blender works all of them out again after every change to the part


def alike(q, near):
    """equal for two pieces that are the same shape in two places, and cut the same pieces"""
    p = q["plain"]; at = np.array(p.get("center") or p["start"]); r = lambda v: (np.round(np.array(v, float) / near) + 0.).tolist(); way = lambda v: (np.round(v, 4) + 0.).tolist()
    axis = np.array(p.get("axis", [0, 0, 0]), float); axis = axis * (np.sign(axis[np.abs(axis).argmax()]) if p["shape"] == "cylinder" and axis.any() else 1)
    side = [[r(np.array(s["to"]) - at)] + ([r(np.array(s["center"]) - at), way(s["axis"]), round(s["angle"], 3)] if "center" in s else []) for s in p.get("path", ()) if p["shape"] == "outline"]
    return json.dumps([q["op"], p["shape"], way(axis), way(p.get("axes", [])), r(p.get("size", [])), r([p.get(k, 0) for k in ("radius", "radius2", "depth")]), r(p.get("vec", [])), side])


def lattice(P, near):
    """the largest full row or grid of equal steps among the points: (indices, [counts], [steps]), else None"""
    find = lambda p: next(iter(np.flatnonzero(np.abs(P - p).max(1) < near)), None); N = len(P); steps = []
    for i in range(N):
        for v in P - P[i]:
            if np.linalg.norm(v) > near and v[np.flatnonzero(np.abs(v) > near)[0]] > 0 and not any(np.abs(v - u).max() < near for u in steps): steps.append(v)
        if i >= 8: break
    steps = sorted(steps, key=lambda v: round(np.linalg.norm(v), 6))[:16]; best = None
    def row(i, u):
        out = [i]
        while (j := find(P[out[-1]] + u)) is not None: out.append(j)
        return out
    for a, u in enumerate(steps):
        rows = {i: row(i, u) for i in range(N) if find(P[i] - u) is None}
        for i, r in rows.items():
            for v in [None] + [v for v in steps[a + 1:] if np.linalg.norm(np.cross(u, v)) > .2 * np.linalg.norm(u) * np.linalg.norm(v)]:
                g = [r]
                while v is not None:
                    n = find(P[g[-1][0]] + v); n = row(n, u)[:len(r)] if n is not None else []
                    if len(n) < len(r): break
                    g.append(n)
                size = len(g) * len(r); tidy = v is None or abs(u @ v) < 1e-3 * np.linalg.norm(u) * np.linalg.norm(v)
                if (len(g) > 1 or v is None) and (best is None or (size, tidy) > best[0]): best = (size, tidy), [k for q in g for k in q], [len(r)] + [len(g)] * (len(g) > 1), [w.tolist() for w in (u, v)[:len(g[:2])]]
    return best[1:] if best and best[0][0] >= FEW else None


def circle(P, axis, near):
    """(centre) when all the points stand at equal angles round it"""
    c = P.mean(0); d = P - c; r = np.linalg.norm(d, axis=1)
    if np.ptp(r) > near or r.min() < near or np.abs(d @ axis).max() > near: return None
    x = d[0] / r[0]; y = np.cross(axis, x); t = np.sort(np.arctan2(d @ y, d @ x)); gap = np.diff(np.append(t, t[0] + 2 * math.pi))
    return c if np.ptp(gap) * r.max() < 2 * near else None


def together(pieces, size):
    """the pieces with equal ones in a grid or a circle taken as one"""
    if len(pieces) < FEW: return pieces
    near = 1e-3 * size; by = {}
    for k, q in enumerate(pieces):
        if "ring" not in q["plain"]: by.setdefault(alike(q, near), []).append(k)
    cut_by = {}
    for q in pieces:
        for i in q["plain"].get("cuts", ()): cut_by.setdefault(i, []).append(id(q))
    into = {}; extra = {}
    for ks in by.values():
        groups = {}
        for k in ks: groups.setdefault(json.dumps(cut_by.get(k, []) if not pieces[k]["op"] else []), []).append(k)       # copies share what cuts them
        for ks in groups.values():
            while len(ks) >= FEW:
                P = np.array([pieces[k]["plain"].get("center") or pieces[k]["plain"]["start"] for k in ks]); g = lattice(P, near); p = pieces[ks[0]]["plain"]
                c = circle(P, np.array(p["axis"]), near) if p["shape"] == "cylinder" and (not g or len(g[0]) < len(ks)) else None
                if c is not None: mine = ks; extra[ks[0]] = dict(ring=dict(n=len(ks), center=c.tolist(), axis=p["axis"]))
                elif g: mine = [ks[i] for i in g[0]]; extra[mine[0]] = dict(grid=dict(n=g[1], step=g[2]))
                else: break
                for k in mine: into[k] = mine[0]
                ks = [k for k in ks if k not in into]
    first = {}; new = {}; out = []
    for k in into: first.setdefault(into[k], min(j for j in into if into[j] == into[k]))
    for k, q in enumerate(pieces):                      # it stands where the first of them stood
        head = into.get(k, k)
        if first.get(head, k) != k: continue
        new[head] = len(out); out.append((head, dict(pieces[head], plain=dict(pieces[head]["plain"], **extra.get(head, {})))))
    where = lambda i: new[into.get(i, i)]
    for head, q in out:
        if "cuts" in q["plain"]: q["plain"]["cuts"] = sorted({where(i) for k in ([j for j in into if into[j] == head] or [head]) for i in pieces[k]["plain"]["cuts"]})
    return put([q for _, q in out], range(len(out)))


def put(pieces, order):
    """the pieces in this order, a cut of very many copies last"""
    order = sorted(order, key=lambda k: pieces[k]["op"] and "grid" in pieces[k]["plain"] and math.prod(pieces[k]["plain"]["grid"]["n"]) >= MANY)
    new = {k: n for n, k in enumerate(order)}; out = [dict(pieces[k], plain=dict(pieces[k]["plain"])) for k in order]
    for q in out:
        if "cuts" in q["plain"]: q["plain"]["cuts"] = sorted(new[i] for i in q["plain"]["cuts"])
    return out


def spots(p):
    """how far each copy stands from the first, for a grid"""
    g = p["grid"]; out = [np.zeros(3)]
    for n, v in zip(g["n"], g["step"]): out = [q + i * np.array(v) for i in range(n) for q in out]
    return out
