"""One project workflow for a whole assembly (P2, user decision 2026-12-16).

A tutorial reproduces a project: every resolved part is built where the
assembly has it, in one Blender scene, and repeated parts are linked copies
(Alt+D) moved into place. This turns a course (course.py: validated part
workflows + placement plan) into ONE workflow (workflow.py format):

  part 1      its own operations on the lesson's starting plane/cube
  part k > 1  object.part_add (Shift+A at its place, Size for the project unit),
              then its own operations, unchanged except for units and place
  each part   object.place (its rotation, typed in the sidebar) when not upright
  repeats     object.duplicate_linked (Alt+D) + Location/Rotation

Units: every part workflow is rescaled to the course's mm_per_unit (lengths
times k = part mm_per_unit / course mm_per_unit). Places: edit operations run
on an upright object at its assembly location L, so arguments that are points
in the scene (Spin centre, Bisect plane point, added primitive location) move
by L; everything else is unchanged. Modeling operations are never invented:
the geometry is re-checked against the plan in Blender (validate_project.py).

Pure Python: no Blender needed.
"""
from __future__ import annotations

import copy
import math

from . import workflow as W

OBJECT_OPS = ('object.part_add', 'object.place', 'object.duplicate_linked')

# Arguments that are lengths (scaled by k) and those that are points in the
# scene (also moved by the part's location), per operator. Every operator the
# rescaler meets must be listed: unknown operators are refused, never guessed.
LENGTHS = {
    'transform.translate': ('value',), 'mesh.duplicate_move': ('value',),
    'mesh.extrude_region_move': ('distance',), 'mesh.extrude_vertices_move': (),
    'transform.resize': (), 'transform.rotate': (),
    'mesh.merge': (), 'mesh.remove_doubles': ('threshold',), 'mesh.normals_make_consistent': (),
    'mesh.flip_normals': (), 'mesh.intersect_boolean': (), 'mesh.subdivide': (),
    'mesh.spin': ('center',), 'mesh.bisect': ('plane_co',),
    'mesh.bevel': ('offset',), 'mesh.inset': ('thickness', 'depth'),
    'mesh.primitive_cylinder_add': ('radius', 'depth', 'location'),
    'mesh.primitive_cone_add': ('radius1', 'radius2', 'depth', 'location'),
    'mesh.primitive_cube_add': ('size', 'location'),
    'mesh.primitive_uv_sphere_add': ('radius', 'location'),
}
POINTS = {'center', 'plane_co', 'location'}
ROUND = 5


def _r(x):
    return round(float(x), ROUND) + 0.0


def scale_op(op, k, at=(0., 0., 0.)):
    """The operation in project units, on an object whose origin is at `at`."""
    name = op['operator']
    if name not in LENGTHS:
        raise ValueError(f'project: no unit rule for {name}')
    out = copy.deepcopy(op)
    for key in LENGTHS[name]:
        if key not in out['args']:
            continue
        v = out['args'][key]
        if isinstance(v, list):
            v = [x * k + (at[i] if key in POINTS else 0.) for i, x in enumerate(v)]
            out['args'][key] = [_r(x) for x in v]
        else:
            out['args'][key] = _r(v * k)
    return out


def _mat3(m):
    return [[float(m[i][j]) for j in range(3)] for i in range(3)]


def _col_norm(m3, j):
    return math.sqrt(sum(m3[i][j] ** 2 for i in range(3)))


def _mul(a, b):
    return [[sum(a[i][t] * b[t][j] for t in range(3)) for j in range(3)] for i in range(3)]


def _tr(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def rotation_scale(matrix):
    """(R, k, t) of a 4x4 placement: rotation, uniform scale, translation."""
    m3 = _mat3(matrix)
    k = sum(_col_norm(m3, j) for j in range(3)) / 3
    r = [[m3[i][j] / k for j in range(3)] for i in range(3)]
    t = [float(matrix[i][3]) for i in range(3)]
    return r, k, t


def euler_xyz(r):
    """Blender XYZ Euler (radians) of a rotation matrix (R = Rz Ry Rx)."""
    sy = -r[2][0]
    sy = max(-1., min(1., sy))
    y = math.asin(sy)
    if abs(sy) < 1 - 1e-9:
        x = math.atan2(r[2][1], r[2][2])
        z = math.atan2(r[1][0], r[0][0])
    else:                                   # gimbal: Z folded into X
        x = math.atan2(-r[1][2], r[1][1])
        z = 0.
    return [x, y, z]


def euler_matrix(e):
    x, y, z = e
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _mul(rz, _mul(ry, rx))


def _identity(r, tol=1e-6):
    return all(abs(r[i][j] - (1. if i == j else 0.)) < tol for i in range(3) for j in range(3))


def revolved_about_z(wf):
    """The number of Spin steps when the part ends as a full turn about its own
    Z axis through the origin (a turn by a multiple of 360°/steps about that
    axis leaves it unchanged), else 0."""
    for op in wf['operations']:
        a = op.get('args') or {}
        if (op['operator'] == 'mesh.spin' and abs(abs(float(a.get('angle', 0))) - 2 * math.pi) < 1e-3
                and [abs(x) for x in a.get('axis', [0, 0, 0])] == [0., 0., 1.]
                and all(abs(float(c)) < 1e-6 for c in (a.get('center') or [0, 0, 0])[:2])):
            return int(a.get('steps', 0)) or 0
    return 0


def _rz(t):
    return [[math.cos(t), -math.sin(t), 0.], [math.sin(t), math.cos(t), 0.], [0., 0., 1.]]


def simplest_rotation(r, steps, flip):
    """For a revolved part only the direction of its axis matters (a turn about
    the axis leaves the round part where it was; a half turn too when it is
    mirror-symmetric). Among the Euler angles that point the axis the same way,
    the plainest to type: most zero angles, then whole degrees, then the
    smallest. Angles within 0.05° of a whole degree are taken as whole."""
    if not steps:
        return r
    best = None
    for f in ((1., -1.) if flip else (1.,)):
        ax, ay, az = (f * r[0][2], f * r[1][2], f * r[2][2])
        x = math.asin(max(-1., min(1., -ay)))
        forms = [[x, math.atan2(ax, az), 0.],
                 [0., math.acos(max(-1., min(1., az))), math.atan2(ay, ax)]]
        for e in forms:
            deg = [math.degrees(v) for v in e]
            deg = [float(round(d)) if abs(d - round(d)) < .05 else d for d in deg]
            deg = [0. if abs(d) < 1e-9 else d for d in deg]
            score = (sum(abs(d) > 0. for d in deg), sum(d != round(d) for d in deg), sum(abs(d) for d in deg))
            if best is None or score < best[0]:
                best = (score, [math.radians(d) for d in deg])
    return euler_matrix(best[1])


def same_up_to_spin(r_a, r_b, flip=False, tol=1e-4):
    """r_b = r_a followed by a turn about the part's own Z axis (or, for a part
    that is mirror-symmetric across its Z = 0 plane, by a half turn that flips Z)."""
    d = _mul(_tr(r_a), r_b)
    return abs(d[2][2] - 1.) < tol or (flip and abs(d[2][2] + 1.) < tol)


def symmetric_z(points, tol=1e-4):
    """True when the points are their own mirror image across Z = 0."""
    span = max(max(p[i] for p in points) - min(p[i] for p in points) for i in range(3)) or 1.
    q = lambda v: tuple(round(x / (span * tol * 10)) for x in v)
    have = {q(p) for p in points}
    return all(q((p[0], p[1], -p[2])) in have for p in points)


def _fold_unit(ops, k, base_kind):
    """The first part sits on the lesson's starting shape at Blender's default
    size. Its unit change goes into what already sizes that shape, never into
    a new operation: nothing when the shape is merged to one point first;
    else each axis's first factor in the leading Resizes of the whole shape.
    Returns False when that is not enough (an axis never resized)."""
    if abs(k - 1.) < 1e-9:
        return True
    first = ops[0] if ops else {}
    if first.get('operator') == 'mesh.merge' and first['args'].get('type') == 'CENTER' and first.get('select') == 'all_verts':
        return True
    need = {0, 1} if base_kind == 'plane' else {0, 1, 2}
    done = set()
    for op in ops:
        if op['operator'] != 'transform.resize' or op.get('select') not in ('all_faces', 'all_verts', 'keep'):
            break
        v = op['args']['value']
        for i in range(3):
            if i not in done and abs(v[i] - 1.) > 1e-9:
                v[i] = _r(v[i] * k)
                done.add(i)
    return need <= done


def _ops_for(part, wf, k, at, first):
    out = []
    for op in wf['operations']:
        s = scale_op(op, k, at)
        s['id'] = part + ':' + op['id']
        s['part'] = part
        out.append(s)
    if first and not _fold_unit(out, k, wf['base']['kind']):
        raise ValueError(f'{part}: its unit cannot be folded into its own starting operations; start with another part')
    return out


def build(course, workflows, finals=None, name=None, order=None):
    """The project workflow. Returns (workflow, placed): placed maps each
    instance id to its part, rotation (Euler XYZ) and location. `finals`
    (part -> its finished vertices) lets copies of mirror-symmetric revolved
    parts keep the built part's rotation."""
    mm = float(course['mm_per_unit'])
    order = list(order or course['build_order'])        # the part order is the tutorial's; each part's operations are not
    if sorted(order) != sorted(course['build_order']):
        raise ValueError('the project order must list every resolved part once')
    first_part = order[0]
    first_build = next(i for i in course['parts'][first_part]['instances'] if i['action'] == 'build')
    _, _, shift = rotation_scale(first_build['matrix'])        # the first part's origin is the scene's
    ops, placed = [], {}
    for n, part in enumerate(order):
        wf = workflows[part]
        k = float(wf['source_scale']['mm_per_unit']) / mm
        insts = course['parts'][part]['instances']
        build_inst = next(i for i in insts if i['action'] == 'build')
        r, kk, t = rotation_scale(build_inst['matrix'])
        spin = revolved_about_z(wf)
        flip = bool(spin) and bool(finals) and part in finals and symmetric_z(finals[part])
        r = simplest_rotation(r, spin, flip)
        if abs(kk - k) > 1e-4 * max(1., k):
            raise ValueError(f'{part}: plan scale {kk} differs from its unit {k}')
        at = [_r(t[i] - shift[i]) for i in range(3)]
        bid = build_inst['id']
        if n:
            ops.append({'id': part + ':add', 'operator': 'object.part_add', 'mode': 'OBJECT', 'select': 'none',
                        'args': {'kind': wf['base']['kind'], 'size': _r(2 * k), 'location': at},
                        'algorithm_group': 'place', 'label': 'Add ' + part, 'part': part, 'object': bid})
        elif any(abs(x) > 1e-9 for x in at):
            raise ValueError('the first part must sit at the scene origin')
        for op in _ops_for(part, wf, k, at, n == 0):
            op['object'] = bid
            ops.append(op)
        rot = euler_xyz(r)
        if not _identity(r):
            ops.append({'id': part + ':place', 'operator': 'object.place', 'mode': 'OBJECT', 'select': 'none',
                        'args': {'location': at, 'rotation': [_r(x) for x in rot]},
                        'algorithm_group': 'place', 'label': 'Turn ' + part + ' into place', 'part': part, 'object': bid})
        placed[bid] = {'part': part, 'rotation': rot, 'location': at}
        done = [(bid, r, rot, at)]          # placed so far: (id, rotation matrix, Euler, location)
        for inst in insts:
            if inst['action'] != 'duplicate':
                continue
            rd, _, td = rotation_scale(inst['matrix'])
            loc = [_r(td[i] - shift[i]) for i in range(3)]
            # Copy the nearest part already turned the same way (for a revolved
            # part a turn about its own axis does not count): then only its
            # Location changes. Otherwise copy the built part and turn it.
            same = [d for d in done if spin and same_up_to_spin(d[1], rd, flip)]
            if same:
                src = min(same, key=lambda d: sum((a - b) ** 2 for a, b in zip(d[3], loc)))
                rm, rot_d = src[1], src[2]
            else:
                rm = simplest_rotation(rd, spin, flip)
                src, rot_d = done[0], euler_xyz(rm)
            ops.append({'id': part + ':' + inst['id'], 'operator': 'object.duplicate_linked', 'mode': 'OBJECT',
                        'select': 'none', 'args': {'source': src[0], 'location': loc, 'rotation': [_r(x) for x in rot_d]},
                        'algorithm_group': 'repeat', 'label': 'Copy ' + part, 'part': part, 'object': inst['id']})
            placed[inst['id']] = {'part': part, 'rotation': rot_d, 'location': loc}
            done.append((inst['id'], rm, rot_d, loc))
    base = copy.deepcopy(workflows[first_part]['base'])
    wf = {'format': W.FORMAT,
          'source': {'name': name or course.get('name', 'project'), 'course': course.get('name')},
          'generator': {'name': 'project.py', 'method': 'parts in place, project unit, linked copies'},
          'base': base, 'unit': 'Blender units', 'source_scale': {'mm_per_unit': mm},
          'simplified': [], 'not_removed': {}, 'operations': ops, 'validation': None,
          'order': order,
          'parts': {p: {'operations_hash': W.operations_hash(workflows[p]),
                        'mm_per_unit': workflows[p]['source_scale']['mm_per_unit']} for p in order},
          'shift': [_r(x) for x in shift],
          'unresolved': len(course.get('unresolved', []))}
    return wf, placed


def expected_world(points, matrix, shift):
    """A part's own frame points (its lesson units) where the plan puts them."""
    m = matrix
    return [[sum(m[i][j] * p[j] for j in range(3)) + m[i][3] - shift[i] for i in range(3)] for p in points]


# ---------------------------------------------------------------- content

def _say_vec(v, mm):
    return ', '.join(format(x * mm, '.4g') for x in v) + ' mm'


def _deg(r):
    return ', '.join(format(math.degrees(x), '.4g') + '°' for x in r)


def object_text(op, name, mm, first_copy=False):
    """Mechanical text for a whole-part operation (the same for every content
    generator, like the P1 how-text): what to click and what to type."""
    a = op['args']
    if op['operator'] == 'object.part_add':
        kind = a['kind'].title()
        return {'title': f'Add the {name}', 'tool': 'Add  ▸  Mesh  ▸  ' + kind, 'shortcut': 'Shift+A',
                'how': (f"In Object Mode add a {a['kind']} where the {name} goes. In the Adjust Last Operation panel set "
                        f"Size {format(a['size'], '.4g')} and Location {', '.join(format(x, '.4g') for x in a['location'])} "
                        f"({_say_vec(a['location'], mm)} from the first part)."),
                'emphasis': 'key', 'duration': 6}
    if op['operator'] == 'object.place':
        return {'title': f'Turn the {name} into place', 'tool': 'Sidebar  ▸  Item  ▸  Rotation', 'shortcut': 'N',
                'how': f"In Object Mode open the sidebar (N), Item tab, and type Rotation {_deg(a['rotation'])}.",
                'emphasis': 'key', 'duration': 5}
    return {'title': f'Copy the {name}', 'tool': 'Duplicate Linked', 'shortcut': 'Alt+D',
            'how': ("Click the part to copy, press Alt+D and right-click so the copy stays put. "
                    f"In the sidebar (N), Item tab, type Location {', '.join(format(x, '.4g') for x in a['location'])} (= {_say_vec(a['location'], mm)})"
                    + (f" and Rotation {_deg(a['rotation'])}" if first_copy else '') + '.'),
            'emphasis': 'key' if first_copy else 'routine', 'duration': 5 if first_copy else 3}


def _beat(step_id, phase, title, speech, target='result'):
    return {'step_id': step_id, 'phase': phase, 'target': target, 'title': title, 'caption': '',
            'speech': speech, 'confirm': False}


def content(course, project_wf, workflows, course_content, pretty=None):
    """The project's ONE tutorial content from a course content (rules or AI):
    one chapter per part (a row of the hierarchy, a place to skip to), the
    part's own turns and text unchanged, and turns for adding, turning and
    copying it. Nothing here changes an operation."""
    from . import tutorial_content as TC
    pretty = pretty or (lambda p: p)
    mm = float(project_wf['source_scale']['mm_per_unit'])
    ops = project_wf['operations']
    by_part = {}
    for op in ops:
        by_part.setdefault(op['part'], []).append(op)
    order = project_wf['order']
    if order != course_content['part_order']:
        raise ValueError('the project was built in another part order than this content teaches')
    section_of = {p: s for s in course_content['sections'] for p in s['parts']}
    chapters, units, steps = [], [], {}
    gen = course_content.get('generator', {}).get('name')
    source = 'ai-inferred' if gen == 'ai' else 'rule-generated'
    for k, part in enumerate(order):
        pc = course_content['parts'][part]
        c = pc['content']
        name = c.get('title') or pretty(part)
        pops = by_part[part]
        m = lambda sid: part + ':' + sid
        for sid, text in c.get('steps', {}).items():
            steps[m(sid)] = dict(text)
        add = [o for o in pops if o['operator'] == 'object.part_add']
        place = [o for o in pops if o['operator'] == 'object.place']
        copies = [o for o in pops if o['operator'] == 'object.duplicate_linked']
        first_copy = {}
        for o in copies:
            first_copy.setdefault(tuple(o['args']['rotation']), o['id'])
        for o in add + place:
            steps[o['id']] = object_text(o, name, mm)
        for o in copies:
            steps[o['id']] = object_text(o, name, mm, first_copy=first_copy[tuple(o['args']['rotation'])] == o['id'])
        # turns: adding, the part's own turns, turning, copies
        if add:
            units.append({'id': part + ':u-add', 'title': f'Add the {name}', 'step_ids': [add[0]['id']]})
        for u in c['follow_units']:
            units.append({'id': part + ':' + u['id'], 'title': u.get('title', ''), 'step_ids': [m(i) for i in u['step_ids']]})
        if place:
            units.append({'id': part + ':u-place', 'title': f'Turn the {name} into place', 'step_ids': [place[0]['id']]})
        treat = (pc.get('placement') or {}).get('treatment')
        if copies:
            if treat == 'demo' and len(copies) > 1:
                units.append({'id': part + ':u-copy1', 'title': f'Copy the {name}', 'step_ids': [copies[0]['id']]})
                units.append({'id': part + ':u-copies', 'title': f'The other {len(copies) - 1} copies', 'step_ids': [o['id'] for o in copies[1:]]})
            else:
                units.append({'id': part + ':u-copies', 'title': f'Copies of the {name}' if len(copies) > 1 else f'Copy the {name}',
                              'step_ids': [o['id'] for o in copies]})
        # one chapter for the part; its own beats keep their places
        script = []
        for ch in c['chapters']:
            for b in ch.get('script', []):
                script.append(dict(b, step_id=m(b['step_id'])))
        sec = section_of[part]
        intro = (sec.get('intro', '') + ' ').strip() if sec['parts'][0] == part else ''
        if add and script and script[0]['step_id'] == m(c['chapters'][0]['step_ids'][0]) and script[0]['phase'] == 'TOOL':
            opening = script.pop(0)      # the part's opening is said when it is added
            script.insert(0, dict(opening, step_id=add[0]['id'], title=f'Add the {name}'))
        elif add:
            script.insert(0, _beat(add[0]['id'], 'TOOL', f'Add the {name}', f'Next, the {name}.', 'overview'))
        speech = (pc.get('placement') or {}).get('speech', '')
        if place:
            script.append(_beat(place[0]['id'], 'TOOL', 'Into place',
                                (f'Now turn the {name} the way it sits in the engine.' + ('' if copies else ' ' + speech)).strip(),
                                'overview'))
        if copies:
            script.append(_beat(copies[0]['id'], 'TOOL', 'Copies', speech or f'Copy the {name} with Duplicate Linked.', 'overview'))
        reasoning = ' '.join(x for x in (intro, pc.get('intro', ''), c['chapters'][0].get('reasoning', '')) if x).strip()
        chapters.append({'id': f'p{k + 1}', 'title': name,
                         'reasoning': (reasoning or name)[:1800], 'source': source,
                         'step_ids': [o['id'] for o in pops], 'script': script})
    out = {'format': TC.FORMAT, 'generator': dict(course_content.get('generator', {}), project=True),
           'workflow_operations_hash': W.operations_hash(project_wf),
           'title': course_content['title'], 'overview': course_content.get('overview', ''),
           'chapters': chapters, 'follow_units': units, 'steps': steps,
           'sections': [{'title': s['title'], 'parts': list(s['parts'])} for s in course_content['sections']]}
    TC.check(project_wf, out)
    return out
