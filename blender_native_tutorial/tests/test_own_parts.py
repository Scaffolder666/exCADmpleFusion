"""A part that a step took although it is a little different is the learner's own from then on: its copies and later moves are judged by it."""
import sys
from pathlib import Path
SRC = Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
from native_tutorial.tutorial.modules.modeling_action import actions as A
from native_tutorial.tutorial.runtime import camera, following

ADAPTER = (SRC / 'native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
STEPS = [{'operator': 'object.primitive_draw', 'object': 'shelf', 'args': {}},
         {'operator': 'object.duplicate', 'object': 'side.2', 'args': {'source': 'side', 'with': [{'source': 'shelf', 'object': 'shelf.2'}]}},
         {'operator': 'object.duplicate', 'object': 'shelf.3', 'args': {'source': 'shelf.2'}}]
SHELF = {'id': 'shelf', 'lo': [-485, -213, 48], 'hi': [-195, 237, 63]}
DRAWN = ([-500, -119, 63], [-195, 237, 72])           # accepted when it was drawn: a little short, a little high


def place(x, name):
    return {'id': name, 'lo': [SHELF['lo'][0] + x, *SHELF['lo'][1:]], 'hi': [SHELF['hi'][0] + x, *SHELF['hi'][1:]]}


def item(x):
    return None, 8, [DRAWN[0][0] + x, *DRAWN[0][1:]], [DRAWN[1][0] + x, *DRAWN[1][1:]]


def same(kept):
    lesson = {'steps': STEPS}
    env = {'S': {'lesson': lesson, 'own_parts': (id(lesson), kept)}, 'op_actions': A, 'following': following, '_exact_place': lambda *a: False,
           '_tilted_there': lambda *a: False, '_model_span': lambda: 1500.}
    for name in ('_same_place', '_own_places'):
        exec('def %s(' % name + ADAPTER.split('def %s(' % name)[1].split('\ndef ')[0], env)
    return env['_same_place']


def test_a_copy_pulled_the_right_way_is_right_also_when_the_first_one_was_a_little_off():
    off = [a - b for a, b in zip(DRAWN[0], SHELF['lo'])], [a - b for a, b in zip(DRAWN[1], SHELF['hi'])]
    there = place(1400, 'shelf.2')
    assert not same({})(item(1400), there, SHELF)                      # before: nothing the learner did was ever right
    assert same({'shelf': off})(item(1400), there, SHELF)
    assert same({'shelf': off})(item(2800), place(2800, 'shelf.3'), there)      # and the copy of the copy
    assert not same({'shelf': off})(item(900), there, SHELF)           # not far enough is still not far enough
    assert not same({'shelf': off})(item(1400), dict(there, id='side.2'), SHELF)


def test_only_what_is_known_of_the_part_itself_or_of_what_it_copies():
    assert following.copied_from(STEPS, 'shelf.3', {'shelf': 1}) == 1
    assert following.copied_from(STEPS, 'shelf.3', {'shelf': 1, 'shelf.2': 2}) == 2
    assert following.copied_from(STEPS, 'side.2', {'shelf': 1}) is None
    assert following.copied_from([{'operator': 'object.duplicate', 'object': 'a', 'args': {'source': 'a'}}], 'a', {}) is None


def test_the_view_shows_where_the_drag_ends():
    eye, n = (.68, -.632, .365), (1, 0, 0)
    assert camera.corners_eye(n, eye, lambda v: 7) == camera.normalize(eye)         # the lesson's own view, when all is in sight
    found = camera.corners_eye(n, eye, lambda v: 6 if v[0] < .4 else 4)             # a side panel hides the far corner
    assert .25 <= found[0] < .4 and found[1] < 0                                    # from the same side, a little further round
    assert camera.corners_eye(n, eye, lambda v: 7 if v[0] < 0 else 4) == camera.normalize(eye)      # never from behind the face


def test_the_learners_own_view_stays_only_when_it_shows_the_drag_too():
    n, mine, lesson = (0, 0, 1), (.34, -.59, .73), (.59, -.49, .64)
    assert camera.drawing_eye(n, mine, lesson, lambda v: 7) is None
    assert camera.drawing_eye(n, mine, lesson, lambda v: 7 if v[0] > .5 else 5) == camera.normalize(lesson)
    assert camera.drawing_eye(n, mine, lesson, lambda v: 4) is None          # no better from there: the picture does not jump


def test_a_shape_to_draw_keeps_the_view_the_lesson_found_for_it():
    body = ADAPTER.split('def _free_side(')[1].split('\ndef ')[0]
    env = {'S': {'lesson': {'steps': [{'args': {'eye': [1, 0, 0]}}]}}}
    exec('def _free_side(' + body, env)
    assert env['_free_side'](0, (0, 0, 1), 10) is None


def test_a_change_in_several_directions_is_one_pull_after_another():
    source = (SRC / 'native_tutorial/tutorial/compiler/native_compiler.py').read_text()
    env = {}
    exec('def _one_way_at_a_time(' + source.split('def _one_way_at_a_time(')[1].split('\ndef ')[0], env)
    ways = lambda kind, value, **more: [m['value'] for m in env['_one_way_at_a_time']({'transform': kind, 'value': value, 'orient_axis': 'Z', **more}) or ()]
    assert ways('resize', [1, .625, .0075]) == [[1, 1, .0075], [1, .625, 1]]        # a table top: thin first, then its depth
    assert ways('translate', [420, 170, 746]) == [[0, 0, 746], [420, 0, 0], [0, 170, 0]]
    assert ways('translate', [0, 0, 5]) == ways('resize', [2, 2, 2]) == ways('translate', [1, 2, 3], orient='LOCAL') == []
