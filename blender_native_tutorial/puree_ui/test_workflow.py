"""The modeling workflow is kept apart from teaching content (P1, 2026-12-15):
it holds only executed operations, its hash depends only on them, and a
solver choice is applied to every Boolean without touching anything else."""
import copy
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'src'))
from native_tutorial.tutorial.generation import workflow as W   # noqa: E402


def computed():
    def step(i, group, op, args, select='keep', title=None):
        return {'id': f's{i}', 'group': group, 'operator': op, 'args': args, 'select': select,
                'mode': 'EDIT_MESH', 'title': title or op, 'duration': 6}
    steps = [step(1, 'stock', 'transform.resize', {'value': [2., 1., .5]}, 'all_faces', 'Stock block along X'),
             step(2, 'holes', 'mesh.primitive_cylinder_add', {'radius': .1, 'depth': .6, 'location': [0., 0., 0.],
                                                              'rotation': [0., 0., 0.], 'vertices': 32}),
             step(3, 'holes', 'mesh.duplicate_move', {'value': [0., .5, 0.]}),
             step(4, 'holes', 'mesh.intersect_boolean', {'operation': 'DIFFERENCE', 'solver': 'FLOAT'}, 'loose_parts')]
    return {'format': W.LESSON_FORMAT, 'title': 'Part', 'base': {'kind': 'cube'}, 'unit': '1 Blender unit = 10 mm',
            'steps': steps, 'source_scale': {'center_mm': [0, 0, 0], 'mm_per_unit': 10.},
            'simplified': [], 'not_removed': {'holes': 0, 'blends': 0}}


class WorkflowTests(unittest.TestCase):
    def test_workflow_holds_operations_not_teaching(self):
        lesson = computed()
        lesson['steps'][0].update(how='S, X, 2', teaching={'emphasis': 'key'}, tool='Scale')
        wf = W.from_computed(lesson, {'name': 'p.step'})
        self.assertEqual(wf['format'], W.FORMAT)
        for op in wf['operations']:
            self.assertEqual(set(op), set(W.OP_FIELDS) | {'algorithm_group', 'label'})
        self.assertEqual(wf['operations'][3]['algorithm_group'], 'holes')
        self.assertIsNone(wf['validation'])

    def test_hash_depends_only_on_what_blender_executes(self):
        wf = W.from_computed(computed())
        h = W.operations_hash(wf)
        renamed = copy.deepcopy(wf)
        renamed['operations'][0]['label'] = 'Another name';renamed['operations'][0]['algorithm_group'] = 'x'
        self.assertEqual(W.operations_hash(renamed), h)
        moved = copy.deepcopy(wf);moved['operations'][2]['args']['value'][1] = .6
        self.assertNotEqual(W.operations_hash(moved), h)

    def test_solver_choice_changes_only_the_booleans(self):
        wf = W.from_computed(computed())
        exact = W.with_solver(wf, 'EXACT')
        self.assertEqual(exact['operations'][3]['args']['solver'], 'EXACT')
        self.assertEqual(wf['operations'][3]['args']['solver'], 'FLOAT')        # the original is untouched
        self.assertEqual(exact['operations'][:3], wf['operations'][:3])
        self.assertNotEqual(W.operations_hash(exact), W.operations_hash(wf))
        with self.assertRaises(ValueError):
            W.with_solver(wf, 'MANIFOLD')

    def test_spec_executes_exactly_the_workflow(self):
        wf = W.from_computed(computed())
        spec = W.to_spec(wf)
        self.assertTrue(W.same_operations(wf, spec['steps']))
        self.assertEqual([s['id'] for s in spec['steps']], ['s1', 's2', 's3', 's4'])
        self.assertNotIn('decisions', spec)
        spec['steps'][1]['args']['radius'] = .2
        self.assertFalse(W.same_operations(wf, spec['steps']))

    def test_spec_is_a_valid_native_lesson(self):
        import runpy
        engine = runpy.run_path(str(HERE.parent / 'src' / 'native_tutorial' / 'engine.py'))
        engine['validate_spec'](W.to_spec(W.from_computed(computed())))

    def test_no_upper_limit_on_operations(self):
        # User decision 2026-12-15: a part takes as many operations as it needs.
        import runpy
        engine = runpy.run_path(str(HERE.parent / 'src' / 'native_tutorial' / 'engine.py'))
        lesson = computed()
        move = lesson['steps'][-1]
        lesson['steps'] = lesson['steps'] + [dict(copy.deepcopy(move), id=f'm{i}') for i in range(200)]
        engine['validate_spec'](W.to_spec(W.from_computed(lesson)))


def longer():
    """A computed lesson with deep algorithm groups, edges and holes."""
    lesson = computed()
    def step(i, group, op, args, select='keep', title=None):
        return {'id': f's{i}', 'group': group, 'operator': op, 'args': args, 'select': select,
                'mode': 'EDIT_MESH', 'title': title or op, 'duration': 6}
    cube = lambda i, g: step(i, g, 'mesh.primitive_cube_add', {'size': 1., 'location': [0., 0., 0.]})
    cut = lambda i, g, o='DIFFERENCE': step(i, g, 'mesh.intersect_boolean', {'operation': o, 'solver': 'FLOAT'})
    holes = lesson['steps'][1:]
    lesson['steps'] = lesson['steps'][:1] + [
        cube(10, 'body1'), cut(11, 'body1'), cube(12, 'body1.1a'), cut(13, 'body1.1a', 'UNION'),
        cube(14, 'body2'), cut(15, 'body2'),
        step(16, 'fillet 4', 'mesh.bevel', {'offset': .4, 'segments': 6}, {'edges_on': [[[1, 1, -1], [1, 1, 1]]]})] + holes
    return lesson


class RuleContentTests(unittest.TestCase):
    """Rule-based content (no AI) fits the workflow it was made for and the
    player's lesson keeps the workflow's operations unchanged."""
    def setUp(self):
        from native_tutorial.tutorial.generation import rule_content, tutorial_content
        self.R, self.TC = rule_content, tutorial_content
        self.wf = W.from_computed(longer())

    def test_three_groupings_are_different_things(self):
        c = self.R.generate(self.wf)
        self.assertEqual([ch['title'] for ch in c['chapters']],
                         ['Start from a block', 'Shape the body', 'Finish the edges', 'Holes and slots'])
        # body1 and its sub-cut body1.1a are one learner turn; algorithm groups stay in the workflow
        self.assertEqual([u['step_ids'] for u in c['follow_units']][1], ['s10', 's11', 's12', 's13'])
        self.assertEqual({op['algorithm_group'] for op in self.wf['operations']} >= {'body1', 'body1.1a'}, True)

    def test_assembled_lesson_keeps_every_operation(self):
        import runpy
        c = self.R.generate(self.wf)
        lesson = self.TC.assemble(self.wf, c)
        self.assertTrue(W.same_operations(self.wf, lesson['steps']))
        engine = runpy.run_path(str(HERE.parent / 'src' / 'native_tutorial' / 'engine.py'))
        engine['validate_spec'](lesson)
        self.assertEqual(lesson['decisions'][0]['source'], 'rule-generated')
        self.assertEqual(engine['turn_unit'](lesson, 3), (1, 4))          # the follow unit, not the algorithm group
        self.assertEqual(lesson['steps'][2]['teaching']['emphasis'], 'key')
        self.assertIn('Ctrl+B', lesson['steps'][7]['shortcut'])

    def test_content_for_another_workflow_is_refused(self):
        c = self.R.generate(self.wf)
        other = copy.deepcopy(self.wf);other['operations'][1]['args']['size'] = 2.
        with self.assertRaises(ValueError):
            self.TC.assemble(other, c)
        broken = copy.deepcopy(c);broken['chapters'][1]['step_ids'].pop()
        with self.assertRaises(ValueError):
            self.TC.assemble(self.wf, broken)

    def test_a_different_content_reuses_the_same_workflow(self):
        c = self.R.generate(self.wf)
        alt = copy.deepcopy(c)                       # e.g. one chapter, one turn per operation
        ids = [op['id'] for op in self.wf['operations']]
        alt['generator'] = {'name': 'other'}
        alt['chapters'] = [dict(c['chapters'][0], step_ids=ids, title='Build it')]
        alt['follow_units'] = [{'id': f'u{k}', 'title': i, 'step_ids': [i]} for k, i in enumerate(ids)]
        a, b = self.TC.assemble(self.wf, c), self.TC.assemble(self.wf, alt)
        strip = lambda L: [{k: s[k] for k in W.OP_FIELDS} for s in L['steps']]
        self.assertEqual(strip(a), strip(b))
        self.assertEqual(len(b['decisions']), 1)

    def test_viewer_edits_change_teaching_not_operations(self):
        import runpy
        c = self.R.generate(self.wf)
        ids = [op['id'] for op in self.wf['operations']]
        edits = {'chapters': [{'start': 0, 'title': 'Make the blank'}, {'start': 1, 'title': 'Shape the body'},
                              {'start': 3, 'title': 'New chapter'}, {'start': 7, 'title': ''}],
                 'units': [{'start': 0, 'title': 'Block'}, {'start': 2, 'title': ''}, {'start': 5, 'title': 'Rest'}],
                 'steps': {'s10': {'how': 'Shift+A, Cube.'}},
                 'workflow_operations_hash': c['workflow_operations_hash']}
        e = self.TC.apply_edits(self.wf, c, edits)
        self.assertEqual([ch['title'] for ch in e['chapters']], ['Make the blank', 'Shape the body', 'New chapter', 'Chapter 4'])
        self.assertEqual(e['chapters'][0]['source'], 'author-written')
        self.assertEqual(e['chapters'][2]['script'][0]['phase'], 'TOOL')     # a new chapter still opens with a spoken line
        self.assertEqual(e['follow_units'][1]['title'], c['steps'][ids[2]]['title'])
        self.assertEqual(e['generator']['name'], 'rules+author')
        self.assertEqual(c['chapters'][0]['title'], 'Start from a block')   # the rule content is not modified
        lesson = self.TC.assemble(self.wf, e)
        runpy.run_path(str(HERE.parent / 'src' / 'native_tutorial' / 'engine.py'))['validate_spec'](lesson)
        self.assertTrue(W.same_operations(self.wf, lesson['steps']))
        self.assertEqual(lesson['steps'][1]['how'], 'Shift+A, Cube.')
        from native_tutorial.tutorial import timeline as T
        self.assertEqual(sorted({T.turn_bounds(lesson, i, 'FEATURE') for i in range(len(ids))}),
                         [(0, 1), (2, 4), (5, len(ids) - 1)])
        self.assertEqual(T.turn_bounds(lesson, 4, 'CHAPTER'), (3, 6))

    def test_viewer_edits_cannot_touch_operations(self):
        c = self.R.generate(self.wf)
        for bad in ({'steps': {'s1': {'operator': 'mesh.bevel'}}},
                    {'steps': {'s1': {'emphasis': 'urgent'}}},
                    {'chapters': [{'start': 2, 'title': 'x'}]},
                    {'units': [{'start': 0}, {'start': 99}]},
                    {'workflow_operations_hash': 'other'}):
            with self.assertRaises(ValueError):
                self.TC.apply_edits(self.wf, c, bad)

    def test_rules_are_written_down(self):
        c = self.R.generate(self.wf)
        self.assertEqual(c['generator']['rules'], self.R.RULES)
        self.assertTrue(all(ch['reasoning'] for ch in c['chapters']))


def gear_workflow():
    """The shape of a P0-B (feature_recon.py) gear workflow, without CAD."""
    def step(i, group, op, args, select='keep', title=None, **extra):
        return dict({'id': f's{i}', 'group': group, 'operator': op, 'args': args, 'select': select,
                     'mode': 'EDIT_MESH', 'title': title or op, 'duration': 6}, **extra)
    steps = [step(1, 'one tooth', 'transform.resize', {'value': [.25, .3, 1.]}, 'all_faces', 'Rectangle for one tooth',
                  starting_shape='plane'),
             step(2, 'one tooth', 'transform.translate', {'value': [0., 1.7, -.4]}),
             step(3, 'one tooth', 'mesh.bisect', {'plane_co': [.25, 1.4, -.4], 'plane_no': [.97, .26, 0.],
                                                  'clear_outer': True, 'use_fill': False}, 'all_faces'),
             step(4, 'one tooth', 'mesh.extrude_region_move', {'distance': .8}, 'all_faces'),
             step(5, '20 teeth', 'mesh.spin', {'angle': 5.969026, 'axis': [0., 0., 1.], 'center': [0., 0., -.4],
                                               'steps': 19, 'dupli': True}, 'linked'),
             step(6, 'root disk', 'mesh.primitive_cylinder_add', {'radius': 1.6, 'depth': .8016, 'location': [0., 0., 0.],
                                                                  'rotation': [0., 0., 0.], 'vertices': 60}),
             step(7, 'root disk', 'mesh.intersect_boolean', {'operation': 'UNION', 'solver': 'EXACT'})]
    return {'format': W.LESSON_FORMAT, 'title': 'Gear', 'base': {'kind': 'plane'}, 'unit': '1 Blender unit = 24.7 mm',
            'steps': steps, 'source_scale': {'center_mm': [0, 0, 0], 'mm_per_unit': 24.66},
            'simplified': [], 'not_removed': {'holes': 0, 'blends': 0}}


class FeatureWorkflowTests(unittest.TestCase):
    """P0-B (feature-based) workflows go through the unchanged P1 tools."""

    def setUp(self):
        from native_tutorial.tutorial.generation import rule_content, computed_lesson
        self.R, self.CL = rule_content, computed_lesson
        self.wf = W.from_computed(gear_workflow())

    def test_starting_shape_is_text_only(self):
        self.assertEqual(self.wf['operations'][0]['starting_shape'], 'plane')
        other = copy.deepcopy(self.wf)
        del other['operations'][0]['starting_shape']
        self.assertEqual(W.operations_hash(self.wf), W.operations_hash(other))

    def test_new_operators_have_exact_how_text(self):
        how = {op['id']: self.CL.mechanics(op, 24.66)[2] for op in self.wf['operations']}
        self.assertIn('12.3 × 14.8 mm', how['s1'])          # the 2 x 2 plane scaled, not a 1-unit cutter
        self.assertNotIn('Fill', how['s3'])                  # use_fill is off
        self.assertIn('Duplicates on', how['s5'])
        self.assertIn('Ctrl+L', how['s5'])
        self.assertIn('342°', how['s5'])

    def test_feature_groups_get_their_own_chapters(self):
        c = self.R.generate(self.wf)
        self.assertEqual([ch['title'] for ch in c['chapters']],
                         ['Draw the outline', 'Repeat it round the circle', 'Join into one solid'])

    def test_old_groups_keep_their_phases(self):
        for group, phase in [('stock', 'start'), ('body3', 'shape'), ('fillet 2', 'edges'), ('holes', 'holes')]:
            self.assertEqual(self.R.PHASE[self.R.family(group)], phase)


try:
    import numpy
except ImportError:
    numpy = None


@unittest.skipUnless(numpy, 'needs numpy')
class SolverChoiceTests(unittest.TestCase):
    """Both Boolean solvers are tried; the run closest to the ORIGINAL part is kept."""
    def test_better_grade_wins_then_smaller_deviation(self):
        from native_tutorial.tutorial.generation import validation as V
        fast = {'solver': 'FLOAT', 'grade': 'wrong', 'metrics': {'deviation_max': .2}}
        exact = {'solver': 'EXACT', 'grade': 'exact', 'metrics': {'deviation_max': .001}}
        failed = {'solver': 'EXACT', 'grade': 'failed'}
        self.assertTrue(V._better(exact, fast))
        self.assertTrue(V._better(fast, failed))
        close_a = {'grade': 'close', 'metrics': {'deviation_max': .02}}
        close_b = {'grade': 'close', 'metrics': {'deviation_max': .01}}
        self.assertTrue(V._better(close_b, close_a))

    def test_grades_use_the_documented_thresholds(self):
        from native_tutorial.tutorial.generation import validation as V
        self.assertEqual(V.grade({'deviation_max': .004, 'volume_error': .009}), 'exact')
        self.assertEqual(V.grade({'deviation_max': .02, 'volume_error': -.04}), 'close')
        self.assertEqual(V.grade({'deviation_max': .02, 'volume_error': .06}), 'wrong')


if __name__ == '__main__':
    unittest.main()
