"""Where a part is made (user decision 2026-12-26: "像设计师一样，在附近建").

A recording makes every part at the world origin, scales, turns and moves it. A
person builds near the place. So the opening steps of a part (Add, Scale, Apply,
Rotate, Move) become a shape drawn with Blender's own Add Cylinder / Add Cube tool:

  face    right on the face where the part sits; nothing to move
  push    on a face in front of it, then pushed straight in (a hole, a pin)
  beside  on the floor in the empty space beside the model, then turned and moved in

The final shape and place of every part stay the author's. Two halves:

  measure(lesson, compiled)   inside Blender: every face a part could be drawn on, as lesson["places"]
  place(steps, places, ...)   plain Python, once the order of the parts is known: picks one and rewrites the steps
"""
import math

OPENING = ("object.primitive_add", "object.transform", "object.transform_apply")
SIDES = 12              # directions a face is looked at from
SLANT = (.68, .73)      # as the player looks at a face to draw on (camera.drawing_eye)
LOW = -.15              # never from far below the floor
DOWN = -.6              # nobody draws on a face that looks down
SIDES_LEAST = 3         # a face seen through a gap only is as good as hidden
SWAY = .1               # the eye is near, not infinitely far: a side counts as free with this much to spare
EDGE = .94              # the drag starts this far out: the very edge of a face cannot be pointed at
FAR = .45               # pushed in at most this share of the model's size
FAR_ASKED = .7          # the same, when a designer (the AI) asks for it: a shaft slid through its bearings
SPAN = 60.              # a shape longer than this many times its width is not drawn by eye


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def add(a, b, f=1.):
    return [x + f * y for x, y in zip(a, b)]


def unit(a):
    n = math.sqrt(dot(a, a))
    return [x / n for x in a]


def tool_axes(normal):
    """The X, Y and Z of a shape that Blender's Add tools draw on a face with this normal (measured in 5.3 with the real
    mouse on faces of nine directions: they depend on the face alone, not on the view). On the floor they are the world's."""
    z = unit(normal)
    k = max(range(3), key=lambda i: round(abs(z[i]), 6))
    x = [0., 0., 0.]
    x[(k + 1) % 3] = 1. if k == 1 or z[k] > 0 else -1.
    x = unit(add(x, z, -dot(x, z)))
    return [x, cross(z, x), z]


def euler(axes):
    """XYZ Euler angles of an object whose own X, Y, Z are these."""
    x, y, z = axes
    c = math.hypot(x[0], x[1])
    if c > 1e-6:
        out = [math.atan2(y[2], z[2]), math.atan2(-x[2], c), math.atan2(x[1], x[0])]
    else:
        out = [math.atan2(-z[1], y[1]), math.atan2(-x[2], c), 0.]
    return [round(v, 6) + 0. for v in out]


def _same(a, b, tol=1e-3):
    return all(abs(p - q) < tol for u, v in zip(a, b) for p, q in zip(u, v))


# ------------------------------------------------------------- inside Blender
def _shape(kind, vs):
    """A cylinder or a box as it stands, or None (squashed, slanted): its own axes, sizes and middle."""
    mid = [sum(c) / len(vs) for c in zip(*vs)]
    if kind == "cube":
        if len(vs) != 8:
            return None
        edges = [add(vs[i], vs[0], -1) for i in (4, 2, 1)]
        if any(dot(e, e) < 1e-12 for e in edges):
            return None
        axes = [unit(e) for e in edges]
        if any(abs(dot(axes[i], axes[j])) > 1e-3 for i, j in ((0, 1), (0, 2), (1, 2))):
            return None
        return {"axes": axes, "size": [math.sqrt(dot(e, e)) for e in edges], "mid": mid}
    low, high = vs[0::2], vs[1::2]
    a, b = ([sum(c) / len(q) for c in zip(*q)] for q in (low, high))
    tall, y = add(b, a, -1), add(low[0], a, -1)
    r, h = math.sqrt(dot(y, y)), math.sqrt(dot(tall, tall))
    if min(r, h) < 1e-6 or any(abs(math.dist(p, a) - r) > 1e-3 * r for p in low) or abs(dot(unit(y), unit(tall))) > 1e-3:
        return None
    y, z = unit(y), unit(tall)
    return {"axes": [cross(y, z), y, z], "size": [2 * r, 2 * r, h], "mid": mid, "sides": len(low)}


def _fixed(sts, step, ob):
    """Do later steps count on the part's own axes? Then it may only be drawn where Blender gives it the same ones."""
    for st in sts:
        a = st.get("args") or {}
        if a.get("orient") == "LOCAL" or isinstance(st.get("select"), dict) and step["args"]["kind"] == "cube":
            return True
        s = a.get("settings") or {}
        if a.get("type") == "MIRROR" and not any("mirror_object" in ((t.get("args") or {}).get("settings") or {})
                                                 for t in sts if (t.get("args") or {}).get("name") == a.get("name")):
            return True
        if s.get("use_relative_offset") is not False and any(k.endswith("offset_displace") or k == "count" for k in s) and not any(
                ((t.get("args") or {}).get("settings") or {}).get("use_relative_offset") is False for t in sts
                if (t.get("args") or {}).get("name") == a.get("name")):
            return True
    return False


def _closed(faces):
    """Is it a solid by now? Nothing is drawn on a part that is only an outline yet: it is pulled up first."""
    sides = {}
    for f in faces:
        for a, b in zip(f, [*f[1:], f[0]]):
            sides[min(a, b), max(a, b)] = sides.get((min(a, b), max(a, b)), 0) + 1
    return all(n > 1 for n in sides.values())


def measure(lesson, compiled):
    """lesson["places"]: object id -> its shape, and the spots where it can be drawn. A spot names the part and the step
    that make its face, the step that takes the face away, and for each side one can look from, the parts in the way."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    frames = {st["id"]: st["frames"][-1] for st in compiled["steps"] if st.get("frames")}
    own = {}
    for st in lesson["steps"]:
        own.setdefault(st["object"], []).append(st)
    watched = {v["part"] for st in lesson["steps"] for k, v in ((st.get("args") or {}).get("settings") or {}).items()
               if isinstance(v, dict) and v.get("part") and k != "object"}       # a mirror's middle: its axes are the mirror's
    states, box = {}, None
    for ob, sts in own.items():
        n = _opening(sts)
        for st in sts[max(0, n - 1):]:
            f = frames.get(st["id"])
            if not f or not f.get("faces"):
                continue
            vs = [Vector(v) for v in f["vertices"]]
            states.setdefault(ob, []).append((st["id"], BVHTree.FromPolygons(vs, f["faces"]), _closed(f["faces"])))
        if any(s[2] for s in states.get(ob, ())):
            states[ob] = [s for s in states[ob] if s[2]]
        states[ob] = [s[:2] for s in states.get(ob, ())]
        if not states[ob]:
            del states[ob]
        f = frames.get(sts[-1]["id"])
        for v in (f or {}).get("vertices") or []:
            box = [[min(p, q) for p, q in zip(box[0], v)], [max(p, q) for p, q in zip(box[1], v)]] if box else [list(v), list(v)]
    far = math.dist(*box) * 2
    places, cuts = {}, {v["part"] for st in lesson["steps"] for v in [((st.get("args") or {}).get("settings") or {}).get("object")] if v}
    for ob, sts in own.items():
        n = _opening(sts)
        kind = sts[0]["args"].get("kind") if n else None
        f = frames.get(sts[n - 1]["id"]) if n else None
        shape = _shape(kind, f["vertices"]) if f and kind in ("cube", "cylinder") else None
        if not shape or max(shape["size"]) > SPAN * min(shape["size"]):
            continue
        fixed = ob in watched or _fixed(sts[n:], sts[0], ob)
        spots, axes = [], shape["axes"]
        for k, sign in ((k, s) for k in ((2,) if kind == "cylinder" else (0, 1, 2)) for s in (1, -1)):
            normal = [sign * v for v in axes[k]]
            tool = tool_axes(normal)
            if normal[2] < DOWN:
                continue
            match = [next((j for j in range(3) if abs(dot(t, axes[j])) > .9995), None) for t in tool]
            if kind == "cube" and None in match or fixed and not _same(tool, axes) or \
                    kind == "cylinder" and sign < 0 and any(isinstance(st.get("select"), dict) for st in sts[n:]):
                continue
            size = [shape["size"][j] for j in match] if kind == "cube" else shape["size"]
            base = add(shape["mid"], normal, -size[2] / 2)
            nv = Vector(normal)
            at = lambda x, y, z=0.: Vector(add(add(add(base, tool[0], x * size[0] / 2), tool[1], y * size[1] / 2), normal, z))
            corners = [(EDGE * x, EDGE * y) for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
            grid = [(0, 0)] + ([(.9 * math.cos(i * math.pi / 4), .9 * math.sin(i * math.pi / 4)) for i in range(8)] if kind == "cylinder"
                               else [(.9 * x, .9 * y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y])
            tol = max(1e-3 * far, .01 * max(size))
            looks = []
            for i in range(SIDES):
                a = 2 * math.pi * i / SIDES
                look = add(add([SLANT[0] * v for v in normal], tool[0], SLANT[1] * math.cos(a)), tool[1], SLANT[1] * math.sin(a))
                if look[2] >= LOW:
                    looks.append(look)

            def seen(d, ok, host, face):
                """For each side: the parts in front of the corner that is easiest to point at."""
                out = []
                for look in looks:
                    ways, side = [], unit(cross(look, normal))
                    sway = [Vector(add(add(look, side, SWAY * a), cross(side, look), SWAY * b)) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
                    for x, y in ok:
                        p = at(x, y, d) + nv * tol * .5
                        ways.append(sorted({o for o, ts in states.items() if o != ob for t in ((face,) if o == host else (ts[0][1], ts[-1][1]))
                                            if any(t.ray_cast(p, v, far)[0] is not None for v in sway)}))
                    ways = [w for w in ways if host not in w]
                    if ways:
                        out.append([min(ways, key=len), [round(v, 3) for v in look]])
                return out

            def through(d):
                """The parts that the shape sticks through while it stands in front of its place."""
                return sorted({o for o, ts in states.items() if o != ob for x, y in grid
                               if ts[-1][1].ray_cast(at(x, y, d) + nv * tol, nv, size[2])[0] is not None}) if d > tol else []

            if normal[2] > .9999 and abs(base[2]) <= tol:
                spots.append({"far": 0., "axes": tool, "size": size, "base": base, "seen": seen(0., corners, None, None)})
            for host, ts in states.items():
                if host == ob:
                    continue
                run = None
                for sid, tree in ts + [(None, None)]:
                    d, ok = None, []
                    if tree:
                        hits = []
                        for x, y in grid:
                            q, m, _, _ = tree.ray_cast(at(x, y, far), -nv, 2 * far)
                            if q is not None and m.dot(nv) > .999:
                                hits.append((q - at(x, y)).dot(nv))
                        if hits:
                            d = max(hits, key=lambda h: (sum(abs(h - g) <= tol for g in hits), h))
                            if sum(abs(d - g) <= tol for g in hits) < .6 * len(grid) or d < -tol:
                                d = None
                        if d is not None:
                            for x, y in corners:
                                q, m, _, _ = tree.ray_cast(at(x, y, far), -nv, 2 * far)
                                if q is not None and m.dot(nv) > .999 and abs((q - at(x, y)).dot(nv) - d) <= tol:
                                    ok.append((x, y))
                    if run and (d is None or not ok or abs(d - run["far"]) > tol):
                        spots.append(dict(run, until=sid))
                        run = None
                    if d is not None and ok and not run:
                        d = 0. if abs(d) <= tol else d
                        run = {"far": round(d, 5), "axes": tool, "size": size, "base": base, "on": host, "from": sid,
                               "seen": seen(d, ok, host, tree), "through": through(d)}
        for s in spots:
            s["base"] = [round(v, 5) for v in s["base"]]
            s["size"] = [round(v, 5) for v in s["size"]]
            s["axes"] = [[round(v, 6) for v in a] for a in s["axes"]]
        places[ob] = {"kind": kind, "axes": [[round(v, 6) for v in a] for a in axes], "size": [round(v, 5) for v in shape["size"]],
                      "mid": [round(v, 5) for v in shape["mid"]], "spots": [s for s in spots if s["seen"]],
                      **({"sides": shape["sides"]} if "sides" in shape else {})}
    return {"box": [[round(v, 5) for v in b] for b in box], "parts": places, "cuts": sorted(cuts)}


def _opening(sts):
    """How many steps bring the part to its size and place, or 0."""
    if sts[0]["operator"] != "object.primitive_add":
        return 0
    n = 1
    while n < len(sts) and sts[n]["operator"] in OPENING[1:]:
        n += 1
    return n


# ------------------------------------------------------------- plain Python
def after(graph, start):
    """Every step that must be done before `start`."""
    out, todo = set(), [start]
    while todo:
        for j in graph[todo.pop()]:
            if j not in out:
                out.add(j)
                todo.append(j)
    return out


def _usable(s, ob, i, steps, graph, index, built, done, group):
    """Can this part be drawn on this spot when it is made at step i? The sides it is seen from, and whether the face
    must be made first, or None."""
    late, more = False, set()
    if s.get("on"):
        j, k = index[s["from"]], index.get(s.get("until"))
        if j in done and (k in done if k is not None else False):
            return None                     # that face is gone by now
        late = j not in done
        if late and (group is None or group(steps[j]["part"]) != group(steps[i]["part"])):
            return None
        if i in after(graph, j) or j == i or k is not None and k in after(graph, i):
            return None
        more = {s["on"]}
    near = built | more
    if near & set(s.get("through") or ()):
        return None                         # it would stick through another part while it is drawn
    free = [look for parts, look in s["seen"] if not near & set(parts)]
    return (free, late) if len(free) >= min(SIDES_LEAST, len(s["seen"])) else None


def _pick(ob, i, steps, info, graph, index, built, done, group, whole, cuts):
    """The best spot by rule: on a face, or a short way in front of it. Not on a part that only cuts a hole when there is
    another, and not from the far side of the model. whole: the model's size."""
    best = None
    for s in info["spots"]:
        ok, way = _usable(s, ob, i, steps, graph, index, built, done, group), s["far"] / whole
        if not ok or way > FAR:
            continue
        rank = (s["far"] > 0, way + .1 * ok[1] + .3 * (s.get("on") in cuts) - .05 * (s["axes"][2][2] > .5), -len(ok[0]))
        if best is None or rank < best[0]:
            best = (rank, s, ok[0])
    return best and best[1:]


def place(steps, places, before, group=None, ways=None):
    """The steps with every part drawn near its place. `before`: recording_to_lesson._before. `group`: part name -> its
    chapter; only then may a part wait for the face of a part that comes later in the same chapter (a step's "on").
    ways: part name -> the AI's choice, the number of a spot or "beside" (user decision 2026-12-26). What cannot be done
    is refused, and the rule decides."""
    graph = before(steps)
    index = {st["id"]: i for i, st in enumerate(steps)}
    own, built, done, out = {}, set(), set(), {}
    for i, st in enumerate(steps):
        own.setdefault(st["object"], []).append(i)
    lo, hi = places["box"]
    for i, st in enumerate(steps):
        ob = st["object"]
        info = places["parts"].get(ob)
        if own[ob][0] == i and info:
            mine = [steps[j] for j in own[ob]]
            n = _opening(mine)
            want, whole, found, asked = (ways or {}).get(st["part"]), math.dist(lo, hi), None, False
            if want == "beside":
                asked = True
            elif isinstance(want, int) and 0 <= want < len(info["spots"]) and info["spots"][want]["far"] <= FAR_ASKED * whole:
                ok = _usable(info["spots"][want], ob, i, steps, graph, index, built, done, group)
                asked, found = bool(ok), ok and (info["spots"][want], ok[0])
            if not asked:
                found = _pick(ob, i, steps, info, graph, index, built, done, group, whole, places["cuts"])
            if found:
                spot, looks = found
                if spot.get("on"):
                    graph[i].append(index[spot["from"]])
                    if spot.get("until"):
                        graph[index[spot["until"]]].append(i)
            else:
                spot, looks = _beside(info, lo, hi, built), None
            out.update(_rewrite(mine[:n], info, spot, looks))
            for later in mine[n:]:
                v = ((later.get("args") or {}).get("settings") or {}).get("constant_offset_displace")
                if v:           # an Array counts along the part's own axes
                    world = add(add([v[0] * x for x in info["axes"][0]], info["axes"][1], v[1]), info["axes"][2], v[2])
                    out[later["id"]] = dict(later, args=dict(later["args"], settings=dict(
                        later["args"]["settings"], constant_offset_displace=[round(dot(world, a), 6) + 0. for a in spot["axes"]])))
        built.add(ob)
        done.add(i)
    kept = [s for s in (out.get(st["id"], st) for st in steps) if s]
    left = {}
    for ids in own.values():        # a face made by a step that is folded away is there after the one before it
        last = None
        for st in (steps[j] for j in ids):
            last = st["id"] if out.get(st["id"], st) else last
            left[st["id"]] = last
    return [dict(s, on=left[s["on"]]) if s.get("on") in left else s for s in kept]


def _beside(info, lo, hi, built):
    """A spot on the floor next to the model, level with where the part goes, so that it needs few moves."""
    x, y, z = info["size"]
    mid, half = info["mid"], max(x, y) / 2
    if not built:
        at, out = [mid[0], mid[1]], None
    else:
        gap = half + max(.06 * math.dist(lo, hi), .5 * half)
        ways = [([mid[0], lo[1] - gap], 1., -90), ([hi[0] + gap, mid[1]], 1., 0), ([lo[0] - gap, mid[1]], 1.3, 180), ([mid[0], hi[1] + gap], 1.6, 90)]
        at, _, out = min(ways, key=lambda w: math.dist(w[0], mid[:2]) * w[1])       # the side one looks at first
    return {"beside": True, "out": out, "axes": info["axes"], "size": [x, y, z], "base": [round(at[0], 5), round(at[1], 5), 0.], "far": 0.}


def _rewrite(opening, info, spot, looks):
    """step id -> the step that takes its place, or None when it is not needed any more."""
    first, out = opening[0], {st["id"]: None for st in opening}
    beside, (x, y, z) = spot.get("beside"), spot["size"]
    axes = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]] if beside else spot["axes"]
    at = [round(v, 5) + 0. for v in add(add(spot["base"], axes[2], spot["far"]), axes[2], z / 2)]
    keep = {k: v for k, v in first.items() if k not in ("how", "do")}
    name = "Cube" if info["kind"] == "cube" else "Cylinder"
    way = "beside" if beside else "push" if spot["far"] else "face"
    args = {"kind": info["kind"], "params": {"x": x, "y": y, "z": z} if info["kind"] == "cube" else
            {"vertices": info["sides"], "radius": round(x / 2, 5), "depth": z}, "location": at, "rotation": euler(axes), "place": way}
    if beside and spot.get("out") is not None:        # looked at from outside, or the model stands in front of it
        looks = [tuple(SLANT[1] * f(math.radians(spot["out"] + d)) for f in (math.cos, math.sin)) + (SLANT[0],) for d in range(-45, 46, 15)]
    if looks:
        home = unit([.52, -.72, .46])           # the lesson's opening view: stay near it
        args["eye"] = max(looks, key=lambda v: dot(v, home))
    out[first["id"]] = dict(keep, operator="object.primitive_draw", args=args, title="Draw the " + first["part"], tool="Add " + name,
                            **({"on": spot["from"]} if spot.get("from") else {}), **({"off": spot["until"]} if spot.get("until") else {}))
    if beside:
        for st in opening:
            if st["operator"] == "object.transform" and st["args"]["transform"] == "rotate":
                out[st["id"]] = st
    if way != "face":
        to = info["mid"]
        move = [p - q for p, q in zip(to, at)]
        big = max(abs(v) for v in move)
        move = [round(v, 5) + 0. if abs(v) > 1e-4 * big else 0. for v in move]
        parts = [i for i in (2, 0, 1) if move[i]]           # up first, then in
        old = next((st for st in reversed(opening) if st["operator"] == "object.transform" and st["args"]["transform"] == "translate"),
                   opening[-1])
        if parts:
            one = [[v if i == k else 0. for i, v in enumerate(move)] for k in parts]
            a = {"transform": "translate", "value": move, "orient_axis": "Z", "location": [0., 0., 0.]}
            if len(one) > 1:
                a["moves"] = [{"transform": "translate", "value": v, "orient_axis": "Z"} for v in one]
            old = {k: v for k, v in old.items() if k not in ("how", "do")}
            if old["id"] == first["id"]:
                old = dict(old, id=old["id"] + ":move", **({"rec": "%s:move" % old["rec"]} if "rec" in old else {}))      # its own texts
            out[old["id"]] = dict(old, operator="object.transform", args=a, tool="Move", title=("Push the %s in (G)" if way == "push" else
                                                                                               "Move the %s in (G)") % first["part"])
    return out
