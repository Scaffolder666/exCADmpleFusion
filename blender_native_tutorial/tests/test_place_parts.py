"""Where a part is made: on its face, on a face in front of it, or beside the model (tools/f3d_replay/place_parts.py)."""
import copy
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/f3d_replay'))
import place_parts as P  # noqa: E402
import recording_to_lesson as R  # noqa: E402

UP = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]


def step(ob, k, op, rec, **args):
    return {'id': '%s:%s' % (ob, k), 'object': ob, 'part': ob.upper(), 'operator': op, 'args': args, 'select': 'none',
            'mode': 'OBJECT', 'title': k, 'rec': rec}


def made(ob, rec, kind='cylinder'):
    move = lambda k, r, t, v: step(ob, k, 'object.transform', r, transform=t, value=v, orient_axis='X', location=[0, 0, 0])
    return [step(ob, 'add', 'object.primitive_add', rec, kind=kind, params={}, location=[0, 0, 0], rotation=[0, 0, 0]),
            move('size', rec+1, 'resize', [1, 1, 1]), step(ob, 'apply', 'object.transform_apply', rec+2, scale=True),
            move('turn', rec+3, 'rotate', 1.57), move('move', rec+4, 'translate', [0, 0, 9])]


def info(spots, kind='cylinder', **more):
    return {'kind': kind, 'axes': UP, 'size': [2., 2., 4.], 'mid': [0., 0., 7.], 'sides': 16, 'spots': spots, **more}


def spot(far, on='body', seen=((), ), **more):
    return {'far': far, 'axes': UP, 'size': [2., 2., 4.], 'base': [0., 0., 5.], 'on': on, 'from': on+':move', 'until': None,
            'seen': [[list(w), [.1, -.7, .7]] for w in seen], **more}


def lesson(parts, **places):
    steps = [s for k, ob in enumerate(parts) for s in made(ob, 10*k)]
    return {'steps': steps, 'decisions': [{'step_ids': [s['id'] for s in steps], 'script': []}],
            'places': {'box': [[-20., -20., 0.], [20., 20., 20.]], 'cuts': [], 'parts': places}}


def built(L, ob, outline=None):
    out = R.author_lesson(copy.deepcopy(L), outline)
    return out, [s for s in out['steps'] if s['object'] == ob]


def test_blender_gives_a_drawn_shape_these_axes():
    want = {(1, 0, 0): ((0, 1, 0), (0, 0, 1)), (-1, 0, 0): ((0, -1, 0), (0, 0, 1)), (0, 1, 0): ((0, 0, 1), (1, 0, 0)),
            (0, -1, 0): ((0, 0, 1), (-1, 0, 0)), (0, 0, 1): ((1, 0, 0), (0, 1, 0)), (0, 0, -1): ((-1, 0, 0), (0, 1, 0)),
            (0, .866025, .5): ((0, -.5, .866), (1, 0, 0)), (0, -.866025, .5): ((0, .5, .866), (-1, 0, 0))}
    for normal, (x, y) in want.items():
        got = P.tool_axes(normal)
        assert all(abs(a-b) < 1e-3 for u, v in zip(got, (x, y, normal)) for a, b in zip(u, v)), normal


def test_a_part_that_sits_on_a_face_is_one_step():
    out, nut = built(lesson(['body', 'nut'], nut=info([spot(0.)])), 'nut')
    assert [s['operator'] for s in nut] == ['object.primitive_draw'] and nut[0]['args']['location'] == [0., 0., 7.]
    assert nut[0]['args']['params'] == {'vertices': 16, 'radius': 1., 'depth': 4.} and nut[0]['args']['place'] == 'face'
    assert not any('on' in s or 'off' in s for s in out['steps']) and 'places' not in out
    assert out['decisions'][0]['step_ids'] == [s['id'] for s in out['steps']]


def test_a_part_inside_is_drawn_in_front_and_pushed_in_once():
    _, pin = built(lesson(['body', 'pin'], pin=info([spot(6.)])), 'pin')
    assert [s['args'].get('transform') for s in pin] == [None, 'translate'] and pin[1]['id'] == 'pin:move'
    assert pin[0]['args']['location'] == [0., 0., 13.] and pin[1]['args']['value'] == [0., 0., -6.] and 'moves' not in pin[1]['args']


def test_a_hidden_or_far_face_is_not_drawn_on():
    for bad in (spot(0., seen=[['body2']]), spot(40.)):
        _, pin = built(lesson(['body', 'body2', 'pin'], pin=info([bad])), 'pin')
        assert pin[0]['args']['place'] == 'beside'


def test_beside_it_stands_on_the_floor_outside_the_model_and_keeps_its_turn():
    _, rod = built(lesson(['body', 'rod'], rod=info([])), 'rod')
    x, y, z = rod[0]['args']['location']
    eye = rod[0]['args']['eye']
    assert eye[0] * x + eye[1] * y > 0 and eye[2] > .5          # looked at from outside: the model is not in front of it
    assert z == 2. and (abs(x) > 21 or abs(y) > 21) and rod[0]['args']['rotation'] == [0., 0., 0.]
    assert [s['args'].get('transform') for s in rod] == [None, 'rotate', 'translate']
    assert [p+q for p, q in zip((x, y, z), rod[2]['args']['value'])] == [0., 0., 7.] and len(rod[2]['args']['moves']) == 2


def test_what_a_part_is_drawn_on_comes_first_but_only_in_its_own_chapter():
    L = lesson(['screw', 'other', 'body'], screw=info([spot(0.)]))
    one = {'assemblies': [{'title': 'A', 'parts': ['SCREW', 'OTHER', 'BODY']}]}
    two = {'assemblies': [{'title': 'A', 'parts': ['SCREW', 'OTHER']}, {'title': 'B', 'parts': ['BODY']}]}
    out, screw = built(L, 'screw', one)
    assert screw[0]['args']['place'] == 'face'
    assert list(dict.fromkeys(s['object'] for s in out['steps'])) == ['body', 'screw', 'other']
    out, screw = built(L, 'screw', two)
    assert screw[0]['args']['place'] == 'beside' and out['steps'][0]['object'] == 'screw'


def test_it_waits_for_a_body_that_is_drawn_in_one_step_too():
    L = lesson(['screw', 'body'], screw=info([spot(6.)]), body=info([dict(spot(0.), on=None, **{'from': None})]))
    out, _ = built(L, 'screw', {'assemblies': [{'title': 'A', 'parts': ['SCREW', 'BODY']}]})
    assert [s['id'] for s in out['steps']] == ['body:add', 'screw:add', 'screw:move']


def test_the_words_for_the_add_menu_are_dropped_but_the_reason_stays():
    out = R.author_lesson(lesson(['body', 'nut'], nut=info([spot(0.)])), None,
                          {'10': {'title': 'Add it', 'do': 'Add a cylinder.', 'how': 'Shift+A', 'why': 'It holds the head.'}})
    nut = next(s for s in out['steps'] if s['object'] == 'nut')
    assert nut['why'] == 'It holds the head.' and nut['title'] == 'Draw the NUT' and 'how' not in nut and 'do' not in nut


def test_an_array_still_goes_the_same_way():
    side = spot(0., axes=[[0., 1., 0.], [0., 0., 1.], [1., 0., 0.]])
    L = lesson(['body', 'hole'], hole=info([side]))
    L['steps'].append(step('hole', 'set', 'object.modifier_set', 20, name='Array', settings={'constant_offset_displace': [5., 0., 0.]}))
    _, hole = built(L, 'hole')
    assert hole[-1]['args']['settings']['constant_offset_displace'] == [0., 0., 5.]


def test_a_lesson_without_places_stays_as_it_was():
    L = lesson(['body', 'nut'])
    del L['places']
    assert [{k: v for k, v in s.items() if k != 'skill'} for s in R.author_lesson(copy.deepcopy(L))['steps']] == L['steps']


def test_euler_angles_give_the_axes_back():
    for normal in ((0, .866, .5), (-1, 0, 0), (0, 0, -1), (.3, -.5, .8)):
        axes = P.tool_axes(normal)
        a, b, c = P.euler(axes)
        ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
        back = [[cb*cc, cb*sc, -sb], [sa*sb*cc-ca*sc, sa*sb*sc+ca*cc, sa*cb], [ca*sb*cc+sa*sc, ca*sb*sc-sa*cc, ca*cb]]
        assert all(abs(p-q) < 1e-5 for u, v in zip(back, axes) for p, q in zip(u, v))


def test_it_is_not_drawn_where_it_would_stick_through_another_part():
    way = lambda order: built(lesson(order, pin=info([spot(6., through=['wall'])])), 'pin')[1][0]['args']['place']
    assert way(['body', 'wall', 'pin']) == 'beside' and way(['body', 'pin', 'wall']) == 'push'


def test_the_studio_edits_the_steps_that_are_exported():
    """draft: what the Studio shows; sent back at export with moved chapter borders, the steps and their order stay."""
    L = lesson(['body', 'nut'], nut=info([spot(0.)]))
    outline = {'assemblies': [{'title': 'All', 'parts': ['BODY', 'NUT']}]}
    seen = json.loads(json.dumps(R.author_lesson(copy.deepcopy(L), outline, None, True)))
    assert seen['placed'] and 'places' not in seen
    assert any(st['operator'] == 'object.primitive_draw' for st in seen['steps'])
    out = R.author_lesson(seen, {'assemblies': [{'title': 'Nut', 'parts': ['NUT']}, {'title': 'Body', 'parts': ['BODY']}]})
    assert [st['id'] for st in out['steps']] == [st['id'] for st in seen['steps']]
    assert 'placed' not in out


def test_the_ai_chooses_and_the_program_checks():
    """user decision 2026-12-26: the AI picks a way per part; what cannot be done falls back to the rule."""
    way = lambda want, **m: next(st['args']['place'] for st in R.author_lesson(
        lesson(['body', 'wall', 'pin'], pin=info([spot(0.), spot(25., **m)])), None, None, True, {'PIN': want})['steps']
        if st['part'] == 'PIN' and st['operator'] == 'object.primitive_draw')
    assert way(None) == 'face'
    assert way('beside') == 'beside'
    assert way(1) == 'push'                                 # longer than the rule allows
    assert way(1, through=['wall']) == 'face'               # it would stick through the wall
    assert way(1, seen=(('wall',),)) == 'face'              # nobody sees it there
    assert way(7) == way('nonsense') == way(-1) == 'face'


def test_nothing_is_drawn_on_a_part_that_is_only_an_outline():
    """Else the part is left as a flat shape while another one is made (a chain link, 2027-01-01)."""
    sheet = [[0, 1, 2, 3]]
    box = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
    assert not P._closed(sheet) and not P._closed(box[:5]) and P._closed(box)


def test_a_part_is_not_renamed_inside_another_parts_name():
    L = lesson(['part', 'part 5'])
    L['groups'] = [{'title': 'PART', 'parts': ['PART']}, {'title': 'PART 5', 'parts': ['PART 5']}]
    for st in L['steps']:
        st['do'] = 'Move the %s in.' % st['part']
    out = R.author_lesson(L, {'assemblies': [{'title': 'Motor housing', 'parts': ['PART']}, {'title': 'Collar', 'parts': ['PART 5']}]})
    assert {st['do'] for st in out['steps']} == {'Move the Motor housing in.', 'Move the Collar in.'}
