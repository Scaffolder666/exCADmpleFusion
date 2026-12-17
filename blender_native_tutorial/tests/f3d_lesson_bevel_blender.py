"""A Fusion fillet in a Fusion-replay lesson is one Bevel on the same edges.

Run: blender -b --factory-startup --python tests/f3d_lesson_bevel_blender.py
A 100 x 40 x 10 mm block gets a 5 mm fillet on one long top edge. The
recipe entry (what Recorder.edge_round records from the replay's picked
edges) is written as one `mesh.bevel` step with an `edges_on` selection;
the segment reaches a little past the edge's ends, because joined pieces in
a lesson stick out EPS past their ends. The steps are executed with the
native compiler's step runner and the volume is checked. A drawn outline
after the Bevel starts with Vertex select (`all_verts`), since Bevel leaves
Edge select on and single vertices cannot be picked in it."""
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
from native_tutorial.tutorial import schema  # noqa: E402

MM, R, L, W, H = 20.0, 5.0, 100.0, 40.0, 10.0


def rect(x0, y0, x1, y1):
    p = [Vector((x0, y0, 0)), Vector((x1, y0, 0)), Vector((x1, y1, 0)), Vector((x0, y1, 0))]
    return {"outer": True, "curves": [("Line3D", [p[k], p[(k + 1) % 4]]) for k in range(4)]}


block = {"kind": "extrude", "loops": [rect(0, 0, L, W)], "vec": Vector((0, 0, H))}
fillet = {"kind": "bevel", "loops": [], "edges": [[Vector((0, W, H)), Vector((L, W, H))]],
          "offset": R, "segments": 6, "chamfer": False, "size": R, "feature": "fillet"}
slot = {"kind": "extrude", "vec": Vector((0, 0, H)), "loops": [{"outer": True, "curves": [
    ("Line3D", [Vector((20, 10, 0)), Vector((30, 10, 0))]), ("Line3D", [Vector((30, 10, 0)), Vector((30, 15, 0))]),
    ("Line3D", [Vector((30, 15, 0)), Vector((25, 20, 0))]), ("Line3D", [Vector((25, 20, 0)), Vector((20, 15, 0))]),
    ("Line3D", [Vector((20, 15, 0)), Vector((20, 10, 0))])]}]}

W_ = to_lesson.Writer(MM)
W_.obj, W_.part, W_.group = "b1", "Block", "Block"
pieces = W_.pieces(block, "add", True) + [(fillet, None, "bevel", False)] + W_.pieces(slot, "cut", False)
W_.build(pieces)
bev = [s for s in W_.steps if s["operator"] == "mesh.bevel"]
assert len(bev) == 1, [s["operator"] for s in W_.steps]
assert bev[0]["title"] == "Round the 1 edge (Ctrl+B, fillet R5 mm)", bev[0]["title"]
assert abs(bev[0]["args"]["offset"] - R / MM) < 1e-9 and bev[0]["args"]["segments"] == 6
assert schema.valid_selector(bev[0]["select"])
(a, b), = bev[0]["select"]["edges_on"]
assert a[0] < 0 and b[0] > L / MM, (a, b)            # reaches past both ends
after = W_.steps[W_.steps.index(bev[0]) + 1]
assert after["operator"] == "mesh.primitive_plane_add" and after["select"] == "all_verts", after
assert "Round the edges (fillet R5 mm)" in [t for _, t in W_.units]

bpy.ops.wm.read_factory_settings(use_empty=True)
obj = nc._make_base({"kind": "plane"})
for st in W_.steps:
    nc._native_step(obj, st)
if obj.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bm = bmesh.new()
bm.from_mesh(obj.data)
got = bm.calc_volume(signed=False)
bm.free()
slot_area = 10 * 5 + 10 * 5 / 2
expected = (L * W * H - (1 - math.pi / 4) * R * R * L - slot_area * H) / MM ** 3
err = abs(got - expected) / expected
print("volume", got, "expected", expected, "err", err)
assert err < 0.005, err          # 6 segments approximate the quarter circle
print("BEVEL-OK")
