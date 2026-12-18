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


PLAYER_FORMAT = "excample.viewer.v1"
MAX_STEPS = 200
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
    "REMESH": "Remesh geometry", "SCREW": "Screw / revolve geometry",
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


def _ordered(mesh_objects):
    """Scene order, except that an object another one uses (a hidden Boolean
    cutter) comes just before its first user."""
    done, out = set(), []
    def visit(obj, path=()):
        if obj.name in done or obj in path:
            return
        for other, _ in _operands(obj):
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


def _settings_text(settings):
    values = [(key, value) for key, value in settings.items()
              if key not in {"enabled_in_viewport", "enabled_in_render"}]
    if not values:
        return "No readable public settings were exposed for this modifier."
    return "Recorded settings: " + "; ".join(f"{key} = {json.dumps(value, ensure_ascii=False)}"
                                            for key, value in values) + "."


def _shape_modifiers(obj):
    return [m for m in obj.modifiers if m.type not in NON_SHAPE]


def _names(objects, limit=8):
    names = [obj.name for obj in objects]
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _plan(mesh_objects, users, mm):
    """What to teach: one item per object, except that copies (same mesh and
    same modifier settings) are taught once, and many plain objects (no shape
    modifier, not a tool) are shown together as one step."""
    leaders, copies = [], {}
    for obj in mesh_objects:
        key = None
        if obj.name not in users:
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
    plain = [(obj, group) for obj, group in leaders if not _shape_modifiers(obj) and obj.name not in users]
    if len(plain) <= PLAIN_LIMIT:
        plain = []
    items = [{"obj": obj, "copies": group[1:]} for obj, group in leaders if (obj, group) not in plain]
    if plain:
        items.append({"plain": [member for _, group in plain for member in group]})
    return items


def export_player(destination):
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not mesh_objects:
        raise ValueError("The Blender file has no mesh objects to inspect.")
    mesh_objects = _ordered(mesh_objects)
    mm = _mm_per_unit()
    users = {}
    for obj in mesh_objects:
        for other, modifier in _operands(obj):
            users.setdefault(other.name, []).append((obj.name, modifier))
    items = _plan(mesh_objects, users, mm)
    planned = sum(1 if "plain" in item else len(_shape_modifiers(item["obj"])) + 1 for item in items)
    if planned > MAX_STEPS:
        raise ValueError(f"This file needs {planned} steps even after grouping copies and plain objects "
                         f"(the limit is {MAX_STEPS}); save the part you want to teach in its own .blend file.")

    operations, frames, step_text, chapters, units = [], {}, {}, [], []
    used_vertices = 0
    ordinal = 0
    for item in items:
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
        role = users.get(obj.name)
        title = obj.name + (" (tool for " + ", ".join(f"{u} ▸ {m.name}" for u, m in role) + ")" if role else "")
        if twins:
            title += f" (+{len(twins)} {'copy' if len(twins) == 1 else 'copies'})"
        chapter = {"id": chapter_id, "title": title, "step_ids": [], "script": []}
        all_modifiers = list(obj.modifiers)
        # Stage 0 is the mesh as modeled, before any modifier; then one stage per shape modifier.
        for modifier in [None] + _shape_modifiers(obj):
            ordinal += 1
            step_id = "blender-source-%04d" % ordinal
            stage_index = 0 if modifier is None else all_modifiers.index(modifier) + 1
            mesh = _mesh_snapshot(obj, stage_index)
            used_vertices += len(mesh["v"]) // 3
            if used_vertices > MAX_FRAME_VERTICES:
                raise ValueError("Modifier snapshots exceed the 350,000 vertex export limit.")
            if modifier is None:
                count = len(obj.data.vertices)
                label = "Starting mesh"
                how = (f"{obj.name} starts as a mesh of {count} vertices, {_size_text(mesh, mm)}. "
                       "How it was modeled before the file was saved is not stored in a .blend file, so this step shows the shape only.")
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
                how = (f"Select {obj.name}. In Properties ▸ Modifiers (wrench), {_menu_path(modifier)}. {set_text} "
                       f"Result: {_size_text(mesh, mm)}.")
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
        chapters.append(chapter)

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
              "observed_steps": len(operations), "mm_per_blender_unit": _mm_per_unit(), "manual_edit_history": "not available from a standard .blend file",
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
                            "history_limit": "The .blend modifier stack is available; prior manual edits and original action order are not stored."},
             "native": False}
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
