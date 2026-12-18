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

if __name__ == "__main__":
    unittest.main()
