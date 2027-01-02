"""What a part rests on is found in the shapes alone, and is not said when it is not certain (runtime/relating.py)."""
import math
import unittest

from test_step_picture import box, load, step

load('runtime.learner_lock')
load('runtime.comparing')
performing = load('runtime.performing')
relating = load('runtime.relating')
POST = (10, 10, 100)
BEAM = (200, 10, 10)


def table(beam=(0, 0, 105), **args):
    """Two posts, and a beam that is moved onto them."""
    return [step('a', 'left', 'object.primitive_draw', box((-90, 0, 50), POST)), step('b', 'right', 'object.primitive_draw', box((90, 0, 50), POST)),
            step('c', 'beam', 'object.primitive_draw', box((0, -200, 5), BEAM)), step('d', 'beam', 'object.transform', box(beam, BEAM), transform='translate', **args)]


class WhatItRestsOnTests(unittest.TestCase):
    def test_the_tops_of_the_posts_with_their_outline(self):
        found = relating.supports(table(), 3)
        self.assertEqual([name for name, _, _ in found], ['left', 'right'])
        for _, line, way in found:
            self.assertEqual({round(p[2], 6) for p in line}, {100.})
            self.assertEqual(line[0], line[-1])
            self.assertEqual(len({tuple(p) for p in line}), 4)
            self.assertAlmostEqual(way[2], 1.)

    def test_a_gap_or_only_a_side_is_no_support(self):
        self.assertEqual(relating.supports(table((0, 0, 106)), 3), [])
        beside = table()
        beside[3] = step('d', 'beam', 'object.transform', box((0, 10, 50), BEAM), transform='translate')
        self.assertEqual(relating.supports(beside, 3), [])

    def test_only_what_is_there_by_now(self):
        steps = table()
        late = [steps[0], steps[2], steps[3], steps[1]]
        self.assertEqual([name for name, _, _ in relating.supports(late, 2)], ['left'])

    def test_not_a_step_that_moves_nothing(self):
        steps = table()
        self.assertEqual(relating.supports(steps, 2), [])
        steps[3]['args'] = {'transform': 'rotate'}
        self.assertEqual(relating.supports(steps, 3), [])

    def test_not_on_or_for_a_piece_that_cuts_or_one_that_was_hidden(self):
        cut = step('e', 'other', 'object.modifier_set', box((0, 0, 0), (1, 1, 1)), settings={'object': {'part': 'beam'}})
        self.assertEqual(relating.supports(table() + [cut], 3), [])
        cut['args'] = {'settings': {'object': {'part': 'left'}}}
        self.assertEqual([name for name, _, _ in relating.supports(table() + [cut], 3)], ['right'])
        steps = table()
        steps[2]['put_away'] = ['left']
        self.assertEqual([name for name, _, _ in relating.supports(steps, 3)], ['right'])

    def test_a_wide_floor_does_not_say_where(self):
        steps = [step('a', 'floor', 'object.primitive_draw', box((0, 0, -5), (1000, 1000, 10))), step('b', 'cup', 'object.transform', box((30, 0, 5), (10, 10, 10)), transform='translate')]
        self.assertEqual(relating.supports(steps, 1), [])

    def test_many_supports_are_a_surface(self):
        steps = [step(str(i), str(i), 'object.primitive_draw', box((i * 30, 0, 50), POST)) for i in range(6)]
        steps.append(step('d', 'beam', 'object.transform', box((75, 0, 105), BEAM), transform='translate'))
        self.assertEqual(relating.supports(steps, 6), [])

    def test_slanted_ends_as_on_a_chair(self):
        a = math.radians(25)
        turned = lambda frame: dict(frame, vertices=[[p[0] * math.cos(a) + p[2] * math.sin(a), p[1], p[2] * math.cos(a) - p[0] * math.sin(a)] for p in frame['vertices']])
        steps = table()
        for s in steps:
            s['frames'] = [turned(s['frames'][0])]
        self.assertEqual(len(relating.supports(steps, 3)), 2)


class HowItIsShownTests(unittest.TestCase):
    def test_first_what_is_there_then_what_comes_on_it(self):
        beats = relating.beats(relating.supports(table(), 3))
        self.assertEqual([(b['say'], b['act']) for b in beats], [('Look at the tops of these two parts.', 'trace'), ('This one rests on them.', 'link')])
        one = relating.beats([('left', (), ())])
        self.assertEqual([b['say'] for b in one], ['Look at the top of this part.', 'This one rests on it.'])

    def test_a_small_face_gets_a_ring_and_a_large_one_its_edge(self):
        large, small = [(0, 0), (200, 0), (200, 80), (0, 80), (0, 0)], [(0, 0), (12, 0), (12, 4), (0, 4), (0, 0)]
        self.assertEqual(performing.round_it(large, 26), large)
        ring = performing.round_it(small, 26)
        self.assertEqual([round(c, 6) for c in performing.middle(ring)], [6, 2])
        self.assertTrue(all(math.dist(q, (6, 2)) > 15 for q in ring))
        self.assertLess(math.dist(ring[0], ring[-1]), 1e-9)


if __name__ == '__main__':
    unittest.main()
