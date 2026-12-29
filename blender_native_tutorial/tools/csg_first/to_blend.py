"""The steps of csgfirst.py, done in Blender with its own tools and written down as the exCAMple Recorder writes them.
The .blend goes the way of every recorded model: Studio upload, or f3d_replay/recording_to_lesson.py.
  blender -b --factory-startup --python to_blend.py -- part.pieces part.blend
Every shape is Add, Scale, Rotate, Move; a shape that cuts is a Boolean modifier on what it goes through."""
import hashlib, json, math, sys
import bpy
from mathutils import Matrix, Vector

STEPS = []
EYE = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
MODIFIER_SKIP = {"rna_type", "name"}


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
    params = {"cube": {}, "cylinder": {}, "cone": {}}[p["shape"]]
    if p["shape"] == "cone" and p["radius2"] > 0: params = {"radius1": 1.0, "radius2": round(p["radius2"] / p["radius"], 4)}
    obj = add(p["shape"], name, params)
    size = [s / 2 for s in p["size"]] if p["shape"] == "cube" else [p["radius"], p["radius"], p["depth"] / 2]
    size = [round(s, 4) for s in size]
    do(obj, "transform.resize", "Resize", Matrix.Diagonal((*size, 1)), {"value": size})
    b = selected(obj)
    m = obj.matrix_world.copy(); obj.data.transform(m); obj.matrix_world = Matrix.Identity(4)
    note("object.transform_apply", "Apply Object Transform", obj, {"location": False, "rotation": False}, b)
    for axis, a in turns(p): do(obj, "transform.rotate", "Rotate", Matrix.Rotation(a, 4, axis), {"value": round(a, 6), "orient_axis": axis})
    c = [round(v, 4) + 0.0 for v in p["center"]]
    if max(map(abs, c)) > 1e-4: do(obj, "transform.translate", "Move", Matrix.Translation(c), {"value": c})
    return obj


def cut(obj, tool):
    m = obj.modifiers.new(tool.name, "BOOLEAN"); m.object = tool; m.operation = "DIFFERENCE"; m.solver = "EXACT"
    plain = lambda v: round(v, 6) if isinstance(v, float) else sorted(v) if isinstance(v, set) else v.name if hasattr(v, "bl_rna") else v
    keep = {k.identifier: plain(getattr(m, k.identifier)) for k in m.bl_rna.properties
            if k.identifier not in MODIFIER_SKIP and k.type != "COLLECTION" and not k.is_readonly}
    note("object.modifier_add", "Add Modifier", obj, {"type": "BOOLEAN"}, modifier={"type": "BOOLEAN", "name": m.name, "settings": keep})


def word(p, op, first):
    """a plain name for a shape: what it looks like, never what it might be for"""
    s = sorted(p["size"]) if p["shape"] == "cube" else sorted([2 * p["radius"], p["depth"]])
    if op: return {"cube": "Opening", "cylinder": "Hole", "cone": "Cone hole"}[p["shape"]]
    if p["shape"] == "cube": return "Body" if first else "Plate" if s[0] < .25 * s[1] else "Bar" if s[2] > 3 * s[1] else "Block"
    if p["shape"] == "cone": return "Cone"
    return "Disc" if p["depth"] < p["radius"] else "Rod" if p["depth"] > 4 * p["radius"] else "Round block"


def floor(p):
    c = Vector(p["center"])
    if p["shape"] == "cube": low = sum(abs(a[2]) * s / 2 for a, s in zip(p["axes"], p["size"]))
    else: z = min(1, abs(p["axis"][2])); low = z * p["depth"] / 2 + math.sqrt(1 - z * z) * p["radius"]
    return Vector((c.x, c.y, c.z - low))


def main():
    src, out = sys.argv[sys.argv.index("--") + 1:][:2]
    pieces = json.load(open(src))
    if not all(p["plain"] for p in pieces): raise SystemExit("This part needs drawn outlines; to_blend.py only makes cubes, cylinders and cones.")
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    spot = floor(pieces[0]["plain"])            # the first shape stands on the floor in the middle: it is made where it stays
    body = [p.get("body", 0) for p in pieces]
    words = [word(p["plain"], p["op"], k == 0 or body[k] != body[k - 1]) for k, p in enumerate(pieces)]; seen = {}; made = []
    for p in pieces: p["plain"]["center"] = list(Vector(p["plain"]["center"]) - spot)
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
