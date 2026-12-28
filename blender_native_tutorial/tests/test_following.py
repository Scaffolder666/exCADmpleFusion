"""What the player says when the learner is behind: wrong selection, wrong part, wrong mode."""
import importlib.util
import unittest
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/following.py'
spec = importlib.util.spec_from_file_location('following', PATH)
following = importlib.util.module_from_spec(spec)
spec.loader.exec_module(following)


class FollowingTests(unittest.TestCase):
    def test_right_selection_needs_nothing(self):
        for changed in (False, True):
            self.assertIsNone(following.selection((4, 4, 0, 'faces'), changed))

    def test_lost_selection_is_asked_for_again_before_the_tool(self):
        found = following.selection((1, 4, 0, 'faces'), False)
        self.assertEqual((found['key'], found['title']), ('select', 'First select the 4 marked faces'))
        self.assertIn('You have 1 of 4', found['text'])
        self.assertEqual(following.selection((0, 1, 0, 'faces'), False)['text'], 'Click the marked face.')
        self.assertIn('Something else', following.selection((1, 1, 2, 'faces'), False)['text'])

    def test_tool_used_on_one_face_of_four_goes_back(self):
        found = following.selection((1, 4, 0, 'faces'), True)
        self.assertEqual(found['key'], 'undo')
        self.assertEqual(found['text'], 'Only 1 of the 4 marked faces was selected, so the tool made another shape. '
                                        'Press Ctrl+Z until the shape is back, then select the 4 marked faces.')
        self.assertIn('The marked edge was not selected', following.selection((0, 1, 3, 'edges'), True)['text'].replace('More than the marked edge was selected', ''))

    def test_part_to_click_and_part_changed_by_mistake(self):
        self.assertIsNone(following.part('base', (), True))
        self.assertEqual(following.part('base')['title'], 'First click the base')
        hidden = following.part('crank pin', listed='Cylinder.004')
        self.assertEqual(hidden['title'], 'First click Cylinder.004')        # nothing of it to click in the picture
        self.assertIn('In the list at the top right, scroll to the name Cylinder.004 and click it.', hidden['text'])
        found = following.part('mount holes', ['base'], True)
        self.assertEqual(found['key'], 'undo')
        self.assertIn('That changed the base, not only the mount holes.', found['text'])
        self.assertIn('2 other parts', following.part('lid', ['a', 'b'])['text'])

    def test_another_handle_than_the_one_asked_for(self):
        way = following.other_way
        self.assertTrue(way(0, (0, 0, 0), (0, 4, 0), (-10, 0, 0), (1, 1, 1)))        # Y pulled, X asked for
        self.assertFalse(way(0, (0, 0, 0), (-9, 0, 0), (-10, 5, 0), (1, 1, 1)))
        self.assertFalse(way(0, (0, 0, 0), (0, 5, 0), (-10, 5, 0), (1, 1, 1)))       # a later pull done first
        self.assertFalse(way(0, (0, 0, 0), (-9, 2, 0), (-10, 5, 0), (1, 1, 1)))      # both at once
        self.assertEqual(following.handle('turned', 'Rotate tool  ▸  turn the red ring, holding Ctrl')['text'],
                         'That turned it another way. Press Ctrl+Z, then turn the red ring, holding Ctrl.')

    def test_mode(self):
        self.assertEqual(following.mode('Edit Mode')['title'], 'First go back to Edit Mode')

    def test_several_things_are_them(self):
        self.assertIn('click them in the picture. They get', following.part('foot screws')['text'])
        self.assertIn('click it in the picture. It gets', following.part('boss')['text'])

    def test_no_function_is_defined_twice(self):
        # The later one silently replaces the first (2026-12-25 and 26: _placed, _near).
        import ast
        for path in (Path(__file__).resolve().parents[1] / 'src').rglob('*.py'):
            names = [n.name for n in ast.parse(path.read_text(encoding='utf8')).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
            self.assertEqual(sorted(set(names)), sorted(names), path)

    def test_a_short_or_long_pull_is_told_apart(self):
        plus, circle, bevel = 'mesh.extrude_region_move', 'mesh.inset', 'mesh.bevel'
        self.assertEqual([following.near(x) for x in (.7, .85, 1.2, 2.1)], [False, True, True, False])
        self.assertEqual([following.near(x, plus, True) for x in (.2, .6, 1.5)], [False, True, True])     # a few pixels off
        self.assertEqual([following.near(x, bevel) for x in (.3, .6, 1.9, 2.5)], [False, True, True, False])
        self.assertEqual(following.pulled(.55, plus)['key'], 'more')
        self.assertIn('yellow plus', following.pulled(.55, plus)['text'])
        self.assertIn('yellow circle', following.pulled(.7, circle)['text'])
        self.assertIn('Ctrl+Z', following.pulled(1.3, plus)['text'])
        self.assertIn('too thin', following.pulled(.3, bevel)['text'])      # a second bevel would not make the first wider


    def test_an_earlier_modifier_of_the_same_kind_is_not_the_new_one(self):
        # Radial engine: the base gets three Booleans in a row; the second was ticked as soon as the first was there.
        add = lambda name: {'operator': 'object.modifier_add', 'object': 'p1', 'args': {'type': 'BOOLEAN', 'name': name}}
        steps = [add('MountHoles'), add('FootScrews'), {'operator': 'object.modifier_apply', 'object': 'p1', 'args': {'name': 'MountHoles'}}, add('BearingScrews')]
        self.assertFalse(following.modifier_added(steps, 1, 1, 1))
        self.assertTrue(following.modifier_added(steps, 1, 2, 1))
        self.assertTrue(following.modifier_added(steps, 1, 1, 0))      # the first one was skipped
        self.assertFalse(following.modifier_added(steps, 0, 0, 0))
        self.assertFalse(following.modifier_added(steps, 3, 1, 1))     # one of the two was applied
        self.assertTrue(following.modifier_added(steps, 3, 2, 1))


    def test_a_pull_that_is_only_too_short_is_no_mistake(self):
        self.assertTrue(following.unfinished(following.not_there('obj_resize', 'Drag the red handle', False)))
        self.assertFalse(following.unfinished(following.not_there('obj_resize', 'Drag the red handle', True)))
        self.assertFalse(following.unfinished(None))

    def test_a_face_on_a_disc_turned_by_eye_is_still_that_face(self):
        import math
        spec = importlib.util.spec_from_file_location('selection_logic', Path(__file__).parents[1] / 'src/native_tutorial/tutorial/modules/target_selection/logic.py')
        logic = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(logic)
        n = 32
        ring = [[(19 * math.cos(2 * math.pi * i / n), y, 19 * math.sin(2 * math.pi * i / n)) for i in range(n)] for y in (0., 4.8)]
        vs = ring[0] + ring[1]
        faces = [list(range(n)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        t = logic.selection_target({'frames': [{'vertices': vs, 'faces': faces, 'selected_faces': [0]}, {'vertices': vs, 'faces': faces}], 'operator': 'mesh.inset'})
        a = math.radians(5)
        tilted = [(x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)) for x, y, z in vs]
        lo, hi = ([f(v[k] for v in tilted) for k in range(3)] for f in (min, max))

        def seen(picked, own=None):
            mids = [tuple(sum(tilted[i][k] for i in faces[p]) / len(faces[p]) for k in range(3)) for p in picked]
            mapped, span = logic.fit(mids, lo, hi, *t['bounds'])
            self.assertEqual(logic.selection_progress(t['mids'], mapped, .02 * span)[0], 0)      # what went wrong at step 600
            return logic.selection_progress(t['mids'], logic.snap(t['every'], own or t['every'], mapped, .12 * span), .02 * span)
        self.assertEqual(seen([0]), (1, 1, 0))
        self.assertEqual(seen([1]), (0, 1, 1))      # the back is still the wrong face
        self.assertEqual(seen([5]), (0, 1, 1))
        # a cylinder with another number of sides (Radial engine steps 385 and 600): the nearest face they have is meant
        mine = [tuple(sum(tilted[i][k] for i in f) / len(f) for k in range(3)) for f in faces]
        mine = logic.fit(mine, lo, hi, *t['bounds'])[0] + [(99., 99., 99.)]
        self.assertEqual(seen([0], mine), (1, 1, 0))
        self.assertEqual(seen([1], mine), (0, 1, 1))
        self.assertEqual(seen([5], mine), (0, 1, 1))

    def test_the_last_card_says_what_was_built(self):
        self.assertEqual(following.finished('Radial engine', True, True), ('You built it: Radial engine',
            'Hold the mouse wheel and drag to look at it from every side. To keep it, press Ctrl+S.'))
        title, line = following.finished('Radial engine', False, False)      # steps were skipped: no false praise
        self.assertEqual(title, 'The whole model: Radial engine')
        self.assertNotIn('Ctrl+S', line)

    def test_nothing_points_while_the_learner_works(self):
        work = following.working
        self.assertFalse(work(10., 9., 11.))            # just asked: one place to look
        self.assertFalse(work(10., 10.1, 11.))          # the end of the click before
        self.assertTrue(work(10., 11., 12.))
        self.assertFalse(work(10., 11., 18.))           # a long pause: shown again
        self.assertTrue(work(10., 11., 40., True))      # still in the middle of a drag

    def test_the_marked_face_follows_a_part_put_near_its_place(self):
        want = {'lo': [10, 0, 0], 'hi': [14, 4, 2]}
        self.assertEqual(following.shift(([11.5, 0, 0], [15.5, 4, 2]), want, 2.), [1.5, 0, 0])   # Radial engine step 117
        self.assertIsNone(following.shift(([20, 0, 0], [24, 4, 2]), want, 2.))      # somewhere else
        self.assertIsNone(following.shift(([10, 0, 0], [14, 4, 9]), want, 2.))      # another shape

    def test_a_whole_part_goes_on_from_where_it_is(self):
        far = following.not_there('obj_rotate', 'Rotate tool  ▸  turn the green ring, holding Ctrl', True)
        self.assertEqual(far['key'], 'more')                 # no Ctrl+Z needed
        self.assertEqual(far['text'], 'It turned too far. Turn the green ring back a little, until it fits the coloured shape.')
        self.assertEqual(following.not_there('obj_translate', 'Move tool  ▸  drag the red arrow', False)['text'],
                         'Drag the red arrow a little more, until it is at the coloured shape.')
        self.assertEqual(following.not_there('obj_resize', 'Scale tool  ▸  drag the green handle', True)['text'],
                         'It is too big. Drag the green box a little toward the middle, until it fits the coloured shape.')
        self.assertIn('Press S, then X, and move the mouse nearer to it', following.not_there('obj_resize', 'press S, X', True, 'X')['text'])

    def test_one_word_says_where_the_learner_stands(self):
        v = following.verdict
        self.assertEqual([v('show', False, None), v('you', False, None), v('you', True, None)], ['watch', 'yours', 'right'])
        self.assertEqual(v('you', False, following.drawn('small')), 'wrong')
        self.assertEqual(v('you', False, following.pulled(.5, 'mesh.extrude_region_move')), 'wrong')
        self.assertEqual(v('you', False, following.selection((0, 1, 0, 'faces'), False)), 'yours')      # nothing done yet
        self.assertEqual(v('you', False, following.selection((0, 1, 2, 'faces'), False)), 'wrong')      # another one picked

    def test_a_shape_drawn_across_the_visible_circle_points_to_the_box(self):
        self.assertIn('corner to corner of the yellow box', following.drawn('small')['text'])

if __name__ == '__main__':
    unittest.main()
