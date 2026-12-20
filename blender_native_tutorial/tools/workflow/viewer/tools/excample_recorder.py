"""exCAMple Recorder: records how a model is built, so exCAMple can teach it.

Install in Blender (Edit ▸ Preferences ▸ Add-ons ▸ Install from Disk), then in
the 3D View sidebar (N) open the exCAMple tab and press Start recording.
Model as usual. Each finished tool (Extrude, Inset, Loop Cut, Bevel, Move,
Add Cube, Apply modifier...) is stored with its settings, the selection it
acted on and the shape after it. Curves are recorded too: their control
points, and the bevel or extrusion typed in Properties ▸ Object Data, which
becomes a step of its own. Undo removes the undone step. The recording
is saved inside the .blend file (Text "excample_recording.json") when the
file is saved; upload that .blend to the exCAMple Studio.

The recorder only reads: it never changes the model, the selection or Undo.
"""
import hashlib
import json

import bmesh
import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

bl_info = {
    "name": "exCAMple Recorder",
    "author": "exCAMple",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "3D View ▸ Sidebar ▸ exCAMple",
    "description": "Records modeling steps into the .blend file so exCAMple can teach them",
    "category": "3D View",
}

TEXT = "excample_recording.json"
FORMAT = "excample.blend-recording.v1"
# Tools that do not build anything: views, files, undo, and selection (which is
# stored with the next step instead).
SKIP_PREFIXES = ("view3d.view", "view3d.zoom", "view3d.rotate", "view3d.move", "view3d.dolly", "view3d.navigate",
                 "view3d.localview", "view3d.toggle", "view3d.snap_cursor", "view3d.cursor3d", "screen.", "wm.",
                 "ed.", "outliner.", "buttons.", "file.", "info.", "text.", "image.", "node.", "preferences.",
                 "object.mode_set", "object.editmode_toggle", "mesh.select_mode", "object.hide", "mesh.hide",
                 "mesh.reveal", "object.modifier_move", "object.modifier_set_active", "excample.")
MAX_SNAPSHOT_VERTICES = 60_000
MAX_INDEXED = 20_000      # selections of meshes up to this size are stored element by element
# Modal handlers that are always running and are not a tool in progress.
IDLE_MODALS = {"UI_OT_reports_to_textbox", "WM_OT_splash", "VIEW3D_OT_navigate", "SCREEN_OT_info_log_show"}

_state = {"last": None, "selection": {}, "modifiers": {}, "redo": [], "names": {}, "active": None}
_busy = [False]


def _recording():
    if "data" not in _state:
        text = bpy.data.texts.get(TEXT)
        data = None
        if text is not None:
            try:
                data = json.loads(text.as_string())
            except ValueError:
                data = None
        _state["data"] = data if isinstance(data, dict) and data.get("format") == FORMAT else \
            {"format": FORMAT, "recording": False, "start": {}, "steps": []}
    return _state["data"]


def _python_name(bl_idname):
    if "_OT_" in bl_idname:
        head, tail = bl_idname.split("_OT_", 1)
        return head.lower() + "." + tail
    return bl_idname


def _plain(value):
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if hasattr(value, "bl_rna"):
        return getattr(value, "name", None)
    try:
        return [_plain(item) for item in value]
    except TypeError:
        return str(value)


def _settings_of(op):
    """(object holding the values, their definitions). A tool with a setting
    that is itself named 'properties' (Apply ▸ Scale has one) hides its
    settings behind it: then they are read from the tool one by one."""
    properties = op.properties
    if hasattr(properties, "bl_rna"):
        return properties, properties.bl_rna.properties
    module, _, name = _python_name(op.bl_idname).partition(".")
    try:
        return op, getattr(getattr(bpy.ops, module), name).get_rna_type().properties
    except (AttributeError, KeyError):
        return None, ()


def _changed_props(op):
    """Settings that differ from the tool's defaults (what the author typed or dragged)."""
    out = {}
    properties, definitions = _settings_of(op)
    if properties is None:
        return out
    for prop in definitions:
        key = prop.identifier
        if key == "rna_type" or prop.type in {"POINTER", "COLLECTION"}:
            continue
        value = getattr(properties, key, None)
        if getattr(prop, "is_array", False):
            default = list(prop.default_array)
            same = len(default) == len(value) and all(
                (abs(a - b) < 1e-6 if isinstance(a, float) else a == b) for a, b in zip(value, default))
        elif prop.type == "ENUM" and prop.is_enum_flag:
            same = set(value) == set(prop.default_flag)
        else:
            default = prop.default
            same = abs(value - default) < 1e-6 if isinstance(value, float) else value == default
        if not same:
            out[key] = _plain(value)
    return out


def _operator_record(op):
    record = {"op": _python_name(op.bl_idname), "label": op.name, "props": _changed_props(op)}
    macros = [{"op": _python_name(m.bl_idname), "props": _changed_props(m)} for m in op.macros]
    if macros:
        record["macros"] = macros
    return record


def _selected_edges(obj):
    """Selected edges as vertex-index pairs, drawn as lines in the step's
    picture (a Loop Cut's new loops lie flat on the faces and are otherwise
    invisible there)."""
    if obj.mode == "EDIT":
        bm = bmesh.from_edit_mesh(obj.data)
        return [v.index for e in bm.edges if e.select for v in e.verts]
    return [i for e in obj.data.edges if e.select for i in e.vertices]


CURVE_SETTINGS = ("bevel_depth", "bevel_resolution", "extrude", "offset", "resolution_u", "use_fill_caps",
                  "fill_mode", "bevel_mode", "dimensions")


def _curve_points(obj):
    """Control points in world space with their selection, spline by spline."""
    matrix = obj.matrix_world
    out = []
    for spline in obj.data.splines:
        points = spline.bezier_points if spline.type == "BEZIER" else spline.points
        out.append({"type": spline.type, "cyclic": spline.use_cyclic_u, "points": [
            [round(c, 5) for c in matrix @ Vector(p.co[:3])] +
            [bool(p.select_control_point if spline.type == "BEZIER" else p.select)] for p in points]})
    return out


def _curve_settings(obj):
    data = obj.data
    return {key: _plain(getattr(data, key)) for key in CURVE_SETTINGS if hasattr(data, key)}


def _curve_snapshot(obj):
    """A curve is drawn as Blender shows it (with its bevel or extrusion), and
    keeps its control points so a tutorial can say which point was picked."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    try:
        mesh = evaluated.to_mesh()
    except RuntimeError:
        return None
    try:
        if mesh is None:
            return None
        if len(mesh.vertices) > MAX_SNAPSHOT_VERTICES:
            return {"too_big": True, "vertices": len(mesh.vertices)}
        mesh.calc_loop_triangles()
        matrix = obj.matrix_world
        flat = [round(c, 5) for v in mesh.vertices for c in matrix @ v.co]
        tris = [i for t in mesh.loop_triangles for i in t.vertices]
        edges = [] if tris else [i for e in mesh.edges for i in e.vertices]
    finally:
        evaluated.to_mesh_clear()
    points, settings = _curve_points(obj), _curve_settings(obj)
    return {"v": flat, "t": tris, "s": [], "e": edges, "curve": {"splines": points, "settings": settings},
            "hash": hashlib.md5(json.dumps([flat, tris, edges, points, settings]).encode()).hexdigest()}


def _snapshot(obj):
    """Base mesh (no modifiers) in world space, its triangles, the selected
    triangles and a hash of the shape."""
    if obj is not None and obj.type == "CURVE":
        return _curve_snapshot(obj)
    if obj is None or obj.type != "MESH":
        return None
    matrix = obj.matrix_world
    if obj.mode == "EDIT":
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.index_update()
        bm.faces.index_update()
        if len(bm.verts) > MAX_SNAPSHOT_VERTICES:
            return {"too_big": True, "vertices": len(bm.verts)}
        coords = [matrix @ v.co for v in bm.verts]
        loops = bm.calc_loop_triangles()
        tris = [[l.vert.index for l in tri] for tri in loops]
        tri_faces = [tri[0].face for tri in loops]
    else:
        mesh = obj.data
        if len(mesh.vertices) > MAX_SNAPSHOT_VERTICES:
            return {"too_big": True, "vertices": len(mesh.vertices)}
        mesh.calc_loop_triangles()
        coords = [matrix @ v.co for v in mesh.vertices]
        tris = [list(t.vertices) for t in mesh.loop_triangles]
        tri_faces = [mesh.polygons[t.polygon_index] for t in mesh.loop_triangles]
    flat = [round(c, 5) for co in coords for c in co]
    return {"v": flat, "t": [i for tri in tris for i in tri],
            "s": [k for k, face in enumerate(tri_faces) if face.select],
            # an object with no faces (a circle, a curve-like ring) is drawn by all its edges
            "e": _selected_edges(obj) if tris else _all_edges(obj),
            "hash": hashlib.md5(json.dumps([flat, tris]).encode()).hexdigest()}


def _modifier_settings(obj):
    out = {}
    for modifier in getattr(obj, "modifiers", ()):
        values = {}
        for prop in modifier.bl_rna.properties:
            if prop.identifier in {"rna_type", "name"} or prop.type == "COLLECTION" or prop.is_readonly:
                continue
            values[prop.identifier] = _plain(getattr(modifier, prop.identifier, None))
        out[modifier.name] = {"type": modifier.type, "settings": values}
    return out


def _selection(obj):
    """What is selected now: counts, the selected faces' average normal, and
    whether everything is selected. Cheap enough to run on every update."""
    if obj is not None and obj.type == "CURVE":
        splines = _curve_points(obj)
        picked = [(s, i) for s, spline in enumerate(splines) for i, p in enumerate(spline["points"]) if p[3]]
        total = sum(len(spline["points"]) for spline in splines)
        return {"selected": {"points": [[s, i] for s, i in picked], "total": total,
                             "all": total > 0 and len(picked) == total, "splines": splines},
                "select_mode": ["POINT"]}
    if obj is None or obj.type != "MESH":
        return None
    rotation = obj.matrix_world.to_3x3()
    if obj.mode == "EDIT":
        bm = bmesh.from_edit_mesh(obj.data)
        items = (bm.verts, bm.edges, bm.faces)
        select_mode = sorted(bm.select_mode)
    else:
        items = (obj.data.vertices, obj.data.edges, obj.data.polygons)
        select_mode = []
    verts, edges, faces = ([x for x in group if x.select] for group in items)
    normal = None
    if faces:
        avg = rotation @ sum((f.normal for f in faces), faces[0].normal * 0)
        if avg.length > 1e-9:
            normal = [round(c, 4) for c in avg.normalized()]
    # Where the selection sits inside the object (world space), so a tutorial
    # can say "the top face on the left" when two faces point the same way.
    center = bounds = box = None
    if verts and len(verts) <= MAX_SNAPSHOT_VERTICES:
        matrix = obj.matrix_world
        world = [matrix @ Vector(corner) for corner in obj.bound_box]
        bounds = [[round(min(p[i] for p in world), 5) for i in range(3)],
                  [round(max(p[i] for p in world), 5) for i in range(3)]]
        picked = [matrix @ v.co for v in verts]
        center = [round(sum(p[i] for p in picked) / len(picked), 5) for i in range(3)]
        box = [[round(min(p[i] for p in picked), 5) for i in range(3)],
               [round(max(p[i] for p in picked), 5) for i in range(3)]]
    out = {"selected": {"verts": len(verts), "edges": len(edges), "faces": len(faces), "normal": normal,
                        "all": len(verts) == len(items[0]) and len(verts) > 0,
                        # every face too? Every other face of a tube touches every point (gear teeth)
                        "all_faces": len(faces) == len(items[2]),
                        "center": center, "bounds": bounds, "box": box},
           "select_mode": select_mode}
    if obj.mode == "EDIT" and len(items[0]) <= MAX_INDEXED:
        # exactly which elements: a player lesson re-runs the tool on the same selection
        for group in items:
            group.index_update()
        out["indices"] = {"verts": [v.index for v in verts], "edges": [e.index for e in edges],
                          "faces": [f.index for f in faces]}
    return out


def _active_element(obj):
    """The face, edge or vertex the author clicked last (Blender's active
    element), in world space: where it is and which way it faces or runs."""
    if obj.type != "MESH":
        return None
    bm = bmesh.from_edit_mesh(obj.data)
    item = bm.select_history.active
    if item is None:
        return None
    matrix, rotation = obj.matrix_world, obj.matrix_world.to_3x3()
    if isinstance(item, bmesh.types.BMFace):
        n = (rotation @ item.normal).normalized()
        return {"type": "FACE", "center": [round(c, 5) for c in matrix @ item.calc_center_median()],
                "normal": [round(c, 4) for c in n]}
    if isinstance(item, bmesh.types.BMEdge):
        a, b = (matrix @ v.co for v in item.verts)
        d = (b - a).normalized() if (b - a).length > 1e-9 else b - a
        return {"type": "EDGE", "center": [round(c, 5) for c in (a + b) / 2], "dir": [round(c, 4) for c in d]}
    return {"type": "VERT", "center": [round(c, 5) for c in matrix @ item.co]}


def _all_edges(obj):
    if obj.mode == "EDIT":
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.index_update()
        return [v.index for e in bm.edges for v in e.verts]
    return [i for e in obj.data.edges for i in e.vertices]


def _follow_renames():
    """An object renamed while recording (F2) keeps its recorded steps: they
    are moved to the new name. Objects are told apart by session_uid, which
    stays the same through renames and Undo."""
    data = _recording()
    names = _state["names"]
    present = {getattr(obj, "session_uid", None) for obj in bpy.data.objects}
    for uid in [uid for uid in names if uid not in present]:
        # gone: joined into another object (Ctrl+J) or deleted
        _state.setdefault("gone", []).append(names.pop(uid))
    for obj in bpy.data.objects:
        uid = getattr(obj, "session_uid", None)
        if uid is None:
            continue
        old = names.get(uid)
        names[uid] = obj.name
        if old is None or old == obj.name:
            continue
        for step in data["steps"]:
            for key in ("object", "source"):
                if step.get(key) == old:
                    step[key] = obj.name
        for table in (data["start"], _state["selection"], _state["modifiers"]):
            if old in table and obj.name not in table:
                table[obj.name] = table.pop(old)
        for key in ("active", "previous"):
            if _state.get(key) == old:
                _state[key] = obj.name


def _mid_tool(obj):
    """True while a tool has already changed the mesh but is not reported yet
    (Extrude or Shift+D still moving): its selection is the new geometry, not
    the one the author picked, so the earlier selection is kept."""
    if obj.type != "MESH" or obj.mode != "EDIT":
        return False
    data = _recording()
    known = [s["after"] for s in data.get("steps", []) if s.get("object") == obj.name and s.get("after")]
    shape = known[-1] if known else (data.get("start") or {}).get(obj.name)
    if not shape or not shape.get("v"):
        return False
    return len(bmesh.from_edit_mesh(obj.data).verts) != len(shape["v"]) // 3


def _remember(obj):
    """Selection and modifier settings as they are now, before the next tool."""
    if obj is None:
        return
    if _state.get("active") != obj.name:
        _state["previous"], _state["active"] = _state.get("active"), obj.name
    selection = _selection(obj)
    if selection and not _mid_tool(obj):
        _state["selection"][obj.name] = selection
    _state["modifiers"][obj.name] = _modifier_settings(obj)
    if obj.type == "CURVE":
        _state.setdefault("curve", {})[obj.name] = _curve_settings(obj)


def _signature(op):
    return (op.as_pointer(), op.bl_idname, json.dumps(_operator_record(op), sort_keys=True, default=str))


@persistent
def _on_update(scene, depsgraph):
    data = _recording()
    if not data.get("recording") or _busy[0]:
        return
    _busy[0] = True
    try:
        _follow_renames()
        context = bpy.context
        obj = context.view_layer.objects.active if context.view_layer else None
        ops = context.window_manager.operators
        op = ops[-1] if len(ops) else None
        signature = _signature(op) if op is not None else None
        last = _state["last"]
        if op is None or signature == last:
            _curve_settings_step(data, obj)
            _modifier_settings_step(data, obj)
            # While a tool is still being dragged its preview is not the
            # selection the author started from: keep the earlier one.
            if not any(getattr(w, "modal_operators", ()) and any(
                    m.bl_idname not in IDLE_MODALS for m in w.modal_operators)
                    for w in context.window_manager.windows):
                _remember(obj)
            return
        _state["last"] = signature
        name = _python_name(op.bl_idname)
        if name.startswith(SKIP_PREFIXES) or "select" in name.split(".", 1)[1]:
            if "select" in name.split(".", 1)[1] or name == "mesh.select_mode":
                _state["reselected"] = True
            _remember(obj)
            if not name.startswith(SKIP_PREFIXES) and obj is not None and obj.mode == "EDIT":
                # How the author selected (click, Alt+click loop, L, Ctrl+Numpad +, Shift+G …),
                # taught with the next tool.
                now = _state["selection"].get(obj.name, {})
                _state.setdefault("picks", []).append({
                    "op": name, "label": op.name, "props": _changed_props(op), "object": obj.name,
                    "selected": now.get("selected"), "select_mode": now.get("select_mode"),
                    "active": _active_element(obj)})
            return
        record = _operator_record(op)
        before = _state["selection"].get(obj.name if obj else "", {})
        previous = [s for s in data["steps"] if s.get("object") == (obj.name if obj else None) and s.get("after")]
        before_hash = previous[-1]["after"].get("hash") if previous else \
            data["start"].get(obj.name if obj else "", {}).get("hash")
        record.update({"object": obj.name if obj else None, "mode": obj.mode if obj else "OBJECT",
                       "before": before.get("selected"), "select_mode": before.get("select_mode"),
                       "before_indices": before.get("indices"),
                       "before_hash": before_hash,
                       # False: the tool acted on what the previous tool left selected.
                       "reselected": _state.get("reselected", True)})
        if name.startswith("object.duplicate"):
            # The object it was copied from: the copy may already be the
            # remembered active object by the time the tool is reported.
            source = _state.get("active")
            if source == (obj.name if obj else None):
                source = _state.get("previous")
            if source:
                record["source"] = source
        picks = [p for p in _state.pop("picks", []) if p.get("object") == record["object"]]
        if picks:
            record["picks"] = picks
        if name == "object.join":
            # the objects merged into this one: their recorded steps belong to it now
            record["joined"] = [n for n in _state.get("gone", []) if n != record["object"]]
        _state["gone"] = []
        if obj is not None and hasattr(obj, "modifiers"):
            # which modifier Add Modifier added, with the values it starts with;
            # any tool's own modifier change (Ctrl+1, Apply) is that tool's step
            had = _state.setdefault("mod_seen", {}).get(obj.name) or {}
            now = _modifier_settings(obj)
            added = [n for n in now if n not in had]
            if name == "object.modifier_add" and added:
                record["modifier"] = dict(now[added[-1]], name=added[-1])
            _state["mod_seen"][obj.name] = now
        if name == "object.modifier_apply":
            modifier = record["props"].get("modifier") or getattr(op.properties, "modifier", "")
            record["modifier"] = dict(_state["modifiers"].get(obj.name, {}).get(modifier, {}), name=modifier)
        snap = _snapshot(obj)
        record["after"] = snap
        steps = data["steps"]
        # Adjusting the last tool in its Adjust Last Operation panel re-runs it:
        # the step is replaced, not added.
        # (After Undo took the step off, the re-run is added: replacing would overwrite the step
        # before it, e.g. the first of two Bevels when the second was adjusted in its panel.)
        if not _state.get("popped") and last is not None and last[0] == signature[0] and last[1] == signature[1] and steps \
                and steps[-1]["op"] == name and steps[-1]["object"] == record["object"]:
            record["before"], record["select_mode"], record["before_hash"], record["before_indices"] = (
                steps[-1].get("before"), steps[-1].get("select_mode"), steps[-1].get("before_hash"),
                steps[-1].get("before_indices"))
            steps[-1] = record
        else:
            steps.append(record)
        _state["redo"].clear()
        _state["popped"] = False
        _state["reselected"] = False
        _remember(obj)
    finally:
        _busy[0] = False


# Panel state, not the model: which modifier is active, folded, shown where.
MODIFIER_UI_STATE = {"is_active", "show_expanded", "is_override_data_editable", "use_pin_to_last", "persistent_uid",
                     "execution_time", "show_in_editmode", "show_on_cage", "show_render", "show_viewport"}


def _modifier_settings_step(data, obj):
    """A modifier's fields changed in Properties ▸ Modifiers (Count, Amount,
    Axis, Mirror Object ...): no tool reports it, so it is stored as a step of
    its own, like curve settings. Edits to the same modifier in a row become
    one step. A modifier just added only sets the starting values."""
    if obj is None or not hasattr(obj, "modifiers"):
        return
    now = _modifier_settings(obj)
    seen = _state.setdefault("mod_seen", {})
    before = seen.get(obj.name)
    seen[obj.name] = now
    if before is None or before == now:
        return
    steps = data["steps"]
    for name, mod in now.items():
        was = (before.get(name) or {}).get("settings")
        if was is None:
            # A modifier no reported tool added (some Add Modifier paths, a
            # script): stored as its Add Modifier step with its starting values.
            last = steps[-1] if steps else None
            steps.append({"op": "object.modifier_add", "label": "Add Modifier", "props": {"type": mod["type"]},
                          "macros": [], "object": obj.name, "mode": obj.mode, "modifier": dict(mod, name=name),
                          "before_hash": (last.get("after") or {}).get("hash") if last else None,
                          "reselected": False, "after": _snapshot(obj)})
            continue
        changed = {k: v for k, v in mod["settings"].items() if was.get(k) != v and k not in MODIFIER_UI_STATE}
        if not changed:
            continue
        last = steps[-1] if steps else None
        if last and last.get("op") == "modifier.settings" and last.get("object") == obj.name \
                and last.get("modifier", {}).get("name") == name:
            record = last
            record["props"].update(changed)
            record["props"] = {k: v for k, v in record["props"].items() if record["was"].get(k) != v}
        else:
            record = {"op": "modifier.settings", "label": "Modifier settings", "props": changed, "macros": [],
                      "object": obj.name, "mode": obj.mode, "modifier": {"name": name, "type": mod["type"]},
                      "was": dict(was),
                      "before_hash": (last.get("after") or {}).get("hash") if last else None, "reselected": False}
            steps.append(record)
        record["after"] = _snapshot(obj)
        if not record["props"]:
            steps.remove(record)


def _curve_settings_step(data, obj):
    """Bevel depth, extrusion or resolution changed in Properties ▸ Object
    Data: no tool reports it, so it is stored as a step of its own. Dragging
    the field changes it many times; those changes become one step."""
    if obj is None or obj.type != "CURVE":
        return
    now = _curve_settings(obj)
    seen = _state.setdefault("curve", {})
    before = seen.get(obj.name)
    seen[obj.name] = now
    if before is None or before == now:
        return
    changed = {key: value for key, value in now.items() if before.get(key) != value}
    steps = data["steps"]
    if steps and steps[-1].get("op") == "curve.settings" and steps[-1].get("object") == obj.name:
        record = steps[-1]
        record["props"].update(changed)
        record["props"] = {k: v for k, v in record["props"].items() if record["was"].get(k) != v}
    else:
        record = {"op": "curve.settings", "label": "Curve settings", "props": changed, "macros": [],
                  "object": obj.name, "mode": obj.mode, "was": {k: before.get(k) for k in now},
                  "before_hash": (steps[-1].get("after") or {}).get("hash") if steps else None, "reselected": False}
        steps.append(record)
    record["after"] = _snapshot(obj)
    if not record["props"]:
        steps.pop()


def _current_hash(obj):
    snap = _snapshot(obj)
    return snap.get("hash") if snap else None


@persistent
def _on_undo(scene, *args):
    """Undo of a recorded tool: its step moves to a redo list."""
    data = _recording()
    if not data.get("recording"):
        return
    obj = bpy.context.view_layer.objects.active
    if obj is None:
        return
    current = _current_hash(obj)
    steps = data["steps"]
    known = {s["after"]["hash"] for s in steps if s.get("object") == obj.name and s.get("after") and "hash" in s["after"]}
    known.add(data["start"].get(obj.name, {}).get("hash"))
    known.update(s.get("before_hash") for s in steps if s.get("object") == obj.name)
    if current not in known:
        return
    while steps and steps[-1].get("object") == obj.name and (steps[-1].get("after") or {}).get("hash") != current:
        _state["redo"].append(steps.pop())
        _state["popped"] = True      # the undone step is gone: a re-run must not replace the step before it
    # "last" is left as it was: after Undo the undone tool is still the last
    # one in Blender's list and must not be recorded again, while a re-run
    # from the Adjust Last Operation panel (undo, then the tool again with
    # new settings) has a new signature and is recorded in its place.
    _remember(obj)


@persistent
def _on_redo(scene, *args):
    data = _recording()
    if not data.get("recording") or not _state["redo"]:
        return
    obj = bpy.context.view_layer.objects.active
    current = _current_hash(obj)
    while _state["redo"]:
        step = _state["redo"].pop()
        data["steps"].append(step)
        if (step.get("after") or {}).get("hash") == current:
            break
    _remember(obj)


@persistent
def _on_save(*args):
    data = _state.get("data")
    if data is None:
        return
    _follow_renames()
    text = bpy.data.texts.get(TEXT) or bpy.data.texts.new(TEXT)
    text.from_string(json.dumps(data, separators=(",", ":")))


@persistent
def _on_load(*args):
    _state.pop("data", None)
    _state.update(last=None, selection={}, modifiers={}, redo=[], reselected=True)


class EXCAMPLE_OT_record(bpy.types.Operator):
    bl_idname = "excample.record"
    bl_label = "Start recording"
    bl_description = "Record each modeling tool from now on, with its settings and result"

    def execute(self, context):
        data = _recording()
        data["recording"] = True
        units = context.scene.unit_settings
        data["mm_per_unit"] = None if units.system == "NONE" else units.scale_length * 1000.0
        for obj in context.scene.objects:
            if obj.type in ("MESH", "CURVE") and obj.name not in data["start"]:
                snap = _snapshot(obj)
                if snap is not None:
                    data["start"][obj.name] = snap
        ops = context.window_manager.operators
        _state["last"] = _signature(ops[-1]) if len(ops) else None
        _remember(context.view_layer.objects.active)
        self.report({"INFO"}, "exCAMple is recording your modeling steps")
        return {"FINISHED"}


class EXCAMPLE_OT_stop(bpy.types.Operator):
    bl_idname = "excample.stop"
    bl_label = "Stop recording"

    def execute(self, context):
        _recording()["recording"] = False
        return {"FINISHED"}


class EXCAMPLE_OT_clear(bpy.types.Operator):
    bl_idname = "excample.clear_recording"
    bl_label = "Clear recording"
    bl_description = "Forget all recorded steps (the model itself is not changed)"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        _state["data"] = {"format": FORMAT, "recording": False, "start": {}, "steps": []}
        text = bpy.data.texts.get(TEXT)
        if text is not None:
            bpy.data.texts.remove(text)
        return {"FINISHED"}


class EXCAMPLE_PT_recorder(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "exCAMple"
    bl_label = "Recorder"

    def draw(self, context):
        data = _recording()
        layout = self.layout
        steps = data["steps"]
        if data.get("recording"):
            layout.label(text=f"Recording · {len(steps)} steps", icon="REC")
            layout.operator("excample.stop", icon="PAUSE")
        else:
            layout.label(text=f"{len(steps)} steps recorded" if steps else "Not recording")
            layout.operator("excample.record", icon="REC", text="Continue recording" if steps else "Start recording")
        for step in steps[-6:]:
            layout.label(text=f"{steps.index(step) + 1}. {step['label']}")
        if steps:
            layout.label(text="Save the file, then upload it to exCAMple.")
            layout.operator("excample.clear_recording", icon="TRASH")


CLASSES = (EXCAMPLE_OT_record, EXCAMPLE_OT_stop, EXCAMPLE_OT_clear, EXCAMPLE_PT_recorder)
HANDLERS = ((bpy.app.handlers.depsgraph_update_post, _on_update), (bpy.app.handlers.undo_post, _on_undo),
            (bpy.app.handlers.redo_post, _on_redo), (bpy.app.handlers.save_pre, _on_save),
            (bpy.app.handlers.load_post, _on_load))


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for handlers, function in HANDLERS:
        if function not in handlers:
            handlers.append(function)


def unregister():
    for handlers, function in HANDLERS:
        if function in handlers:
            handlers.remove(function)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
