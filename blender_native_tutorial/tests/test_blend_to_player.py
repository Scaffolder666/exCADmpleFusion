import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


BLENDER = shutil.which("blender")
SCRIPT = (Path(__file__).resolve().parents[1] / "tools" / "workflow" / "viewer" / "tools"
          / "blend_to_player.py")


@unittest.skipUnless(BLENDER, "Blender executable is required for the .blend export smoke test")
class BlendToPlayerTests(unittest.TestCase):
    def test_modifier_states_export_to_existing_player_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "modifier-fixture.blend"
            output = root / "tutorial-player.json"
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "bpy.ops.mesh.primitive_cube_add(); "
                "obj=bpy.context.object; obj.name='Fixture'; "
                "mod=obj.modifiers.new('Edge round','BEVEL'); mod.width=0.15; mod.segments=2; "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)

            package = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(package["format"], "excample.viewer.v1")
            model = package["models"][0]
            # The starting mesh, then one step per modifier.
            self.assertEqual(len(model["operations"]), 2)
            self.assertEqual(model["content"]["steps"][model["operations"][0]["id"]]["title"], "Starting mesh")
            bevel = model["operations"][1]
            self.assertEqual(bevel["args"]["settings"]["width"], 0.15)
            self.assertEqual(bevel["args"]["settings"]["segments"], 2)
            self.assertIn("Add Modifier ▸ Generate ▸ Bevel", model["content"]["steps"][bevel["id"]]["how"])
            frame = model["frames"][bevel["id"]]
            self.assertGreater(len(frame["v"]), 8 * 3)
            self.assertGreater(len(frame["t"]), 0)
            self.assertEqual(model["provenance"]["geometry_available"], True)
            self.assertIn("manual edits", model["provenance"]["history_limit"])

    def test_cutter_first_lengths_in_mm_and_only_changed_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "tray.blend"
            output = root / "tutorial-player.json"
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.mesh.primitive_cube_add(size=1); tray=bpy.context.object; tray.name='Tray'; "
                "tray.scale=(120,80,20); bpy.ops.object.transform_apply(scale=True); "
                "bpy.ops.mesh.primitive_cylinder_add(radius=8, depth=40); hole=bpy.context.object; hole.name='Hole'; "
                "hole.hide_set(True); hole.hide_render=True; "
                "b=tray.modifiers.new('Holes','BOOLEAN'); b.object=hole; "
                "m=tray.modifiers.new('Mirror','MIRROR'); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            chapters = model["content"]["chapters"]
            steps = model["content"]["steps"]
            # The hidden Boolean tool is shown before the object that uses it.
            self.assertTrue(chapters[0]["title"].startswith("Hole (tool for Tray"))
            self.assertIn("120 × 80 × 20 mm", steps[chapters[1]["step_ids"][0]]["how"])
            boolean, mirror = (steps[i]["how"] for i in chapters[1]["step_ids"][1:])
            self.assertIn("Object Hole", boolean)
            self.assertIn("Operation Difference", boolean)
            self.assertIn("Keep the default settings", mirror)


    def test_copies_taught_once_plain_objects_grouped_advanced_apart(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "scene.blend"
            output = root / "tutorial-player.json"
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "bpy.ops.mesh.primitive_cube_add(); chair=bpy.context.object; chair.name='Chair'; "
                "s=chair.modifiers.new('Subsurf','SUBSURF'); s.levels=2; s.uv_smooth='NONE'; "
                "[setattr(bpy.data.objects.new('Chair.%03d' % i, chair.data), 'location', (i * 3, 0, 0)) for i in range(1, 4)]; "
                "[bpy.context.scene.collection.objects.link(bpy.data.objects['Chair.%03d' % i]) for i in range(1, 4)]; "
                "[c.modifiers.new('Subsurf','SUBSURF') for c in (bpy.data.objects['Chair.%03d' % i] for i in range(1, 4))]; "
                "[setattr(c.modifiers[0], 'levels', 2) or setattr(c.modifiers[0], 'uv_smooth', 'NONE') "
                "for c in (bpy.data.objects['Chair.%03d' % i] for i in range(1, 4))]; "
                "[bpy.ops.mesh.primitive_cube_add(location=(0, 5 + i * 3, 0)) for i in range(12)]; "
                "bpy.context.object.modifiers.new('Grass','PARTICLE_SYSTEM'); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            chapters = model["content"]["chapters"]
            steps = model["content"]["steps"]
            self.assertEqual([c["title"] for c in chapters], ["Chair (+3 copies)", "Other parts (12 objects)"])
            start, subsurf = (steps[i]["how"] for i in chapters[0]["step_ids"])
            self.assertIn("Duplicate Linked (Alt+D)", start)
            self.assertIn("Set Levels 2. Under Advanced: UV Smooth None", subsurf)
            other = steps[chapters[1]["step_ids"][0]]["how"]
            self.assertIn("Particle System", other)
            self.assertIn("do not change the saved shape", other)

    def test_recorded_steps_replace_the_starting_mesh(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "recorded.blend"
            output = root / "tutorial-player.json"
            box = {"v": [x for i in range(8) for x in ((i & 1) * 20.0, (i >> 1 & 1) * 20.0, (i >> 2) * 20.0)],
                   "t": [0, 1, 3, 0, 3, 2], "s": [0, 1], "hash": "a"}
            taller = dict(box, v=[c * (1.5 if k % 3 == 2 else 1) for k, c in enumerate(box["v"])], hash="b")
            recording = {
                "format": "excample.blend-recording.v1", "recording": False, "mm_per_unit": 1.0,
                "start": {"Box": box},
                "steps": [
                    {"op": "mesh.extrude_region_move", "label": "Extrude Region and Move", "props": {},
                     "macros": [{"op": "mesh.extrude_region", "props": {}},
                                {"op": "transform.translate",
                                 "props": {"value": [0, 0, 10.0], "orient_type": "NORMAL"}}],
                     "object": "Box", "mode": "EDIT", "select_mode": ["FACE"], "reselected": True,
                     "before": {"verts": 4, "edges": 4, "faces": 1, "normal": [0, 0, 1], "all": False,
                                "center": [5.0, 10.0, 20.0], "bounds": [[0, 0, 0], [20, 20, 20]]},
                     "after": taller},
                    {"op": "mesh.inset", "label": "Inset Faces", "props": {"thickness": 2.0, "use_individual": True},
                     "object": "Box", "mode": "EDIT", "select_mode": ["FACE"], "reselected": False,
                     "before": {"verts": 4, "edges": 4, "faces": 1, "normal": [0, 0, 1], "all": False},
                     "after": taller},
                    {"op": "mesh.loopcut_slide", "label": "Loop Cut and Slide", "props": {},
                     "macros": [{"op": "mesh.loopcut", "props": {"number_cuts": 2}},
                                {"op": "transform.edge_slide", "props": {}}],
                     "object": "Box", "mode": "EDIT", "select_mode": ["FACE"], "reselected": False,
                     "after": dict(taller, s=[], e=[0, 1, 1, 3, 3, 2, 2, 0])},
                    # Scale confirmed at 1: nothing changed, so nothing to teach.
                    {"op": "transform.resize", "label": "Resize", "props": {},
                     "object": "Box", "mode": "EDIT", "after": taller},
                    # A face on a tilted object points between two directions.
                    {"op": "mesh.inset", "label": "Inset Faces", "props": {"thickness": 1.0},
                     "object": "Box", "mode": "EDIT", "select_mode": ["FACE"], "reselected": True,
                     "before": {"verts": 4, "edges": 4, "faces": 1, "normal": [-0.7071, 0, 0.7071], "all": False},
                     "after": taller},
                    {"op": "object.subdivision_set", "label": "Subdivision Set", "props": {},
                     "object": "Box", "mode": "OBJECT", "after": taller},
                ]}
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.mesh.primitive_cube_add(size=20); box=bpy.context.object; box.name='Box'; "
                "box.modifiers.new('Subdivision','SUBSURF'); "
                f"bpy.data.texts.new('excample_recording.json').from_string({json.dumps(recording)!r}); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            steps = [model["content"]["steps"][o["id"]] for o in model["operations"]]
            # Recording start, the two recorded tools, then the Subdivision modifier
            # (its Ctrl+1 tool is taught by the modifier's own step, not twice).
            self.assertEqual([s["title"] for s in steps][:5], ["Starting mesh", "Extrude", "Inset", "Loop cut", "Inset"])
            self.assertEqual(len(steps), 6)
            self.assertIn("Subdivision", steps[5]["title"])
            self.assertIn("click the top-left slanted face.", steps[4]["how"])
            self.assertIn("scroll the wheel to 2 cuts", steps[3]["how"])
            # Only edges selected after the loop cut: they are drawn as lines.
            self.assertEqual(model["frames"][model["operations"][3]["id"]]["e"], [0, 1, 1, 3, 3, 2, 2, 0])
            self.assertNotIn("e", model["frames"][model["operations"][2]["id"]])
            self.assertIn("press Tab for Edit Mode", steps[1]["how"])
            # Where the face sits, so two top faces are told apart.
            self.assertIn("click the top face on the left.", steps[1]["how"])
            # The new loop lies flat, so the edge pointed at is upright.
            self.assertIn("point at an upright edge (Z)", steps[3]["how"])
            self.assertIn("Press E, type 10 mm and press Enter (outward)", steps[1]["how"])
            self.assertIn("Keep the selection from the last step. Press I and press I again so each face gets its own inset, type 2 mm", steps[2]["how"])
            self.assertIn("Press Tab to go back to Object Mode", steps[4]["how"])
            self.assertEqual(model["frames"][model["operations"][0]["id"]]["s"], [])
            self.assertEqual(model["frames"][model["operations"][1]["id"]]["s"], [0, 1])
            self.assertEqual(model["provenance"]["recorded_step_count"], 5)
            self.assertIn("exCAMple Recorder", model["provenance"]["history_limit"])

    def test_recorded_parts_follow_the_author_and_wait_for_their_cutter(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "engine.blend"
            output = root / "tutorial-player.json"
            box = {"v": [x for i in range(8) for x in ((i & 1) * 20.0, (i >> 1 & 1) * 20.0, (i >> 2) * 20.0)],
                   "t": [0, 1, 3, 0, 3, 2], "s": [], "hash": "a"}
            def step(op, obj, mode="OBJECT", **extra):
                return dict({"op": op, "label": op, "props": {}, "object": obj, "mode": mode, "after": box}, **extra)
            recording = {
                "format": "excample.blend-recording.v1", "recording": False, "mm_per_unit": 1.0,
                "start": {"Block": box},
                "steps": [step("transform.resize", "Block", "EDIT", props={"value": [1, 2, 1]},
                               select_mode=["FACE"], before={"verts": 8, "all": True}),
                          step("mesh.primitive_cylinder_add", "Cutter"),
                          step("mesh.primitive_cube_add", "Head"),
                          step("object.duplicate_move", "Cover", source="Head",
                               macros=[{"op": "transform.translate", "props": {"value": [0, 0, 5.0]}}])]}
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.mesh.primitive_cube_add(size=20); block=bpy.context.object; block.name='Block'; "
                "bpy.ops.mesh.primitive_cylinder_add(radius=3, depth=40); cutter=bpy.context.object; cutter.name='Cutter'; "
                "m=block.modifiers.new('Cut','BOOLEAN'); m.object=cutter; cutter.hide_set(True); "
                "bpy.ops.mesh.primitive_cube_add(size=8, location=(0,0,15)); head=bpy.context.object; head.name='Head'; "
                "b=head.modifiers.new('Bevel','BEVEL'); b.width=1; "
                "m=head.modifiers.new('Mirror','MIRROR'); "
                "cover=head.copy(); cover.data=head.data.copy(); cover.name='Cover'; bpy.context.collection.objects.link(cover); "
                "cover.modifiers['Bevel'].width=2; "
                f"bpy.data.texts.new('excample_recording.json').from_string({json.dumps(recording)!r}); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            content = model["content"]
            titles = [chapter["title"] for chapter in content["chapters"]]
            # The order the author worked in; the Boolean waits until its cutter is made.
            self.assertEqual([t.split(" (")[0] for t in titles], ["Block", "Cutter", "Block", "Head", "Cover"])
            self.assertEqual(titles[2], "Block (continued)")
            text = {t: [content["steps"][i]["how"] for i in c["step_ids"]] for t, c in zip(titles, content["chapters"])}
            self.assertIn("Press F2 and name it Cutter.", text[titles[1]][0])
            self.assertIn("Then select Cutter and press H to hide it", text["Block (continued)"][0])
            cover = text["Cover"]
            self.assertIn("Select Head. Press Shift+D", cover[0])
            self.assertIn("Press F2 and name it Cover.", cover[0])
            self.assertIn("The copy keeps Head's Bevel and Mirror modifiers.", cover[0])
            # The unchanged Mirror came with the copy: no step adds it again.
            self.assertEqual(len(cover), 2)
            self.assertIn("the Bevel modifier came with the copy of Head: set Width 2 mm", cover[1])

    def test_joined_parts_keep_their_steps_and_wire_rings_are_taught(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "joined.blend"
            output = root / "tutorial-player.json"
            box = {"v": [x for i in range(8) for x in ((i & 1) * 20.0, (i >> 1 & 1) * 20.0, (i >> 2) * 20.0)],
                   "t": [0, 1, 3, 0, 3, 2], "s": [], "e": [], "hash": "a"}
            ring = {"v": [0, 0, 0, 10, 0, 0, 10, 10, 0], "t": [], "s": [], "e": [0, 1, 1, 2, 2, 0], "hash": "r"}
            step = lambda op, obj, **extra: dict({"op": op, "label": op, "props": {}, "object": obj,
                                                  "mode": "OBJECT", "after": box}, **extra)
            recording = {
                "format": "excample.blend-recording.v1", "recording": False, "mm_per_unit": 1.0, "start": {},
                "steps": [
                    step("mesh.primitive_cube_add", "Blade"),
                    step("mesh.bevel", "Blade", mode="EDIT", props={"offset": 1.0}, before={"verts": 8, "all": True}),
                    step("object.duplicate_move_linked", "Blade.001", source="Blade"),
                    step("transform.rotate", "Blade.001", props={"value": 1.0471976, "orient_axis": "Y"}),
                    step("object.join", "Blade", joined=["Blade.001"]),
                    step("mesh.primitive_circle_add", "Ring", after=ring),
                    step("transform.resize", "Ring", props={"value": [2.0, 2.0, 2.0]}, after=ring),
                ]}
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.mesh.primitive_cube_add(size=20); bpy.context.object.name='Blade'; "
                "bpy.ops.mesh.primitive_circle_add(radius=10); bpy.context.object.name='Ring'; "
                f"bpy.data.texts.new('excample_recording.json').from_string({json.dumps(recording)!r}); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            content = model["content"]
            by_chapter = {c["title"]: [content["steps"][i] for i in c["step_ids"]] for c in content["chapters"]}
            # Blade.001 no longer exists (joined), but its copy and turn are still taught, before the Join.
            # the part's name, not a nameless "Add a cube" (user request 2026-12-19)
            self.assertEqual([s["title"] for s in by_chapter["Blade"]],
                             ["Add the Blade (a cube)", "Bevel", "Duplicate", "Rotate", "Join"])
            self.assertIn("Select Blade.001, then Shift+click Blade last", by_chapter["Blade"][4]["how"])
            self.assertIn("Press Alt+D", by_chapter["Blade"][2]["how"])
            # A ring of edges (no faces) is still taught, and drawn as lines.
            self.assertEqual([s["title"] for s in by_chapter["Ring"]], ["Add the Ring (a circle)", "Scale"])
            ring_ids = [c for c in content["chapters"] if c["title"] == "Ring"][0]["step_ids"]
            self.assertEqual(model["frames"][ring_ids[0]]["e"], [0, 1, 1, 2, 2, 0])

    def test_recorded_selection_commands_are_taught(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "picked.blend"
            output = root / "tutorial-player.json"
            box = {"v": [x for i in range(8) for x in ((i & 1) * 20.0, (i >> 1 & 1) * 20.0, (i >> 2) * 20.0)],
                   "t": [0, 1, 3, 0, 3, 2], "s": [0], "e": [], "hash": "a"}
            bounds = [[0, 0, 0], [20, 20, 20]]
            ring = {"edges": 4, "verts": 4, "faces": 0, "bounds": bounds, "box": [[0, 0, 9.5], [20, 20, 10.5]]}
            pick = lambda op, props=None, **extra: dict({"op": op, "label": op, "props": props or {}, "object": "Box",
                                                       "select_mode": ["EDGE"]}, **extra)
            recording = {
                "format": "excample.blend-recording.v1", "recording": False, "mm_per_unit": 1.0, "start": {"Box": box},
                "steps": [
                    {"op": "transform.resize", "label": "Resize", "props": {"value": [1.2, 1.2, 1.2]}, "object": "Box",
                     "mode": "EDIT", "select_mode": ["EDGE"], "reselected": True, "after": dict(box, hash="b"),
                     "before": {"verts": 4, "edges": 4, "faces": 0},
                     "picks": [pick("view3d.select", {"deselect_all": True}),
                               pick("mesh.loop_select", selected=ring,
                                    active={"type": "EDGE", "center": [10, 0, 10], "dir": [1, 0, 0]})]},
                    {"op": "transform.translate", "label": "Move", "props": {"value": [0, 0, 2.0]}, "object": "Box",
                     "mode": "EDIT", "select_mode": ["FACE"], "reselected": True, "after": dict(box, hash="c"),
                     "before": {"verts": 8, "edges": 12, "faces": 5},
                     "picks": [pick("view3d.select", {"deselect_all": True}, select_mode=["FACE"],
                                    selected={"faces": 1, "bounds": bounds},
                                    active={"type": "FACE", "center": [10, 10, 20], "normal": [0, 0, 1]}),
                               pick("mesh.select_more"), pick("mesh.select_more"),
                               pick("mesh.select_all", {"action": "INVERT"}),
                               pick("mesh.select_similar", {"type": "NORMAL"}),
                               pick("mesh.select_linked_pick", selected={"faces": 5, "bounds": bounds,
                                                                         "center": [2, 10, 10]})]},
                ]}
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.mesh.primitive_cube_add(size=20); bpy.context.object.name='Box'; "
                f"bpy.data.texts.new('excample_recording.json').from_string({json.dumps(recording)!r}); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            steps = [model["content"]["steps"][o["id"]]["how"] for o in model["operations"]]
            scale = next(h for h in steps if "Press S" in h)
            # The click before the Alt+click is replaced by it, so only the loop is taught.
            self.assertIn("In Edge select mode (2): Alt+click an edge that runs left to right (X) on the front "
                          "to select its whole edge loop: a ring around the part, halfway up. "
                          "You now have 4 edges selected.", scale)
            move = next(h for h in steps if "Press G" in h)
            for words in ("Click the top face.", "Press Ctrl+Numpad + 2 times to grow the selection ring by ring.",
                          "Press Ctrl+I to invert the selection", "Press Shift+G ▸ Normal",
                          "Point at the piece on the left and press L", "You now have 5 faces selected."):
                self.assertIn(words, move)

    def test_curves_and_spin_are_taught(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "curved.blend"
            output = root / "tutorial-player.json"
            line = {"v": [0, 0, 0, 10, 0, 0, 20, 0, 0], "t": [], "s": [], "e": [0, 1, 1, 2], "hash": "a"}
            tube = {"v": [0, 0, 0, 20, 0, 0, 20, 2, 0], "t": [0, 1, 2], "s": [], "e": [], "hash": "b"}
            points = {"points": [[0, 1]], "total": 2, "all": False,
                      "splines": [{"type": "BEZIER", "cyclic": False, "points": [[-10, 0, 0, False], [10, 0, 0, True]]}]}
            recording = {
                "format": "excample.blend-recording.v1", "recording": False, "mm_per_unit": 1.0, "start": {},
                "steps": [
                    {"op": "curve.primitive_bezier_curve_add", "label": "Add Bézier", "props": {}, "object": "Wire",
                     "mode": "OBJECT", "after": dict(line, hash="a")},
                    {"op": "curve.extrude_move", "label": "Extrude Curve and Move", "props": {}, "object": "Wire",
                     "mode": "EDIT", "select_mode": ["POINT"], "reselected": True, "before": points,
                     "macros": [{"op": "curve.extrude", "props": {}},
                                {"op": "transform.translate", "props": {"value": [0, 5.0, 0]}}],
                     "after": dict(line, hash="c")},
                    {"op": "curve.settings", "label": "Curve settings", "props": {"bevel_depth": 2.0}, "object": "Wire",
                     "mode": "OBJECT", "after": tube},
                    {"op": "mesh.spin", "label": "Spin", "props": {"steps": 24, "angle": 3.141593, "axis": [0, 0, 1]},
                     "object": "Ring", "mode": "EDIT", "select_mode": ["VERT"], "reselected": True,
                     "before": {"verts": 4, "edges": 4, "faces": 1, "all": True}, "after": dict(tube, hash="d")},
                ]}
            make_fixture = (
                "import bpy; bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False); "
                "u=bpy.context.scene.unit_settings; u.length_unit='MILLIMETERS'; u.scale_length=0.001; "
                "bpy.ops.curve.primitive_bezier_curve_add(radius=10); o=bpy.context.object; o.name='Wire'; "
                "o.data.bevel_depth=2; "
                "bpy.ops.mesh.primitive_plane_add(size=5, location=(20, 0, 0)); bpy.context.object.name='Ring'; "
                f"bpy.data.texts.new('excample_recording.json').from_string({json.dumps(recording)!r}); "
                f"bpy.ops.wm.save_as_mainfile(filepath={str(source)!r})"
            )
            subprocess.run([BLENDER, "--background", "--factory-startup", "--python-expr", make_fixture],
                           check=True, capture_output=True, timeout=60)
            subprocess.run([BLENDER, "--background", "--factory-startup", "--disable-autoexec",
                            str(source), "--python", str(SCRIPT), "--", str(output)],
                           check=True, capture_output=True, timeout=120)
            model = json.loads(output.read_text(encoding="utf-8"))["models"][0]
            content = model["content"]
            # A curve left as a curve is still taught, as its own chapter.
            titles = [chapter["title"] for chapter in content["chapters"]]
            self.assertIn("Wire", titles)
            steps = [content["steps"][o["id"]]["how"] for o in model["operations"]]
            self.assertTrue(any("Add ▸ Curve ▸ Bézier (Shift+A)" in h and "Press F2 and name it Wire" in h for h in steps))
            extrude = next(h for h in steps if "Press E" in h)
            self.assertIn("Click the end point on the right of the curve to select it.", extrude)
            self.assertIn("press Y, type 5 mm and press Enter", extrude)
            bevel = next(h for h in steps if "Object Data" in h)
            self.assertIn("Geometry ▸ Bevel ▸ Depth 2 mm", bevel)
            spin = next(h for h in steps if "spin" in h)
            for words in ("Numpad 7 for the Top view", "Press F3, type “spin”", "Steps 24, Angle 180°"):
                self.assertIn(words, spin)
            self.assertNotIn("A full turn closes", spin)
            # Sections follow the design process, not one section per operation; no size read-outs.
            sections = [u["title"] for u in content["follow_units"]]
            for title in ("Start the Wire from a Bézier curve", "Draw the Wire's path", "Give the Wire thickness",
                          "Spin the profile into half a shell"):
                self.assertIn(title, sections)
            self.assertFalse(any("Result:" in h for h in steps))

if __name__ == "__main__":
    unittest.main()
