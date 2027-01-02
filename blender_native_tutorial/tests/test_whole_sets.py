"""Parts that come again together are copied together (tools/f3d_replay/whole_sets.py), and the player knows all of them."""
import importlib.util
from pathlib import Path
import sys
import unittest

from test_step_picture import box, camera, load

TOOLS = Path(__file__).resolve().parents[1] / 'tools/f3d_replay'
spec = importlib.util.spec_from_file_location('whole_sets', TOOLS / 'whole_sets.py')
whole_sets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(whole_sets)
following, performing = load('runtime.following'), load('runtime.performing')
SIZE = {'leg': (10, 10, 50), 'rail': (10, 60, 10)}


def reads(st):
    a = st.get('args') or {}
    return [x for x in [a.get('source'), *(a.get('parts') or ())] if x]


def add(ob):
    return {'id': ob, 'object': ob, 'part': ob, 'operator': 'object.primitive_draw', 'args': {}}


def copy(ob, source, by, **args):
    return {'id': ob, 'object': ob, 'part': ob, 'operator': 'object.duplicate', 'args': {'source': source, 'linked': False, 'value': list(by), 'orient': 'GLOBAL', **args}}


def at(**middles):
    return {ob: {'lo': [m - s / 2 for m, s in zip(c, SIZE[ob[:-1]])], 'hi': [m + s / 2 for m, s in zip(c, SIZE[ob[:-1]])]} for ob, c in middles.items()}


def frame():
    """Two legs under a rail, and the same at the other end, recorded part by part."""
    steps = [add('leg1'), copy('leg2', 'leg1', (0, 40, 0)), copy('leg3', 'leg2', (200, 0, 0)), copy('leg4', 'leg3', (0, -40, 0)), add('rail1'), copy('rail2', 'rail1', (200, 0, 0))]
    return steps, at(leg1=(0, 0, 25), leg2=(0, 40, 25), leg3=(200, 40, 25), leg4=(200, 0, 25), rail1=(0, 20, 55), rail2=(200, 20, 55))


class FindingTests(unittest.TestCase):
    def test_the_first_set_is_made_and_the_second_is_one_step(self):
        steps, boxes = frame()
        out = whole_sets.together(steps, boxes, reads)
        self.assertEqual([s['object'] for s in out], ['leg1', 'leg2', 'rail1', 'rail2'])
        a = out[-1]['args']
        self.assertEqual((a['source'], a['value']), ('rail1', [200., 0., 0.]))
        self.assertEqual({(w['source'], w['object']) for w in a['with']}, {('leg1', 'leg4'), ('leg2', 'leg3')})
        self.assertIn('3 parts', out[-1]['do'])
        self.assertEqual(len(steps), 6)

    def test_three_sets_are_copied_twice(self):
        steps, boxes = [add('leg1'), copy('leg2', 'leg1', (100, 0, 0)), copy('leg3', 'leg2', (100, 0, 0)), add('rail1'), copy('rail2', 'rail1', (100, 0, 0)), copy('rail3', 'rail2', (100, 0, 0))], \
            at(leg1=(0, 0, 25), leg2=(100, 0, 25), leg3=(200, 0, 25), rail1=(0, 0, 55), rail2=(100, 0, 55), rail3=(200, 0, 55))
        out = whole_sets.together(steps, boxes, reads)
        self.assertEqual([len(s['args'].get('with') or ()) for s in out], [0, 0, 1, 1])
        self.assertEqual([s['args'].get('source') for s in out[2:]], ['rail1', 'rail1'])

    def same(self, steps, boxes):
        self.assertEqual(whole_sets.together(steps, boxes, reads), steps)

    def test_what_only_looks_repeated_stays_as_it_was(self):
        steps, boxes = frame()
        self.same([*steps, {**add('rail2'), 'id': 'turn', 'operator': 'object.transform'}], boxes)          # the other rail is turned
        self.same([dict(s, args=dict(s['args'], value=[200, 3, 0])) if s['object'] == 'rail2' else s for s in steps], boxes)      # a little aside
        self.same([*steps, {'id': 'j', 'object': 'rail1', 'part': 'rail1', 'operator': 'object.join', 'args': {'parts': ['leg3']}}], boxes)      # a copy is needed on its own
        far = {**boxes, 'rail1': {k: [v[0], v[1], v[2] + 90] for k, v in boxes['rail1'].items()}}
        self.same(steps, far)           # they do not touch: no set
        self.same([s for s in steps if s['object'].startswith('leg')], boxes)          # only one kind of part


class ServiceTests(unittest.TestCase):
    def test_every_module_the_converter_needs_is_in_the_image(self):
        import re
        copied = next(line for line in (TOOLS / 'Dockerfile').read_text().splitlines() if line.startswith('COPY') and 'server.py' in line).split()
        needed, seen = ['server', 'recording_to_lesson', 'to_lesson', 'blend_to_player'], set()
        while needed:
            name = needed.pop()
            if name not in seen and (TOOLS / (name + '.py')).exists():
                seen.add(name)
                needed += re.findall(r'^\s*(?:import|from) (\w+)', (TOOLS / (name + '.py')).read_text(), re.M)
        self.assertEqual([n for n in sorted(seen) if n + '.py' not in copied], [])


class PlayerTests(unittest.TestCase):
    def test_a_wrong_selection_is_told_apart(self):
        self.assertIsNone(following.several(4, 4, False, False))
        self.assertIsNone(following.several(2, 4, False, False))            # on the way
        self.assertIn('Shift', following.several(1, 4, False, True)['title'])
        self.assertIn('Something else', following.several(4, 4, True, False)['text'])
        self.assertEqual(following.verdict('you', False, following.some_copied()), 'wrong')

    def test_one_click_for_each_part(self):
        beats = performing.select_parts(4)
        self.assertEqual([b['at'] for b in beats], [('piece', i) for i in range(4)])

    def test_the_view_turns_until_each_part_can_be_clicked(self):
        eye = lambda hidden: camera.each_seen_eye((1., 0., .3), [[(0., 0., 0.)], [(0., 9., 0.)]], 50., hidden)
        self.assertIsNone(eye(lambda p, o: False))
        found = eye(lambda p, o: p[1] == 9. and o[0] > 20)
        self.assertLess(found[0] * 50, 21)


if __name__ == '__main__':
    unittest.main()
