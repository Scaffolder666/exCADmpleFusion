"""Recorded .blend (exCAMple recorder) -> player lesson (excadmple.native-ops.v1).

The recorder keeps every tool the author used, with its settings and the exact
vertices / edges / faces selected before it.  This writes the same tools as a
lesson the Blender player can teach and check, part by part:

  Shift+A in Object Mode      -> object.primitive_add (the author's panel settings)
  G / R / S in Object Mode    -> object.transform (typed value)
  Ctrl+A                      -> object.transform_apply
  edit-mode tools             -> the player's own operations (Extrude along the
                                 face normal, Inset, Spin, Move/Rotate/Scale, ...)
  selection                   -> {'indices', 'mode'} (or all / keep)

A part that uses a tool the player cannot replay yet (curves, Join, copies,
Knife, ...) is given: shown finished, not taught.  Modifiers are taught
(Add Modifier, the fields changed in its panel, Apply) and stay live.

Two passes, so every taught part is proven:
  blender -b --factory-startup --disable-autoexec X.blend --python recording_to_lesson.py -- write X.lesson.json X.expect.json [GIVE,...]
  (compile the lesson with the player's compiler_cli)
  python3 recording_to_lesson.py check X.compiled.json X.expect.json   -> parts whose compiled shape differs
`run` does all of it and gives the parts that differ: python3 recording_to_lesson.py run X.blend OUT_DIR BLENDER [--outline FILE]
--outline (or `assemble X.lesson.json OUTLINE.json OUT`) applies the chapters and sections the author made in the Studio.
"""
import json
import re
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modules          # noqa: E402  (Blender does not look beside the script)
import place_parts      # noqa: E402
import whole_sets       # noqa: E402

FORMAT = "excadmple.native-ops.v1"
RECORDING_TEXT = "excample_recording.json"
KINDS = {"cube", "cylinder", "uv_sphere", "ico_sphere", "cone", "torus", "plane", "circle", "grid"}
NAMES = {"uv_sphere": "UV Sphere", "ico_sphere": "Ico Sphere"}
PARAMS = {"size", "radius", "depth", "vertices", "radius1", "radius2", "segments", "ring_count", "subdivisions",
          "major_radius", "minor_radius", "major_segments", "minor_segments", "x_subdivisions", "y_subdivisions",
          "fill_type", "end_fill_type"}
SKIP = {"object.shade_smooth", "object.shade_flat", "object.shade_auto_smooth", "object.shade_smooth_by_angle",
        "object.modifier_move_to_index", "object.material_slot_add", "view3d.snap_cursor_to_center"}
NO_PROPORTIONAL = ("use_proportional_edit", "use_proportional_connected", "use_proportional_projected")
TOL = 2e-3
TOOLS = {"mesh.extrude_region_move": "Extrude", "mesh.inset": "Inset Faces", "transform.translate": "Move",
         "transform.rotate": "Rotate", "transform.resize": "Scale", "mesh.duplicate_move": "Duplicate",
         "mesh.spin": "Spin"}


class Unsupported(Exception):
    pass



def _a(word):
    """"a" or "an" before a tool or shape name."""
    return "an" if word[:1].lower() in "aeiou" else "a"

def _modifier_keys():
    """The modifier fields a lesson may hold: the player's schema (repo
    layout), or a copy of schema.py next to this file (the replay service)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, "..", "..", "src"), here):
        if path not in sys.path:
            sys.path.insert(0, path)
    try:
        from native_tutorial.tutorial.schema import MODIFIER_SETTINGS, MODIFIER_OBJECTS
    except ImportError:
        from schema import MODIFIER_SETTINGS, MODIFIER_OBJECTS
    return MODIFIER_SETTINGS, MODIFIER_OBJECTS


MODIFIER_SETTINGS, MODIFIER_OBJECTS = _modifier_keys()
from native_tutorial.tutorial.runtime import cutting, plain_steps  # noqa: E402  (found where the schema is)


def _modifier_settings(kind, props, ids):
    """The changed fields the player can teach; another part by its id."""
    if kind not in MODIFIER_SETTINGS:
        raise Unsupported("the %s modifier" % kind)
    out = {}
    for key, value in props.items():
        if key not in MODIFIER_SETTINGS[kind]:
            continue                     # display-only fields (show_in_editmode, ...)
        if key in MODIFIER_OBJECTS:
            if value is None:
                continue
            if value not in ids:
                raise Unsupported("a modifier using %s" % value)
            value = {"part": ids[value]}
        elif isinstance(value, float):
            value = _r(value)
        elif isinstance(value, list):
            value = [x if isinstance(x, bool) else _r(x) for x in value]
        out[key] = value
    return out


def _modifier_step(rec, base, ids, mods):
    """Add Modifier / its panel's fields / Apply; mods: name -> type on this part."""
    op = rec["op"]
    st = {**base, "select": "none", "mode": "OBJECT"}
    if op == "object.subdivision_set":     # Ctrl+1 ... : a Subdivision Surface modifier
        name = "Subdivision"
        if name in mods:
            raise Unsupported("Ctrl+number on a part that has Subdivision")
        mods[name] = "SUBSURF"
        level = int((rec.get("props") or {}).get("level", 1))
        return {**st, "operator": "object.modifier_add", "args": {"type": "SUBSURF", "name": name,
                "settings": {"levels": level}}, "title": "Smooth the part (Subdivision Surface)", "tool": "Subdivision Surface"}
    mod = rec.get("modifier") or {}
    if op == "object.modifier_add":
        if not mod.get("name"):
            raise Unsupported("Add Modifier without the modifier it added")
        mods[mod["name"]] = mod["type"]
        title = mod["type"].replace("SUBSURF", "Subdivision Surface").title()
        add = {**st, "operator": "object.modifier_add",
               "args": {"type": mod["type"], "name": mod["name"], "settings": {}},
               "title": "Add %s %s modifier" % (_a(title), title), "tool": "Add Modifier"}
        turned = mod["type"] == "SCREW"         # half an outline becomes something round
        if turned:
            add.update(title="Turn the outline round (Screw)", do="Turn the outline all the way round its middle line.")
        # fields already changed when the recorder first saw the modifier: taught as a
        # second step, the way a learner fills the panel after adding it
        default = MODIFIER_DEFAULTS.get(mod["type"]) or {}
        changed = {k: v for k, v in (mod.get("settings") or {}).items() if k in default and v != default[k]}
        settings = _modifier_settings(mod["type"], changed, ids) if changed else {}
        if not settings:
            return add
        put = {**st, "id": st["id"] + "s", "operator": "object.modifier_set", "args": {"name": mod["name"], "settings": settings},
               "title": "Set the %s modifier" % mod["name"], "tool": "Modifier"}
        if turned and "steps" in settings:
            axis = settings.pop("axis", None)
            if axis:
                settings = put["args"]["settings"] = {"axis": axis, **settings}
            put.update(title="Turn it round %s (Screw)" % axis if axis else "Make it rounder (Screw)",
                       do=("Blender turns it round Z. This one goes round %s. " % axis if axis else "") + "More steps make it rounder." + (" Merge closes the middle." if settings.get("use_merge_vertices") else ""))
        return [add, put]
    if op == "modifier.settings":
        kind = mods.get(mod.get("name"))
        if kind is None:
            raise Unsupported("settings of a modifier added before recording")
        settings = _modifier_settings(kind, rec.get("props") or {}, ids)
        if not settings:
            return None
        return {**st, "operator": "object.modifier_set", "args": {"name": mod["name"], "settings": settings},
                "title": "Set the %s modifier" % mod["name"], "tool": "Modifier"}
    if op == "object.modifier_apply":
        name = (rec.get("props") or {}).get("modifier") or mod.get("name")
        if name not in mods:
            raise Unsupported("Apply of a modifier added before recording")
        mods.pop(name)
        return {**st, "operator": "object.modifier_apply", "args": {"name": name},
                "title": "Apply the %s modifier" % name, "tool": "Apply Modifier"}
    raise Unsupported(op)


MODIFIER_DEFAULTS = {}     # type -> {field: Blender's default}; filled by write() inside Blender


def _read_modifier_defaults():
    import bpy
    me = bpy.data.meshes.new("_excam_defaults")
    ob = bpy.data.objects.new("_excam_defaults", me)
    try:
        for kind in MODIFIER_SETTINGS:
            m = ob.modifiers.new("d", kind)
            MODIFIER_DEFAULTS[kind] = {k: _plain(getattr(m, k)) for k in MODIFIER_SETTINGS[kind] if hasattr(m, k)}
            ob.modifiers.remove(m)
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)


def _plain(v):
    if hasattr(v, "name") and hasattr(v, "type"):
        return v.name
    if hasattr(v, "__len__") and not isinstance(v, str):
        return [_plain(x) for x in v]
    return round(v, 6) if isinstance(v, float) else v


def _identity(m):
    return m is None or all(abs(m[i][j] - (1.0 if i == j else 0.0)) < 1e-5 for i in range(3) for j in range(3))


def _r(v, n=6):
    if isinstance(v, (int, float)):
        return round(float(v), n) + 0.0
    return [round(float(x), n) + 0.0 for x in v]


def _check_plain(props):
    if any(props.get(k) for k in NO_PROPORTIONAL) or props.get("use_snap"):
        raise Unsupported("proportional editing or snapping")
    if not _identity(props.get("orient_matrix")):
        raise Unsupported("a transform in a local orientation")
    for k in ("center_override",):
        if props.get(k):
            raise Unsupported("a transform pivot")


def _selector(rec, prev_edit):
    """The selection a step starts from: all, the exact elements, or keep."""
    if not rec.get("reselected") and prev_edit:
        return "keep"
    modes = rec.get("select_mode") or []
    if len(modes) != 1 or modes[0] not in ("VERT", "EDGE", "FACE"):
        raise Unsupported("a mixed selection mode")
    before = rec.get("before") or {}
    mode = modes[0]
    if before.get("all") and not before.get("faces") and mode != "VERT":
        # every point picked but no faces among them (a ring, or the side edges of a tube):
        # the edges themselves say what was picked
        edges = (rec.get("before_indices") or {}).get("edges")
        if edges:
            return {"indices": [int(i) for i in edges], "mode": "EDGE"}
        return "all_verts"
    if before.get("all") and not (mode == "FACE" and before.get("all_faces") is False):
        # (every other side face of a tube touches every point but is not all faces: gear teeth)
        return {"VERT": "all_verts", "EDGE": "all_edges", "FACE": "all_faces"}[mode]
    ids = (rec.get("before_indices") or {}).get({"VERT": "verts", "EDGE": "edges", "FACE": "faces"}[mode])
    if not ids:
        raise Unsupported("a selection without its element numbers")
    sel = {"indices": [int(i) for i in ids], "mode": mode}
    if len(ids) == 1 and before.get("center"):
        sel["center"] = before["center"]
    return sel


def _edges_by_place(sel, mesh, center):
    """The same edges named by where they lie: the numbering can come out differently when the steps run again.
    Only when the mesh before the step is recorded in the scene's own coordinates."""
    if not isinstance(sel, dict) or sel.get("mode") != "EDGE" or not mesh or not center or len(sel["indices"]) > 200:
        return sel
    v, e = mesh.get("v") or [], mesh.get("e") or []
    if 2 * max(sel["indices"]) + 1 >= len(e):
        return sel
    lines = [[_r(v[3 * k:3 * k + 3]) for k in e[2 * i:2 * i + 2]] for i in sel["indices"]]
    points = {tuple(p) for line in lines for p in line}
    mean = [sum(p[i] for p in points) / len(points) for i in range(3)]
    return {"edges_on": lines} if math.dist(mean, center) < 1e-3 else sel


def _edit_step(rec, base):
    op, props = rec["op"], rec.get("props") or {}
    macros = rec.get("macros") or []
    if op == OUTLINE:
        return {**base, "operator": op, "args": dict(props, points=[_r(p) for p in props["points"]]), "title": "Draw the outline", "duration": min(30, 9 + len(props["points"])),
                "do": "Draw the outline from corner to corner."}
    if op == "mesh.extrude_region_move":
        if len(macros) != 2 or macros[0].get("props"):
            raise Unsupported("extrude settings")
        mp = macros[1].get("props") or {}
        if any(mp.get(k) for k in NO_PROPORTIONAL):
            raise Unsupported("proportional editing")
        v = mp.get("value") or [0.0, 0.0, 0.0]
        m = mp.get("orient_matrix")
        if m is None:
            w = list(v)
        else:          # the matrix's columns are the axes the value is typed along
            w = [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]
        d = math.sqrt(sum(x * x for x in w))
        if d < 1e-7:
            # E, then right-click: the new face stays where it is (the next step scales or moves it)
            return {**base, "operator": "mesh.extrude_region", "args": {},
                    "title": "Extrude the face in place (E, then right-click)"}
        n = (rec.get("before") or {}).get("normal")
        u = [x / d for x in w]
        dot = sum(a * b for a, b in zip(u, n)) if n else 0.0
        if abs(dot) > 0.999:      # along the face's normal: out of the part (+) or into it (-)
            u, d = list(n), d if dot > 0 else -d
        before = rec.get("before") or {}
        if before.get("verts") == 1 and not before.get("edges"):        # an outline drawn from point to point
            return {**base, "operator": "mesh.extrude_region_move", "args": {"distance": _r(d), "direction": _r(u)},
                    "title": "Draw the next side (E)", "do": "Draw a side: pull the point to the next corner."}
        title = "Extrude %s %s (E)" % ("the face" if rec.get("before", {}).get("faces") == 1 else "the faces",
                                      "out" if d > 0 else "in")
        return {**base, "operator": "mesh.extrude_region_move",
                "args": {"distance": _r(d), "direction": _r(u)},
                "title": title, "normal_hint": n}
    if op == "mesh.inset" and not set(props) - {"thickness", "depth", "release_confirm"}:
        a = {"thickness": _r(props.get("thickness", 0.0))}
        if props.get("depth"):
            a["depth"] = _r(props["depth"])
        return {**base, "operator": "mesh.inset", "args": a, "title": "Inset the face (I)"}
    if op == "mesh.loopcut_slide":
        cut = (macros[0].get("props") if macros else {}) or {}
        slide = (macros[1].get("props") if len(macros) > 1 else {}) or {}
        if "edge_index" not in cut:
            raise Unsupported("a loop cut without its edge")
        n = int(cut.get("number_cuts", 1))
        a = {"edge_index": int(cut["edge_index"]), "number_cuts": n, "factor": _r(slide.get("value", 0.0))}
        mesh = rec.get("_mesh") or {}
        middle = _cut_edge(mesh, rec.get("after") or {}, a["edge_index"])      # where the edge is: the player's mesh may number its edges another way
        if middle:
            a["edge_center"] = _r(middle)
        return {**base, "select": "keep", "operator": "mesh.loopcut_slide", "args": a,
                "title": "Loop cut (Ctrl+R)" if n == 1 else "Loop cut, %d cuts (Ctrl+R)" % n}
    if op == "mesh.extrude_region_shrink_fatten":
        # Alt+E ▸ Extrude Faces Along Normals: one flat face goes straight out along its normal
        before = rec.get("before") or {}
        value = ((macros[1].get("props") if len(macros) > 1 else {}) or {}).get("value", 0.0)
        if not value:
            raise Unsupported("an Alt+E that did not move")
        if before.get("faces") != 1 or not before.get("normal"):
            # several faces, each pushed along its own normal: Mesh ▸ Extrude ▸ Extrude Faces Along
            # Normals left in place, then Shrink/Fatten (Alt+S) by the typed value
            return [{**base, "operator": "mesh.extrude_region", "args": {},
                     "title": "Extrude the faces (Mesh ▸ Extrude ▸ Extrude Faces)"},
                    {**base, "id": base["id"] + "b", "select": "keep", "operator": "transform.shrink_fatten",
                     "args": {"value": _r(value)}, "title": "Push them out along their normals (Alt+S)"}]
        return {**base, "operator": "mesh.extrude_region_move",
                "args": {"distance": _r(value), "direction": _r(before["normal"])},
                "title": "Extrude the face %s (E)" % ("out" if value > 0 else "in"), "normal_hint": before["normal"]}
    if op in ("transform.translate", "transform.rotate", "transform.resize"):
        _check_plain(props)
        if op == "transform.rotate":
            a = {"angle": _r(props.get("value", 0.0)), "orient_axis": props.get("orient_axis", "Z")}
            t = "Rotate it (R)"
        else:
            a = {"value": _r(props.get("value"))}
            t = "Move it (G)" if op == "transform.translate" else "Scale it (S)"
            if (rec.get("before") or {}).get("verts") == 1:
                return {**base, "operator": op, "args": a, "title": "Move the point (G)", "do": "Move the point to the first corner."}
        return {**base, "operator": op, "args": a, "title": t}
    if op == "mesh.duplicate_move":
        mp = (macros[1].get("props") if len(macros) == 2 else {}) or {}
        _check_plain(mp)
        return {**base, "operator": op, "args": {"value": _r(mp.get("value") or [0, 0, 0])},
                "title": "Duplicate (Shift+D)"}
    cat = CATALOG.get(op)
    if cat is None or (not cat["params"] and (props or macros)):
        raise Unsupported(op)
    args = {}
    for k, v in props.items():
        if k in ("release_confirm", "use_accurate", "scale", "mirror"):
            continue
        if k not in cat["params"]:
            raise Unsupported("%s setting %s" % (op, k))
        kind = cat["params"][k].get("type")
        if kind == "int":
            args[k] = int(round(v))
        elif type(v) is float or isinstance(v, list) and kind == "float":
            args[k] = _r(v)
        else:
            args[k] = v
    if op == "mesh.bevel":
        args.setdefault("segments", 1)      # Ctrl+B's own default; the player's falls back to 3
    copies = op == "mesh.spin" and props.get("dupli")
    do = "Copy it all the way round in a circle." if copies else {"mesh.edge_face_add": "Fill the outline. It becomes a flat face.",
          "mesh.normals_make_consistent": "Make every face look outward. The shape stays the same.",
          "mesh.merge": "Make it one point. The outline is drawn from there." if props.get("type") == "CENTER" else None}.get(op)
    if do:
        base = {**base, "do": do}
    title = {"mesh.edge_face_add": "Fill the outline (F)", "mesh.spin": "Copy it all the way round (Mesh ▸ Spin)" if copies else "Spin (Mesh ▸ Spin)", "mesh.subdivide": "Subdivide", "mesh.bevel": "Bevel (Ctrl+B)"}.get(
        op, rec.get("label") or op)
    return {**base, "operator": op, "args": args, "title": title}


def _primitive(rec, ob_id, part, obj_loc):
    kind = rec["op"][len("mesh.primitive_"):-len("_add")]
    if kind not in KINDS:
        raise Unsupported(rec["op"])
    props = rec.get("props") or {}
    params = {k: (int(v) if isinstance(v, int) and not isinstance(v, bool) else _r(v) if not isinstance(v, str) else v)
              for k, v in props.items() if k in PARAMS}
    extra = set(props) - PARAMS - {"scale", "location", "rotation", "align", "enter_editmode", "calc_uvs"}
    if extra or props.get("enter_editmode") or props.get("align", "WORLD") != "WORLD":
        raise Unsupported("Add settings " + ", ".join(sorted(extra)))
    name = NAMES.get(kind, kind.title())
    return {"id": ob_id + ":add", "operator": "object.primitive_add",
            "args": {"kind": kind, "params": params, "location": _r(props.get("location", obj_loc)),
                     "rotation": _r(props.get("rotation", [0.0, 0.0, 0.0]))},
            "select": "none", "mode": "OBJECT", "object": ob_id, "part": part, "group": part,
            "title": "Add %s %s (Shift+A) for the %s" % (_a(name), name, part)}


MOVES = ("transform.translate", "transform.resize", "transform.rotate")


def _joins(a, b):
    """b repeats a's Object Mode move on the same part: S X then S Y, G Y then G Z."""
    pa, pb = a.get("props") or {}, b.get("props") or {}
    return (a.get("object") == b.get("object") and a.get("mode") == b.get("mode") == "OBJECT"
            and a.get("op") == b.get("op") in MOVES and not a.get("macros") and not b.get("macros")
            and "value" in pa and "value" in pb and pa.get("orient_type") == pb.get("orient_type")
            and (a["op"] != "transform.rotate" or pa.get("orient_axis", "Z") == pb.get("orient_axis", "Z")))


def merge_moves(steps):
    """Consecutive Object Mode moves of one kind on one part as one step (user
    decision 2026-12-23): its "moves" are the recorded ones in order, its value
    their sum (move, turn) or product (scale), "before" the first one's and
    everything else the last one's. Steps keep their recorded "seq": a merged
    step has its first move's, and "seqs" lists them all."""
    out = []
    for st in steps:
        if out and _joins(out[-1], st):
            a = out[-1]
            moves = (a.get("moves") or [a["props"]]) + [st["props"]]
            va, vb = a["props"]["value"], st["props"]["value"]
            if st["op"] == "transform.resize":
                value = [x * y for x, y in zip(va, vb)]
            elif st["op"] == "transform.rotate":
                value = va + vb
            else:
                value = [x + y for x, y in zip(va, vb)]
            out[-1] = dict(st, props=dict(st["props"], value=value), moves=moves, before=a.get("before"),
                           seq=a.get("seq"), seqs=(a.get("seqs") or [a.get("seq")]) + [st.get("seq")])
        else:
            out.append(st)
    return out


OUTLINE = "mesh.draw_outline"


def merge_steps(steps):
    """The recorded actions as the steps a learner sees; the Studio and the Blender lesson both read them so."""
    return start_in_place(merge_outlines(merge_moves(steps)))


def start_in_place(steps):
    """A shape that is only the start of an outline is added where the outline begins: its place is typed in the panel that
    adds it. It is so small, and its middle so exact (the part may be turned round it), that no hand could drag it there."""
    out = []
    for st in steps:
        add, move = (out[-2:] if len(out) > 1 else ({}, {}))
        if (st.get("op") == OUTLINE and st["props"]["start"] and add.get("op", "").startswith("mesh.primitive_") and move.get("op") == "transform.translate"
                and add.get("object") == move.get("object") == st.get("object") and move.get("mode") == "OBJECT"
                and (move.get("props") or {}).get("orient_type") != "LOCAL"):
            props = dict(add.get("props") or {})
            props["location"] = [a + b for a, b in zip(props.get("location") or (0, 0, 0), move["props"]["value"])]
            out[-2:] = [dict(add, props=props, after=move["after"], seqs=(add.get("seqs") or [add.get("seq")]) + (move.get("seqs") or [move.get("seq")]))]
        out.append(st)
    return out


def _side(rec, last):
    """Where a single point went when it was pulled out into a line, or None for any other action. last: the action before it."""
    after, before = rec.get("after") or {}, rec.get("before") or {}
    if rec.get("op") != "mesh.extrude_region_move" or rec.get("mode") != "EDIT" or before.get("verts") != 1 or after.get("t") or not last:
        return None
    if any(((rec.get("macros") or [{}])[-1].get("props") or {}).get(k) for k in NO_PROPORTIONAL):
        return None
    points = lambda shape: [shape["v"][i:i + 3] for i in range(0, len(shape.get("v") or []), 3)]
    old = points(last.get("after") or {})
    new = [p for p in points(after) if all(math.dist(p, q) > 1e-4 for q in old)]
    return new[0] if len(new) == 1 else None


def merge_outlines(steps):
    """An outline drawn corner by corner is one step (user decision 2026-12-31): one line from the first corner to the last.
    With it go the point it starts from (Merge, Move) and the Fill (F) that closes it, when they stand right beside it.
    props: "points", the corners in order; "start": the shape is first made one point; "close": it is filled at the end."""
    out = []
    for st in steps:
        last = out[-1] if out else {}
        mine = last.get("op") == OUTLINE and last.get("object") == st.get("object") and st.get("mode") == "EDIT" and not last["props"]["close"]
        to = _side(st, last if last.get("object") == st.get("object") else None)
        if to and mine and math.dist(last["props"]["points"][-1], st["before"]["center"]) < TOL:
            props = dict(last["props"], points=last["props"]["points"] + [to])
        elif to:
            alone = lambda s: s.get("object") == st.get("object") and s.get("mode") == "EDIT" and len((s.get("after") or {}).get("v") or []) == 3
            n = 1 if out and alone(out[-1]) and out[-1]["op"] == "transform.translate" else 0
            begins = len(out) > n and alone(out[-1 - n]) and out[-1 - n]["op"] == "mesh.merge"
            before = out[-1 - n:] if begins else []           # they become part of this step
            del out[len(out) - len(before):]
            last = {**(before + [st])[0], "op": OUTLINE, "label": "Draw the outline", "macros": [], "seqs": [s.get("seq") for s in before]}
            out.append(last)
            props = {"points": [st["before"]["center"], to], "start": begins, "close": False}
        elif mine and st.get("op") == "mesh.edge_face_add" and (st.get("before") or {}).get("all"):
            props = dict(last["props"], close=True)
        else:
            out.append(st)
            continue
        out[-1] = dict(last, props=props, after=st["after"], seqs=last["seqs"] + [st.get("seq")])
    return out


def _object_transform(rec, base):
    op, props = rec["op"], rec.get("props") or {}
    local = props.get("orient_type") == "LOCAL"      # G Z Z: along the part's own axis
    _check_plain({k: v for k, v in props.items() if not (local and k == "orient_matrix")})
    kind = op.split(".")[1]
    if kind == "rotate":
        v, axis = _r(props.get("value", 0.0)), props.get("orient_axis", "Z")
        t = "Turn the %s (R)" % base["part"]
    else:
        v, axis = _r(props.get("value")), "Z"
        t = ("Move the %s (G)" if kind == "translate" else "Scale the %s (S)") % base["part"]
    args = {"transform": kind, "value": v, "orient_axis": axis, "location": [0.0, 0.0, 0.0]}
    if local:
        args["orient"] = "LOCAL"
    if rec.get("moves"):        # several moves of one kind, one after another (merge_moves)
        args["moves"] = [{"transform": kind, "value": _r(m.get("value")), "orient_axis": m.get("orient_axis", axis),
                          **({"orient": "LOCAL"} if local else {})} for m in rec["moves"]]
    return {**base, "operator": "object.transform", "args": args,
            "select": "none", "mode": "OBJECT", "title": t}


CURVE_ADDS = {"curve.primitive_bezier_curve_add": ("bezier", "Bézier"), "curve.primitive_nurbs_path_add": ("path", "Path")}


def _curve_step(rec, base, k):
    """Curves (2026-12-19): Add ▸ Curve ▸ Bézier / Path, a control point moved
    (G) or extruded (E) in Edit Mode, the Bevel depth that makes the line a
    round tube, and Convert ▸ Mesh."""
    op, props = rec["op"], rec.get("props") or {}
    part = base["part"]
    if op in CURVE_ADDS:
        if k:
            raise Unsupported("a curve added into another part")
        kind, label = CURVE_ADDS[op]
        _check_plain({key: v for key, v in props.items() if key != "scale" or v != [1.0, 1.0, 1.0]})
        return {**base, "operator": "object.curve_add", "select": "none", "mode": "OBJECT",
                "args": {"kind": kind, "location": [0.0, 0.0, 0.0]},
                "title": "Add a %s curve (Shift+A) for the %s" % (label, part), "tool": "Add " + label}
    if op == "curve.settings":
        if set(props) - {"bevel_depth", "bevel_resolution"} or "bevel_depth" not in props:
            raise Unsupported("curve settings other than the Bevel depth")
        was = rec.get("was") or {}
        return {**base, "operator": "object.curve_settings", "select": "none", "mode": "OBJECT",
                "args": {"bevel_depth": _r(props["bevel_depth"]),
                         "bevel_resolution": int(props.get("bevel_resolution", was.get("bevel_resolution", 4)))},
                "title": "Give the %s a round thickness (Bevel Depth)" % part, "tool": "Bevel Depth"}
    if op == "object.convert":
        if props.get("target", "MESH") != "MESH":
            raise Unsupported("Convert to something other than a mesh")
        return {**base, "operator": "object.convert", "select": "none", "mode": "OBJECT",
                "args": {"target": "MESH"}, "title": "Convert the %s to a mesh" % part, "tool": "Convert to Mesh"}
    if op == "curve.extrude_move":
        picks = rec.get("picks") or []
        points = (picks[-1].get("selected") or {}).get("points") if picks else None
        macros = rec.get("macros") or []
        mp = (macros[1].get("props") if len(macros) > 1 else {}) or {}
        _check_plain(mp)
        if not points or "value" not in mp:
            raise Unsupported("a curve extrude without its point")
        return {**base, "operator": "curve.point_move", "select": "none", "mode": "EDIT_CURVE",
                "args": {"points": [list(p) for p in points], "extrude": True, "value": _r(mp["value"])},
                "title": "Extrude the end point of the %s (E)" % part, "tool": "Extrude"}
    if op == "transform.translate" and "value" in props:
        _check_plain(props)
        points = (rec.get("before") or {}).get("points")
        if not points:
            raise Unsupported("a curve move without a point")
        return {**base, "operator": "curve.point_move", "select": "none", "mode": "EDIT_CURVE",
                "args": {"points": [list(p) for p in points], "extrude": False, "value": _r(props["value"])},
                "title": "Move the %s's point (G)" % part, "tool": "Move"}
    raise Unsupported("curve " + op)


def _object_copy(rec, base, ids):
    """Shift+D / Alt+D on a whole part, moved by the typed value."""
    source = rec.get("source")
    if source not in ids:
        raise Unsupported("a copy of a part not in the recording")
    macros = rec.get("macros") or []
    mp = (macros[1].get("props") if len(macros) > 1 else {}) or {}
    if any(mp.get(k) for k in NO_PROPORTIONAL):
        raise Unsupported("proportional editing")
    orient = "LOCAL" if mp.get("orient_type") == "LOCAL" else "GLOBAL"
    m = mp.get("orient_matrix")
    moved = any(abs(x) > 1e-9 for x in (mp.get("value") or []))     # Shift+D then right-click: the copy stays put
    if orient == "GLOBAL" and moved and m is not None and not _identity(m):
        raise Unsupported("a copy moved along a turned view")
    linked = rec["op"] == "object.duplicate_move_linked"
    return {**base, "operator": "object.duplicate", "select": "none", "mode": "OBJECT",
            "args": {"source": ids[source], "linked": linked, "value": _r(mp.get("value") or [0.0, 0.0, 0.0]),
                     "orient": orient},
            "title": "Copy the %s (%s)" % (source, "Alt+D" if linked else "Shift+D"),
            "tool": "Duplicate Linked" if linked else "Duplicate"}


def _copy_follows(recs, k):
    """Only modifier records come before a Shift+D / Alt+D of this part."""
    for rec in recs[k:]:
        op = rec["op"]
        if op in ("object.duplicate_move", "object.duplicate_move_linked"):
            return True
        if not (op.startswith("object.modifier_") or op == "modifier.settings"):
            return False
    return False


def _cut_edge(mesh, after, k):
    """The middle of an edge a loop cut went through, or None: one that the cut's new points lie on. Blender's number of
    the edge (k) is only tried first, since the recording keeps the picked edges, not all of them."""
    at = lambda m: [tuple(m["v"][i:i + 3]) for i in range(0, len(m.get("v") or []), 3)]
    V, t, e = at(mesh), mesh.get("t") or [], mesh.get("e") or []
    pairs = list(zip(e[::2], e[1::2])); known = pairs[k:k + 1]
    pairs = [(V[i], V[j]) for i, j in known + pairs + [(t[n], t[n + 1 if n % 3 < 2 else n - 2]) for n in range(len(t))] if max(i, j) < len(V)]
    old = {tuple(round(c, 4) for c in p) for p in V}
    new = [p for p in at(after) if tuple(round(c, 4) for c in p) not in old]
    cut = lambda a, b: any(math.dist(a, p) + math.dist(p, b) - math.dist(a, b) < 1e-5 * math.dist(a, b) for p in new)
    found = next((p for p in pairs if cut(*p)), pairs[0] if known and pairs else None)
    return found and [(x + y) / 2 for x, y in zip(*found)]


def _default_cube(rec, start=None):
    """The author starts by editing Blender's default cube (2 m, at the origin). In Edit Mode "before" counts only what is
    picked, often one face, so the corners are counted in the part as it was when the recording began."""
    b = rec.get("before") or {}
    corners = len(start["v"]) // 3 if start and start.get("v") else b.get("verts")
    return rec.get("mode") == "EDIT" and corners == 8 and b.get("bounds") == [[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]]


def part_id(order, name):
    """A part's id in the lesson: its place in the recording (p1, p2 ...)."""
    return "p%d" % (order.index(name) + 1)


def convert(data, give=(), start=(), by_place=()):
    """(steps, report): lesson steps for every part, in the order the author
    built them; parts with a tool the player cannot replay are listed in report.
    by_place: parts whose edges are picked by where they lie, not by number."""
    by_part = {}
    for rec in merge_steps([dict(rec, seq=seq) for seq, rec in enumerate(data.get("steps", []))]):
        by_part.setdefault(rec.get("object"), []).append(rec)
    out, report, part_mods = {}, {}, {}
    # every recorded object's id, taught or given, so a modifier can name another part
    ids = {name: part_id(list(by_part), name) for name in by_part}
    first = next(iter(by_part), None)
    base_cube = first if first and _default_cube(by_part[first][0], (data.get("start") or {}).get(first)) else None
    for name, recs in by_part.items():
        if name in give or name in start and name != base_cube:
            report[name] = "given" if name in give else "in the start scene"
            continue
        ob_id = ids[name]
        steps, prev_edit, mods = [], False, {}
        try:
            last_mesh = (data.get("start") or {}).get(name)
            for k, rec in enumerate(recs):
                op = rec["op"]
                if k:
                    last_mesh = recs[k - 1].get("after") or last_mesh
                base = {"id": "%s:%d" % (ob_id, k + 1), "object": ob_id, "part": name, "group": name, "seq": rec["seq"]}
                if op in SKIP:
                    continue
                if op.startswith("transform.") and "value" not in (rec.get("props") or {}):
                    continue        # a transform left at its start value changes nothing
                if op.startswith("object.modifier_") or op in ("modifier.settings", "object.subdivision_set"):
                    if not steps and _copy_follows(recs, k):
                        continue        # Shift+D copies the source's modifiers; the recorder logs them first
                    if not steps:
                        raise Unsupported("a modifier on a part that does not start with Add")
                    st = _modifier_step(rec, base, ids, mods)
                    steps += st if isinstance(st, list) else [st] if st is not None else []
                    prev_edit = False
                    continue
                if op == "object.convert" and "others" in rec:      # of meshes: Apply every modifier at once
                    mods.clear()
                    for n in rec["others"]:
                        (part_mods.get(n) or {}).clear()
                    steps.append({**base, "operator": "object.apply_all", "select": "none", "mode": "OBJECT",
                                  "args": {"parts": [ids[n] for n in rec["others"] if n in ids]},
                                  "title": "Make the cuts stay (Object ▸ Convert ▸ Mesh)", "tool": "Convert to Mesh"})
                    continue
                if op in CURVE_ADDS or op in ("curve.settings", "object.convert") or (
                        rec.get("mode") == "EDIT" and isinstance(rec.get("before"), dict) and "splines" in rec["before"]):
                    steps.append(_curve_step(rec, base, k))
                    prev_edit = False
                    continue
                if rec.get("mode") == "OBJECT":
                    prev_edit = False
                    if op.startswith("mesh.primitive_") and k == 0:
                        steps.append(dict(_primitive(rec, ob_id, name, [0.0, 0.0, 0.0]), seq=rec["seq"]))
                    elif op in ("object.duplicate_move", "object.duplicate_move_linked") and not steps:
                        steps.append(_object_copy(rec, base, ids))
                        mods.update(part_mods.get(rec.get("source")) or {})     # a copy keeps its source's modifiers
                    elif op == "object.join":
                        steps.append({**base, "operator": "object.join", "select": "none", "mode": "OBJECT",
                                      "args": {"parts": [ids[n] for n in rec.get("joined") or [] if n in ids]},
                                      "title": "Join the pieces into the %s (Ctrl+J)" % name, "tool": "Join"})
                        if not steps[-1]["args"]["parts"]:
                            raise Unsupported("a join without its pieces")
                    elif op in ("transform.translate", "transform.rotate", "transform.resize"):
                        steps.append(_object_transform(rec, base))
                    elif op == "object.transform_apply":
                        p = rec.get("props") or {}
                        steps.append({**base, "operator": "object.transform_apply", "select": "none", "mode": "OBJECT",
                                      "args": {"location": bool(p.get("location", False)),
                                               "rotation": bool(p.get("rotation", False)),
                                               "scale": bool(p.get("scale", True))},
                                      "title": "Apply the %s (Ctrl+A)" % ("rotation" if p.get("scale") is False else "scale")})
                    else:
                        raise Unsupported(op)
                elif rec.get("mode") == "EDIT":
                    if not steps and name != base_cube:
                        raise Unsupported("a part that does not start with Add or a copy")
                    # a loop cut works on the edge under the pointer, not on the selection
                    sel = "keep" if rec["op"] == "mesh.loopcut_slide" else _selector(rec, prev_edit)
                    if name in by_place:
                        sel = _edges_by_place(sel, last_mesh, (rec.get("before") or {}).get("center"))
                    made = _edit_step(dict(rec, _mesh=last_mesh), {**base, "select": sel, "mode": "EDIT_MESH"})
                    for st in made if isinstance(made, list) else [made]:
                        st.pop("normal_hint", None)
                        st["tool"] = TOOLS.get(st["operator"]) or rec.get("label") or st["operator"]
                        steps.append(st)
                    prev_edit = True
                else:
                    raise Unsupported("mode %s" % rec.get("mode"))
            if not steps:
                raise Unsupported("no steps")
            if name == base_cube:
                steps[0]["from_default_cube"] = True
            for st in steps:
                if st["mode"] == "OBJECT" and "tool" not in st:
                    st["tool"] = ("Add " + NAMES.get(st["args"]["kind"], st["args"]["kind"].title())
                                  if st["operator"] == "object.primitive_add" else
                                  {"translate": "Move", "rotate": "Rotate", "resize": "Scale"}[st["args"]["transform"]]
                                  if st["operator"] == "object.transform" else "Apply Transform")
            out[name] = steps
            part_mods[name] = mods
            report[name] = "taught"
        except Unsupported as exc:
            report[name] = "given: " + str(exc)
    for name, steps in list(out.items()):
        pieces = [n for st in steps if st["operator"] == "object.join" for n in by_part
                  if ids[n] in st["args"]["parts"]]
        if any(n not in out for n in pieces):
            out.pop(name)
            report[name] = "given: a join of pieces that are not taught"
    return out, report, list(by_part)


# ------------------------------------------------------------- inside Blender
def _world_mesh(obj, evaluated):
    import bpy
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
    else:
        me = obj.data
    m = obj.matrix_world
    vs = [_r(m @ v.co, 5) for v in me.vertices]
    fs = [list(p.vertices) for p in me.polygons]
    if evaluated:
        ev.to_mesh_clear()
    return vs, fs


def scene_parts(order, present, start):
    """The parts a lesson shows, in the order the author made them. An object
    that was in the scene before recording began and never changed (Blender's
    default cube, user decision 2026-12-18) is not part of the work: left out."""
    made = [n for n in order if n in present]
    return made + [n for n in present if n not in order and n not in start]


# Design stages, whole model first, then detail (user decision 2026-12-18,
# "先整体再细节", like an architect: structure and space first, then the grid,
# then the interior). Every step keeps its order within its part and around
# any part it reads (a copy's source, a join's pieces, a modifier's object),
# so the shapes are the author's; only the order across parts changes.
STAGES = [
    ("Layout", "Block out the big volumes and where they sit, before any detail."),
    ("Main forms", "Shape the big parts: extrude, inset and cut into them."),
    ("Repeats and cuts", "Repeat, mirror and copy the big parts, and cut with Booleans."),
    ("Components", "Add the smaller parts that sit on the engine."),
    ("Details", "Finish with bevels, smoothing and the parts shown finished."),
]
MAJOR = 0.2          # a part at least this share of the model's size is a big volume
DETAIL_MODIFIERS = ("BEVEL", "SUBSURF", "WEIGHTED_NORMAL", "TRIANGULATE")
MASSING_OPS = ("object.primitive_add", "object.curve_add", "object.transform", "object.transform_apply")
REPEAT_OPS = ("object.modifier_add", "object.modifier_set", "object.modifier_apply", "object.apply_all", "object.duplicate", "object.join")


def _reads(st):
    """Ids of the other parts a step uses."""
    a = st.get("args") or {}
    out = []
    if st["operator"] == "object.duplicate" and a.get("source"):
        out += [a["source"], *(w["source"] for w in a.get("with") or ())]
    if st["operator"] in ("object.join", "object.apply_all"):
        out += list(a.get("parts") or [])
    for v in (a.get("settings") or {}).values():
        if isinstance(v, dict) and v.get("part"):
            out.append(v["part"])
    return [x for x in out if x != st.get("object")]


def _section_of(steps, sections):
    """Part name -> section number (the author's groups, in order)."""
    starts = [sec["first"] for sec in sections or ()]
    out, cur = {}, 0
    for st in steps:
        name = st["part"]
        if name in starts and name not in out:     # a part met again later does not reopen its group
            cur = starts.index(name)
        out.setdefault(name, cur)
    return out


def design_order(steps, sizes, sections=None):
    """Steps re-ordered into STAGES, each step marked with its stage
    ("stage": index). sizes: object id -> share of the model's size."""
    mods, own, whole = {}, [], {}
    for st in steps:
        a, ob = st.get("args") or {}, st.get("object")
        kind = st["operator"]
        if st.get("mode") == "EDIT_MESH":       # is the whole part still selected? ("keep" keeps the last selection)
            whole[ob] = st.get("select") == "all_verts" or (st.get("select") == "keep" and whole.get(ob, False))
        if kind == "object.modifier_add":
            mods[(ob, a.get("name"))] = a.get("type")
        if kind == "object.part_given":
            k = 4
        elif kind == "mesh.bevel" or (kind.startswith("object.modifier") and mods.get((ob, a.get("name"))) in DETAIL_MODIFIERS):
            k = 4
        elif sizes.get(ob, 0) < MAJOR:
            k = 3
        elif kind in MASSING_OPS or (st.get("mode") == "EDIT_MESH" and kind.startswith("transform.") and whole.get(ob)):
            k = 0
        elif kind in REPEAT_OPS:
            k = 2
        else:
            k = 1
        own.append(k)
    n = len(steps)
    before = _before(steps)
    stage = list(own)
    for i in range(n):              # every edge points forward in the author's order
        for j in before[i]:
            stage[i] = max(stage[i], stage[j])
    sec = _section_of(steps, sections)
    out = _topo(steps, before, lambda i: (stage[i], sec.get(steps[i]["part"], 0), i))
    return [dict(steps[i], stage=stage[i], section=sec.get(steps[i]["part"], 0)) for i in out]


def _before(steps):
    """For each step, the steps that must come first: the part's earlier steps,
    and around any part it reads (a copy's source, a join's pieces, a modifier's
    object) the author's order."""
    before = [[] for _ in steps]
    last, by_part = {}, {}
    for i, st in enumerate(steps):
        ob = st.get("object")
        if ob in last:
            before[i].append(last[ob])
        last[ob] = i
        by_part.setdefault(ob, []).append(i)
    for i, st in enumerate(steps):
        for ob in _reads(st):
            for j in by_part.get(ob, ()):
                if j < i:
                    before[i].append(j)
                elif j > i:
                    before[j].append(i)
    index = {st["id"]: i for i, st in enumerate(steps)}
    for i, st in enumerate(steps):      # a part drawn on a face (place_parts) waits for it, and comes before it is cut away
        if st.get("on") in index:
            before[i].append(index[st["on"]])
        if st.get("off") in index:
            before[index[st["off"]]].append(i)
    adding = {}
    for i, st in enumerate(steps):      # a modifier is added when what it works with is there: its two steps stay together
        key = (st.get("object"), (st.get("args") or {}).get("name"))
        if st["operator"] == "object.modifier_add":
            adding[key] = i
        elif st["operator"] == "object.modifier_set" and key in adding:
            j = adding.pop(key)
            before[j] += [k for k in set(before[i]) if steps[k].get("object") != st["object"] and not _waits(before, k, j)]
    return before


def _waits(before, i, j):
    """does step i have to come after step j?"""
    seen, look = set(), [i]
    while look:
        k = look.pop()
        if k == j:
            return True
        if k not in seen:
            seen.add(k)
            look += before[k]
    return False


def _topo(steps, before, key):
    """Step indices in dependency order, the smallest key first among the ready ones."""
    import heapq
    n = len(steps)
    after = [[] for _ in range(n)]
    need = [len(set(b)) for b in before]
    for i in range(n):
        for j in set(before[i]):
            after[j].append(i)
    heap = [(key(i), i) for i in range(n) if not need[i]]
    heapq.heapify(heap)
    out = []
    while heap:
        _, i = heapq.heappop(heap)
        out.append(i)
        for j in after[i]:
            need[j] -= 1
            if not need[j]:
                heapq.heappush(heap, (key(j), j))
    if len(out) != n:
        raise ValueError("design order: a cycle between parts")
    return out


def stage_chapters(steps, sections=None):
    """One chapter per run of (stage, section): "Layout · Engine block". The
    first chapter of a stage says what the stage is for. Pops the "stage" and
    "section" marks design_order left on the steps."""
    names = [sec["title"] for sec in sections or ()]
    runs = []
    for st in steps:
        key = (st.pop("stage"), st.pop("section"))
        if not runs or runs[-1][0] != key:
            runs.append((key, []))
        runs[-1][1].append(st)
    used = sorted({k for (k, _), _ in runs})
    result, seen = [], set()
    for n, ((k, g), sts) in enumerate(runs):
        stage, why = STAGES[k]
        group = names[g] if g < len(names) else ""
        parts = list(dict.fromkeys(re.sub(r"\.\d{3}$", "", st["part"]) for st in sts))   # Fan.001 is a Fan
        title = "%s · %s" % (stage, group) if group else stage
        speech = ""
        if k not in seen:
            seen.add(k)
            speech = "Stage %d of %d: %s. %s " % (used.index(k) + 1, len(used), stage, why)
        speech += "%s: %s." % (group or "Now", _listing(parts))
        result.append({"id": "c%d" % (n + 1), "title": title[:120],
                       "reasoning": (why.rstrip(".") + ".")[:1800],      # what a learner reads; counts stay out
                       "source": "rule-generated", "step_ids": [st["id"] for st in sts],
                       "script": [{"step_id": sts[0]["id"], "phase": "TOOL", "target": "overview",
                                   "title": title[:120], "caption": "", "speech": speech.strip()[:600],
                                   "confirm": False}]})
    return result


def part_chapters(steps, groups):
    """One chapter per part of a STEP file of several parts, its copies with it; first those that are only shown, one by one."""
    first = {st["part"]: i for i, st in reversed(list(enumerate(steps)))}
    groups = sorted(groups, key=lambda g: min((first[name] for name in g["parts"] if name in first), default=len(steps)))
    at = {name: k for k, g in enumerate(groups) for name in g["parts"]}
    result = []
    for k, g in enumerate(groups):
        ids = [st["id"] for st in steps if at.get(st["part"], len(groups) - 1) == k]
        if not ids:
            continue
        name = spoken_name(g["title"])
        text = "This is the %s. %s" % (name, g["why"]) if g.get("why") else "Make the %s." % name
        result.append({"id": "c%d" % (len(result) + 1), "title": g["title"][:120], "reasoning": text, "source": "rule-generated", "step_ids": ids,
                       "script": [{"step_id": ids[0], "phase": "TOOL", "target": "overview", "title": g["title"][:120],
                                   "caption": "", "speech": text, "confirm": False}]})
    return result


def shape_chapters(steps):
    """One chapter per shape of a single part, in the order they were made: a shape that is added, or a shape and the cut
    it makes."""
    runs = []
    for st in steps:
        if not runs or st["operator"] == "object.primitive_add":
            runs.append([])
        runs[-1].append(st)
    result = []
    for n, sts in enumerate(runs):
        name = spoken_name(sts[0]["part"])
        cut = list(dict.fromkeys(spoken_name(st["part"]) for st in sts if st["operator"] == "object.modifier_add"))
        text = "Cut %s into the %s." % (name, " and the ".join(cut)) if cut else ("Start with the %s." if n == 0 else "Add the %s.") % name
        title = sts[0]["part"]
        result.append({"id": "c%d" % (n + 1), "title": title[:120], "reasoning": text, "source": "rule-generated",
                       "step_ids": [st["id"] for st in sts],
                       "script": [{"step_id": sts[0]["id"], "phase": "TOOL", "target": "overview", "title": title[:120],
                                   "caption": "", "speech": text, "confirm": False}]})
    return result


# Subassemblies (user decision 2026-12-19, "像拼乐高一样，一个大部分一个大部分的拼"):
# a recorded multi-part model is taught one big group at a time, like a kit. The AI
# groups the parts once, in the Studio (api/assemble.js on history-based-studio), and
# the author edits that outline there; here it is only applied. Every part's steps,
# their order and every number stay as recorded, and a part that reads another part
# (a Boolean cutter, a mirror centre, a copy's source) still waits for it.
def normalize_assemblies(reply, names):
    """Keep only known parts, each once; a part the AI left out joins the group
    of the part recorded just before it."""
    seen, out = set(), []
    for a in (reply or {}).get("assemblies") or []:
        parts = [p for p in (a.get("parts") or []) if p in names and p not in seen]
        seen.update(parts)
        if parts:
            out.append({"title": str(a.get("title") or "Parts").strip()[:40],
                        "why": str(a.get("why") or "").strip()[:300], "parts": parts,
                        "sections": a.get("sections")})
    for i, p in enumerate(names):
        if p in seen:
            continue
        prev = next((q for q in reversed(names[:i]) if q in seen), None)
        g = next((a for a in out if prev in a["parts"]), out[0] if out else None)
        if g is None:
            out.append({"title": "Parts", "why": "", "parts": [p]})
        else:
            g["parts"].insert(g["parts"].index(prev) + 1 if prev in g["parts"] else len(g["parts"]), p)
        seen.add(p)
    for a in out:
        sections = normalize_sections(a.pop("sections", None), a["parts"])
        if sections:
            a["sections"] = sections
            a["parts"] = [p for sec in sections for p in sec["parts"]]
    model = re.sub(r"\s+", " ", str((reply or {}).get("model") or "")).strip()[:40]
    return dict({"assemblies": out}, **({"model": model} if model else {}))


def normalize_sections(sections, parts):
    """A group's sections: each of its parts once, in sections that follow one
    another; a part the AI left out joins the section of the part before it."""
    seen, out = set(), []
    for sec in sections or []:
        if not isinstance(sec, dict):
            continue
        ps = [p for p in (sec.get("parts") or []) if p in parts and p not in seen]
        title = re.sub(r"\s+", " ", str(sec.get("title") or "")).strip()[:40]
        if ps and title:
            seen.update(ps)
            out.append({"title": title, "parts": ps})
    if not out:
        return []
    for i, p in enumerate(parts):
        if p in seen:
            continue
        prev = next((q for q in reversed(parts[:i]) if q in seen), None)
        sec = next((x for x in out if prev in x["parts"]), out[0])
        sec["parts"].insert(sec["parts"].index(prev) + 1 if prev in sec["parts"] else 0, p)
        seen.add(p)
    return out


def assembly_order(steps, assemblies, order=None):
    """Steps re-ordered group by group, part by part; each step marked with its
    group ("group_index"). Dependencies win over the groups: a step that must wait
    for a later part's steps stays in the group where it lands. order: already known."""
    rank, group = {}, {}
    for g, a in enumerate(assemblies):
        for p in a["parts"]:
            rank[p], group[p] = len(rank), g
    last = len(assemblies) - 1
    before = _before(steps)
    tools, names = {}, {st["object"]: st["part"] for st in steps}
    for st in steps:                    # what cuts one part is made in the order it cuts
        if st["operator"] == "object.modifier_set":
            tools.setdefault(st["object"], []).extend(names[p] for p in _reads(st) if names.get(p) in rank)
    for ob, cut in tools.items():
        for g in {group[p] for p in cut}:
            mine = [p for p in dict.fromkeys(cut) if group[p] == g]
            rank.update(zip(mine, sorted(rank[p] for p in mine)))
    keys = [(rank.get(st["part"], len(rank)), i) for i, st in enumerate(steps)]
    soon = list(keys)
    for i, st in enumerate(steps):      # what a part is drawn on is made when that part's turn comes
        if st.get("on"):
            for j in place_parts.after(before, i):
                soon[j] = min(soon[j], keys[i])
    if order is None:
        order = _topo(steps, before, lambda i: (soon[i], i))
    out, g = [], 0
    for i in order:
        g = max(g, group.get(steps[i]["part"], last))
        out.append(dict(steps[i], group_index=g))
    return out


def assembly_chapters(steps, assemblies, made_of=None):
    """One chapter per subassembly: its title, and one short spoken line (shown
    as the card's caption, spoken = shown). Pops the "group_index" marks. made_of: the lesson's modules (modules.table)."""
    runs = []
    for st in steps:
        g = st.pop("group_index")
        if not runs or runs[-1][0] != g:
            runs.append((g, []))
        runs[-1][1].append(st)
    result, made = [], []
    for n, (g, sts) in enumerate(runs):
        a = assemblies[g]
        parts = list(dict.fromkeys(re.sub(r"\.\d{3}$", "", st["part"]) for st in sts))
        made.append(parts)
        why = a.get("why") or ""
        if all(st["operator"] == "object.part_given" for st in sts) and "blue" not in why:
            why = ("%s It is in place already, in blue." % why).strip()
        speech = "%s. %s" % (a["title"], why)
        result.append({"id": "c%d" % (n + 1), "title": a["title"][:120],
                       "reasoning": (why or a["title"] + ".")[:1800],      # what a learner reads; counts stay out
                       "source": "ai-inferred", "step_ids": [st["id"] for st in sts],
                       "script": [{"step_id": sts[0]["id"], "phase": "TOOL", "target": "overview",
                                   "title": a["title"][:120], "caption": "", "speech": speech.strip()[:600],
                                   "confirm": False}]})
        mine = {st["id"] for st in sts}
        sections = [{"title": m["title"], "step_ids": m["step_ids"]} for m in made_of if m["step_ids"][0] in mine] if made_of else chapter_sections(sts, a, assemblies)
        if sections:
            result[-1]["sections"] = sections
    for n, d in enumerate(result):      # a short recap as each chapter ends (user decision 2026-12-23, after NoteIt)
        recap = chapter_recap(d["title"], made[n], result[n + 1]["title"] if n + 1 < len(result) else None)
        if len(d["step_ids"]) > 1 and not all(st["operator"] == "object.part_given" for st in runs[n][1]):
            d["script"].append({"step_id": d["step_ids"][-1], "phase": "WHY", "target": "result",
                                "title": ("Done: " + d["title"])[:100], "caption": recap[:250],
                                "speech": recap[:600], "confirm": False})
    return result


def spoken_name(name):
    """ValvePlate -> valve plate, CenterDisk2 -> center disk 2; ECU stays."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", re.sub(r"([A-Za-z])(\d)", r"\1 \2", name))
    return " ".join(w if w.isupper() else w.lower() for w in re.split(r"[._\s]+", text) if w)


def chapter_recap(title, parts, following):
    """One spoken line as a chapter ends: what was built and what comes next.
    The same words as the Studio's Notes (recapText in index.html)."""
    whole = spoken_name(title)          # "main chassis upper body" is the upper body of the main chassis, and not said again
    parts = [p[len(whole):].strip() if (p + " ").startswith(whole + " ") else p for p in map(spoken_name, parts)]
    parts = [p for p in parts if p]
    made = (", ".join(parts[:4]) + (" and %d more" % (len(parts) - 4) if len(parts) > 4 else "")) if parts else ""
    name = title[:1].lower() + title[1:] if title[1:2].islower() else title     # "ECU wiring" stays
    text = "That finishes the %s%s." % (name, (": " + made) if made else "")
    return text + (" Next: %s." % following if following else " The model is complete.")


def chapter_sections(steps, group, assemblies):
    """A chapter's sections in step order: runs of steps whose part is in the same
    AI section (a part moved here by a dependency keeps its own section's title)."""
    title = {p: sec["title"] for a in assemblies for sec in a.get("sections") or [] for p in sec["parts"]}
    title.update({p: sec["title"] for sec in group.get("sections") or [] for p in sec["parts"]})
    if not group.get("sections"):
        return []
    out, closed = [], set()
    for st in steps:
        t = title.get(st["part"]) or (out[-1]["title"] if out else group["sections"][0]["title"])
        if out and out[-1]["title"] != t:
            if t in closed:     # a part back after its section closed (a Boolean waiting for its cutter)
                t = out[-1]["title"]
            else:
                closed.add(out[-1]["title"])
        if not out or out[-1]["title"] != t:
            out.append({"title": t, "step_ids": []})
        out[-1]["step_ids"].append(st["id"])
    return out


def author_lesson(lesson, outline=None, texts=None, draft=False, ways=None):
    """The lesson as the author left it in the Studio (user decision 2026-12-23: AI groups
    once, in the Studio; the Blender player only plays what the Studio exports).
    `outline` is the Studio's outline (chapters with their sections and parts, the format
    of its Export outline); `texts` maps a recorded action ("rec" on a step, or
    "mod:PART:MODIFIER" for a saved modifier) to the author's {title, do, how, why} (`do`: what the step does, one sentence without keys or numbers).
    The recorded steps, their numbers and their order inside a part never change.
    draft: for the Studio, right after the parts are grouped (user decision 2026-12-26): the steps the learner will get,
    marked "placed", so that the author edits them. Sent back at export, they keep their order.
    ways: how each part is made, chosen by the AI (place_parts.place)."""
    lesson = json.loads(json.dumps(lesson))
    places = lesson.pop("places", None)         # where each part can be drawn (place_parts.measure)
    placed = lesson.pop("placed", False)        # the steps the author saw in the Studio: not ordered again
    order = (lambda steps, groups: assembly_order(steps, groups, range(len(steps)))) if placed else assembly_order
    asm = None
    if outline and outline.get("assemblies"):
        asm = normalize_assemblies(outline, list(dict.fromkeys(st["part"] for st in lesson["steps"])))
        lesson["steps"] = order(lesson["steps"], asm["assemblies"])
    for key, edit in (texts or {}).items():
        st = _step_for(lesson["steps"], str(key))
        if st is None or not isinstance(edit, dict):
            continue
        for f in ("title", "do", "how", "why"):
            v = re.sub(r"\s+", " ", str(edit.get(f) or "")).strip()
            if v:
                st[f] = v[:300 if f == "title" else 500]          # the player's limit (schema.py)
                if f == "why":      # the player refuses a reason that does not say whose it is
                    st["why_source"] = "author-written" if edit.get("why_source") == "author-written" else "ai-inferred"
    if places:          # every part is made near its place, now that the order is known
        chapter = {p: g for g, a in enumerate(asm["assemblies"]) for p in a["parts"]}.get if asm else None
        lesson["steps"] = place_parts.place(lesson["steps"], places, _before, chapter, ways if isinstance(ways, dict) else None)
        ids = {st["id"] for st in lesson["steps"]}
        for d in lesson.get("decisions") or []:
            d["step_ids"] = [k for k in d["step_ids"] if k in ids]
            for line in d.get("script") or []:
                if line["step_id"] not in ids and d["step_ids"]:
                    line["step_id"] = d["step_ids"][0]
        lesson["decisions"] = [d for d in lesson.get("decisions") or [] if d["step_ids"]]
    if asm:
        lesson["steps"] = steps = order(lesson["steps"], asm["assemblies"])
        lesson["assemblies"] = asm["assemblies"]
        if asm.get("model"):
            lesson["title"] = lesson.setdefault("project", {})["name"] = asm["model"]
    if lesson.get("modular"):           # one table of modules, which the Studio and the player both show
        if lesson["modular"] == "recorded":     # the player's own sentences, so that the Studio shows the same ones
            plain_steps.fill(lesson)
        else:
            modules.say_all(lesson["steps"], lesson.get("groups"))
        lesson["modules"] = modules.table(lesson["steps"], lesson.get("groups"), (outline or {}).get("modules"),
                                          () if asm else [d["step_ids"][0] for d in lesson.get("decisions") or ()])
    if asm:
        lesson["decisions"] = assembly_chapters(lesson["steps"], asm["assemblies"], lesson.get("modules"))
    if draft:
        lesson["placed"] = True
    elif asm:
        use_names(lesson)
    for st in lesson["steps"]:
        st.pop("on", None)
        st.pop("off", None)
        st["title"] = re.sub(r"(?<=\w)\.\d{3}\b", "", str(st.get("title") or ""))       # "Slat.003" is a name for the computer
    modules.mark(lesson)
    cutting.put_away(lesson["steps"], lesson.get("tools") or ())
    return lesson


def use_names(lesson):
    """The parts of a STEP file are called what their chapter is called in the Studio, not "MG90 ldb v2"."""
    for g in lesson.get("groups") or []:
        title = next((a["title"] for a in lesson["assemblies"] if a["parts"] and set(a["parts"]) <= set(g["parts"])), g["title"])
        old, new = g["title"], modules.one_of(title) if any(re.fullmatch(re.escape(g["title"]) + r"\.\d{3}", p) for p in g["parts"]) else title
        if new != old and any(new == st["part"] for st in lesson["steps"]):
            new = title
        if old.lower() == new.lower() or any(new == st["part"] for st in lesson["steps"]):
            continue
        name = lambda text: new + text[len(old):] if text.startswith(old) else text
        whole = re.compile(re.escape(old) + r"(?!\w| \d)")          # "Part", but not the "Part" of "Part 5", which is another one
        said = lambda text: text if old in new else re.sub(r"\b([a-z]{3,}) \1\b", r"\1", whole.sub(lambda _: new, text), flags=re.I)
        # "Make the batteria": a plain name in the template's words; the AI's and the author's words stay as they are
        plain = lambda text: said(text) if new.lower() in text.lower() else said(text).replace("the " + modules.short(old), "the " + modules.short(new))
        own = {st["id"] for st in lesson["steps"] if st["part"] in g["parts"]}
        for st in lesson["steps"]:
            st.update({k: (plain if st["id"] in own else said)(st[k]) for k in ("title", "do", "how", "why") if isinstance(st.get(k), str)})
            if st["part"] in g["parts"]:
                st.update({k: name(st[k]) for k in ("part", "group", "tool") if isinstance(st.get(k), str)})
            if st["operator"].startswith("object.modifier") and "name" in st["args"]:
                st["args"]["name"] = name(st["args"]["name"])
        for a in lesson["assemblies"]:
            for held in (a, *(a.get("sections") or [])):
                held["parts"] = [name(p) if p in g["parts"] else p for p in held["parts"]]
                if held is not a or not set(a["parts"]) <= {name(p) for p in g["parts"]}:        # the chapter of the whole set keeps its name
                    held["title"] = said(held["title"])
        for m in lesson.get("modules") or []:
            m["title"] = (plain if m["step_ids"][0] in own else said)(m["title"])
        for d in lesson["decisions"]:
            for sec in d.get("sections") or []:
                sec["title"] = said(sec["title"])
        g["parts"] = [name(p) for p in g["parts"]]
        g["title"] = title
    part = {st["id"]: st["part"] for st in lesson["steps"]}
    titles = [d["title"] for d in lesson["decisions"]] + [None]
    for d, following in zip(lesson["decisions"], titles[1:]):      # the recaps, with the new names
        for line in d["script"]:
            if line["title"].startswith("Done: "):
                recap = chapter_recap(d["title"], list(dict.fromkeys(re.sub(r"\.\d{3}$", "", part[i]) for i in d["step_ids"])), following)
                line.update(caption=recap[:250], speech=recap[:600])


def _step_for(steps, key):
    """The lesson step an author's text belongs to: the first step of a recorded action,
    or the last change of a saved modifier."""
    if key.startswith("mod:"):
        _, part, name = (key.split(":", 2) + ["", ""])[:3]
        hits = [st for st in steps if st["operator"] == "object.modifier_set" and st.get("part") == part
                and (st.get("args") or {}).get("name") == name]
        return hits[-1] if hits else None
    return next((st for st in steps if str(st.get("rec")) == key), None)


def assemble(lesson_path, outline_path, out_path):
    """Apply a Studio outline file to a written lesson (no Blender needed)."""
    lesson = author_lesson(json.load(open(lesson_path)), json.load(open(outline_path)))
    json.dump(lesson, open(out_path, "w"), indent=1)
    return lesson


def real_parts(steps, names, groups=()):
    """How many parts the finished thing has: its copies count, the pieces that cut and the pieces that are joined do not."""
    plain = lambda n: re.sub(r"\.\d{3}$", "", n)
    title = {p: g["title"] for g in groups or () for p in g["parts"]}        # a STEP file says which pieces make one part
    called = {st["object"]: st["part"] for st in steps}
    used = {called.get(p) for st in steps if st["operator"] == "object.join" for p in st["args"]["parts"]}
    used |= {called.get(v["part"]) for st in steps if st["operator"] == "object.modifier_set"
             for k, v in st["args"]["settings"].items() if k == "object" and isinstance(v, dict)}
    return sum(plain(n) == plain(title[n]) if n in title else n not in used for n in names)


def how_many(n):
    return "We make it part by part. There are %d parts." % n if n > 1 else "We make one part."


def _listing(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def write(blend_out, expect_out, give=(), sections=None, by_place=()):
    import bpy
    text = bpy.data.texts.get(RECORDING_TEXT)
    if text is None:
        raise SystemExit("No exCAMple recording in this .blend")
    data = json.loads(text.as_string())
    _read_modifier_defaults()
    if data.get("order") == "as made":          # from a STEP file: Blender does not always number the edges of a drawn outline the same
        by_place = [st["object"] for st in data["steps"]]
    parts, report, order = convert(data, set(give), set((data.get("start") or {}).keys()), set(by_place))
    objs = {o.name: o for o in bpy.data.objects if o.type in ("MESH", "CURVE")}
    steps, expect = [], {}
    names = scene_parts(order, list(objs), data.get("start") or {})
    cube = next((n for n in names if n in parts and parts[n][0].pop("from_default_cube", False)), None)
    if cube:            # the lesson starts from Blender's default cube, as the author did
        names.remove(cube)
        names.insert(0, cube)
    for name in set(objs) - set(names):
        report[name] = "left out: in the scene before recording, never changed"
    for k, name in enumerate(names):
        obj = objs[name]
        if name in parts and obj.type in ("MESH", "CURVE"):
            steps += parts[name]
            vs, _ = _world_mesh(obj, obj.type == "CURVE")      # a curve as drawn: its tube
            expect[parts[name][0]["object"]] = {"part": name, "count": len(vs),
                                                "lo": [min(v[i] for v in vs) for i in range(3)],
                                                "hi": [max(v[i] for v in vs) for i in range(3)],
                                                "modifiers": [m.type for m in obj.modifiers]}
            continue
        try:
            vs, fs = _world_mesh(obj, True)
        except Exception:
            continue
        if len(vs) < 3 or not fs or len(vs) > 12000 or len(fs) > 12000:
            report[name] = report.get(name, "given") + " (too big to show)"
            continue
        why = report.get(name, "not recorded")
        ident = part_id(order, name) if name in order else "g%d" % (k + 1)
        first = [r for r, rec in enumerate(data.get("steps", [])) if rec.get("object") == name]
        if name in (data.get("shown") or ()):
            why = "No steps for this part yet."
        steps.append({"id": "%s:given" % ident, "seq": first[0] if first else -1, "operator": "object.part_given",
                      "args": {"vertices": vs, "faces": fs, "location": [0.0, 0.0, 0.0]},
                      "select": "none", "mode": "OBJECT", "object": ident, "part": name, "group": name,
                      "title": ("Finished: %s" if name in (data.get("shown") or ()) else "Given: %s") % name, "tool": name if name in (data.get("shown") or ()) else "Shown finished", "given_reason": why})
        if name in parts:
            report[name] = "given: not a mesh"
    for name in parts:      # pieces joined into another part are gone from the scene, but still built
        if name not in objs and any(st["operator"] == "object.join" and part_id(order, name) in st["args"]["parts"]
                                    for sts in parts.values() for st in sts):
            steps += parts[name]
    # the order the author worked in: a copy comes after its source, a join after its pieces
    last = -1
    for st in steps:        # a step made without a record of its own follows the one before it
        if "seq" in st and st["seq"] >= 0:
            st["rec"] = st["seq"]       # the recorded action it comes from: the Studio's key for author edits
        last = st.setdefault("seq", last)
    shown = {n: k for k, n in enumerate(data.get("shown") or ())}        # parts that are only shown: chapter by chapter, not by name
    steps.sort(key=lambda st: (st["seq"], shown.get(st["part"], 0) if st["operator"] == "object.part_given" else 0))
    for st in steps:
        st.pop("seq", None)
    title = os.path.splitext(os.path.basename(bpy.data.filepath))[0] or "Recorded model"
    mm = float(data.get("mm_per_unit") or 0) or None
    lesson = {"format": FORMAT, "title": title, "base": {"kind": "cube" if cube else "empty"}, "unit": "Blender units",
              "steps": steps, "method": "blend-recording",
              "overview": how_many(real_parts(steps, names, data.get("groups"))),
              "project": {"name": title, "parts": sum(1 for v in report.values() if v == "taught"),
                          "generator": "blend-recording"}}
    # a part the file itself keeps hidden, and that cuts another one, is only a tool: the learner hides it too, once it has cut
    lesson["tools"] = [part_id(order, n) for n in parts if n in objs and n in order and (objs[n].hide_get() or objs[n].hide_render)]
    if mm:
        lesson["source_scale"] = {"mm_per_unit": mm}
    if data.get("order") == "as made":          # a set of parts that comes again is copied together
        lesson["steps"] = steps = whole_sets.together(steps, expect, _reads)
    if steps:
        lesson["modular"] = data.get("order") or "recorded"
        if data.get("groups"):                  # a STEP file of several parts: a chapter for each
            lesson["groups"] = data["groups"]
            lesson["decisions"] = part_chapters(steps, data["groups"])
        elif data.get("order") == "as made":      # one part, taken apart by csg_first: each shape is cut or added in turn
            lesson["decisions"] = shape_chapters(steps)
        else:
            lesson["steps"] = steps = design_order(steps, sizes(expect), sections)
            lesson["decisions"] = stage_chapters(steps, sections)
    json.dump(lesson, open(blend_out, "w"))
    json.dump({"expect": expect, "report": report}, open(expect_out, "w"), indent=1)
    print("[recording] wrote %d steps; %s" % (len(steps), json.dumps(report)))


def sizes(expect):
    """Object id -> share of the whole model's size (bounding-box diagonals)."""
    import math
    if not expect:
        return {}
    lo = [min(v["lo"][i] for v in expect.values()) for i in range(3)]
    hi = [max(v["hi"][i] for v in expect.values()) for i in range(3)]
    whole = math.dist(lo, hi) or 1.0
    return {k: math.dist(v["lo"], v["hi"]) / whole for k, v in expect.items()}


# ------------------------------------------------------------- outside Blender
def check(compiled_path, expect_path, lesson_path=None):
    """Parts whose compiled final shape differs from the recording (names). A cylinder drawn on a face may stand turned
    about its own middle (lesson_path): a nut's corners then lie elsewhere on the same circle."""
    compiled = json.load(open(compiled_path))
    expect = json.load(open(expect_path))["expect"]
    last, turned = {}, {}
    for st in json.load(open(lesson_path))["steps"] if lesson_path else ():
        if st["operator"] == "object.primitive_draw" and st["args"]["kind"] == "cylinder":
            p = st["args"]["params"]
            turned[st["object"]] = p["radius"] * (1 - math.cos(math.pi / p["vertices"])) * 1.05
    for st in compiled["steps"]:
        for p in st.get("placements") or []:
            last[p["id"]] = p
        f = (st.get("frames") or [None])[-1]
        if st.get("mode") != "OBJECT" and f and st.get("object"):
            last[st["object"]] = {"id": st["object"], "frame": f}
    copied = {ob for st in compiled["steps"] if st.get("operator") == "object.duplicate" for ob in (st.get("object"), *(w["object"] for w in st["args"].get("with") or ()))}
    cut = set()
    for st in compiled["steps"]:
        if st.get("operator") == "object.modifier_add" and st["args"].get("type") == "BOOLEAN" or st.get("operator") == "object.duplicate" and st["args"].get("source") in cut:
            cut.add(st.get("object"))
    bad = {}
    for ob_id, want in expect.items():
        got = last.get(ob_id)
        if got is None:
            bad[want["part"]] = "missing"
            continue
        if "frame" in got:
            vs = got["frame"].get("vertices") or got["frame"].get("v") or []
            got = {"count": len(vs), "lo": [min(v[i] for v in vs) for i in range(3)] if vs else [0] * 3,
                   "hi": [max(v[i] for v in vs) for i in range(3)] if vs else [0] * 3}
        span = max(h - l for l, h in zip(want["lo"], want["hi"])) or 1.0
        off = max(max(abs(a - b) for a, b in zip(got["lo"], want["lo"])),
                  max(abs(a - b) for a, b in zip(got["hi"], want["hi"])))
        # an applied Boolean may leave a corner or two more or less, also in a small part (the 14 pins of a display); a copy that stands turned shows it at another side
        near = 5 * TOL if ob_id in copied else TOL
        if abs(got["count"] - want["count"]) > max(.01 * want["count"], 2 if ob_id in cut and want["count"] >= 24 else 0) or off > near * max(span, 1.0) + turned.get(ob_id, 0):
            bad[want["part"]] = "count %s/%s, off %.4f" % (got["count"], want["count"], off)
    return bad


def _compile(blender, spec, output):
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src")
    cli = os.path.join(src, "native_tutorial", "tutorial", "compiler", "compiler_cli.py")
    if os.path.exists(output):
        os.remove(output)       # never check a stale compile
    r = subprocess.run([blender, "-b", "-t", "1", "--factory-startup", "--python-exit-code", "1", "--python", cli, "--",
                        "--spec", spec, "--output", output], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(output):
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise RuntimeError("compile failed")


def _script(blender, *args, blend=()):
    return subprocess.run([blender, "-b", "-t", "1", "--factory-startup", *blend, "--python", os.path.abspath(__file__), "--", *args],
                          capture_output=True, text=True)


def with_joined(steps, names):
    """these parts and the ones joined into them, which are no longer there at the end to be checked"""
    called = {st["object"]: st["part"] for st in steps}
    return [*names, *(called[p] for st in steps if st["operator"] == "object.join" and st["part"] in names for p in st["args"]["parts"])]


def run(blend, out_dir, blender, sections="", outline=None):
    """X.lesson.json: the recorded steps, with the places where each part can be drawn; the Studio sends it back with the
    author's outline. X.placed.lesson.json: the lesson a learner gets (author_lesson), compiled as X.compiled.json."""
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.join(out_dir, os.path.splitext(os.path.basename(blend))[0])
    raw, placed, done, want = (stem + e for e in (".lesson.json", ".placed.lesson.json", ".compiled.json", ".expect.json"))
    give, by_place = [], []
    for attempt in range(5):
        w = _script(blender, "write", raw, want, ",".join(give), os.path.abspath(sections) if sections else "", ",".join(by_place),
                    blend=("--disable-autoexec", blend))
        print("\n".join(l for l in w.stdout.splitlines() if l.startswith("[recording]")))
        if "[recording] wrote" not in w.stdout:
            print(w.stdout[-3000:], w.stderr[-3000:])
            raise SystemExit("writing the lesson failed")
        try:
            _compile(blender, raw, done)
        except RuntimeError as exc:
            raise SystemExit(str(exc))
        bad = check(done, want)
        print("[recording] attempt %d: differs %s" % (attempt + 1, json.dumps(bad)))
        if not bad:
            break
        give += [name for name in bad if name in by_place]
        by_place += [name for name in with_joined(json.load(open(raw))["steps"], bad) if name not in by_place]
    else:
        raise SystemExit("could not prove every part")
    order = json.load(open(outline)) if outline else None
    _script(blender, "places", raw, done)
    lesson = json.load(open(raw))
    if not lesson.get("places"):
        print("[recording] no places measured: the parts are made as recorded")
    for attempt in range(4):
        try:
            json.dump(author_lesson(lesson, order), open(placed, "w"))
            _compile(blender, placed, done)
            bad = check(done, want, placed)
        except (RuntimeError, ValueError) as exc:
            print("[recording] placing failed: %s" % exc)
            bad = {"*": str(exc)}
        print("[recording] placing %d: differs %s" % (attempt + 1, json.dumps(bad)))
        if not bad or not lesson.get("places"):
            break
        parts, names = lesson["places"]["parts"], {st["object"]: st["part"] for st in lesson["steps"]}
        for ob in [ob for ob in parts if names[ob] in bad]:
            if parts[ob]["spots"]:
                parts[ob]["spots"] = []         # beside the model it keeps its own axes
            else:
                del parts[ob]                   # made as recorded
        if "*" in bad or attempt == 2:
            del lesson["places"]
        json.dump(lesson, open(raw, "w"))
    return stem


def _catalog():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, "..", "..", "src", "native_tutorial", "tutorial", "tool_catalog.json"),
              os.path.join(here, "tool_catalog.json")):
        if os.path.exists(p):
            return json.load(open(p))["tools"]
    return {}


CATALOG = _catalog()

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if argv[0] == "write":
        write(argv[1], argv[2], [g for g in (argv[3] if len(argv) > 3 else "").split(",") if g],
              json.load(open(argv[4])) if len(argv) > 4 and argv[4] else None,
              [g for g in (argv[5] if len(argv) > 5 else "").split(",") if g])
    elif argv[0] == "assemble":        # assemble LESSON OUTLINE OUT
        assemble(argv[1], argv[2], argv[3])
    elif argv[0] == "places":          # places LESSON COMPILED (in Blender): adds "places" to the lesson
        lesson = json.load(open(argv[1]))
        lesson["places"] = place_parts.measure(lesson, json.load(open(argv[2])))
        json.dump(lesson, open(argv[1], "w"))
    elif argv[0] == "check":
        print(json.dumps(check(argv[1], argv[2]), indent=1))
    elif argv[0] == "run":
        rest = argv[4:]
        outline = rest[rest.index("--outline") + 1] if "--outline" in rest else None
        rest = [a for k, a in enumerate(rest) if a != "--outline" and (k == 0 or rest[k - 1] != "--outline")]
        run(argv[1], argv[2], argv[3], rest[0] if rest else "", outline)
