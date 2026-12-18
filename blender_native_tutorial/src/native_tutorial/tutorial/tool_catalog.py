"""Tool catalog: Blender's own description of its modeling tools, verified.

Run ONLY in a background Blender:

  blender --background --factory-startup --python tool_catalog.py -- OUT.json

For every candidate modeling operator it records Blender's title, description
and parameters (type, range, default, enum items), then runs it once on a
test cube; only operators that complete headless with a changed mesh are kept.
Nothing here is hand-written per tool: new Blender tools in these families
appear automatically. File, script, render and selection operators are never
candidates.
"""
import json
import sys

# Modeling operator families (Edit Mode mesh operators). Interactive-only tools
# (knife, loop cut by mouse, polybuild) fail the headless check and drop out.
FAMILIES = (
    'extrude', 'inset', 'bevel', 'spin', 'screw', 'bridge_edge_loops', 'solidify',
    'subdivide', 'unsubdivide', 'bisect', 'fill', 'grid_fill', 'beautify_fill', 'poke',
    'wireframe', 'offset_edge_loops', 'duplicate', 'delete', 'dissolve', 'symmetrize',
    'intersect', 'primitive_', 'convex_hull', 'edge_face_add', 'flip_normals',
    'remove_doubles', 'merge', 'split', 'rip', 'knife', 'loopcut', 'polybuild',
    'decimate', 'vertices_smooth', 'face_make_planar', 'blend_from_shape',
    'normals_make_consistent',      # Recalculate Outside (Shift+N): a face drawn with F can point inward
)
TRANSFORMS = ('translate', 'rotate', 'resize', 'shrink_fatten', 'push_pull', 'shear',
              'bend', 'tosphere', 'edge_slide', 'vert_slide')
NEVER = ('monkey', 'select', 'hide', 'reveal', 'uv', 'mark_', 'attribute', 'customdata', 'sort',
         'import', 'export', 'paint', 'color', 'normals_tools', 'set_normals', 'smooth_normals',
         'average_normals', 'point_normals', 'shape_propagate', 'separate', 'reveal', 'select_')
SKIP_PARAMS = {'rna_type', 'release_confirm', 'use_accurate', 'mirror', 'orient_matrix',
               'orient_matrix_type', 'constraint_axis', 'snap', 'snap_elements', 'use_snap_project',
               'snap_target', 'use_snap_self', 'use_snap_edit', 'use_snap_nonedit',
               'use_snap_selectable', 'snap_point', 'snap_align', 'snap_normal', 'gpencil_strokes',
               'texture_space', 'remove_on_cancel', 'use_duplicated_keyframes', 'view2d_edge_pan',
               'center_override', 'use_automerge_and_split', 'alt_navigation', 'translate_origin',
               'use_proportional_edit', 'proportional_edit_falloff', 'proportional_size',
               'use_proportional_connected', 'use_proportional_projected', 'calc_uvs', 'align',
               'enter_editmode', 'mouse_dir_constraint', 'mouse_path',
               'use_snap_to_same_target', 'snap_face_nearest_steps', 'cursor_transform'}


# Hidden settings a menu chooses (X ▸ Vertices / Edges / Faces): recorded
# lessons replay the author's choice.
MENU_PARAMS = {'mesh.delete': ('type',)}


def _param(p):
    d = {'type': p.type.lower(), 'description': p.description[:120]}
    if p.type in ('FLOAT', 'INT'):
        n = getattr(p, 'array_length', 0) or 0
        if n:d['length'] = n
        d['min'] = max(p.hard_min, -1e6);d['max'] = min(p.hard_max, 1e6)
        try:d['default'] = list(p.default_array) if n else p.default
        except Exception:pass
        if p.type == 'FLOAT':d['unit'] = p.unit.lower()
    elif p.type == 'BOOLEAN':
        n = getattr(p, 'array_length', 0) or 0
        if n:d['length'] = n
        else:d['default'] = p.default
    elif p.type == 'ENUM':
        d['items'] = [i.identifier for i in p.enum_items]
        if p.is_enum_flag:d['flag'] = True
        else:d['default'] = p.default
    else:
        return None
    return d


def candidates():
    import bpy
    names = []
    for name in dir(bpy.ops.mesh):
        if name.startswith('_') or any(n in name for n in NEVER):continue
        if any(name.startswith(f) for f in FAMILIES):names.append('mesh.' + name)
    names += ['transform.' + n for n in TRANSFORMS if hasattr(bpy.ops.transform, n)]
    return sorted(names)


def describe(idname):
    import bpy
    mod, name = idname.split('.')
    rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
    params = {}
    for p in rna.properties:
        menu=p.identifier in MENU_PARAMS.get(idname,())
        if p.identifier in SKIP_PARAMS or (p.is_hidden and not menu) or p.is_readonly:continue
        d = _param(p)
        if d:params[p.identifier] = d
    return {'title': rna.name, 'description': rna.description, 'params': params,
            'kind': 'primitive' if name.startswith('primitive_') else 'transform' if mod == 'transform' else 'edit'}


SETUPS = ('top_face', 'all', 'top_edges', 'one_edge', 'cutter', 'flipped', 'stacked')


def _fresh_cube(setup='top_face'):
    """A test cube in Edit Mode with one of a few ordinary starting selections."""
    import bpy, bmesh
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    if setup == 'all':
        bpy.ops.mesh.select_mode(type='FACE');bpy.ops.mesh.select_all(action='SELECT')
    elif setup == 'flipped':
        # One face pointing inward, all selected: what tools that fix face direction need.
        bm = bmesh.from_edit_mesh(obj.data);bm.faces.ensure_lookup_table()
        bm.faces[0].normal_flip();bmesh.update_edit_mesh(obj.data)
        bpy.ops.mesh.select_mode(type='FACE');bpy.ops.mesh.select_all(action='SELECT')
    elif setup == 'stacked':
        # A copy of one face lying on the original, all selected: what tools
        # that merge vertices at the same place need (a full Spin leaves the
        # vertices on its axis stacked like this).
        bm = bmesh.from_edit_mesh(obj.data);bm.faces.ensure_lookup_table()
        bmesh.ops.duplicate(bm, geom=[bm.faces[0]]);bmesh.update_edit_mesh(obj.data)
        bpy.ops.mesh.select_mode(type='VERT');bpy.ops.mesh.select_all(action='SELECT')
    elif setup == 'cutter':
        # A second, overlapping shape selected: what Boolean-style tools need.
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1))
    else:
        bm = bmesh.from_edit_mesh(obj.data);bm.faces.ensure_lookup_table()
        top = max(bm.faces, key=lambda f: f.calc_center_median().z)
        if setup == 'top_edges':
            bpy.ops.mesh.select_mode(type='EDGE')
            for e in top.edges:e.select_set(True)
        elif setup == 'one_edge':
            bpy.ops.mesh.select_mode(type='EDGE')
            top.edges[0].select_set(True)
        else:
            bpy.ops.mesh.select_mode(type='FACE');top.select_set(True)
        bmesh.update_edit_mesh(obj.data)
    return obj


def _signature(obj):
    import bpy
    bpy.ops.object.mode_set(mode='OBJECT')
    me = obj.data
    # Actual positions, so symmetric rotations/scales still count as a change.
    # Face winding too, so a tool that only turns faces round counts as a change.
    sig = (len(me.vertices), len(me.edges), len(me.polygons),
           tuple(sorted(tuple(round(c, 4) for c in v.co) for v in me.vertices)),
           tuple(sorted(tuple(round(c, 3) for c in p.normal) for p in me.polygons)))
    bpy.ops.object.mode_set(mode='EDIT')
    return sig


def probe_values(params):
    """Generic: a zero-sized default does nothing, so try a small positive size."""
    out = {}
    for name, d in params.items():
        if d['type'] == 'float' and not d.get('length') and d.get('default') == 0 and d.get('max', 0) >= .1:
            out[name] = max(d.get('min', 0), .1) if d.get('min', 0) > 0 else .1
    return out


def verify(idname):
    """Run headless on a test cube under a few ordinary setups; keep if it works."""
    import bpy
    mod, name = idname.split('.')
    op = getattr(getattr(bpy.ops, mod), name)
    params = describe(idname)['params']
    base = {}
    if mod == 'transform':
        base = {'translate': {'value': (0, 0, .3)}, 'rotate': {'value': .3, 'orient_axis': 'Z'},
                'resize': {'value': (1.2, 1.2, 1.2)}}.get(name, {'value': .2})
    if 'center' in params and 'axis' in params:
        base = {'center': (0, 0, 1), 'axis': (0, 1, 0)}
    if 'plane_co' in params and 'plane_no' in params:
        base = {'plane_co': (0, 0, .2), 'plane_no': (0, 0, 1)}
    last = 'no change'
    for setup in SETUPS:
        for extra in ({}, probe_values(params)):
            obj = _fresh_cube(setup)
            before = _signature(obj)
            try:
                result = op(**{**base, **extra})
            except Exception as exc:
                last = type(exc).__name__ + ': ' + str(exc)[:100];continue
            if 'FINISHED' in result and _signature(bpy.context.active_object) != before:
                return True, setup
            last = 'no change' if 'FINISHED' in result else str(result)
    return False, last


def build():
    import bpy
    tools, rejected = {}, {}
    for idname in candidates():
        try:
            ok, why = verify(idname)
        except Exception as exc:
            ok, why = False, str(exc)[:120]
        if ok:
            tools[idname] = dict(describe(idname), verified_with=why)
        else:
            rejected[idname] = why
    return {'format': 'excadmple.tool-catalog.v1', 'blender_version': bpy.app.version_string,
            'tools': tools, 'rejected': rejected}


if __name__ == '__main__':
    out = sys.argv[sys.argv.index('--') + 1]
    catalog = build()
    with open(out, 'w', encoding='utf8') as handle:
        json.dump(catalog, handle, indent=1, sort_keys=True)
    print(f"[catalog] {len(catalog['tools'])} verified tools, {len(catalog['rejected'])} rejected", flush=True)
