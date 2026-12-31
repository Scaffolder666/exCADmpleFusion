"""An outline that is drawn corner by corner, filled and pulled up (user request 2026-12-29)."""
import importlib.util
import sys
import math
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

    def test_a_point_is_seen_before_it_is_taken_to_the_outline(self):
        steps = lesson()
        far = {'vertices': [[60., 0., 0.]], 'faces': [], 'selected_faces': [], 'wire_edges': []}
        steps.insert(0, {'object': 'p1', 'mode': 'EDIT_MESH', 'operator': 'transform.translate', 'args': {'value': [-60., 0., 0.]}, 'frames': [far, frame(1)]})
        centre, radius, distance = camera.work_target(steps, 0, 5.)
        self.assertLessEqual(math.dist(centre, (60., 0., 0.)), radius + 1e-6)
        self.assertTrue(camera.fits(centre, radius, centre, distance))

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


class TurnedOutlineTests(unittest.TestCase):
    """Half an outline is turned all the way round by Screw (user request 2026-12-29)."""
    def steps(self):
        half = [(0, 0, 0), (0, 0, 2), (0, 5, 2), (0, 5, 0)]
        line = lambda n, **more: {'vertices': [list(p) for p in half[:n]], 'faces': [], 'selected_faces': [], 'wire_edges': [[i, i + 1] for i in range(n - 1)], **more}
        solid = lambda size: {'vertices': [[0, 0, 0], [size, 0, 0], [0, size, 0], [0, 0, size]], 'faces': [[0, 2, 1], [0, 1, 3], [1, 2, 3], [0, 3, 2]]}
        part = lambda op, a, b, **args: {'object': 'p1', 'mode': 'OBJECT' if op.startswith('object') else 'EDIT_MESH', 'operator': op, 'args': args, 'frames': [a, b]}
        return [part('mesh.extrude_region_move', line(n), line(n + 1), distance=1., direction=[0., 1., 0.]) for n in (1, 2, 3)] + [
            part('object.modifier_add', line(4), line(4, shown=solid(9.)), type='SCREW', name='Screw', settings={}),
            part('object.modifier_set', line(4, shown=solid(9.)), line(4, shown=solid(5.)), name='Screw', settings={'axis': 'Y', 'steps': 48})]

    def test_it_is_drawn_seen_straight_and_then_seen_as_a_solid(self):
        steps = self.steps()
        for i in range(3):
            self.assertEqual(tuple(abs(c) for c in camera.outline_view(steps, i)[0]), (1., 0., 0.))
        self.assertIsNone(camera.outline_view(steps, 3))
        self.assertIsNone(camera.turned_shape(steps, 2))
        self.assertEqual(camera.turned_shape(steps, 3), camera.turned_shape(steps, 4))

    def test_card_shows_the_shape_it_becomes_not_the_one_before_its_settings(self):
        steps = self.steps()
        for data in (picture.scene(steps, 1, 1), picture.scene(steps, 3, 3)):
            self.assertEqual(data['after'][0].max(), 5.)

    def test_the_recorded_modifier_is_said_as_turning(self):
        conv.MODIFIER_DEFAULTS['SCREW'] = {'axis': 'Z', 'steps': 16, 'use_merge_vertices': False}
        rec = {'op': 'object.modifier_add', 'modifier': {'type': 'SCREW', 'name': 'Screw', 'settings': {'axis': 'Y', 'steps': 48, 'use_merge_vertices': True}}}
        add, put = conv._modifier_step(rec, {'id': 'x'}, {}, {})
        self.assertIn('round', add['do'])
        self.assertEqual(list(put['args']['settings']), ['axis', 'steps', 'use_merge_vertices'])
        self.assertIn('goes round Y', put['do'])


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
