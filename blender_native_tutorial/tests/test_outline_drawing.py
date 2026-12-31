"""One outline as one step: which corners are reached, what is asked next, and the teacher's picture in between."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from native_tutorial import op_actions  # noqa: E402
from native_tutorial.tutorial.runtime import outline_drawing as O  # noqa: E402

P = [[0, 0, 0], [4, 0, 0], [4, 3, 0], [0, 3, 0]]


def step(start=True, close=True):
    return {'operator': O.OPERATOR, 'args': {'points': P, 'start': start, 'close': close}, 'frames': [{}]}


def drawn(*points, faces=0, picked=None):
    return {'verts': list(points), 'edges': [(i, i + 1) for i in range(len(points) - 1)], 'faces': faces, 'picked': [len(points) - 1] if picked is None else picked}


def test_the_actions_of_a_whole_outline():
    assert [a['key'] for a in op_actions.sub_actions(step())] == ['merge', 'first', 'line', 'all', 'fill']
    assert [a['key'] for a in op_actions.sub_actions(step(False, False))] == ['line']
    assert 'and so on up to 4' in op_actions.sub_actions(step())[2]['you']


def test_corners_count_in_order_and_close_is_right():
    s = step()
    assert O.done('merge', s, drawn((.1, .1, 9))) and not O.done('first', s, drawn((2, 1, 0)))
    assert O.done('first', s, drawn((.1, -.1, 0)))
    assert not O.done('line', s, drawn(P[0], P[1], P[2]))
    rough = drawn((.1, 0, 0), (4, .2, 0), (3.9, 3, 0), (0, 2.8, 0))
    assert O.done('line', s, rough) and not O.done('all', s, rough)
    assert O.done('all', s, dict(rough, picked=[0, 1, 2, 3])) and O.done('fill', s, dict(rough, faces=1))
    unjoined = dict(rough, edges=[(0, 1), (2, 3)])
    assert not O.done('line', s, unjoined)


def test_nothing_is_right_while_the_mouse_still_draws():
    assert not O.done('line', step(), None)


def test_a_side_to_another_place_is_named():
    assert O.astray(step(), drawn(P[0], P[1], (1, 1.5, 0))) == 3
    assert O.astray(step(), drawn(P[0], P[1])) is None
    assert O.astray(step(), drawn(*P)) is None


def test_a_point_already_used_is_not_the_next_corner():
    square = [[0, 0, 0], [1, 0, 0], [0, 0, 0]]
    assert len(O.reached(square, [(0, 0, 0), (1, 0, 0)], [(0, 1)])) == 2


def test_a_long_line_gets_more_time_than_one_click():
    subs = op_actions.sub_actions(dict(step(), args={'points': P * 5, 'start': True, 'close': True}))
    spans = op_actions.spans(subs)
    assert spans[0][0] == 0 and abs(spans[-1][1] - 1) < 1e-9
    assert spans[2][1] - spans[2][0] > 5 * (spans[0][1] - spans[0][0])
    assert op_actions.part_of(subs, spans[2][0] + .5 * (spans[2][1] - spans[2][0])) == (2, .5)
    assert op_actions.part_of(subs, 1.)[0] == 4


def test_the_teachers_line_grows_from_corner_to_corner():
    at = lambda n, **more: {'vertices': P[:n], 'faces': [], 'wire_edges': [[i, i + 1] for i in range(n - 1)], 'target': P[n - 1], **more}
    s = dict(step(), frames=[{'vertices': P, 'faces': [[0, 1, 2, 3]], 'target': P[0]}, {'vertices': [[2, 1, 5]], 'faces': [], 'target': P[0]},
                             at(1), at(2), at(3), at(4), dict(at(4), faces=[[0, 1, 2, 3]], wire_edges=[])])
    assert O.frame(s, 'merge', 0) is s['frames'][0] and O.frame(s, 'merge', 1) is s['frames'][1]
    assert O.frame(s, 'first', .5)['vertices'] == [[1, .5, 2.5]]
    half = O.frame(s, 'line', .4 / 3)
    assert len(half['vertices']) == 2 and abs(half['vertices'][1][0] - 2) < 1e-9
    assert O.frame(s, 'line', 1)['vertices'] == P and O.frame(s, 'fill', 1)['faces']


def test_a_line_that_goes_on_from_an_arc_starts_at_the_end_of_the_arc():
    arc = [(-.3, 0, 0), (.01, 0, 0), (0, .02, 0)]          # two of its points lie at the corner; the line starts from the farther one
    state = {'verts': arc + P[1:3], 'edges': [(0, 1), (1, 2), (2, 3), (3, 4)]}
    assert O.reached(P[:3], state['verts'], state['edges']) == [2, 3, 4]


def test_the_view_shows_the_start_first_and_then_the_corners_large():
    from native_tutorial.tutorial.runtime import camera
    at = lambda points, faces=(): {'vertices': points, 'faces': list(faces), 'selected_faces': []}
    s = dict(step(), object='p', mode='EDIT_MESH', frames=[at([[-50, 0, 0]]), at([[-50, 0, 0]]), at(P, [[0, 1, 2, 3]])])
    first, line = camera.work_target([s], 0, 100., ('merge',)), camera.work_target([s], 0, 100., ('line',))
    assert first[1] > 20 and line[1] < 3 and line[2] == 4.2 * line[1]


def test_how_near_is_near_enough_depends_on_the_corner():
    far, small = O.near([[0, 0, 0], [100, 0, 0], [100, 50, 0], [100, 52, 0], [0, 52, 0]])[1:3]
    assert far == 8                                     # beside nothing: a slightly wrong place is right
    assert abs(small - .9) < 1e-9                       # two corners close together are never mixed up


def test_a_short_piece_of_a_large_outline_is_seen_from_near():
    from native_tutorial.tutorial.runtime import camera
    whole = [[0, 0, 0], [1, 0, 0], [1, .4, 0], [0, .4, 0], [30, 30, 0], [30, 0, 0]]
    piece = {'operator': O.OPERATOR, 'object': 'a', 'args': {'points': whole[:4], 'start': True, 'close': False}, 'frames': [{'vertices': [], 'faces': []}] * 2}
    done = {'operator': 'mesh.edge_face_add', 'object': 'a', 'frames': [{'vertices': whole, 'faces': [[0, 1, 2, 3, 4, 5]]}] * 2}
    piece['frames'] = [{'vertices': whole[:1], 'faces': [], 'wire_edges': []}, {'vertices': whole[:4], 'faces': [], 'wire_edges': [[0, 1], [1, 2], [2, 3]]}]
    centre, radius, distance = camera.work_target([piece, done], 0, 150, ('line',))
    assert radius < 1 and 10 < distance < 12 and centre[0] < 1


def test_the_corner_reached_is_not_kept_under_the_name_of_the_chapter_list():
    text = (Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
    own = text[text.index('def _outline_next('):text.index('DRAW_MARKS=')]
    assert "'corners_at'" in own and "'outline_at'" not in own
