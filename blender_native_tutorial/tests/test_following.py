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


if __name__ == '__main__':
    unittest.main()
