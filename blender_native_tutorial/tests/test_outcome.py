"""What a step leaves that one does not see is shown by the hand once it is done (runtime/outcome.py)."""
import unittest

from test_cutting import cut, lesson
from test_step_picture import box, load, step

load('runtime.performing')
outcome = load('runtime.outcome')


class OutcomeTests(unittest.TestCase):
    def test_a_cut_shows_its_edge_and_then_the_piece_that_hides_it(self):
        steps = lesson(cut(1, 'lower', 'pin'), cut(2, 'upper', 'pin'))
        self.assertEqual(outcome.kind(steps, 5, 'mod_set'), 'cut')
        self.assertEqual([(b['say'], b['at'], b['act']) for b in outcome.beats(steps, 5, 'cut', line=True)],
                         [('It is cut.', 'rim', 'trace'), ('Keep the piece: we use it again on the upper shell.', 'piece', 'circle')])
        self.assertEqual(outcome.beats(steps, 7, 'cut')[0]['at'], 'part')           # no edge to draw along
        self.assertEqual(outcome.kind(steps, 5, 'mode', last=False), '')            # the step has only begun

    def test_a_copy_on_top_is_told_before_it_is_moved(self):
        steps = lesson() + [step('c', 'copy', 'object.duplicate', box((5, 0, 0), (1, 1, 1)))]
        self.assertEqual(outcome.kind(steps, 4, 'copy_here', last=False), 'copy')
        self.assertEqual(outcome.words(outcome.beats(steps, 4, 'copy')), 'The copy is in the same place. The list of parts has both.')
        self.assertEqual(len(outcome.beats(steps, 4, 'copy', names=False)), 1)      # their list is closed
        self.assertEqual(outcome.kind(steps, 4, 'copy_here', ahead=True), '')       # it is in its own place already

    def test_what_is_plain_to_see_is_not_told(self):
        steps = lesson()
        self.assertEqual([outcome.kind(steps, i, 'use') for i in range(4)], [''] * 4)

    def test_sides_that_turned_and_a_tiny_square_to_start_from(self):
        flat = box((0, 0, 0), (1, 1, 1))
        steps = [step('a', 'p', 'object.primitive_add', flat), step('b', 'p', 'mesh.draw_outline', flat), step('c', 'p', 'mesh.normals_make_consistent', flat)]
        self.assertEqual([outcome.kind(steps, i, 'use') for i in range(3)], ['start', '', 'sides'])
        for found in ('start', 'sides'):
            self.assertTrue(outcome.words(outcome.beats(steps, 0, found)))


if __name__ == '__main__':
    unittest.main()
