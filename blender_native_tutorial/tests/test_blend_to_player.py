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
            self.assertEqual(len(model["operations"]), 1)
            self.assertEqual(model["operations"][0]["args"]["settings"]["width"], 0.15)
            self.assertEqual(model["operations"][0]["args"]["settings"]["segments"], 2)
            frame = model["frames"][model["operations"][0]["id"]]
            self.assertGreater(len(frame["v"]), 8 * 3)
            self.assertGreater(len(frame["t"]), 0)
            self.assertEqual(model["provenance"]["geometry_available"], True)
            self.assertIn("manual edits", model["provenance"]["history_limit"])


if __name__ == "__main__":
    unittest.main()
