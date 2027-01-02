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


def bays(*moved, start=0):
    """Two posts and a beam, again and again further back; `moved`: how far the left post of each is moved in."""
    steps = []
    for n, left in enumerate(moved, start):
        for j, s in enumerate(table()):
            s['id'], s['object'] = s['id'] + str(n), s['object'] + str(n)
            s['frames'][0]['vertices'] = [[p[0] + left * (j == 0), p[1] + 300 * n, p[2]] for p in s['frames'][0]['vertices']]
            steps.append(s)
    return steps


class TheSameAgainTests(unittest.TestCase):
    def test_only_the_same_placing_somewhere_else(self):
        steps = bays(0, 0, 20)
        self.assertEqual([len(relating.supports(steps, i)) for i in (3, 7, 11)], [2, 2, 2])
        self.assertTrue(relating.same(steps, 3, 7))
        self.assertFalse(relating.same(steps, 7, 11))         # two again, but one post stands further in
        self.assertFalse(relating.same(steps, 3, 2))

    def test_names_and_orders_do_not_count(self):
        steps = bays(0, 0)
        steps[4], steps[5] = steps[5], steps[4]
        steps[4]['object'], steps[5]['object'], steps[6]['object'], steps[7]['object'] = 'x', 'a', 'q', 'q'
        frame = steps[7]['frames'][0]
        n = len(frame['vertices'])
        steps[7]['frames'] = [dict(frame, vertices=frame['vertices'][::-1], faces=[[n - 1 - i for i in reversed(f)] for f in frame['faces']][::-1], triangles=None)]
        # a box turned inside out in its list is the same box
        steps[7]['frames'][0]['faces'] = [f[::-1] for f in steps[7]['frames'][0]['faces']]
        self.assertTrue(relating.same(steps, 3, 7))

    def test_another_size_turn_tool_or_a_set_is_not_the_same(self):
        def change(points=None, **step_):
            steps = bays(0, 0)
            if points:
                steps[7]['frames'][0]['vertices'] = [points(p) for p in steps[7]['frames'][0]['vertices']]
            steps[7].update(step_)
            return relating.same(steps, 3, 7)
        self.assertTrue(change())
        self.assertFalse(change(lambda p: [p[0] * 1.02, p[1], p[2]]))                    # longer
        self.assertFalse(change(lambda p: [p[0] + 3, p[1], p[2]]))                       # sticks out more at one end
        self.assertFalse(change(lambda p: [p[0] + .1 * (p[1] - 300), p[1], p[2]]))      # askew
        self.assertFalse(change(operator='object.duplicate', args={'value': [0, 300, 0]}))
        self.assertFalse(change(args={'transform': 'translate', 'moves': [{'transform': 'translate'}, {'transform': 'rotate'}]}))
        self.assertFalse(change(args={'transform': 'translate', 'with': [{'object': 'left1'}]}))

    def test_a_mirrored_part_is_not_the_same(self):
        steps = bays(0, 0)
        for i, side in ((3, 1), (7, -1)):
            frame = steps[i]['frames'][0]
            top = max(p[2] for p in frame['vertices'])
            frame['vertices'] = [[p[0] - 15 * (p[2] == top and p[0] * side > 0) * side, p[1], p[2]] for p in frame['vertices']]
        self.assertFalse(relating.same(steps, 3, 7))


class WhenTheTeacherPointsTests(unittest.TestCase):
    """The player's own decision, without Blender: how many beats about the supports come before each beam."""

    def setUp(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.env = {'S': {}, 'relating': relating}
        engine = type('Engine', (), {'decision_index': staticmethod(lambda lesson, i: sum(i >= start for start in lesson['chapters']))})
        self.env.update(engine=engine, _supports=lambda i: (relating.supports(self.env['S']['lesson']['steps'], i), ()))
        for name in ('_rests_again', '_keep_rest'):
            exec('def %s(' % name + source.split('def %s(' % name)[1].split('\n\n\n')[0], self.env)

    def play(self, steps, hidden=(), skipped=(), replay=None, chapters=()):
        """The number of beats before each beam; a replay comes right after the beam was put down."""
        S = self.env['S']
        S.clear()
        S['lesson'] = {'steps': steps, 'chapters': chapters}
        out = []

        def one(i):
            again = self.env['_rests_again'](i)
            shown = not again and i not in hidden
            if shown and i not in skipped:
                S['rest_told'] = i
            self.env['_keep_rest'](i, i not in skipped)
            return 2 * shown
        for i in range(3, len(steps), 4):
            out.append(one(i))
            if i == replay:
                S.update(rested=None, rest_told=None, replay_full=i)      # as _time_set and the button do
                out.append(one(i))
        return out

    def test_first_time_again_and_changed(self):
        self.assertEqual(self.play(bays(0, 0, 20)), [2, 0, 2])
        self.assertEqual(self.play(bays(0, 0, 0, 0)), [2, 0, 0, 0])

    def test_a_replay_shows_it(self):
        self.assertEqual(self.play(bays(0, 0, 20), replay=7), [2, 0, 2, 2])
        self.assertEqual(self.play(bays(0, 0, 0), replay=7), [2, 0, 2, 0])

    def test_what_was_not_seen_or_not_done_does_not_count(self):
        self.assertEqual(self.play(bays(0, 0), hidden=(3,)), [0, 2])
        self.assertEqual(self.play(bays(0, 0), skipped=(3,)), [2, 2])

    def test_another_chapter_begins_anew(self):
        self.assertEqual(self.play(bays(0, 0), chapters=(4,)), [2, 2])


if __name__ == '__main__':
    unittest.main()
