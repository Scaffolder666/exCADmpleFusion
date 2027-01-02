"""The teacher's hand moves and speaks as a person does (runtime/performing.py)."""
import math
import unittest

from test_step_picture import load

performing, adapt, plain_steps = load('runtime.performing'), load('runtime.adapt'), load('runtime.plain_steps')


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


def test_numbers_to_type_are_underlined_and_a_tick_is_clicked():
    acts = performing.fields([('Center X', '17 mm'), ('Y', '0'), ('Z', '2'), ('Angle', '360'), ('Use Duplicates', 'on')])
    assert [(a['act'], a['at'][2]) for a in acts] == [('underline', 3), ('underline', 1), ('click', 1)]


def test_what_cuts_is_joined_to_what_is_cut_by_a_line():
    acts = performing.add('', 'box', 'Generate', 'Boolean', True, False)
    assert (acts[0]['say'], acts[0]['act']) == ('This box cuts this part.', 'link')
    assert performing.join(2)['act'] == 'link'


def test_lines_are_drawn_one_after_the_other_and_not_joined():
    lines = [[(0, 0), (10, 0)], [(0, -20), (10, -20)]]
    assert performing.strokes(lines, 0.)[1] == (0, 0)
    drawn, hand = performing.strokes(lines, .5)         # on the way from the first to the second
    assert len(drawn) == 1 and drawn[0][-1] == (10, 0) and -20 < hand[1] < 0
    drawn, hand = performing.strokes(lines, 1.)
    assert [d[-1] for d in drawn] == [(10, 0), (10, -20)] and hand == (10, -20)


def test_a_mark_stays_and_then_fades():
    assert performing.left(0) == performing.left(performing.STAYS) == 1
    assert 0 < performing.left(performing.STAYS + performing.FADES / 2) < 1
    assert performing.left(9) == 0


def test_a_line_to_a_part_ends_where_the_piece_does_not_cover_it():
    part = [(0, 0), (100, 0), (100, 40), (0, 40)]
    assert performing.beside([(200, 0), (220, 0), (220, 40), (200, 40)], part) == (50, 20)
    x, y = performing.beside([(20, -10), (70, -10), (70, 50), (20, 50)], part)        # over the middle
    assert 0 < x < 20 or 70 < x < 100
    assert performing.beside([(-10, -10), (110, -10), (110, 50), (-10, 50)], part) is None
    slanted = [(0, 0), (90, 80), (100, 80), (10, 0)]              # its box covers everything, it does not
    x, y = performing.beside(slanted, [(0, 0), (100, 0), (100, 80), (0, 80)])
    assert (x < 20 and y > 60) or (x > 80 and y < 20)


def test_what_the_learner_did_before_is_named_and_not_clicked_through():
    assert [a['say'] for a in performing.mode('Edit Mode', True)] == ['Go to Edit Mode.']
    assert [a['say'] for a in performing.menu(['Mesh', 'Normals', 'Recalculate Outside'], 'Mesh', True)] == ['Mesh, then Normals, then Recalculate Outside.']
    acts = performing.add('', 'box', 'Generate', 'Array', False, False, True)
    assert [a['say'] for a in acts] == ['This box cuts this part.', 'Open the wrench, and add an Array.']      # what is cut is new each time
    assert [a['act'] for a in performing.choose('Cube.001', None, True, True)] == ['trace', 'circle']


def test_a_mistake_brings_the_demonstration_back():
    known = {}
    for _ in range(adapt.KNOWN_AFTER):
        known = adapt.practised(known, ['add BOOLEAN', ''], 'pass', 5., False)
    assert known == {'add BOOLEAN': adapt.KNOWN_AFTER}
    assert adapt.practised(known, ['add BOOLEAN'], 'skip', 1., False) == known
    for trouble in (('pass', 5., True), ('pass', 99., False)):
        assert adapt.practised(known, ['add BOOLEAN'], *trouble) == {'add BOOLEAN': 0}


def test_once_done_right_is_enough():
    assert adapt.KNOWN_AFTER == 1
    assert adapt.practised({}, ['draw cube'], 'pass', 5., False)['draw cube'] >= adapt.KNOWN_AFTER
    assert adapt.STUCK > performing.CALL        # left in peace longer than where the action is new


def test_a_title_says_the_task():
    task = plain_steps.task
    assert task('Rotate the Servo motors output shaft -43.17° around Z (R)') == 'Turn the Servo motors output shaft'
    assert task('Add a Plane (Shift+A) for the horn arm') == 'Add a Plane for the horn arm'
    assert task('Copy it all the way round (Mesh ▸ Spin)') == 'Copy it all the way round'
    assert task('Bevel (Ctrl+B)') == 'Round the edges'
    assert task('Hollow the lower body') == 'Hollow the lower body'
    assert task('Set the Row modifier') == 'Set the Row modifier'


def test_what_is_scrolled_away_is_scrolled_to():
    acts = performing.scrolled(performing.choose('Cylinder.003', None, True), 'down', 'Then choose Cylinder.003 in the last Object box.')
    assert [a['act'] for a in acts] == ['trace', 'scroll', 'rest'] and acts[1]['at'] == ('list', 'down')
