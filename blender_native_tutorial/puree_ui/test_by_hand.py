"""Whole parts sized and placed by eye count as right (user request 2026-12-24)."""
import runpy
from pathlib import Path
import unittest

OPS = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/modules/modeling_action/actions.py'))
box = lambda c, s: {'lo': [a - b / 2 for a, b in zip(c, s)], 'hi': [a + b / 2 for a, b in zip(c, s)]}
START, PLATE = box((0, 0, 0), (2, 2, 2)), box((0, 0, 0), (50, 73, 9.5))


def fits(got, want, start=None, model=73.):
    return OPS['box_fits'](got['lo'], got['hi'], want, start, model)


class ByHandTests(unittest.TestCase):
    def test_close_is_right_and_far_is_not(self):
        self.assertTrue(fits(box((0, 0, 0), (54, 68, 10.3)), PLATE, START))
        self.assertFalse(fits(box((0, 0, 0), (90, 73, 9.5)), PLATE, START))

    def test_nothing_done_yet_never_counts(self):
        self.assertFalse(fits(START, PLATE, START))
        flat = box((0, 0, 0), (50, 73, 2))              # only the height is left to do
        self.assertFalse(fits(flat, PLATE, flat))
        near = box((3, 0, 0), (50, 73, 9.5))            # a move smaller than the tolerance, but one that shows
        self.assertFalse(fits(PLATE, near, PLATE))
        self.assertTrue(fits(box((2.5, 0, 0), (50, 73, 9.5)), near, PLATE))

    def test_a_thin_pin_must_still_be_at_its_own_spot(self):
        pin = box((-19, -6, 5), (3.2, 3.2, 14.6))
        self.assertTrue(fits(box((-18, -7, 5), (3.2, 3.2, 14.6)), pin))
        self.assertFalse(fits(box((-15, -6, 5), (3.2, 3.2, 14.6)), pin))

    def test_a_large_model_does_not_excuse_a_wrong_size(self):
        self.assertFalse(fits(box((0, 0, 0), (50, 73, 5)), PLATE, model=900.))
        self.assertTrue(fits(box((0, 0, 3), (50, 73, 9.5)), PLATE, model=900.))

    def test_the_mouse_way_names_the_handle(self):
        step = {'object': 'p1', 'operator': 'object.transform', 'placements': [dict(PLATE, id='p1')],
                'args': {'transform': 'resize', 'value': [25, 1, 1], 'orient_axis': 'Z'}}
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], 'Scale tool  ▸  drag the red handle')
        step['args'] = {'transform': 'translate', 'value': [0, 0, 4], 'orient_axis': 'Z'}
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], 'Move tool  ▸  drag the blue arrow')
        step['args']['orient'] = 'LOCAL'
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], '')


if __name__ == '__main__':
    unittest.main()
