"""Clips the author put in before a step in the Studio (runtime/clips.py), and telling a lesson file from notes."""
import json
import math
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / 'src'
sys.path.insert(0, str(SRC))
from native_tutorial.tutorial.loader import is_lesson_file          # noqa: E402
from native_tutorial.tutorial.runtime import clips                  # noqa: E402

BOX = {'vertices': [[0, 0, 0], [2, 0, 0], [0, 2, 0], [0, 0, 1]]}
VIEW = {'say': 'Look at this side.', 'sec': 5, 'd': [0, -1, 0], 'k': 4, 'o': [0, 0, 0]}


def lesson(emphasis):
    return {'steps': [{'rec': '7', 'operator': 'object.transform'}, {'rec': '7', 'operator': 'object.transform'},
                      {'operator': 'object.modifier_set', 'part': 'Base', 'args': {'name': 'Bevel'}},
                      {'operator': 'object.modifier_set', 'part': 'Base', 'args': {'name': 'Bevel'}}], 'emphasis': emphasis}


def test_clips_come_before_the_first_step_of_their_action_mode_view_tool():
    found = clips.by_step(lesson({'7': {'tool': {'say': 'Move  slides a part.', 'sec': 6}, 'view': VIEW, 'mode': {'say': 'Press Tab.', 'sec': 4}},
                                  'mod:Base:Bevel': {'tool': {'say': 'Bevel cuts the edge.', 'sec': 99}}}))
    assert [c['kind'] for c in found[0]] == ['mode', 'view', 'tool'] and found[0][2]['say'] == 'Move slides a part.'
    assert set(found) == {0, 3} and found[3][0]['sec'] == 20


@pytest.mark.parametrize('emphasis', [None, [], {'7': True}, {'7': {'tool': True}}, {'99': {'tool': {'say': 'x'}}},
                                      {'7': {'view': dict(VIEW, k=0)}}, {'7': {'tool': {'say': ' '}}}])
def test_broken_or_old_marks_are_left_out(emphasis):
    assert clips.by_step(lesson(emphasis)) == {}


def test_a_view_without_a_camera_keeps_its_words():
    assert clips.by_step(lesson({'7': {'view': {'say': 'Look here.'}}}))[0] == [{'kind': 'view', 'say': 'Look here.', 'sec': 5}]


def test_the_motion_is_shown_once_and_taken_back():
    assert [round(clips.tool_progress(q), 2) for q in (0, .1, .55, .7, .9, 1)] == [0, 0, 1, 1, 0, 0]


def test_a_view_shows_the_part_as_large_as_in_the_studio():
    step = {'frames': [BOX, BOX]}
    target, distance, eye = clips.view(clips.by_step(lesson({'7': {'view': VIEW}}))[0][0], step, 50, 1600, 1000)
    assert target == (1, 1, .5) and eye == (0, -1, 0)
    seen_studio = 4 * 1.5 * math.tan(clips.STUDIO_FOV / 2)           # half the picture's height at the part
    assert distance * 36 / 50 * 1000 / 1600 == pytest.approx(seen_studio)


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


def test_a_modifier_has_the_icon_of_its_kind_and_a_join_has_none():
    steps = [{'operator': 'object.modifier_add', 'object': 'p1', 'tool': 'Add Modifier', 'args': {'type': 'BOOLEAN', 'name': 'Stud'}},
             {'operator': 'object.modifier_set', 'object': 'p1', 'tool': 'Modifier', 'args': {'name': 'Stud'}},
             {'operator': 'object.join', 'object': 'p1', 'tool': 'Join'}, {'operator': 'mesh.inset', 'object': 'p1', 'tool': 'Inset Faces'}]
    assert [clips.icon({'steps': steps}, i) for i in range(4)] == ['boolean_modifier', 'boolean_modifier', None, 'inset']
