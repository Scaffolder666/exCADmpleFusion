"""Generate a scene placement plan, not an inferred original feature history.

Usage: python multipart_plan.py assembly.json LESSON_DIR output.json
LESSON_DIR contains <part>.json computed lessons or workflow.json files with
a full source_scale (center_mm, mm_per_unit and, for P0-B, rotation_rows);
compiled.json keeps only mm_per_unit and cannot be used.
"""
import argparse
import json
from pathlib import Path
import numpy as np


def placement(source_scale, occurrence, mm_per_unit=1.0):
    """Map normalized lesson vertices to common scene coordinates."""
    if mm_per_unit <= 0:
        raise ValueError("scene scale must be positive")
    # P0-A (decompose.py) frames are never rotated and record no rotation.
    R = np.asarray(source_scale.get("rotation_rows", np.eye(3)), dtype=float)
    c = np.asarray(source_scale["center_mm"], dtype=float)
    scale = float(source_scale["mm_per_unit"])
    if scale <= 0 or R.shape != (3, 3) or not np.allclose(R @ R.T, np.eye(3), atol=1e-5):
        raise ValueError("invalid lesson frame")
    local = np.eye(4)
    local[:3, :3] = R.T * scale
    local[:3, 3] = c
    world = np.asarray(occurrence["world_from_definition_mm"], dtype=float)
    if world.shape != (4, 4) or not np.allclose(world[3], [0, 0, 0, 1]):
        raise ValueError("invalid occurrence transform")
    result = world @ local
    result[:3] /= mm_per_unit
    return result.tolist()


def plan(manifest, lessons, mm_per_unit=1.0):
    """Group repeated definitions; use hierarchy and source order as baseline.

    No geometric dependency or physical assembly constraint is asserted.
    Missing lessons remain explicit unresolved nodes.
    """
    groups = {}
    unresolved = []
    for node in manifest["nodes"]:
        if node["kind"] != "part":
            continue
        part = node.get("part")
        lesson = lessons.get(part)
        if not lesson or "source_scale" not in lesson:
            unresolved.append({"id": node["id"], "part": part})
            continue
        matrix = placement(lesson["source_scale"], node, mm_per_unit)
        item = {"id": node["id"], "parent": node["parent"], "matrix": matrix}
        groups.setdefault(part, []).append(item)
    actions = []
    for part, instances in groups.items():
        first = instances[0]
        actions.append(dict(first, action="build", part=part))
        for item in instances[1:]:
            actions.append(dict(item, action="duplicate", part=part, source=first["id"]))
    return {"format": "excadmple.multipart-plan.v1", "mm_per_unit": mm_per_unit,
            "ordering": "first occurrence in STEP traversal; heuristic only",
            "actions": actions, "unresolved": unresolved}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest", type=Path)
    ap.add_argument("lessons", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--mm-per-unit", type=float, default=1.)
    args = ap.parse_args()
    manifest = json.loads(args.manifest.read_text())
    lessons = {}
    for part in manifest["definitions"].values():
        path = args.lessons / (part + ".json")
        if path.exists():
            lessons[part] = json.loads(path.read_text())
    args.output.write_text(json.dumps(plan(manifest, lessons, args.mm_per_unit), indent=2))


if __name__ == "__main__":
    main()
