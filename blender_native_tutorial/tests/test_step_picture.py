"""The before/after picture on a task card: what it marks as new, and where its arrows point."""
import importlib.util
import math
from pathlib import Path
import sys
import types
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial'


def load(name):
    """A player module on its own: its packages import Blender, which the tests do not have."""
    full = 'player.' + name
    for package in ('player', full.rpartition('.')[0]):
        sys.modules.setdefault(package, types.ModuleType(package)).__path__ = []
    spec = importlib.util.spec_from_file_location(full, ROOT / (name.replace('.', '/') + '.py'))
    module = sys.modules[full] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    setattr(sys.modules[full.rpartition('.')[0]], full.rpartition('.')[2], module)
    return module


turning = load('runtime.turning')
camera = load('runtime.camera')
picture = load('visuals.step_picture')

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

    def test_new_small_part_is_shown_alone_and_a_modifier_marks_its_whole_part(self):
        steps = [step('a', 'base', 'object.primitive_add', box((0, 0, 0), (90, 90, 9))),
                 step('b', 'pin', 'object.primitive_add', box((0, 0, 0), (2, 2, 2))),
                 step('c', 'pin', 'object.transform', box((40, 0, 0), (2, 2, 2))),
                 step('d', 'base', 'object.modifier_add', box((0, 0, 0), (90, 90, 9.1)), type='BEVEL')]
        self.assertEqual(picture.scene(steps, 1, 1)['context'], [])         # else a dot under the base
        self.assertEqual(len(picture.scene(steps, 2, 2)['context']), 1)     # where it goes needs the base
        self.assertTrue(picture.scene(steps, 3, 3)['new'].all())

    def test_place_shows_the_part_in_the_finished_model(self):
        steps = [step('a', 'pin', 'object.primitive_add', box((0, 0, 0), (1, 1, 1))), step('b', 'base', 'object.primitive_add', box((0, 0, 0), (9, 9, 1))),
                 step('c', 'base', 'object.modifier_set', box((0, 0, 0), (9, 9, 2)), settings={'object': {'part': 'pin'}}), step('d', 'lid', 'object.primitive_add', box((0, 0, 9), (9, 9, 1)))]
        faint, purple, points = picture.place(steps, 1, 2, True)        # a chapter: the whole model, its own parts purple
        self.assertEqual((len(faint), len(purple)), (1, 1))
        self.assertEqual(float(np.ptp(points[:, 2])), 10.5)
        faint, purple, points = picture.place(steps, 0, 0, False)       # a part that only cuts is shown too, and close
        self.assertEqual((len(faint), len(purple)), (2, 1))
        self.assertLess(float(np.ptp(points[:, 0])), 2)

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
        cut = picture.scene(steps, 2, 2)            # the step that cuts: the part to pick is purple, the other one grey
        self.assertEqual(float(np.ptp(cut['after'][0], axis=0).max()), 5.)
        self.assertEqual(float(np.ptp(cut['context'][0][0], axis=0).max()), 9.)
        steps.append(step('d', 'base', 'object.primitive_add', box((0, 0, 0), (9, 9, 3))))
        self.assertEqual(picture.scene(steps, 3, 3)['context'], [])

    def test_everything_drawn_is_inside_the_picture(self):
        points = np.array(box((3, 4, 5), (50, 7, 20))['vertices'])
        _, project = picture.view(points, 1.5)
        for p in points:
            u, v = project(p)
            self.assertTrue(0 < u < 1 and 0 < v < 1)


WEDGE = [[0, 0, 0], [6, 0, 0], [6, 0, 2], [0, 2, 0], [6, 2, 0], [6, 2, 2]]
X = np.array([1., 0., 0.])


class HiddenSideTests(unittest.TestCase):
    def test_a_smaller_face_on_the_back_is_marked_and_drawn_from_there(self):
        before = box((0, 0, 0), (4, 4, 4))
        inner = [[-1, 2, -1], [1, 2, -1], [1, 2, 1], [-1, 2, 1]]            # on the back (+Y) face, corners 3 2 6 7
        after = {'vertices': before['vertices'] + inner,
                 'faces': [f for f in FACES if f != [2, 3, 7, 6]] + [[3, 8, 9, 2], [2, 9, 10, 6], [6, 10, 11, 7], [7, 11, 8, 3], [8, 11, 10, 9]],
                 'selected_faces': [9]}
        steps = [step('a', 'p1', 'object.primitive_add', before), step('b', 'p1', 'mesh.inset', after)]
        out = picture.scene(steps, 1, 1)
        self.assertEqual(int(out['new'].sum()), 2)            # the inner square only
        self.assertGreater(out['eye'][1], 0)                  # seen from the back


class TurnTests(unittest.TestCase):
    def turned(self, points, degrees):
        return turning.rotated(points, X, math.radians(degrees), np.zeros(3))

    def test_a_wedge_turned_the_other_way_is_not_right(self):
        goal = self.turned(WEDGE, 90)
        self.assertTrue(turning.in_place(goal, goal, WEDGE))
        self.assertFalse(turning.faces_right(self.turned(WEDGE, -90), goal, WEDGE))
        self.assertFalse(turning.faces_right(WEDGE, goal, WEDGE))

    def test_a_few_degrees_off_is_right(self):
        goal = self.turned(WEDGE, 90)
        for slip in (-5, 5):
            self.assertTrue(turning.in_place(self.turned(WEDGE, 90 + slip), goal, WEDGE))

    def test_a_tilted_part_is_right_in_the_moves_after_the_turn(self):
        # a small screw lying down, 7 degrees off, then moved in three goes: its box is wider, the part is right
        screw = [[1.8 * math.cos(k), 1.8 * math.sin(k), z] for z in (-.6, .6) for k in np.linspace(0, math.tau, 16, endpoint=False)]
        goal = self.turned(screw, 90)
        end = goal + [16.7, -10.2, 38.1]
        frames = lambda p: [{'vertices': [list(q) for q in p], 'faces': []}]
        steps = [{'object': 'screw', 'frames': frames(goal)}, {'object': 'screw', 'frames': frames(end)}]
        at = lambda p: {'id': 'screw', 'lo': list(np.min(p, axis=0)), 'hi': list(np.max(p, axis=0))}
        start, first = at(goal), at(goal + [16.7, 0, 0])
        shape = turning.shape_in_box(steps, first)
        there = lambda d: turning.moved_there(self.turned(screw, 97) + d, shape, first, start, 2.)
        self.assertTrue(there([17.4, 0, 0]))
        self.assertFalse(there([0, 0, 0]))                         # not moved yet
        self.assertFalse(there([8, 0, 0]))
        # up a little too short: the direction already done stays ticked (step 116)
        two, up = at(goal + [16.7, -10.2, 0]), self.turned(screw, 97) + [16.0, -10.5, 33.8]
        judged = lambda axis: turning.moved_there(up, turning.shape_in_box(steps, two), two, first, 2., axis)
        self.assertTrue(judged(1))
        self.assertFalse(judged(2) or turning.moved_there(up, turning.shape_in_box(steps, two), two, first, 2.))
        click = {k: v for k, v in at(end).items() if k != 'id'}     # "click the screw": its place has no id
        self.assertTrue(turning.moved_there(self.turned(screw, 97) + [16.7, -10.2, 38.1], turning.shape_in_box(steps, click), click, None, 2.))
        near = at(goal + [1.9, 0, 0])                              # a short move, within what counts as close
        shape_near = turning.shape_in_box(steps, near)
        self.assertFalse(turning.moved_there(goal, shape_near, near, start, 2.))
        self.assertTrue(turning.moved_there(goal + [1.6, 0, 0], shape_near, near, start, 2.))
        self.assertFalse(turning.moved_there(np.array(screw) + [16.7, 0, 0], shape, first, start, 2.))      # not turned
        self.assertFalse(turning.moved_there(goal, goal, at(goal), at(np.array(goal) * 1.1), 2.))           # a change of size has its own check

    def test_a_part_a_little_too_long_may_still_be_a_few_degrees_off(self):
        # a thin rod made 8 % too long, then turned 9.6 degrees too far: each is close, so both together are
        rod = np.array([[math.cos(k), math.sin(k), z] for z in (-14.5, 14.5) for k in np.linspace(0, math.tau, 16, endpoint=False)])
        goal = self.turned(rod, 120)
        self.assertTrue(turning.in_place(self.turned(rod * [.92, .92, 1.08], 129.6), goal, rod))
        self.assertFalse(turning.in_place(self.turned(rod * [.92, .92, 1.08], 135), goal, rod))
        self.assertFalse(turning.in_place(self.turned(rod * [.92, .92, 1.08], -120), goal, rod))

    def test_a_long_part_turned_about_its_own_length(self):
        # the slats of a seat counted as turned while they still lay flat (2027-01-01)
        slat = np.array([[x, y, z] for x in (-267, 267) for y in (-16, 16) for z in (-10, 10)], dtype=float)
        for angle in (17, 90, -5):
            goal = self.turned(slat, angle)
            self.assertFalse(turning.faces_right(slat, goal, slat), angle)
            self.assertFalse(turning.faces_right(self.turned(slat, -angle), goal, slat) and abs(angle) != 90, angle)
            self.assertTrue(turning.faces_right(self.turned(slat, angle * 1.15), goal, slat), angle)        # by eye
            self.assertTrue(turning.faces_right(self.turned(slat * [1.1, .9, .9], angle), goal, slat), angle)
        bar = np.array([[x, 10 * math.cos(k), 10 * math.sin(k)] for x in (-267, 267) for k in np.linspace(0, math.tau, 24, endpoint=False)])
        self.assertTrue(turning.faces_right(bar, self.turned(bar, 40), bar))         # round: the same either way

    def test_an_even_part_is_right_either_way(self):
        rod = [[x, 3 * math.cos(k), 3 * math.sin(k)] for x in (-1, 1) for k in np.linspace(0, math.tau, 24, endpoint=False)]
        goal = turning.rotated(rod, np.array([0., 0., 1.]), math.pi / 2, np.zeros(3))
        self.assertTrue(turning.faces_right(turning.rotated(rod, np.array([0., 0., 1.]), -math.pi / 2, np.zeros(3)), goal, rod))

    def test_the_curved_arrow_goes_the_way_the_part_turns(self):
        before = box((0, 0, 0), (2, 2, 10))
        after = {'vertices': [list(p) for p in turning.rotated(before['vertices'], X, math.radians(90), np.zeros(3))], 'faces': FACES}
        steps = [step('a', 'p1', 'object.primitive_add', before), step('b', 'p1', 'object.transform', after, transform='rotate')]
        (arrow,) = picture.scene(steps, 1, 1)['arrows']
        self.assertGreater(len(arrow), 2)
        first, last = arrow[0], arrow[-1]
        self.assertGreater(float(np.cross(first, last)[0]), 0)         # the positive way round X


class InSightTests(unittest.TestCase):
    def test_a_ring_is_taken_where_no_other_ring_crosses_it(self):
        eye = np.array([.5, -.7, .5]) / np.linalg.norm([.5, -.7, .5])
        spot = turning.ring_spot((1, 0, 0), eye, 1.2)
        self.assertAlmostEqual(float(spot[0]), 0)
        self.assertGreater(min(abs(spot[1]), abs(spot[2])), .4)                 # between the green and the blue ring
        for axis, look in (((0, 1, 0), (.4, -.64, .65)), ((1, 0, 0), (.64, .3, .7)), ((-1, 0, 0), (.77, -.64, .05))):
            look = np.array(look) / np.linalg.norm(look)
            self.assertGreater(float(turning.ring_spot(axis, look, 1.2) @ look), .55)     # facing them, not out at the white circle
        self.assertIsNone(turning.ring_spot((.6, .8, 0), eye, 1.2))

    def test_only_a_face_turned_away_is_out_of_sight(self):
        block = box((0, 0, 0), (2, 2, 2))
        eye = (4, -8, 6)
        self.assertTrue(camera.in_sight(dict(block, selected_faces=[1]), eye))        # the top
        self.assertFalse(camera.in_sight(dict(block, selected_faces=[0]), eye))       # the bottom
        self.assertFalse(camera.in_sight(dict(block, selected_edges=[[0, 3]]), (6, 0, 6)))
        self.assertTrue(camera.in_sight(dict(block, selected_edges=[[4, 5]]), eye))
        self.assertTrue(camera.in_sight(block, eye))                                  # nothing to click


if __name__ == '__main__':
    unittest.main()
