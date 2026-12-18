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
            vertices = [list(matrix @ vertex.co) for vertex in mesh.vertices]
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


def export_player(destination):
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not mesh_objects:
        raise ValueError("The Blender file has no mesh objects to inspect.")
    planned = sum(max(1, len(obj.modifiers)) for obj in mesh_objects)
    if planned > MAX_STEPS:
        raise ValueError("This file has more than 200 mesh/modifier stages; split the project before exporting.")

    operations, frames, step_text, chapters, units = [], {}, {}, [], []
    used_vertices = 0
    ordinal = 0
    for obj in mesh_objects:
        chapter_id = "object-%02d" % (len(chapters) + 1)
        chapter = {"id": chapter_id, "title": obj.name, "step_ids": [], "script": []}
        stages = list(obj.modifiers) or [None]
        for stage_index, modifier in enumerate(stages, 1):
            ordinal += 1
            step_id = "blender-source-%04d" % ordinal
            if modifier is None:
                label = "Existing mesh · prior modeling steps were not saved"
                how = (f"Inspect the existing mesh {obj.name}. This Blender file contains no modifier stack for this object, "
                       "so its earlier construction steps cannot be recovered from the file.")
                settings = {}
                enabled_count = 0
                tool = "Existing mesh · history unavailable"
            else:
                label = MODIFIER_LABELS.get(modifier.type, modifier.type.replace("_", " ").title())
                settings = _settings(modifier)
                how = (f"Review the {modifier.name} {label.lower()} modifier on {obj.name}. "
                       f"{_settings_text(settings)} The geometry shows this modifier's position in the saved stack; "
                       "the file does not contain the author's full edit chronology." +
                       (" The modifier is disabled in the saved viewport state." if not modifier.show_viewport else ""))
                enabled_count = stage_index
                tool = "Blender " + modifier.type.replace("_", " ").title()
            mesh = _mesh_snapshot(obj, enabled_count)
            used_vertices += len(mesh["v"]) // 3
            if used_vertices > MAX_FRAME_VERTICES:
                raise ValueError("Modifier snapshots exceed the 350,000 vertex export limit.")
            frames[step_id] = mesh
            object_state = {"parent": obj.parent.name if obj.parent else None,
                            "location": _plain(obj.location), "rotation_euler": _plain(obj.rotation_euler),
                            "scale": _plain(obj.scale), "world_matrix": [_plain(row) for row in obj.matrix_world],
                            "collections": [collection.name for collection in obj.users_collection],
                            "hidden_in_viewport": obj.hide_get(), "hidden_in_render": obj.hide_render}
            operations.append({"id": step_id, "operator": tool,
                               "args": {"object": obj.name, "object_state": object_state,
                                        "modifier": modifier.name if modifier else None, "settings": settings},
                               "source_name": obj.name, "duration": 3, "execution_status": "observed"})
            step_text[step_id] = {"title": label if modifier is None else f"{label} · {modifier.name}",
                                  "how": how, "tool": tool,
                                  "tool_why": "Observed in the uploaded Blender file.",
                                  "tip": ("The source file does not store prior mesh-edit history." if modifier is None else
                                          "This is an observed modifier state, not proof that the original operation was replayed.")}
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
              "observed_steps": len(operations), "manual_edit_history": "not available from a standard .blend file",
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
