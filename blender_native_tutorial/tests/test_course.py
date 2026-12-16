"""Multi-part course (P2): rule and AI contents on the same validated workflows."""
import copy
import json
import sys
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
                     'never list keys', 'do not greet or repeat the title', 'shown verbatim', 'plain words', 'Avoid lecture-like definitions'):
            self.assertIn(rule, prompt, rule)
            self.assertIn(rule, worker, rule)


if __name__ == '__main__':
    unittest.main()
