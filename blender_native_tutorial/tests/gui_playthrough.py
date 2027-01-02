"""Real-GUI regression: drive the INSTALLED add-on through the whole Phone Stand.

Opens the Library, plays at 3x, chooses the optional Tip at the first two
CAD-tool stops (checks that playback holds), presses the local Next at every
first-visit stop, and fails on any Python error. It needs a display; headless:

  BLENDER_USER_RESOURCES=/tmp/excam-profile \\
    python3 blender_native_tutorial/puree_ui/build_native.py --install --blender "$B"
  rm -rf /tmp/excam-profile/config/excadmple/tutorial_library   # fresh first visit
  BLENDER_USER_RESOURCES=/tmp/excam-profile xvfb-run -a -s "-screen 0 1600x1000x24" \\
    "$B" --gpu-backend opengl --python blender_native_tutorial/tests/gui_playthrough.py

Prints 'GUI PLAYTHROUGH PASS' and exits 0, or exits 1. Not a Metal/macOS check.
"""
import bpy, math, os, sys, time, traceback, importlib
from mathutils import Vector

T0 = time.monotonic()
state = {'phase': 'boot', 'seen': set(), 'next': 0, 'tips': 0, 'tip_t': None, 'errors': []}
NAME = 'bl_ext.user_default.excam_puree.native_tutorial'
LOST = os.environ.get('EXCAM_TEST_LOST') == '1'
FROM, TO = (int(os.environ.get('EXCAM_TEST_' + k, '0')) for k in ('FROM', 'TO'))    # play only these steps (TO not included), so a long lesson can run in sections side by side
ENTRY = os.environ.get('EXCAM_TEST_ENTRY', 'demo-phone-stand')   # any ready Library entry
TIPS_REQUIRED = 2 if ENTRY == 'demo-phone-stand' else 0


def log(*a):print('[gui]', *a, flush=True)


def finish(ok, why=''):
    log('GUI PLAYTHROUGH', 'PASS' if ok else 'FAIL', why)
    if os.environ.get('EXCAM_TEST_SAVE'):bpy.ops.wm.save_as_mainfile(filepath=os.environ['EXCAM_TEST_SAVE'], copy=True)     # what the learner built
    bpy.ops.wm.quit_blender()
    if not ok:sys.exit(1)


SHOTS = os.environ.get('EXCAM_TEST_SHOTS')   # optional folder: screenshots of each hold (teacher, learner)


def shot(win, area, region, phase, key):
    if not SHOTS or (phase, key) in state.setdefault('shots', set()):return
    state['shots'].add((phase, key))
    os.makedirs(SHOTS, exist_ok=True)
    import subprocess        # the X display as shown (Blender's own screenshot is black under Xvfb)
    subprocess.run(['import', '-window', 'root', os.path.join(SHOTS, '%02d_%s_%s.png' % (key[0], key[1], phase))])


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    return win, area, next(r for r in area.regions if r.type == 'WINDOW')


SUB_DOABLE = ('scale_tool', 'move_tool', 'add', 'size', 'turn', 'place', 'boolean', 'duplicate', 'scale', 'scale_x', 'scale_y', 'scale_z', 'move_x', 'move_y', 'move_z',
              'spin', 'spin_where', 'spin_turn', 'spin_copies', 'recalc', 'merge_near', 'merge', 'fill', 'first', 'line', 'all')
SPIN_DONE = {}     # step id -> the Spin settings typed so far (the Adjust panel re-runs Spin with them)


STAGE_SHOTS = {int(x) for x in os.environ.get('EXCAM_TEST_STAGE_SHOTS', '').split(',') if x.strip()}   # optional: steps shot at every stage (teacher)
ROUGH = float(os.environ.get('EXCAM_TEST_ROUGH', '1'))   # e.g. 1.1: drags 10 % off, as by hand
NORMAL_LAYOUT = bool(os.environ.get('EXCAM_TEST_LAYOUT'))     # keep Blender's own layout, and open the wrench tab by hand
if NORMAL_LAYOUT:bpy.context.preferences.view.show_splash = False
WRONG_TURN = bool(os.environ.get('EXCAM_TEST_WRONG_TURN'))     # turn each part the wrong way first


MOUSE = bool(os.environ.get('EXCAM_TEST_MOUSE'))     # draw outlines with simulated keys and mouse (Blender needs --enable-event-simulate), one corner wrong first


def by_hand(nt, step, need, acts):
    """An outline as a person draws it: G or E, move, click some pixels beside the number; once at a wrong place, then Ctrl+Z."""
    from bpy_extras.view3d_utils import location_3d_to_region_2d as at
    win, area, region = view3d();points = step['args']['points']
    def ev(kind, value, q, **more):win.event_simulate(type=kind, value=value, x=int(region.x+q.x), y=int(region.y+q.y), **more)
    def press(kind, q, **more):ev(kind, 'PRESS', q, **more);ev(kind, 'RELEASE', q, **more)
    def spot(p):return at(region, area.spaces.active.region_3d, nt.Vector(p)+nt.TEACHER.offset)
    def draw(key, a, b):
        ev('MOUSEMOVE', 'NOTHING', a);yield .1
        press(key, a);yield .15
        for f in (.4, .8, 1.):ev('MOUSEMOVE', 'NOTHING', a+(b-a)*f);yield .06
        press('LEFTMOUSE', b);acts['did'] = time.monotonic();yield .25
    yield 1.6                       # the view has come to the outline
    beside = nt.Vector((5, -4))
    if need == 'first':
        obj = win.view_layer.objects.active
        import bmesh
        yield from draw('G', spot(obj.matrix_world @ next(v.co for v in bmesh.from_edit_mesh(obj.data).verts if v.select)), spot(points[0])+beside)
        return
    for i in range(1, len(points)):
        a, b = spot(points[i-1]), spot(points[i])
        if i == min(2, len(points)-1):
            wrong = a.lerp(b, .5)+nt.Vector((b-a)).orthogonal()*.4
            yield from draw('E', a, wrong)
            for _ in range(12):acts['did'] = time.monotonic();yield .2
            log('  by hand: a wrong corner. Told:', (nt.S['turn'].get('fix') or {}).get('text'));shot(win, area, region, 'wrong', (nt.S['turn']['first'], need))
            press('Z', wrong, ctrl=True);acts['did'] = time.monotonic();yield .5
        yield from draw('E', a, b+beside)
        if i == len(points)//2:shot(win, area, region, 'half', (nt.S['turn']['first'], need))
    log('  by hand: drew', len(points), 'corners')


def pick(step):
    """As the card says: the whole new piece (Select Linked) for a 'linked'
    step, else everything (2026-12-18)."""
    if step.get('select') == 'linked':bpy.ops.mesh.select_linked(delimit=set())
    else:bpy.ops.mesh.select_all(action='SELECT')


def do_sub(nt, step, need, obj):
    """This simulated learner does one operation action (op_actions) with
    ordinary operators, as a person would with the keys or the panel."""
    import bmesh, math
    a = step.get('args') or {};op = step['operator']
    def sel_box():
        bm = bmesh.from_edit_mesh(obj.data);ps = [v.co for v in bm.verts if v.select]
        return [min(p[i] for p in ps) for i in range(3)], [max(p[i] for p in ps) for i in range(3)]
    sub = nt._sub(step, need)
    if need == 'add' and op == 'mesh.intersect_boolean':
        bpy.ops.mesh.primitive_cube_add()          # Shift+A > Mesh > Cube: the cutter
    elif need == 'add':
        getattr(bpy.ops.mesh, op.split('.')[1])(**({'vertices': int(a['vertices'])} if 'vertices' in a else {}))
    elif need == 'size':
        lo, hi = sel_box();base = nt.op_actions._default_dims(op, a)
        bpy.ops.transform.resize(value=[b/max(h-l, 1e-9) for b, l, h in zip(base, lo, hi)])
    elif need == 'turn':
        axis = sub['fields'][0][0][-1];bpy.ops.transform.rotate(value=math.pi/2, orient_axis=axis)
    elif need == 'place':
        lo, hi = sel_box();bpy.ops.transform.translate(value=[c-(l+h)/2 for c, l, h in zip(sub['check']['centre'], lo, hi)])
    elif need == 'boolean':
        bpy.ops.mesh.intersect_boolean(operation=a.get('operation', 'DIFFERENCE'), solver=a.get('solver', 'EXACT'))
    elif need == 'duplicate':
        bpy.ops.mesh.duplicate()
    elif need == 'merge':
        bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.merge('EXEC_DEFAULT', True, type='CENTER')
    elif need == 'fill':
        bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.edge_face_add('EXEC_DEFAULT', True)
    elif need == 'all':
        bpy.ops.mesh.select_all(action='SELECT')
    elif need in ('first', 'line'):       # an outline, drawn by hand: near each corner, not exactly on it
        off = nt.Vector((.01, .01, .01))*min(nt.outline_drawing.near(a['points']))
        here = lambda: obj.matrix_world @ next(v.co for v in bmesh.from_edit_mesh(obj.data).verts if v.select)
        if need == 'first':bpy.ops.transform.translate('EXEC_DEFAULT', True, value=nt.Vector(a['points'][0]) + off - here())
        for p in a['points'][1:] if need == 'line' else ():
            bpy.ops.mesh.extrude_region_move('EXEC_DEFAULT', True, TRANSFORM_OT_translate={'value': nt.Vector(p) + off - here()})
    elif need == 'use':       # one side of an outline, pulled by hand: near the corner, not exactly on it
        a = step['args'];way = nt.Vector(a['direction'])*a['distance']*.98
        bpy.ops.mesh.extrude_region_move('EXEC_DEFAULT', True, TRANSFORM_OT_translate={'value': way})
    elif need == 'merge_near':
        pick(step)
        bpy.ops.mesh.remove_doubles('EXEC_DEFAULT', True)     # recorded like a menu click
    elif need == 'recalc':
        pick(step)
        bpy.ops.mesh.normals_make_consistent('EXEC_DEFAULT', True, inside=False)     # recorded like a menu click
    elif need.startswith('spin'):
        # Mesh > Extrude > Spin runs a whole turn about the 3D cursor; each panel
        # action then changes its settings, which the Adjust panel applies by
        # going back to the mesh before Spin and running it again. This learner
        # keeps its own copy of that mesh (Blender's global undo would also undo
        # the player's scene state, which the panel never does).
        import math
        done = SPIN_DONE.setdefault(step['id'], {})
        me = obj.data
        if need == 'spin':
            done.clear();done.update(angle=2*math.pi, center=tuple(bpy.context.scene.cursor.location), axis=(0., 0., 1.))
            saved = bpy.data.meshes.new('learner before spin');bmesh.from_edit_mesh(me).to_mesh(saved)
            SPIN_DONE[('mesh', step['id'])] = saved
        else:
            if need == 'spin_where':done.update(center=tuple(a.get('center', (0, 0, 0))), axis=tuple(a.get('axis', (0, 0, 1))))
            if need == 'spin_turn':done.update(angle=float(a['angle']), steps=int(a.get('steps', 12)))
            if need == 'spin_copies':done.update(dupli=True)
            bm = bmesh.from_edit_mesh(me);mode = set(bm.select_mode);bm.clear();bm.from_mesh(SPIN_DONE[('mesh', step['id'])]);bm.select_mode = mode;bmesh.update_edit_mesh(me)
        r = bpy.ops.mesh.spin('EXEC_DEFAULT', True, **done)     # undo=True: recorded and undoable like a menu click
        bm = bmesh.from_edit_mesh(me)
        ops = bpy.context.window_manager.operators
        print('[gui]   spin', need, r, 'selected verts', sum(v.select for v in bm.verts), 'of', len(bm.verts),
              'last op', ops[-1].bl_idname if len(ops) else None, flush=True)
    elif need in ('scale_tool', 'move_tool'):
        bpy.ops.wm.tool_set_by_id(name=sub['check']['id'])      # clicked in the toolbar
    elif need.startswith('scale'):
        v = [1., 1., 1.];c = sub['check'];v[c['axis']] = c['value']
        if c['type'] == 'sel_axis_dim':           # typed factor from the default 2-unit cube
            lo, hi = sel_box();v[c['axis']] = c['value']/max(hi[c['axis']]-lo[c['axis']], 1e-9)
        if need == 'scale':v = [c['value']]*3
        v = [x*ROUGH if x != 1. else x for x in v]
        before = sel_box();bpy.ops.transform.resize(value=v)
        print('[gui]   did', need, [round(x, 4) for x in v], 'selection', before, '->', sel_box(), flush=True)
    elif need.startswith('move_'):
        v = [0., 0., 0.];c = sub['check'];v[c['axis']] = c['value']
        if c['type'] == 'sel_axis_centre':
            lo, hi = sel_box();v[c['axis']] = c['value']-(lo[c['axis']]+hi[c['axis']])/2
        bpy.ops.transform.translate(value=[x*ROUGH for x in v])


def learner_mesh_from_frame(obj, frame, project):
    """Replace the learner's mesh with a teacher frame, keeping its selection."""
    from mathutils import Vector
    if obj.mode != 'OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
    verts = frame['vertices']
    if project:verts = [tuple(obj.matrix_world.inverted() @ Vector(v)) for v in verts]
    lines = frame.get('wire_edges') or []
    if lines and not frame['faces'] and len(lines) == len(verts)-1:
        # An outline is drawn stroke by stroke, as a learner does: which side its face looks to later depends on how it began.
        near = {}
        for a, b in lines:near.setdefault(a, []).append(b);near.setdefault(b, []).append(a)
        way = [0]
        while len(way) < len(verts):way.append(next((v for v in near[way[-1]] if v not in way), None))
        if None not in way:
            mesh = bpy.data.meshes.new('learner synced');mesh.from_pydata([verts[0]], [], []);mesh.vertices[0].select = True
            obj.data = mesh;bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_mode(type='VERT')
            for a, b in zip(way, way[1:]):
                bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={'value': obj.matrix_world.to_3x3() @ (Vector(verts[b])-Vector(verts[a]))})
            return
    mesh = bpy.data.meshes.new('learner synced');mesh.from_pydata(verts, frame.get('wire_edges') or [], frame['faces']);mesh.update()
    chosen = {i for f in frame.get('selected_faces') or [] for i in frame['faces'][f]}
    lines = {tuple(sorted(e)) for e in frame.get('selected_edges') or []}    # e.g. the new loop after Ctrl+R
    chosen |= {i for e in lines for i in e}
    for v in mesh.vertices:v.select = v.index in chosen
    for e in mesh.edges:e.select = all(i in chosen for i in e.vertices) and (tuple(sorted(e.vertices)) in lines or bool(frame.get('selected_faces')))
    for f in mesh.polygons:f.select = all(i in chosen for i in f.vertices)
    obj.data = mesh;bpy.ops.object.mode_set(mode='EDIT')


OBJ_DOABLE = ('draw', 'mode', 'pick_part', 'put_away', 'add', 'part_place', 'turn_part', 'pick', 'linked', 'move_copy',
              'obj_translate', 'obj_rotate', 'obj_resize', 'apply', 'mod_add', 'mod_set', 'mod_apply', 'copy_move', 'copy_here', 'join',
              'curve_add', 'curve_pick', 'curve_move', 'curve_bevel', 'convert')
WHOLE_PART = ('OBJECT', 'EDIT_CURVE')       # taught by their own actions (curves: 2026-12-19)


def curve_points_now(obj, points, extruded=False):
    """Edit Mode on the curve with only these control points selected, as a
    click does (a Bezier point takes its handles)."""
    if obj.mode != 'EDIT':bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.curve.select_all(action='DESELECT')
    for s, i in points:
        sp = obj.data.splines[s];pts = sp.bezier_points if sp.type == 'BEZIER' else sp.points
        if extruded:i = len(pts)-1 if i > 0 else 0       # after E the new end point is the selected one
        if sp.type == 'BEZIER':
            p = pts[i];p.select_control_point = p.select_left_handle = p.select_right_handle = True
        else:pts[i].select = True


def curve_do(nt, step, need, obj):
    """This learner's curve actions: Add, click the point, G/E typed, Bevel, Convert."""
    a = step['args']
    if need == 'curve_add':
        object_mode()
        (bpy.ops.curve.primitive_bezier_curve_add if a['kind'] == 'bezier' else bpy.ops.curve.primitive_nurbs_path_add)(location=a['location'])
    elif need == 'curve_pick':
        activate(obj);curve_points_now(obj, a['points'])
    elif need == 'curve_move':
        activate(obj);curve_points_now(obj, a['points'])
        if a['extrude']:
            bpy.ops.curve.extrude_move(TRANSFORM_OT_translate={'value': (0., 0., 0.)})
            curve_points_now(obj, a['points'], extruded=True)
        bpy.ops.transform.translate(value=tuple(a['value']))
        object_mode()
    elif need == 'curve_bevel':
        object_mode();activate(obj)
        obj.data.bevel_depth = a['bevel_depth'];obj.data.bevel_resolution = a['bevel_resolution']
    elif need == 'convert':
        object_mode();activate(obj);bpy.ops.object.convert(target='MESH')


def curve_part(nt, step):
    """This learner's curve the step works on: where it was before the step."""
    i = S_steps(nt).index(step)
    before = next((p for p in S_steps(nt)[i - 1]['placements'] if p['id'] == step['object']), None) if i else None
    return (find_part(nt, before) if before else None) or bpy.context.view_layer.objects.active


def find_part(nt, place):
    """The learner's object at a placement (any name)."""
    # The closest box wins: a pipe and its bore cutter (Standby, 2026-12-21)
    # both lie within the tolerance of each other's place.
    import numpy as np
    near = [it for it in nt._scene_parts() if nt._same_place(it, place)]
    err = lambda it: float(np.abs(it[2] - np.array(place['lo'])).sum() + np.abs(it[3] - np.array(place['hi'])).sum())
    hit = min(near, key=err)[0] if near else None
    if hit is None:      # say what is there, so a failure can be understood
        log('  no part at', place.get('id'), [round(x, 3) for x in place['lo']], [round(x, 3) for x in place['hi']])
        for it in nt._scene_parts():
            log('    have', it[0].name, [round(float(x), 3) for x in it[2]], [round(float(x), 3) for x in it[3]])
    return hit


def built(nt, step, mine):
    """This part is already in place: as many objects sit there as parts
    should (a fresh copy sits on its source until it is moved). Matched one
    to one, as the player's own check does: a 246 mm plate is not also a
    260 mm cube that is still 2 mm thick (CSWA 7.2, 2026-12-19)."""
    wanted = [p for p in step['placements'] if not p.get('given')]
    missing = nt._match_places(wanted, nt._scene_parts(), nt._starts(step))
    same = lambda p: all(abs(a - b) < 1e-6 for a, b in zip(p['lo'] + p['hi'], mine['lo'] + mine['hi']))
    return not any(same(p) for p in missing)


def object_mode():
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def activate(obj):
    for o in tuple(bpy.context.selected_objects):o.select_set(False)
    obj.select_set(True);bpy.context.view_layer.objects.active = obj


def do_obj(nt, step, need):
    """This simulated learner does one Object Mode action (actions.object_actions)
    with ordinary operators and the sidebar's fields, as a person would."""
    from mathutils import Matrix
    a = step['args'];op = step['operator']
    places = {p['id']: p for p in step.get('placements') or []}
    if need.startswith('curve_') or need == 'convert':
        obj = None if need == 'curve_add' else curve_part(nt, step) if need != 'curve_move' else (
            bpy.context.view_layer.objects.active if bpy.context.view_layer.objects.active.type == 'CURVE' else curve_part(nt, step))
        curve_do(nt, step, need, obj);bpy.context.view_layer.update();return
    if need == 'mode' and step.get('mode') == 'EDIT_CURVE':     # Edit Mode on the curve (this part)
        object_mode();obj = find_part(nt, step['part_switch']) if step.get('part_switch') else curve_part(nt, step)
        activate(obj);bpy.ops.object.mode_set(mode='EDIT');return
    object_mode()
    if need == 'add' and op == 'object.primitive_add':    # Shift+A > Mesh > kind, with the panel's settings
        getattr(bpy.ops.mesh, 'primitive_%s_add' % a['kind'])(**a['params'], location=a['location'], rotation=a['rotation'])
    elif need == 'part_place' and op == 'object.primitive_add':
        pass                            # set in the same Add above
    elif need.startswith('obj_'):       # G / R / S, typed value, Enter
        kind, _, nth = need[4:].partition(':')      # obj_resize:2: the second of S X, S Y, S Z in one step
        if a.get('moves'):a = {**a, **a['moves'][int(nth or 1) - 1]}
        if op == 'object.duplicate':        # the copy is pulled along one arrow after the other
            way = 'XYZ'.index(next(x['axis'] for x in nt._subs(step) if x['key'] == need))
            a = {'value': [v if i == way else 0. for i, v in enumerate(a['value'])]}
        if ROUGH != 1.:                   # by eye: one move too far, the next one short
            # A size is off by that share. A place is aimed at the goal on screen, however far the part
            # travels: off by an eighth of that share of the model's size (8 % -> 1 %).
            # A turn is off by at most 8 degrees, which the eye sees.
            # A place or size is off by at most 40 % of the change itself: more is not doing the step.
            r = ROUGH if int(nth or 1) % 2 else 2 - ROUGH;slip = (r - 1)/8*nt._model_span()
            a = {**a, 'value': a['value'] + math.copysign(min(abs(a['value']*(r - 1)), math.radians(8)), a['value']*(r - 1)) if kind == 'rotate' else [x + math.copysign(min(abs(x*(r - 1)), abs(x - 1)*.4), r - 1) for x in a['value']] if kind == 'resize'
                 else [x + math.copysign(min(abs(slip), abs(x)*.4), x*slip) if x else x for x in a['value']]}
        o = a.get('orient', 'GLOBAL')     # G Z Z: the part's own axis
        if kind == 'rotate':    # typed in the viewport, R Y 60 turns +60: the view's operator stores -value
            bpy.ops.transform.rotate(value=-a['value'], orient_axis=a['orient_axis'], orient_type=o)
        else:getattr(bpy.ops.transform, kind)(value=a['value'], orient_type=o)
    elif need == 'put_away':            # click the piece that cut, H
        obj = find_part(nt, next(p for p in step['placements'] if p['id'] == step['put_away'][0]))
        for o in bpy.context.selected_objects:o.select_set(False)
        activate(obj);bpy.ops.object.hide_view_set()
    elif need == 'pick_part':           # click the part this step works on
        activate(find_part(nt, step['part_switch']))
    elif need.startswith('mod_'):        # Properties > Modifiers: Add Modifier, its panel's fields, Apply
        activate(find_part(nt, places[step['object']]))
        if need == 'mod_add':
            before = {m.name for m in bpy.context.active_object.modifiers}
            bpy.ops.object.modifier_add(type=a['type'])
            next(m for m in bpy.context.active_object.modifiers if m.name not in before).name = a['name']
        elif need == 'mod_apply':
            bpy.ops.object.modifier_apply(modifier=a['name'])
        else:
            if a['name'] not in bpy.context.active_object.modifiers:
                # its Add Modifier step had no hold of its own (the action was
                # learned earlier): this learner adds it, as the teacher did
                add = next(s for s in S_steps(nt) if s['operator'] == 'object.modifier_add'
                           and s['object'] == step['object'] and s['args']['name'] == a['name'])
                do_obj(nt, add, 'mod_add')
            mod = bpy.context.active_object.modifiers[a['name']]
            for key, value in a['settings'].items():
                if isinstance(value, dict):value = find_part(nt, places[value['part']])
                elif isinstance(value, list):value = tuple(value)
                setattr(mod, key, value)
    elif need == 'copy_here':           # Shift+D / Alt+D, right-click: it stays where it is
        (bpy.ops.object.duplicate_move_linked if a['linked'] else bpy.ops.object.duplicate_move)()
    elif need == 'copy_move':           # Shift+D / Alt+D, typed value (Z Z = the part's own axis), Enter
        src = bpy.context.active_object
        value = Vector(a['value'])
        if a['orient'] == 'LOCAL':value = src.matrix_world.to_3x3().normalized() @ value
        dup = bpy.ops.object.duplicate_move_linked if a['linked'] else bpy.ops.object.duplicate_move
        dup(TRANSFORM_OT_translate={'value': tuple(value)})
    elif need == 'apply_all':           # the pieces, this part last (active), Object > Convert > Mesh
        object_mode()
        for o in tuple(bpy.context.selected_objects):o.select_set(False)
        for p in a['parts']:find_part(nt, places[p]).select_set(True)
        main = find_part(nt, places[step['object']])
        main.select_set(True);bpy.context.view_layer.objects.active = main
        bpy.ops.object.convert(target='MESH')
    elif need == 'join':                # the pieces, this part last (active), Ctrl+J
        before = {p['id']: p for p in S_steps(nt)[S_steps(nt).index(step) - 1]['placements']}
        main = join_target(nt, step);pieces = []      # also when the learner joins inside a larger turn
        for i in a['parts']:           # where each piece was before the join, one object each
            free = [it for it in nt._scene_parts() if it[0] is not main and it[0] not in pieces]
            pieces.append(next((it for near in (nt._exact_place, nt._same_place) for it in free if near(it, before[i])))[0])
        object_mode()
        for o in tuple(bpy.context.selected_objects):o.select_set(False)
        for o in pieces:o.select_set(True)
        main.select_set(True);bpy.context.view_layer.objects.active = main
        bpy.ops.object.join()
    elif need == 'apply':
        bpy.ops.object.transform_apply(location=a['location'], rotation=a['rotation'], scale=a['scale'])
    elif need == 'add':
        (bpy.ops.mesh.primitive_plane_add if a['kind'] == 'plane' else bpy.ops.mesh.primitive_cube_add)()
    elif need == 'draw':                # drawn with the Add Cube / Add Cylinder tool: true size, where the box is
        p = a['params']
        if a['kind'] == 'cube':bpy.ops.mesh.primitive_cube_add(size=2, location=a['location'], rotation=a['rotation'])
        else:bpy.ops.mesh.primitive_cylinder_add(vertices=p['vertices'], radius=p['radius'], depth=p['depth'], location=a['location'], rotation=a['rotation'])
        if a['kind'] == 'cube':
            obj = bpy.context.active_object;obj.data.transform(Matrix.Diagonal((p['x']/2, p['y']/2, p['z']/2, 1)));obj.data.update()
    elif need == 'part_place':          # the Adjust panel's Size and Location
        obj = bpy.context.active_object
        obj.data.transform(Matrix.Scale(float(a['size'])/2, 4));obj.data.update();obj.location = a['location']
    elif need == 'turn_part':
        bpy.context.active_object.rotation_euler = a['rotation']
    elif need == 'pick' and a.get('with'):       # click one part of the set, Shift+click the others
        for k, p in enumerate([a['source'], *(w['source'] for w in a['with'])]):
            obj = find_part(nt, places[p])
            if not k:activate(obj)
            obj.select_set(True)
    elif need == 'pick':
        src = find_part(nt, places[a['source']])
        if src is None:
            log('  source not found', a['source'], places[a['source']])
            for it in nt._scene_parts():log('   scene', it[0].name, it[1], [round(x, 3) for x in it[2]], [round(x, 3) for x in it[3]])
            raise RuntimeError('the part to copy is not in place')
        activate(src)
    elif need == 'linked':
        bpy.ops.object.duplicate_move_linked(OBJECT_OT_duplicate={'linked': True}, TRANSFORM_OT_translate={'value': (0., 0., 0.)})
    elif need == 'move_copy':
        obj = bpy.context.active_object;obj.location = a['location'];obj.rotation_euler = a['rotation']
    obj = bpy.context.active_object
    log('  did', need, obj.name if obj else None, [round(x, 3) for x in obj.location] if obj else None, obj.data.users if obj else None)


def lost(nt, win, area, region, turn, step, need, key):
    """EXCAM_TEST_LOST=1: this learner goes wrong once in each way (another part clicked, another part moved, one
    face missing, the tool used without it, the wrong mode); the player must say so, and stop once it is put right."""
    now = state.setdefault('lost', {'done': set(), 'at': None});fix = (turn.get('fix') or {}).get('key')
    obj = win.view_layer.objects.active
    if now['at']:
        kind, want, back, since = now['at']
        if want and fix == want:
            if not now.get('seen'):now['seen'] = True;log('  lost:', kind, '->', turn['fix']['title'], '|', turn['fix']['text']);return .8
            shot(win, area, region, 'lost_' + kind, key)
            with bpy.context.temp_override(window=win, area=area, region=region):back()
            now.update(at=(kind, None, None, time.monotonic()), seen=False);return .5
        if want is None and fix is None:now['done'].add(kind);now['at'] = None;log('  put right:', kind);return .5
        if time.monotonic() - since > 6:return finish(False, 'lost learner: %s: wanted %s, player says %s, %s' % (kind, want, turn.get('fix'), S_fix(nt)))
        return .3
    def go(kind, want, wrong, back):
        with bpy.context.temp_override(window=win, area=area, region=region):wrong()
        now['at'] = (kind, want, back, time.monotonic());return .3
    if obj is None:return None
    if step.get('mode') == 'OBJECT' and step['operator'] in nt.FOLLOWED:
        other = next((o for o in win.view_layer.objects if o.type == 'MESH' and o != obj), None)
        if other is None:return None
        if 'part' not in now['done']:return go('part', 'part', lambda: activate(other), lambda: activate(obj))
        if 'moved' not in now['done'] and need != 'pick':
            def shift(by):other.location.x += by;bpy.context.view_layer.update()
            return go('moved', 'undo', lambda: shift(3.), lambda: shift(-3.))
        if 'mode' not in now['done']:return go('mode', 'mode', lambda: bpy.ops.object.mode_set(mode='EDIT'), lambda: bpy.ops.object.mode_set(mode='OBJECT'))
    elif obj.mode == 'EDIT' and need not in ('mode', 'selectmode', 'select', 'look') and nt._selection_guide(turn['first'], turn['first'])[1]:
        import bmesh
        bm = bmesh.from_edit_mesh(obj.data);bm.faces.ensure_lookup_table();picked = [f.index for f in bm.faces if f.select]
        if not picked or nt._selection_progress(turn['first'], turn['first'])[0] == 0:return None
        def choose(ids):
            for f in bmesh.from_edit_mesh(obj.data).faces:f.select_set(f.index in ids)
            bmesh.update_edit_mesh(obj.data)
        if 'face' not in now['done']:return go('face', 'select', lambda: choose([(picked[0] + 1) % len(bm.faces)]), lambda: choose(picked))
        if 'tool' not in now['done']:
            keep = obj.data.copy()        # put back by hand here: Ctrl+Z has no history in a script
            def wrong():
                now['at'] = None;choose([(picked[0] + 1) % len(bm.faces)]);nt.S['picked'] = (turn['first'], nt._selection_progress(turn['first'], turn['first']))
                bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={'value': (0, 0, .7)})
            def back():
                fresh = bmesh.from_edit_mesh(obj.data);fresh.clear();fresh.from_mesh(keep);bmesh.update_edit_mesh(obj.data);choose(picked)
            return go('tool', 'undo', wrong, back)
    return None


def S_fix(nt):return {k: nt.S.get(k) for k in ('picked', 'status')}


def join_target(nt, step):
    """This learner's part the pieces join into: where it was before the join."""
    i = S_steps(nt).index(step)
    before = next(p for p in S_steps(nt)[i - 1]['placements'] if p['id'] == step['object'])
    return find_part(nt, before)


CURVE_STEPS = ('object.curve_add', 'curve.point_move', 'object.curve_settings', 'object.convert')


def S_steps(nt):
    return nt.S['lesson']['steps']


def build_object_step(nt, step):
    """A whole Object Mode step done by this learner, unless already done."""
    if step['operator'] == 'object.part_given':return     # the teacher shows it; nothing to build
    mine = next(p for p in step['placements'] if p['id'] == step['object'])
    if step['operator'].startswith('object.modifier_'):
        obj = find_part(nt, mine)
        mods = {m.name: m for m in obj.modifiers} if obj else {}
        if step['operator'] == 'object.modifier_add' and step['args']['name'] not in mods:do_obj(nt, step, 'mod_add')
        if step['operator'] == 'object.modifier_apply':
            if step['args']['name'] in mods:do_obj(nt, step, 'mod_apply')
        elif step['args'].get('settings'):do_obj(nt, step, 'mod_set')
        bpy.context.view_layer.update();return
    if step['operator'] == 'object.transform_apply':     # Ctrl+A leaves the box as it is: look at the scale itself
        obj = find_part(nt, mine)
        if obj is not None and (step['args'].get('scale') and any(abs(x - 1) > 1e-6 for x in obj.scale) or step['args'].get('rotation') and any(abs(x) > 1e-6 for x in obj.rotation_euler)):
            activate(obj);do_obj(nt, step, 'apply')
        return
    if step['operator'] in CURVE_STEPS:
        op = step['operator']
        if op == 'object.curve_add' and built(nt, step, mine):return
        here = find_part(nt, mine)
        span = max(h-l for l, h in zip(mine['lo'], mine['hi'])) or 1.
        if op == 'curve.point_move' and here is not None and here.type == 'CURVE' and nt._curve_check(
                {'type': 'curve_points', 'points': step['frames'][-1]['curve_points'], 'span': span}, here):return
        if op == 'object.curve_settings' and here is not None and here.type == 'CURVE' and abs(here.data.bevel_depth-step['args']['bevel_depth']) < 1e-6:return
        if op == 'object.convert' and here is not None and here.type == 'MESH':return
        needs = {'object.curve_add': ('curve_add',), 'curve.point_move': ('curve_move',),
                 'object.curve_settings': ('curve_bevel',), 'object.convert': ('convert',)}[step['operator']]
        for need in needs:do_obj(nt, step, need)
        bpy.context.view_layer.update();return
    if step['operator'] == 'object.apply_all':
        if any(find_part(nt, p).modifiers for p in step['placements'] if p['id'] in [step['object'], *step['args']['parts']]):do_obj(nt, step, 'apply_all')
        bpy.context.view_layer.update();return
    if step['operator'] == 'object.join':
        if nt._apart(S_steps(nt).index(step)):do_obj(nt, step, 'join');bpy.context.view_layer.update()
        return
    if built(nt, step, mine):return
    if step['operator'] in ('object.part_add', 'object.primitive_add'):
        for need in ('add', 'part_place'):do_obj(nt, step, need)
    elif step['operator'] == 'object.primitive_draw':
        do_obj(nt, step, 'draw')
    elif step['operator'] == 'object.transform':
        for k in range(len(step['args'].get('moves') or [0])):       # each move in turn, as the learner types them
            do_obj(nt, step, 'obj_'+step['args']['transform']+(':%d' % (k + 1) if k else ''))
    elif step['operator'] == 'object.transform_apply':
        do_obj(nt, step, 'apply')
    elif step['operator'] == 'object.place':
        do_obj(nt, step, 'turn_part')
    elif step['operator'] == 'object.duplicate':
        for need in [x['key'] for x in nt._subs(step) if x['key'] not in ('pick_part', 'hide_part', 'show_parts', 'put_away')]:do_obj(nt, step, need)
    else:
        for need in ('pick', 'linked', 'move_copy'):do_obj(nt, step, need)
    bpy.context.view_layer.update()


def catch_up(nt, steps, project):
    """The scene of a learner who made these steps, exactly."""
    global ROUGH
    rough, ROUGH = ROUGH, 1.
    for o in list(bpy.context.scene.objects):bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    for i, s in enumerate(steps):
        if s.get('mode') in WHOLE_PART:build_object_step(nt, s);continue
        if i + 1 < len(steps) and steps[i + 1].get('object') == s.get('object') and steps[i + 1].get('mode') not in WHOLE_PART:continue
        k = i
        while steps[k].get('mode') not in WHOLE_PART:k -= 1
        obj = find_part(nt, next(p for p in steps[k]['placements'] if p['id'] == s['object']))
        activate(obj);learner_mesh_from_frame(obj, s['frames'][-1], project);object_mode();bpy.context.view_layer.update()
    ROUGH = rough;log('caught up', len(steps), 'steps,', len(bpy.context.scene.objects), 'parts')


def step():
    try:
        nt = importlib.import_module(NAME);S = nt.S
        win, area, region = view3d();t = time.monotonic()-T0
        if state['phase'] == 'boot':
            if t < 2:return .5
            if not NORMAL_LAYOUT:
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.screen.screen_full_area()
            state['phase'] = 'open';return 1.
        if state['phase'] == 'open':
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.view3d.excam_open_studio()
                bpy.ops.view3d.excam_play(entry_id=ENTRY)
            bpy.context.window_manager.excadmple_speed = 3.
            state['phase'] = 'play';return 1.
        if S.get('error'):return finish(False, 'player error: '+str(S['error']))
        if FROM and not state.get('caught_up'):
            if not S.get('lesson'):return .3
            state['caught_up'] = state['started'] = True;S['turn'] = None
            with bpy.context.temp_override(window=win, area=area, region=region):catch_up(nt, S['lesson']['steps'][:FROM], S['lesson'].get('project'))
            nt._hud_action(bpy.context, area, region, 'GOTO', FROM);return .5
        if TO and S.get('lesson') and not S.get('overview_active') and nt.engine.position(S['lesson'], S['elapsed'])['index'] >= TO:
            return finish(True, 'steps %d to %d, %d turns' % (FROM, TO - 1, state.get('you', 0)))
        p = nt.engine.position(S['lesson'], S['elapsed']) if S.get('lesson') else None
        key = ('overview',) if S.get('overview_active') or not p else (p['index'], p['stage'])
        if S.get('overview_active') and S.get('lesson') and not state.get('ov_logged'):state['ov_logged'] = True;log('overview text:', nt.engine.overview_text(S['lesson']))
        if key not in state['seen']:state['seen'].add(key);log('at', key, 'mode', bpy.context.object.mode if bpy.context.object else None)
        if key[0] in STAGE_SHOTS and ('stage', key) not in state.setdefault('shots', set()):
            state['stage_t'] = state.get('stage_t') if state.get('stage_key') == key else time.monotonic();state['stage_key'] = key
            if time.monotonic()-state['stage_t'] > .6:shot(win, area, region, 'stage', key)    # the teacher mid-stage
        said = S.get('clip')
        if said and said['n'] >= 0 and said['todo'][said['n']]['kind'] == 'callout' and said['t'] > 2.:
            if ('callout', (said['step'], 'callout')) not in state.get('shots', set()):log('callout after step', said['step'], repr(said['todo'][said['n']]['say']))
            shot(win, area, region, 'callout', (said['step'], 'callout'))    # the author's sentence with its line
        if S.get('tip_hold'):
            if state['tip_t'] is None:state['tip_t'] = (time.monotonic(), S['elapsed']);return .3
            if time.monotonic()-state['tip_t'][0] > 2.:
                if abs(S['elapsed']-state['tip_t'][1]) > 1e-6:return finish(False, 'tip did not hold playback')
                nt._hud_action(bpy.context, area, region, 'GUIDE_NEXT', None);state['tip_t'] = None
                if S.get('tip_hold'):return finish(False, 'Next did not end the tip')
            return .3
        turn = S.get('turn')
        if turn and turn['first'] == nt.START:
            # Start turn: this simulated learner sets up the teacher's base with
            # normal operations, one at a time, following the card's prompt.
            st = state.setdefault('start', {'seen': [], 't': time.monotonic()})
            if not st['seen'] or st['seen'][-1] != turn['state']:st['seen'].append(turn['state'])
            if turn['ok_at']:
                log('start turn prompts:', st['seen'])
                if nt._base_kind() == 'plane' and 'start_add' not in st['seen']:return finish(False, 'start turn never asked for the plane')
                # 2026-12-10 (user): a cube lesson starts from Blender's default cube, no delete/add.
                if nt._base_kind() == 'cube' and S.get('start_uids') and set(st['seen'])-{'waiting'} != {'match'}:   # 'waiting' is only the state before the first check
                    return finish(False, 'start turn asked to rebuild the default cube: '+str(st['seen']))
                log('start explain:', turn.get('explain'))
                nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None);state['started'] = True;return .3
            with bpy.context.temp_override(window=win, area=area, region=region):
                if turn['state'] == 'start_mode':bpy.ops.object.mode_set(mode='OBJECT')
                elif turn['state'] in ('start_delete', 'start_clear'):bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete()
                elif turn['state'] == 'start_add':
                    (bpy.ops.mesh.primitive_plane_add if nt._base_kind() == 'plane' else bpy.ops.mesh.primitive_cube_add)()
            if time.monotonic()-st['t'] > 15.:return finish(False, 'start turn not accepted: '+str(st['seen']))
            return 1.
        if turn and turn.get('action'):
            # One-UI-action hold (2026-12-08): this simulated learner does the
            # action in its own Blender; the hold must tick it and go on.
            acts = state.setdefault('actions', {'done': set(), 'key': None})
            key = (turn['first'], turn['action'])
            if acts['key'] != key:
                if acts.get('did_need'):acts['done'].add(acts['did_need'])   # done by this learner (it may have ended as 'ahead')
                log('action hold', key, turn['needs'], nt._practice_level())
                if any(f < turn['first'] for f, _ in acts.get('skipped', ())) and acts.get('synced') != turn['first']:
                    # An earlier action needed a real mouse (a drag or a click on
                    # given faces) and was skipped, so this learner's mesh lacks
                    # it: start this step from the teacher's state before it,
                    # as a learner who did those steps would.
                    acts['synced'] = turn['first'];acts['skipped'] = {k for k in acts['skipped'] if k[0] >= turn['first']}
                    step = S['lesson']['steps'][turn['first']]
                    if step.get('mode') not in WHOLE_PART:
                        with bpy.context.temp_override(window=win, area=area, region=region):
                            learner_mesh_from_frame(win.view_layer.objects.active, step['frames'][0], S['lesson'].get('project'))
                        log('  learner mesh set to the teacher state before', turn['first'], 'after skipped mouse actions')
                        S.setdefault('op_ref', {})[turn['first']] = nt._learner_parts()    # the step begins here; the swap is not the learner's work
                acts.update(key=key, at=(time.monotonic(), S['elapsed']), did=False, did_need=None, frozen=nt.TEACHER.gesture_progress());return .3   # a new hold: the same action (two Adds) is done again
            if abs(S['elapsed']-acts['at'][1]) > 1e-6:return finish(False, 'action hold did not hold playback')
            if abs(nt.TEACHER.gesture_progress()-acts['frozen']) > .02:return finish(False, 'teacher hand did not wait at the action')
            if turn['first'] == 2 and not state.get('ahead') and ENTRY == 'demo-phone-stand':
                # This learner does step 2 in one go (tool, face, drag): the
                # teacher must count it and skip its own demonstration.
                state['ahead'] = turn['first']
                frame = S['lesson']['steps'][turn['first']]['frames'][-1]
                obj = win.view_layer.objects.active
                with bpy.context.temp_override(window=win, area=area, region=region):bpy.ops.object.mode_set(mode='OBJECT')
                mesh = bpy.data.meshes.new('learner ahead');mesh.from_pydata(frame['vertices'], frame.get('wire_edges') or [], frame['faces']);mesh.update()
                obj.data = mesh;return .3
            if state.get('ahead') == turn['first']:return .3
            # The teacher shows and explains first; this learner waits for "Your turn" (2026-12-08).
            if turn.get('phase') == 'show':
                if turn['ok_at']:return finish(False, 'hold ended while the teacher was still showing')
                if time.monotonic()-acts['at'][0] > .8:shot(win, area, region, 'show', key)
                return .3
            if acts.get('you') != key:
                acts['you'] = key;state['you'] = state.get('you', 0)+1;log('  your turn:', turn.get('you'))
                return .7        # let the learner's hints draw before acting
            if turn.get('more') and not turn.get('more_open') and state['tips'] < 2 and 'tool' in turn['needs']:
                # Select-first steps: the tool card's tip moved to the tool hold's "Tell me more" (2026-12-12).
                nt._hud_action(bpy.context, area, region, 'TURN_MORE', None)
                if not S['turn'].get('more_open'):return finish(False, 'Tell me more did not open on the tool hold')
                state['tips'] += 1;log('  tool tip (Tell me more):', turn['more']);return .3
            if SHOTS and ('you', key) not in state.get('shots', set()):
                log('  drag hint:', nt._drag_hint(), nt._learner_selection_world())
            shot(win, area, region, 'you', key)
            step = S['lesson']['steps'][turn['first']]
            need = next((it['key'] for it in turn.get('checklist') or () if not it['done']), turn['needs'][0])
            if turn['ok_at']:
                acts['done'].update(turn['needs']);return .3
            if NORMAL_LAYOUT and need.startswith('mod_'):
                # This learner clicks the wrench tab; the light must then move on to the button inside.
                props = next(a for a in win.screen.areas if a.type == 'PROPERTIES').spaces.active
                if props.context != 'MODIFIER':
                    if props.type != 'PROPERTIES' or nt._properties_place(nt._sub(step, need))[1].type != 'NAVIGATION_BAR':return finish(False, 'the wrench tab is not lit')
                    props.context = 'MODIFIER';log('  opened the wrench tab');return .8
                if nt._properties_place(nt._sub(step, need))[1].type != 'WINDOW':return finish(False, 'the button in the wrench tab is not lit')
                shot(win, area, region, 'button', key)
            tool = nt._part_tool(step, nt._sub(step, need))
            if tool and not turn.get('fix') and win.view_layer.objects.active and win.view_layer.objects.active.mode == 'OBJECT':
                # Moving, turning or sizing a part by hand: the tool is lit until this learner clicks it, then the hand shows the pull.
                with bpy.context.temp_override(window=win, area=area, region=region):
                    lit = nt._focus_ui()
                    if lit is not None:
                        if lit != ('tool', tool):return finish(False, 'the tool to click is not lit: %s'%(lit,))
                        bpy.ops.wm.tool_set_by_id(name=tool);log('  picked', tool);return .9
                shot(win, area, region, 'pull', key)
            if turn.get('fix') and not LOST and acts.get('fix') != (key, turn['fix']['text']):acts['fix'] = (key, turn['fix']['text']);log('  told to put right:', turn['fix']['text'])
            if LOST:
                wait = lost(nt, win, area, region, turn, step, need, key)
                if wait is not None:return wait
            if need == 'look' and acts.get('did_need') != need:
                # The side to click faces away: this learner turns the view until it shows.
                acts['did'] = time.monotonic();acts['did_need'] = need
                normal = nt.camera.facing(step['frames'][0]) or (0, 1, 0)
                area.spaces.active.region_3d.view_rotation = nt.Vector((normal[0]+.3, normal[1]+.2, normal[2]+.4)).to_track_quat('Z', 'Y')
                log('  turned the view toward', [round(x, 2) for x in normal]);return .5
            wrong = state.setdefault('wrong_turns', {})
            if need == 'obj_rotate' and WRONG_TURN and wrong.get(key, 0) != 'back':
                # First the wrong way: this must not be ticked, unless the part looks the same either way.
                a = dict(step['args']);first = key not in wrong
                if not first and time.monotonic()-wrong[key] < 2.5:return .3
                with bpy.context.temp_override(window=win, area=area, region=region):do_obj(nt, dict(step, args=dict(a, value=-a['value'] if first else a['value'])), need)
                log('  turned', step['part'], 'the wrong way' if first else 'back: the wrong turn was not ticked')
                wrong[key] = time.monotonic() if first else 'back';return .3
            if step.get('mode') in WHOLE_PART and acts.get('did_need') != need and need.partition(':')[0] in OBJ_DOABLE:
                acts['did'] = time.monotonic();acts['did_need'] = need
                with bpy.context.temp_override(window=win, area=area, region=region):do_obj(nt, step, need)
                return .3
            if acts.get('did_need') != need and (need in SUB_DOABLE or need == 'use' and nt.camera.draws_side(step)):
                acts['did'] = time.monotonic();acts['did_need'] = need
                if MOUSE and need in ('first', 'line') and step['operator'] == nt.outline_drawing.OPERATOR:
                    hand = by_hand(nt, step, need, acts);bpy.app.timers.register(lambda: next(hand, None));return .3
                with bpy.context.temp_override(window=win, area=area, region=region):
                    obj = win.view_layer.objects.active
                    if obj.mode != 'EDIT':bpy.ops.object.mode_set(mode='EDIT')
                    do_sub(nt, step, need, obj)
                return .3
            if acts.get('did_need') != need and need in ('mode', 'tool', 'selectmode') or (need == 'select' and str(step.get('select')).startswith('all_')):
                acts['did'] = time.monotonic();acts['did_need'] = need
                with bpy.context.temp_override(window=win, area=area, region=region):
                    obj = win.view_layer.objects.active
                    if need == 'mode' and step.get('part_switch'):
                        object_mode();hit = find_part(nt, step['part_switch'])
                        if hit is not None:activate(hit);obj = hit
                    if obj.mode != 'EDIT':bpy.ops.object.mode_set(mode='EDIT')
                    if need == 'tool':bpy.ops.wm.tool_set_by_id(name=nt.teacher.TOOL_IDS[step['operator']])
                    if need == 'selectmode':
                        m = nt.blender_look.select_mode(step.get('select'))
                        win.scene.tool_settings.mesh_select_mode = tuple(x == m for x in nt.blender_look.SELECT_MODES)
                    if need == 'select':bpy.ops.mesh.select_all(action='SELECT')
                return .3
            if need == 'select' and not str(step.get('select')).startswith('all_') and acts.get('did_need') != need:
                # Clicking the teacher's parts: this learner selects the same
                # vertices when its mesh is the teacher's (built turns), else skips.
                frame = step['frames'][0];obj = win.view_layer.objects.active
                with bpy.context.temp_override(window=win, area=area, region=region):
                    if obj.mode != 'EDIT':bpy.ops.object.mode_set(mode='EDIT')
                    import bmesh
                    bm = bmesh.from_edit_mesh(obj.data)
                    ids = {i for f in frame.get('selected_faces') or [] for i in frame['faces'][f]}|{i for e in frame.get('selected_edges') or [] for i in e}
                    if len(bm.verts) == len(frame['vertices']) and ids:
                        for f in bm.faces:f.select_set(False)
                        for e in bm.edges:e.select_set(False)
                        for v in bm.verts:v.select_set(False)
                        bm.verts.ensure_lookup_table()
                        for i in ids:bm.verts[i].select_set(True)
                        bm.select_flush(True);bmesh.update_edit_mesh(obj.data)
                        acts['did'] = time.monotonic();acts['did_need'] = need;return .3
            if need == 'segments':           # in the tool's bar; Blender keeps it for the next edges
                spec = nt._sub(step, need)['check']
                setattr(win.workspace.tools.from_space_view3d_mode('EDIT_MESH', create=False).operator_properties(spec['operator']), spec['name'], spec['value'])
                print('[gui] SEGMENTS', turn['first'], spec['value']);acts['did'] = time.monotonic();acts['did_need'] = need;return .3
            if need == 'select' and not str(step.get('select')).startswith('all_') or need in ('operation', 'use'):
                acts.setdefault('skipped', set()).add((turn['first'], need))
                nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None);return .3     # clicking given edges/faces or the panel's menu needs a real mouse: skipped
            if acts['did'] and time.monotonic()-acts['did'] > (25. if MOUSE else 6.):return finish(False, 'action hold did not tick %s: %s / %s / mode %s'%(need, turn.get('checklist'), S.get('status'), win.view_layer.objects.active.mode))
            if not acts['did']:nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None)
            return .3
        if turn and state.get('ahead') is not None and turn['last'] == state['ahead'] and not turn.get('action'):
            return finish(False, 'learner was ahead on step %d but still got its turn'%turn['last'])
        if turn:
            # The learner's turn: the clock must hold; the first turn is built
            # by this simulated learner (auto-check must pass), the second is
            # replayed once, the rest are skipped.
            mark = state.setdefault('turn_mark', {})
            if mark.get('last') != turn['last']:
                mark.clear();mark.update(last=turn['last'], at=(time.monotonic(), S['elapsed']));state['turns'] = state.get('turns', 0)+1
                return .3
            if time.monotonic()-mark['at'][0] < 1.:return .2
            if abs(S['elapsed']-mark['at'][1]) > 1e-6:return finish(False, 'turn did not hold playback')
            build_all = ENTRY != 'demo-phone-stand'     # long lessons: build every turn, so later steps start from the teacher's shape
            if (state['turns'] == 1 or build_all) and not mark.get('built') and S['lesson'].get('project'):
                # Whole parts: add, turn and copy them with Object Mode operators.
                # A grown turn can also hold the part's own edit steps: their
                # result goes on the active part (the one just added) before
                # the next Object Mode step, as in the edit-only branch below.
                steps = S['lesson']['steps'][turn['first']:turn['last']+1]
                with bpy.context.temp_override(window=win, area=area, region=region):
                    run_start = {}
                    for k, st in enumerate(steps):
                        if st.get('part_switch'):       # another part: this learner clicks it first
                            object_mode();hit = find_part(nt, st['part_switch'])
                            if hit is not None:activate(hit)
                        if st.get('mode') in WHOLE_PART:build_object_step(nt, st);continue
                        run_start.setdefault(st.get('object'), st)
                        if k+1 < len(steps) and steps[k+1].get('mode') not in WHOLE_PART and steps[k+1].get('object') == st.get('object'):continue
                        first = run_start.pop(st.get('object'))['frames'][0]       # where this part was before its run
                        obj = find_part(nt, {'id': st.get('object'), 'lo': [min(v[i] for v in first['vertices']) for i in range(3)],
                                             'hi': [max(v[i] for v in first['vertices']) for i in range(3)]}) or bpy.context.view_layer.objects.active
                        activate(obj)
                        if obj.mode != 'OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
                        frame = st['frames'][-1];inv = obj.matrix_world.inverted()
                        mesh = bpy.data.meshes.new('learner built turn')
                        mesh.from_pydata([tuple(inv @ nt.Vector(v)) for v in frame['vertices']], frame.get('wire_edges') or [], frame['faces'])
                        mesh.update();obj.data = mesh;log('  built edit steps up to', turn['first']+k, 'on', obj.name)
                mark['built'] = time.monotonic();return .3
            if (state['turns'] == 1 or build_all) and not mark.get('built'):
                frame = S['lesson']['steps'][turn['last']]['frames'][-1]
                obj = win.view_layer.objects.active
                if obj.mode != 'OBJECT':
                    with bpy.context.temp_override(window=win, area=area, region=region):bpy.ops.object.mode_set(mode='OBJECT')
                verts = frame['vertices']
                if S['lesson'].get('project'):      # the teacher's frames are in the scene; a mesh is in its object's space
                    inv = obj.matrix_world.inverted();verts = [tuple(inv @ nt.Vector(v)) for v in verts]
                mesh = bpy.data.meshes.new('learner built turn');mesh.from_pydata(verts, frame.get('wire_edges') or [], frame['faces']);mesh.update()
                chosen = {i for f in frame.get('selected_faces') or [] for i in frame['faces'][f]}   # the teacher's selection after it (e.g. a new cutter)
                for v in mesh.vertices:v.select = v.index in chosen
                for e in mesh.edges:e.select = all(i in chosen for i in e.vertices)
                for f in mesh.polygons:f.select = all(i in chosen for i in f.vertices)
                obj.data = mesh;mark['built'] = time.monotonic()
                last_op = S['lesson']['steps'][turn['last']].get('operator')
                if last_op in nt.FACE_DIRECTION_ONLY:
                    # These turns are judged on the learner's own last command
                    # (nothing changes on the surface), so run it from the menu.
                    with bpy.context.temp_override(window=win, area=area, region=region):
                        bpy.ops.object.mode_set(mode='EDIT')
                        if S['lesson']['steps'][turn['last']].get('select') != 'linked' or not chosen:bpy.ops.mesh.select_all(action='SELECT')
                        getattr(bpy.ops.mesh, last_op.split('.')[1])('EXEC_DEFAULT', True)
                    log('  ran', last_op, 'on the built turn')
                return .3
            if mark.get('built') and (not state.get('checked') or build_all):
                if turn['ok_at']:
                    if not state.get('checked'):log('auto-check accepted the learner\'s turn:', turn.get('feedback'))
                    state['checked'] = True
                    nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None);return .3    # Next
                if time.monotonic()-mark['built'] > 6.:
                    if not build_all:return finish(False, 'auto-check did not accept the built turn: '+str(turn['state']))
                    log('built turn not accepted:', turn['first'], turn['last'], turn['state'], turn.get('feedback'))
                    for it in nt._scene_parts():log('   scene', it[0].name, it[1], [round(x, 3) for x in it[2]], [round(x, 3) for x in it[3]])
                    nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None)
                return .3
            if state['turns'] == 2 and not state.get('replayed'):
                state['replayed'] = True
                nt._hud_action(bpy.context, area, region, 'TURN_REPLAY', None)
                if S.get('turn') or S['elapsed'] > nt.engine.step_start(S['lesson'], turn['first'])+.5:return finish(False, 'Replay did not rewind the turn')
                mark.clear();return .3
            nt._hud_action(bpy.context, area, region, 'TURN_SKIP', None);return .3
        if nt.TOUR.waiting and S.get('callout_more') and state['tips'] < 2 and not S.get('card_more'):
            nt._hud_action(bpy.context, area, region, 'TIP', None);state['tips'] += 1;return .3
        if nt.TOUR.waiting:
            nt._hud_action(bpy.context, area, region, 'GUIDE_NEXT', None);state['next'] += 1;return .4
        if S.get('lesson') and not S['playing'] and S['elapsed'] >= nt.engine.total_seconds(S['lesson'])-.01:
            if state['tips'] < TIPS_REQUIRED:return finish(False, 'tips offered %d/%d'%(state['tips'], TIPS_REQUIRED))
            if not state.get('checked') and nt._practice_level() in nt.adapt.FINE_LEVELS:
                # A short lesson can end before the turn size grows past single
                # actions, so no whole turn is ever judged. Then the learner's
                # finished model (built above with ordinary operators, one action
                # at a time) must pass the same auto-check against the result.
                last = len(S['lesson']['steps'])-1
                verdict = nt._check_turn(0, last)
                log('final result check (lesson ended at %s level):'%nt._practice_level(), verdict[0], verdict[2])
                skipped = sorted(state.get('actions', {}).get('skipped', set()))
                if verdict[0] != 'match':return finish(False, 'final result not accepted: %s (skipped actions %s)'%(verdict[0], skipped))
                state['checked'] = True
            if not state.get('checked'):return finish(False, 'no learner turn was auto-checked')
            if not state.get('started'):return finish(False, 'no start turn')
            if state.get('ahead') is None and ENTRY == 'demo-phone-stand':return finish(False, 'the learner-ahead case never ran')
            acts = state.get('actions', {});got = acts.get('done', set())|({acts['did_need']} if acts.get('did_need') else set())
            want = {'mode', 'tool', 'selectmode'} if ENTRY == 'demo-phone-stand' else {'mode'} if any(x.get('mode') == 'EDIT_MESH' for x in S['lesson']['steps'][FROM:TO or None]) else set()
            want |= set(filter(None, os.environ.get('EXCAM_TEST_SUBS', '').split(',')))     # operation actions that must have been held
            if not want <= got:return finish(False, 'action holds ticked only %s'%sorted(got))
            if not state.get('you'):return finish(False, 'no "Your turn" after the teacher showed an action')
            log('action holds ticked:', sorted(got))
            return finish(True, 'stops %d, tips %d, turns %d, cues %d, %.0fs'%(state['next'], state['tips'], state.get('turns', 0), len(state['seen']), t))
        # Longer computed lessons get proportionally more time (3x playback plus stops).
        limit = 240 + (nt.engine.total_seconds(S['lesson'])/3*2 if S.get('lesson') else 0)
        if S.get('lesson'):limit += 8*sum(len(nt._subs(st)) for st in S['lesson']['steps'])   # each operation action: shown, then done
        if t > limit:return finish(False, 'timeout at %s (%.0fs; lesson %.0fs at 3x)'%(key, t, S['elapsed']))
        return .25
    except Exception:
        log(traceback.format_exc());return finish(False, 'exception')


bpy.app.timers.register(step, first_interval=1.)
