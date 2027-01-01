"""Scene in mm (user decision 2026-12-17, "改毫米"): while a lesson with a mm
scale plays, Blender shows mm, so typed numbers on the cards are mm; the
learner's own unit settings come back when the lesson closes."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from native_tutorial.tutorial.modules.modeling_action import actions as A
from native_tutorial.tutorial.runtime import scene_units as U


def copy_step():
    places = [{'id': 'a', 'part': 'p'}, {'id': 'b', 'part': 'p'}]
    return {'operator': 'object.duplicate_linked', 'mode': 'OBJECT', 'object': 'b', 'placements': places,
            'args': {'source': 'a', 'location': [0, 0, .4], 'rotation': [0, 0, 0]}}


class TypedNumbersTests(unittest.TestCase):
    def test_copy_location_typed_in_mm(self):
        move = [s for s in A.sub_actions(copy_step(), 20) if s['key'] == 'move_copy'][0]
        self.assertIn('Location 0, 0, 8 mm', move['label'])
        self.assertIn('0, 0, 8 mm', move['you'])
        self.assertEqual(move['fields'], [('Location', '0, 0, 8 mm')])      # as Blender's own field shows it

    def test_no_scale_blender_units(self):
        move = [s for s in A.sub_actions(copy_step(), None) if s['key'] == 'move_copy'][0]
        self.assertEqual(move['fields'], [('Location', '0, 0, 0.4')])

    def test_primitive_size_in_mm(self):
        fields, _ = A._size_fields('mesh.primitive_cylinder_add', {'radius': .25, 'depth': 1}, 20)
        self.assertEqual(fields, [('Radius', '5 mm'), ('Depth', '20 mm')])


class SceneUnitsTests(unittest.TestCase):
    LEARNER = ('METRIC', 1.0, 'METERS')

    def test_target(self):
        self.assertEqual(U.target(20), ('METRIC', .02, 'MILLIMETERS'))
        self.assertIsNone(U.target(None))

    def test_open_sets_mm_and_close_restores(self):
        want = U.target(20)
        write, saved = U.plan(self.LEARNER, want, None)
        self.assertEqual(write, want)
        write, saved = U.plan(want, want, saved)          # next tick: nothing to do
        self.assertIsNone(write)
        write, saved = U.plan(want, None, saved)          # lesson closed
        self.assertEqual(write, self.LEARNER)
        self.assertIsNone(saved)

    def test_learner_change_is_kept(self):
        want = U.target(20)
        _, saved = U.plan(self.LEARNER, want, None)
        mine = ('IMPERIAL', 1.0, 'INCHES')
        write, saved = U.plan(mine, want, saved)          # learner changed units during the lesson
        self.assertIsNone(write)
        write, saved = U.plan(mine, None, saved)          # closing does not undo their choice
        self.assertIsNone(write)

    def test_no_scale_never_writes(self):
        self.assertEqual(U.plan(self.LEARNER, None, None), (None, None))

    def test_undo_past_the_start_brings_mm_back(self):
        want = U.target(1.)
        _, saved = U.plan(self.LEARNER, want, None)
        self.assertEqual(U.plan(self.LEARNER, want, saved, undone=True), (want, saved))
        self.assertEqual(U.plan(self.LEARNER, want, saved), (None, saved))       # the learner chose their own units


    def test_the_views_grid_follows_and_comes_back(self):
        write, saved = U.plan_grid(1., .001, None)
        self.assertEqual((write, saved), (.001, (1., .001)))
        self.assertEqual(U.plan_grid(.001, .001, saved), (None, saved))
        self.assertEqual(U.plan_grid(.001, None, saved), (1., None))         # closed: the learner's own
        self.assertEqual(U.plan_grid(.5, None, saved), (None, None))         # changed by the learner: kept

    def test_a_large_model_is_not_out_of_sight(self):
        self.assertIsNone(U.reach(100))                                      # Blender's own view is enough
        for span in (101, 300, 862, 2500, 40000):
            start, end = U.reach(span)
            self.assertGreaterEqual(end, 10 * span)
            self.assertLess(start, span / 500)                               # near things are not cut away


if __name__ == '__main__':
    unittest.main()
