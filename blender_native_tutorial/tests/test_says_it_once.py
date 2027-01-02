"""A sentence that the step has just said is not said again (user decision 2027-01-02)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from native_tutorial.tutorial.runtime import teaching


def spoken(text, source='rule-generated', phase='TOOL'):
    chapter = {'id': 'c1', 'source': source, 'script': [{'step_id': 's1', 'phase': phase, 'target': 'overview', 'title': 'Plate', 'speech': text, 'confirm': False}]}
    beat = teaching.beat_at(chapter, {'step': {'id': 's1'}, 'stage': phase, 'index': 0})
    return beat and beat['speech']


def test_only_the_name_of_the_part_is_left_out():
    for text in ('Start with the body.', 'Add the plate 2.', 'Make the cover.'):
        assert spoken(text) is None


def test_what_says_more_stays():
    for text in ('Cut hole into the plate.', 'Add the cover. It keeps dust out.', 'This is the foot. It carries the lamp.'):
        assert spoken(text) == text


def test_the_words_of_the_author_and_the_ai_stay():
    for source in ('author-written', 'ai-inferred'):
        assert spoken('Add the plate 2.', source) == 'Add the plate 2.'


def test_the_end_of_a_chapter_stays():
    assert spoken('Make the next one.', phase='WHY')


def test_help_is_offered_and_never_forced():
    import ast
    source = (Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text(encoding='utf8')
    code = {n.name: ast.unparse(n) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
    callers = [name for name, body in code.items() if '_show_now(' in body and name != '_show_now']
    assert callers == ['_turn_action']        # only what the learner pressed brings the demonstration back
