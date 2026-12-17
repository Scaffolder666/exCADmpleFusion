"""Unit display (user request 2026-12-17): typed Blender-unit numbers carry
their mm, and the spoken text says why Blender shows them with an "m"."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from native_tutorial.tutorial.modules.modeling_action import actions as A


def copy_step():
    places = [{'id': 'a', 'part': 'p'}, {'id': 'b', 'part': 'p'}]
    return {'operator': 'object.duplicate_linked', 'mode': 'OBJECT', 'object': 'b', 'placements': places,
            'args': {'source': 'a', 'location': [0, 0, .4], 'rotation': [0, 0, 0]}}


class UnitDisplayTests(unittest.TestCase):
    def test_copy_location_shows_mm(self):
        move = [s for s in A.sub_actions(copy_step(), 20) if s['key'] == 'move_copy'][0]
        self.assertIn('Location 0, 0, 0.4 (= 0, 0, 8 mm)', move['label'])
        self.assertIn('(= 0, 0, 8 mm)', move['you'])
        self.assertIn('1 Blender unit is 20 mm', move['say'])
        self.assertEqual(move['fields'], [('Location', '0, 0, 0.4')])     # Blender's own field is unchanged

    def test_no_scale_no_mm(self):
        move = [s for s in A.sub_actions(copy_step(), None) if s['key'] == 'move_copy'][0]
        self.assertNotIn('mm', move['label'] + move['say'])

    def test_split_location_and_non_lengths(self):
        self.assertEqual(A._fields_text([('Location X', '1'), ('Y', '0'), ('Z', '0.4')], 20),
                         'Location X 1  ·  Y 0  ·  Z 0.4 (= 20, 0, 8 mm)')
        self.assertNotIn('mm', A._fields_text([('Axis X', '0'), ('Y', '0'), ('Z', '1'), ('Angle', '90°')], 20))


if __name__ == '__main__':
    unittest.main()
