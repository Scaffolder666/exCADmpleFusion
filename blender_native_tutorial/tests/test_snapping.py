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
        self.name, self.data = name, types.SimpleNamespace(users=0)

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
