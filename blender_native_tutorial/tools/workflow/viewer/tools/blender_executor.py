"""Run a constrained Blender plan and export step states for the Studio Player.

This is deliberately not a Python-code runner. Plans may request only the
operations in OPERATIONS and must carry source-parameter provenance. Run with:

  blender --background --factory-startup --python blender_executor.py -- plan.json out/

It writes a .blend file, a PNG per executable lesson step, a Player-compatible
``excamble.viewer.v1`` JSON package, and a validation report. Coordinates and
length parameters use millimetres from the Fusion source; Blender stores metres.
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector


FORMAT = "excample-procedural-plan"
PLAYER_FORMAT = "excample.viewer.v1"
OPERATIONS = {"create_box", "create_cylinder", "move", "duplicate", "bevel"}
MAX_STEPS = 400
MAX_LENGTH_MM = 100000.0
MM = 0.001


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) != 2:
        raise SystemExit("Usage: blender_executor.py -- plan.json output_directory")
    return Path(argv[0]), Path(argv[1])


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _operation(step):
    op = step.get("blender_operation")
    if not isinstance(op, dict) or op.get("kind") not in OPERATIONS:
        return None
    if op.get("execution_status") != "ready":
        return None
    params, provenance = op.get("parameters"), op.get("parameter_sources")
    if not isinstance(params, dict) or not isinstance(provenance, dict):
        return None
    if not params or any(k not in provenance or not isinstance(provenance[k], dict)
                         or not isinstance(provenance[k].get("expression"), str)
                         or not provenance[k].get("source_index") is not None
                         for k in params):
        return None
    if any(not _finite(v) for v in params.values()):
        return None
    if any(abs(float(v)) > MAX_LENGTH_MM for v in params.values()):
        return None
    required = {
        "create_box": {"width_mm", "depth_mm", "height_mm"},
        "create_cylinder": {"radius_mm", "depth_mm"},
        "move": set(), "duplicate": set(), "bevel": {"amount_mm"},
    }[op["kind"]]
    if not required.issubset(params):
        return None
    if op["kind"] in {"move", "duplicate", "bevel"} and not isinstance(op.get("target"), str):
        return None
    return op


def validate_plan(data):
    """Return ordered executable steps; reject arbitrary scripts and bad values."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Expected an exCAMple procedural plan.")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("The plan has no tutorial tasks.")
    steps, executable = [], 0
    for task in tasks:
        for step in task.get("steps", []) if isinstance(task, dict) else []:
            if not isinstance(step, dict) or not isinstance(step.get("instruction"), str):
                raise ValueError("Every plan step needs an instruction.")
            operation = _operation(step)
            steps.append((task, step, operation))
            executable += operation is not None
    if not executable:
        raise ValueError("No step has a supported, provenance-backed Blender operation.")
    if len(steps) > MAX_STEPS:
        raise ValueError("Plan exceeds the 400 step execution limit.")
    return steps


def _reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for item in list(datablocks):
            if item.users == 0:
                datablocks.remove(item)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 960, 720
    scene.render.resolution_percentage = 65
    scene.eevee.taa_render_samples = 12
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.display.shading.light = "STUDIO"
    scene.render.image_settings.color_mode = "RGBA"


def _named_target(name):
    target = bpy.data.objects.get(name)
    if target is None or target.type != "MESH":
        raise ValueError("No mesh object named " + str(name))
    return target


def _run_op(op, step_number):
    p, kind = op["parameters"], op["kind"]
    name = str(op.get("name") or "LessonObject_%03d" % step_number)[:63]
    if kind == "create_box":
        # A signed Fusion extrusion extent describes direction. Blender box
        # dimensions are lengths, so use the magnitude while retaining the
        # signed source expression in operation provenance and the report.
        dims = [abs(float(p[k])) * MM for k in ("width_mm", "depth_mm", "height_mm")]
        if any(d <= 0 for d in dims):
            raise ValueError("Box dimensions must be positive.")
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
        obj = bpy.context.object
        obj.name = name
        obj.dimensions = dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return obj
    if kind == "create_cylinder":
        radius, depth = abs(float(p["radius_mm"])) * MM, abs(float(p["depth_mm"])) * MM
        if radius <= 0 or depth <= 0:
            raise ValueError("Cylinder radius and depth must be positive.")
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth)
        obj = bpy.context.object
        obj.name = name
        return obj
    if kind == "move":
        obj = _named_target(op.get("target"))
        for axis, key in enumerate(("x_mm", "y_mm", "z_mm")):
            if key in p:
                obj.location[axis] += float(p[key]) * MM
        return obj
    if kind == "duplicate":
        source = _named_target(op.get("target"))
        copy = source.copy()
        copy.data = source.data.copy()
        copy.name = name
        bpy.context.collection.objects.link(copy)
        for axis, key in enumerate(("x_mm", "y_mm", "z_mm")):
            if key in p:
                copy.location[axis] += float(p[key]) * MM
        return copy
    if kind == "bevel":
        obj = _named_target(op.get("target"))
        amount = float(p["amount_mm"]) * MM
        if amount <= 0:
            raise ValueError("Bevel amount must be positive.")
        mod = obj.modifiers.new("Lesson bevel", "BEVEL")
        mod.width = amount
        mod.segments = 3
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        return obj
    raise ValueError("Unsupported Blender operation: " + str(kind))


def _geometry_snapshot():
    deps = bpy.context.evaluated_depsgraph_get()
    vertices, triangles = [], []
    for obj in sorted((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: o.name):
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        base = len(vertices)
        matrix = evaluated.matrix_world
        vertices.extend([[round(float(c), 7) for c in matrix @ v.co] for v in mesh.vertices])
        triangles.extend([[base + i for i in tri.vertices] for tri in mesh.loop_triangles])
        evaluated.to_mesh_clear()
    return {"v": [coord for vertex in vertices for coord in vertex],
            "t": [index for tri in triangles for index in tri], "s": []}


def _camera_to_content():
    scene = bpy.context.scene
    points = [obj.matrix_world @ Vector(corner) for obj in scene.objects if obj.type == "MESH" for corner in obj.bound_box]
    if not points:
        raise ValueError("No geometry to render.")
    low = Vector((min(p[i] for p in points) for i in range(3)))
    high = Vector((max(p[i] for p in points) for i in range(3)))
    center, extent = (low + high) / 2, max((high - low).length, 0.02)
    cam = bpy.data.objects.get("Tutorial camera")
    if cam is None:
        cam_data = bpy.data.cameras.new("Tutorial camera")
        cam = bpy.data.objects.new("Tutorial camera", cam_data)
        scene.collection.objects.link(cam)
    else:
        cam_data = cam.data
    cam.location = center + Vector((extent * 1.6, -extent * 2.0, extent * 1.3))
    direction = center - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 52
    scene.camera = cam
    for name, location, energy, size in (("Key", center + Vector((extent, -extent, extent * 2)), 850, extent),
                                        ("Fill", center + Vector((-extent, extent, extent)), 500, extent * 1.3)):
        light = bpy.data.objects.get(name)
        if light is None:
            light_data = bpy.data.lights.new(name, "AREA")
            light = bpy.data.objects.new(name, light_data)
            scene.collection.objects.link(light)
        light.data.energy, light.data.shape, light.data.size = energy, "DISK", size
        light.location = location
        light.rotation_euler = (center - location).to_track_quat("-Z", "Y").to_euler()
    return center, extent


def _render(path):
    _camera_to_content()
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def execute(plan_path, output_dir):
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    steps = validate_plan(data)
    output_dir.mkdir(parents=True, exist_ok=True)
    image_dir = output_dir / "screenshots"
    image_dir.mkdir(exist_ok=True)
    _reset_scene()
    model_ops, frames, step_text, chapters, units = [], {}, {}, [], []
    report = {"source": data.get("source", {}), "executed": [], "unresolved": [], "failed": [],
              "interpretations": [],
              "execution": "Blender native mesh operations; no source mesh imported"}
    previous_task = None
    for ordinal, (task, lesson_step, op) in enumerate(steps, 1):
        identifier = "blender-%04d" % ordinal
        previous_frame = frames.get(model_ops[-1]["id"], {"v": [], "t": [], "s": []}) if model_ops else {"v": [], "t": [], "s": []}
        status = "unresolved"
        try:
            if op is None:
                report["unresolved"].append({"step": ordinal, "title": lesson_step.get("title", ""),
                    "source_indices": task.get("source_indices", []),
                    "reason": lesson_step.get("unresolved") or "No supported source-parameter-backed Blender operation was proposed."})
                raise LookupError("unresolved")
            if op["kind"] in {"create_box", "create_cylinder"}:
                negative = {k: v for k, v in op["parameters"].items() if float(v) < 0}
                if negative:
                    report["interpretations"].append({"step": ordinal,
                        "source_parameters": negative,
                        "handling": "Used magnitude as a positive Blender size; Fusion sign indicates direction and was retained in source provenance."})
            obj = _run_op(op, ordinal)
            frames[identifier] = _geometry_snapshot()
            image_path = image_dir / (identifier + ".png")
            _render(image_path)
            status = "executed"
            model_ops.append({"id": identifier, "operator": "Blender " + op["kind"],
                "args": {"parameters": op["parameters"], "parameter_sources": op["parameter_sources"]},
                "source_indices": task.get("source_indices", []), "source_name": lesson_step.get("instruction", ""),
                "duration": 3, "execution_status": status, "screenshot": "screenshots/" + image_path.name})
            step_text[identifier] = {"title": str(lesson_step.get("title") or lesson_step["instruction"]),
                "how": lesson_step["instruction"], "tool": op["kind"],
                "tool_why": "Executed in Blender from the constrained authoring plan.",
                "tip": "Screenshot generated by Blender after this operation.", "image": "screenshots/" + image_path.name}
            report["executed"].append({"step": identifier, "kind": op["kind"], "object": obj.name,
                "source_indices": task.get("source_indices", []), "screenshot": str(image_path)})
        except LookupError:
            frames[identifier] = previous_frame
            model_ops.append({"id": identifier, "operator": "Unresolved Blender mapping", "args": {},
                "source_indices": task.get("source_indices", []), "source_name": lesson_step["instruction"],
                "duration": 3, "execution_status": "unresolved"})
            step_text[identifier] = {"title": str(lesson_step.get("title") or lesson_step["instruction"]),
                "how": lesson_step["instruction"], "tool": lesson_step.get("tool", "Unresolved"),
                "tool_why": "The source history has no safe, executable Blender mapping for this step.",
                "tip": report["unresolved"][-1]["reason"]}
        except Exception as error:
            frames[identifier] = _geometry_snapshot() if bpy.context.scene.objects else previous_frame
            report["failed"].append({"step": ordinal, "kind": op.get("kind") if op else None, "error": str(error)[:300]})
            model_ops.append({"id": identifier, "operator": "Blender operation failed", "args": {},
                "source_indices": task.get("source_indices", []), "source_name": lesson_step["instruction"],
                "duration": 3, "execution_status": "failed"})
            step_text[identifier] = {"title": str(lesson_step.get("title") or lesson_step["instruction"]),
                "how": lesson_step["instruction"], "tool": op.get("kind") if op else "Unresolved",
                "tool_why": "Blender could not complete the proposed operation.",
                "tip": str(error)[:300]}
        if task is not previous_task:
            chapters.append({"id": "chapter-%d" % (len(chapters) + 1), "title": task["title"],
                "step_ids": [], "script": []})
            previous_task = task
        chapters[-1]["step_ids"].append(identifier)
        units.append({"id": "unit-%d" % ordinal, "title": lesson_step.get("title") or lesson_step.get("tool", "Modeling step"), "step_ids": [identifier]})
    if not frames:
        raise ValueError("No geometry states were produced.")
    reference = frames[model_ops[-1]["id"]]
    package = {"format": PLAYER_FORMAT, "models": [{
        "id": "blender-draft", "title": data.get("title") or "Blender tutorial draft",
        "operations": model_ops, "content": {"chapters": chapters, "follow_units": units,
            "steps": step_text, "generator": {"name": "ai"}}, "frames": frames,
        "reference": reference,
        "validation": {"grade": "Blender operation execution", "solver": "Blender", "runs": [],
            "operations_hash": "", "status": "executed" if not report["failed"] and not report["unresolved"] else "partial"},
        "provenance": {"source": data.get("source", {}), "verified": "Blender operations executed; per-step geometry captured.",
            "geometry_available": True, "unresolved_count": len(report["unresolved"]),
            "unresolved_references_count": 0}, "native": False}]}
    (output_dir / "tutorial-player.json").write_text(json.dumps(package, separators=(",", ":")), encoding="utf-8")
    (output_dir / "validation-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "tutorial.blend"))
    return report


if __name__ == "__main__":
    plan_file, destination = _args()
    result = execute(plan_file, destination)
    print(json.dumps({"status": "complete", "executed_steps": len(result["executed"]),
                      "screenshots": len(result["executed"]), "output": str(destination)}, indent=2))
