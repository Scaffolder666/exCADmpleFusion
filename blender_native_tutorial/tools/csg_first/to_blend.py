"""The steps of csgfirst.py, done in Blender with its own tools and written down as the exCAMple Recorder writes them.
The .blend goes the way of every recorded model: Studio upload, or f3d_replay/recording_to_lesson.py.
  blender -b --factory-startup --python to_blend.py -- part.shapes part.blend
A cube, cylinder or cone is Add, Scale, Rotate, Move. Any other outline is drawn corner by corner from one point (E), filled (F)
and pulled up (E). Something round with steps in it is half an outline, drawn beside its axis and turned round by Screw. A shape that cuts is a Boolean modifier on what it goes through."""
import hashlib, json, math, sys
import bmesh, bpy
from mathutils import Matrix, Vector

STEPS = []
EYE = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
MODIFIER_SKIP = {"rna_type", "name"}
ROUND = 48          # sides of a full circle in a drawn outline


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
    STEPS.append({"op": op, "label": label, "props": props, "macros": [], "object": obj.name, "mode": "OBJECT", "before": before,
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
    back = [(b, a, c and (c[0], -c[1], c[2])) for a, b, c in reversed(way)]
    ways = [w[k:] + w[:k] for w in (way, back) for k in range(len(w))]
    return sorted(ways, key=lambda w: 2 * bool(w[-1][2]) + bool(w[0][2])), soft


def draw(p, name):
    """one point, a side at a time (E; an arc is Spin), Fill (F), pull it up (E), round the edges (Bevel)"""
    done = len(STEPS); far = json.loads(json.dumps(p)); shift(far, -Vector(p["vec"])); far["vec"] = [-v for v in p["vec"]]
    for q in (p, far):          # the filled face has to look where it is pulled, and which side it looks to is up to Blender:
        ways, soft = corners(q); home = ways[0][0][0]                                    # if need be, draw it at the other end
        for way in sorted(ways, key=lambda w: (w[0][0] - home).length > 1e-6):          # stay at the first corner if possible
            obj = trace(q, name, way, soft)
            if obj: return obj
            del STEPS[done:]
    raise SystemExit("A drawn outline did not become a solid.")


def trace(p, name, way, soft):
    obj = add("plane", name, {}); at = way[0][0]
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT")
    edit(obj, "mesh.merge", "Merge at Center", {"type": "CENTER"}, "all")
    if at.length > 1e-4: v = [round(c, 4) + 0.0 for c in at]; edit(obj, "transform.translate", "Move", {"value": v})
    for a, b, c in way if way[-1][2] else way[:-1]:         # F draws the last side by itself
        if not c: pull(obj, b - a); continue
        turn = {"angle": round(-c[2], 6), "axis": [round(v, 6) + 0.0 for v in c[1]], "center": [round(v, 4) + 0.0 for v in c[0]], "steps": max(4, math.ceil(c[2] / (2 * math.pi) * ROUND)), "dupli": False}
        edit(obj, "mesh.spin", "Spin", turn)
    if way[-1][2]: edit(obj, "mesh.remove_doubles", "Merge by Distance", {"threshold": round(1e-3 * max((b - a).length for a, b, _ in way), 6)}, "all")
    edit(obj, "mesh.edge_face_add", "New Edge/Face from Vertices", {}, "all")
    pull(obj, p["vec"])
    for r in sorted({round(s[1], 4) for s in soft}, reverse=True):
        edit(obj, "mesh.bevel", "Bevel", {"offset": r, "segments": 8}, [s[0] + Vector(p["vec"]) / 2 for s in soft if round(s[1], 4) == r])
    bm = bmesh.from_edit_mesh(obj.data); size = bm.calc_volume(signed=True); bpy.ops.object.mode_set(mode="OBJECT")
    if size > 0 and not is_open(obj): return obj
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
        x, y, z = (Vector(a) for a in p["axes"]); m = Matrix((x, y, z)).transposed()
        e = m.to_euler("XYZ"); return [("XYZ"[i], a) for i, a in enumerate(e) if abs(a) > 1e-5]
    a = Vector(p["axis"]).normalized(); round_ = p["shape"] == "cylinder"      # a cylinder has no front end
    if round_ and a[max(range(3), key=lambda i: abs(a[i]))] < 0: a = -a
    if abs(a.x) < 1e-6: out = [("X", math.atan2(-a.y, a.z))]
    else: out = [("Y", math.acos(max(-1, min(1, a.z)))), ("Z", math.atan2(a.y, a.x))]
    if round_ and out[0][0] == "X" and abs(abs(out[0][1]) - math.pi / 2) < 1e-6: out = [("X", math.pi / 2)]
    return [(k, v) for k, v in out if abs(v) > 1e-5]


def make(p, name):
    obj = shape_of(p, name)
    if "ring" in p:             # one is made, and copied round the axis
        g = p["ring"]; n = g["n"]; bpy.context.view_layer.objects.active = obj; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="VERT")
        edit(obj, "mesh.spin", "Spin", {"angle": round(2 * math.pi * (n - 1) / n, 6), "axis": [round(v, 6) + 0.0 for v in g["axis"]], "center": [round(v, 4) + 0.0 for v in g["center"]], "steps": n - 1, "dupli": True}, "all")
        bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def shape_of(p, name):
    if p["shape"] == "outline": return draw(p, name)
    if p["shape"] == "turned": return lathe(p, name)
    params = {"cube": {}, "cylinder": {}, "cone": {}}[p["shape"]]
    if p["shape"] == "cone" and p["radius2"] > 0: params = {"radius1": 1.0, "radius2": round(p["radius2"] / p["radius"], 4)}
    obj = add(p["shape"], name, params)
    size = [s / 2 for s in p["size"]] if p["shape"] == "cube" else [p["radius"], p["radius"], p["depth"] / 2]
    size = [round(s, 4) for s in size]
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
    plain = lambda v: round(v, 6) if isinstance(v, float) else sorted(v) if isinstance(v, set) else v.name if hasattr(v, "bl_rna") else v
    keep = {k.identifier: plain(getattr(m, k.identifier)) for k in m.bl_rna.properties
            if k.identifier not in MODIFIER_SKIP and k.type != "COLLECTION" and not k.is_readonly}
    note("object.modifier_add", "Add Modifier", obj, {"type": kind}, modifier={"type": kind, "name": m.name, "settings": keep})


def word(p, op, first):
    """a plain name for a shape: what it looks like, never what it might be for"""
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


def main():
    src, out = sys.argv[sys.argv.index("--") + 1:][:2]
    pieces = json.load(open(src))
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    spot = floor(pieces[0]["plain"])            # the first shape stands on the floor in the middle: it is made where it stays
    body = [p.get("body", 0) for p in pieces]
    words = [word(p["plain"], p["op"], k == 0 or body[k] != body[k - 1]) for k, p in enumerate(pieces)]; seen = {}; made = []
    for p in pieces: shift(p["plain"], spot)
    for p, w in zip(pieces, words):
        seen[w] = seen.get(w, 0) + 1
        obj = make(p["plain"], w if words.count(w) == 1 else "%s %d" % (w, seen[w])); made.append(obj)
        for i in p["plain"].get("cuts", ()) if p["op"] else (): cut(made[i], obj)
    for p, o in zip(pieces, made):
        if p["op"]: o.display_type = "WIRE"; o.hide_set(True); o.hide_render = True
    u = bpy.context.scene.unit_settings; u.system = "METRIC"; u.length_unit = "METERS"
    data = {"format": "excample.blend-recording.v1", "recording": True, "order": "as made", "start": {}, "steps": STEPS, "mm_per_unit": 1.0, "moved": list(spot)}
    bpy.data.texts.new("excample_recording.json").from_string(json.dumps(data))
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("BLEND", len(made), "shapes", len(STEPS), "actions", [o.name for o in made])


main()
