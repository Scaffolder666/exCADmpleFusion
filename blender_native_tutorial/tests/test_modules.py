"""The template: which steps belong together, in which order, and that none is without words."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools' / 'f3d_replay', ROOT / 'src'):
    sys.path.insert(0, str(p))
import modules  # noqa: E402
import recording_to_lesson as rtl  # noqa: E402


def st(id, ob, op, rec, **args):
    return {'id': id, 'object': ob, 'part': {'p1': 'Case lower', 'p2': 'Case upper', 'p3': 'Case pin'}[ob], 'operator': op, 'rec': rec, 'args': args, 'title': op}


def boolean(ob, rec):
    return [st(ob + 'a', ob, 'object.modifier_add', rec, type='BOOLEAN', name='pin', settings={}),
            st(ob + 's', ob, 'object.modifier_set', rec, name='pin', settings={'object': {'part': 'p3'}})]


STEPS = [st('1', 'p1', 'object.primitive_add', 0), *boolean('p1', 5)[:1], st('2', 'p2', 'object.primitive_add', 1), *boolean('p2', 6)[:1],
         st('3', 'p3', 'object.primitive_add', 2), *boolean('p1', 5)[1:], *boolean('p2', 6)[1:]]
GROUP = [{'title': 'Case', 'why': '', 'parts': ['Case lower', 'Case upper', 'Case pin']}]


def lesson(outline=None):
    return rtl.author_lesson({'steps': STEPS, 'title': 'x', 'modular': True, 'groups': GROUP, 'decisions': []}, {'assemblies': GROUP, **(outline or {})})


def test_a_cut_stands_together_right_after_what_cuts():
    out = lesson()
    assert [s['id'] for s in out['steps']] == ['1', '2', '3', 'p1a', 'p1s', 'p2a', 'p2s']
    assert [(m['kind'], m['title'], len(m['step_ids'])) for m in out['modules']] == [
        ('make', 'Make the lower', 1), ('make', 'Make the upper', 1), ('make', 'Make the pin', 1), ('cut', 'Cut the pin', 4)]
    assert out['modules'][3]['needs'] == ['m1', 'm2', 'm3']
    assert [s['title'] for s in out['decisions'][0]['sections']] == [m['title'] for m in out['modules']]


def test_every_step_has_a_sentence():
    assert all(s.get('do') for s in lesson()['steps'])


def test_the_author_cuts_and_names_them():
    out = lesson({'modules': [{'first': '0', 'title': 'Both halves', 'why': 'They hold it.'}, {'first': '2', 'title': 'The hole'}]})
    assert [(m['title'], m['why'], len(m['step_ids'])) for m in out['modules']] == [('Both halves', 'They hold it.', 2), ('The hole', '', 5)]


def test_the_studio_names_a_saved_modifier_by_its_part():
    out = lesson({'modules': [{'first': '0', 'title': 'Parts'}, {'first': 'mod:Case lower:pin', 'title': 'The hole'}]})
    assert [(m['title'], len(m['step_ids'])) for m in out['modules']] == [('Parts', 3), ('The hole', 4)]


def test_the_player_shows_a_row_for_each_module():
    from native_tutorial.tutorial.runtime import outline
    out = lesson()
    rows = outline.build(out, [{'title': 'Case', 'start': 0, 'end': 6, 'sections': []}], lambda i: i, 7)['chapters'][0]['sections'][0]['parts']
    assert [r['name'] for r in rows] == ['Make the lower', 'Make the upper', 'Make the pin', 'Cut the pin']


def test_a_step_that_was_made_on_the_part_is_not_a_circle():
    steps = [st('1', 'p1', 'object.primitive_add', 0), *boolean('p1', 5)[:1], st('3', 'p3', 'object.duplicate', 2, source='p1'), *boolean('p1', 5)[1:]]
    assert len(rtl._topo(steps, rtl._before(steps), lambda i: i)) == 4


def test_each_step_says_which_skill_it_is_whatever_part_it_is_done_on():
    out = lesson()
    assert [s['skill'] for s in out['steps']] == ['start'] * 3 + ['cut'] * 4
    assert [m['skills'] for m in out['modules']] == [['start']] * 3 + [['cut']]
    lines = [st('1', 'p1', 'mesh.draw_outline', 0, points=[]), st('2', 'p2', 'mesh.draw_outline', 1, points=[]),
             st('3', 'p2', 'object.transform', 2, transform='rotate'), st('4', 'p2', 'mesh.bevel', 3), st('5', 'p2', 'mesh.new_tool', 4)]
    assert modules.skills(lines) == ['outline', 'outline', 'rotate', 'round', 'other']


def test_a_boolean_that_adds_is_no_cut():
    steps = [*boolean('p1', 5)]
    steps[1] = {**steps[1], 'args': {**steps[1]['args'], 'settings': {'object': {'part': 'p3'}, 'operation': 'UNION'}}}
    assert modules.skills(steps) == ['join', 'join']


def test_a_lesson_recorded_by_hand_has_modules_too():
    steps = [{**st(str(k), 'p1', op, k), 'title': op} for k, op in enumerate(('mesh.inset', 'mesh.bevel', 'mesh.loopcut_slide', 'mesh.bevel'))]
    out = rtl.author_lesson({'steps': steps, 'title': 'x', 'modular': 'recorded', 'decisions': []})
    assert [m['title'] for m in out['modules']] == ['Make the case lower', 'Round the case lower', 'Go on with the case lower', 'Round the case lower']
    assert out['steps'][2]['do'] == 'Cut a new line around the shape.'       # the player's own sentences


def test_a_module_never_stands_in_two_chapters():
    steps = [st(str(k), 'p1', 'mesh.inset', k) for k in range(3)]
    chapters = [{'id': 'c1', 'title': 'Main forms', 'step_ids': ['0']}, {'id': 'c2', 'title': 'Details', 'step_ids': ['1', '2']}]
    out = rtl.author_lesson({'steps': steps, 'title': 'x', 'modular': 'recorded', 'decisions': chapters})
    assert [m['step_ids'] for m in out['modules']] == [['0'], ['1', '2']]
