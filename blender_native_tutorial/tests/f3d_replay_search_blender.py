"""Answer-key search in the Fusion replay (user request 2026-12-17).

Run: blender -b --factory-startup --python tests/f3d_replay_search_blender.py
A revolve whose recorded axis cannot be right (perpendicular to its profile)
and an Offset Faces step that does not say which faces moved are both resolved
by trying the candidates and keeping the one whose final body matches Fusion's.
The lesson recipe (to_lesson.Recorder) follows the chosen offset."""
import math
import os
import sys

import bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "f3d_replay"))
import replay  # noqa: E402
import to_lesson  # noqa: E402


def cylinder_mesh(r, z0, z1, n=96):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, (z0 + z1) / 2))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    out = {"vertices": [list(v.co) for v in bm.verts], "triangles": [[v.index for v in f.verts] for f in bm.faces]}
    bm.free()
    return out


# Profile: rectangle y 0..5, z 0..10 in the plane x = 0 (sketch x = world Y, sketch y = world Z).
FRAME = {"origin": [0, 0, 0], "x": [0, 1, 0], "y": [0, 0, 1], "normal": [1, 0, 0]}
corners = [[0, 0, 0], [0, 5, 0], [0, 5, 10], [0, 0, 10]]
rect = {"token": "P", "loops": [{"outer": True, "curves": [
    {"type": "Line3D", "points": [corners[k], corners[(k + 1) % 4]]} for k in range(4)]}]}
extract = {
    "meshes": {"m1": cylinder_mesh(5, 0, 13)},
    "final_bodies": [{"body": "Rod", "mesh": "m1", "component": "C"}],
    "features": [
        {"index": 0, "name": "Sketch1", "kind": "Sketch", "component": "C", "inputs": {},
         "sketch_geometry": {"frame": FRAME, "profiles": [rect]}},
        {"index": 1, "name": "Revolve1", "kind": "RevolveFeature", "component": "C",
         "inputs": {"groups": {"profile": [{"token": "P", "type": "Profile"}]}},
         # Recorded axis along X: perpendicular to the profile plane, impossible.
         "geometry": {"operation": replay.NEW_BODY, "result_body_names": ["Rod"],
                      "extent": {"angle_rad": 2 * math.pi},
                      "axis": {"type": "BRepFace", "origin": [0, 0, -50], "direction": [1, 0, 0]}}},
        {"index": 2, "name": "OffsetFaces1", "kind": "OffsetFacesFeature", "component": "C", "inputs": {},
         "geometry": {"distance_mm": 3.0, "result_body_names": ["Rod"]}},     # which faces: not recorded
    ]}

replay.clear_scene()
rp = to_lesson.Recorder(extract)
steps = rp.run()
for s in steps:
    print("STEP", s["index"], s["kind"], s["status"], s["detail"], s.get("inferred"))
assert [s["status"] for s in steps[1:]] == ["inferred", "inferred"], steps
ax = extract["features"][1]["geometry"]["axis"]
assert abs(abs(ax["direction"][2]) - 1) < 1e-6 and abs(ax["origin"][1]) < 1e-6, ax      # the Z axis
final, _ = replay.compare_final(extract, rp.bodies)
assert final[0]["status"] == "match", final
lo, hi = replay.bbox(rp.bodies["Rod"])
assert abs(lo[2]) < 0.05 and abs(hi[2] - 13) < 0.05, (lo, hi)                       # the top end moved up 3 mm
# The recipe follows: the revolve profile now reaches z = 13.
shape = rp.rec["Rod"][0]["shape"]
zs = [p.z for l in shape["loops"] for _, ps in l["curves"] for p in ps]
assert abs(max(zs) - 13) < 0.05 and abs(min(zs)) < 0.05, zs
print("SEARCH-OK", rp.search_log)
