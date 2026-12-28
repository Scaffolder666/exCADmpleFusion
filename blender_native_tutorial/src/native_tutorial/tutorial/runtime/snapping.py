"""Points Blender's own snapping can catch while the learner draws a shape (user request and approval 2026-12-28).

The yellow box of a drawing turn is only paint: Blender cannot snap to it. For as long as that action is open, three lone
points stand at 1, 2 and 3 of the box, and Snap is on, to points only. Near one of them the mouse goes exactly to it;
further away the tool draws freely, as always. When the action ends, the points are removed and the learner's own snap
settings come back. Those are kept on the first point itself: Undo, Redo and a file from a crash bring both back together.
Nothing here changes a part of the learner's. The adapter says when; this module only writes.
"""
import bpy
from mathutils import Matrix, Vector

NAME = 'exCAMple snap point '
KEEP = 'excam_snap_settings'
OURS = (True, 'DEFAULT', ['VERTEX'])


def points():
    return [o for o in (bpy.data.objects.get(NAME + str(i)) for i in (1, 2, 3)) if o]


def is_point(obj):
    return obj.name.startswith(NAME)


def drawing(window):
    """The learner is in the middle of drawing: nothing may change under the tool."""
    return any('interactive_add' in op.bl_idname.lower() for op in window.modal_operators)


def _read(tools):
    return bool(tools.use_snap), tools.snap_elements_tool, sorted(tools.snap_elements)


def _write(tools, values):
    tools.use_snap, tools.snap_elements_tool, tools.snap_elements = values[0], values[1], set(values[2])


def show(scene, places, turn):
    """The three points at `places`; `turn`: the rotation of the shape, whose Z points away from its face."""
    here = points()
    if len(here) != 3 or any(o.name not in scene.objects for o in here):
        remove()
        tools = scene.tool_settings
        mesh = bpy.data.meshes.new(NAME + 'mesh')
        mesh.from_pydata([(0, 0, 1)], [], [])       # a lone point faces away from the origin of its object: along Z
        here = [bpy.data.objects.new(NAME + str(i), mesh) for i in (1, 2, 3)]
        kept = _read(tools)
        here[0][KEEP] = {'scene': scene.name, 'on': kept[0], 'to': kept[1], 'what': ' '.join(kept[2])}
        for o in here:
            o.hide_select = o.hide_render = True
            scene.collection.objects.link(o)
        _write(tools, OURS)
    m = turn.to_matrix().to_4x4()
    for o, p in zip(here, places):
        want = Matrix.Translation(Vector(p) - m.col[2].xyz) @ m
        if any(abs(a - b) > 1e-6 for r, s in zip(want, o.matrix_world) for a, b in zip(r, s)):
            o.matrix_world = want


def remove():
    """The points away, and the learner's snap settings back, unless they changed them meanwhile."""
    here = points()
    if not here:
        return
    kept = next((o[KEEP].to_dict() for o in here if KEEP in o), None)
    scene = kept and bpy.data.scenes.get(kept['scene'])
    if scene and _read(scene.tool_settings) == OURS:
        _write(scene.tool_settings, (bool(kept['on']), kept['to'], kept['what'].split()))
    mesh = here[0].data
    for o in here:
        bpy.data.objects.remove(o)
    if mesh and not mesh.users:
        bpy.data.meshes.remove(mesh)
