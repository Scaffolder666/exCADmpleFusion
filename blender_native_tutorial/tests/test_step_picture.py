"""The before/after picture on a task card: what it marks as new, and where its arrows point."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np

SOURCE = Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/visuals/step_picture.py'
_spec = importlib.util.spec_from_file_location('step_picture', SOURCE)
picture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(picture)

FACES = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]


def box(centre, size):
    c, h = np.array(centre, float), np.array(size, float) / 2
    corners = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    return {'vertices': [list(c + h * np.array(k)) for k in corners], 'faces': FACES}


def step(i, obj, operator, frame, **args):
    return {'id': i, 'object': obj, 'operator': operator, 'args': args, 'frames': [frame]}


class StepPictureTests(unittest.TestCase):
    def test_growing_block_shows_start_and_goal_with_arrows_outward(self):
        steps = [step('a', 'p1', 'object.primitive_add', box((0, 0, 0), (2, 2, 2))),
                 step('b', 'p1', 'object.transform', box((0, 0, 0), (50, 70, 10)))]
        out = picture.scene(steps, 1, 1)
        self.assertTrue(out['moved'])
        self.assertEqual(len(out['arrows']), 2)            # wide and long; it hardly gets taller
        self.assertAlmostEqual(float(np.ptp(out['before'][0], axis=0).max()), picture.MIN_START * 70)
        self.assertEqual(steps[0]['frames'][0]['vertices'][0], [-1., -1., -1.])     # the lesson itself is unchanged

    def test_move_has_one_arrow_from_start_to_goal(self):
        steps = [step('a', 'p1', 'object.primitive_add', box((0, 0, 0), (2, 2, 2))),
                 step('b', 'p1', 'object.transform', box((9, 0, 0), (2, 2, 2)))]
        (a, b), = picture.scene(steps, 1, 1)['arrows']
        self.assertEqual((list(a), list(b)), ([0, 0, 0], [9, 0, 0]))

    def test_copy_marks_only_the_new_one(self):
        one, two = box((0, 0, 0), (2, 2, 2)), box((9, 0, 0), (2, 2, 2))
        both = {'vertices': one['vertices'] + two['vertices'], 'faces': FACES + [[i + 8 for i in f] for f in FACES]}
        steps = [step('a', 'p1', 'object.primitive_add', one), step('b', 'p1', 'object.modifier_set', both)]
        self.assertEqual(list(picture.scene(steps, 1, 1)['new']), [False] * 12 + [True] * 12)

    def test_used_cutter_is_not_drawn_as_part_of_the_model(self):
        steps = [step('a', 'base', 'object.primitive_add', box((0, 0, 0), (9, 9, 2))),
                 step('b', 'pin', 'object.primitive_add', box((0, 0, 0), (1, 1, 5))),
                 step('c', 'base', 'object.modifier_set', box((0, 0, 0), (9, 9, 2)), settings={'object': {'part': 'pin'}})]
        self.assertEqual(len(picture.scene(steps, 1, 1)['context']), 1)
        self.assertEqual(picture.scene(steps, 2, 2)['context'], [])

    def test_everything_drawn_is_inside_the_picture(self):
        points = np.array(box((3, 4, 5), (50, 7, 20))['vertices'])
        _, project = picture.view(points, 1.5)
        for p in points:
            u, v = project(p)
            self.assertTrue(0 < u < 1 and 0 < v < 1)


if __name__ == '__main__':
    unittest.main()
