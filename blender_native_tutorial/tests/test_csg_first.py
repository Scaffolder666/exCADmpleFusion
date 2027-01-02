"""tools/csg_first: a cut that goes through nothing is left out, equal parts are worked out once, and a part nobody can make is shown finished."""
import importlib, json, pathlib, sys

import pytest

pytest.importorskip("cadquery")
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools" / "csg_first"))
C, S = importlib.import_module("csgfirst"), importlib.import_module("step_to_blend")


def test_a_cut_through_nothing_is_left_out_and_the_others_keep_their_target():
    made = [dict(op=0, plain={"n": 0}), dict(op=1, plain={"n": 1, "cuts": []}), dict(op=0, plain={"n": 2}), dict(op=1, plain={"n": 3, "cuts": [2]})]
    assert [(m["plain"]["n"], m["plain"].get("cuts")) for m in C.without_idle(made)] == [(0, None), (2, None), (3, [1])]


def step_file(path, *bodies):
    import cadquery as cq
    a = cq.Assembly()
    for name, shape, at in bodies: a.add(shape, name=name, loc=at)
    a.export(str(path)); return str(path)


def run(monkeypatch, capsys, src, near):
    """main(); near(volume): how close the search comes to a body (None: nothing)."""
    asked, given = [], []
    def take_apart(solid, *a):
        v = round(solid.Volume()); asked.append(v); q = near(v)
        return {}, [dict(op=0, plain={"shape": "cube"})] if q else None, q or 0
    monkeypatch.setattr(S, "take_apart", take_apart)
    monkeypatch.setattr(S.subprocess, "run", lambda cmd, **k: (given.extend(json.load(open(cmd[-2]))), open(cmd[-1], "w").close()))
    monkeypatch.setattr(sys, "argv", ["x", src, src[:-5] + ".blend", "blender"])
    S.main(); return asked, given, json.loads(capsys.readouterr().out.split("STEP ")[1])


def test_equal_bodies_are_worked_out_once_and_the_rest_are_copies(monkeypatch, tmp_path, capsys):
    import cadquery as cq
    leg, hub = cq.Workplane().box(1, 2, 3).faces(">Z").workplane().center(.2, .5).hole(.3), cq.Workplane().box(5, 5, 5)
    src = step_file(tmp_path / "a.step", ("hub", hub, cq.Location()), *(("leg%d" % i, leg, cq.Location(cq.Vector(9 * i + 9, 0, 0), cq.Vector(0, 0, 1), 40 * i)) for i in range(3)))
    asked, given, said = run(monkeypatch, capsys, src, lambda v: 1.)
    assert sorted(asked) == [6, 125] and [len(k["at"]) for k in given] == [1, 3]
    assert (said["bodies"], said["kinds"], said["shown"]) == (4, 2, [])


def test_a_part_that_cannot_be_made_is_shown_finished(monkeypatch, tmp_path, capsys):
    import cadquery as cq
    src = step_file(tmp_path / "a.step", ("hub", cq.Workplane().box(5, 5, 5), cq.Location()), ("foot", cq.Workplane().box(1, 2, 3), cq.Location(cq.Vector(9, 0, 0))))
    _, given, said = run(monkeypatch, capsys, src, lambda v: 1. if v == 125 else .7)
    assert "pieces" in given[0] and "mesh" in given[1] and len(said["shown"]) == 1


def test_nothing_to_teach_says_so(monkeypatch, tmp_path, capsys):
    import cadquery as cq
    src = step_file(tmp_path / "a.step", ("hub", cq.Workplane().box(5, 5, 5), cq.Location()))
    with pytest.raises(SystemExit): run(monkeypatch, capsys, src, lambda v: None)


def test_a_ring_of_equal_teeth_is_one_tooth_that_is_copied_round():
    """The servo's shaft (user decision 2026-12-30): 60 teeth were drawn side by side, 240 sides."""
    import math, cadquery as cq, teeth, ai_program
    def gear(n, r, R):
        turn = lambda q, a: (q[0] * math.cos(a) - q[1] * math.sin(a), q[0] * math.sin(a) + q[1] * math.cos(a), 0)
        w = 1.2 * r / n; P = [turn(q, 2 * math.pi * k / n) for k in range(n) for q in ((r, -w), (R, -w), (R, w), (r, w))]
        s = cq.Workplane().polyline([p[:2] for p in P]).close().extrude(20).val()
        return s, [dict(op=0, plain=dict(shape="outline", start=list(P[-1]), path=[dict(to=list(p)) for p in P], vec=[0, 0, 20])),
                   dict(op=1, plain=dict(shape="cylinder", center=[0, 0, 10], axis=[0, 0, 1], radius=1, depth=24, cuts=[0]))]
    solid, drawn = gear(60, 4., 4.2); few = teeth.easier(drawn)
    assert [q["plain"]["shape"] for q in few] == ["cylinder", "cube", "cylinder"] and few[1]["plain"]["ring"]["n"] == 60
    assert few[2]["plain"]["cuts"] == [0]               # the hole does not reach the teeth
    assert ai_program.likeness(few, solid.cut(C.solid_of(drawn[1]["plain"]))) > .99
    assert teeth.easier(gear(6, 4., 5.)[1])[0]["plain"]["shape"] == "outline"      # a few of them are drawn


def test_a_part_with_rounded_edges_is_drawn_as_outlines_pulled_up():
    """The spider's body and foot (user request 2026-12-30): "is that not just a face pulled out?" Small rounds made the search give up."""
    import cadquery as cq, layers, ai_program
    low = cq.Workplane().rect(40, 20).extrude(4).edges("|Z").fillet(3)
    part = low.faces(">Z").workplane().rect(20, 20).extrude(6).faces(">Z").workplane().rect(14, 12).cutBlind(-8).edges("<Z").fillet(.4)
    part = part.cut(cq.Workplane("YZ").center(0, 6).circle(1).extrude(30, both=True)).val()      # a hole from the side, in the middle of a layer
    made, like = layers.drawn(part, ai_program.likeness)
    assert like > .97 and [q["op"] for q in made] [:3] == [0, 0, 1] and [q["plain"]["shape"] for q in made[:3]] == ["outline", "cube", "cube"]


def test_an_outline_that_cuts_sticks_out_where_it_is_flush():
    """The thigh: a cut flush with the part's side left a skin without thickness."""
    way = lambda *p: dict(shape="outline", start=list(p[-1]), path=[dict(to=list(q)) for q in p], vec=[0, 0, 4])
    steps = [(0, dict(way((0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)), vec=[0, 0, 10]), False), (1, way((6, 2, 3), (10, 2, 3), (10, 8, 3), (6, 7, 3)), False)]
    x = [s["to"][0] for s in C.stick_out(steps, 17.3)[1]["path"]]
    assert max(x) > 10.1 and min(x) == 6


def test_the_way_with_less_to_draw_is_taken(monkeypatch, tmp_path, capsys):
    """The live servo came with its 60 teeth drawn one by one (187 steps), while the layers had one tooth, copied."""
    import cadquery as cq
    src = step_file(tmp_path / "a.step", ("hub", cq.Workplane().box(5, 5, 5), cq.Location()))
    long, short = [dict(op=0, plain=dict(shape="outline", path=[{}] * 240))], [dict(op=0, plain=dict(shape="cube", center=[k, 0, k * k], size=[1, 1, 1 + k])) for k in range(3)]
    monkeypatch.setattr(S.teeth, "easier", lambda p: p); monkeypatch.setattr(S, "by_layers", lambda *a: ({"shapes_way": "layers"}, short, .985))
    monkeypatch.setattr(S, "take_apart", lambda *a: ({}, long, .997)); given = []
    monkeypatch.setattr(S.subprocess, "run", lambda cmd, **k: (given.extend(json.load(open(cmd[-2]))), open(cmd[-1], "w").close()))
    monkeypatch.setattr(sys, "argv", ["x", src, src[:-5] + ".blend", "blender"]); S.main()
    assert len(given[0]["pieces"]) == 3


def test_small_teeth_are_kept_when_the_part_stands_slanted():
    """The live servo: its box round a slanted part was larger, and the 0.1 mm high teeth were taken for nothing."""
    import math, cadquery as cq, layers
    P = [(r * math.cos(a), r * math.sin(a)) for k in range(60) for r, d in ((2.4, -.5), (2.5, -.5), (2.5, .5), (2.4, .5)) for a in ((k + d * .4) * math.pi / 30,)]
    way = layers.outline(cq.Workplane().polyline(P).close().extrude(3).faces("<Z").val().outerWire(), 1e-3 * 54)
    assert len(way) == 240


def hole(x, y, r=1., cuts=(0,)): return dict(op=1, plain=dict(shape="cylinder", center=[x, y, 0.], axis=[0, 0, 1.], radius=r, depth=5., cuts=list(cuts)))


BASE = dict(op=0, plain=dict(shape="cube", center=[0, 0, 0], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], size=[90, 90, 5]))


def test_equal_holes_at_equal_distances_are_one_that_is_copied():
    R = importlib.import_module("repeats")
    out = R.together([BASE] + [hole(3. * i, 4. * k) for i in range(12) for k in range(6)] + [hole(40, 40, 3.), hole(-40, 40, 3.)], 100)
    assert [q["plain"].get("grid", {}).get("n") for q in out] == [None, None, None, [12, 6]] and all(q["plain"]["cuts"] == [0] for q in out[1:])        # very many copies come last
    spots = {tuple(v.round(6).tolist()) for v in R.spots(out[-1]["plain"])}
    assert len(spots) == 72 and (33., 20., 0.) in spots


def test_equal_holes_round_a_centre_are_one_that_is_turned_and_uneven_ones_stay():
    import math
    R = importlib.import_module("repeats")
    ring = R.together([BASE] + [hole(10 * math.cos(t), 10 * math.sin(t)) for t in (2 * math.pi * k / 5 for k in range(5))], 100)
    assert len(ring) == 2 and ring[1]["plain"]["ring"]["n"] == 5
    assert len(R.together([BASE, hole(0, 0), hole(7, 1), hole(9, 20)], 100)) == 4


def test_the_order_of_the_ai_is_used_only_when_it_keeps_the_part():
    U = importlib.import_module("understand"); pieces = [BASE, hole(0, 0), dict(BASE), hole(9, 0, 2., (0, 2))]
    out = U.in_order(pieces, [(0, "base plate"), (2, "Rib"), (3, "Screw hole 4"), (1, "Rib")])
    assert [q["plain"].get("name") for q in out] == ["Base plate", "Rib", "Screw hole", None] and out[2]["plain"]["cuts"] == [0, 1] and "name" not in BASE["plain"]
    assert U.in_order(pieces, [(0, ""), (3, ""), (2, ""), (1, "")]) is None and U.in_order(pieces, [(1, ""), (0, ""), (2, ""), (3, "")]) is None and U.in_order(pieces, [(0, "")]) is None


def test_a_name_that_the_cad_kernel_made_up_is_no_name():
    taken = set()
    assert [S.called(n, taken) for n in ("Open CASCADE STEP translator 7.8 1", "Open CASCADE STEP translator 7.8 1 4", "motor_cap")] == ["Part", "Part 2", "Motor cap"]


def test_a_large_part_is_added_at_its_size_not_as_a_dot():
    """A table top began as a cube of 2 mm that was to be pulled out 400 times."""
    import ast
    src = (pathlib.Path(C.__file__).parent / "to_blend.py").read_text()
    space = {"LARGE": 10}; exec(next(ast.get_source_segment(src, n) for n in ast.parse(src).body if getattr(n, "name", "") == "begin"), space)
    assert space["begin"]({"shape": "cube", "size": [800, 500, 6]}) == ({"size": 800}, [1, .625, .0075])
    assert space["begin"]({"shape": "cone", "radius": 50, "radius2": 25, "depth": 20}) == ({"radius1": 50, "depth": 100, "radius2": 25}, [1, 1, .2])
    assert space["begin"]({"shape": "cone", "radius": 4, "radius2": 2, "depth": 1}) == ({"radius1": 1, "radius2": .5}, [4, 4, .5])       # small: as before


def test_thin_pins_that_hardly_change_the_volume_are_not_forgotten():
    import cadquery as cq
    block = cq.Workplane("XY").box(30, 12, 15, centered=False); part = block
    for x, y in ((3, 3), (3, 9), (27, 9)): part = part.union(cq.Workplane("XY").box(1, .6, 4).translate((x, y, -2)))
    part = part.union(cq.Workplane("XY").cylinder(4, .5).translate((20, 3, -2))); solid = part.val()
    only = [dict(op=0, plain=C.plain(block.val()))]
    assert S.ai_program.likeness(only, solid) > .99                                                 # so the likeness alone is happy
    info, made, like = S.with_lumps(({}, only, S.ai_program.likeness(only, solid)), solid)
    assert sorted(q["plain"]["shape"] for q in made) == ["cube"] * 4 + ["cylinder"] and like > .999


def test_what_a_rounded_edge_leaves_is_not_a_forgotten_part():
    import cadquery as cq
    M = importlib.import_module("small"); part = cq.Workplane("XY").box(30, 12, 15).faces(">Z").workplane().rect(10, 6).extrude(5)
    only = [dict(op=0, plain=C.plain(cq.Workplane("XY").box(30, 12, 15).val())), dict(op=0, plain=C.plain(cq.Workplane("XY").box(10, 6, 5).translate((0, 0, 10)).val()))]
    solid = part.edges("|Z").fillet(1).val()
    assert M.with_lumps(only, solid) is only


def test_a_copy_is_turned_no_more_than_the_eye_can_tell():
    """A board was turned right over (180) and then tipped by 2.1 degrees; seven slats took three turns each (a real chair, 2027-01-01)."""
    import ast, types
    src = (pathlib.Path(C.__file__).parent / "to_blend.py").read_text(); tree = ast.parse(src)
    asked = {}
    space = {"math": __import__("math"), "Matrix": types.SimpleNamespace(Diagonal=lambda v: v), "least": lambda r: asked["turns"]}
    for n in tree.body:
        if getattr(n, "name", "") == "way" or getattr(getattr(n, "targets", [None])[0], "id", "") in ("NUDGE", "SEEN"): exec(ast.get_source_segment(src, n), space)

    class Turning:
        determinant = lambda self: 1
        __matmul__ = lambda self, other: self
    asked["turns"] = [("X", .03), ("Z", .17)]
    assert space["way"](Turning(), .25) == (None, [("Z", .17)])             # 1.7 degrees: nobody sees why
    asked["turns"] = [("Z", .06)]
    assert space["way"](Turning(), .01) == (None, []) and space["way"](Turning(), .25) == (None, [("Z", .06)])     # a tiny pin, and a long board


def test_of_equal_parts_the_first_set_is_made_whatever_order_the_file_has():
    import cadquery as cq
    same = importlib.import_module("same")
    post, cap = cq.Workplane().box(10, 10, 50), cq.Workplane().box(20, 20, 6)
    at = lambda shape, x, z: shape.translate((x, 0, z)).val()
    bodies = [at(post, 200 - 1e-7, 25), at(cap, 1e-7, 53), at(post, 0, 25 + 1e-7), at(cap, 200, 53), at(cap, 100, 53), at(post, 100, 25)]
    bodies = [bodies[i] for i in same.by_place(bodies)]
    first = [bodies[g[0][0]].Center().x for g in same.kinds(bodies)]
    assert len(first) == 2 and max(map(abs, first)) < 1e-3


def test_a_part_that_lies_twice_in_the_same_place_is_made_once():
    import cadquery as cq
    same = importlib.import_module("same"); box = cq.Workplane().box(10, 20, 5)
    bodies = [box.val(), box.translate((1e-6, 0, 0)).val(), box.translate((0, 20, 0)).val(), box.rotate((0, 0, 0), (0, 0, 1), 90).val()]
    assert [[i for i, _ in g] for g in same.kinds(bodies)] == [[0, 2, 3]]
