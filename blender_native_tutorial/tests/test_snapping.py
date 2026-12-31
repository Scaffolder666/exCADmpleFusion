import re
import sys
import types
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime'


def load(objects, scenes):
    """snapping.py with a stand-in for Blender: the parts that write settings back need no real one."""
    bpy = types.ModuleType('bpy')
    bpy.data = types.SimpleNamespace(objects=objects, scenes=scenes, meshes=types.SimpleNamespace(remove=lambda m: None))
    maths = types.ModuleType('mathutils')
    maths.Matrix = maths.Vector = object
    kept = {n: sys.modules.get(n) for n in ('bpy', 'mathutils')}
    sys.modules.update(bpy=bpy, mathutils=maths)
    try:
        space = {}
        exec((RUNTIME / 'snapping.py').read_text(), space)
    finally:
        for n, m in kept.items():
            sys.modules.pop(n) if m is None else sys.modules.update({n: m})
    return types.SimpleNamespace(**space)


class Objects(dict):
    def remove(self, obj):
        del self[obj.name]


class Point(dict):
    def __init__(self, name):
        self.name, self.data = name, type('Mesh', (), {'users': 0, 'materials': ()})()

    def __bool__(self):
        return True


class Kept(dict):
    def to_dict(self):
        return dict(self)


def scene_with_points(now):
    tools = types.SimpleNamespace(use_snap=now[0], snap_elements_tool=now[1], snap_elements=set(now[2]))
    objects = Objects({'Part': Point('Part')})
    s = load(objects, {'Scene': types.SimpleNamespace(tool_settings=tools)})
    for i in (1, 2, 3):
        objects[s.NAME + str(i)] = Point(s.NAME + str(i))
    objects[s.NAME + '1'][s.KEEP] = Kept(scene='Scene', on=False, to='GEOMETRY', what='EDGE FACE')
    return s, objects, tools


def test_the_learners_own_snap_settings_come_back():
    s, objects, tools = scene_with_points((True, 'DEFAULT', ['VERTEX']))
    s.remove()
    assert list(objects) == ['Part']
    assert (tools.use_snap, tools.snap_elements_tool, tools.snap_elements) == (False, 'GEOMETRY', {'EDGE', 'FACE'})


def test_settings_the_learner_changed_meanwhile_stay():
    s, objects, tools = scene_with_points((True, 'DEFAULT', ['GRID']))
    s.remove()
    assert list(objects) == ['Part'] and tools.snap_elements == {'GRID'}


def test_nothing_changes_under_a_running_draw():
    s, *_ = scene_with_points((True, 'DEFAULT', ['VERTEX']))
    window = lambda *ids: types.SimpleNamespace(modal_operators=[types.SimpleNamespace(bl_idname=i) for i in ids])
    assert s.drawing(window('VIEW3D_OT_interactive_add')) and not s.drawing(window('VIEW3D_OT_excam_hud'))


def test_lists_of_the_learners_objects_leave_the_points_out():
    source = (RUNTIME / 'blender_adapter.py').read_text()
    for line in re.findall(r"^.*for o in (?:layer|win\.scene)\.objects.*$", source, re.M):
        if 'select_get' in line or line.rstrip().endswith(':'):
            continue        # selected parts only: a point cannot be selected; or tested in the line below
        assert 'snapping.is_point' in line, line


def test_a_view_cut_open_for_an_outline_comes_back():
    class V(tuple):
        __add__ = lambda a, b: V(x + y for x, y in zip(a, b))
        __sub__ = lambda a, b: V(x - y for x, y in zip(a, b))
        __mul__ = lambda a, k: V(x * k for x in a)
        __matmul__ = lambda a, b: b                      # the view looks straight down
        dot = lambda a, b: sum(x * y for x, y in zip(a, b))
        length = property(lambda a: sum(x * x for x in a) ** .5)
        copy = lambda a: a
    s = load(Objects(), {})
    s.open_view.__globals__['Vector'] = V
    view = types.SimpleNamespace(view_perspective='PERSP', view_rotation=V((0, 0, 0, 1)), view_location=V((5, 5, 0)), view_distance=100.)
    space = types.SimpleNamespace(region_3d=view, clip_end=1000., as_pointer=lambda: 1)
    s.open_view(space, [(0, 0, 20), (10, 0, 20), (10, 10, 20)])
    front = view.view_location[2] + space.clip_end / 2           # where a parallel view begins
    assert view.view_perspective == 'ORTHO' and 20 < front < 20.1 and view.view_distance == 80
    assert all(abs(a - b) < 1e-6 for a, b in zip(s.centre(space), (5, 5, 20)))
    s.open_view(space)
    assert (view.view_perspective, space.clip_end) == ('PERSP', 1000.) and abs(view.view_location[2] + view.view_distance - 100) < 1e-6


def test_the_pane_covers_older_corners_in_the_same_plane_and_not_the_points():
    s, *_ = scene_with_points((True, 'DEFAULT', ['VERTEX']))
    assert 0 < s.PANE_UP < s.POINT_UP < s.CUT_UP
