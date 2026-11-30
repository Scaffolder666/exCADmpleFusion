"""Run inside a background Blender started with --disable-autoexec:

  blender --background --factory-startup --disable-autoexec FILE.blend \
          --python blend_reader.py -- OUT.json

Writes the evaluated (modifiers applied) mesh of visible mesh objects and each
object's modifier stack. Read-only: the opened file is never saved.
"""
import json
import sys

import bpy

out = sys.argv[sys.argv.index('--') + 1]
depsgraph = bpy.context.evaluated_depsgraph_get()
scene = bpy.context.scene
cutters = {m.object.name for o in scene.objects if o.type == 'MESH'
           for m in o.modifiers if m.type == 'BOOLEAN' and getattr(m, 'object', None)}

MOD_KEYS = ('thickness', 'width', 'segments', 'offset', 'operation', 'solver', 'use_axis', 'count',
            'relative_offset_displace', 'levels', 'angle', 'axis', 'merge_threshold', 'limit_method')


def _plain(value):
    try:
        return [round(float(v), 5) if isinstance(v, float) else v for v in value]
    except TypeError:
        return round(value, 5) if isinstance(value, float) else value


vertices, triangles, objects = [], [], []
for obj in scene.objects:
    if obj.type != 'MESH':
        continue
    role = 'boolean cutter' if obj.name in cutters else ('hidden' if obj.hide_get() or obj.hide_render else 'part')
    stack = []
    for m in obj.modifiers:
        entry = {'modifier': m.type.title(), 'name': m.name}
        for key in MOD_KEYS:
            if hasattr(m, key):
                entry[key] = _plain(getattr(m, key))
        if m.type == 'BOOLEAN' and m.object:
            entry['cutter_object'] = m.object.name
        stack.append(entry)
    objects.append({'object': obj.name, 'role': role, 'dimensions': _plain(tuple(obj.dimensions)),
                    'location': _plain(tuple(obj.location)), 'base_vertices': len(obj.data.vertices),
                    'modifiers': stack, 'materials': [s.material.name for s in obj.material_slots if s.material]})
    if role != 'part':
        continue
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    base = len(vertices)
    world = obj.matrix_world
    vertices.extend([list(world @ v.co) for v in mesh.vertices])
    triangles.extend([[base + i for i in t.vertices] for t in mesh.loop_triangles])
    evaluated.to_mesh_clear()

unit = scene.unit_settings
scale_mm = (unit.scale_length or 1.0) * 1000.0
json.dump({'vertices': vertices, 'triangles': triangles, 'objects': objects,
           'unit_scale_mm': scale_mm,
           'materials': sorted({m for o in objects for m in o['materials']})}, open(out, 'w'))
