"""The shape the learner just added, and the one box of Blender's panel that puts it right."""
import importlib.util
import math
from pathlib import Path

PATH = Path(__file__).resolve().parents[1]/'src/native_tutorial/tutorial/runtime/new_shape.py'
spec = importlib.util.spec_from_file_location('new_shape', PATH)
n = importlib.util.module_from_spec(spec)
spec.loader.exec_module(n)
CYLINDER = {'vertices': 16, 'radius': 1., 'depth': 2.}


def tube(sides=32, low=1., high=1., deep=2.):
    ring = lambda r, z: [(r*math.sin(2*math.pi*i/sides), r*math.cos(2*math.pi*i/sides), z) for i in range(sides)] if r else [(0, 0, z)]
    return ring(low, -deep/2)+ring(high, deep/2)


def cube(size=2.):
    h = size/2
    return [(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)]


def test_blenders_two_metre_shapes_in_a_millimetre_lesson():
    assert n.wrong('cylinder', CYLINDER, tube(32, 1000, 1000, 2000)) == ('radius', 1.)
    assert n.wrong('cylinder', CYLINDER, tube(32, 1, 1, 2000)) == ('depth', 2.)
    assert n.wrong('cube', {'size': 2.}, cube(2000)) == ('size', 2.)


def test_round_is_round_but_a_nut_has_six_sides():
    assert n.wrong('cylinder', CYLINDER, tube(32)) is None
    assert n.wrong('cylinder', dict(CYLINDER, vertices=6), tube(32)) == ('vertices', 6)
    assert n.wrong('cylinder', CYLINDER, tube(6)) == ('vertices', 16)      # Blender kept the six of the nut


def test_cones_and_other_shapes():
    cone = {'vertices': 24, 'radius1': 3.4, 'radius2': 1.6, 'depth': 2.}
    assert n.wrong('cone', cone, tube(32, 3.4, 0)) == ('radius2', 1.6)
    assert n.wrong('cone', cone, tube(32, 3.4, 1.6)) is None
    assert n.wrong('cylinder', CYLINDER, cube()) == 'shape'
    assert n.wrong('cube', {'size': 2.}, tube()) == 'shape'
    assert n.wrong('cube', {'size': 2.}, cube(), (0, 5, 0)) == ('y', None)


def test_a_round_face_is_the_same_face_with_more_sides():
    assert n.same_sides([32], [16]) and n.same_sides([4, 4], [4, 4])
    assert not n.same_sides([32], [4]) and not n.same_sides([32, 32], [64]) and not n.same_sides([], [16])


def test_rows_match_blenders_panel():
    unit = 20.75                                                            # interface size 1; measured in screenshots
    for row, px in (('vertices', 44), ('radius', 67), ('depth', 90), ('x', 182), ('z', 223)):
        assert abs(n.place(CYLINDER, row, 307/unit)[0]*unit-px) < 3


def test_a_cylinder_drawn_on_a_face_by_eye():
    nut = lambda r=2.7, d=1.6, x=0., z=0.: [(p[0]+x, p[1], p[2]+z) for p in tube(32, r, r, d)]
    drawn = lambda points: n.drawn(points, 2.743, 1.586, 2.7)
    assert drawn(nut()) is None and drawn(nut(2.3, 1.3, .8, -.14)) is None      # close is right, 32 sides or 6
    assert drawn(nut(1.4)) == 'small' and drawn(nut(4.)) == 'big'
    assert drawn(nut(d=.7, z=-.45)) == 'flat' and drawn(nut(d=3., z=.7)) == 'tall'
    assert drawn(nut(x=6.)) == 'away' and drawn(nut(z=-1.6)) == 'away'          # beside it; into the face
    assert drawn([(z, y, x) for x, y, z in nut()]) == 'away'                    # on another face


def test_every_wrong_drawing_has_its_words():
    path = PATH.with_name('following.py')
    f = importlib.util.module_from_spec(s := importlib.util.spec_from_file_location('following', path))
    s.loader.exec_module(f)
    for what in ('away', 'small', 'big', 'flat', 'tall'):
        assert f.drawn(what)['key'] == 'undo' and 'Ctrl+Z' in f.drawn(what)['text']
