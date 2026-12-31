"""Export observed Blender modifier stages as an exCAMple Studio Player JSON.

Run in Blender, against an existing .blend file, without saving or changing it:

    blender --background --factory-startup --disable-autoexec model.blend \
        --python blend_to_player.py -- tutorial-player.json

The export records object hierarchy, transforms, modifier settings and
evaluated geometry after each enabled modifier. It cannot recover the order of
manual mesh edits or operations that were applied before the file was saved.
"""
import json
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))      # recording_to_lesson.merge_steps


PLAYER_FORMAT = "excample.viewer.v1"
MAX_STEPS = 20000         # a sanity bound only (a 25-part robot has about 3,000); the real limit is the snapshot size below
MAX_FRAME_VERTICES = 350_000
MODIFIER_FIELDS = {
    "BEVEL": ("width", "segments", "limit_method", "angle_limit", "offset_type"),
    "SOLIDIFY": ("thickness", "offset", "use_rim", "use_even_offset"),
    "ARRAY": ("count", "use_relative_offset", "relative_offset_displace", "use_constant_offset", "constant_offset_displace", "use_object_offset"),
    "MIRROR": ("use_axis", "use_clip", "use_mirror_merge", "merge_threshold"),
    "BOOLEAN": ("operation", "solver", "operand_type"),
    "SUBSURF": ("subdivision_type", "levels", "render_levels", "quality"),
    "SCREW": ("angle", "steps", "render_steps", "screw_offset", "axis"),
    "DECIMATE": ("decimate_type", "ratio", "angle_limit", "iterations"),
    "REMESH": ("mode", "octree_depth", "scale", "threshold"),
    "NODES": (),
    "DISPLACE": ("strength", "mid_level", "direction", "space"),
    "WELD": ("merge_threshold", "mode"),
    "SKIN": ("branch_smoothing", "use_smooth_shade"),
    "TRIANGULATE": ("quad_method", "ngon_method", "min_vertices"),
    "WEIGHTED_NORMAL": ("keep_sharp", "weight", "thresh"),
}
MODIFIER_LABELS = {
    "ARRAY": "Array copies", "BEVEL": "Bevel edges", "BOOLEAN": "Boolean cut or union",
    "BUILD": "Build geometry animation modifier", "DECIMATE": "Decimate mesh",
    "DISPLACE": "Displace mesh", "NODES": "Geometry Nodes", "MIRROR": "Mirror geometry",
    "REMESH": "Remesh geometry", "SCREW": "Turn the outline round",
    "SKIN": "Skin geometry", "SOLIDIFY": "Add wall thickness", "SUBSURF": "Subdivision surface",
    "TRIANGULATE": "Triangulate faces", "WELD": "Merge nearby vertices",
    "WEIGHTED_NORMAL": "Adjust surface normals",
}


# The Add Modifier menu's submenus (Blender 4.2+), so each step says where to click.
MENU = {
    "Generate": ("ARRAY", "BEVEL", "BOOLEAN", "BUILD", "DECIMATE", "EDGE_SPLIT", "MASK", "MIRROR", "MULTIRES",
                 "REMESH", "SCREW", "SKIN", "SOLIDIFY", "SUBSURF", "TRIANGULATE", "VOLUME_TO_MESH", "WELD", "WIREFRAME"),
    "Deform": ("ARMATURE", "CAST", "CURVE", "DISPLACE", "HOOK", "LAPLACIANDEFORM", "LATTICE", "MESH_DEFORM",
               "SHRINKWRAP", "SIMPLE_DEFORM", "SMOOTH", "CORRECTIVE_SMOOTH", "LAPLACIANSMOOTH", "SURFACE_DEFORM",
               "WARP", "WAVE"),
    "Normals": ("NORMAL_EDIT", "WEIGHTED_NORMAL"),
    "Edit": ("DATA_TRANSFER", "MESH_CACHE", "MESH_SEQUENCE_CACHE", "UV_PROJECT", "UV_WARP",
             "VERTEX_WEIGHT_EDIT", "VERTEX_WEIGHT_MIX", "VERTEX_WEIGHT_PROXIMITY"),
}
# Properties that are bookkeeping, not something the author set in the panel.
SKIP_PROPS = {"rna_type", "name", "type", "show_viewport", "show_render", "show_in_editmode", "show_on_cage",
              "show_expanded", "is_active", "is_override_data", "use_apply_on_spline", "persistent_uid",
              "execution_time", "use_pin_to_last", "is_override_data_editable", "use_override_data"}


def _mm_per_unit():
    """Millimetres in one Blender unit, from the scene's unit settings, or
    None when the scene has no unit system (lengths are then Blender units)."""
    units = bpy.context.scene.unit_settings
    if units.system == "NONE":
        return None
    return float(units.scale_length) * 1000.0


def _number(value):
    return ("%.3f" % value).rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def _ui_value(prop, value, mm):
    """A property value as Blender's panel shows it: lengths in mm, angles in degrees."""
    def one(v):
        if isinstance(v, bool):
            return "on" if v else "off"
        if isinstance(v, float) and prop.unit == "LENGTH" and mm:
            return _number(v * mm) + " mm"
        if isinstance(v, float) and prop.unit == "ROTATION":
            return _number(math.degrees(v)) + "°"
        if isinstance(v, float) and prop.subtype == "PERCENTAGE":
            return _number(v) + " %"
        return _number(v) if isinstance(v, (int, float)) else str(v)
    if prop.type == "ENUM":
        items = {item.identifier: item.name for item in prop.enum_items}
        if isinstance(value, (set, frozenset)):
            return ", ".join(items.get(v, v) for v in sorted(value)) or "none"
        return items.get(value, value)
    if prop.type == "POINTER":
        return getattr(value, "name", str(value))
    if getattr(prop, "is_array", False) or getattr(prop, "array_length", 0):
        values = list(value)
        if prop.type == "BOOLEAN":
            axes = "XYZW"[:len(values)]
            return " ".join(axis for axis, on in zip(axes, values) if on) or "none"
        return ", ".join(one(v) for v in values)
    return one(value)


# Settings always worth saying, even at their default (a Boolean's operation).
ALWAYS = {"BOOLEAN": ("operation",)}
# Settings the panel only shows in some modes: (setting, mode setting, modes where it shows).
SHOWN_WHEN = {"BEVEL": (("width_pct", "offset_type", ("PERCENT",)),
                        ("width", "offset_type", ("OFFSET", "WIDTH", "DEPTH", "ABSOLUTE"))),
              "ARRAY": (("constant_offset_displace", "use_constant_offset", (True,)),
                        ("relative_offset_displace", "use_relative_offset", (True,)),
                        ("offset_object", "use_object_offset", (True,)),
                        ("fit_length", "fit_type", ("FIT_LENGTH",)),
                        ("count", "fit_type", ("FIXED_COUNT",)),
                        ("curve", "fit_type", ("FIT_CURVE",)),
                        ("merge_threshold", "use_merge_vertices", (True,))),
              "SOLIDIFY": (("nonmanifold_thickness_mode", "solidify_mode", ("NON_MANIFOLD",)),
                           ("nonmanifold_boundary_mode", "solidify_mode", ("NON_MANIFOLD",)),
                           ("nonmanifold_merge_threshold", "solidify_mode", ("NON_MANIFOLD",)))}
# Settings in a modifier's collapsed Advanced panel: said in a separate, short
# sentence so the main settings a beginner sets come first.
ADVANCED = {"SUBSURF": ("uv_smooth", "quality", "boundary_smooth", "show_only_control_edges", "use_creases",
                        "use_custom_normals", "use_limit_surface", "use_adaptive_subdivision", "adaptive_space",
                        "adaptive_pixel_size", "adaptive_object_edge_length"),
            "SOLIDIFY": ("use_quality_normals", "use_flat_faces", "use_flip_normals", "bevel_convex",
                         "edge_crease_inner", "edge_crease_outer", "edge_crease_rim", "material_offset",
                         "material_offset_rim", "nonmanifold_merge_threshold")}
# Modifiers that do not change the saved shape (simulation settings and helpers):
# named on the object's first step instead of becoming steps of their own.
NON_SHAPE = {"PARTICLE_SYSTEM", "DYNAMIC_PAINT", "COLLISION", "CLOTH", "SOFT_BODY", "FLUID", "SURFACE"}
# More plain objects (no shape modifiers, not a tool) than this become one step.
PLAIN_LIMIT = 10
# Geometry Nodes groups Blender adds itself (Shade Auto Smooth, and legacy
# Auto Smooth converted on opening an old file): taught as the menu command.
SMOOTH_GROUPS = ("Auto Smooth", "Smooth by Angle")
_FRESH = {}


def _fresh(kind):
    """A modifier of this type as Add Modifier creates it, on a mesh object
    that is never linked to the scene (the file is never saved)."""
    if kind not in _FRESH:
        holder = bpy.data.objects.new("excample-defaults", bpy.data.meshes.new("excample-defaults"))
        try:
            _FRESH[kind] = holder.modifiers.new("defaults", kind)
        except (TypeError, RuntimeError):
            _FRESH[kind] = None
    return _FRESH[kind]


def _same(a, b):
    if isinstance(a, (str, bool, int, set, frozenset)) and not isinstance(a, float) and not isinstance(b, float):
        return a == b
    if isinstance(a, float) or isinstance(b, float):
        return abs(float(a) - float(b)) < 1e-6
    try:
        a, b = list(a), list(b)
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    except TypeError:
        return a == b


def _changed(modifier, mm, advanced=False):
    """[(panel label, value as shown)] for every setting that differs from a
    freshly added modifier of the same type, read from Blender's own property
    definitions, so a modifier this script does not know is described too.
    With advanced, only the Advanced-panel settings; otherwise all the others."""
    fresh = _fresh(modifier.type)
    hidden = {name for name, mode, modes in SHOWN_WHEN.get(modifier.type, ())
              if getattr(modifier, mode, None) not in modes}
    out = []
    for prop in modifier.bl_rna.properties:
        if (prop.identifier in SKIP_PROPS or prop.identifier in hidden or prop.type == "COLLECTION"
                or prop.identifier.startswith("open_")
                or (prop.identifier in ADVANCED.get(modifier.type, ())) != advanced):
            continue
        value = getattr(modifier, prop.identifier, None)
        if prop.type == "POINTER":
            if value is not None and prop.identifier in ("object", "collection", "offset_object", "mirror_object",
                                                          "node_group", "start_cap", "end_cap", "curve"):
                out.append((prop.name, value.name))
            continue
        if prop.is_readonly:
            continue
        default = getattr(fresh, prop.identifier, None) if fresh is not None else None
        if prop.identifier in ALWAYS.get(modifier.type, ()) or default is None or not _same(
                set(value) if isinstance(value, (set, frozenset)) else value,
                set(default) if isinstance(default, (set, frozenset)) else default):
            out.append((prop.name, _ui_value(prop, value, mm)))
    return out


def _menu_path(modifier):
    name = bpy.types.Modifier.bl_rna.properties["type"].enum_items[modifier.type].name
    group = next((g for g, types in MENU.items() if modifier.type in types), None)
    if modifier.type == "NODES":
        return "Add Modifier ▸ Geometry Nodes"
    return "Add Modifier ▸ " + (group + " ▸ " if group else "") + name


def _operands(obj):
    """Other objects this object's modifiers use (Boolean tools, Array offset,
    Mirror centre), so they can be shown before the step that uses them."""
    used = []
    for modifier in obj.modifiers:
        for field in ("object", "offset_object", "mirror_object"):
            other = getattr(modifier, field, None)
            if other is not None and other.type == "MESH" and other is not obj:
                used.append((other, modifier))
        if modifier.type == "BOOLEAN" and getattr(modifier, "operand_type", "") == "COLLECTION" and modifier.collection:
            used += [(other, modifier) for other in modifier.collection.all_objects if other.type == "MESH" and other is not obj]
    return used


def _tools(obj):
    """The operands that are tools: a Boolean's cutter, or a helper object
    (hidden or drawn as wire). A visible part that only serves as another
    object's Mirror centre or Array offset is a part in its own right: it is
    not called a tool and does not have to come first."""
    return [(other, modifier) for other, modifier in _operands(obj)
            if modifier.type == "BOOLEAN" or other.hide_get() or other.hide_render
            or other.display_type in {"WIRE", "BOUNDS"}]


def _ordered(mesh_objects):
    """Scene order, except that an object another one uses (a hidden Boolean
    cutter) comes just before its first user."""
    done, out = set(), []
    def visit(obj, path=()):
        if obj.name in done or obj in path:
            return
        for other, _ in _tools(obj):
            if other in mesh_objects:
                visit(other, path + (obj,))
        done.add(obj.name)
        out.append(obj)
    for obj in mesh_objects:
        visit(obj)
    return out


def _size_text(mesh, mm):
    v = mesh["v"]
    if not v:
        return "empty"
    dims = [max(v[i::3]) - min(v[i::3]) for i in range(3)]
    if mm:
        return " × ".join(_number(round(d * mm, 2)) for d in dims) + " mm"
    return " × ".join(_number(round(d, 3)) for d in dims) + " Blender units"


def _plain(value):
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    if isinstance(value, float):
        return round(value, 7) if math.isfinite(value) else str(value)
    try:
        return [_plain(item) for item in value]
    except TypeError:
        return str(value)


def _settings(modifier):
    result = {"enabled_in_viewport": modifier.show_viewport,
              "enabled_in_render": modifier.show_render}
    for field in MODIFIER_FIELDS.get(modifier.type, ()):
        if hasattr(modifier, field):
            result[field] = _plain(getattr(modifier, field))
    if modifier.type == "BOOLEAN":
        operand = getattr(modifier, "object", None)
        if operand:
            result["operand_object"] = operand.name
    if modifier.type == "NODES":
        group = getattr(modifier, "node_group", None)
        if group:
            result["node_group"] = group.name
            result["node_count"] = len(group.nodes)
    return result


def _mesh_snapshot(obj, enabled_count):
    modifiers = list(obj.modifiers)
    original_visibility = [m.show_viewport for m in modifiers]
    try:
        for index, modifier in enumerate(modifiers):
            modifier.show_viewport = index < enabled_count and original_visibility[index]
        bpy.context.view_layer.update()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            matrix = obj.matrix_world
            # Rounded to 1e-5 units: well below what the viewer shows, and a
            # large file's package stays small enough to upload and open.
            vertices = [[round(c, 5) for c in matrix @ vertex.co] for vertex in mesh.vertices]
            triangles = [list(triangle.vertices) for triangle in mesh.loop_triangles]
            return {"v": [coordinate for vertex in vertices for coordinate in vertex],
                    "t": [index for triangle in triangles for index in triangle], "s": []}
        finally:
            evaluated.to_mesh_clear()
    finally:
        for modifier, visible in zip(modifiers, original_visibility):
            modifier.show_viewport = visible
        bpy.context.view_layer.update()


def _safe_id(text):
    return "".join(char.lower() if char.isalnum() else "-" for char in text).strip("-")[:48] or "object"


def _shape_modifiers(obj):
    return [m for m in obj.modifiers if m.type not in NON_SHAPE]


def _names(objects, limit=8):
    names = [obj.name for obj in objects]
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _plan(mesh_objects, users, mm, recorded=(), shown=()):
    """What to teach: one item per object, except that copies (same mesh and
    same modifier settings) are taught once, and many plain objects (no shape
    modifier, not a tool) are shown together as one step."""
    leaders, copies = [], {}
    for obj in mesh_objects:
        key = None
        if obj.name not in users and obj.name not in recorded:
            key = (obj.data.name, tuple((m.type, tuple(_changed(m, mm)), tuple(_changed(m, mm, True)))
                                         for m in _shape_modifiers(obj)))
        if key is not None and key in copies:
            copies[key].append(obj)
            continue
        if key is not None:
            copies[key] = [obj]
        leaders.append((obj, copies[key] if key is not None else [obj]))
    # The copy with the plainest name (Chair before Chair.001) is the one taught.
    leaders = [(min(group, key=lambda o: o.name), sorted(group, key=lambda o: o.name)) for _, group in leaders]
    plain = [(obj, group) for obj, group in leaders
             if not _shape_modifiers(obj) and obj.name not in users and obj.name not in recorded and obj.name not in shown]
    if len(plain) <= PLAIN_LIMIT:
        plain = []
    items = [{"obj": obj, "copies": group[1:]} for obj, group in leaders if (obj, group) not in plain]
    if plain:
        items.append({"plain": [member for _, group in plain for member in group]})
    return items


# ---------------------------------------------------------------------------
# Steps recorded with the exCAMple Recorder add-on (excample_recorder.py):
# the modeling history a .blend file does not otherwise keep.
RECORDING_TEXT = "excample_recording.json"
RECORDING_FORMAT = "excample.blend-recording.v1"
# Tools that only add a modifier: the modifier's own step (from the stack) teaches it.
MODIFIER_TOOLS = {"object.modifier_add": None, "object.subdivision_set": "SUBSURF",
                  "object.shade_auto_smooth": "NODES", "object.shade_smooth_by_angle": "NODES"}
PRIMITIVES = {"cube": "Cube", "cylinder": "Cylinder", "uv_sphere": "UV Sphere", "ico_sphere": "Ico Sphere",
              "plane": "Plane", "circle": "Circle", "cone": "Cone", "torus": "Torus", "grid": "Grid",
              "monkey": "Monkey"}


def _load_recording():
    text = bpy.data.texts.get(RECORDING_TEXT)
    if text is None:
        return None
    try:
        data = json.loads(text.as_string())
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("format") == RECORDING_FORMAT else None


def _recorded_by_object(data, mesh_objects):
    """Recorded steps per existing object, without the tools whose modifier is
    still on the object (that modifier is taught from the stack)."""
    names = {obj.name: obj for obj in mesh_objects}
    into = {}           # objects joined into another (Ctrl+J): their steps come with it
    for step in (data or {}).get("steps", []):
        for gone in step.get("joined") or ():
            into[gone] = step.get("object")
    def owner(name, hops=0):
        return owner(into[name], hops + 1) if name in into and hops < 50 else name
    out = {}
    # the recorded action's number: the Blender lesson's steps carry it too; S X, S Y, S Z on one
    # part are one step, and so is an outline, the same way the Blender lesson merges them (merge_steps)
    from recording_to_lesson import merge_steps
    for step in merge_steps([dict(step, seq=seq) for seq, step in enumerate((data or {}).get("steps", []))]):
        obj = names.get(owner(step.get("object")))
        if obj is None:
            continue
        op = step.get("op")
        if op in MODIFIER_TOOLS:
            kind = MODIFIER_TOOLS[op] or step.get("props", {}).get("type", "SUBSURF")
            if any(m.type == kind for m in obj.modifiers):
                continue
        after = step.get("after") or {}
        if not (after.get("t") or after.get("e") or after.get("v") and step.get("mode") == "EDIT"):       # one point: an outline starts there
            continue
        out.setdefault(obj.name, []).append(step)
    return out


def _length(value, mm):
    return (_number(round(value * mm, 3)) + " mm") if mm else (_number(round(value, 4)) + " units")


def _facing(normal):
    if not normal:
        return None
    for axis, (plus, minus) in ((2, ("top", "bottom")), (1, ("back", "front")), (0, ("right", "left"))):
        if abs(normal[axis]) > 0.9:
            return plus if normal[axis] > 0 else minus
    # a tilted face: name the two directions it leans toward, e.g. "top-left slanted"
    lean = [(plus if normal[axis] > 0 else minus) for axis, (plus, minus) in
            ((2, ("top", "bottom")), (1, ("back", "front")), (0, ("right", "left"))) if abs(normal[axis]) > 0.35]
    return "-".join(lean) + " slanted" if len(lean) == 2 else None


SIDES = (("left", "right"), ("front", "back"), ("bottom", "top"))   # -X/+X, -Y/+Y, -Z/+Z


def _no_change(step):
    """A Move, Scale or Rotate the author confirmed without changing anything
    (scale 1, move 0): nothing to teach."""
    op = step.get("op")
    if step.get("macros") or op not in ("transform.resize", "transform.translate", "transform.rotate"):
        return False
    value = (step.get("props") or {}).get("value")      # missing = the operator default
    if value is None:
        return True
    if op == "transform.resize":
        return all(abs(v - 1) < 1e-6 for v in value)
    if op == "transform.translate":
        return all(abs(v) < 1e-7 for v in value)
    if op == "transform.rotate":
        return abs(value) < 1e-7
    return False


def _side(selected, normal=None):
    """'left', 'back right' …: where the selection sits inside the object, on
    the axes the selected face does not point along. None when it is central
    or the recording has no position (older recordings)."""
    center, bounds = selected.get("center"), selected.get("bounds")
    if not center or not bounds:
        return None
    words = []
    for axis in (1, 0, 2):          # read as "back left", like "top left"
        if normal and abs(normal[axis]) > 0.5:
            continue
        low, high = bounds[0][axis], bounds[1][axis]
        if high - low < 1e-9:
            continue
        r = (center[axis] - (low + high) / 2) / ((high - low) / 2)
        if abs(r) > 0.25:
            words.append(SIDES[axis][r > 0])
    return " ".join(words) or None


def _cut_across(after):
    """For a Loop Cut: the axis of the edge the author pointed at. The new
    loop's edges run across it, so it is the axis they hardly move along."""
    v, e = after.get("v") or [], after.get("e") or []
    total = [0.0, 0.0, 0.0]
    for a, b in zip(e[0::2], e[1::2]):       # v is flat: x, y, z, x, y, z …
        if 3 * max(a, b) + 2 >= len(v):
            return None
        for i in range(3):
            total[i] += abs(v[3 * a + i] - v[3 * b + i])
    size = sum(total)
    if size < 1e-9:
        return None
    low = sorted(range(3), key=lambda i: total[i])
    axis = low[0]
    if total[axis] > 0.1 * size or total[low[1]] <= 0.1 * size:   # no single axis stands out
        return None
    return ("an edge that runs left to right (X)", "an edge that runs front to back (Y)",
            "an upright edge (Z)")[axis]


UNITS = {"FACE": ("face", "faces", "3"), "EDGE": ("edge", "edges", "2"), "VERT": ("vertex", "vertices", "1")}
FRESH = {"view3d.select", "mesh.loop_select", "mesh.edgering_select", "mesh.select_box", "mesh.shortest_path_pick"}


def _edge_way(d):
    """'an upright edge', 'an edge that runs left to right (X)', 'a horizontal edge' …"""
    if not d:
        return "an edge"
    axis = max(range(3), key=lambda i: abs(d[i]))
    if abs(d[axis]) > 0.9:
        return ("an edge that runs left to right (X)", "an edge that runs front to back (Y)", "an upright edge")[axis]
    return "a horizontal edge" if abs(d[2]) < 0.35 else "a slanted edge"


def _where(pick):
    """' on the top left' — where the clicked element (or the selection) sits in the part."""
    selected = dict(pick.get("selected") or {})
    active = pick.get("active") or {}
    if active.get("center"):
        selected["center"] = active["center"]
    side = _side(selected, active.get("normal"))
    return f" on the {side}" if side else ""


def _element(pick, kind):
    active = pick.get("active") or {}
    if active.get("type") == "FACE" or (kind == "FACE" and not active.get("dir")):
        facing = _facing(active.get("normal"))
        return f"the {facing + ' ' if facing else ''}face{_where(pick)}"
    if active.get("type") == "EDGE":
        way = _edge_way(active.get("dir"))
        if way == "a horizontal edge":         # say how high: a ring halfway up, near the top …
            bounds, center = (pick.get("selected") or {}).get("bounds"), active.get("center")
            if bounds and center and bounds[1][2] - bounds[0][2] > 1e-9:
                r = (center[2] - bounds[0][2]) / (bounds[1][2] - bounds[0][2])
                way += " near the top" if r > 0.75 else " near the bottom" if r < 0.25 else " halfway up"
                return way + (f" on the {_side(dict(pick.get('selected') or {}, center=center), [0, 0, 1])}"
                              if _side(dict(pick.get("selected") or {}, center=center), [0, 0, 1]) else "")
        return way + _where(pick)
    return "the vertex" + _where(pick)


def _band(pick):
    """': a ring around it, halfway up' — the shape of a selected loop, from
    how far the selection spreads compared with the whole part."""
    selected = pick.get("selected") or {}
    box, bounds = selected.get("box"), selected.get("bounds")
    if not box or not bounds:
        return ""
    size = [bounds[1][i] - bounds[0][i] for i in range(3)]
    spread = [(box[1][i] - box[0][i]) / size[i] if size[i] > 1e-9 else 1.0 for i in range(3)]
    thin = min(range(3), key=lambda i: spread[i])
    others = [spread[i] for i in range(3) if i != thin]
    if spread[thin] > 0.55 or min(others) < 0.85:
        return ""
    middle = (box[0][thin] + box[1][thin]) / 2
    r = (middle - bounds[0][thin]) / size[thin]
    low, high = (("bottom", "top") if thin == 2 else ("left", "right") if thin == 0 else ("front", "back"))
    if spread[thin] > 0.3:          # a wide band: half the part
        where = f"covering the {'upper' if thin == 2 else high} half" if r > 0.5 else \
            f"covering the {'lower' if thin == 2 else low} half"
    else:
        where = (f"near the {high}" if r > 0.75 else f"near the {low}" if r < 0.25 else
                 "halfway up" if thin == 2 else "through the middle")
    return (": a ring around the part, " if thin == 2 else ": a loop over the part from top to bottom, ") + where


def _picks_text(step):
    """How the author selected before this tool, from the recorded selection
    clicks and commands: Alt+click loops, L, Ctrl+Numpad +, Shift+G …"""
    picks = [p for p in step.get("picks") or () if p.get("op") != "mesh.select_mode"]
    if not picks:
        return ""
    start = 0
    for i, p in enumerate(picks):
        props = p.get("props") or {}
        if (p["op"] in FRESH and not (props.get("extend") or props.get("toggle") or props.get("deselect"))) or \
                (p["op"] == "mesh.select_all" and props.get("action", "TOGGLE") in ("SELECT", "DESELECT")):
            start = i
    picks = picks[start:]
    if [(p["op"], (p.get("props") or {}).get("action")) for p in picks] == [("mesh.select_all", "SELECT")]:
        return "Select all (A)."
    mode = ((step.get("select_mode") or picks[-1].get("select_mode") or ["VERT"])[0])
    kind, plural, number = UNITS.get(mode, UNITS["VERT"])
    out, k = [], 0
    while k < len(picks):
        p = picks[k]
        op, props = p["op"], p.get("props") or {}
        n = 1
        while k + n < len(picks) and picks[k + n]["op"] == op and op in ("mesh.select_more", "mesh.select_less"):
            n += 1
        adds = props.get("extend") or props.get("toggle")
        if op == "view3d.select":
            out.append(f"{'Shift+click' if adds else 'Click'} {_element(p, mode)}")
        elif op in ("mesh.loop_select", "mesh.edgering_select"):
            ring = op == "mesh.edgering_select" or props.get("ring")
            keys = ("Shift+" if adds else "") + ("Ctrl+Alt+click" if ring else "Alt+click")
            what = ("ring of faces" if ring else "loop of faces") if mode == "FACE" else \
                   ("ring of edges (the edges side by side across it)" if ring else "edge loop")
            if mode == "FACE":
                facing = _facing((p.get("active") or {}).get("normal"))
                start_at = f"the {facing + ' ' if facing else ''}face, close to the edge the loop crosses,"
            else:
                start_at = _element(dict(p, active=dict(p.get('active') or {}, type='EDGE')), mode)
            out.append(f"{keys} {start_at} to select its whole {what}" + _band(p))
        elif op == "mesh.select_linked_pick":
            out.append(f"Point at the piece{_where(dict(p, active=None))} and press L to select all of it")
        elif op == "mesh.select_linked":
            out.append("Press Ctrl+L to select everything connected to it")
        elif op in ("mesh.select_more", "mesh.select_less"):
            grow = op == "mesh.select_more"
            out.append(f"Press Ctrl+Numpad {'+' if grow else '−'}" + (f" {n} times" if n > 1 else "") +
                       f" to {'grow' if grow else 'shrink'} the selection" + (" ring by ring" if n > 1 else " by one ring"))
        elif op == "mesh.select_all":
            out.append({"SELECT": "Press A to select all", "DESELECT": "Press Alt+A to deselect all",
                        "INVERT": "Press Ctrl+I to invert the selection (select what was not selected)"}.get(
                            props.get("action", "TOGGLE"), "Press A"))
        elif op == "mesh.select_similar":
            try:
                kinds = bpy.ops.mesh.select_similar.get_rna_type().properties["type"].enum_items
                name = kinds[props.get("type", "NORMAL")].name
            except (KeyError, AttributeError):
                name = str(props.get("type", "Normal")).title()
            out.append(f"Press Shift+G ▸ {name} to add every {kind} with the same {name.lower()}")
        elif op == "mesh.select_nth":
            out.append("Select ▸ Checker Deselect to keep every other one")
        elif op == "mesh.select_box":
            out.append(f"Press B and drag a box{_where(dict(p, active=None))}")
        elif op == "mesh.shortest_path_pick":
            out.append(f"Ctrl+click {_element(p, mode)} to select the shortest path to it")
        else:
            out.append(f"Select ▸ {p.get('label') or op}")
        k += n
    total = (step.get("before") or {}).get(plural if plural != "vertices" else "verts", 0)
    text = f"In {kind.title()} select mode ({number}): " + ". ".join(out) + "."
    if total > 1:
        text += f" You now have {total} {plural} selected."
    return text


CURVE_PRIMITIVES = {"bezier_curve": "Bézier", "bezier_circle": "Circle", "nurbs_curve": "Nurbs Curve",
                    "nurbs_circle": "Nurbs Circle", "nurbs_path": "Path"}
# Properties ▸ Object Data fields of a curve, as the panel names them.
CURVE_FIELDS = {"bevel_depth": ("Geometry ▸ Bevel ▸ Depth", "length"), "bevel_resolution": ("Geometry ▸ Bevel ▸ Resolution", ""),
                "use_fill_caps": ("Geometry ▸ Bevel ▸ Fill Caps", "check"), "bevel_mode": ("Geometry ▸ Bevel", "enum"),
                "extrude": ("Geometry ▸ Extrude", "length"), "offset": ("Geometry ▸ Offset", ""),
                "resolution_u": ("Shape ▸ Resolution Preview U", ""), "fill_mode": ("Shape ▸ Fill Mode", "enum"),
                "dimensions": ("Shape ▸ 2D/3D", "enum")}


def _point_text(selected):
    """'the end point on the right' — which control point of a curve was picked."""
    splines = selected.get("splines") or []
    picked = selected.get("points") or []
    if not picked:
        return ""
    if selected.get("all"):
        return "Select all points (A)."
    every = [p[:3] for spline in splines for p in spline.get("points", [])]
    if len(picked) > 1:
        return f"Select these {len(picked)} points (click the first, Shift+click the others)."
    s, i = picked[0]
    try:
        spline = splines[s]
        point = spline["points"][i][:3]
    except (IndexError, KeyError, TypeError):
        return "Click the point to select it."
    last = len(spline["points"]) - 1
    name = "point" if spline.get("cyclic") else "first point" if i == 0 else "end point" if i == last else \
        f"point {i + 1} of {last + 1}"
    bounds = [[min(p[k] for p in every) for k in range(3)], [max(p[k] for p in every) for k in range(3)]]
    side = _side({"center": point, "bounds": bounds})
    return f"Click the {name}{' on the ' + side if side else ''} of the curve to select it."


def _curve_settings_text(props, mm):
    parts = []
    for key, value in props.items():
        field, kind = CURVE_FIELDS.get(key, (key.replace("_", " ").title(), ""))
        if kind == "length":
            parts.append(f"{field} {_length(value, mm)}")
        elif kind == "check":
            parts.append(f"{'tick' if value else 'untick'} {field}")
        elif kind == "enum":
            parts.append(f"{field} {str(value).replace('_', ' ').title()}")
        else:
            parts.append(f"{field} {_plain(value)}")
    text = "Properties ▸ Object Data (the green curve icon): set " + "; ".join(parts) + "."
    if props.get("bevel_depth"):
        text += " The line becomes a round tube; the depth is its radius."
    elif props.get("extrude"):
        text += " The line becomes a ribbon of that height."
    return text


def _spin_text(props, mm, select):
    import math
    axis = props.get("axis") or [0, 0, 1]
    main = max(range(3), key=lambda i: abs(axis[i]))
    view, numpad = (("Right", "Numpad 3"), ("Front", "Numpad 1"), ("Top", "Numpad 7"))[main]
    center = props.get("center") or [0, 0, 0]
    steps = props.get("steps", 12)
    angle = _number(round(math.degrees(props.get("angle", 2 * math.pi)), 2))
    at_origin = all(abs(c) < 1e-6 for c in center)
    text = (f"{select} Spin sweeps the selection around an axis, like a lathe. Look straight along that axis: "
            f"press {numpad} for the {view} view (Spin uses the view direction). "
            "It turns around the 3D cursor" + (", which sits at the world origin (Shift+S ▸ Cursor to World Origin "
                                               "if you moved it)" if at_origin else "") +
            f". Press F3, type “spin”, Enter. In the Adjust Last Operation panel (bottom left) set Steps {steps}, "
            f"Angle {angle}°")
    if not at_origin:
        text += ", Center " + ", ".join(_length(c, mm) for c in center)
    if props.get("dupli"):
        text += ", and tick Use Duplicates (separate copies instead of one swept surface)"
    text += "."
    if angle in ("360", "360.0") and props.get("use_auto_merge", True):
        text += " A full turn closes on itself: the last ring is merged with the first."
    return text


def _selection_text(step):
    before = step.get("before") or {}
    if "points" in before:              # a curve: control points, not vertices or faces
        if step.get("reselected") is False and step.get("follows_edit"):
            return ""      # the selection stays as it was: nothing to say
        return _point_text(before)
    picked = _picks_text(step) if step.get("mode") == "EDIT" else ""
    if picked:
        return picked
    if step.get("reselected") is False and step.get("follows_edit"):
        return ""
    mode = (step.get("select_mode") or ["VERT"])[0]
    if before.get("all"):
        return "Select all (A)."
    kind, key, number = {"FACE": ("face", "faces", "3"), "EDGE": ("edge", "edges", "2"),
                         "VERT": ("vertex", "verts", "1")}.get(mode, ("vertex", "verts", "1"))
    count = before.get(key, 0)
    if not count:
        return ""
    where = _facing(before.get("normal")) if kind == "face" else None
    side = _side(before, before.get("normal") if kind == "face" else None)
    if count == 1:
        return (f"In {kind.title()} select mode ({number}), click the {where + ' ' if where else ''}{kind}"
                + (f" on the {side}" if side else "") + ".")
    plural = "vertices" if kind == "vertex" else kind + "s"
    return (f"In {kind.title()} select mode ({number}), select {count} {plural}" +
            (f" on the {where}" if where else "") + " (Shift+click adds to the selection).")


def _macro(step, name):
    return next((m.get("props", {}) for m in step.get("macros", []) if m.get("op") == name), {})


def _axis(name, props):
    """'Z', or 'Z twice (its own axis)' when the author used the object's local axis."""
    return f"{name} twice (its own axis)" if props.get("orient_type") == "LOCAL" else name


def _move_text(props, mm, along_normal=False):
    value = props.get("value") or [0, 0, 0]
    if along_normal or props.get("orient_type") == "NORMAL":
        d = value[2] if len(value) > 2 else 0
        return f"type {_length(d, mm)}, Enter ({'outward' if d >= 0 else 'inward'})"
    moved = [(axis, v) for axis, v in zip("XYZ", value) if abs(v) > 1e-7]
    if len(moved) == 1:
        return f"then {_axis(moved[0][0], props)}, type {_length(moved[0][1], mm)}, Enter"
    if not moved:
        return "then Enter without moving"
    return "move it by " + ", ".join(f"{a} {_length(v, mm)}" for a, v in moved) + " (type each axis: X, value, Tab)"


def _recorded_modifier(step, mm):
    info = step.get("modifier") or {}
    kind, values = info.get("type"), info.get("settings") or {}
    fresh = _fresh(kind) if kind else None
    if fresh is None:
        return "", kind or "modifier"

    class _Shim:
        type = kind
        bl_rna = fresh.bl_rna

        def __getattr__(self, key):
            if key in values:
                value = values[key]
                prop = fresh.bl_rna.properties.get(key)
                if prop is not None and prop.type == "POINTER":
                    return type("Named", (), {"name": value})() if value else None
                if prop is not None and prop.type == "ENUM" and prop.is_enum_flag:
                    return set(value or ())
                return value
            return getattr(fresh, key)
    shim = _Shim()
    changed = _changed(shim, mm) + _changed(shim, mm, True)
    name = bpy.types.Modifier.bl_rna.properties["type"].enum_items[kind].name
    return (("Set " + ", ".join(f"{a} {b}" for a, b in changed) + ". ") if changed else ""), name


def _naming_text(step, obj):
    """' Press F2 and name it Bores.' when the object the step makes is later
    called something else: later steps (a Boolean's Object field) use the name."""
    import re
    op = step.get("op", "")
    if op.startswith("mesh.primitive_") and step.get("mode") != "EDIT":
        made = PRIMITIVES.get(op[len("mesh.primitive_"):-len("_add")], "")
    elif op.startswith("curve.primitive_") and step.get("mode") != "EDIT":
        made = {"bezier_curve": "BézierCurve", "bezier_circle": "BézierCircle", "nurbs_curve": "NurbsCurve",
                "nurbs_circle": "NurbsCircle", "nurbs_path": "NurbsPath"}.get(op[len("curve.primitive_"):-len("_add")], "")
    elif op.startswith("object.duplicate"):
        made = step.get("source") or ""
    else:
        return ""
    if not made or re.fullmatch(re.escape(made) + r"(\.\d{3})?", obj.name):
        return f" The copy is {obj.name}." if op.startswith("object.duplicate") and obj.name != made else ""
    return f" Press F2 and name it {obj.name}."


def _teach(step, mm):
    """(title, how, tool) for one recorded step, in the words a beginner follows."""
    if step.get("moves"):       # S X, S Y, S Z as one step (merge_moves): one sentence each, in order
        parts = [_teach(dict(step, props=dict(step.get("props") or {}, **m), moves=None), mm) for m in step["moves"]]
        hows = [h.strip() for _, h, _ in parts]
        later = ["Then " + (h[len("Press "):] if h.startswith("Press ") else h[0].lower() + h[1:]) for h in hows[1:]]
        return parts[0][0], " ".join([hows[0]] + later), parts[0][2]
    op, label, props = step.get("op", ""), step.get("label") or step.get("op"), step.get("props") or {}
    if op == "mesh.draw_outline":
        n = len(props["points"])
        how = "Make it one point (M ▸ At Center). Press G and click on 1. " if props["start"] else ""
        how += "Then press E and click on 2" + (", and so on up to %d." % n if n > 2 else ".")
        return ("Draw the outline", how + (" Select all (A) and press F: it becomes a face." if props["close"] else ""), "Extrude (E)")
    group, _, name = op.partition(".")
    select = _selection_text(step) if step.get("mode") == "EDIT" else ""
    if group == "mesh" and name.startswith("primitive_") and name.endswith("_add"):
        shape = PRIMITIVES.get(name[len("primitive_"):-len("_add")], label.replace("Add ", ""))
        sizes = [f"{key.replace('_', ' ').title()} {_length(props[key], mm)}"
                 for key in ("size", "radius", "radius1", "radius2", "depth", "major_radius", "minor_radius")
                 if isinstance(props.get(key), (int, float))]
        sizes += [f"Vertices {props['vertices']}"] if "vertices" in props else []
        where = "In Edit Mode" if step.get("mode") == "EDIT" else "In Object Mode"
        part = step.get("object")      # the part it becomes, not a nameless cube (user request 2026-12-19)
        what = ("an " if shape[0].lower() in "aeiou" else "a ") + shape.lower()
        return (f"Add the {part} ({what})" if part else f"Add {what}",
                f"{where}, Add ▸ Mesh ▸ {shape} (Shift+A)." +
                (f" In the Adjust Last Operation panel set {', '.join(sizes)}." if sizes else ""), "Add " + shape)
    if group == "curve" and name.startswith("primitive_") and name.endswith("_add"):
        shape = CURVE_PRIMITIVES.get(name[len("primitive_"):-len("_add")], label.replace("Add ", ""))
        size = f" In the Adjust Last Operation panel set Radius {_length(props['radius'], mm)}." if "radius" in props else ""
        return (f"Add a curve ({shape})", f"In Object Mode, Add ▸ Curve ▸ {shape} (Shift+A).{size} A curve is a line "
                "shaped by its control points; it has no surface until you give it a bevel.", "Add Curve")
    if op == "curve.extrude_move":
        return ("Extrude the curve", f"{select} Press E to draw a new point on from it, "
                f"{_move_text(_macro(step, 'transform.translate'), mm)}.", "Extrude (E)")
    if op == "curve.settings":
        return ("Curve shape settings", _curve_settings_text(props, mm), "Curve properties")
    if op == "object.convert" and "others" in step:
        them = f"Select {', '.join(step['others'])}, then Shift+click {step['object']}" if step["others"] else f"Click {step['object']}"
        return ("Make the cuts stay", f"{them}. Object ▸ Convert ▸ Mesh applies every modifier at once.", "Convert")
    if op == "object.convert":
        target = str(props.get("target", "MESH"))
        return (f"Convert to {target.title()}", f"Object ▸ Convert ▸ {target.title()}. "
                + ("The curve becomes an ordinary mesh with the same shape, so mesh tools work on it now."
                   if target == "MESH" else "") + (" Keep Original is ticked, so the curve stays as well."
                                                   if props.get("keep_original") else ""), "Convert")
    if op == "mesh.spin":
        return ("Copy it all the way round" if props.get("dupli") else "Spin", _spin_text(props, mm, select), "Spin")
    if op in ("mesh.extrude_region_move", "mesh.extrude_context_move", "view3d.edit_mesh_extrude_move_normal"):
        move = _macro(step, "transform.translate")
        if _draws(step):
            return ("Draw the next side", f"Press E, {_move_text(move, mm)}: the point leaves a line behind.", "Extrude (E)")
        return ("Extrude", f"{select} Press E, {_move_text(move, mm)}.", "Extrude (E)")
    if op == "mesh.extrude_region_shrink_fatten":
        d = _macro(step, "transform.shrink_fatten").get("value", 0)
        return ("Extrude along normals", f"{select} Press Alt+E ▸ Extrude Faces Along Normals, type {_length(d, mm)}, Enter.",
                "Extrude along normals")
    if op == "mesh.inset":
        extra = f", then press Ctrl and type depth {_length(props['depth'], mm)}" if props.get("depth") else ""
        each = " and press I again so each face gets its own inset" if props.get("use_individual") else ""
        return ("Inset", f"{select} Press I{each}, type {_length(props.get('thickness', 0), mm)}{extra}, Enter.",
                "Inset (I)")
    if op == "mesh.bevel":
        vertices = props.get("affect") == "VERTICES"
        segments = props.get("segments")
        return ("Bevel", f"{select} Press {'Ctrl+Shift+B' if vertices else 'Ctrl+B'}, type "
                f"{_length(props.get('offset', 0), mm)}" + (f", scroll the wheel to {segments} segments" if segments else "")
                + ", Enter.", "Bevel (Ctrl+B)")
    if op == "mesh.loopcut_slide":
        cuts = _macro(step, "mesh.loopcut").get("number_cuts", 1)
        slide = _macro(step, "transform.edge_slide").get("value", 0)
        edge = _cut_across(step.get("after") or {})
        return ("Loop cut", "Press Ctrl+R and point at " + (edge or "an edge across the ring you want to cut") +
                (f", scroll the wheel to {cuts} cuts" if cuts > 1 else "") + ", click once" +
                (f", then slide it (factor {_number(slide)}) and click." if slide else
                 ", then right-click to keep it centred."), "Loop Cut (Ctrl+R)")
    if op in ("transform.translate", "transform.resize", "transform.rotate", "transform.shrink_fatten"):
        what = "the selection" if step.get("mode") == "EDIT" else "the object"
        points = (step.get("before") or {}).get("points")
        if step.get("mode") == "EDIT" and points is not None:
            what = "the point" if len(points) == 1 else "the points"
        if op == "transform.translate":
            if step.get("mode") == "EDIT" and (step.get("before") or {}).get("verts") == 1:
                return ("Move the point to the first corner", f"Press G, {_move_text(props, mm)}.", "Move (G)")
            return ("Move", f"{select} Press G, {_move_text(props, mm)}.", "Move (G)")
        if op == "transform.shrink_fatten":
            return ("Shrink/Fatten", f"{select} Press Alt+S, type {_length(props.get('value', 0), mm)}, Enter.", "Shrink/Fatten")
        if op == "transform.resize":
            value = props.get("value") or [1, 1, 1]
            if max(value) - min(value) < 1e-6:
                return ("Scale", f"{select} Press S, type {_number(value[0])}, Enter.", "Scale (S)")
            axes = [(a, v) for a, v in zip("XYZ", value) if abs(v - 1) > 1e-6]
            return ("Scale", f"{select} Press S, then " + "; ".join(f"{_axis(a, props)}, type {_number(v)}" for a, v in axes) +
                    ", Enter.", "Scale (S)")
        import math as _m
        axis = props.get("orient_axis", "Z")
        return ("Rotate", f"{select} Press R, then {_axis(axis, props)}, type {_number(round(_m.degrees(props.get('value', 0)), 3))}, "
                "Enter.", "Rotate (R)")
    if op in ("mesh.duplicate_move", "object.duplicate_move", "object.duplicate_move_linked"):
        key = "Alt+D" if op.endswith("linked") else "Shift+D"
        source = f"Select {step['source']}. " if step.get("source") and step.get("mode") != "EDIT" else ""
        return ("Duplicate", f"{select}{source}Press {key}, {_move_text(_macro(step, 'transform.translate'), mm)}.",
                f"Duplicate ({key})")
    if op == "object.modifier_apply":
        settings, kind = _recorded_modifier(step, mm)
        return (f"Apply a {kind} modifier", f"Properties ▸ Modifiers (wrench) ▸ Add Modifier ▸ {kind}. {settings}"
                "Then open the modifier's ▾ menu ▸ Apply (Ctrl+A over the panel): the result becomes the mesh.",
                f"Apply {kind}")
    simple = {
        "mesh.delete": ("Delete", lambda: f"{select} Press X ▸ " + {"VERT": "Vertices", "EDGE": "Edges", "FACE": "Faces",
                   "EDGE_FACE": "Only Edges & Faces", "ONLY_FACE": "Only Faces"}.get(props.get("type", "VERT"), "Vertices") + "."),
        "mesh.dissolve_edges": ("Dissolve edges", lambda: f"{select} Press X ▸ Dissolve Edges."),
        "mesh.dissolve_faces": ("Dissolve faces", lambda: f"{select} Press X ▸ Dissolve Faces."),
        "mesh.dissolve_verts": ("Dissolve vertices", lambda: f"{select} Press X ▸ Dissolve Vertices."),
        "mesh.dissolve_limited": ("Limited dissolve", lambda: f"{select} Press X ▸ Limited Dissolve."),
        "mesh.merge": ("Merge", lambda: f"{select} Press M ▸ " + {"CENTER": "At Center", "CURSOR": "At Cursor", "COLLAPSE": "Collapse",
                  "FIRST": "At First", "LAST": "At Last"}.get(props.get("type", "CENTER"), "At Center") + "."),
        "mesh.remove_doubles": ("Merge by distance", lambda: f"{select} Mesh ▸ Clean Up ▸ Merge by Distance" +
                                (f", distance {_length(props['threshold'], mm)}." if 'threshold' in props else ".")),
        "mesh.edge_face_add": ("Fill", lambda: f"{select} Press F to fill."),
        "mesh.fill_grid": ("Grid fill", lambda: f"{select} Face ▸ Grid Fill."),
        "mesh.bridge_edge_loops": ("Bridge edge loops", lambda: f"{select} Edge ▸ Bridge Edge Loops."),
        "mesh.subdivide": ("Subdivide", lambda: f"{select} Edge ▸ Subdivide" +
                           (f", Number of Cuts {props['number_cuts']}." if 'number_cuts' in props else ".")),
        "mesh.knife_tool": ("Knife", lambda: "Press K, click along the cut and press Enter."),
        "mesh.separate": ("Separate", lambda: f"{select} Press P ▸ {props.get('type', 'SELECTED').title()}."),
        "mesh.flip_normals": ("Flip normals", lambda: f"{select} Mesh ▸ Normals ▸ Flip."),
        "mesh.normals_make_consistent": ("Recalculate normals", lambda: f"{select} Press Shift+N."),
        "curve.subdivide": ("Subdivide", lambda: f"{select} Right-click ▸ Subdivide" +
                            (f", Number of Cuts {props['number_cuts']}." if 'number_cuts' in props else
                             " (a new point between each two selected ones).")),
        "curve.cyclic_toggle": ("Close the curve", lambda: f"{select} Press Alt+C to close the curve into a loop."),
        "curve.make_segment": ("Make segment", lambda: f"{select} Press F to join the two selected end points."),
        "curve.delete": ("Delete points", lambda: f"{select} Press X ▸ " +
                         {"VERT": "Vertices", "SEGMENT": "Segments"}.get(props.get("type", "VERT"), "Vertices") + "."),
        "curve.handle_type_set": ("Handle type", lambda: f"{select} Press V ▸ " +
                                  str(props.get("type", "AUTOMATIC")).replace("_", " ").title() + "."),
        "curve.switch_direction": ("Switch direction", lambda: f"{select} Segments ▸ Switch Direction."),
        "transform.tilt": ("Tilt", lambda: f"{select} Press Ctrl+T, type {_number(round(__import__('math').degrees(props.get('value', 0)), 2))}, Enter."),
        "object.join": ("Join", lambda: (f"Select {', '.join(step['joined'])}, then Shift+click {step['object']} last "
                                         f"so it is the active one, and press Ctrl+J: they become one object, "
                                         f"{step['object']}." if step.get("joined") else
                                         "Select the parts, the target last, and press Ctrl+J.")),
        "object.shade_smooth": ("Shade smooth", lambda: "Object ▸ Shade Smooth."),
        "object.shade_flat": ("Shade flat", lambda: "Object ▸ Shade Flat."),
        "object.transform_apply": ("Apply transform", lambda: "Press Ctrl+A ▸ " + ", ".join(
            k.title() for k in ("location", "rotation", "scale") if props.get(k, k != "location")) + "."),
    }
    if op in simple:
        title, text = simple[op]
        return title, text().strip(), title
    details = ", ".join(f"{k.replace('_', ' ')} {_plain(v)}" for k, v in props.items()
                        if not k.startswith(("orient", "release", "use_proportional", "proportional", "snap", "mirror")))
    return (label, f"{select} {label}: press F3 and type “{label}”." + (f" Settings: {details}." if details else ""),
            label)


def _draws(step):
    """One side of an outline: a single point is extruded."""
    before = step.get("before") or {}
    return step.get("op") == "mesh.draw_outline" or "extrude" in step.get("op", "") and before.get("verts") == 1 and not before.get("edges")


PLACING = ("transform.translate", "transform.rotate", "transform.resize", "object.transform_apply")


def _phase(step):
    op = step.get("op", "")
    if op == "start" or "primitive_" in op and step.get("mode") != "EDIT" or op.startswith("object.duplicate"):
        return "make"
    if step.get("mode") == "EDIT":
        return "edit"
    if op in PLACING:
        return "place"
    if op == "curve.settings":
        return "settings"
    if op in ("object.convert", "object.shade_smooth", "object.shade_flat", "object.shade_auto_smooth"):
        return "finish"
    return op


def _feature_title(name, steps):
    """A design-level name for one Edit Mode feature, from the tools it uses."""
    import math
    ops = [s.get("op", "") for s in steps]
    if any(op.startswith("curve.") or "points" in (s.get("before") or {}) for op, s in zip(ops, steps)):
        return f"Draw the {name}'s path"
    spin = next((s for s in steps if s.get("op") == "mesh.spin"), None)
    if spin and (spin.get("props") or {}).get("dupli"):
        return "Make one and copy it all the way round"
    if spin:
        angle = round(math.degrees((spin.get("props") or {}).get("angle", 2 * math.pi)))
        shape = "a ring" if angle >= 359 else "half a shell" if angle == 180 else f"a {angle}° sweep"
        return f"Draw a profile and spin it into {shape}" if len(steps) > 1 else f"Spin the profile into {shape}"
    if any(_draws(s) for s in steps):
        return f"Draw the {name}'s outline"
    if ops == ["mesh.edge_face_add", "mesh.extrude_region_move"]:
        return "Fill the outline and pull it up"
    first = steps[0].get("before") or {}
    facing = _facing(first.get("normal"))
    face = f"the {facing} face" if facing else "the selected faces"
    extrudes = [s for s in steps if "extrude" in s.get("op", "")]
    if "mesh.inset" in ops and extrudes:
        depth = (_macro(extrudes[-1], "transform.translate").get("value") or [0, 0, 0])[2] or \
            _macro(extrudes[-1], "transform.shrink_fatten").get("value", 0)
        return f"{'Recess' if depth < 0 else 'Raise a boss on'} {face}"
    if extrudes and "transform.rotate" in ops:
        return "Extrude the end in stages and bend it" if len(extrudes) > 1 else f"Extrude {face} and tilt it"
    if extrudes:
        return f"Extend {face}" if len(extrudes) == 1 else f"Extend {face} in {len(extrudes)} stages"
    named = {"mesh.bevel": "Round the edges", "mesh.loopcut_slide": "Add an edge loop", "mesh.inset": f"Inset {face}",
             "mesh.subdivide": "Add more faces to shape", "mesh.delete": "Cut away part of the mesh",
             "mesh.bridge_edge_loops": "Bridge the two openings", "mesh.merge": "Merge points together",
             "mesh.duplicate_move": "Copy the piece", "mesh.edge_face_add": "Fill the opening"}
    for op in ops:
        if op in named:
            return named[op]
    if first.get("all"):
        return f"Shape the whole {name}"
    return f"Reshape part of the {name}"


def _design_sections(name, steps):
    """Steps grouped the way a designer thinks: make the part, shape each
    feature, finish it, put it in place. Returns (title, step indices)."""
    out = []
    for k, step in enumerate(steps):
        phase = _phase(step)
        last = out[-1] if out else None
        if phase == "edit":
            # a new feature starts where the author made a new selection
            fresh = bool(step.get("picks")) or step.get("reselected") is not False
            if last and last[0] == "edit" and not fresh:
                last[1].append(k)
                continue
            out.append(["edit", [k], True])
            continue
        if phase == "place" and last and last[0] == "make" and step.get("op") in ("transform.resize", "object.transform_apply") \
                and not any(steps[i].get("op") in ("transform.translate", "transform.rotate") for i in last[1][1:]):
            last[1].append(k)            # sizing right after adding it belongs to making it
            continue
        if last and last[0] == phase and phase in ("place", "settings", "finish"):
            last[1].append(k)
            continue
        if phase == "finish" and last and last[0] == "settings":
            last[1].append(k)
            last[0] = "settings+finish"
            continue
        out.append([phase, [k], False])
    titled = []
    for phase, members, _ in out:
        group = [steps[i] for i in members]
        ops = [s.get("op", "") for s in group]
        if phase == "make":
            kind = ops[0].split("primitive_")[-1][:-len("_add")] if "primitive_" in ops[0] else ""
            shape = (f"{CURVE_PRIMITIVES[kind]} curve" if ops[0].startswith("curve.") and kind in CURVE_PRIMITIVES
                     else PRIMITIVES.get(kind, kind.replace("_", " ")))
            shape = "UV sphere" if shape == "UV Sphere" else shape.lower().replace("bézier", "Bézier")
            what = ("a copy" if ops[0].startswith("object.duplicate") else "the mesh already in the file"
                    if ops[0] == "start" else ("an " if shape[0] in "aeiou" else "a ") + shape)
            title = (f"Start the {name} from {what}" if name and what != "a copy" else f"Start from {what}") + (" and size it" if len(group) > 1 else "")
        elif phase == "edit":
            title = _feature_title(name, group)
        elif phase == "place":
            title = (f"Put the {name} in place" if "transform.translate" in ops else
                     f"Turn the {name}" if ops == ["transform.rotate"] * len(ops) else f"Size the {name}")
        elif phase.startswith("settings"):
            props = {k: v for s in group for k, v in (s.get("props") or {}).items()}
            title = (f"Give the {name} thickness" if props.get("bevel_depth") else
                     f"Give the {name} height" if props.get("extrude") else f"Set how the {name} is drawn")
            if "object.convert" in ops:
                title += " and make it a mesh"
        elif phase == "finish" and any("others" in s for s in group):
            title = "Make the cuts stay"
        elif phase == "finish":
            title = f"Turn the {name} into a mesh" if "object.convert" in ops else "Smooth its shading"
        elif phase == "object.join":
            title = f"Join the pieces into one {name}"
        elif phase == "object.modifier_apply":
            title = _teach(group[0], None)[0]
        else:
            title = _teach(group[0], None)[0]
        if titled and titled[-1][0] == title:
            titled[-1][1].extend(members)
        else:
            titled.append((title, list(members)))
    # Copy, turn, copy, turn …: one section, "Make 5 copies, turning each one"
    merged = []
    for title, members in titled:
        if merged and title != "Start from a copy" and merged[-1][0].startswith("Make ") and \
                title.startswith(("Turn the", "Put the", "Start from a copy")):
            merged[-1][1].extend(members)
            continue
        if title.startswith(("Turn the", "Put the")) and len(merged) >= 1 and merged[-1][0] == "Start from a copy" and \
                len(merged) >= 2 and merged[-2][0].startswith(("Make ", "Put the", "Turn the")):
            copy = merged.pop()
            merged.append(["Make copies", copy[1] + members])
            continue
        if merged and merged[-1][0] == "Make copies" and title == "Start from a copy":
            merged[-1][1].extend(members)
            continue
        merged.append([title, list(members)])
    for entry in merged:
        if entry[0] == "Make copies":
            count = sum(1 for i in entry[1] if steps[i].get("op", "").startswith("object.duplicate"))
            turns = any(steps[i].get("op") == "transform.rotate" for i in entry[1])
            entry[0] = f"Make {count} {'copy' if count == 1 else 'copies'}" + (", turning each one" if turns else ", moving each one")
    return [tuple(entry) for entry in merged]


def export_player(destination):
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" or
                    (obj.type == "CURVE" and _mesh_snapshot(obj, len(obj.modifiers))["v"])]
    if not mesh_objects:
        raise ValueError("The Blender file has no mesh objects to inspect.")
    mesh_objects = _ordered(mesh_objects)
    mm = _mm_per_unit()
    users = {}
    for obj in mesh_objects:
        for other, modifier in _tools(obj):
            users.setdefault(other.name, []).append((obj.name, modifier))
    recording = _load_recording()
    # The Recorder notes the millimetres per unit the author worked in; the Blender lesson uses the same number
    # (source_scale), so the Studio's step text does too (Radial: scene scale 1 m, recorded 1 mm per unit).
    if recording and float(recording.get("mm_per_unit") or 0) > 0:
        mm = float(recording["mm_per_unit"])
    recorded = _recorded_by_object(recording, mesh_objects)
    items = _plan(mesh_objects, users, mm, recorded, (recording or {}).get("shown") or ())
    planned = sum(1 if "plain" in item else len(_shape_modifiers(item["obj"])) +
                  max(1, len(recorded.get(item["obj"].name, ()))) for item in items)
    if planned > MAX_STEPS:
        raise ValueError(f"This file needs {planned} steps even after grouping copies and plain objects "
                         f"(the limit is {MAX_STEPS}); save the part you want to teach in its own .blend file.")

    operations, frames, step_text, chapters, units = [], {}, {}, [], []
    used_vertices = 0
    ordinal = 0
    if recorded:
        # With a recording, teach the parts in the order the author made them.
        first = {}
        for index, step in enumerate((recording or {}).get("steps", [])):
            first.setdefault(step.get("object"), index)
        items.sort(key=lambda item: -1 if "plain" in item else first.get(item["obj"].name, -1))
        items.sort(key=lambda item: "plain" in item)
    queue, done, waiting = list(items), set(), {}
    while queue:
        item = queue.pop(0)
        chapter_id = "object-%02d" % (len(chapters) + 1)
        if "plain" in item:
            group = item["plain"]
            ordinal += 1
            step_id = "blender-source-%04d" % ordinal
            mesh = {"v": [], "t": [], "s": []}
            for member in group:
                part = _mesh_snapshot(member, len(member.modifiers))
                offset = len(mesh["v"]) // 3
                mesh["v"].extend(part["v"])
                mesh["t"].extend(index + offset for index in part["t"])
            used_vertices += len(mesh["v"]) // 3
            if used_vertices > MAX_FRAME_VERTICES:
                raise ValueError("Modifier snapshots exceed the 350,000 vertex export limit.")
            label = f"Other parts ({len(group)} objects)"
            how = (f"These {len(group)} objects have no modifiers that change their shape, so the file stores only their "
                   f"final shape: {_names(group)}. They are shown together; together they measure {_size_text(mesh, mm)}.")
            effects = sorted({m.type.replace("_", " ").title() for member in group for m in member.modifiers})
            if effects:
                how += (" Some carry " + ", ".join(effects) + " modifiers (simulation or effect settings), "
                        "which do not change the saved shape.")
            tool = "Existing meshes · history unavailable"
            frames[step_id] = mesh
            operations.append({"id": step_id, "operator": tool,
                               "args": {"objects": [member.name for member in group], "settings": {}, "changed": []},
                               "source_name": label, "duration": 3, "execution_status": "observed"})
            step_text[step_id] = {"title": label, "how": how, "tool": tool,
                                  "tool_why": "Observed in the uploaded Blender file.",
                                  "tip": "The source file does not store prior mesh-edit history."}
            chapters.append({"id": chapter_id, "title": label, "step_ids": [step_id], "script": []})
            units.append({"id": "unit-%04d" % ordinal, "title": label, "step_ids": [step_id]})
            continue
        obj, twins = item["obj"], item["copies"]
        resume = item.get("resume")      # continuing after the tool its next modifier uses was taught
        role = users.get(obj.name)
        title = obj.name + (" (tool for " + ", ".join(f"{u} ▸ {m.name}" for u, m in role) + ")" if role else "")
        if twins:
            title += f" (+{len(twins)} {'copy' if len(twins) == 1 else 'copies'})"
        if resume is not None:
            title = obj.name + " (continued)"
        chapter = {"id": chapter_id, "title": title, "step_ids": [], "script": []}
        all_modifiers = list(obj.modifiers)
        history = recorded.get(obj.name, []) if resume is None else []
        start = (recording or {}).get("start", {}).get(obj.name)
        # A copy made with Shift+D/Alt+D brings its source's modifiers along.
        made = next((s for s in recorded.get(obj.name, []) if s.get("op", "").startswith("object.duplicate")), None)
        source = bpy.data.objects.get(made.get("source", "")) if made else None
        inherited = {m.name: m for m in source.modifiers} if source is not None and source is not obj else {}
        if history and start and start.get("t") and not history[0].get("op", "").startswith("mesh.primitive_"):
            history = [{"op": "start", "after": start}] + history
        history = [step for step in history if not _no_change(step)]
        mode = "OBJECT"
        taught = []
        for number, step in enumerate(history):
            ordinal += 1
            step_id = "blender-source-%04d" % ordinal
            mesh = {key: step["after"].get(key, []) for key in ("v", "t", "s")}
            if step["after"].get("e") and not mesh["s"]:
                mesh["e"] = step["after"]["e"]     # only edges selected (a Loop Cut): drawn as lines
            if step["op"] == "start":
                mesh["s"] = []      # what happened to be selected before recording is not part of the lesson
            used_vertices += len(mesh["v"]) // 3
            if used_vertices > MAX_FRAME_VERTICES:
                raise ValueError("Recorded snapshots exceed the 350,000 vertex export limit.")
            if step["op"] == "start":
                label, tool = f"Start from the {obj.name}", "Existing mesh"
                how = (f"The {obj.name} is already in the scene: a mesh of {len(mesh['v']) // 3} vertices, "
                       f"{_size_text(mesh, mm)}. We shape it from here.")
            else:
                step = dict(step, follows_edit=mode == "EDIT")
                label, how, tool = _teach(step, mm)
                if step.get("mode") == "EDIT" and mode != "EDIT":
                    how = f"Select {step.get('object') or obj.name} and press Tab for Edit Mode. " + how
                elif step.get("mode") != "EDIT" and mode == "EDIT":
                    how = "Press Tab to go back to Object Mode. " + how
                mode = step.get("mode") or "OBJECT"
                if number == (1 if history[0].get("op") == "start" else 0):
                    how += _naming_text(step, obj)
                if history[number] is made and inherited:
                    kept = [m.name for m in _shape_modifiers(obj) if m.name in inherited]
                    if kept:
                        how += (f" The copy keeps {made['source']}'s " + " and ".join(
                            [", ".join(kept[:-1])] * (len(kept) > 1) + kept[-1:]) +
                            (" modifier." if len(kept) == 1 else " modifiers."))
                how = " ".join(how.split())
            frames[step_id] = mesh
            operations.append({"id": step_id, "operator": tool,
                               "args": {"object": obj.name, "recorded": {k: step.get(k) for k in
                                                                       ("op", "props", "macros", "mode", "before", "seq", "moves", "seqs")
                                                                       if step.get(k) is not None},
                                        "settings": {}, "changed": []},
                               "source_name": obj.name, "duration": 3, "execution_status": "recorded"})
            step_text[step_id] = {"title": label, "how": how, "tool": tool,
                                  "tool_why": "Recorded while the author modeled it (exCAMple Recorder).",
                                  "tip": "Orange faces are the ones selected after this step."}
            chapter["step_ids"].append(step_id)
            taught.append((step, step_id))
        for title, members in _design_sections(obj.name, [s for s, _ in taught]):
            units.append({"id": "unit-%04d" % (len(units) + 1), "title": title,
                          "step_ids": [taught[k][1] for k in members]})
        if history and mode == "EDIT":
            how_tail = " Press Tab to go back to Object Mode before adding modifiers."
            step_text[chapter["step_ids"][-1]]["how"] += how_tail
        # Stage 0 is the mesh as modeled, before any modifier; then one stage per shape modifier.
        shape_modifiers = _shape_modifiers(obj)
        later = {other["obj"].name for other in queue if "obj" in other}
        for position, modifier in enumerate(([] if history or resume is not None else [None]) +
                                            shape_modifiers[resume or 0:]):
            if modifier is not None:
                tools = [other.name for other, m in _tools(obj) if m.name == modifier.name and other.name in later
                         and other.name not in done]
                if tools:
                    waiting.setdefault(tools[0], []).append(
                        {"obj": obj, "copies": twins, "resume": shape_modifiers.index(modifier)})
                    break
                copied = inherited.get(modifier.name)
                if copied is not None and copied.type == modifier.type:
                    mine = _changed(modifier, mm) + _changed(modifier, mm, True)
                    theirs = _changed(copied, mm) + _changed(copied, mm, True)
                    if all(entry in theirs for entry in mine) and len(mine) == len(theirs):
                        continue        # came with the copy unchanged: nothing to do
            ordinal += 1
            step_id = "blender-source-%04d" % ordinal
            stage_index = 0 if modifier is None else all_modifiers.index(modifier) + 1
            mesh = _mesh_snapshot(obj, stage_index)
            shown = obj.name in ((recording or {}).get("shown") or ())
            if shown:                       # finished parts without steps: all of them at once, in a colour of their own
                for twin in twins:
                    more, first = _mesh_snapshot(twin, stage_index), len(mesh["v"]) // 3
                    mesh["v"].extend(more["v"])
                    mesh["t"].extend(index + first for index in more["t"])
                mesh.update(s=[], shown=True)
            used_vertices += len(mesh["v"]) // 3
            if used_vertices > MAX_FRAME_VERTICES:
                raise ValueError("Modifier snapshots exceed the 350,000 vertex export limit.")
            if modifier is None:
                count = len(mesh["v"]) // 3
                label = f"The finished {obj.name}"
                how = (f"The {obj.name} comes ready-made: a mesh of {count} vertices, {_size_text(mesh, mm)}. "
                       "The file does not say how it was modeled, so copy its shape from the picture.")
                if role:
                    how += (" It is used by " + ", ".join(f"the {m.name} modifier on {u}" for u, m in role) +
                            ("; it is hidden in the saved file." if obj.hide_get() or obj.hide_render else "."))
                if twins:
                    how += (f" The file has {len(twins)} more {'copy' if len(twins) == 1 else 'copies'} of it with the same mesh "
                            f"and modifiers ({_names(twins)}): make this one, then copy it with Object ▸ Duplicate Linked "
                            "(Alt+D) and move each copy into place.")
                other = [m for m in all_modifiers if m.type in NON_SHAPE]
                if other:
                    how += (" Its " + ", ".join(m.name for m in other) +
                            (" modifier does" if len(other) == 1 else " modifiers do") +
                            " not change the saved shape (simulation or effect settings), so no step teaches it.")
                if shown:
                    label, how = f"{obj.name}: finished", "No steps for this part yet. It is in place already, in blue."
                settings, changed = {}, []
                tool = "Existing mesh · history unavailable"
                tip = "The source file does not store prior mesh-edit history."
            else:
                label = MODIFIER_LABELS.get(modifier.type, modifier.type.replace("_", " ").title())
                if modifier.type == "BOOLEAN":
                    label = {"DIFFERENCE": "Cut with a Boolean", "UNION": "Join with a Boolean",
                             "INTERSECT": "Keep the overlap (Boolean)"}.get(modifier.operation, label)
                settings = _settings(modifier)
                changed = _changed(modifier, mm)
                advanced = _changed(modifier, mm, True)
                set_text = ("Set " + ", ".join(f"{name} {value}" for name, value in changed) + ".") if changed else \
                    "Keep the default settings."
                if advanced:
                    set_text += " Under Advanced: " + ", ".join(f"{name} {value}" for name, value in advanced) + "."
                changed = changed + advanced
                how = f"Select {obj.name}. In Properties ▸ Modifiers (wrench), {_menu_path(modifier)}. {set_text}"
                cutter = getattr(modifier, "object", None) if modifier.type == "BOOLEAN" else None
                if cutter is not None and (cutter.hide_get() or cutter.hide_render):
                    how += f" Then hide {cutter.name} (select it, H) to see the cut."
                copied = inherited.get(modifier.name)
                if copied is not None and copied.type == modifier.type:
                    theirs = _changed(copied, mm) + _changed(copied, mm, True)
                    new = [(name, value) for name, value in changed if (name, value) not in theirs]
                    label = f"Adjust the copied {MODIFIER_LABELS.get(modifier.type, modifier.type.title()).split(' ')[0]}"
                    how = (f"Select {obj.name}. In Properties ▸ Modifiers (wrench), the {modifier.name} modifier came "
                           f"with the copy of {source.name}: set " + ", ".join(f"{n} {v}" for n, v in new) + ".")
                if modifier.type == "NODES" and str(settings.get("node_group", "")).startswith(SMOOTH_GROUPS):
                    label = "Smooth shading by angle"
                    how = (f"Select {obj.name}. Object menu ▸ Shade Auto Smooth: faces meeting at a small angle look smooth, "
                           "sharper edges stay crisp. Blender adds this as a modifier; the shape itself does not change.")
                elif modifier.type == "NODES" and settings.get("node_group"):
                    how += f" Its node group {settings['node_group']} ({settings.get('node_count', 0)} nodes) is not turned into steps."
                if not modifier.show_viewport:
                    how += " This modifier is turned off in the saved file (its eye icon), so the shape does not change."
                tool = "Blender " + modifier.type.replace("_", " ").title()
                tip = "Modifier settings are read from the saved file; the order in which the author added them is the stack order."
            frames[step_id] = mesh
            object_state = {"parent": obj.parent.name if obj.parent else None,
                            "location": _plain(obj.location), "rotation_euler": _plain(obj.rotation_euler),
                            "scale": _plain(obj.scale), "world_matrix": [_plain(row) for row in obj.matrix_world],
                            "collections": [collection.name for collection in obj.users_collection],
                            "hidden_in_viewport": obj.hide_get(), "hidden_in_render": obj.hide_render}
            operations.append({"id": step_id, "operator": tool,
                               "args": {"object": obj.name, "object_state": object_state,
                                        "modifier": modifier.name if modifier else None, "settings": settings,
                                        "changed": [[name, value] for name, value in changed]},
                               "source_name": obj.name, "duration": 3, "execution_status": "observed"})
            step_text[step_id] = {"title": label if modifier is None else f"{label} · {modifier.name}",
                                  "how": how, "tool": tool,
                                  "tool_why": "Observed in the uploaded Blender file.",
                                  "tip": tip}
            chapter["step_ids"].append(step_id)
            units.append({"id": "unit-%04d" % ordinal, "title": label, "step_ids": [step_id]})
        if chapter["step_ids"]:
            chapters.append(chapter)
        done.add(obj.name)
        queue[0:0] = waiting.pop(obj.name, [])

    # The final reference contains all visible mesh objects at their saved
    # modifier settings, while each step frame isolates its source object.
    reference = {"v": [], "t": [], "s": []}
    for obj in mesh_objects:
        if obj.hide_get() or obj.hide_render:
            continue
        mesh = _mesh_snapshot(obj, len(obj.modifiers))
        offset = len(reference["v"]) // 3
        reference["v"].extend(mesh["v"])
        reference["t"].extend(index + offset for index in mesh["t"])
        used_vertices += len(mesh["v"]) // 3
        if used_vertices > MAX_FRAME_VERTICES:
            raise ValueError("Modifier snapshots and final reference exceed the 350,000 vertex export limit.")
    if not reference["t"]:
        raise ValueError("No visible mesh geometry could be evaluated.")

    source_path = Path(bpy.data.filepath).name if bpy.data.filepath else "unsaved Blender document"
    report = {"source": source_path, "objects": len(mesh_objects),
              "object_hierarchy": [{"object": obj.name, "parent": obj.parent.name if obj.parent else None,
                                    "collections": [collection.name for collection in obj.users_collection],
                                    "world_matrix": [_plain(row) for row in obj.matrix_world]}
                                   for obj in mesh_objects],
              "objects_with_modifiers": sum(bool(obj.modifiers) for obj in mesh_objects),
              "modifier_stages": sum(len(obj.modifiers) for obj in mesh_objects),
              "observed_steps": len(operations),
              "recorded_steps": sum(len(v) for v in recorded.values()), "mm_per_blender_unit": mm, "manual_edit_history": "not available from a standard .blend file",
              "geometry": "captured at each observed modifier prefix using Blender's evaluated dependency graph"}
    model = {"id": "blender-source-" + _safe_id(Path(source_path).stem),
             "title": Path(source_path).stem or "Blender model", "operations": operations,
             "content": {"chapters": chapters, "follow_units": units, "steps": step_text,
                         "generator": {"name": "rules"}},
             "frames": frames, "reference": reference,
             "validation": {"grade": "Observed Blender modifier states", "solver": "Blender", "runs": [],
                            "operations_hash": "", "status": "observed"},
             "provenance": {"source": source_path,
                            "verified": "Object hierarchy, modifier settings and evaluated modifier-prefix geometry were read from Blender.",
                            "geometry_available": True, "unresolved_count": 0,
                            "object_count": len(mesh_objects), "object_count_with_modifiers": sum(bool(obj.modifiers) for obj in mesh_objects),
                            "modifier_stage_count": sum(len(obj.modifiers) for obj in mesh_objects),
                            "recorded_step_count": sum(len(steps) for steps in recorded.values()),
                            "history_limit": ("Modeling steps were recorded with the exCAMple Recorder; objects modeled before "
                                              "recording show their starting shape only." if recorded else
                                              "The .blend modifier stack is available; prior manual edits and original action order are not stored.")},
             "native": False}
    if (recording or {}).get("groups"):
        model["groups"] = recording["groups"]
    package = {"format": PLAYER_FORMAT, "models": [model], "provenance": {"source": "Blender modifier analysis", **report}}
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(package, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return report


def _destination():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) != 1:
        raise SystemExit("Usage: blender --background --factory-startup --disable-autoexec model.blend --python blend_to_player.py -- tutorial-player.json")
    return args[0]


if __name__ == "__main__":
    print(json.dumps(export_player(_destination()), indent=2))
