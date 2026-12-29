"""An outline that is drawn corner by corner, filled and pulled up (user request 2026-12-29)."""
import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

from test_step_picture import ROOT, camera, picture

sys.path.insert(0, str(ROOT.parents[2] / 'tools/f3d_replay'))
import recording_to_lesson as conv

spec = importlib.util.spec_from_file_location('drawn_outline_actions', ROOT / 'modules/modeling_action/actions.py')
actions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(actions)

L = [(0, 0, 0), (0, 0, 3), (1, 0, 3), (1, 0, 1), (4, 0, 1), (4, 0, 0)]


def frame(n, faces=()):
    return {'vertices': [list(p) for p in L[:n]], 'faces': list(faces), 'selected_faces': [], 'wire_edges': [[i, i + 1] for i in range(n - 1)]}


def lesson():
    """A point, five sides, the filled face."""
    steps = [{'object': 'p1', 'mode': 'EDIT_MESH', 'operator': 'mesh.extrude_region_move', 'args': {'distance': 1., 'direction': [0., 0., 1.]},
              'frames': [frame(n), frame(n + 1)]} for n in range(1, 6)]
    full = {**frame(6, [list(range(6))]), 'triangles': [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]]}
    return steps + [{'object': 'p1', 'mode': 'EDIT_MESH', 'operator': 'mesh.edge_face_add', 'args': {}, 'frames': [frame(6), full]}]


class DrawnOutlineTests(unittest.TestCase):
    def test_every_side_is_seen_from_the_front_in_one_view(self):
        steps = lesson()
        views = [camera.outline_view(steps, i) for i in range(6)]
        for normal, corners in views:
            self.assertAlmostEqual(abs(normal[1]), 1.)
            self.assertEqual(len(corners), 6)
        self.assertEqual(len({camera.work_target(steps, i, 5.) for i in range(6)}), 1)

    def test_a_face_that_is_pulled_is_not_a_drawing(self):
        steps = lesson()
        up = {'object': 'p1', 'mode': 'EDIT_MESH', 'operator': 'mesh.extrude_region_move', 'args': {'distance': 2.}, 'frames': [steps[-1]['frames'][-1]] * 2}
        self.assertIsNone(camera.outline_view(steps + [up], 6))
        self.assertFalse(camera.draws_side(up))
        self.assertTrue(camera.draws_side(steps[0]))

    def test_the_learner_drags_the_point_not_the_yellow_plus(self):
        use = actions._tool_use('mesh.extrude_region_move', {'distance': 1., 'direction': [0., 0., 1.]}, lesson()[0])[0]
        self.assertIn('next corner', use['you'])
        self.assertNotIn('plus', use['you'])

    def test_card_picture_shows_the_new_side_on_the_whole_outline(self):
        data = picture.scene(lesson(), 2, 2)
        self.assertFalse(data['new'].any())
        self.assertEqual([len(points) // 2 for points, _ in data['outline']], [2, 1])
        self.assertTrue(np.allclose(data['outline'][1][0], [L[2], L[3]]))

    def test_recorded_sides_become_plain_steps(self):
        rec = {'op': 'mesh.extrude_region_move', 'props': {}, 'macros': [{'props': {}}, {'props': {'value': [0., 0., 3.]}}],
               'before': {'verts': 1, 'edges': 0, 'faces': 0, 'normal': None}}
        step = conv._edit_step(rec, {'id': 'x'})
        self.assertEqual(step['args'], {'distance': 3., 'direction': [0., 0., 1.]})
        self.assertIn('next corner', step['do'])
        self.assertIn('Fill', conv._edit_step({'op': 'mesh.edge_face_add', 'props': {}}, {'id': 'x'})['do'])


if __name__ == '__main__':
    unittest.main()


def test_the_website_says_it_as_drawing():
    import sys, types
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/f3d_replay"))
    sys.modules.setdefault("bpy", types.ModuleType("bpy"))
    import blend_to_player as web
    side = {"op": "mesh.extrude_region_move", "mode": "EDIT", "before": {"verts": 1, "edges": 0},
            "macros": [{"op": "transform.translate", "props": {"value": [0, 0, 2.0]}}]}
    title, how, _ = web._teach(side, 1.0)
    assert title == "Draw the next side" and "line" in how
    assert web._feature_title("Body", [side]) == "Draw the Body's outline"
    pulled = dict(side, before={"verts": 4, "edges": 4, "faces": 1})
    assert web._teach(pulled, 1.0)[0] == "Extrude"
