"""Hiding a part that is in the way (user decision 2026-12-28): the learner does it, the step's own work stays as it was."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / 'src'
sys.path.insert(0, str(SRC))
from native_tutorial.tutorial.runtime import hiding, outline          # noqa: E402

PLATE = {'id': 'p4', 'part': 'EndPlate', 'lo': [0, 0, 0], 'hi': [1, 1, 1]}


def test_a_step_without_a_mark_has_nothing_to_hide():
    assert hiding.actions({'placements': [PLATE]}, outline.plain) == ([], [])


def test_hide_comes_before_and_bringing_back_after():
    before, after = hiding.actions({'hide': ['p4'], 'show': ['p4'], 'placements': [PLATE]}, outline.plain)
    assert [a['key'] for a in before + after] == ['hide_part', 'show_parts']
    assert before[0]['title'] == 'Hide the end plate' and before[0]['you'].endswith('then press H')
    assert before[0]['check'] == {'type': 'obj_hidden', 'place': PLATE} and after[0]['check']['type'] == 'obj_shown'


def test_a_part_that_is_not_there_yet_is_not_asked_for():
    assert hiding.actions({'hide': ['p9'], 'show': ['p9'], 'placements': [PLATE]}, outline.plain) == ([], [])


def test_the_part_moves_only_after_the_other_is_hidden():
    step = {'hide': ['p4'], 'placements': [PLATE]}
    assert [hiding.own_time(step, t, 1) for t in (0, .5, .75, 1)] == [0, 0, .5, 1]
    assert hiding.own_time({}, .3, 2) == .3


def test_the_player_never_hides_anything_itself():
    text = (SRC / 'native_tutorial/tutorial/runtime/blender_adapter.py').read_text(encoding='utf8')
    assert '.hide_set(' not in text and 'object.hide_view' not in text


def test_the_piece_that_cut_is_hidden_last():
    before, after = hiding.actions({'put_away': ['p4'], 'placements': [PLATE]}, outline.plain)
    assert before == [] and [a['key'] for a in after] == ['put_away']
    assert after[0]['you'] == 'Click the end plate, then press H' and after[0]['check'] == {'type': 'obj_put_away', 'place': PLATE}
