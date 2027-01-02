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
    def test_a_direction_stays_ticked_while_the_next_one_is_not_right_yet(self):
        # Radial engine step 107: X was right, Y a little short, and the red arrow was asked for again
        start = {'lo': [-1, -1, -1], 'hi': [1, 1, 1]}
        x_done = {'lo': [15.7, -1, -1], 'hi': [17.7, 1, 1]}
        now = {'lo': [15, 30.9, -1], 'hi': [17, 32.9, 1]}
        self.assertFalse(OPS['box_fits'](now['lo'], now['hi'], x_done, start, 30.))
        self.assertTrue(OPS['box_fits'](now['lo'], now['hi'], x_done, start, 30., 0))
        self.assertFalse(OPS['box_fits']([4, 0, 0], [6, 2, 2], x_done, start, 30., 0))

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
                'do': 'Stretch the block.', 'args': {'transform': 'resize', 'value': [1.5, 1, 1], 'orient_axis': 'Z'}}
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], 'Scale tool  ▸  drag the red handle')
        step['args']['value'] = [25, 1, 1]                 # too much for the handle
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], 'Point next to the part  ▸  press S, X  ▸  pull away, click')
        step['args'] = {'transform': 'translate', 'value': [0, 0, 4], 'orient_axis': 'Z'}
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], 'Move tool  ▸  drag the blue arrow')
        step['args']['orient'] = 'LOCAL'
        self.assertEqual(OPS['object_actions'](step)[0]['hand'], '')

    def test_a_task_step_is_spoken_without_numbers(self):
        for args in ({'transform': 'resize', 'value': [1.587, 1, 1], 'orient_axis': 'Z'},
                     {'transform': 'resize', 'value': [1, 36.513, 1], 'orient_axis': 'Z'},
                     {'transform': 'translate', 'value': [0, 23.812, 0], 'orient_axis': 'Z'},
                     {'transform': 'translate', 'value': [3.5, 23.812, 0], 'orient_axis': 'Z'}):
            step = {'object': 'p1', 'operator': 'object.transform', 'placements': [dict(PLATE, id='p1')],
                    'do': 'Move it into the coloured shape.', 'args': args}
            for line in OPS['hand_lines'](step, OPS['object_actions'](step)[0]):
                self.assertNotRegex(line, r'\d|type|Enter')

    def test_each_pull_of_a_merged_step_names_its_own_axis(self):
        one = lambda v: {'transform': 'resize', 'value': v, 'orient_axis': 'Z'}
        step = {'object': 'p1', 'operator': 'object.transform', 'placements': [dict(PLATE, id='p1')],
                'do': 'Stretch the block.', 'stages': [dict(PLATE, id='p1')]*3,
                'args': dict(one([25.4, 1.5, 4.763]), moves=[one([25.4, 1, 1]), one([1, 1.5, 1]), one([1, 1, 4.763])])}
        lines = [OPS['hand_lines'](step, sub)[1] for sub in OPS['object_actions'](step)]
        self.assertIn('press S and then X', lines[0])
        self.assertIn('drag the green handle', lines[1])
        self.assertIn('press S and then Z', lines[2])


SOURCE = (Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text(encoding='utf8')


class StartOfAStepTests(unittest.TestCase):
    """An action done right is ticked, also after the shape was put right or the step is watched again."""
    def test_start_is_taken_again_when_the_shape_was_replaced(self):
        body = SOURCE.split('def _refresh_op_ref')[1].split('\ndef ')[0]
        self.assertIn("now['count']<ref['count'] or", body)
        self.assertIn(".startswith('transform.'):refs[index]=now", body)

    def test_watching_again_keeps_where_the_step_began(self):
        self.assertIn("S['replay_ref']=refs", SOURCE)
        self.assertIn("ref.get('kept') and", SOURCE)

    def test_a_part_picked_from_a_list_is_said_in_words(self):
        # Blender's list has the learner's own names ("Cylinder.004"): "MountHoles" is not in it.
        step = {'operator': 'object.modifier_set', 'mode': 'OBJECT', 'do': 'Pick the mount holes.', 'args': {'settings': {'operation': 'UNION', 'object': {'part': 'p2'}}}}
        sub = {'key': 'mod_set', 'fields': [('Operation', 'Union'), ('Object', 'MountHoles')]}
        self.assertEqual(OPS['hand_lines'](step, sub)[1], 'In the modifier panel, set Operation to Union, then click the Object box and pick the mount holes from the list')


class OtherPartTests(unittest.TestCase):
    """Radial engine, flywheel: the cover sits exactly as high as the flywheel has to go, and a few pixels beside it on the screen."""
    def test_another_part_at_the_same_height_does_not_tick_the_move(self):
        import types
        part = types.SimpleNamespace(name='cover', type='MESH', mode='OBJECT')
        win = types.SimpleNamespace(view_layer=types.SimpleNamespace(objects=types.SimpleNamespace(active=part)))
        state = {'turn': {'others': {'cover': None}}}
        env = {'S': state, '_learner_window': lambda: (win, None, None), '_scene_parts': lambda: [(part, 8, 0, 1)], '_placed': lambda *a: False,
               '_model_span': lambda: 100., '_tilted_there': lambda *a: True, 'op_actions': types.SimpleNamespace(box_fits=lambda *a: False)}
        for name in ('_own_places', '_part_at_goal', '_object_check'):
            exec('def %s(' % name + SOURCE.split('def %s(' % name)[1].split('\ndef ')[0], env)
        spec = {'type': 'obj_at', 'place': {}, 'axis': 2}
        self.assertFalse(env['_object_check'](spec))
        state['turn'] = {'others': {'base': None}}       # their own part, also one they made again
        self.assertTrue(env['_object_check'](spec))

    def test_a_join_is_not_done_while_the_pieces_are_separate(self):
        # Spider robot, servo: joined, it is about as large as its biggest piece.
        servo, block, bar = dict(PLATE, id='p1'), dict(box((1, 0, 0), (48, 73, 9.5)), id='p3'), dict(box((20, 9, 0), (1, 1, 28)), id='p4')
        steps = [{'placements': [dict(START, id='p1'), block, bar]}, {'args': {'parts': ['p3', 'p4']}, 'placements': [servo]}]
        part = lambda b: (None, 8, b['lo'], b['hi'])
        exact = lambda it, want: (it[2], it[3]) == (want['lo'], want['hi'])
        env = {'S': {'lesson': {'steps': steps}}, '_exact_place': exact, '_same_place': lambda it, want, start=None: fits({'lo': it[2], 'hi': it[3]}, want)}
        for name in ('_match_places', '_apart'):
            exec('def ' + name + SOURCE.split('def ' + name)[1].split('\ndef ')[0], env)
        env['_scene_parts'] = lambda: [part(START), part(block), part(bar)]
        self.assertEqual(env['_apart'](1), [block, bar])
        env['_scene_parts'] = lambda: [part(servo)]
        self.assertEqual(env['_apart'](1), [])

    def test_the_hand_points_where_blender_takes_this_part(self):
        body = SOURCE.split('def _part_spot')[1].split('\ndef ')[0]
        self.assertIn('if clear(q,far)', body)


if __name__ == '__main__':
    unittest.main()
