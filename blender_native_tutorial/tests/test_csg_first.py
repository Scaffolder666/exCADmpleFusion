"""tools/csg_first: a cut that goes through nothing is left out, and the closer one of the two ways is used."""
import importlib, json, pathlib, sys

import pytest

pytest.importorskip("cadquery")
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools" / "csg_first"))
C, S = importlib.import_module("csgfirst"), importlib.import_module("step_to_blend")


def test_a_cut_through_nothing_is_left_out_and_the_others_keep_their_target():
    made = [dict(op=0, plain={"n": 0}), dict(op=1, plain={"n": 1, "cuts": []}), dict(op=0, plain={"n": 2}), dict(op=1, plain={"n": 3, "cuts": [2]})]
    assert [(m["plain"]["n"], m["plain"].get("cuts")) for m in C.without_idle(made)] == [(0, None), (2, None), (3, [1])]


def run(monkeypatch, tmp_path, capsys, free, ai):
    """main() for one body; free and ai: how close each way comes (None: nothing)."""
    import cadquery as cq
    cq.exporters.export(cq.Workplane().box(1, 1, 1), str(tmp_path / "a.step")); asked = []
    shape = lambda name: [dict(op=0, plain={"shape": name})]
    monkeypatch.setattr(S, "take_apart", lambda *a: ({}, shape("free") if free else None, free or 0))
    monkeypatch.setattr(S.ai_program, "ready", lambda: True)
    def rebuild(*a):
        asked.append(1)
        if ai < S.ai_program.LIKE: raise S.ai_program.Refused("differs too much")
        return shape("ai"), ai
    monkeypatch.setattr(S.ai_program, "rebuild", rebuild)
    def blender(cmd, **k):
        used.append(json.load(open(cmd[-2]))[0]["plain"]["shape"]); open(cmd[-1], "w").close()
    used = []; monkeypatch.setattr(S.subprocess, "run", blender)
    monkeypatch.setattr(sys, "argv", ["x", str(tmp_path / "a.step"), str(tmp_path / "a.blend"), "blender"])
    S.main(); return used[0], len(asked), json.loads(capsys.readouterr().out.split("STEP ")[1])


@pytest.mark.parametrize("free, ai, used, asked", [(1, .95, "free", 0), (.991, .95, "free", 0), (.956, .35, "free", 1), (.956, .98, "ai", 1), (None, .95, "ai", 1)])
def test_free_first_and_the_closer_one_is_used(monkeypatch, tmp_path, capsys, free, ai, used, asked):
    got = run(monkeypatch, tmp_path, capsys, free, ai)
    assert got[:2] == (used, asked) and got[2]["ai"] == (used == "ai") and got[2]["same"] == (ai if used == "ai" else free)


def test_neither_way_close_enough_says_why(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit, match="differs too much"): run(monkeypatch, tmp_path, capsys, .7, .35)
