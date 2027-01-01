"""Multi-part course (P2): rule and AI contents on the same validated workflows."""
import copy
import math
import json
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import ai_course as AI, course as C, rule_course as RCo, workflow as W  # noqa: E402

OPS = [{"id": "s1", "operator": "transform.resize", "args": {"value": [0.16121, 0.16125, 2.0]}, "select": "all_faces", "mode": "EDIT_MESH", "algorithm_group": "block and circle", "label": "Size the block", "starting_shape": "cube"},
       {"id": "s2", "operator": "transform.translate", "args": {"value": [8e-05, 0.0, 0.0]}, "select": "keep", "mode": "EDIT_MESH", "algorithm_group": "block and circle", "label": "Move into place"},
       {"id": "s3", "operator": "mesh.primitive_cylinder_add", "args": {"radius": 0.16129, "depth": 4.8, "location": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0], "vertices": 72}, "select": "keep", "mode": "EDIT_MESH", "algorithm_group": "block and circle", "label": "Add cylinder"},
       {"id": "s4", "operator": "mesh.intersect_boolean", "args": {"operation": "INTERSECT", "solver": "EXACT"}, "select": "keep", "mode": "EDIT_MESH", "algorithm_group": "block and circle", "label": "Intersect"}]
CUBE = {'vertices': [[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)],
        'faces': [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]}
EYE = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def workflow(scale):
    wf = {'format': W.FORMAT, 'source': {'name': 'x.step'}, 'generator': {'method': 'test'}, 'base': {'kind': 'cube'},
          'unit': '', 'source_scale': {'mm_per_unit': scale}, 'operations': copy.deepcopy(OPS),
          'validation': {'status': 'validated'}}
    return wf


def fixture():
    wfs = {'V1_bar': workflow(155.), 'V2_rod': workflow(100.)}
    comp = {p: {'steps': [{'id': o['id'], 'frames': [CUBE]} for o in OPS]} for p in wfs}
    plan = {'mm_per_unit': 100., 'unresolved': [{'id': '1/9', 'part': 'V9_block'}],
            'actions': [{'id': '1/1', 'parent': '1', 'part': 'V1_bar', 'action': 'build', 'matrix': EYE},
                        {'id': '1/2', 'parent': '1', 'part': 'V2_rod', 'action': 'build', 'matrix': EYE},
                        {'id': '1/3', 'parent': '1', 'part': 'V2_rod', 'action': 'duplicate', 'source': '1/2', 'matrix': EYE}]}
    return C.build('T', plan, wfs, comp), wfs


def reply():
    return {'title': 'Two bars', 'overview': 'Two parts with one method.',
            'sections': [{'title': 'Block and cylinder', 'intro': '', 'parts': ['V2_rod', 'V1_bar']}],
            'parts': {'V2_rod': {'treatment': 'full', 'refers_to': None, 'intro': 'A block trimmed by a cylinder.',
                                 'chapters': [{'title': 'Block', 'first_step': 's1', 'speech': 'Size the block.', 'beats': []},
                                              {'title': 'Trim', 'first_step': 's3', 'speech': 'Trim it.',
                                               'beats': [{'step': 's4', 'speech': 'The corners are gone.'}]}],
                                 'turns': [{'title': 'Block', 'first_step': 's1'}, {'title': 'Trim', 'first_step': 's3'}],
                                 'key_steps': ['s4'], 'tips': {'s4': 'Intersect keeps what both shapes share.'},
                                 'placement': {'treatment': 'demo', 'speech': 'The model uses 2 of these.'}},
                      'V1_bar': {'treatment': 'practice', 'refers_to': 'V2_rod', 'intro': 'Same steps, other numbers.',
                                 'chapters': [{'title': 'Build it', 'first_step': 's1', 'speech': '', 'beats': []}],
                                 'turns': [{'title': 'Build it', 'first_step': 's1'}], 'key_steps': [], 'tips': {},
                                 'placement': {'treatment': 'brief', 'speech': 'It is used once.'}}}}


class CourseTests(unittest.TestCase):
    def test_facts_find_shared_operations_and_unresolved(self):
        course, _ = fixture()
        self.assertEqual(course['build_order'], ['V1_bar', 'V2_rod'])
        self.assertEqual(course['facts']['same_operations'], [['V1_bar', 'V2_rod']])
        self.assertEqual(course['unresolved'], [{'id': '1/9', 'part': 'V9_block'}])
        self.assertEqual(len(course['facts']['parts']['V1_bar']['states']), 4)

    def test_rules_keep_step_order_and_operations(self):
        course, wfs = fixture()
        content = RCo.generate(course, wfs)
        lessons = C.assemble(course, wfs, content)
        self.assertEqual([l['course']['part'] for l in lessons], ['V1_bar', 'V2_rod'])
        for l in lessons:
            self.assertTrue(W.same_operations(wfs[l['course']['part']], l['steps']))
        closing = lessons[1]['decisions'][-1]['script'][-1]          # V2_rod is used twice
        self.assertEqual(closing['step_id'], 's4')
        self.assertIn('Alt+D', closing['speech'])

    def test_ai_decides_teaching_but_not_operations(self):
        course, wfs = fixture()
        content = AI.to_content(course, wfs, reply())
        lessons = C.assemble(course, wfs, content)
        self.assertEqual([l['course']['part'] for l in lessons], ['V2_rod', 'V1_bar'])
        rules = RCo.generate(course, wfs)
        for l in lessons:
            p = l['course']['part']
            self.assertTrue(W.same_operations(wfs[p], l['steps']))
            for s in l['steps']:                  # the how-to line is the rules', never the AI's
                self.assertEqual(s['how'], rules['parts'][p]['content']['steps'][s['id']]['how'])
        self.assertEqual(lessons[1]['course']['treatment'], 'practice')
        self.assertEqual(len({s['follow_unit'] for s in lessons[1]['steps']}), 1)   # one turn for the whole part
        self.assertEqual({s['teaching']['emphasis'] for s in lessons[1]['steps']}, {'routine'})
        for l in lessons:                      # the player rejects a chapter without reasoning
            self.assertTrue(all(d['reasoning'] and d['source'] == 'ai-inferred' for d in l['decisions']))

    def test_invented_number_is_rejected(self):
        course, wfs = fixture()
        r = reply()
        r['parts']['V2_rod']['chapters'][1]['beats'][0]['speech'] = 'The bar is now 37.5 mm wide.'
        with self.assertRaisesRegex(ValueError, '37.5'):
            AI.to_content(course, wfs, r)

    def test_reference_must_be_taught_earlier(self):
        course, wfs = fixture()
        r = reply()
        r['parts']['V2_rod'].update(treatment='guided', refers_to='V1_bar')
        r['parts']['V1_bar'].update(treatment='full', refers_to=None)
        with self.assertRaisesRegex(ValueError, 'not taught earlier'):
            AI.to_content(course, wfs, r)

    def test_chapters_must_start_at_the_first_step(self):
        course, wfs = fixture()
        r = reply()
        r['parts']['V2_rod']['chapters'][0]['first_step'] = 's2'
        with self.assertRaisesRegex(ValueError, 'first step'):
            AI.to_content(course, wfs, r)

    def test_content_for_another_course_is_rejected(self):
        course, wfs = fixture()
        content = RCo.generate(course, wfs)
        wfs['V1_bar']['operations'][1]['args']['value'] = [1e-3, 0., 0.]
        other = C.build('T', {'mm_per_unit': 100., 'actions': [{'id': '1/1', 'part': 'V1_bar', 'action': 'build', 'matrix': EYE},
                                                               {'id': '1/2', 'part': 'V2_rod', 'action': 'build', 'matrix': EYE}]},
                        wfs, {p: {'steps': [{'id': o['id'], 'frames': [CUBE]} for o in OPS]} for p in wfs})
        with self.assertRaisesRegex(ValueError, 'different course'):
            C.check(other, wfs, content)

    def test_course_prompt_states_the_player_rules(self):
        worker = (ROOT / 'src' / 'native_tutorial' / 'tutorial' / 'generation' / 'worker.py').read_text(encoding='utf8')
        prompt = AI.prompt(fixture()[0])
        for rule in ('novices who do not know Blender', 'TALK LIKE A PERSON', 'Never invent intent',
                     'Use only the numbers given in', 'do not invent a rough ratio or magnitude', 'PROGRESSIVE DISCLOSURE',
                     'do not preview or name a tool introduced later', "never say 'Your turn'", "never as 'Step 2 of 8'".replace('never as ', ''),
                     'never list keys', 'do not greet or repeat the title', 'shown verbatim', 'plain words', 'Avoid lecture-like definitions',
                     'HUMAN MODELING LOGIC', "never a nameless 'Add a cube'", 'what is selected (vertex, edge, face or the whole object',
                     'spoken = shown', 'the view that shows the change best', 'so the tree of sections and the notes read the same'):
            self.assertIn(rule, prompt, rule)
            self.assertIn(rule, worker, rule)


if __name__ == '__main__':
    unittest.main()


# ------------------------------------------------------------ one project (2026-12-16)
from native_tutorial.tutorial.generation import project as P, tutorial_content as TC  # noqa: E402
from native_tutorial.tutorial import schema  # noqa: E402
from native_tutorial.tutorial.modules.modeling_action import actions as A  # noqa: E402

RX90 = [[1, 0, 0, 1], [0, 0, -1, 2], [0, 1, 0, 3], [0, 0, 0, 1]]         # turned 90° about X, at (1, 2, 3)
RX90_B = [[1, 0, 0, 1], [0, 0, -1, 5], [0, 1, 0, 3], [0, 0, 0, 1]]


def project_fixture():
    wfs = {'V1_bar': workflow(155.), 'V2_rod': workflow(100.)}
    comp = {p: {'steps': [{'id': o['id'], 'frames': [CUBE]} for o in OPS]} for p in wfs}
    k = 1.55
    plan = {'mm_per_unit': 100., 'unresolved': [{'id': '1/9', 'part': 'V9_block'}],
            'actions': [{'id': '1/1', 'parent': '1', 'part': 'V1_bar', 'action': 'build',
                         'matrix': [[k, 0, 0, 0], [0, k, 0, 0], [0, 0, k, 0], [0, 0, 0, 1]]},
                        {'id': '1/2', 'parent': '1', 'part': 'V2_rod', 'action': 'build', 'matrix': RX90},
                        {'id': '1/3', 'parent': '1', 'part': 'V2_rod', 'action': 'duplicate', 'source': '1/2', 'matrix': RX90_B}]}
    return C.build('T', plan, wfs, comp), wfs


def unscaled(op, k, at):
    """A project operation back in its part's own units and place."""
    out = copy.deepcopy(op)
    for key in P.LENGTHS[op['operator']]:
        if key in out['args']:
            v = out['args'][key]
            out['args'][key] = ([(x - (at[i] if key in P.POINTS else 0.)) / k for i, x in enumerate(v)]
                                if isinstance(v, list) else v / k)
    return out


class ProjectTests(unittest.TestCase):
    def test_each_part_keeps_its_operations_in_place_and_in_one_unit(self):
        course, wfs = project_fixture()
        wf, placed = P.build(course, wfs)
        ops = [o for o in wf['operations'] if o['mode'] == 'EDIT_MESH']
        self.assertEqual(len(ops), 2 * len(OPS))                    # nothing invented, nothing dropped
        first = [o for o in ops if o['part'] == 'V1_bar']
        self.assertEqual(first[0]['args']['value'], [round(0.16121 * 1.55, 5), round(0.16125 * 1.55, 5), 3.1])  # unit folded in
        rod = [o for o in ops if o['part'] == 'V2_rod']
        at = placed['1/2']['location']
        self.assertEqual(at, [1., 2., 3.])
        for mine, orig in zip(rod, OPS):
            back = unscaled(mine, 1., at)
            for key, value in orig['args'].items():
                got = back['args'][key]
                self.assertTrue(all(abs(a - b) < 1e-6 for a, b in zip(got, value)) if isinstance(value, list) else
                                (got == value if isinstance(value, str) else abs(got - value) < 1e-6), key)
        self.assertEqual(rod[2]['args']['location'], [1., 2., 3.])  # an added cylinder goes where the part is

    def test_parts_are_added_turned_and_copied_linked(self):
        course, wfs = project_fixture()
        wf, _ = P.build(course, wfs)
        objs = [(o['operator'], o['object']) for o in wf['operations'] if o['mode'] == 'OBJECT']
        self.assertEqual(objs, [('object.part_add', '1/2'), ('object.place', '1/2'), ('object.duplicate_linked', '1/3')])
        add, place, dup = [o for o in wf['operations'] if o['mode'] == 'OBJECT']
        self.assertEqual(add['args'], {'kind': 'cube', 'size': 2.0, 'location': [1., 2., 3.]})
        self.assertAlmostEqual(place['args']['rotation'][0], math.pi / 2, places=4)
        self.assertEqual(dup['args']['source'], '1/2')
        self.assertEqual(dup['args']['location'], [1., 5., 3.])
        spec = W.to_spec(wf)
        schema.validate_spec(spec)
        bad = copy.deepcopy(spec)
        next(s for s in bad['steps'] if s['operator'] == 'object.duplicate_linked')['args']['source'] = '1/7'
        with self.assertRaises(ValueError):
            schema.validate_spec(bad)

    def test_unknown_operator_is_refused_not_guessed(self):
        with self.assertRaises(ValueError):
            P.scale_op({'operator': 'mesh.some_new_tool', 'args': {'width': 1.}}, 2.)

    def test_round_part_copies_keep_the_plainest_rotation(self):
        # a round part's axis tilted 135° about Y, then turned 17° about its own axis
        axis_tilted = P._mul(P.euler_matrix([0., math.radians(135), 0.]), P._rz(math.radians(17)))
        e = P.euler_xyz(P.simplest_rotation(axis_tilted, 72, True))
        self.assertEqual(sum(abs(x) > 1e-6 for x in e), 1)          # one angle to type
        self.assertTrue(P.same_up_to_spin(P.simplest_rotation(axis_tilted, 72, True), axis_tilted, True))

    def test_one_tutorial_a_chapter_per_part_in_both_versions(self):
        course, wfs = project_fixture()
        for gen, content in (('rules', RCo.generate(course, wfs)), ('ai', AI.to_content(course, wfs, reply()))):
            C.check(course, wfs, content)
            wf, _ = P.build(course, wfs, order=content['part_order'])
            pc = P.content(course, wf, wfs, content, pretty=RCo.pretty)
            self.assertEqual(len(pc['chapters']), 2)
            self.assertEqual([c['step_ids'][0].split(':')[0] for c in pc['chapters']], content['part_order'])
            mode = {o['id']: o['mode'] for o in wf['operations']}
            for u in pc['follow_units']:                             # a turn is whole parts or shape edits, never both
                self.assertEqual(len({mode[i] for i in u['step_ids']}), 1, u)
            lesson = TC.assemble(wf, pc)
            schema.validate_spec(lesson)
            self.assertTrue(W.same_operations(wf, lesson['steps']))
        # the AI's part order differs; each part's own operations do not
        rules_wf, _ = P.build(course, wfs, order=RCo.generate(course, wfs)['part_order'])
        ai_wf, _ = P.build(course, wfs, order=['V2_rod', 'V1_bar'])
        same = lambda w, p: [{k: o[k] for k in ('operator', 'select')} for o in w['operations'] if o['part'] == p and o['mode'] == 'EDIT_MESH']
        self.assertEqual(same(rules_wf, 'V2_rod'), same(ai_wf, 'V2_rod'))

    def test_object_actions_check_the_learners_parts(self):
        place = {'id': '1/2', 'part': 'V2_rod', 'count': 8, 'lo': [0, 1, 2], 'hi': [2, 3, 4]}
        copy_ = {'id': '1/3', 'part': 'V2_rod', 'count': 8, 'lo': [0, 4, 2], 'hi': [2, 6, 4]}
        step = {'mode': 'OBJECT', 'operator': 'object.duplicate_linked', 'object': '1/3',
                'args': {'source': '1/2', 'location': [1, 5, 3], 'rotation': [0, 0, 0]}, 'placements': [place, copy_]}
        subs = A.sub_actions(step)
        self.assertEqual([s['key'] for s in subs], ['pick', 'linked', 'move_copy'])
        self.assertEqual(subs[1]['check'], {'type': 'obj_linked', 'users': 2, 'place': place})
        self.assertEqual(subs[2]['check'], {'type': 'obj_at', 'place': copy_})
        add = {'mode': 'OBJECT', 'operator': 'object.part_add', 'object': '1/2', 'placements': [place],
               'args': {'kind': 'plane', 'size': 2, 'location': [1, 2, 3]}}
        self.assertEqual([s['key'] for s in A.sub_actions(add)], ['add', 'part_place'])

    def test_given_part_is_shown_not_built(self):
        # Given detail (2026-12-17): a part the lesson cannot build is a mesh the
        # teacher shows; the learner gets no action for it and it is not counted.
        given = {'id': 'g1', 'part': 'Body2', 'count': 4, 'lo': [0, 0, 0], 'hi': [1, 1, 0], 'given': True}
        mine = {'id': 'b2', 'part': 'Body6', 'count': 4, 'lo': [2, 2, 0], 'hi': [4, 4, 0]}
        gstep = {'mode': 'OBJECT', 'operator': 'object.part_given', 'object': 'g1', 'placements': [given],
                 'args': {'location': [0, 0, 0]}}
        self.assertEqual(A.sub_actions(gstep), [])
        add = {'mode': 'OBJECT', 'operator': 'object.part_add', 'object': 'b2', 'placements': [given, mine],
               'args': {'kind': 'plane', 'size': 2, 'location': [3, 3, 0]}}
        self.assertEqual(A.sub_actions(add)[0]['check']['objects'], 1)
        spec = {'format': schema.FORMAT, 'base': {'kind': 'plane'}, 'steps': [
            {'id': 'g1:given', 'operator': 'object.part_given', 'mode': 'OBJECT', 'select': 'none', 'object': 'g1',
             'args': {'vertices': [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], 'faces': [[0, 1, 2, 3]],
                      'location': [0, 0, 0]}}]}
        schema.validate_spec(spec)
        self.assertTrue(schema.is_given(spec['steps'][0]))
        bad = copy.deepcopy(spec)
        bad['steps'][0]['args']['faces'] = [[0, 1, 9]]
        with self.assertRaises(ValueError):
            schema.validate_spec(bad)


sys.path.insert(0, str(ROOT / 'tools' / 'f3d_replay'))
import recording_to_lesson as RL  # noqa: E402
from native_tutorial.tutorial.modules.verification_recovery import logic as VL  # noqa: E402


class RecordedLessonTests(unittest.TestCase):
    """Recorded .blend lessons (2026-12-18): the author's own tools, replayed."""
    REC = {'steps': [
        {'op': 'mesh.primitive_cylinder_add', 'mode': 'OBJECT', 'object': 'Pulley', 'props': {'vertices': 16, 'scale': [1, 1, 1]}},
        {'op': 'transform.resize', 'mode': 'OBJECT', 'object': 'Pulley', 'props': {'value': [0.5, 0.5, 0.1]}},
        {'op': 'transform.resize', 'mode': 'OBJECT', 'object': 'Pulley', 'props': {}},          # left at 1: nothing
        {'op': 'transform.rotate', 'mode': 'OBJECT', 'object': 'Pulley', 'props': {'value': 1.570796, 'orient_axis': 'X'}},
        {'op': 'mesh.inset', 'mode': 'EDIT', 'object': 'Pulley', 'reselected': True, 'select_mode': ['FACE'],
         'before': {'faces': 1, 'all': False}, 'before_indices': {'verts': [0, 2], 'edges': [1], 'faces': [16]},
         'props': {'thickness': 0.05}},
        {'op': 'mesh.extrude_region_move', 'mode': 'EDIT', 'object': 'Pulley', 'reselected': False,
         'select_mode': ['FACE'], 'before': {'faces': 1, 'normal': [0, -1, 0]},
         'macros': [{'op': 'mesh.extrude_region', 'props': {}},
                    {'op': 'transform.translate', 'props': {'value': [0, 0, -0.04],
                                                           'orient_matrix': [[1, 0, 0], [0, 0, -1], [0, 1, 0]]}}]},
        {'op': 'curve.primitive_bezier_curve_add', 'mode': 'OBJECT', 'object': 'Wire', 'props': {}},
        {'op': 'object.text_add', 'mode': 'OBJECT', 'object': 'Label', 'props': {}}]}

    def test_recording_becomes_player_steps(self):
        parts, report, order = RL.convert(self.REC)
        self.assertEqual(report, {'Pulley': 'taught', 'Wire': 'taught', 'Label': 'given: object.text_add'})
        st = parts['Pulley']
        self.assertEqual([s['operator'] for s in st], ['object.primitive_add', 'object.transform', 'object.transform',
                                                      'mesh.inset', 'mesh.extrude_region_move'])
        self.assertEqual(st[0]['args']['params'], {'vertices': 16})
        self.assertEqual(st[3]['select'], {'indices': [16], 'mode': 'FACE'})     # exactly the face the author picked
        self.assertEqual(st[4]['select'], 'keep')
        # E along the face: the value is typed along the face's own normal (the
        # matrix's columns); -0.04 along an outward normal goes into the part
        self.assertEqual(st[4]['args'], {'distance': -0.04, 'direction': [0.0, -1.0, 0.0]})
        self.assertIn('into the part', A._tool_use('mesh.extrude_region_move', st[4]['args'])[0]['you'])
        spec = {'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': st}
        schema.validate_spec(spec)

    def test_loop_cut_and_extrude_in_place(self):
        # SOLIDWORKS rebuilds (2026-12-19): a loop cut right after Alt+A has no
        # selection (it cuts at the edge under the pointer), and "E, then
        # right-click" leaves the new face in place for the next Scale.
        cube = {'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': 'Block', 'props': {'scale': [1, 1, 1]}}
        cut = {'op': 'mesh.loopcut_slide', 'mode': 'EDIT', 'object': 'Block', 'reselected': True, 'select_mode': ['EDGE'],
               'before': {'faces': 0, 'all': False}, 'before_indices': {'verts': [], 'edges': [], 'faces': []},
               'macros': [{'op': 'mesh.loopcut', 'props': {'edge_index': 4, 'number_cuts': 1}},
                          {'op': 'transform.edge_slide', 'props': {'value': 0.0}}]}
        stay = {'op': 'mesh.extrude_region_move', 'mode': 'EDIT', 'object': 'Block', 'reselected': True,
                'select_mode': ['FACE'], 'before': {'faces': 1, 'normal': [0, 0, 1]},
                'before_indices': {'verts': [1, 3, 5, 7], 'edges': [1, 2, 3, 4], 'faces': [5]},
                'macros': [{'op': 'mesh.extrude_region', 'props': {}},
                           {'op': 'transform.translate', 'props': {'orient_type': 'NORMAL'}}]}
        parts, report, _ = RL.convert({'steps': [cube, cut, stay]})
        self.assertEqual(report, {'Block': 'taught'})
        st = parts['Block']
        self.assertEqual([s['operator'] for s in st], ['object.primitive_add', 'mesh.loopcut_slide', 'mesh.extrude_region'])
        self.assertEqual(st[1]['select'], 'keep')
        self.assertEqual(st[1]['args']['edge_index'], 4)
        self.assertEqual(st[2]['select'], {'indices': [5], 'mode': 'FACE'})
        self.assertIn('right-click', st[2]['title'])
        schema.validate_spec({'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': st})

    def test_camera_frames_the_curve_being_drawn(self):
        # User requests 2026-12-19: zoom in on the curve while it is drawn (one
        # framing), then follow it through each scale/move ("继续跟着").
        from native_tutorial.tutorial.runtime import camera
        f = lambda *vs: {'vertices': [list(v) for v in vs]}
        steps = [{'operator': 'object.primitive_add', 'object': 'p1', 'frames': [f((-3, -3, -3), (3, 3, 3))]},
                 {'operator': 'object.curve_add', 'object': 'p2', 'frames': [f((-1, 0, 0), (1, 0, 0))]},
                 {'operator': 'curve.point_move', 'object': 'p2', 'frames': [f((-1, 0, 0), (1, .5, .3))]},
                 {'operator': 'object.curve_settings', 'object': 'p2', 'frames': [f((-1, 0, 0), (1, .5, .3))]},
                 {'operator': 'object.transform', 'object': 'p2', 'frames': [f((-5, 0, 0), (-3, .5, .3))]}]
        self.assertIsNone(camera.curve_target(steps, 0))
        moved = camera.curve_target(steps, 4)                      # moved into place: the view follows it
        self.assertNotEqual(moved[0], camera.curve_target(steps, 3)[0])
        self.assertAlmostEqual(moved[1][0], -4)                    # close on where it lands
        self.assertLess(moved[2], 4.5)                             # sized by the curve, not the trip
        self.assertIsNone(camera.curve_target(steps + [{'operator': 'object.transform', 'object': 'p1'}], 5))
        keys = {camera.curve_target(steps, i)[0] for i in (1, 2, 3)}
        self.assertEqual(len(keys), 1)                             # one framing for the whole curve
        _, center, distance = camera.curve_target(steps, 2)
        self.assertAlmostEqual(center[0], 0)
        self.assertLess(distance, 4.5)                             # close: about 3x the curve's size, not the engine's

    def test_teacher_hand_labels_every_transform(self):
        # The 411-step V8 playthrough (2026-12-19) raised KeyError for
        # 'transform.shrink_fatten' (Alt+S) on every frame: the hand vanished.
        src = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("'transform.shrink_fatten':", src)
        self.assertIn("GESTURE_LABELS.get(op,", src)

    def test_modifier_turns_are_checked_on_the_part(self):
        # 'mod_on' / 'mod_applied' read the learner's modifier stack, not a mesh selection
        src = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("if spec['type'].startswith(('obj_','mod_','curve_')):", src)

    def test_curves_are_taught(self):
        # Curves (2026-12-19): Add ▸ Curve, a point clicked and extruded or moved
        # in Edit Mode, the Bevel depth, Convert ▸ Mesh; each checked on the curve.
        before = {'points': [[0, 1]], 'total': 2, 'all': False, 'splines': [{'type': 'BEZIER', 'points': []}]}
        rec = {'steps': [
            {'op': 'curve.primitive_bezier_curve_add', 'mode': 'OBJECT', 'object': 'Wire', 'props': {'scale': [1.0, 1.0, 1.0]}},
            {'op': 'curve.extrude_move', 'mode': 'EDIT', 'object': 'Wire', 'before': before,
             'picks': [{'op': 'view3d.select', 'selected': {'points': [[0, 1]]}}],
             'macros': [{'op': 'curve.extrude', 'props': {}}, {'op': 'transform.translate', 'props': {'value': [0, .5, 0]}}]},
            {'op': 'transform.translate', 'mode': 'EDIT', 'object': 'Wire', 'before': dict(before, points=[[0, 2]]),
             'props': {'value': [0, 0, .3]}},
            {'op': 'curve.settings', 'mode': 'OBJECT', 'object': 'Wire', 'props': {'bevel_depth': .015, 'bevel_resolution': 3}},
            {'op': 'object.convert', 'mode': 'OBJECT', 'object': 'Wire', 'props': {}}]}
        parts, report, _ = RL.convert(rec)
        self.assertEqual(report, {'Wire': 'taught'})
        st = parts['Wire']
        self.assertEqual([(s['operator'], s['mode']) for s in st],
                         [('object.curve_add', 'OBJECT'), ('curve.point_move', 'EDIT_CURVE'), ('curve.point_move', 'EDIT_CURVE'),
                          ('object.curve_settings', 'OBJECT'), ('object.convert', 'OBJECT')])
        self.assertEqual(st[1]['args'], {'points': [[0, 1]], 'extrude': True, 'value': [0, .5, 0]})    # the clicked end point
        self.assertEqual(st[2]['args'], {'points': [[0, 2]], 'extrude': False, 'value': [0, 0, .3]})
        schema.validate_spec({'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': st})
        box = {'id': 'p1', 'lo': [-1, 0, 0], 'hi': [1, .5, .3], 'count': 25}
        frame = {'curve_points': [[[-1, 0, 0], [1, 0, 0]]]}
        after = {'curve_points': [[[-1, 0, 0], [1, 0, 0], [1, .5, 0]]]}
        subs = A.sub_actions(dict(st[1], placements=[box], frames=[frame, after]))
        self.assertEqual([x['key'] for x in subs], ['curve_pick', 'curve_move'])
        self.assertEqual(subs[0]['check']['at'], [[1, 0, 0]])           # the pointer goes to the point to click
        self.assertEqual(subs[0]['point'], [1, 0, 0])
        self.assertIn('E', subs[1]['label'])
        self.assertEqual(subs[1]['check']['points'], after['curve_points'])
        bevel = A.sub_actions(dict(st[3], placements=[box], frames=[]))
        self.assertEqual(bevel[0]['check'], {'type': 'curve_bevel', 'depth': .015, 'resolution': 3})
        self.assertIn('Bevel', bevel[0]['label']);self.assertIn('Geometry', bevel[0]['you'])
        conv = A.sub_actions(dict(st[4], placements=[box], frames=[]))
        self.assertEqual(conv[0]['check']['type'], 'obj_mesh')

    def test_local_moves_and_found_elements(self):
        from native_tutorial.tutorial import schema
        step = {'id': 'p1:2', 'operator': 'object.transform', 'mode': 'OBJECT', 'select': 'none', 'object': 'p1',
                'args': {'transform': 'translate', 'value': [0, 0, .3], 'orient_axis': 'Z',
                         'location': [0, 0, 0], 'orient': 'LOCAL'}}
        schema._validate_object_step(step, 'p1:2')
        with self.assertRaises(ValueError):
            schema._validate_object_step({**step, 'args': {**step['args'], 'orient': 'VIEW'}}, 'p1:2')
        self.assertTrue(schema.valid_selector({'indices': [3], 'mode': 'FACE', 'center': [1, 0, -.5]}))
        self.assertFalse(schema.valid_selector({'indices': [3], 'mode': 'FACE', 'center': [1, 0]}))

    def test_every_cut_of_every_piece_is_applied_at_once(self):
        """User decision 2026-12-30: eight times Apply became one Convert to Mesh, before the pieces are joined."""
        add = lambda n: {'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': n, 'props': {}}
        parts, report, _ = RL.convert({'steps': [add('Leg'), add('Plate'),
            {'op': 'object.convert', 'mode': 'OBJECT', 'object': 'Leg', 'props': {'target': 'MESH'}, 'others': ['Plate']},
            {'op': 'object.join', 'mode': 'OBJECT', 'object': 'Leg', 'props': {}, 'joined': ['Plate']}]})
        self.assertEqual(report, {'Leg': 'taught', 'Plate': 'taught'})
        st = parts['Leg'][1]
        self.assertEqual([s['operator'] for s in parts['Leg']], ['object.primitive_add', 'object.apply_all', 'object.join'])
        schema.validate_spec({'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': parts['Leg']})
        box = lambda i, n: {'id': i, 'part': n, 'lo': [0, 0, 0], 'hi': [1, 1, 1], 'count': 8}
        places = [box(st['object'], 'Leg'), box(st['args']['parts'][0], 'Plate')]
        sub, = A.sub_actions(dict(st, placements=places, frames=[]))
        self.assertEqual((sub['key'], sub['check']['pieces']), ('apply_all', places[1:]))

    def test_modifiers_are_taught_and_stay_live(self):
        rec = {'steps': [
            {'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': 'Block', 'props': {}},
            {'op': 'mesh.primitive_cylinder_add', 'mode': 'OBJECT', 'object': 'Piston', 'props': {}},
            {'op': 'object.modifier_add', 'mode': 'OBJECT', 'object': 'Piston', 'props': {'type': 'ARRAY'},
             'modifier': {'name': 'Array', 'type': 'ARRAY', 'settings': {'count': 2}}},
            {'op': 'modifier.settings', 'mode': 'OBJECT', 'object': 'Piston', 'modifier': {'name': 'Array', 'type': 'ARRAY'},
             'props': {'count': 4, 'use_relative_offset': False, 'constant_offset_displace': [0.0, 1.0, 0.0],
                       'show_in_editmode': False}},
            {'op': 'object.modifier_add', 'mode': 'OBJECT', 'object': 'Piston', 'props': {'type': 'MIRROR'},
             'modifier': {'name': 'Mirror', 'type': 'MIRROR', 'settings': {}}},
            {'op': 'modifier.settings', 'mode': 'OBJECT', 'object': 'Piston', 'modifier': {'name': 'Mirror', 'type': 'MIRROR'},
             'props': {'mirror_object': 'Block'}},
            {'op': 'object.subdivision_set', 'mode': 'OBJECT', 'object': 'Block', 'props': {'level': 2}},
            {'op': 'object.modifier_apply', 'mode': 'OBJECT', 'object': 'Piston', 'props': {'modifier': 'Mirror'}}]}
        parts, report, _ = RL.convert(rec)
        self.assertEqual(report, {'Block': 'taught', 'Piston': 'taught'})
        st = parts['Piston']
        self.assertEqual([s['operator'] for s in st], ['object.primitive_add', 'object.modifier_add', 'object.modifier_set',
                                                      'object.modifier_add', 'object.modifier_set', 'object.modifier_apply'])
        # only fields the player teaches; the other part by its id
        self.assertEqual(st[2]['args']['settings'], {'count': 4, 'use_relative_offset': False,
                                                     'constant_offset_displace': [0.0, 1.0, 0.0]})
        self.assertEqual(st[4]['args']['settings'], {'mirror_object': {'part': 'p1'}})
        self.assertEqual(parts['Block'][1]['args'], {'type': 'SUBSURF', 'name': 'Subdivision', 'settings': {'levels': 2}})
        schema.validate_spec({'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': parts['Block'] + st})
        # the player says what to click and what to type
        places = [{'id': 'p1', 'part': 'Block', 'count': 8, 'lo': [-1] * 3, 'hi': [1] * 3},
                  {'id': 'p2', 'part': 'Piston', 'count': 64, 'lo': [-1] * 3, 'hi': [1] * 3}]
        add = A.object_actions({**st[1], 'placements': places}, mm=1000)
        self.assertIn('Add Modifier  ▸  Generate  ▸  Array (Legacy)', add[0]['label'])
        mset = A.object_actions({**st[2], 'placements': places}, mm=1000)
        self.assertEqual(mset[0]['label'], 'Modifier panel  ▸  Count 4  ·  Relative Offset off  ·  Constant Offset Distance 0, 1000, 0 mm')
        self.assertIn('Mirror Object Block', A.object_actions({**st[4], 'placements': places}, mm=1000)[0]['label'])

    def test_turned_copy_of_a_part_with_modifiers_is_taught(self):
        # Radial engine (2026-12-20): Shift+D, right-click (the copy stays put), R Y 120, G X, G Z.
        # The recorder logs the copied modifiers before the copy itself.
        rec = {'steps': [
            {'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': 'Cylinder', 'props': {}},
            {'op': 'object.modifier_add', 'mode': 'OBJECT', 'object': 'Cylinder', 'props': {'type': 'BEVEL'},
             'modifier': {'name': 'Bevel', 'type': 'BEVEL', 'settings': {}}},
            {'op': 'object.modifier_add', 'mode': 'OBJECT', 'object': 'Cylinder2', 'props': {'type': 'BEVEL'}},
            {'op': 'object.duplicate_move', 'mode': 'OBJECT', 'object': 'Cylinder2', 'source': 'Cylinder', 'props': {},
             'macros': [{'op': 'object.duplicate', 'props': {}},
                        {'op': 'transform.translate', 'props': {'orient_matrix': [[0, 0, 0], [0, 0, 0], [0, 0, 0]]}}]},
            {'op': 'transform.rotate', 'mode': 'OBJECT', 'object': 'Cylinder2', 'props': {'value': 2.094395, 'orient_axis': 'Y'}},
            {'op': 'transform.translate', 'mode': 'OBJECT', 'object': 'Cylinder2', 'props': {'value': [29.6, 0, 0]}}]}
        parts, report, _ = RL.convert(rec)
        self.assertEqual(report, {'Cylinder': 'taught', 'Cylinder2': 'taught'})
        st = parts['Cylinder2']
        self.assertEqual([s['operator'] for s in st], ['object.duplicate', 'object.transform', 'object.transform'])
        self.assertEqual(st[0]['args']['value'], [0.0, 0.0, 0.0])
        # a copy moved along a turned view is still refused
        moved = copy.deepcopy(rec)
        moved['steps'][3]['macros'][1]['props'] = {'value': [1, 0, 0], 'orient_matrix': [[0, 1, 0], [1, 0, 0], [0, 0, 1]]}
        self.assertIn('turned view', RL.convert(moved)[1]['Cylinder2'])

    def test_edges_can_be_picked_by_where_they_lie(self):
        mesh = {'v': [0, 0, 0, 4, 0, 0, 4, 2, 0], 'e': [0, 1, 1, 2, 2, 0]}
        sel = {'indices': [1], 'mode': 'EDGE'}
        found = RL._edges_by_place(sel, mesh, [4, 1, 0])
        self.assertEqual(found, {'edges_on': [[[4, 0, 0], [4, 2, 0]]]})
        self.assertTrue(schema.valid_selector(found))
        self.assertEqual(RL._edges_by_place(sel, mesh, [9, 1, 0]), sel)      # not in the scene's own coordinates
        self.assertEqual(RL._edges_by_place('all_edges', mesh, [4, 1, 0]), 'all_edges')

    def test_a_file_of_several_parts(self):
        steps = [{'id': 'g1:given', 'object': 'g1', 'part': 'Body', 'operator': 'object.part_given', 'args': {}},
                 {'id': 'p1:1', 'object': 'p1', 'part': 'Leg', 'operator': 'object.primitive_add', 'args': {}},
                 {'id': 'p2:1', 'object': 'p2', 'part': 'Leg disc', 'operator': 'object.primitive_add', 'args': {}},
                 {'id': 'p1:2', 'object': 'p1', 'part': 'Leg', 'operator': 'object.join', 'args': {'parts': ['p2']}},
                 {'id': 'p3:1', 'object': 'p3', 'part': 'Leg.001', 'operator': 'object.duplicate', 'args': {'source': 'p1'}}]
        groups = [{'title': 'Body', 'why': 'In place already.', 'parts': ['Body']}, {'title': 'Leg', 'why': '', 'parts': ['Leg', 'Leg disc', 'Leg.001']}]
        found = RL.part_chapters(steps, groups)
        self.assertEqual([(c['title'], c['step_ids']) for c in found], [('Body', ['g1:given']), ('Leg', ['p1:1', 'p2:1', 'p1:2', 'p3:1'])])
        self.assertEqual(found[0]['reasoning'], 'This is the body. In place already.')
        self.assertEqual(RL.with_joined(steps, ['Leg', 'Leg.001']), ['Leg', 'Leg.001', 'Leg disc'])     # gone at the end, but it may be the wrong one

    def test_the_studio_names_the_parts_of_a_step_file(self):
        step = lambda ident, ob, part, op, args, title: {'id': ident, 'object': ob, 'part': part, 'group': part, 'operator': op, 'args': args, 'title': title, 'mode': 'OBJECT'}
        lesson = {'groups': [{'title': 'Piede', 'parts': ['Piede']}, {'title': 'MG90 v2', 'parts': ['MG90 v2', 'MG90 v2 hole']}], 'steps': [
            step('g1:given', 'g1', 'Piede', 'object.part_given', {}, 'Finished: Piede'),
            step('p1:1', 'p1', 'MG90 v2', 'object.primitive_add', {}, 'Add the MG90 v2'), step('p2:1', 'p2', 'MG90 v2 hole', 'object.primitive_add', {}, 'Add the MG90 v2 hole'),
            step('p1:2', 'p1', 'MG90 v2', 'object.modifier_add', {'name': 'MG90 v2 hole'}, 'Cut the MG90 v2 hole')]}
        outline = {'assemblies': [{'title': 'Foot', 'why': 'I would draw its side first.', 'parts': ['Piede']}, {'title': 'Servo', 'why': 'It moves the leg.', 'parts': ['MG90 v2', 'MG90 v2 hole']}]}
        got = RL.author_lesson(lesson, outline)
        self.assertEqual({s['part'] for s in got['steps']}, {'Foot', 'Servo', 'Servo hole'})
        cut = next(s for s in got['steps'] if s['id'] == 'p1:2')
        self.assertEqual((cut['title'], cut['args']['name']), ('Cut the Servo hole', 'Servo hole'))
        self.assertEqual(got['decisions'][0]['reasoning'], 'I would draw its side first. It is in place already, in blue.')
        self.assertEqual(RL.author_lesson(lesson, outline, draft=True)['steps'][1]['part'], 'MG90 v2')      # the Studio still finds its own parts

    def test_every_other_face_is_not_select_all(self):
        # Gear teeth (2026-12-20): every other side face touches every point of the cylinder.
        rec = {'reselected': True, 'select_mode': ['FACE'], 'before': {'all': True, 'all_faces': False, 'faces': 3},
               'before_indices': {'faces': [0, 2, 4]}}
        self.assertEqual(RL._selector(rec, False), {'indices': [0, 2, 4], 'mode': 'FACE'})
        rec['before']['all_faces'] = True
        self.assertEqual(RL._selector(rec, False), 'all_faces')
        del rec['before']['all_faces']           # older recordings
        self.assertEqual(RL._selector(rec, False), 'all_faces')

    def test_ctrl_b_keeps_blenders_one_segment(self):
        # Standby engine (2026-12-20): Ctrl+B records only the offset; the player's fallback is 3 segments.
        st = RL._edit_step({'op': 'mesh.bevel', 'props': {'offset': 5.0}}, {})
        self.assertEqual(st['args'], {'offset': 5.0, 'segments': 1})
        st = RL._edit_step({'op': 'mesh.bevel', 'props': {'offset': 5.0, 'segments': 5}}, {})
        self.assertEqual(st['args']['segments'], 5)

    def test_untouched_start_objects_are_left_out(self):
        # The default cube, there before recording and never changed, is not part of the work.
        self.assertEqual(RL.scene_parts(['Pulley'], ['Cube', 'Pulley', 'Imported'], {'Cube': {}}),
                         ['Pulley', 'Imported'])
        # A start object the author did change stays (given).
        self.assertEqual(RL.scene_parts(['Cube'], ['Cube'], {'Cube': {}}), ['Cube'])

    def test_part_made_from_the_default_cube_is_taught(self):
        rec = {'steps': [{'op': 'transform.resize', 'mode': 'EDIT', 'object': 'Block', 'reselected': True,
                          'select_mode': ['VERT'], 'props': {'value': [1.5, 1, 1]},
                          'before': {'verts': 8, 'faces': 6, 'all': True,
                                     'bounds': [[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]]}}]}
        parts, report, _ = RL.convert(rec, start={'Cube'})
        self.assertEqual(report, {'Block': 'taught'})
        self.assertEqual(parts['Block'][0]['select'], 'all_verts')
        self.assertTrue(parts['Block'][0]['from_default_cube'])

    def test_the_default_cube_is_known_when_only_one_face_is_picked(self):
        # Extrude on one face is how most people begin (2027-01-01): every step of the part was left out.
        rec = {'mode': 'EDIT', 'before': {'verts': 4, 'faces': 1, 'bounds': [[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]]}}
        self.assertTrue(RL._default_cube(rec, {'v': [1.0] * 24}))
        self.assertFalse(RL._default_cube(rec, {'v': [1.0] * 36}))

    def test_a_loop_cut_is_found_by_its_new_points(self):
        # The recording keeps the picked edges only, so Blender's edge number meant another one.
        before = {'v': [0, 0, 0, 2, 0, 0, 2, 4, 0, 0, 4, 0], 't': [0, 1, 2, 0, 2, 3], 'e': [0, 1]}
        after = {'v': before['v'] + [2, 1, 0, 0, 1, 0]}
        self.assertEqual(RL._cut_edge(before, after, 0), [2, 2, 0])

    def test_design_stages_whole_model_first(self):
        def st(i, ob, op='object.transform', mode='OBJECT', **kw):
            return dict({'id': i, 'object': ob, 'part': ob.upper(), 'operator': op, 'mode': mode, 'tool': 'T', 'args': {}}, **kw)
        steps = [st('b1', 'b', 'object.primitive_add'), st('b2', 'b', 'mesh.extrude_region_move', 'EDIT_MESH'),
                 st('s1', 's', 'object.primitive_add'), st('s2', 's'),                      # a small part
                 st('h1', 'h', 'object.primitive_add'), st('h2', 'h', 'mesh.inset', 'EDIT_MESH'),
                 st('c1', 'c', 'object.duplicate', args={'source': 'h'}),                  # a copy of h as it is now
                 st('h3', 'h', 'mesh.bevel', 'EDIT_MESH'),
                 st('g1', 'g', 'object.part_given')]
        sizes = {'b': .7, 'h': .5, 'c': .5, 's': .05}
        out = RL.design_order(steps, sizes, [{'title': 'Block', 'first': 'B'}, {'title': 'Head', 'first': 'H'}])
        ids = [x['id'] for x in out]
        self.assertEqual(ids, ['b1', 'h1', 'b2', 'h2', 'c1', 's1', 's2', 'h3', 'g1'])
        self.assertLess(ids.index('c1'), ids.index('h3'))       # the copy still comes before the source's bevel
        self.assertEqual([x['stage'] for x in out], sorted(x['stage'] for x in out))
        chs = RL.stage_chapters(out, [{'title': 'Block', 'first': 'B'}, {'title': 'Head', 'first': 'H'}])
        self.assertEqual([c['title'] for c in chs][:3], ['Layout · Block', 'Layout · Head', 'Main forms · Block'])
        self.assertTrue(chs[0]['script'][0]['speech'].startswith('Stage 1 of 5: Layout.'))
        self.assertTrue(all('stage' not in x and 'section' not in x for x in out))

    def test_subassemblies_group_by_group(self):
        # user decision 2026-12-19: a recorded model is taught one subassembly at a time (like a kit)
        def st(i, ob, op='object.transform', **kw):
            return dict({'id': i, 'object': ob, 'part': ob.upper(), 'operator': op, 'mode': 'OBJECT', 'tool': 'T', 'args': {}}, **kw)
        steps = [st('b1', 'b', 'object.primitive_add'), st('f1', 'f', 'object.primitive_add'),
                 st('c1', 'c', 'object.primitive_add', args={'settings': {'Mirror Object': {'part': 'b'}}}),
                 st('b2', 'b', 'object.modifier_set', args={'settings': {'Object': {'part': 'c'}}}),     # Boolean with cutter c
                 st('r1', 'r', 'object.primitive_add'), st('f2', 'f', 'mesh.bevel')]
        reply = {'assemblies': [{'title': 'Engine block', 'why': 'The block and its bores.', 'parts': ['B', 'C', 'Ghost']},
                                {'title': 'Crank train', 'why': '', 'parts': ['R', 'B']}]}
        names = ['B', 'F', 'C', 'R']
        asm = RL.normalize_assemblies(reply, names)['assemblies']
        self.assertEqual([a['parts'] for a in asm], [['B', 'F', 'C'], ['R']])      # F left out: follows B
        asm = [{'title': 'Engine block', 'why': 'The block and its bores.', 'parts': ['B', 'C']},
               {'title': 'Crank train', 'why': '', 'parts': ['R']}, {'title': 'Cooling', 'why': '', 'parts': ['F']}]
        out = RL.assembly_order(steps, asm)
        self.assertEqual([x['id'] for x in out], ['b1', 'c1', 'b2', 'r1', 'f1', 'f2'])
        chs = RL.assembly_chapters(out, asm)
        self.assertEqual([(c['title'], c['step_ids']) for c in chs],
                         [('Engine block', ['b1', 'c1', 'b2']), ('Crank train', ['r1']), ('Cooling', ['f1', 'f2'])])
        self.assertEqual(chs[0]['script'][0]['speech'], 'Engine block. The block and its bores.')
        self.assertTrue(all(c['source'] == 'ai-inferred' for c in chs) and all('group_index' not in x for x in out))
        self.assertEqual(RL.normalize_assemblies(dict(reply, model='  V8   engine '), names)['model'], 'V8 engine')   # the model's name for the title
        self.assertNotIn('model', RL.normalize_assemblies(reply, names))

    def test_blender_lesson_is_what_the_author_exported(self):
        # user decision 2026-12-23: the AI groups once, in the Studio; the Blender lesson only applies the
        # author's outline and step texts, keyed by the recorded action each step comes from
        src = (ROOT / 'tools/f3d_replay/recording_to_lesson.py').read_text()
        for gone in ('urllib', 'generativelanguage', 'GEMINI', 'ASSEMBLY_PROMPT'):
            self.assertNotIn(gone, src)
        steps = [{'id': 'a:add', 'rec': 1, 'object': 'a', 'part': 'A', 'operator': 'object.primitive_add', 'title': 'Add a Cube', 'tool': 'T'},
                 {'id': 'b:add', 'rec': 2, 'object': 'b', 'part': 'B', 'operator': 'object.primitive_add', 'title': 'Add a Cube', 'tool': 'T'},
                 {'id': 'b:2', 'rec': 3, 'object': 'b', 'part': 'B', 'operator': 'object.modifier_set', 'args': {'name': 'Bevel'}, 'title': 'Bevel', 'tool': 'T'},
                 {'id': 'a:2', 'rec': 4, 'object': 'a', 'part': 'A', 'operator': 'object.transform', 'title': 'Move', 'tool': 'T'}]
        lesson = {'title': 'rec', 'steps': steps}
        outline = {'model': 'Duck', 'assemblies': [{'title': 'Body', 'why': 'The shell.', 'parts': ['B', 'A'],
                   'sections': [{'title': 'Round the base', 'parts': ['B']}, {'title': 'Place the lid', 'parts': ['A']}]}]}
        out = RL.author_lesson(lesson, outline, {'4': {'title': 'Slide the lid  back', 'how': 'Press G, then Y.'},
                                                 'mod:B:Bevel': {'why': 'Soft edges print cleaner.'}, '99': {'title': 'x'}})
        self.assertEqual([x['id'] for x in out['steps']], ['b:add', 'b:2', 'a:add', 'a:2'])
        self.assertEqual(out['title'], 'Duck')
        self.assertEqual([x['title'] for x in out['decisions'][0]['sections']], ['Round the base', 'Place the lid'])
        d = out['decisions'][0]                                       # renamed and described in the Studio
        self.assertEqual(d['title'], 'Body')
        recap = d['script'][-1]                                       # a recap as the chapter ends (2026-12-23)
        self.assertEqual((recap['step_id'], recap['phase'], recap['confirm']), (d['step_ids'][-1], 'WHY', False))
        self.assertEqual(recap['speech'], 'That finishes the body: B, A. The model is complete.')
        self.assertEqual(RL.chapter_recap('Valves', ['ValvePlate', 'CenterDisk2', 'ECU'], None),
                         'That finishes the valves: valve plate, center disk 2, ECU. The model is complete.')
        self.assertEqual(RL.chapter_recap('Main chassis', ['Main chassis', 'Main chassis lower body', 'Main chassis corner holes'], 'Feet'),
                         'That finishes the main chassis: lower body, corner holes. Next: Feet.')
        self.assertEqual(RL.chapter_recap('Battery', ['Battery'], None), 'That finishes the battery. The model is complete.')
        from native_tutorial.tutorial.runtime import teaching
        teaching.validate_script(d)
        self.assertTrue(d['reasoning'].startswith('The shell.') and 'The shell.' in d['script'][0]['speech'])
        self.assertEqual((out['steps'][3]['title'], out['steps'][3]['how']), ('Slide the lid back', 'Press G, then Y.'))
        self.assertEqual(out['steps'][1]['why'], 'Soft edges print cleaner.')
        self.assertEqual(lesson['steps'][0]['id'], 'a:add')          # the input is not changed
        self.assertEqual([{k: v for k, v in s.items() if k != 'skill'} for s in RL.author_lesson(lesson)['steps']], steps)  # nothing from the author: as recorded, and marked with its skill
        # What the Studio exports, Blender accepts (user report 2026-12-25): a reason says whose it is, and no text is too long.
        step = RL.author_lesson(lesson, None, {'4': {'why': 'So it fits. ' * 80, 'why_source': 'author-written'}, '1': {'why': 'It is wide.'}})['steps']
        mine = {s['rec']: s for s in step if s.get('why')}
        self.assertEqual({k: s['why_source'] for k, s in mine.items()}, {4: 'author-written', 1: 'ai-inferred'})
        self.assertLessEqual(len(mine[4]['why']), 500)

    def test_studio_blender_view_is_screened_in_a_throwaway_session(self):
        # user decision 2026-12-23: the Studio's left player shows the real Blender window while the
        # teacher shows each step; the capture runs the installed player in its own temporary profile
        src = (ROOT / 'tools/f3d_replay/capture_view.py').read_text()
        for never in ('save_mainfile', 'save_as_mainfile', 'wm.save', 'userpref'):
            self.assertNotIn(never, src)
        self.assertIn('_jump_to_step(k, "OPERATE")', src)
        # user choice 2026-12-23: one Blender stays open between requests; every screen starts from the
        # fresh session's view, and a lesson is opened again only when it changed
        self.assertIn('restore_view(area, st["view"])', src)
        self.assertIn('if job["sig"] != st["sig"]', src)
        srv = (ROOT / 'tools/f3d_replay/server.py').read_text()
        self.assertIn('"--serve"', srv)
        self.assertIn('if not self.proc or self.proc.poll() is not None:', srv)     # restarted when it exits
        sys.path.insert(0, str(ROOT / 'tools/f3d_replay'))
        import server
        server.PROFILE = ''
        with self.assertRaises(RuntimeError):
            server.run_view({'lesson': {'steps': []}, 'keys': ['1']})

    def test_sections_named_like_video_chapters(self):
        # user decision 2026-12-23: each group is cut into sections of about 10-20 steps, each named
        # by the result a learner sees (verb + result), like the chapters of a YouTube modeling video
        reply = {'assemblies': [{'title': 'Body', 'why': '', 'parts': ['A', 'B', 'C', 'D'],
                                 'sections': [{'title': 'Hollow the  cavity', 'parts': ['C', 'A', 'Ghost']},
                                              {'title': '', 'parts': ['D']}, {'title': 'Drill the holes', 'parts': ['D', 'A']}, 'x']}]}
        a = RL.normalize_assemblies(reply, ['A', 'B', 'C', 'D'])['assemblies'][0]
        self.assertEqual(a['sections'], [{'title': 'Hollow the cavity', 'parts': ['C', 'A', 'B']},   # B follows A
                                         {'title': 'Drill the holes', 'parts': ['D']}])
        self.assertEqual(a['parts'], ['C', 'A', 'B', 'D'])                  # the group follows its sections
        plain = RL.normalize_assemblies({'assemblies': [{'title': 'Body', 'parts': ['A']}]}, ['A'])['assemblies'][0]
        self.assertNotIn('sections', plain)                                  # no sections: as before
        steps = [{'id': i, 'part': p, 'operator': 'object.transform', 'tool': 'T', 'group_index': 0}
                 for i, p in (('c1', 'C'), ('a1', 'A'), ('b1', 'B'), ('d1', 'D'), ('c2', 'C'), ('d2', 'D'))]
        ch = RL.assembly_chapters(steps, [a])[0]
        self.assertEqual([(x['title'], x['step_ids']) for x in ch['sections']],     # c2 comes back: stays in the section before it
                         [('Hollow the cavity', ['c1', 'a1', 'b1']), ('Drill the holes', ['d1', 'c2', 'd2'])])

    def test_project_card_pictures_build_up_the_whole_model(self):
        src = (Path(__file__).parent.parent / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        body = src[src.index('def _thumb_triangles'):src.index('def _step_thumb')]
        self.assertIn('latest(index+1)', body)       # every part so far, not the step's part alone
        self.assertIn('latest(len(steps))', body)    # one framing: the finished model
        self.assertIn('_thumb_triangles(S[\'lesson\'],index)', src)

    def test_finished_parts_are_dashed(self):
        from native_tutorial.tutorial import engine
        d = engine.dashed([[0, 0, 0], [1, 0, 0]], .2).reshape(-1, 2, 3)
        self.assertEqual(len(d), 3)                       # dash, gap, dash, gap, dash
        self.assertAlmostEqual(float(d[0, 0, 0]), 0.0)
        self.assertAlmostEqual(float(d[-1, 1, 0]), 1.0)   # both ends kept
        self.assertTrue(all(b[0] < c[0] for (_, b), (c, _) in zip(d[:-1], d[1:])))   # gaps between
        self.assertEqual(len(engine.dashed([[0, 0, 0], [100, 0, 0]], .01, most=60).reshape(-1, 2, 3)), 60)

    def test_step_on_another_part_says_which(self):
        from native_tutorial.tutorial import engine
        fr = lambda x: {'vertices': [[x, 0, 0], [x + 1, 1, 1]]}
        lesson = {'project': {'name': 'V8'}, 'steps': [
            {'object': 'a', 'part': 'Block', 'operator': 'object.primitive_add', 'frames': [fr(0)]},
            {'object': 'b', 'part': 'Head', 'operator': 'object.primitive_add', 'frames': [fr(5)]},
            {'object': 'a', 'part': 'Block', 'operator': 'mesh.inset', 'mode': 'EDIT_MESH', 'frames': [fr(0)]},
            {'object': 'a', 'part': 'Block', 'operator': 'mesh.bevel', 'mode': 'EDIT_MESH', 'frames': [fr(0)]},
            {'object': 'b', 'part': 'Head', 'operator': 'object.transform', 'frames': [fr(5)]}]}
        engine.mark_part_switches(lesson)
        sw = [st.get('part_switch') for st in lesson['steps']]
        self.assertEqual([x and x['part'] for x in sw], [None, None, 'Block', None, 'Head'])
        self.assertEqual(sw[2]['lo'], [0, 0, 0])
        self.assertEqual(sw[4]['hi'], [6, 1, 1])

    def test_index_selector_is_checked(self):
        self.assertTrue(schema.valid_selector({'indices': [0, 3], 'mode': 'EDGE'}))
        self.assertFalse(schema.valid_selector({'indices': [], 'mode': 'EDGE'}))
        self.assertFalse(schema.valid_selector({'indices': [1.5], 'mode': 'FACE'}))
        self.assertFalse(schema.valid_selector({'indices': [1], 'mode': 'POINT'}))

    def test_recorded_object_actions(self):
        place = {'id': 'p1', 'part': 'Pulley', 'count': 32, 'lo': [0, 0, 0], 'hi': [1, 1, 1]}
        add = {'mode': 'OBJECT', 'operator': 'object.primitive_add', 'object': 'p1', 'placements': [place],
               'args': {'kind': 'cylinder', 'params': {'vertices': 16, 'depth': 0.2}, 'location': [0, 0, 0],
                        'rotation': [0, 0, 0]}}
        subs = A.sub_actions(add, 1000.0)
        self.assertEqual([s['key'] for s in subs], ['add', 'part_place'])
        self.assertEqual(subs[0]['check'], {'type': 'obj_added', 'count': 32, 'objects': 1, 'kind': 'cylinder',
                                            'shape': {'vertices': 16, 'radius': 1., 'depth': .2}, 'location': [0, 0, 0]})
        self.assertEqual(subs[1]['fields'], [('Vertices', '16'), ('Radius', '1000 mm'), ('Depth', '200 mm')])
        scale = {'mode': 'OBJECT', 'operator': 'object.transform', 'object': 'p1', 'placements': [place],
                 'args': {'transform': 'resize', 'value': [1, 1, 0.1], 'orient_axis': 'Z', 'location': [0, 0, 0]}}
        s = A.sub_actions(scale, 1000.0)[0]
        self.assertEqual((s['keycap'], s['check']['type']), ('S', 'obj_at'))
        self.assertIn('type Z 0.1', s['label'])
        turn = dict(scale, args={'transform': 'rotate', 'value': math.pi / 2, 'orient_axis': 'X', 'location': [0, 0, 0]})
        self.assertIn('type X 90', A.sub_actions(turn)[0]['label'])
        move = dict(scale, args={'transform': 'translate', 'value': [0, -2.4, 0], 'orient_axis': 'Z', 'location': [0, 0, 0]})
        self.assertIn('type Y -2400 mm', A.sub_actions(move, 1000.0)[0]['label'])

    def test_empty_start_scene(self):
        self.assertEqual(VL.start_state('empty', []), 'match')
        self.assertEqual(VL.start_state('empty', [(2, 2, 2)], fresh=[False]), 'start_clear')
        self.assertEqual(VL.start_state('empty', [(2, 2, 2)], 'EDIT'), 'start_mode')
        schema.validate_spec({'format': schema.FORMAT, 'base': {'kind': 'empty'}, 'steps': [
            {'id': 'a', 'operator': 'object.primitive_add', 'mode': 'OBJECT', 'select': 'none', 'object': 'p1',
             'args': {'kind': 'cube', 'params': {}, 'location': [0, 0, 0], 'rotation': [0, 0, 0]}}]})


class MergedMoveTests(unittest.TestCase):
    """S X, S Y, S Z on one part are one step (user decision 2026-12-23): in the
    Studio, in the Blender lesson and in the player, each move still ticked."""
    def _rec(self, op, value, ob='Bolt', **props):
        return {'op': op, 'mode': 'OBJECT', 'object': ob, 'props': {'value': value, **props}}

    def test_merge_rule(self):
        steps = [dict(r, seq=k) for k, r in enumerate([
            {'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': 'Bolt', 'props': {}},
            self._rec('transform.resize', [2, 1, 1]), self._rec('transform.resize', [1, 3, 1]),
            self._rec('transform.resize', [1, 1, 4]),
            self._rec('transform.rotate', 0.5, orient_axis='X'), self._rec('transform.rotate', 0.25, orient_axis='Y'),
            self._rec('transform.translate', [1, 0, 0]), self._rec('transform.translate', [0, 2, 0], ob='Nut'),
            self._rec('transform.translate', [0, 0, 3], ob='Nut')])]
        out = RL.merge_moves(steps)
        self.assertEqual([s['op'] for s in out], ['mesh.primitive_cube_add', 'transform.resize', 'transform.rotate',
                                                  'transform.rotate', 'transform.translate', 'transform.translate'])
        size = out[1]
        self.assertEqual(size['props']['value'], [2, 3, 4])        # scales multiply
        self.assertEqual((size['seq'], size['seqs'], len(size['moves'])), (1, [1, 2, 3], 3))
        self.assertEqual(out[5]['props']['value'], [0, 2, 3])     # moves add; another part never joins
        self.assertNotIn('moves', out[2])                          # turns about different axes stay apart

    def test_lesson_step_and_player_actions(self):
        from native_tutorial.tutorial.modules.modeling_action.actions import object_actions
        rec = {'steps': [{'op': 'mesh.primitive_cube_add', 'mode': 'OBJECT', 'object': 'Bolt', 'props': {}},
                         self._rec('transform.resize', [2, 1, 1]), self._rec('transform.resize', [1, 3, 1])]}
        parts, _, _ = RL.convert(rec)
        step = parts['Bolt'][1]
        self.assertEqual(step['args']['moves'], [{'transform': 'resize', 'value': [2, 1, 1], 'orient_axis': 'Z'},
                                                 {'transform': 'resize', 'value': [1, 3, 1], 'orient_axis': 'Z'}])
        place = lambda hi: {'id': step['object'], 'part': 'Bolt', 'count': 8, 'lo': [0, 0, 0], 'hi': hi}
        compiled = dict(step, placements=[place([2, 3, 1])], stages=[place([2, 1, 1]), place([2, 3, 1])])
        acts = object_actions(compiled)
        self.assertEqual([a['key'] for a in acts], ['obj_resize', 'obj_resize:2'])
        self.assertIn('X 2', acts[0]['label']);self.assertIn('Y 3', acts[1]['label'])
        # the first move stays ticked after the second one: either place counts
        self.assertEqual(acts[0]['check']['places'], compiled['stages'])
        self.assertEqual(acts[1]['check']['places'], compiled['stages'][1:])

    def test_schema_accepts_moves_only_of_the_same_kind(self):
        base = {'id': 'p1:2', 'operator': 'object.transform', 'mode': 'OBJECT', 'object': 'p1', 'select': 'none',
                'args': {'transform': 'resize', 'value': [2, 3, 1], 'orient_axis': 'Z', 'location': [0, 0, 0],
                         'moves': [{'transform': 'resize', 'value': [2, 1, 1], 'orient_axis': 'Z'},
                                   {'transform': 'resize', 'value': [1, 3, 1], 'orient_axis': 'Z'}]}}
        schema._validate_object_step(base, 'p1:2')
        bad = json.loads(json.dumps(base));bad['args']['moves'][1]['transform'] = 'translate'
        with self.assertRaises(ValueError):
            schema._validate_object_step(bad, 'p1:2')


class TeacherReferenceTests(unittest.TestCase):
    """The teacher's finished parts are drawn by their real edges (2026-12-18)."""

    def test_cube_draws_all_twelve_edges(self):
        from native_tutorial.tutorial import timeline
        v = [[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)]
        faces = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
        self.assertEqual(len(timeline.feature_edges({'vertices': v, 'faces': faces})), 24)

    def test_cylinder_sides_draw_no_lines(self):
        from native_tutorial.tutorial import timeline
        n = 32
        v = [[math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), z] for z in (0, 1) for i in range(n)]
        sides = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        faces = sides + [list(range(n))[::-1], list(range(n, 2 * n))]
        edges = timeline.feature_edges({'vertices': v, 'faces': faces})
        self.assertEqual(len(edges) // 2, 2 * n)      # the two rims only


def _adapter_functions(*names):
    """Pure helpers of blender_adapter.py, run without Blender."""
    import ast
    import re
    src = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
    tree = ast.parse(src)
    scope = {'re': re, 'math': math}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', '') in ('AID_SPEECH', 'AID_ORDER') for t in node.targets):
            exec(ast.get_source_segment(src, node), scope)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            exec(ast.get_source_segment(src, node), scope)
    return scope


class HierarchyAndAidTests(unittest.TestCase):
    """Group -> part -> small steps, and the teacher's labelled aids (user request 2026-12-20)."""

    def test_a_step_that_picks_another_part_measures_from_that_part(self):
        # V8 walkthrough 2026-12-23: after Head, the learner picks the Supercharger and scales it
        # to 0.35 in X; the check measured from the Head's box (factor 0.42) and never ticked.
        sc = _adapter_functions('_refresh_op_ref')
        seen = iter([{'obj': 'Head', 'count': 40, 'sel_lo': [-.8, 0, 0], 'sel_hi': [.8, 1, 1]},
                     {'obj': 'Supercharger', 'count': 8, 'sel_lo': [-1, -1, -1], 'sel_hi': [1, 1, 1]},
                     {'obj': 'Supercharger', 'count': 8, 'sel_lo': [-.5, -1, -1], 'sel_hi': [.5, 1, 1]}])
        sc.update(S={}, _learner_parts=lambda: next(seen))
        for _ in range(3):sc['_refresh_op_ref'](7)
        self.assertEqual(sc['S']['op_ref'][7]['obj'], 'Supercharger')
        self.assertEqual(sc['S']['op_ref'][7]['sel_lo'], [-.5, -1, -1])     # same part, same count: the selection follows

    def test_whole_model_ghost_shows_parts_still_to_come(self):
        # User request 2026-12-23: the finished model as a faint ghost from the first step.
        f = _adapter_functions('future_parts')['future_parts']
        fr = [{'vertices': []}]
        steps = [{'object': 'A', 'frames': fr}, {'object': 'A', 'frames': fr}, {'object': 'B', 'frames': fr},
                 {'object': 'C', 'frames': fr}, {'object': 'C', 'frames': fr}, {'object': 'B', 'frames': fr}]
        lesson = {'steps': steps}
        self.assertEqual(f(lesson, 0), {'B': 5, 'C': 4})      # B's finished shape is its last step
        self.assertEqual(f(lesson, 2), {'C': 4})              # A is built: drawn as a finished part instead
        self.assertEqual(f(lesson, 3), {})                    # B was started, so it is a part so far
        a = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        body = a[a.index('def _draw_references'):a.index('_GHOST_CACHE={}')]
        self.assertIn('_future_references(p)', body)
        clear = _adapter_functions('future_alpha')
        clear['FUTURE_EDGE'] = (1, 1, 1, .12)                  # close to a small part, other chapters' lines go (2026-12-25)
        self.assertAlmostEqual(clear['future_alpha'](10, 10, False), .12)
        self.assertEqual(clear['future_alpha'](1, 10, False), 0)
        self.assertAlmostEqual(clear['future_alpha'](1, 10, True), .06)
        self.assertNotIn('bpy.ops', body)                      # drawn only

    def test_multi_part_teacher_is_traced_in_place(self):
        # Elmer engines (2026-12-20): the dashed teacher model moved with the selected part.
        t = (ROOT / 'src/native_tutorial/tutorial/runtime/teacher.py').read_text()
        a = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("if world:return Vector((0,0,0))", t)
        self.assertIn("learner_origin(self.scene,self.offset,self.world)", t)
        self.assertEqual(a.count("TEACHER.world=bool(S['lesson'].get('project'))"), 2)
        self.assertIn("learner_origin(TEACHER.scene,TEACHER.offset,TEACHER.world)", a)

    def test_teacher_caption_keeps_clear_of_turn_card(self):
        clear = _adapter_functions('_clear_of')['_clear_of']
        card = (400, 24, 600, 120)                       # bottom-centre turn card
        self.assertEqual(clear(None, 100, 50, 300, 44, 1600, 1000, 10), (100, 50))
        self.assertEqual(clear(card, 20, 300, 300, 44, 1600, 1000, 10), (20, 300))   # already clear
        x, y = clear(card, 250, 60, 300, 44, 1600, 1000, 10)                       # half under the card
        self.assertEqual((x, y), (250, 154))
        x, y = clear((400, 24, 600, 960), 250, 60, 300, 44, 1600, 1000, 10)       # no room above: beside it
        self.assertLessEqual(x + 300, 400)

    def test_pick_hand_and_spotlight_go_to_the_part_to_click(self):
        # V4 playthrough (2026-12-21): "Click the Bearing" pointed at empty floor.
        f = _adapter_functions('_place_centre', '_place_corners')
        place = {'lo': [0, -2, 4], 'hi': [2, 2, 10]}
        self.assertEqual(f['_place_centre'](place), [1, 0, 7])
        self.assertEqual(len(f['_place_corners'](place)), 8)
        a = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("pick=(fix or {}).get('place') or _pick_place(step,sub['key'])", a)
        self.assertIn("pick_hole=_screen_box(project,_place_corners(pick))", a)
        self.assertIn("pts=[m@Vector(c) for c in _place_corners(place)]", a)       # learner turn: only it stays bright
        self.assertIn("_dim_except(region.width,region.height,pick_hole,PICK_DIM)", a)
        # Modifier actions: toward the real Properties editor, not an empty corner.
        self.assertIn("if sub['key'] in MODIFIER_KEYS:", a)
        self.assertIn("if sub.get('fields') and _shown_modes(p)[0]=='EDIT' else None", a)   # Object Mode: no drawn panel
        self.assertIn("a.type=='PROPERTIES'", a)

    def test_pick_target_off_screen_points_from_the_edge(self):
        # H-Quad step 469 (2026-12-21): the Rod was off screen, so the hand and
        # its label were not drawn at all.
        class V(tuple):
            def __new__(cls, xy): return tuple.__new__(cls, xy)
            x = property(lambda v: v[0]); y = property(lambda v: v[1])
            def __add__(a, b): return V((a[0] + b[0], a[1] + b[1]))
            def __sub__(a, b): return V((a[0] - b[0], a[1] - b[1]))
            def __mul__(a, k): return V((a[0] * k, a[1] * k))
            def normalized(a): n = math.hypot(*a); return V((a[0] / n, a[1] / n))
        f = _adapter_functions('_edge_point')
        f['Vector'] = V
        p, off, _ = f['_edge_point'](1000, 800, V((300, 200)), 50)
        self.assertFalse(off); self.assertEqual(tuple(p), (300, 200))
        p, off, d = f['_edge_point'](1000, 800, V((2500, 400)), 50)
        self.assertTrue(off); self.assertEqual(tuple(p), (950, 400)); self.assertEqual(tuple(d), (1, 0))
        p, off, _ = f['_edge_point'](1000, 800, V((500, -3000)), 50)
        self.assertTrue(off); self.assertEqual(tuple(p), (500, 50))
        a = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("label=label+' · this way'", a)

    def test_teacher_caption_stays_clear_of_the_panel(self):
        # H-Quad (2026-12-21): "Modifier panel · Count 6 · …" ran behind the EXCAMPLE panel.
        f = _adapter_functions('_fit_text')
        f['_measure'] = lambda t, size: len(t) * 10
        self.assertEqual(f['_fit_text']('Click the Rod', 20, 500), 'Click the Rod')
        short = f['_fit_text']('Modifier panel · Count 6 · Constant Offset on', 20, 200)
        self.assertTrue(short.endswith('…')); self.assertLessEqual(len(short) * 10, 200)
        a = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertIn("free=max(200*k,_free_right(ctx))", a)
        self.assertIn("lx=max(8,min(free-lw-8,x+44*k))", a)

    def test_whole_part_target_is_not_transformed_twice(self):
        # The object's location was passed as a local point and moved again by its
        # matrix (target z 143 for a part at z 72), so the hand left the part.
        c = (ROOT / 'src/native_tutorial/tutorial/compiler/native_compiler.py').read_text()
        self.assertNotIn('_capture(obj,obj.location)', c)
        self.assertIn('if world and target is not None:target=m@Vector(target)', c)
        self.assertIn('if target is None:target=_box_centre(vertices,m.translation)', c)

    def test_one_tool_is_named_once_in_a_joined_turn(self):
        f = _adapter_functions('_you_line')
        said = {'x': 'Take the Move tool from the toolbar on the left and drag the red arrow', 'y': 'Take the Move tool from the toolbar on the left and drag the green arrow',
                's': 'Take the Scale tool from the toolbar on the left and drag the red handle', 'add': 'open the Add menu'}
        f['_you_do'] = lambda step, a: said[a]
        self.assertEqual(f['_you_line']({}, ['x', 'y']), 'Take the Move tool from the toolbar on the left and drag the red arrow. Then drag the green arrow.')
        self.assertEqual(f['_you_line']({}, ['add', 's']), 'Open the Add menu. Then take the Scale tool from the toolbar on the left and drag the red handle.')

    def test_tool_to_click_before_a_part_is_dragged(self):
        f = _adapter_functions('_part_tool')
        f['op_actions'] = types.SimpleNamespace(MOVING=('object.transform', 'object.duplicate'))
        f['PART_TOOLS'] = {'obj_translate': 'builtin.move', 'obj_rotate': 'builtin.rotate', 'obj_resize': 'builtin.scale'}
        step = {'operator': 'object.transform', 'do': 'Move the pin.'}
        hand = {'hand': 'Move tool  ▸  drag the red arrow'}
        self.assertEqual(f['_part_tool'](step, dict(hand, key='obj_translate:2')), 'builtin.move')
        self.assertIsNone(f['_part_tool'](step, dict(hand, key='obj_resize', pull='Z')))      # S pulled from next to the part: no tool
        self.assertIsNone(f['_part_tool'](step, {'key': 'obj_translate', 'hand': ''}))         # typed
        self.assertIsNone(f['_part_tool'](dict(step, do=''), dict(hand, key='obj_translate')))

    def test_aids_cover_object_and_edit_changes(self):
        f = _adapter_functions('aids_for', '_change', '_length', '_signed')['aids_for']
        f.__globals__['outline'] = types.SimpleNamespace(plain=str)
        frame = {'vertices': [[0, 0, 0]], 'faces': []}
        def st(op, args, obj='Pan', mode='OBJECT'):
            return {'object': obj, 'operator': op, 'args': args, 'mode': mode, 'frames': [frame],
                    'placements': [{'id': 'p1', 'part': 'Block'}]}
        steps = [st('object.primitive_add', {}, 'Block'),
                 st('object.transform', {'transform': 'translate', 'value': [0, 0, -1.2]}),
                 st('object.transform', {'transform': 'resize', 'value': [1.2, 1, 1]}),
                 st('transform.rotate', {'angle': -0.785398, 'orient_axis': 'Y'}, mode='EDIT'),
                 st('mesh.extrude_region_move', {'distance': 1.0, 'direction': [0, 0, 1]}, mode='EDIT'),
                 st('transform.translate', {'value': [0, 0, 0.04]}, mode='EDIT'),
                 st('mesh.inset', {'thickness': 0.15}, mode='EDIT'),
                 st('mesh.bevel', {'offset': 0.05, 'segments': 3}, mode='EDIT'),
                 st('object.modifier_set', {'name': 'Array', 'settings': {'count': 4, 'use_constant_offset': True,
                    'constant_offset_displace': [0, 1, 0]}}),
                 st('object.modifier_set', {'name': 'Mirror', 'settings': {'mirror_object': {'part': 'p1'}}}),
                 st('object.modifier_set', {'name': 'Solidify', 'settings': {'thickness': 0.015}}),
                 st('mesh.subdivide', {}, mode='EDIT')]
        lesson = {'project': {}, 'source_scale': {'mm_per_unit': 1000.0}, 'steps': steps}
        texts = [(f(lesson, i).get('change') or {}).get('text') for i in range(len(steps))]
        self.assertEqual(texts, [None, 'Z −1200 mm', 'X ×1.2', '−45° around Y', 'Extrude 1000 mm', 'Z +40 mm',
                                 'Inset 150 mm', 'Bevel 50 mm, 3 segments', '4 copies, 1000 mm apart in Y',
                                 'Mirrored across the block', 'Wall 15 mm thick', None])
        self.assertEqual(f(lesson, 1)['goal'], len(steps) - 1)
        self.assertTrue(f(lesson, 1)['fade'])
        self.assertEqual(f(lesson, 0), {})

    def test_aids_stay_quiet_and_view_only(self):
        scope = _adapter_functions()
        self.assertEqual(scope['AID_SPEECH'], {'goal': 'The dashed outline shows the finished part.'})
        src = (ROOT / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        self.assertNotIn('TEACHING AID', src)          # no warning box (user feedback 2026-12-20)
        body = src[src.index('# Teaching aids (user request'):src.index('def _draw_curve')]
        self.assertNotRegex(body, r'bpy\.ops|\.select_set|objects\.link|mode_set')   # view-only
