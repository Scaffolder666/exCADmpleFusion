"""Parts that come again together are copied together (user decision 2027-01-02): two legs and two rails, and the same four at
the other end. The first set is made; the second is one step: select the set, copy it, move it. Found from where the copies of
a STEP file's equal parts stand, never from their names. Parts that were turned or mirrored, that go on being shaped, or that do
not touch each other stay single copies."""
import math

NEAR = .002         # of the model's size: closer than this, two parts touch, and two distances are the same


def _close(a, b, tol):
    return max(abs(x - y) for x, y in zip(a, b)) <= tol


def _touch(a, b, tol):
    return all(a["lo"][i] - tol <= b["hi"][i] and b["lo"][i] - tol <= a["hi"][i] for i in range(3))


def _families(steps, reads):
    """first part -> {part: how far it is moved from the first}: the first and its copies, all finished when they were copied"""
    own, at = {}, {}
    for i, st in enumerate(steps):
        own.setdefault(st["object"], []).append(i)
    for st in steps:
        a, ob = st.get("args") or {}, st["object"]
        if st["operator"] != "object.duplicate" or a["linked"] or a["orient"] != "GLOBAL" or len(own[ob]) > 1:
            continue
        first, by = at.get(a["source"], (a["source"], [0., 0., 0.]))
        at[ob] = (first, [x + y for x, y in zip(by, a["value"])])
    out = {}
    for ob, (first, by) in at.items():
        out.setdefault(first, {first: [0., 0., 0.]})[ob] = by
    for first, members in list(out.items()):
        start = min(own[ob][0] for ob in members if ob != first)
        if first not in own or own[first][-1] > start or any(r in members and steps[i]["operator"] != "object.duplicate" for i in range(len(steps)) for r in reads(steps[i])):
            del out[first]
    return out


def _pairs(members, first, v, made, taken, tol):
    """[(part, the part that stands v further on)], the first part never as a copy"""
    out, used = [], set()
    for ob in sorted(members, key=lambda o: math.dist(members[o], (0, 0, 0))):
        if ob in used or ob in made:
            continue
        goal = [x + y for x, y in zip(members[ob], v)]
        far = next((o for o in members if o not in (first, ob) and o not in used and o not in made and o not in taken and _close(members[o], goal, tol)), None)
        if far:
            out.append((ob, far))
            used |= {ob, far}
    return out


def _together(pairs, boxes, tol):
    """the pairs in groups whose first parts touch each other"""
    left, out = list(pairs), []
    while left:
        group = [left.pop(0)]
        for p in group:
            near = [q for q in left if _touch(boxes[p[0]], boxes[q[0]], tol)]
            group += near
            left = [q for q in left if q not in near]
        out.append(group)
    return out


def find(steps, boxes, reads):
    """[(how far, [(part, its copy), ...])], the largest sets first. boxes: part -> {"lo", "hi"} in the scene."""
    families = {f: m for f, m in _families(steps, reads).items() if all(o in boxes for o in m)}
    if len(families) < 2:
        return []
    tol = NEAR * max(max(b["hi"][i] for b in boxes.values()) - min(b["lo"][i] for b in boxes.values()) for i in range(3))
    of = {ob: f for f, m in families.items() for ob in m}
    ways = []
    for f, m in families.items():
        for a in m:
            for b in m:
                v = [y - x for x, y in zip(m[a], m[b])]
                if a != b and b != f and not any(_close(v, w, tol) for w in ways):
                    ways.append(v)
    out, made, taken = [], set(), set()          # made: copied as part of a set; taken: one that a set is copied from
    while True:
        best = None
        for v in ways:
            pairs = [p for f, m in families.items() for p in _pairs(m, f, v, made, taken, tol)]
            for group in _together(pairs, boxes, tol):
                if len({of[a] for a, _ in group}) > 1 and (best is None or (len(group), -math.dist(v, (0, 0, 0))) > (len(best[1]), -math.dist(best[0], (0, 0, 0)))):
                    best = (v, group)
        if not best:
            return out
        out.append(best)
        taken |= {a for a, _ in best[1]}
        made |= {b for _, b in best[1]}


def together(steps, boxes, reads):
    """The steps, with one step for every set that comes again."""
    for v, pairs in find(steps, boxes, reads):
        pair, first = dict(pairs), {st["object"]: st for st in steps}
        order = [st["object"] for st in steps]
        here = sorted(pair, key=order.index)
        copies = {b: a for a, b in pairs}
        out = []
        for st in steps:
            a = st.get("args") or {}
            if st["object"] in copies:
                continue
            if st["operator"] == "object.duplicate" and a["source"] in copies:      # it was copied from the second set: now from the first
                st = dict(st, args=dict(a, source=copies[a["source"]], value=[round(x + y, 4) + 0. for x, y in zip(a["value"], v)]))
            out.append(st)
        lead = first[pair[here[-1]]]         # the copy of what was made last: the set waits for it
        new = dict(lead, title="Copy the whole set (Shift+D)", do="We need the same %d parts once more. Copy them together." % len(here),
                   args=dict(lead["args"], source=here[-1], value=[round(x, 4) + 0. for x in v],
                             **{"with": [{"source": a, "object": pair[a], "part": first[pair[a]]["part"], "rec": first[pair[a]].get("rec")} for a in here[:-1]]}))
        at = max([i for i, st in enumerate(out) if st["object"] in pair], default=-1) + 1
        later = sum(1 for st in steps[:order.index(lead["object"])] if st["object"] not in copies)
        out.insert(max(at, later), new)
        steps = out
    return steps
