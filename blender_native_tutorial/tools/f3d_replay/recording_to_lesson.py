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
`run` does all of it and gives the parts that differ: python3 recording_to_lesson.py run X.blend OUT_DIR BLENDER
"""
import json
import math
import os
import subprocess
import sys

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
               "title": "Add a %s modifier" % title, "tool": "Add Modifier"}
        # fields already changed when the recorder first saw the modifier: taught as a
        # second step, the way a learner fills the panel after adding it
        default = MODIFIER_DEFAULTS.get(mod["type"]) or {}
        changed = {k: v for k, v in (mod.get("settings") or {}).items() if k in default and v != default[k]}
        settings = _modifier_settings(mod["type"], changed, ids) if changed else {}
        if not settings:
            return add
        return [add, {**st, "id": st["id"] + "s", "operator": "object.modifier_set",
                      "args": {"name": mod["name"], "settings": settings},
                      "title": "Set the %s modifier" % mod["name"], "tool": "Modifier"}]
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
    if before.get("all"):
        return {"VERT": "all_verts", "EDGE": "all_edges", "FACE": "all_faces"}[mode]
    ids = (rec.get("before_indices") or {}).get({"VERT": "verts", "EDGE": "edges", "FACE": "faces"}[mode])
    if not ids:
        raise Unsupported("a selection without its element numbers")
    sel = {"indices": [int(i) for i in ids], "mode": mode}
    if len(ids) == 1 and before.get("center"):
        sel["center"] = before["center"]
    return sel


def _edit_step(rec, base):
    op, props = rec["op"], rec.get("props") or {}
    macros = rec.get("macros") or []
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
            raise Unsupported("an extrude that did not move")
        n = (rec.get("before") or {}).get("normal")
        u = [x / d for x in w]
        dot = sum(a * b for a, b in zip(u, n)) if n else 0.0
        if abs(dot) > 0.999:      # along the face's normal: out of the part (+) or into it (-)
            u, d = list(n), d if dot > 0 else -d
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
        v, e, k = mesh.get("v") or [], mesh.get("e") or [], a["edge_index"]
        if 2 * k + 1 < len(e):      # where the edge is, in case the player's mesh numbers its edges another way
            i, j = e[2 * k], e[2 * k + 1]
            if 3 * max(i, j) + 2 < len(v):
                a["edge_center"] = [_r((v[3 * i + c] + v[3 * j + c]) / 2) for c in range(3)]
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
    title = {"mesh.spin": "Spin (Mesh ▸ Spin)", "mesh.subdivide": "Subdivide", "mesh.bevel": "Bevel (Ctrl+B)"}.get(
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
            "title": "Add a %s (Shift+A) for the %s" % (name, part)}


def _object_transform(rec, base):
    op, props = rec["op"], rec.get("props") or {}
    local = props.get("orient_type") == "LOCAL"      # G Z Z: along the part's own axis
    _check_plain({k: v for k, v in props.items() if not (local and k == "orient_matrix")})
    kind = op.split(".")[1]
    if kind == "rotate":
        v, axis = _r(props.get("value", 0.0)), props.get("orient_axis", "Z")
        t = "Rotate the %s %s° around %s (R)" % (base["part"], format(math.degrees(v), ".4g"), axis)
    else:
        v, axis = _r(props.get("value")), "Z"
        t = ("Move the %s (G)" if kind == "translate" else "Scale the %s (S)") % base["part"]
    args = {"transform": kind, "value": v, "orient_axis": axis, "location": [0.0, 0.0, 0.0]}
    if local:
        args["orient"] = "LOCAL"
    return {**base, "operator": "object.transform", "args": args,
            "select": "none", "mode": "OBJECT", "title": t}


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
    if orient == "GLOBAL" and m is not None and not _identity(m):
        raise Unsupported("a copy moved along a turned view")
    linked = rec["op"] == "object.duplicate_move_linked"
    return {**base, "operator": "object.duplicate", "select": "none", "mode": "OBJECT",
            "args": {"source": ids[source], "linked": linked, "value": _r(mp.get("value") or [0.0, 0.0, 0.0]),
                     "orient": orient},
            "title": "Copy the %s (%s)" % (source, "Alt+D" if linked else "Shift+D"),
            "tool": "Duplicate Linked" if linked else "Duplicate"}


def _default_cube(rec):
    """The author starts by editing Blender's default cube (2 m, at the origin)."""
    b = rec.get("before") or {}
    return (rec.get("mode") == "EDIT" and b.get("verts") == 8 and b.get("faces") == 6
            and b.get("bounds") == [[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]])


def part_id(order, name):
    """A part's id in the lesson: its place in the recording (p1, p2 ...)."""
    return "p%d" % (order.index(name) + 1)


def convert(data, give=(), start=()):
    """(steps, report): lesson steps for every part, in the order the author
    built them; parts with a tool the player cannot replay are listed in report."""
    by_part = {}
    for seq, rec in enumerate(data.get("steps", [])):
        by_part.setdefault(rec.get("object"), []).append(dict(rec, seq=seq))
    out, report, part_mods = {}, {}, {}
    # every recorded object's id, taught or given, so a modifier can name another part
    ids = {name: part_id(list(by_part), name) for name in by_part}
    first = next(iter(by_part), None)
    base_cube = first if first and _default_cube(by_part[first][0]) else None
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
                    if not steps:
                        raise Unsupported("a modifier on a part that does not start with Add")
                    st = _modifier_step(rec, base, ids, mods)
                    steps += st if isinstance(st, list) else [st] if st is not None else []
                    prev_edit = False
                    continue
                if rec.get("mode") == "OBJECT":
                    prev_edit = False
                    if op.startswith("mesh.primitive_") and k == 0:
                        steps.append(dict(_primitive(rec, ob_id, name, [0.0, 0.0, 0.0]), seq=rec["seq"]))
                    elif op in ("object.duplicate_move", "object.duplicate_move_linked") and k == 0:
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
                                      "title": "Apply the scale (Ctrl+A)"})
                    else:
                        raise Unsupported(op)
                elif rec.get("mode") == "EDIT":
                    if not steps and name != base_cube:
                        raise Unsupported("a part that does not start with Add or a copy")
                    sel = _selector(rec, prev_edit)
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


def chapters(steps, sections=None):
    """One tutorial, one chapter per part (user decision 2026-12-18: many
    small design stages, each adding one part to the engine, so the cards'
    pictures grow step by step). sections: [{"title", "first"}] name the
    groups (the V8's nine recording batches); a chapter's title is
    "<section> · <part>", and the first chapter of a section says what the
    section builds. A part met again later (a modifier on it) stays in the
    chapter of the moment."""
    from collections import Counter
    starts = {sec["first"]: sec["title"] for sec in sections or ()}
    out, opened, section = [], set(), None
    groups = []                               # (section title, [chapter indexes])
    for st in steps:
        name = st["part"]
        if not out or name not in opened:
            opened.add(name)
            if name in starts or (sections and section is None):
                section = starts.get(name) or sections[0]["title"]
                groups.append((section, []))
            given = st["operator"] == "object.part_given"
            label = ("Given: %s" % name) if given else name
            title = "%s · %s" % (section, label) if section else label
            out.append({"title": title, "part": name, "given": given, "steps": [], "section": len(groups) - 1})
            if groups:
                groups[-1][1].append(len(out) - 1)
        out[-1]["steps"].append(st)
    result = []
    for n, c in enumerate(out):
        if groups and groups[c["section"]][1][0] == n:
            sec, members = groups[c["section"]]
            built = [out[m]["part"] for m in members if not out[m]["given"]]
            given = [out[m]["part"] for m in members if out[m]["given"]]
            speech = "Section %d of %d: %s. " % (c["section"] + 1, len(groups), sec)
            if built:
                speech += "We build %s." % _listing(built)
            if given:
                speech += " %s shown finished." % (_listing(given) + (" is" if len(given) == 1 else " are"))
        else:
            speech = ("%s is shown finished." if c["given"] else "Now the %s.") % c["part"]
        used = Counter(st.get("tool") or st["operator"] for st in c["steps"])
        result.append({"id": "c%d" % (n + 1), "title": c["title"][:120],
                       "reasoning": ("Part: %s. Blender: %d operations (%s)." % (
                           c["part"], len(c["steps"]),
                           ", ".join("%d× %s" % (v, t) for t, v in used.most_common())))[:1800],
                       "source": "rule-generated", "step_ids": [st["id"] for st in c["steps"]],
                       "script": [{"step_id": c["steps"][0]["id"], "phase": "TOOL", "target": "overview",
                                   "title": c["title"][:120], "caption": "", "speech": speech.strip()[:600],
                                   "confirm": False}]})
    return result


def _listing(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def write(blend_out, expect_out, give=(), sections=None):
    import bpy
    text = bpy.data.texts.get(RECORDING_TEXT)
    if text is None:
        raise SystemExit("No exCAMple recording in this .blend")
    data = json.loads(text.as_string())
    _read_modifier_defaults()
    parts, report, order = convert(data, set(give), set((data.get("start") or {}).keys()))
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
        if name in parts and obj.type == "MESH":
            steps += parts[name]
            vs, _ = _world_mesh(obj, False)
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
        steps.append({"id": "%s:given" % ident, "seq": first[0] if first else -1, "operator": "object.part_given",
                      "args": {"vertices": vs, "faces": fs, "location": [0.0, 0.0, 0.0]},
                      "select": "none", "mode": "OBJECT", "object": ident, "part": name, "group": name,
                      "title": "Given: %s" % name, "tool": "Shown finished", "given_reason": why})
        if name in parts:
            report[name] = "given: not a mesh"
    for name in parts:      # pieces joined into another part are gone from the scene, but still built
        if name not in objs and any(st["operator"] == "object.join" and part_id(order, name) in st["args"]["parts"]
                                    for sts in parts.values() for st in sts):
            steps += parts[name]
    # the order the author worked in: a copy comes after its source, a join after its pieces
    last = -1
    for st in steps:        # a step made without a record of its own follows the one before it
        last = st.setdefault("seq", last)
    steps.sort(key=lambda st: st["seq"])
    for st in steps:
        st.pop("seq", None)
    title = os.path.splitext(os.path.basename(bpy.data.filepath))[0] or "Recorded model"
    mm = float(data.get("mm_per_unit") or 0) or None
    lesson = {"format": FORMAT, "title": title, "base": {"kind": "cube" if cube else "empty"}, "unit": "Blender units",
              "steps": steps, "method": "blend-recording",
              "overview": "Build %s in Blender the way it was recorded: %d parts, %d operations." % (
                  title, len(names), len(steps)),
              "project": {"name": title, "parts": sum(1 for v in report.values() if v == "taught"),
                          "generator": "blend-recording"}}
    if mm:
        lesson["source_scale"] = {"mm_per_unit": mm}
    if steps:
        lesson["decisions"] = chapters(steps, sections)
    json.dump(lesson, open(blend_out, "w"), indent=1)
    json.dump({"expect": expect, "report": report}, open(expect_out, "w"), indent=1)
    print("[recording] wrote %d steps; %s" % (len(steps), json.dumps(report)))


# ------------------------------------------------------------- outside Blender
def check(compiled_path, expect_path):
    """Parts whose compiled final shape differs from the recording (names)."""
    compiled = json.load(open(compiled_path))
    expect = json.load(open(expect_path))["expect"]
    last = {}
    for st in compiled["steps"]:
        for p in st.get("placements") or []:
            last[p["id"]] = p
        f = (st.get("frames") or [None])[-1]
        if st.get("mode") != "OBJECT" and f and st.get("object"):
            last[st["object"]] = {"id": st["object"], "frame": f}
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
        if got["count"] != want["count"] or off > TOL * max(span, 1.0):
            bad[want["part"]] = "count %s/%s, off %.4f" % (got["count"], want["count"], off)
    return bad


def run(blend, out_dir, blender, sections=""):
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "..", "..", "src")
    cli = os.path.join(src, "native_tutorial", "tutorial", "compiler", "compiler_cli.py")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.join(out_dir, os.path.splitext(os.path.basename(blend))[0])
    give = []
    for attempt in range(4):
        w = subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", blend, "--python",
                            os.path.abspath(__file__), "--", "write", stem + ".lesson.json", stem + ".expect.json",
                            ",".join(give), os.path.abspath(sections) if sections else ""],
                           capture_output=True, text=True)
        print("\n".join(l for l in w.stdout.splitlines() if l.startswith("[recording]")))
        if "[recording] wrote" not in w.stdout:
            print(w.stdout[-3000:], w.stderr[-3000:])
            raise SystemExit("writing the lesson failed")
        if os.path.exists(stem + ".compiled.json"):
            os.remove(stem + ".compiled.json")      # never check a stale compile
        r = subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", cli, "--",
                            "--spec", stem + ".lesson.json", "--output", stem + ".compiled.json"],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(stem + ".compiled.json"):
            print(r.stdout[-3000:], r.stderr[-3000:])
            raise SystemExit("compile failed")
        bad = check(stem + ".compiled.json", stem + ".expect.json")
        print("[recording] attempt %d: differs %s" % (attempt + 1, json.dumps(bad)))
        if not bad:
            return stem
        give += list(bad)
    raise SystemExit("could not prove every part")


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
              json.load(open(argv[4])) if len(argv) > 4 and argv[4] else None)
    elif argv[0] == "check":
        print(json.dumps(check(argv[1], argv[2]), indent=1))
    elif argv[0] == "run":
        run(argv[1], argv[2], argv[3], argv[4] if len(argv) > 4 else "")
