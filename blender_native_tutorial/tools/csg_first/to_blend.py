"""The steps of csgfirst.py, done in Blender with its own tools and written down as the exCAMple Recorder writes them.
The .blend goes the way of every recorded model: Studio upload, or f3d_replay/recording_to_lesson.py.
  blender -b --factory-startup --python to_blend.py -- all.kinds model.blend
A part that stands in several places is made once and copied (Shift+D); a part without shapes is only shown.
A cube, cylinder or cone is Add, Scale, Rotate, Move. Any other outline is drawn corner by corner from one point (E), bends too, filled (F)
and pulled up (E). Something round with steps in it is half an outline, drawn beside its axis and turned round by Screw. A shape that cuts is a Boolean modifier on what it goes through."""
import hashlib, itertools, json, math, sys
import bmesh, bpy
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

STEPS = []
EYE = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
MODIFIER_SKIP = {"rna_type", "name"}
ROUND = 48          # sides of something Screw turned round
LARGE = 10          # a part this many times the size of Blender's own new shape is added at its size: nobody sees a dot of 2 mm and pulls it out to a table
FLAT = .01             # how far an arc bends out, as a share of its outline, to be drawn as an arc
BEND = .015          # a drawn bend stays this close to the round one, as a share of its outline: a few clicks are enough
NUDGE = math.radians(2)      # a copy is not turned by less: the learner would not see why
SEEN = .002         # nor when its ends move by less than this share of the whole model
MANY = 20000        # points of a part that is looked at for its symmetry
SHOWN = (.25, .55, .95, 1)     # a part that is only shown


def shape(obj):
    """What the recorder keeps of a part after a step (excample_recorder._snapshot)."""
    bpy.context.view_layer.update()
    m = obj.data; m.calc_loop_triangles(); w = obj.matrix_world
    flat = [round(c, 5) for v in m.vertices for c in w @ v.co]; tris = [list(t.vertices) for t in m.loop_triangles]
    return {"v": flat, "t": [i for t in tris for i in t], "s": list(range(len(tris))), "e": [i for e in m.edges for i in e.vertices],
            "hash": hashlib.md5(json.dumps([flat, tris]).encode()).hexdigest()}


def selected(obj):
    m = obj.data; w = obj.matrix_world; P = [w @ v.co for v in m.vertices]
    lo, hi = ([round(f(p[i] for p in P), 5) for i in range(3)] for f in (min, max))
    return {"verts": len(m.vertices), "edges": len(m.edges), "faces": len(m.polygons), "normal": None, "all": True, "all_faces": True,
            "center": [round(sum(p[i] for p in P) / len(P), 5) for i in range(3)], "bounds": [lo, hi], "box": [lo, hi]}


def note(op, label, obj, props, before=None, **more):
    STEPS.append({"op": op, "label": label, "props": props, "macros": more.pop("macros", []), "object": obj.name, "mode": "OBJECT", "before": before,
                  "select_mode": [] if before else None, "before_indices": None, "before_hash": None, "reselected": False, "after": shape(obj), **more})


def add(kind, name, params):
    getattr(bpy.ops.mesh, "primitive_%s_add" % kind)(**params)
    obj = bpy.context.active_object; obj.name = name
    note("mesh.primitive_%s_add" % kind, "Add " + kind.title(), obj, {**params, "scale": [1.0, 1.0, 1.0]})
    return obj


def do(obj, op, label, matrix, props):
    b = selected(obj); obj.matrix_world = matrix @ obj.matrix_world
    note(op, label, obj, {**props, "orient_matrix": EYE}, b)


def edit(obj, op, label, props, pick=None, macros=(), **run):
    """one Edit Mode action on `pick` ("all", or the middles of the edges to pick; None: what the last action left picked)"""
    if isinstance(pick, list): bpy.ops.mesh.select_mode(type="EDGE")
    bm = bmesh.from_edit_mesh(obj.data)
    if pick == "all":
        for v in bm.verts: v.select = True
        bm.select_flush(True)
    elif pick:
        for seq in (bm.faces, bm.edges, bm.verts):
            for e in seq: e.select_set(False)
        for e in bm.edges:
            if any(((e.verts[0].co + e.verts[1].co) / 2 - q).length < 1e-3 for q in pick): e.select_set(True)
        if sum(e.select for e in bm.edges) != len(pick): raise SystemExit("An edge to round was not found.")
    bmesh.update_edit_mesh(obj.data)
    on = [[e.index for e in seq if e.select] for seq in (bm.verts, bm.edges, bm.faces)]
    P = [obj.matrix_world @ v.co for v in bm.verts if v.select]; f = [f for f in bm.faces if f.select]
    before = {"verts": len(on[0]), "edges": len(on[1]), "faces": len(on[2]), "normal": [round(c, 5) for c in f[0].normal] if len(f) == 1 else None,
              "all": len(P) == len(bm.verts), "all_faces": len(f) == len(bm.faces), "center": [round(sum(p[i] for p in P) / len(P), 5) for i in range(3)]}
    module, name = op.split("."); getattr(getattr(bpy.ops, module), name)(**(run or props)); obj.update_from_editmode()
    STEPS.append({"op": op, "label": label, "props": props, "macros": list(macros), "object": obj.name, "mode": "EDIT", "before": before, "select_mode": ["EDGE" if isinstance(pick, list) else "VERT"],
                  "before_indices": dict(zip(("verts", "edges", "faces"), on)), "before_hash": None, "reselected": bool(pick), "after": shape(obj)})


def pull(obj, by):
    by = [round(c, 4) + 0.0 for c in by]
    edit(obj, "mesh.extrude_region_move", "Extrude Region and Move", {}, None, [{"op": "mesh.extrude_region", "props": {}}, {"op": "transform.translate", "props": {"value": by}}], TRANSFORM_OT_translate={"value": by})


def fewer(way, size, kept):
    """the outline without corners a hand cannot tell apart: the ones that hardly stand out of a straight line, and one for two that are
    very close. The corners at an arc and the ones in `kept` (they are rounded afterwards) stay."""
    fixed = lambda k: way[k - 1][2] or way[k][2] or any((way[k][0] - q).length < 1e-6 for q in kept)
    start = next((k for k in range(len(way)) if fixed(k)), 0)
    way = way[start:] + way[:start]; stay = [k for k in range(len(way)) if k == 0 or fixed(k)]
    if len(stay) == 1: stay.append(max(range(len(way)), key=lambda k: (way[k][0] - way[0][0]).length))
    def thin(P):
        """a line of points -> the ones that count (Douglas and Peucker)"""
        a, b = P[0], P[-1]; d = b - a
        off = [((p - a) - d * max(0, min(1, (p - a).dot(d) / d.length_squared))).length for p in P]; k = max(range(len(P)), key=off.__getitem__)
        return [a, b] if off[k] < FLAT * size else thin(P[:k + 1])[:-1] + thin(P[k:])
    out = []
    for k, n in zip(stay, stay[1:] + [len(way)]):
        if n == k + 1: out.append(way[k]); continue
        P = thin([s[0] for s in way[k:n]] + [way[n - 1][1]]); k = 1
        while k < len(P) - 2:
            if (P[k + 1] - P[k]).length < 3 * FLAT * size: P[k:k + 2] = [(P[k] + P[k + 1]) / 2]
            else: k += 1
        out += [(a, b, None) for a, b in zip(P, P[1:])]
    return out if len(out) > 2 or any(s[2] for s in out) else way


def corners(p):
    """([ways round], [(corner, how far from it the round begins)]). A way is [(corner, next corner, None or the arc between them)]. A round corner between two
    straight sides is drawn sharp and rounded afterwards, as people do. Best way first: from a sharp corner, last side straight."""
    a = Vector(p["start"]); way = []
    for s in p["path"]:
        b = Vector(s["to"]); way.append((a, b, (Vector(s["center"]), Vector(s["axis"]), s["angle"]) if "angle" in s else None)); a = b
    up = Vector(p["vec"]).normalized(); n = Vector((0, 0, 0))
    for a, b, c in way:
        m = [a] + ([c[0] + Matrix.Rotation(c[2] * k / 8, 3, c[1]) @ (a - c[0]) for k in range(1, 8)] if c else []) + [b]
        for u, v in zip(m, m[1:]): n += (u - way[0][0]).cross(v - way[0][0])
    if n.dot(up) > 0: way = [(b, a, c and (c[0], -c[1], c[2])) for a, b, c in reversed(way)]
    soft = []; k = 0
    while k < len(way):
        (a, b, c), (p0, p1, x), (q0, q1, y) = way[k], way[k - 1], way[(k + 1) % len(way)]
        if c and not x and not y and c[2] < 3.2 and len(way) > 2:
            d, e = (p1 - p0).normalized(), (q1 - q0).normalized(); r = (a - c[0]).length; half = c[2] > 3.1
            if (c[1].cross(a - c[0]).normalized() - d).length < 1e-3 and (c[1].cross(b - c[0]).normalized() - e).length < 1e-3 and (half or c[2] < 2.8):
                sharp = [a + d * r, b - e * r] if half else [a + d * r * math.tan(c[2] / 2)]; deep = (sharp[0] - a).length * (.999 if half else 1)
                soft += [(q, deep) for q in sharp]; n = len(way)
                way[k - 1] = (p0, sharp[0], None); way[(k + 1) % n] = (sharp[-1], q1, None); way[k:k + 1] = [(*sharp, None)] if half else []
                continue
        k += 1
    size = max((b - way[0][0]).length for _, b, _ in way)          # an arc so flat that one hardly sees it is a straight side
    way = [(a, b, c if c and (a - c[0]).length * (1 - math.cos(min(c[2], math.pi) / 2)) > FLAT * size else None) for a, b, c in way]
    way = fewer(way, size, [q for q, _ in soft])
    back = [(b, a, c and (c[0], -c[1], c[2])) for a, b, c in reversed(way)]
    ways = [w[k:] + w[:k] for w in (way, back) for k in range(len(w))]
    return sorted(ways, key=lambda w: 2 * bool(w[-1][2]) + bool(w[0][2])), soft


def along(side, way):
    """the points a side is drawn to, one after the other. A bend is drawn like the rest, from point to point: no numbers to type (user
    decision 2027-01-01). As many as it takes to look round: a small bend two, a large half circle six or seven"""
    a, b, arc = side
    if not arc: return [b]
    middle, axis, angle = arc; size = max((q - way[0][0]).length for _, q, _ in way); radius = (a - middle).length
    n = max(2, math.ceil(angle / (2 * math.acos(max(0, 1 - BEND * size / radius)))))
    return [middle + Matrix.Rotation(angle * k / n, 3, axis) @ (a - middle) for k in range(1, n)] + [b]


def outward(obj):
    """Which side F looks to is up to Blender, and changes if a learner leaves Edit Mode on the way. Inside out, a shape cuts nothing"""
    edit(obj, "mesh.normals_make_consistent", "Recalculate Outside", {"inside": False}, "all")


def draw(p, name, turn):
    """one point, a side at a time (E), Fill (F), pull it up (E), turn every face outward (Shift+N)
    unless that is done later for the whole part, round the edges (Bevel)"""
    done = len(STEPS); ways, soft = corners(p); home = ways[0][0][0]
    for way in sorted(ways, key=lambda w: (w[0][0] - home).length > 1e-6):              # stay at the first corner if possible
        obj = trace(p, name, way, soft, turn)
        if obj: return obj
        del STEPS[done:]
    raise SystemExit("A drawn outline did not become a solid.")


def trace(p, name, way, soft, turn):
    obj = add("plane", name, {}); at = way[0][0]
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT")
    edit(obj, "mesh.merge", "Merge at Center", {"type": "CENTER"}, "all")
    if at.length > 1e-4: v = [round(c, 4) + 0.0 for c in at]; edit(obj, "transform.translate", "Move", {"value": v})
    points = [at] + [q for side in way for q in along(side, way)][:-1]          # F draws the last side by itself
    for a, b in zip(points, points[1:]): pull(obj, b - a)
    edit(obj, "mesh.edge_face_add", "New Edge/Face from Vertices", {}, "all")
    pull(obj, p["vec"])
    if turn: outward(obj)
    for r in sorted({round(s[1], 4) for s in soft}, reverse=True):
        edit(obj, "mesh.bevel", "Bevel", {"offset": r, "segments": 8}, [s[0] + Vector(p["vec"]) / 2 for s in soft if round(s[1], 4) == r])
    bm = bmesh.from_edit_mesh(obj.data); size = bm.calc_volume(signed=True); bpy.ops.object.mode_set(mode="OBJECT")
    if (size > 0 or not turn) and not is_open(obj): return obj
    bpy.data.objects.remove(obj)


def upright(p):
    """a half outline as it is drawn: [(distance from the axis, height)] from its lowest point up, that point, its axis (never pointing
    back), and whether that is one of the world's axes"""
    a = Vector(p["axis"]).normalized(); k = max(range(3), key=lambda i: abs(a[i])); g = -1 if a[k] < 0 else 1
    P = [(q[0], g * q[1]) for q in [p["start"]] + [s["to"] for s in p["path"]]]; low = min(h for _, h in P)
    return [(r, h - low) for r, h in P][:None if p["open"] else -1], Vector(p["center"]) + a * g * low, a * g, "XYZ"[k] if abs(a[k]) > 1 - 1e-9 else None


def lathe(p, name):
    """half an outline from the axis back to the axis (closed when it stays beside it), and Screw turns it all the way round. It is drawn
    right where it belongs, along the axis it is turned round; only for a slanted axis it is drawn upright and then turned. Drawn the
    wrong way round, the part would be inside out"""
    P, at, axis, along = upright(p); done = len(STEPS); first = min(range(len(P)), key=lambda i: (round(P[i][1], 5), P[i][0]))
    up = Vector([float(k == (along or "Z")) for k in "XYZ"]); out = Vector((1, 0, 0) if up.z else (0, 0, 1))
    P = P if p["open"] else P[first:] + P[:first]
    for way in sorted((P, P[::-1] if p["open"] else P[:1] + P[:0:-1]), key=lambda w: w[0][1] > 1e-6):
        obj = add("plane", name, {}); W = [out * r + up * h for r, h in way]; here = [round(c, 4) + 0.0 for c in at]
        if along and max(map(abs, here)) > 1e-4: do(obj, "transform.translate", "Move", Matrix.Translation(here), {"value": here})
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT")
        edit(obj, "mesh.merge", "Merge at Center", {"type": "CENTER"}, "all")
        if W[0].length > 1e-4: v = [round(c, 4) + 0.0 for c in W[0]]; edit(obj, "transform.translate", "Move", {"value": v})
        for a, b in zip(W, W[1:]): pull(obj, b - a)
        if not p["open"]: edit(obj, "mesh.edge_face_add", "New Edge/Face from Vertices", {}, "all")
        bpy.ops.object.mode_set(mode="OBJECT")
        if not along: place(obj, dict(shape="turned", axis=axis, center=at))
        modify(obj, "Screw", "SCREW", steps=ROUND, axis=along or "Z", **({"use_merge_vertices": True} if p["open"] else {}))
        bm = bmesh.new(); bm.from_object(obj, bpy.context.evaluated_depsgraph_get())
        if all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True) > 0: return obj
        bpy.data.objects.remove(obj); del STEPS[done:]
    raise SystemExit("A half outline did not become a solid.")


def is_open(obj):
    bm = bmesh.new(); bm.from_mesh(obj.data); return not all(e.is_manifold for e in bm.edges)


def turns(p):
    """[(axis, angle)] about the world's axes, for a shape that was added upright"""
    if p["shape"] == "cube":
        return least(Matrix(p["axes"]).transposed())
    a = Vector(p["axis"]).normalized(); round_ = p["shape"] == "cylinder"      # a cylinder has no front end
    if round_ and a[max(range(3), key=lambda i: abs(a[i]))] < 0: a = -a
    if abs(a.x) < 1e-6: out = [("X", math.atan2(-a.y, a.z))]
    else:
        tilt, round_z = math.acos(max(-1, min(1, a.z))), math.atan2(a.y, a.x)
        if abs(round_z) > math.pi / 2 + 1e-6: tilt, round_z = -tilt, round_z - math.copysign(math.pi, round_z)      # leaning the other way, and not turned over
        out = [("Y", tilt), ("Z", round_z)]
    if round_ and out[0][0] == "X" and abs(abs(out[0][1]) - math.pi / 2) < 1e-6: out = [("X", math.pi / 2)]
    return [(k, v) for k, v in out if abs(v) > 1e-5]


def make(p, name, turn=True):
    obj = shape_of(p, name, turn)
    if "grid" in p:             # one is made, copied in a row, and the row is copied
        for n, v, word_ in zip(p["grid"]["n"], p["grid"]["step"], ("Row", "Rows")):
            by = obj.matrix_world.to_3x3().inverted() @ Vector(v)
            modify(obj, word_, "ARRAY", count=n, use_relative_offset=False, use_constant_offset=True, constant_offset_displace=[round(c, 4) + 0.0 for c in by])
    if "ring" in p:             # one is made, and copied round the axis
        g = p["ring"]; n = g["n"]; bpy.context.view_layer.objects.active = obj; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT")
        edit(obj, "mesh.spin", "Spin", {"angle": round(2 * math.pi * (n - 1) / n, 6), "axis": [round(v, 6) + 0.0 for v in g["axis"]], "center": [round(v, 4) + 0.0 for v in g["center"]], "steps": n - 1, "dupli": True}, "all")
        bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def begin(p):
    """(what Add ▸ Mesh is told, how it is scaled then)"""
    size = [s / 2 for s in p["size"]] if p["shape"] == "cube" else [p["radius"], p["radius"], p["depth"] / 2]
    big = round(max(size), 4) if max(size) > LARGE else 1.0
    params = {"cube": {"size": 2 * big}, "cylinder": {"radius": big, "depth": 2 * big}, "cone": {"radius1": big, "depth": 2 * big}}[p["shape"]] if big > 1 else {}
    if p["shape"] == "cone" and p["radius2"] > 0: params = {"radius1": 1.0, **params, "radius2": round(p["radius2"] / p["radius"] * big, 4)}
    return params, [round(s / big, 4 if big == 1 else 6) for s in size]


def straight(p):
    """the same box with its sides called so that the fewest turns bring it into place"""
    if p["shape"] != "cube": return p
    ways = []
    for order in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            axes = [[c * g for c in p["axes"][k]] for k, g in zip(order, signs)]
            if Matrix(axes).determinant() > 0: ways.append(dict(p, axes=axes, size=[p["size"][k] for k in order]))
    return min(ways, key=lambda q: (len(t := turns(q)), round(sum(abs(a) for _, a in t), 3)))


def shape_of(p, name, turn):
    if p["shape"] == "outline": return draw(p, name, turn)
    if p["shape"] == "turned": return lathe(p, name)
    p = straight(p); params, size = begin(p)
    obj = add(p["shape"], name, params)
    do(obj, "transform.resize", "Resize", Matrix.Diagonal((*size, 1)), {"value": size})
    b = selected(obj)
    m = obj.matrix_world.copy(); obj.data.transform(m); obj.matrix_world = Matrix.Identity(4)
    note("object.transform_apply", "Apply Object Transform", obj, {"location": False, "rotation": False}, b)
    return place(obj, p)


def place(obj, p):
    for axis, a in turns(p): do(obj, "transform.rotate", "Rotate", Matrix.Rotation(a, 4, axis), {"value": round(a, 6), "orient_axis": axis})
    c = [round(v, 4) + 0.0 for v in p["center"]]
    if max(map(abs, c)) > 1e-4: do(obj, "transform.translate", "Move", Matrix.Translation(c), {"value": c})
    return obj


def cut(obj, tool):
    modify(obj, tool.name, "BOOLEAN", object=tool, operation="DIFFERENCE", solver="EXACT")


def modify(obj, name, kind, **settings):
    m = obj.modifiers.new(name, kind)
    for k, v in settings.items(): setattr(m, k, v)
    plain = lambda v: round(v, 6) if isinstance(v, float) else sorted(v) if isinstance(v, set) else v.name if hasattr(v, "bl_rna") else [plain(c) for c in v] if hasattr(v, "__len__") and not isinstance(v, str) else v
    keep = {k.identifier: plain(getattr(m, k.identifier)) for k in m.bl_rna.properties
            if k.identifier not in MODIFIER_SKIP and k.type != "COLLECTION" and not k.is_readonly}
    note("object.modifier_add", "Add Modifier", obj, {"type": kind}, modifier={"type": kind, "name": m.name, "settings": keep})


def word(p, op, first):
    """a plain name for a shape: what it looks like, never what it might be for"""
    if "name" in p: return p["name"]
    if "grid" in p: return word({k: v for k, v in p.items() if k != "grid"}, op, False) + "s"
    if "ring" in p and not op: return "Teeth"
    if "ring" in p: return word({k: v for k, v in p.items() if k != "ring"}, op, False) + "s"
    if p["shape"] == "turned":
        P = upright(p)[0]; r, h = max(q[0] for q in P), max(q[1] for q in P)
        return ("Hole" if p["open"] else "Groove") if op else "Body" if first else "Disc" if h < r else "Rod" if h > 4 * r else "Round block"
    if p["shape"] == "outline":
        if op: return "Opening"
        P = [Vector(s["to"]) for s in p["path"]]; wide = max((a - b).length for a in P for b in P)
        return "Body" if first else "Plate" if Vector(p["vec"]).length < .25 * wide else "Block"
    s = sorted(p["size"]) if p["shape"] == "cube" else sorted([2 * p["radius"], p["depth"]])
    if op: return {"cube": "Opening", "cylinder": "Hole", "cone": "Cone hole"}[p["shape"]]
    if p["shape"] == "cube": return "Body" if first else "Plate" if s[0] < .25 * s[1] else "Bar" if s[2] > 3 * s[1] else "Block"
    if p["shape"] == "cone": return "Cone"
    return "Disc" if p["depth"] < p["radius"] else "Rod" if p["depth"] > 4 * p["radius"] else "Round block"


def floor(p):
    if p["shape"] == "outline":         # the first corner is drawn in the middle
        a = corners(p)[0][0][0][0]; return Vector((a.x, a.y, min(Vector(s["to"]).z for s in p["path"]) + min(0, p["vec"][2])))
    if p["shape"] == "turned":
        P, c, a, _ = upright(p); return Vector((c.x, c.y, min(c.z + a.z * h - math.sqrt(max(0, 1 - a.z ** 2)) * r for r, h in P)))
    c = Vector(p["center"])
    if p["shape"] == "cube": low = sum(abs(a[2]) * s / 2 for a, s in zip(p["axes"], p["size"]))
    else: z = min(1, abs(p["axis"][2])); low = z * p["depth"] / 2 + math.sqrt(1 - z * z) * p["radius"]
    return Vector((c.x, c.y, c.z - low))


def shift(p, d):
    move = lambda v: list(Vector(v) - d)
    if "ring" in p: p["ring"]["center"] = move(p["ring"]["center"])
    if p["shape"] == "turned": p["center"] = move(p["center"]); return          # its corners are measured from there
    for q in [p, *p.get("path", ())]:
        for k in ("center", "start", "to"):
            if k in q: q[k] = move(q[k])


def finish(objs, name, flipped):
    """a part that is copied has to be one object: Apply all its modifiers at once (Convert to Mesh), Join its pieces (Ctrl+J), turn
    every face outward. Before a copy is flipped, Apply its
    rotation (Ctrl+A): Blender flips along the part's own axes"""
    view = bpy.context.view_layer; main = objs[0]; others = [o.name for o in objs[1:]]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    view.objects.active = main
    if any(o.modifiers for o in objs):
        b = selected(main); bpy.ops.object.convert(target="MESH"); note("object.convert", "Convert To", main, {"target": "MESH"}, b, others=others)
    if others:
        b = selected(main); bpy.ops.object.join(); note("object.join", "Join", main, {}, b, joined=others)
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT"); outward(main); bpy.ops.object.mode_set(mode="OBJECT")
    if flipped and max(map(abs, main.matrix_world.to_euler())) > 1e-5:
        b = selected(main); view.objects.active = main; bpy.ops.object.select_all(action="DESELECT"); main.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        note("object.transform_apply", "Apply Object Transform", main, {"location": False, "rotation": True, "scale": False}, b)
    return main


def least(r):
    """[(axis, angle)] about the world's axes for a turning, in the order that needs the fewest"""
    every = [[(k, e["XYZ".index(k)]) for k in order if abs(e["XYZ".index(k)]) > 1e-4] for order in ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX") for e in (r.to_euler(order),)]
    return min(every, key=lambda t: (len(t), round(sum(abs(a) for _, a in t), 3)))


def way(r, reach):
    """how a copy gets there: (mirrored along which axis or None, [(axis, angle)]), the shortest one. A turn that nobody would see is left out; reach: half the part, as a share of the whole model"""
    ways = []
    for k in (None,) if r.determinant() > 0 else range(3):
        turning = least(r @ Matrix.Diagonal([-1 if i == k else 1 for i in range(3)]))
        ways.append((k, [t for t in turning if abs(t[1]) > NUDGE and abs(t[1]) * reach > SEEN]))
    return min(ways, key=lambda w: len(w[1]))


def middle(obj):
    return sum((Vector(c) for c in obj.bound_box), Vector()) / 8


def looks_same(obj):
    """the quarter turns, half turns and mirrorings after which the part looks just as before: nobody is asked to turn a plain board over"""
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); c = middle(obj); near = 1e-3 * obj.dimensions.length
    P = [v.co - c for v in mesh.vertices]; out = [Matrix.Identity(3)]
    if len(P) > MANY: return out
    tree = KDTree(len(P))
    for i, p in enumerate(P): tree.insert(p, i)
    tree.balance()
    for order in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            s = Matrix([[signs[i] if j == order[i] else 0 for j in range(3)] for i in range(3)])
            if s != out[0] and all(tree.find(s @ p)[2] < near for p in P): out.append(s)
    return out


def copy(done, m, same, whole):
    """Shift+D on the copy that is nearest in the way it stands, then mirror it (S, axis, -1) and turn it (R) in its new place.
    done: the copies there are, the first one leading; m: how the first is moved to lie there; same: looks_same() of it.
    Two small turns are better than one right over, and any turning is better than mirroring. Only the first one is mirrored: Blender scales along the part's own axes, which a turned copy no longer has straight"""
    first = done[0]; c = middle(first); goal = m @ first.matrix_world; there = goal @ c; ways = []; reach = first.dimensions.length / 2 / whole if whole else 1
    for k, o in enumerate(done):
        for s in same:
            flip, turning = way(goal.to_3x3() @ s @ o.matrix_world.to_3x3().inverted(), reach)
            if flip is None or k == 0: ways.append((round(len(turning) + 10 * (flip is not None) + sum(abs(a) for _, a in turning) / 2, 2), round((o.matrix_world @ c - there).length, 3), k, flip, turning))
    *_, k, flip, turning = min(ways, key=lambda w: w[:2]); obj = done[k]
    size = [-1.0 if i == flip else 1.0 for i in range(3)]; stands = Matrix.Diagonal(size) @ obj.matrix_world.to_3x3()
    for axis, a in turning: stands = Matrix.Rotation(a, 3, axis) @ stands
    new = obj.copy(); new.data = obj.data.copy(); bpy.context.collection.objects.link(new)
    by = [round(v, 4) + 0.0 for v in there - stands @ c - obj.matrix_world.translation]
    new.matrix_world = Matrix.Translation(by) @ obj.matrix_world
    note("object.duplicate_move", "Duplicate Objects", new, {}, selected(obj), source=obj.name,
         macros=[{"op": "object.duplicate", "props": {}}, {"op": "transform.translate", "props": {"value": by}}])
    here = Matrix.Translation(new.matrix_world.translation)
    if flip is not None: do(new, "transform.resize", "Resize", here @ Matrix.Diagonal((*size, 1)) @ here.inverted(), {"value": size})
    for axis, a in turning: do(new, "transform.rotate", "Rotate", here @ Matrix.Rotation(a, 4, axis) @ here.inverted(), {"value": round(a, 6), "orient_axis": axis})
    bpy.context.view_layer.update(); done.append(new)


def copies(first, places, whole):
    """a copy for every place, always the one next to what is there already; whole: the size of the model"""
    bpy.context.view_layer.update(); done = [first]; same = looks_same(first); c = first.matrix_world @ middle(first); left = list(places[1:]); last = c
    while left:
        m = min(left, key=lambda q: round((q @ c - last).length, 3)); left.remove(m); last = m @ c
        copy(done, m, same, whole)
    return done


def build(kind, whole):
    """one part, shape after shape, and its copies; the names of everything made"""
    pieces, name = kind["pieces"], kind["name"]; one = len(kind["at"]) > 1 and sum(not p["op"] for p in pieces) > 1      # they are joined
    words = [word(p["plain"], p["op"], k == 0) for k, p in enumerate(pieces)]; seen = {}; made = []
    for k, (p, w) in enumerate(zip(pieces, words)):
        seen[w] = seen.get(w, 0) + 1
        w = w if words.count(w) == 1 else "%s %d" % (w, seen[w])
        obj = make(p["plain"], w if not name else name if k == 0 else "%s %s" % (name, w.lower()), p["op"] or not one); made.append(obj)
        for i in p["plain"].get("cuts", ()) if p["op"] else (): cut(made[i], obj)
    for p, o in zip(pieces, made):
        if p["op"]: o.display_type = "WIRE"; o.hide_set(True); o.hide_render = True
    places = [Matrix(m) for m in kind["at"]]; names = [o.name for o in made]
    if len(places) > 1:
        done = copies(finish([o for p, o in zip(pieces, made) if not p["op"]], name, any(m.to_3x3().determinant() < 0 for m in places)), places, whole)
    return names + [o.name for o in done[1:]] if len(places) > 1 else names


def show(kind):
    """a part nobody can be taught yet: there from the start, finished, in a colour of its own"""
    look = bpy.data.materials.new("Shown finished"); look.diffuse_color = SHOWN; names = []
    mesh = bpy.data.meshes.new(kind["name"]); mesh.from_pydata(kind["mesh"]["v"], [], kind["mesh"]["f"]); mesh.materials.append(look)
    for k, m in enumerate(kind["at"]):
        obj = bpy.data.objects.new(kind["name"] + (".%03d" % k if k else ""), mesh); obj.matrix_world = Matrix(m)
        bpy.context.collection.objects.link(obj); names.append(obj.name)
    return names


def main():
    src, out = sys.argv[sys.argv.index("--") + 1:][:2]
    kinds = json.load(open(src))
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    first = next(k for k in kinds if "pieces" in k)
    spot = floor(first["pieces"][0]["plain"])            # the first shape stands on the floor in the middle: it is made where it stays
    if len(kinds) > 1: spot.z = min(k["low"] for k in kinds)
    away = Matrix.Translation(-spot)
    for k in kinds:
        for p in k.get("pieces", ()): shift(p["plain"], spot)
        k["at"] = [away @ Matrix(m) @ away.inverted() for m in k["at"]]
        if "mesh" in k: k["mesh"]["v"] = [list(Vector(v) - spot) for v in k["mesh"]["v"]]
    groups = [{"title": k["name"], "why": "No steps for this part yet. It is in place already, in blue.", "parts": show(k)} for k in kinds if "mesh" in k]
    shown = [n for g in groups for n in g["parts"]]
    groups += [{"title": k["name"], "why": "", "parts": build(k, k.get("whole") or 0)} for k in kinds if "pieces" in k]
    u = bpy.context.scene.unit_settings; u.system = "METRIC"; u.length_unit = "METERS"
    data = {"format": "excample.blend-recording.v1", "recording": True, "order": "as made", "start": {}, "steps": STEPS, "mm_per_unit": 1.0, "moved": list(spot), "shown": shown, "groups": groups if len(kinds) > 1 else []}
    bpy.data.texts.new("excample_recording.json").from_string(json.dumps(data, separators=(",\n", ":")))      # one long line takes Blender minutes
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("BLEND", len(bpy.data.objects), "objects", len(STEPS), "actions", len(shown), "shown")


main()
