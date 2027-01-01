"""One copy at a time in the panel, every tool with a picture, names a person reads, and how many parts there are (2027-01-01)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src/native_tutorial'), str(ROOT / 'tools/f3d_replay')]
from tutorial.runtime import clips, outline, plain_steps  # noqa: E402
import modules  # noqa: E402
import recording_to_lesson as r2l  # noqa: E402


def step(n, operator, part, object, tool='', **args):
    return {'id': 's%d' % n, 'rec': n, 'operator': operator, 'part': part, 'object': object, 'tool': tool, 'title': tool, 'args': args, 'select': 'none'}


def copies():
    steps = [step(0, 'object.join', 'Horn', 'p1', 'Join', parts=[])]
    for k in range(1, 4):
        name = 'Horn.%03d' % k
        steps.append(step(len(steps), 'object.duplicate', name, 'p%d' % (k + 1), 'Duplicate', source='p1'))
        steps.append(step(len(steps), 'object.transform', name, 'p%d' % (k + 1), 'Rotate', transform='rotate', value=90, orient_axis='Z'))
    return {'steps': steps, 'modules': [{'title': 'Copy the horn', 'parts': ['p1'], 'step_ids': [s['id'] for s in steps]}]}


def part(now):
    lesson = copies()
    o = outline.build(lesson, [{'start': 0, 'end': 6, 'title': 'Horns'}], lambda i: i, 7)
    return outline.progress(o, now, set(range(now)), 60.)['chapters'][0]['sections'][0]['parts'][0]


def test_the_panel_has_the_tools_of_the_copy_being_made():
    assert part(0)['copy'][:2] == (0, 3) and [t['word'] for t in part(0)['copy'][2]] == ['Join']
    made = part(6)
    assert made['copy'][:2] == (3, 3)
    assert [(t['word'], t['first']) for t in made['copy'][2]] == [('Duplicate', 5), ('Rotate', 6)]
    assert len(made['tools']) == 7                                  # the whole panel still has every one


def test_one_copy_is_shown_like_any_other_work():
    lesson = copies()
    del lesson['steps'][3:]
    lesson['modules'][0]['step_ids'] = lesson['modules'][0]['step_ids'][:3]
    o = outline.build(lesson, [{'start': 0, 'end': 2, 'title': 'Horns'}], lambda i: i, 3)
    assert outline.progress(o, 1, set(), 60.)['chapters'][0]['sections'][0]['parts'][0]['copy'] is None


def test_every_tool_has_blenders_picture():
    for operator, tool in (('mesh.draw_outline', 'Draw the outline'), ('mesh.normals_make_consistent', 'Recalculate Outside'),
                           ('object.apply_all', 'Convert to Mesh'), ('object.join', 'Join')):
        icon = clips.icon({'steps': [step(0, operator, 'Foot', 'p1', tool)]}, 0)
        assert icon and (ROOT / 'src/native_tutorial/tutorial/visuals/icons' / (icon + '.icon')).exists(), tool


def test_no_file_names_in_the_sentences():
    lesson = copies()
    lesson['steps'][3]['do'] = 'Copy the Horn.001.'
    assert plain_steps.fill(lesson)['steps'][3]['do'] == 'Copy the horn.'
    steps = copies()['steps']
    steps[2]['title'] = 'Turn the Horn.001 (R)'
    steps[3]['title'] = 'Copy the Horn.001 (Shift+D)'
    modules.say_all(steps)
    assert (steps[2]['do'], steps[3]['do']) == ('Turn the horn.', 'Copy the horn.')


def test_the_opening_counts_finished_parts():
    cut = step(1, 'object.modifier_set', 'Body', 'p1', settings={'object': {'part': 'p2'}, 'operation': 'DIFFERENCE'})
    steps = [step(0, 'object.primitive_add', 'Body', 'p1'), step(2, 'object.primitive_add', 'Hole', 'p2'), cut,
             step(3, 'object.primitive_add', 'Rim', 'p3'), step(4, 'object.duplicate', 'Body.001', 'p4')]
    names = ['Body', 'Hole', 'Rim', 'Body.001']
    assert r2l.real_parts(steps, names) == 3                        # a recording: only what cuts is left out
    assert r2l.real_parts(steps, names, [{'title': 'Body', 'parts': names}]) == 2      # a STEP file: the rim belongs to the body
    assert 'There are 3 parts.' in r2l.how_many(3) and r2l.how_many(1) == 'We make one part.'


def test_one_of_several_equal_parts_has_a_name_for_one():
    """"Draw the Backrest slats" for one slat (a real chair, 2027-01-01)."""
    names = ['Backrest slats', 'Boxes', 'Chassis', 'Bodies', 'Glass', 'Shelves', 'Valves', 'Arm']
    assert [modules.one_of(n) for n in names] == ['Backrest slat', 'Box', 'Chassis', 'Body', 'Glass', 'Shelf', 'Valve', 'Arm']
    parts = ['Encosto', 'Encosto.001']
    steps = [step(0, 'object.primitive_add', 'Encosto', 'p1'), step(1, 'object.duplicate', 'Encosto.001', 'p2', source='p1')]
    steps[0].update(title='Add a Cube for the Encosto', group='Encosto')
    lesson = {'steps': steps, 'groups': [{'title': 'Encosto', 'parts': parts}], 'assemblies': [{'title': 'Backrest slats', 'parts': parts}],
              'decisions': [], 'modules': [{'title': 'Make the encosto', 'parts': ['p1'], 'step_ids': ['s0']}]}
    r2l.use_names(lesson)
    assert [s['part'] for s in lesson['steps']] == ['Backrest slat', 'Backrest slat.001'] and lesson['steps'][0]['title'] == 'Add a Cube for the Backrest slat'
    assert lesson['assemblies'][0]['title'] == lesson['groups'][0]['title'] == 'Backrest slats' and lesson['modules'][0]['title'] == 'Make the backrest slat'


def test_a_corner_that_a_cut_leaves_or_not_is_no_other_shape(tmp_path):
    """14 pins of a display were handed over finished: the cut left 38 corners in one Blender and 36 in the other, in the same places (2027-01-01)."""
    import json
    spot = {'lo': [0, 0, 0], 'hi': [1, 1, 1]}
    def differs(op, got):
        steps = [{'operator': op, 'object': 'p1', 'args': {'type': 'BOOLEAN'}, 'placements': [{'id': 'p1', 'count': got, **spot}]},
                 {'operator': 'object.duplicate', 'object': 'p2', 'args': {'source': 'p1'}, 'placements': [{'id': 'p2', 'count': got, **spot}]}]
        (tmp_path / 'c.json').write_text(json.dumps({'steps': steps}))
        (tmp_path / 'e.json').write_text(json.dumps({'expect': {p: {'part': p, 'count': 38, **spot} for p in ('p1', 'p2')}}))
        return sorted(r2l.check(tmp_path / 'c.json', tmp_path / 'e.json'))
    assert differs('object.modifier_add', 36) == [] and differs('object.modifier_add', 30) == ['p1', 'p2']
    assert differs('mesh.bevel', 36) == ['p1', 'p2']            # without a cut, two corners less is a step that is missing


def test_parts_that_are_only_shown_stand_chapter_by_chapter():
    """A battery holder of 59 parts gave no lesson at all: "Box 14" stood between "Box" and "Box.001" (2027-01-01)."""
    src = (ROOT / 'tools/f3d_replay/recording_to_lesson.py').read_text()
    line = next(l for l in src.split('\n') if 'steps.sort(key=lambda st: (st["seq"]' in l)
    steps = [{'seq': -1, 'operator': 'object.part_given', 'part': p} for p in ('Box', 'Box 14', 'Box.001')]
    exec(line.strip(), {'steps': steps, 'shown': {'Box': 0, 'Box.001': 1, 'Box 14': 2}})
    assert [s['part'] for s in steps] == ['Box', 'Box.001', 'Box 14']
