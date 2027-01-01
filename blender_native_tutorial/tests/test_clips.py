"""Clips the author put in before a step in the Studio (runtime/clips.py), and telling a lesson file from notes."""
import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / 'src'
sys.path.insert(0, str(SRC))
from native_tutorial.tutorial.loader import is_lesson_file          # noqa: E402
from native_tutorial.tutorial.runtime import clips                  # noqa: E402

VIEW = {'say': 'Look at this side.', 'sec': 5, 'd': [0, -1, 0], 'k': 4, 'o': [0, 0, 0]}


def lesson(emphasis):
    return {'steps': [{'rec': '7', 'operator': 'object.transform'}, {'rec': '7', 'operator': 'object.transform'},
                      {'operator': 'object.modifier_set', 'part': 'Base', 'args': {'name': 'Bevel'}},
                      {'operator': 'object.modifier_set', 'part': 'Base', 'args': {'name': 'Bevel'}}], 'emphasis': emphasis}


def test_clips_come_before_the_first_step_of_their_action_mode_then_tool_and_no_view():
    found = clips.by_step(lesson({'7': {'tool': {'say': 'Move  slides a part.', 'sec': 6}, 'view': VIEW, 'mode': {'say': 'Press Tab.', 'sec': 4}},
                                  'mod:Base:Bevel': {'tool': {'say': 'Bevel cuts the edge.', 'sec': 99}}}))
    assert [c['kind'] for c in found[0]] == ['mode', 'tool'] and found[0][1]['say'] == 'Move slides a part.'
    assert set(found) == {0, 3} and found[3][0]['sec'] == 20


def test_a_callout_comes_after_the_last_step_of_its_action_and_needs_a_spot():
    mark = {'callout': {'say': 'This moves the piston.', 'sec': 4, 'at': [1, 2, 3.5]}}
    found = clips.callouts(lesson({'7': mark, 'mod:Base:Bevel': mark}))
    assert set(found) == {1, 3} and found[1] == {'kind': 'callout', 'say': 'This moves the piston.', 'sec': 4, 'at': (1, 2, 3.5)}
    assert clips.by_step(lesson({'7': mark})) == {}
    for at in (None, [1, 2], ['a', 1, 2], 5, [float('nan'), 0, 0]):
        assert clips.callouts(lesson({'7': {'callout': {'say': 'x', 'at': at}}})) == {}
    assert clips.callouts(lesson(None)) == clips.callouts(lesson({'7': True})) == {}


@pytest.mark.parametrize('emphasis', [None, [], {'7': True}, {'7': {'tool': True}}, {'99': {'tool': {'say': 'x'}}},
                                      {'7': {'view': VIEW}}, {'7': {'tool': {'say': ' '}}}])
def test_broken_or_old_marks_are_left_out(emphasis):
    assert clips.by_step(lesson(emphasis)) == {}


def test_the_motion_is_shown_once_and_taken_back():
    assert [round(clips.tool_progress(q), 2) for q in (0, .1, .55, .7, .9, 1)] == [0, 0, 1, 1, 0, 0]


def test_an_exported_lesson_is_told_from_design_notes(tmp_path):
    a = tmp_path / 'a.lesson.json'; a.write_text(json.dumps({'format': 'x', 'steps': []}))
    b = tmp_path / 'b.json'; b.write_text(json.dumps({'material': 'PLA'}))
    c = tmp_path / 'c.json'; c.write_text('not json')
    d = tmp_path / 'd.txt'; d.write_text('notes')
    assert [is_lesson_file(p) for p in (a, b, c, d)] == [True, False, False, False]


def test_every_tool_icon_is_blenders_own_picture():
    folder = SRC / 'native_tutorial/tutorial/visuals/icons'
    for name in [f for _, f in clips.ICONS] + [m + '_modifier' for m in clips.MODIFIERS + ('modifier',)]:
        assert (folder / (name + '.icon')).read_bytes()[:6] == b'EXIMG1', name


def test_a_modifier_has_the_icon_of_its_kind_and_a_join_has_blenders_merge_icon():
    steps = [{'operator': 'object.modifier_add', 'object': 'p1', 'tool': 'Add Modifier', 'args': {'type': 'BOOLEAN', 'name': 'Stud'}},
             {'operator': 'object.modifier_set', 'object': 'p1', 'tool': 'Modifier', 'args': {'name': 'Stud'}},
             {'operator': 'object.join', 'object': 'p1', 'tool': 'Join'}, {'operator': 'mesh.inset', 'object': 'p1', 'tool': 'Inset Faces'}]
    assert [clips.icon({'steps': steps}, i) for i in range(4)] == ['boolean_modifier', 'boolean_modifier', 'merge', 'inset']


def test_a_callout_on_a_finished_part_goes_by_the_parts_name():
    spec = {'steps': [{'operator': 'object.part_given', 'part': 'Battery'}, {'operator': 'object.primitive_add', 'part': 'Lid', 'rec': 1}],
            'emphasis': {'part:Battery': {'callout': {'say': 'I would start with a box.', 'sec': 4, 'at': [0, 0, 1]}}, 'part:Lid': {'callout': {'say': 'x', 'at': [0, 0, 0]}}}}
    assert {i: c['say'] for i, c in clips.callouts(spec).items()} == {0: 'I would start with a box.'}
