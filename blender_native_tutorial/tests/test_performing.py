"""The teacher's hand moves and speaks as a person does (runtime/performing.py)."""
import math
import unittest

from test_step_picture import load

performing = load('runtime.performing')


class HandTests(unittest.TestCase):
    def test_a_long_way_takes_longer_but_not_as_much_longer(self):
        near, far = performing.seconds(100), performing.seconds(1000)
        self.assertLess(near, far)
        self.assertLess(far, 10 * near)
        self.assertEqual(performing.seconds(0), 0.)

    def test_it_starts_and_stops_gently_and_does_not_go_straight(self):
        at = [performing.along((0, 0), (100, 0), i / 20) for i in range(21)]
        self.assertEqual(at[0], (0, 0))
        self.assertAlmostEqual(math.dist(at[-1], (100, 0)), 0., places=6)
        steps = [math.dist(a, b) for a, b in zip(at, at[1:])]
        self.assertLess(steps[0], steps[10])
        self.assertLess(steps[-1], steps[10])
        self.assertGreater(max(abs(y) for _, y in at), 3)

    def test_sent_elsewhere_on_its_way_it_does_not_jump(self):
        hand = performing.Hand()
        hand.put((0, 0))
        hand.aim((400, 0), 10.)
        half = hand.at(10.3)
        hand.aim((0, 300), 10.3)
        self.assertLess(math.dist(hand.at(10.3), half), 1e-6)
        self.assertFalse(hand.there(10.3))
        self.assertTrue(hand.there(12.))


class BeatTests(unittest.TestCase):
    def test_each_sentence_has_one_gesture_and_the_reason_is_said_once(self):
        first = performing.add('Boolean cuts.', 'box', 'Generate', 'Boolean', False, True)
        again = performing.add('Boolean cuts.', 'box', 'Generate', 'Boolean', True, False)
        self.assertEqual([b['at'] for b in first], ['part', 'piece', 'tab', 'add', 'group', 'item'])
        self.assertEqual([b['at'] for b in again], ['piece', 'add', 'group', 'item'])

    def test_the_line_of_the_cut_is_followed_before_the_piece_is_chosen(self):
        self.assertEqual([b['at'] for b in performing.choose('Cube', cuts=True)], ['rim', 'row', 'name'])
        self.assertEqual([b['at'] for b in performing.choose('Cube', 'UNION')], ['operation', 'row', 'name'])

    def test_the_wanted_name_is_in_the_part_of_the_list_that_is_drawn(self):
        names = [str(i) for i in range(30)]
        for wanted in ('0', '15', '29'):
            self.assertIn(wanted, performing.window(names, wanted))


class CutLineTests(unittest.TestCase):
    # a square with a square hole: old surface around, one new wall below each side of the hole
    corners = [(0, 0, 0), (3, 0, 0), (3, 3, 0), (0, 3, 0), (1, 1, 0), (2, 1, 0), (2, 2, 0), (1, 2, 0), (1, 1, -1), (2, 1, -1), (2, 2, -1), (1, 2, -1)]

    def cut(self):
        old = [t for i in range(4) for j in [(i + 1) % 4] for t in ((i, j, 4 + j), (i, 4 + j, 4 + i))]
        new = [t for i in range(4) for j in [(i + 1) % 4] for t in ((4 + i, 4 + j, 8 + j), (4 + i, 8 + j, 8 + i))]
        return old + new, [False] * len(old) + [True] * len(new)

    def test_it_is_the_edge_where_new_surface_meets_old(self):
        lines = performing.rims(*self.cut(), key=self.corners.__getitem__)
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0][0], lines[0][-1])
        self.assertEqual(set(lines[0]), {4, 5, 6, 7})
        self.assertTrue(all(math.dist(self.corners[a], self.corners[b]) == 1 for a, b in zip(lines[0], lines[0][1:])))

    def test_a_part_that_was_not_cut_has_none(self):
        triangles, _ = self.cut()
        self.assertEqual(performing.rims(triangles, [False] * len(triangles), self.corners.__getitem__), [])

    def test_the_line_grows_from_its_start_to_its_end(self):
        line = [(0, 0), (10, 0), (10, 10)]
        self.assertEqual(performing.way(line, 0.)[-1], (0, 0))
        self.assertAlmostEqual(math.dist(performing.way(line, .5)[-1], (10, 0)), 0.)
        self.assertAlmostEqual(math.dist(performing.way(line, 1.)[-1], (10, 10)), 0.)


def test_a_menu_is_opened_one_list_after_the_other():
    acts = performing.menu(['Mesh', 'Merge', 'At Center'], 'Mesh')
    assert [a['say'] for a in acts] == ['Open the Mesh menu.', 'Merge.', 'Then At Center.']
    assert [a['opens'] for a in acts] == [1, 2, '']
    assert performing.menu(['Mesh', 'No such entry'], 'Mesh') is None      # explained in words, not pointed at a wrong place


def test_a_part_is_pulled_with_its_tool_and_the_tool_is_taken_once():
    hand = 'Rotate tool  ▸  turn the green ring, holding Ctrl'
    assert [a['say'] for a in performing.pull(hand, 'builtin.rotate', False)] == ['Take the Rotate tool.', 'Hold Ctrl, and turn the green ring.']
    assert [a['act'] for a in performing.pull(hand, 'builtin.rotate', True)] == ['drag']


def test_the_three_numbers_of_one_thing_are_one_sentence():
    acts = performing.fields([('Center X', '17 mm'), ('Y', '0'), ('Z', '2'), ('Axis X', '0'), ('Y', '0'), ('Z', '1'), ('Use Duplicates', 'on')])
    assert [a['say'] for a in acts] == ['Type the three Center numbers.', 'Then the three Axis numbers.', 'Turn Use Duplicates on.']
    assert [a['at'][1] for a in acts] == [0, 3, 6]


def test_a_drawn_shape_is_one_pull_in_two_parts():
    acts = [a for a in performing.draw('cylinder', 'tool', True) if a['sweep']]
    assert acts[0]['sweep'][0] == 0 and acts[0]['sweep'][1] == acts[1]['sweep'][0] and acts[1]['sweep'][1] == 1


def test_the_reason_is_not_what_the_hand_says_itself():
    assert performing.reason('Every face has an outside. I open the Mesh menu.') == 'Every face has an outside.'
    assert performing.reason('I drag the blue arrow. It moves.') == ''


def test_several_parts_end_with_the_one_that_stays():
    assert performing.gather(4)[-1] == performing.beat('Shift-click this part last.', ('piece', 4))
    assert [a['say'] for a in performing.gather(0)] == ['Click this part.']
