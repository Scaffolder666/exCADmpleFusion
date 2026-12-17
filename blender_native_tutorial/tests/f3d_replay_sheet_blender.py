"""Sheet metal in the Fusion replay: a face flange and an edge flange.

Run: blender -b --factory-startup --python tests/f3d_replay_sheet_blender.py
Fusion records only the faces each flange made. The face flange is rebuilt
from the sketch regions on the sheet (a round region matching a hole is left
out; which of the others Fusion used is found against the final body), the
edge flange as a 90-degree bend (Spin) plus its straight part (Extrude), after
clearing the square of the sheet the bend takes. The lesson recipe gets the
same pieces."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "f3d_replay"))
import replay  # noqa: E402
import to_lesson  # noqa: E402

T, R_IN, W, TOP, OUT = 2.0, 2.0, 20.0, 50.0, 30.0   # thickness, bend radius, width, sheet top, flange length
R_OUT = R_IN + T
ZB = TOP - R_OUT                                   # where the sheet ends and the bend starts


def box(lo, hi):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=[h - l for l, h in zip(lo, hi)], verts=bm.verts)
    bmesh.ops.translate(bm, vec=[(l + h) / 2 for l, h in zip(lo, hi)], verts=bm.verts)
    return replay.mesh_object("part", bm)


def fusion_body():
    """The expected final body, built independently of the flange code."""
    sheet = box((0, -W / 2, 0), (T, W / 2, ZB))
    bm = bmesh.new()       # the bend: the sheet's end turned 90 degrees round y at (R_OUT, ZB)
    vs = [bm.verts.new(p) for p in ((0, -W / 2, ZB), (T, -W / 2, ZB), (T, W / 2, ZB), (0, W / 2, ZB))]
    f = bm.faces.new(vs)
    bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges) + [f], cent=(R_OUT, 0, ZB), axis=(0, 1, 0),
                   angle=math.pi / 2, steps=48, use_duplicate=False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bend = replay.mesh_object("bend", bm)
    flange = box((R_OUT, -W / 2, TOP - T), (R_OUT + OUT, W / 2, TOP))
    hole = box((-1, -3, 17), (T + 1, 3, 23))                 # a square hole keeps it simple
    slot = box((-1, -2, 30), (T + 1, 2, 40))
    for tool, op in ((bend, replay.JOIN), (flange, replay.JOIN), (hole, replay.CUT), (slot, replay.CUT)):
        replay.boolean(sheet, tool, op)
        replay.remove(tool)
    replay.clean(sheet)
    me = sheet.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    out = {"vertices": [list(v.co) for v in me.vertices], "triangles": [list(t.vertices) for t in me.loop_triangles]}
    replay.remove(sheet)
    return out


def loop(pts, outer=True):
    return {"outer": outer, "curves": [{"type": "Line3D", "points": [list(pts[k]), list(pts[(k + 1) % len(pts)])]}
                                       for k in range(len(pts))]}


def rect(y0, y1, z0, z1):
    return [(0, y0, z0), (0, y1, z0), (0, y1, z1), (0, y0, z1)]


# The sketch on the sheet's back face (x = 0): the sheet in two regions, the
# hole and the slot as regions of their own. Fusion used the two sheet regions.
FRAME = {"origin": [0, 0, 0], "x": [0, 1, 0], "y": [0, 0, 1], "normal": [1, 0, 0]}
profiles = [
    {"token": "LOW", "loops": [loop(rect(-W / 2, W / 2, 0, 25)), loop(rect(-3, 3, 17, 23), False)]},
    {"token": "HOLE", "loops": [loop(rect(-3, 3, 17, 23))]},
    {"token": "UP", "loops": [loop(rect(-W / 2, W / 2, 25, TOP)), loop(rect(-2, 2, 30, 40), False)]},
    {"token": "SLOT", "loops": [loop(rect(-2, 2, 30, 40))]},
]


def face(kind, lo, hi):
    return {"type": "BRepFace", "body": "Sheet", "geometry_type": kind, "bbox": [list(lo), list(hi)]}


replay.clear_scene()
extract = {
    "meshes": {"m1": fusion_body()},
    "final_bodies": [{"body": "Sheet", "mesh": "m1", "component": "C"}],
    "features": [
        {"index": 0, "name": "Sketch1", "kind": "Sketch", "component": "C", "inputs": {},
         "sketch_geometry": {"frame": FRAME, "profiles": profiles}},
        # Faces read at the end of the timeline: the sheet already ends at ZB.
        {"index": 1, "name": "Face1", "kind": "FlangeFeature", "component": "C", "inputs": {}, "parameters": [],
         "geometry": {"result_body_names": ["Sheet"], "faces": [
             face("Plane", (0, -W / 2, 0), (0, W / 2, ZB)), face("Plane", (T, -W / 2, 0), (T, W / 2, ZB)),
             face("Plane", (0, -3, 17), (T, 3, 17)), face("Plane", (0, -2, 30), (T, 2, 30))]}},
        {"index": 2, "name": "EdgeFlange1", "kind": "FlangeFeature", "component": "C", "inputs": {},
         "parameters": [{"name": "d1", "value": OUT / 10, "unit": "mm"},
                        {"name": "d2", "value": math.pi / 2, "unit": "deg"}],
         "geometry": {"result_body_names": ["Sheet"], "faces": [
             face("Cylinder", (0, -W / 2, ZB), (R_OUT, W / 2, TOP)),       # outer
             face("Cylinder", (T, -W / 2, ZB), (R_OUT, W / 2, ZB + R_IN)),  # inner
             face("Plane", (R_OUT, -W / 2, TOP), (R_OUT + OUT, W / 2, TOP)),
             face("Plane", (R_OUT, -W / 2, TOP - T), (R_OUT + OUT, W / 2, TOP - T))]}},
    ]}

replay.clear_scene()
rp = to_lesson.Recorder(extract)
steps = rp.run()
for s in steps:
    print("STEP", s["index"], s["kind"], s["status"], s["detail"])
assert [s["status"] for s in steps[1:]] == ["inferred", "done"], steps
assert sorted(extract["features"][1]["geometry"]["flange_profiles"]) == ["LOW", "UP"]     # not the slot
final, _ = replay.compare_final(extract, rp.bodies)
print("FINAL", final)
assert final[0]["status"] == "match" and final[0]["volume_error"] < 0.005, final
lo, hi = replay.bbox(rp.bodies["Sheet"])
assert abs(hi[0] - (R_OUT + OUT)) < 0.05 and abs(hi[2] - TOP) < 0.05, (lo, hi)
# The recipe: the sheet (extrude, hole and slot cut later as its inner
# loops), the cleared square (cut), the bend (a quarter Spin), the straight part.
kinds = [(e["op"], e["shape"]["kind"]) for e in rp.rec["Sheet"]]
assert kinds == [("add", "extrude"), ("cut", "extrude"), ("add", "revolve"), ("add", "extrude")], kinds
bend = rp.rec["Sheet"][2]["shape"]
assert abs(bend["angle"] - math.pi / 2) < 1e-9 and abs(abs(bend["axis"].y) - 1) < 1e-9, bend
print("SHEET-OK")
