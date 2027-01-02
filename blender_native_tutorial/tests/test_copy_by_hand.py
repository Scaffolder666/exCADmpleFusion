"""A copy is made on top of the first one and then pulled to its place by the arrows: no numbers to type."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from native_tutorial.tutorial.modules.modeling_action import actions as A


def step(value=(4, 0, 6), **args):
    box = lambda x, z: {'part': 'Motor', 'count': 8, 'lo': [x, 0, z], 'hi': [x + 1, 1, z + 1]}
    return {'operator': 'object.duplicate', 'mode': 'OBJECT', 'object': 'b', 'do': 'Copy the motor.',
            'placements': [dict(box(0, 0), id='a'), dict(box(value[0], value[2]), id='b')],
            'frames': [{'vertices': [[0, 0, 0], [1, 1, 1]]}, {'vertices': [[value[0], 0, value[2]], [value[0] + 1, 1, value[2] + 1]]}],
            'args': {'source': 'a', 'linked': False, 'value': list(value), 'orient': 'GLOBAL', **args}}


def test_first_the_copy_then_one_arrow_after_the_other_up_first():
    subs = A.sub_actions(step(), 1)
    assert [s['key'] for s in subs] == ['pick', 'copy_here', 'obj_translate', 'obj_translate:2']
    assert [s['axis'] for s in subs[2:]] == ['Z', 'X']
    assert 'blue' in subs[2]['hand'] and 'red' in subs[3]['hand']
    up, last = subs[2]['check'], subs[3]['check']
    assert up['start']['lo'] == [0, 0, 0] and up['place']['lo'] == [0, 0, 6] == last['start']['lo']
    assert last['place']['lo'] == [4, 0, 6]


def test_nothing_asks_for_a_number():
    st = step()
    for s in A.sub_actions(st, 1):
        said = (A.hand_lines(st, s) or (s['say'], s['you']))
        assert not any(c.isdigit() for text in said for c in text), said


def test_the_picture_moves_with_the_arrows():
    st = step()
    at = lambda t: A.copy_frame(st, t)['vertices'][0]
    assert at(.4) == [0, 0, 0]              # clicked and copied: nothing has moved
    assert at(.74)[0] == 0 and 5 < at(.74)[2] < 6
    assert at(1.) == [4, 0, 6]
    assert A.copy_frame(dict(st, operator='object.join'), 1.) is None


def test_a_copy_along_its_own_axes_is_still_typed():
    assert [s['key'] for s in A.sub_actions(step(orient='LOCAL'), 1)] == ['pick', 'copy_move']


def test_a_whole_set_is_picked_copied_and_moved_together():
    box = lambda i, x, z: {'id': i, 'part': i, 'count': 8, 'lo': [x, 0, z], 'hi': [x + 1, 1, z + 1]}
    st = step(**{'with': [{'source': 'c', 'object': 'd', 'part': 'Foot'}]})
    st['placements'] = [box('a', 0, 0), box('c', 0, -1), box('b', 4, 6), box('d', 4, 5)]
    pick, copied, up, last = A.sub_actions(st, 1)
    assert (pick['check']['type'], pick['check']['place']['id'], [p['id'] for p in pick['check']['pieces']]) == ('obj_picked', 'a', ['c'])
    assert '2 parts' in pick['you'] and 'Shift' in pick['you']
    assert copied['check']['objects'] == 4 and len(copied['check']['set']) == 2
    assert up['check']['start'] == {'lo': [0, 0, -1], 'hi': [1, 1, 1]}           # the arrows belong to all of them
    assert [m['place']['lo'] for m in up['check']['set']] == [[0, 0, 5], [0, 0, 6]]
    assert [(m['place']['id'], m['place']['lo']) for m in last['check']['set']] == [('d', [4, 0, 5]), ('b', [4, 0, 6])]
