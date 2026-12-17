"""Blender check of face-based replay steps (extrude from a body face,
offset faces), on a small hand-made extract.

  blender -b --factory-startup --python blender_native_tutorial/tests/f3d_replay_faces_blender.py

Prints FACES-OK or raises.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "f3d_replay"))
import replay  # noqa: E402

XY = {"origin": [0, 0, 0], "x": [1, 0, 0], "y": [0, 1, 0], "normal": [0, 0, 1]}


def square(token, s):
    pts = [[0, 0, 0], [s, 0, 0], [s, s, 0], [0, s, 0], [0, 0, 0]]
    return {"token": token, "loops": [{"outer": True, "curves": [{"type": "Line3D", "points": [pts[i], pts[i + 1]]} for i in range(4)]}]}


def circle(token, r, n=64):
    pts = [[r * math.cos(2 * math.pi * k / n) + 30, r * math.sin(2 * math.pi * k / n), 0] for k in range(n + 1)]
    return {"token": token, "loops": [{"outer": True, "curves": [{"type": "Circle3D", "points": pts}]}]}


def extrude(i, token, mm, op, name, extra=None):
    g = {"operation": op, "extent_type": 0, "extent_one": {"type": "DistanceExtentDefinition", "distance_mm": mm},
         "result_body_names": [name]}
    g.update(extra or {})
    return {"index": i, "name": "Extrude%d" % i, "kind": "ExtrudeFeature", "component": "C",
            "inputs": {"groups": {"profile": [{"token": token, "type": "adsk::fusion::Profile" if token.startswith("P") else "adsk::fusion::BRepFace"}]}},
            "geometry": g}


top12 = {"token": "F_top", "body": "Box", "frame": {"origin": [0, 0, 12], "x": [1, 0, 0], "y": [0, 1, 0], "normal": [0, 0, 1]},
         "loops": [{"outer": True, "curves": [{"type": "Line3D", "points": [a, b]} for a, b in zip(
             [[0, 0, 12], [10, 0, 12], [10, 10, 12], [0, 10, 12]], [[10, 0, 12], [10, 10, 12], [0, 10, 12], [0, 0, 12]])]}]}
extract = {"features": [
    {"index": 0, "name": "Sketch1", "kind": "Sketch", "component": "C", "inputs": {},
     "sketch_geometry": {"frame": XY, "profiles": [square("P_sq", 10), circle("P_c", 5)]}},
    extrude(1, "P_sq", 10, replay.NEW_BODY, "Box"),
    {"index": 2, "name": "OffsetFaces1", "kind": "OffsetFacesFeature", "component": "C", "inputs": {},
     "geometry": {"distance_mm": 2.0, "offset_faces": [{"type": "BRepFace", "body": "Box", "geometry_type": "Plane",
                                                         "origin": [5, 5, 10], "normal": [0, 0, 1], "bbox": [[0, 0, 10], [10, 10, 10]]}]}},
    extrude(3, "F_top", 3, replay.JOIN, "Box", {"face_profiles": [top12], "participant_bodies": ["Box"]}),
    extrude(4, "P_c", 10, replay.NEW_BODY, "Rod"),
    {"index": 5, "name": "OffsetFaces2", "kind": "OffsetFacesFeature", "component": "C", "inputs": {},
     "geometry": {"distance_mm": 1.0, "offset_faces": [{"type": "BRepFace", "body": "Rod", "geometry_type": "Cylinder",
                                                         "origin": [30, 0, 0], "direction": [0, 0, 1], "radius_mm": 5.0,
                                                         "bbox": [[25, -5, 0], [35, 5, 10]]}]}},
]}

replay.clear_scene()
rp = replay.Replay(extract)
steps = rp.run()
for s in steps:
    print("STEP", s["index"], s["kind"], s["status"], s["detail"], s["bodies"])
assert all(s["status"] == "done" for s in steps), [s for s in steps if s["status"] != "done"]
box = steps[2]["bodies"]["Box"]
assert abs(box - 1200) < 1, box                       # 10 x 10 x (10 + 2)
assert abs(steps[3]["bodies"]["Box"] - 1500) < 1, steps[3]["bodies"]  # + 10 x 10 x 3 on the top face
rod = steps[5]["bodies"]["Rod"]
want = 0.5 * 64 * math.sin(2 * math.pi / 64) * 36 * 10   # 64-gon of radius 6, 10 mm tall
assert abs(rod - want) < 2, (rod, want)
print("FACES-OK")
