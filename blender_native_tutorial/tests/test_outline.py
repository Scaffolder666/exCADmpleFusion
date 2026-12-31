"""The panel's outline of a lesson made of parts, its plain sentences and its saved progress."""
import sys
import tempfile
import types
import unittest
from importlib import import_module
from pathlib import Path
from unittest import mock

RUNTIME = Path(__file__).resolve().parent.parent / 'src/native_tutorial/tutorial/runtime'
package = types.ModuleType('outline_runtime')
package.__path__ = [str(RUNTIME)]
sys.modules['outline_runtime'] = package
outline, plain_steps = import_module('outline_runtime.outline'), import_module('outline_runtime.plain_steps')


def step(i, part, operator, tool, **args):
    return {'id': f's{i}', 'rec': i, 'part': part, 'object': 'o' + part, 'operator': operator, 'tool': tool, 'title': f'{tool} {part}', 'args': args}


def lesson():
    return {'assemblies': [{}], 'emphasis': {'3': {'tool': {'say': 'Look here.'}}}, 'steps': [
        step(0, 'MountHoles.001', 'object.primitive_add', 'Add Cylinder', kind='cylinder'),
        step(1, 'MountHoles.001', 'object.transform', 'Scale', transform='resize', value=[1, 1, 7]),
        step(2, 'MountHoles.001', 'object.transform_apply', 'Apply Transform', scale=True),
        step(3, 'Base', 'object.primitive_add', 'Add Cube', kind='cube'),
        step(4, 'MountHoles.001', 'object.transform', 'Move', transform='translate', value=[1, 0, 0]),
        step(5, 'Base', 'object.modifier_add', 'Add Modifier', type='BOOLEAN', name='Cut'),
        step(6, 'Base', 'object.modifier_set', 'Modifier', name='Cut', settings={'object': {'part': 'oMountHoles.001'}, 'operation': 'DIFFERENCE'})]}


def built():
    chapters = [{'title': 'Base', 'start': 0, 'end': 3, 'sections': [{'title': 'Drill', 'step_ids': ['s0', 's1', 's2']}, {'title': 'Plate', 'step_ids': ['s3', 's3']}]},
                {'title': 'Cut', 'start': 4, 'end': 6}]
    return outline.build(lesson(), chapters, lambda i: i * 10., 70.)


class OutlineTests(unittest.TestCase):
    def test_names_are_words(self):
        self.assertEqual([outline.plain(n) for n in ('MountHoles.001', 'HeadSpigot2', 'back_plate', 'Base', 'VTECCover', 'CylHead2', 'Part 12', 'M3')],
                         ['Mount holes', 'Second head spigot', 'Back plate', 'Base', 'VTEC cover', 'Second cylinder head', 'Part 12', 'M3'])

    def test_long_blender_names_leave_room_for_the_part(self):
        word = lambda op, tool: outline.tool_of({'steps': [{'operator': op, 'tool': tool}]}, 0)[1]
        self.assertEqual((word('mesh.edge_face_add', 'New Edge/Face from Vertices'), word('mesh.normals_make_consistent', 'Recalculate Outside')), ('Fill', 'Outside'))

    def test_chapter_section_part_tools(self):
        b = built()
        first, second = b['chapters']
        self.assertEqual([s['title'] for s in first['sections']], ['Drill', 'Plate'])
        part = first['sections'][0]['parts'][0]
        self.assertEqual((part['name'], part['first'], part['last']), ('Mount holes', 0, 2))
        self.assertEqual([(t['word'], t['icon'], t['last']) for t in part['tools']], [('Cylinder', 'cylinder', 0), ('Scale', 'scale', 2)])   # Apply is no picture
        self.assertNotIn('star', first['sections'][1]['parts'][0]['tools'][0])       # nothing that needs explaining (2026-12-28)
        self.assertEqual(b['marks'], [30 / 70])
        self.assertEqual([p['name'] for p in second['sections'][0]['parts']], ['Mount holes', 'Base'])
        self.assertAlmostEqual(first['to'], second['from'])

    def test_a_part_only_cut_again_says_so(self):
        b = outline.build(lesson(), [{'title': 'All', 'start': 0, 'end': 6}], lambda i: i * 10., 70.)
        self.assertEqual([p['name'] for p in b['chapters'][0]['sections'][0]['parts']], ['Mount holes', 'Base', 'Finish the mount holes', 'Cut the base'])

    def test_a_callout_is_a_picture_after_its_step(self):
        spec = lesson(); mark = lambda: {'callout': {'say': 'Look.', 'at': [0, 0, 0]}}
        tools = lambda: [(t['word'], t['first'], t['last']) for t in outline._parts(spec, 0, 2)[0]['tools']]
        spec['emphasis'] = {'1': mark()}
        self.assertEqual(tools(), [('Cylinder', 0, 0), ('Scale', 1, 2), ('Callout', 1, 1)])       # Apply still belongs to Scale
        spec['emphasis'] = {'5': mark()}
        self.assertEqual(outline._parts(spec, 0, 6)[-1]['name'], 'Cut the base')
        self.assertEqual(outline.build(spec, [{'title': 'All', 'start': 0, 'end': 6}], lambda i: i * 10., 70.)['marks'], [50 / 70])

    def test_headings_are_sentences(self):
        self.assertEqual([outline.sentence(t) for t in ('Pistons and Cylinders', 'V8 ECU', 'The VTEC Cover')], ['Pistons and cylinders', 'V8 ECU', 'The VTEC cover'])

    def test_only_steps_gone_through_are_ticked(self):
        b = outline.progress(built(), 6, {0, 1, 2}, 70.)
        first, second = b['chapters']
        self.assertEqual([s['state'] for s in first['sections']], ['done', 'next'])       # jumped over: no tick
        self.assertEqual((first['progress'], first['resume'], first['done']), (.75, 3, False))
        self.assertEqual((second['progress'], second['resume']), (0, 4))
        self.assertEqual(second['sections'][0]['parts'][1]['state'], 'now')
        self.assertTrue(outline.progress(built(), 6, {0, 1, 2, 3}, 70.)['chapters'][0]['done'])


class PlainStepTests(unittest.TestCase):
    def test_sentences_without_keys_or_numbers(self):
        steps = plain_steps.fill(lesson())['steps']
        self.assertEqual([s['do'] for s in steps], [
            'Add a cylinder. It will become the mount holes.', 'Stretch the mount holes to fill the coloured shape.',
            'Save this size as the normal one, so the next tools work evenly. Nothing moves.', 'Add a cube. It will become the base.',
            'Move the mount holes onto the coloured shape.', 'Give the base a Boolean: the tool that uses one part to change another.',
            'Pick the mount holes, to cut that shape out of the base.'])
        self.assertEqual(steps[1]['title'], 'Scale mount holes')

    def test_the_authors_words_win_and_other_lessons_stay(self):
        one = lesson()
        one['steps'][0]['do'] = 'Bring in a pin.'
        self.assertEqual(plain_steps.fill(one)['steps'][0]['do'], 'Bring in a pin.')

    def test_a_copy_step_names_the_part_that_is_copied(self):
        steps = [{'operator': 'object.primitive_draw', 'object': 'a', 'part': 'Bushing', 'args': {}},
                 {'operator': 'object.duplicate', 'object': 'b', 'part': 'Bushing2', 'args': {'source': 'a'}}]
        self.assertEqual(plain_steps.sentence(steps, 1), 'Copy the bushing and put the copy on the coloured shape.')
        stand = {'steps': [{'id': 'a', 'operator': 'mesh.inset', 'title': 'Inset'}]}
        face = {'object': 'p', 'part': 'Pin', 'mode': 'EDIT_MESH'}
        kept = plain_steps.fill({'steps': [dict(face, rec=1, operator='mesh.extrude_region_move', select={'mode': 'FACE', 'indices': [5]}),
                                           dict(face, rec=2, operator='transform.resize', select='keep')]})
        self.assertEqual(kept['steps'][1]['do'], 'Resize the marked face until it matches the coloured shape.')
        self.assertEqual(plain_steps.fill(stand), {'steps': [{'id': 'a', 'operator': 'mesh.inset', 'title': 'Inset'}]})


class ProgressTests(unittest.TestCase):
    def test_saved_per_tutorial(self):
        sys.path.insert(0, str(RUNTIME.parents[2]))
        from native_tutorial.tutorial.storage import library
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(library, 'root', lambda: Path(folder)):
            self.assertEqual(library.progress('a'), [])
            library.save_progress('a', [0, 1])
            library.save_progress('b', [5])
            self.assertEqual((library.progress('a'), library.progress('b')), ([0, 1], [5]))
            (Path(folder) / 'progress.json').write_text('broken')
            self.assertEqual(library.progress('a'), [])


if __name__ == '__main__':
    unittest.main()
