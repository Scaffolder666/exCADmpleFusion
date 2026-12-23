"""The Blender service writes a player lesson only for a .blend with Recorder steps."""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "f3d_replay"))
import server  # noqa: E402


def fake_blender(recorded):
    def run(cmd, **kw):
        out = cmd[-1]
        json.dump({"models": [{"provenance": {"history_limit": "some text", "recorded_step_count": recorded}}]}, open(out, "w"))
        return mock.Mock(stdout="", stderr="", returncode=0)
    return run


class BlendLessonTests(unittest.TestCase):
    def test_a_plain_blend_gets_no_lesson_and_no_error(self):
        with mock.patch.object(server.subprocess, "run", fake_blender(0)), mock.patch.object(server, "_attach_lesson") as attach:
            server.run_blend(b"BLENDER-v", "enclosure.blend")
        attach.assert_not_called()

    def test_a_recorded_blend_gets_its_lesson(self):
        with mock.patch.object(server.subprocess, "run", fake_blender(12)), mock.patch.object(server, "_attach_lesson") as attach:
            server.run_blend(b"BLENDER-v", "v8.blend")
        attach.assert_called_once()


if __name__ == "__main__":
    unittest.main()
