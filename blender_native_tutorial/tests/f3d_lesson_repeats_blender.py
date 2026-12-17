"""Identical holes in a row are one learner turn in a Fusion-replay lesson.

Run: blender -b --factory-startup --python tests/f3d_lesson_repeats_blender.py
A plate with three equal round holes is written as: the plate, one hole tool
(circle, extrude, normals), two Shift+D copies, one Boolean on the tool and its
copies (`copies` selector). The steps are executed with the native compiler,
next to a separate loose block that must not be cut (unlike `loose_parts`,
which takes every piece but the biggest). A hole of another size breaks the
run, so it gets its own turn."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "f3d_replay"))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
import to_lesson  # noqa: E402
from native_tutorial.tutorial.compiler import native_compiler as nc  # noqa: E402

MM = 20.0          # mm per Blender unit, as the converter's auto scale gives for a ~100 mm part
T = 3.0


def rect(x0, y0, x1, y1, z=0.0):
    p = [Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))]
    return {"outer": True, "curves": [("Line3D", [p[k], p[(k + 1) % 4]]) for k in range(4)]}


def circle(cx, cy, r, z=0.0, n=24):
    pts = [Vector((cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n), z))
           for k in range(n)]
    return {"outer": True, "curves": [("Circle3D", pts)]}


def extrude(lp, depth=T):
    return {"kind": "extrude", "loops": [lp], "vec": Vector((0, 0, depth))}


def written(entries):
    W = to_lesson.Writer(MM)
    W.obj, W.part, W.group = "b1", "Plate", "Plate"
    pieces, fresh = [], True
    for op, sh in entries:
        pieces += W.pieces(sh, op, fresh)
        fresh = False
    W.build(pieces)
    return W


def volume(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v = bm.calc_volume(signed=False)
    bm.free()
    return v


plate = ("add", extrude(rect(0, 0, 100, 40)))
holes = [("cut", extrude(circle(x, 20, 5))) for x in (20, 50, 80)]
odd = ("cut", extrude(circle(50, 8, 2)))

W = written([plate] + holes + [odd])
ops = [s["operator"] for s in W.steps]
assert ops.count("mesh.duplicate_move") == 2, ops
assert ops.count("mesh.intersect_boolean") == 2, ops
booleans = [s for s in W.steps if s["operator"] == "mesh.intersect_boolean"]
assert booleans[0]["select"] == "copies" and booleans[1]["select"] == "linked", booleans
moves = [s["args"]["value"] for s in W.steps if s["operator"] == "mesh.duplicate_move"]
assert all(abs(m[0] - 30 / MM) < 1e-6 and abs(m[1]) < 1e-9 for m in moves), moves
titles = [t for _, t in W.units]
assert titles[1] == "Cut a round hole Ø10 mm (×3)" and titles[2] == "Cut a round hole Ø4 mm", titles
without = written([plate] + holes)
one_by_one = to_lesson.Writer(MM)
one_by_one.obj = "b1"
for k, (op, sh) in enumerate([plate] + holes):
    for piece in one_by_one.pieces(sh, op, k == 0):
        one_by_one.piece(*piece)
# each extra hole costs one Shift+D step instead of its own outline, extrude, normals and Boolean
assert len(without.steps) + 6 == len(one_by_one.steps), (len(without.steps), len(one_by_one.steps))

# Execute the grouped steps with the compiler's own step runner, next to a
# loose block that belongs to the part and must survive the Boolean.
bpy.ops.wm.read_factory_settings(use_empty=True)
obj = nc._make_base({"kind": "plane"})       # a fresh part starts from the lesson's base plane
for st in W.steps:
    if st["operator"] == "mesh.intersect_boolean" and st["select"] == "copies":
        if obj.mode != "EDIT":
            bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(obj.data)
        keep = [v for v in bm.verts if v.select]
        res = bmesh.ops.create_cube(bm, size=10 / MM)
        bmesh.ops.translate(bm, vec=(50 / MM, 70 / MM, 0), verts=res["verts"])
        for v in bm.verts:
            v.select_set(v in keep)
        bm.select_flush(True)
        bmesh.update_edit_mesh(obj.data)
    nc._native_step(obj, st)
if obj.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
expected = (100 * 40 * T - 3 * math.pi * 5 ** 2 * T - math.pi * 2 ** 2 * T) / MM ** 3 + (10 / MM) ** 3
got = volume(obj)
err = abs(got - expected) / expected
bpy.ops.object.mode_set(mode="EDIT")
n_pieces = len(nc._loose_pieces(bmesh.from_edit_mesh(obj.data)))
bpy.ops.object.mode_set(mode="OBJECT")
print("volume", got, "expected", expected, "err", err, "pieces", n_pieces)
assert err < 0.01, err           # 12/32-sided circles are a little smaller than true circles
assert n_pieces == 2, n_pieces   # the plate and the untouched block
print("REPEATS-OK")
