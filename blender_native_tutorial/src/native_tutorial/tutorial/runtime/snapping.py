"""Points Blender's own snapping can catch while the learner draws a shape (user request and approval 2026-12-28).

The yellow box of a drawing turn is only paint: Blender cannot snap to it. For as long as that action is open, lone points
stand at 1, 2 and 3 of the box, or at each corner of an outline (approved 2026-12-31), and Snap is on, to points only. Near one of them the mouse goes exactly to it;
further away the tool draws freely, as always. When the action ends, the points are removed and the learner's own snap
settings come back. Those are kept on the first point itself: Undo, Redo and a file from a crash bring both back together.
Nothing here changes a part of the learner's. The adapter says when; this module only writes.
"""
import bpy
from mathutils import Matrix, Vector

NAME = 'exCAMple snap point '
KEEP = 'excam_snap_settings'
OURS = (True, 'DEFAULT', ['VERTEX'])
PANE = ((-1, -1), (1, -1), (1, 1), (-1, 1))


def points():
    return sorted((o for o in bpy.data.objects.values() if is_point(o)), key=lambda o: int(o.name[len(NAME):].split('.')[0]))


def is_point(obj):
    return obj.name.startswith(NAME)


def drawing(window):
    """The learner is in the middle of drawing: nothing may change under the tool."""
    return any(op.bl_idname.startswith(('MESH_OT', 'TRANSFORM_OT', 'VIEW3D_OT_interactive')) for op in window.modal_operators)


def _read(tools):
    return bool(tools.use_snap), tools.snap_elements_tool, sorted(tools.snap_elements)


def _write(tools, values):
    tools.use_snap, tools.snap_elements_tool, tools.snap_elements = values[0], values[1], set(values[2])


OPENED = {}             # a 3D view that was cut open: its pointer -> (its clip end, how far its centre was moved)


PANE_UP, POINT_UP, CUT_UP = .0005, .001, .003       # over the plane of an outline, in parts of its size: the clear pane, the points, the cut


def open_view(space, places=()):
    """Cut away what stands in front of the outline that is drawn, as in a section: it can lie inside a part, where one would
    neither see one's own line nor snap. The view becomes a parallel one, as Blender's own front view, of the same size: in
    perspective Blender's snapping cuts less deep beside the middle. Only this view, and only seen straight from the front;
    without places, or when the learner turns it: as it was."""
    view, key = space.region_3d, space.as_pointer()
    if places and view.view_perspective != 'CAMERA':
        front = view.view_rotation @ Vector((0, 0, 1))
        high = [Vector(p).dot(front) for p in places]
        size = max((Vector(p) - Vector(places[0])).length for p in places)
        if max(high) - min(high) < .02 * size:
            begin = max(high) + .003 * size
            if view.view_perspective == 'PERSP':
                deep = 3 * size
                eye = (view.view_location + front * view.view_distance).dot(front)
                if key not in OPENED and eye > begin + .1 * size:
                    # a parallel view shows as much before its centre as behind it: the centre goes down so that it begins at the outline
                    here = view.view_location + front * (max(high) - view.view_location.dot(front))
                    view.view_distance = eye - max(high)
                    moved = front * (deep - CUT_UP * size)
                    OPENED[key] = space.clip_end, moved
                    view.view_location = here - moved
                    space.clip_end = 2 * deep
                    view.view_perspective = 'ORTHO'
            return
    if key in OPENED:
        space.clip_end, moved = OPENED.pop(key)
        view.view_location = view.view_location + moved
        if view.view_perspective == 'ORTHO':
            view.view_perspective = 'PERSP'


def centre(space):
    """The middle of this view as the learner would have it without the cut."""
    moved = OPENED.get(space.as_pointer())
    return space.region_3d.view_location + moved[1] if moved else space.region_3d.view_location.copy()


def close_views():
    for window in bpy.context.window_manager.windows if OPENED else ():
        for area in window.screen.areas:
            for space in area.spaces:
                if space.type == 'VIEW_3D':
                    open_view(space)


def show(scene, places, turn, glass=0.):
    """The points at `places`; `turn`: the rotation of the shape, whose Z points away from its face.
    glass: half the size of a clear pane just behind the first point. Blender does not snap to what lies behind a face: without
    it, seen from the front, the mouse may go to the corner of an older part below. Its own corners count as points too: it is
    either large, with corners out of the picture, or there is only one point to go to. The points then stand a hair before
    their places and the pane between the two: older parts often end in the same plane, and their corners would count too."""
    size = max((Vector(p) - Vector(places[0])).length for p in places) or glass
    here = points()
    if len(here) != len(places) or any(o.name not in scene.objects for o in here):
        remove()
        tools = scene.tool_settings
        mesh = bpy.data.meshes.new(NAME + 'mesh')
        mesh.from_pydata([(0, 0, 1)], [], [])       # a lone point faces away from the origin of its object: along Z
        here = [bpy.data.objects.new(NAME + str(i), mesh) for i in range(1, len(places) + 1)]
        if glass:
            behind = 1 - (POINT_UP - PANE_UP) * size
            here[0].data = pane = bpy.data.meshes.new(NAME + 'pane')
            pane.from_pydata([(0, 0, 1), *((x * glass, y * glass, behind) for x, y in PANE)], [], [(1, 2, 3, 4)])
            clear = bpy.data.materials.new(NAME + 'glass')
            clear.diffuse_color = (1, 1, 1, 0)
            pane.materials.append(clear)
        kept = _read(tools)
        here[0][KEEP] = {'scene': scene.name, 'on': kept[0], 'to': kept[1], 'what': ' '.join(kept[2])}
        for o in here:
            o.hide_select = o.hide_render = True
            o.color = (1, 1, 1, 0)
            scene.collection.objects.link(o)
        _write(tools, OURS)
    m = turn.to_matrix().to_4x4()
    for o, p in zip(here, places):
        want = Matrix.Translation(Vector(p) - m.col[2].xyz * (1 - (POINT_UP * size if glass else 0))) @ m
        if any(abs(a - b) > 1e-6 for r, s in zip(want, o.matrix_world) for a, b in zip(r, s)):
            o.matrix_world = want


def remove():
    """The points away, and the learner's view and snap settings back, unless they changed them meanwhile."""
    close_views()
    here = points()
    if not here:
        return
    kept = next((o[KEEP].to_dict() for o in here if KEEP in o), None)
    scene = kept and bpy.data.scenes.get(kept['scene'])
    if scene and _read(scene.tool_settings) == OURS:
        _write(scene.tool_settings, (bool(kept['on']), kept['to'], kept['what'].split()))
    meshes = {o.data for o in here}
    for o in here:
        bpy.data.objects.remove(o)
    for mesh in meshes:
        clear = list(mesh.materials)
        if not mesh.users:
            bpy.data.meshes.remove(mesh)
        for m in clear:
            if m and not m.users:
                bpy.data.materials.remove(m)
