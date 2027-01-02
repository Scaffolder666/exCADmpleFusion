"""Hold to compare: which part is shown, what it is called, and when it goes (runtime/comparing.py)."""
import unittest

from test_step_picture import box, load, step

load('runtime.learner_lock')
comparing = load('runtime.comparing')
SMALL = box((0, 0, 0), (1, 1, 1))


def steps():
    return [step('a1', 'a', 'object.primitive_add', SMALL), step('a2', 'a', 'object.transform', SMALL),
            step('t1', 'tool', 'object.primitive_draw', SMALL),
            step('a3', 'a', 'object.modifier_set', SMALL, name='cut', settings={'object': {'part': 'tool'}}),
            step('b1', 'b', 'object.primitive_add', SMALL), step('a4', 'a', 'object.join', SMALL, parts=['b'])]


def state(**more):
    turn = {'first': 1, 'phase': 'you'}
    return {'hud_open': True, 'lesson': {'project': {'name': 'x'}, 'steps': steps()}, 'turn': turn, 'playing': True, 'elapsed': 12., **more}


def holding():
    s = state()
    s['compare'] = comparing.begin(s)
    return s


class WhichPartTests(unittest.TestCase):
    def test_the_part_as_its_last_step_leaves_it(self):
        self.assertEqual(comparing.finished(steps(), 0), 5)

    def test_a_piece_that_cuts_or_is_joined_is_the_part_it_went_into(self):
        self.assertEqual(comparing.finished(steps(), 2), 5)
        self.assertEqual(comparing.finished(steps(), 4), 5)

    def test_parts_used_in_a_circle_end_without_an_answer(self):
        ring = [step('a', 'a', 'object.join', SMALL, parts=['b']), step('b', 'b', 'object.join', SMALL, parts=['a'])]
        self.assertIsNone(comparing.finished(ring, 0))

    def test_no_shape_no_answer(self):
        bare = [dict(s, frames=[]) for s in steps()]
        self.assertIsNone(comparing.finished(bare, 0))
        s = state()
        s['lesson']['steps'] = bare
        self.assertFalse(comparing.possible(s))

    def test_only_a_recording_is_called_the_original(self):
        self.assertEqual(comparing.title({'modular': 'recorded'}), 'Original')
        for other in ({'modular': 'as made'}, {'modular': True}, {}):
            self.assertEqual(comparing.title(other), 'Reconstruction')


class HeldTests(unittest.TestCase):
    def test_only_on_the_learners_turn_in_a_lesson_of_parts(self):
        self.assertTrue(comparing.possible(state()))
        for other in ({'turn': None}, {'turn': {'first': 1, 'phase': 'show'}}, {'turn': {'first': -1, 'phase': 'you'}}, {'turn': {'first': 1, 'phase': 'result'}},
                      {'hud_open': False}, {'overview_active': True}, {'lesson': None}, {'lesson': {'steps': steps()}}):
            self.assertFalse(comparing.possible(state(**other)), other)

    def test_it_ends_by_itself(self):
        self.assertTrue(comparing.held(holding()))
        self.assertFalse(comparing.held(state()))
        for name, change in (('next turn', {'turn': {'first': 1, 'phase': 'you'}}), ('pause', {'playing': False}), ('jump', {'elapsed': 40.}),
                             ('another lesson', {'lesson': state()['lesson']}), ('closed', {'hud_open': False}), ('replay', {'turn': None})):
            self.assertFalse(comparing.held({**holding(), **change}), name)

    def test_letting_go_leaving_and_another_window_end_it(self):
        self.assertTrue(comparing.goes_on('MOUSEMOVE', 'NOTHING', True))
        self.assertTrue(comparing.goes_on('TIMER', 'NOTHING', True))
        self.assertFalse(comparing.goes_on('LEFTMOUSE', 'RELEASE', True))
        self.assertFalse(comparing.goes_on('MOUSEMOVE', 'NOTHING', False))
        self.assertFalse(comparing.goes_on('WINDOW_DEACTIVATE', 'NOTHING', True))

    def test_keys_are_kept_back_but_the_view_turns(self):
        for key in ('G', 'X', 'DEL', 'TAB', 'RIGHTMOUSE'):
            self.assertTrue(comparing.keeps_back(key, 'PRESS'), key)
        for look in ('MIDDLEMOUSE', 'WHEELUPMOUSE', 'TRACKPADPAN', 'TIMER', 'MOUSEMOVE'):
            self.assertFalse(comparing.keeps_back(look, 'PRESS'), look)


if __name__ == '__main__':
    unittest.main()
