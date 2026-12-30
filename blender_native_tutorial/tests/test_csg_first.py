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
