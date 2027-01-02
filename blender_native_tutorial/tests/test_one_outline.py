"""An outline drawn corner by corner is one step (user decision 2026-12-31)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools" / "f3d_replay"), str(ROOT / "src")]
import recording_to_lesson as R  # noqa: E402

CORNERS = [[0, 0, 0], [4, 0, 0], [4, 3, 0], [0, 3, 0]]


def act(op, points, at=None, verts=1, props=None, move=None, **more):
    return {"op": op, "object": "Plate", "mode": "EDIT", "props": props or {}, "select_mode": ["VERT"], "reselected": verts != 1,
            "before": {"verts": verts, "edges": 0, "faces": 0, "all": verts != 1 or len(points) < 2, "center": at or [0, 0, 0]},
            "macros": [{"op": "mesh.extrude_region", "props": {}}, {"op": "transform.translate", "props": {"value": move}}] if move else [],
            "after": {"v": [c for p in points for c in p], "t": []}, **more}


def side(n, corners=CORNERS):
    a, b = corners[n - 1], corners[n]
    return act("mesh.extrude_region_move", corners[:n + 1], a, move=[q - p for p, q in zip(a, b)])


def drawing():
    add = {"op": "mesh.primitive_plane_add", "object": "Plate", "mode": "OBJECT", "props": {}, "macros": [], "after": {"v": [0] * 12, "t": [0, 1, 2]}}
    fill = act("mesh.edge_face_add", CORNERS, verts=4)
    fill["after"]["t"] = [0, 1, 2, 0, 2, 3]
    pull = act("mesh.extrude_region_move", CORNERS, verts=4, move=[0, 0, 1])
    pull["after"]["t"] = [0, 1, 2]
    return [add, act("mesh.merge", [[0, 0, 1]], verts=4, props={"type": "CENTER"}), act("transform.translate", CORNERS[:1], [0, 0, 1], props={"value": [0, 0, -1]}),
            side(1), side(2), side(3), fill, pull]


def numbered(steps):
    return R.merge_steps([dict(s, seq=i) for i, s in enumerate(steps)])


def test_from_the_first_point_to_the_fill_it_is_one_step():
    out = numbered(drawing())
    assert [s["op"] for s in out] == ["mesh.primitive_plane_add", R.OUTLINE, "mesh.extrude_region_move"]
    one = out[1]
    assert one["props"] == {"points": CORNERS, "start": True, "close": True}
    assert one["seq"] == 1 and one["seqs"] == [1, 2, 3, 4, 5, 6] and one["after"]["t"]


def test_an_arc_in_the_outline_stays_a_step_of_its_own():
    steps = drawing()
    arc = act("mesh.spin", CORNERS[:3] + [[2, 4, 0]], CORNERS[2], props={"angle": 1.0, "steps": 4})
    far = CORNERS[:3] + [[2, 4, 0], [0, 3, 0]]
    last = act("mesh.extrude_region_move", far, [2, 4, 0], move=[-2, -1, 0])
    out = numbered(steps[:5] + [arc, last] + steps[6:])
    assert [s["op"] for s in out[1:-1]] == [R.OUTLINE, "mesh.spin", R.OUTLINE]
    assert out[1]["props"] == {"points": CORNERS[:3], "start": True, "close": False}
    assert out[3]["props"] == {"points": [[2, 4, 0], [0, 3, 0]], "start": False, "close": True}


def test_other_work_on_points_is_left_alone():
    moved = act("transform.translate", CORNERS[:1], props={"value": [1, 0, 0]})
    assert [s["op"] for s in numbered([moved, moved])] == ["transform.translate"] * 2
    a, b = side(1), dict(side(2), object="Other")
    assert [s["op"] for s in numbered([drawing()[2], a, b])] == ["transform.translate", R.OUTLINE, "mesh.extrude_region_move"]


def test_the_start_of_an_outline_is_added_where_it_belongs():
    """A plane of 2 mm that the whole part is turned round cannot be dragged 670 mm to its place by hand."""
    add, *rest = drawing()
    way = {"op": "transform.translate", "object": "Plate", "mode": "OBJECT", "props": {"value": [0, 0, 670]}, "macros": [], "before": {}, "after": {"v": [1] * 12, "t": []}}
    out = numbered([add, way, dict(way, props={"value": [-205, 0, 0]}), *rest])
    assert [s["op"] for s in out] == ["mesh.primitive_plane_add", R.OUTLINE, "mesh.extrude_region_move"]
    assert out[0]["props"]["location"] == [-205, 0, 670] and out[0]["seqs"] == [0, 1, 2] and out[0]["after"]["v"] == [1] * 12
    other = dict(way, object="Lid")
    assert [s["op"] for s in numbered([dict(add, object="Lid"), other, add, *rest])][:2] == ["mesh.primitive_plane_add", "transform.translate"]


def test_its_place_is_typed_and_read_back():
    from native_tutorial.tutorial.modules.modeling_action import actions as A
    from native_tutorial.tutorial.runtime import new_shape
    step = {"operator": "object.primitive_add", "mode": "OBJECT", "object": "p", "args": {"kind": "plane", "params": {}, "location": [0, 0, 20], "rotation": [0, 0, 0]},
            "placements": [{"id": "p", "count": 4, "lo": [-1, -1, 20], "hi": [1, 1, 20]}]}
    add, panel = A.object_actions(step, 1)
    assert panel["fields"][0][0] == "Location" and len(panel["fields"]) == 1
    plane = [(-1, -1, 0), (1, -1, 0), (-1, 1, 0), (1, 1, 0)]
    assert new_shape.wrong("plane", add["check"]["shape"], plane, (0, 0, -20)) == ("z", None)
    assert new_shape.wrong("plane", add["check"]["shape"], plane) is None
    assert len(A.object_actions(dict(step, args=dict(step["args"], location=[0, 0, 0])), 1)) == 1       # at the middle: nothing to type


def test_the_lesson_step_says_it_in_one_sentence_and_is_valid():
    from native_tutorial.tutorial import schema
    steps = R.convert({"steps": drawing()})[0]["Plate"]
    one = steps[1]
    assert one["operator"] == R.OUTLINE and one["select"] == "all_verts" and one["do"] == "Draw the outline from corner to corner."
    assert schema.is_legacy_step(one)
    schema._validate_legacy_args(one["operator"], one["args"], "x")


def test_a_bend_is_drawn_from_point_to_point_with_few_clicks():
    """No Spin with typed numbers in a drawn outline (user decision 2027-01-01)."""
    import ast, cmath, math, types
    src = (ROOT / "tools" / "csg_first" / "to_blend.py").read_text()
    tree = ast.parse(src)
    parts = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "along"
             or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "BEND"]

    class P(complex):                # a point of the plane, as far as along() needs it
        length = property(abs)
        __add__ = lambda a, b: P(complex(a) + complex(b))
        __sub__ = lambda a, b: P(complex(a) - complex(b))
        __matmul__ = lambda a, b: P(complex(a) * complex(b))
    env = {"math": math, "Matrix": types.SimpleNamespace(Rotation=lambda angle, _, axis: P(cmath.exp(1j * angle * axis)))}
    exec(compile(ast.Module(parts, []), "to_blend", "exec"), env)
    half = (P(1), P(-1), (P(0), 1, math.pi))
    points = env["along"](half, [half, (P(-1), P(1), None)])
    assert 5 <= len(points) <= 8 and points[-1] == P(-1)
    assert all(abs(abs(q) - 1) < 1e-9 and q.imag > -1e-9 for q in points)
    small = (P(1), P(0, 1), (P(0), 1, math.pi / 2))
    assert len(env["along"](small, [small, (P(0, 1), P(-30), None)])) == 2
    assert env["along"]((P(0), P(1), None), [half]) == [P(1)]
    assert '"dupli": False' not in src
