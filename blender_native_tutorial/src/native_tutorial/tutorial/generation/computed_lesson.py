"""Join program-computed build steps with AI-written teaching. Pure Python.

The geometry (operators, args, selections, order) comes only from
decompose.py. The AI sees a compact list of feature groups and returns
decision chapters and explanations; it cannot change any step. Anything it
leaves out or puts out of order is repaired here, never trusted.
"""
import math
import re

PHASE_TARGETS = {'TOOL': ('tool', 'overview'), 'SELECT': ('geometry', 'overview'), 'OPERATE': ('geometry',),
                 'PARAMETER': ('result',), 'WHY': ('result', 'overview')}
KEY_OPERATORS = ('mesh.intersect_boolean', 'mesh.bevel', 'mesh.inset')

TOOLS = {
    'mesh.primitive_cube_add': ('Add Cube', 'Shift+A'),
    'mesh.primitive_cylinder_add': ('Add Cylinder', 'Shift+A'),
    'mesh.primitive_cone_add': ('Add Cone', 'Shift+A'),
    'transform.resize': ('Scale', 'S'),
    'mesh.bisect': ('Bisect', ''),
    'mesh.intersect_boolean': ('Intersect (Boolean)', ''),
    'mesh.bevel': ('Bevel', 'Ctrl+B'),
    'mesh.extrude_region_move': ('Extrude', 'E'),
    'mesh.inset': ('Inset Faces', 'I'),
    'mesh.duplicate_move': ('Duplicate', 'Shift+D'),
    'transform.translate': ('Move', 'G'),
    # P0-B feature-based workflows (2026-12-15)
    'mesh.spin': ('Spin', ''),
    'mesh.merge': ('Merge', 'M'),
    'mesh.extrude_vertices_move': ('Extrude', 'E'),
    'mesh.edge_face_add': ('Make Edge/Face', 'F'),
    'mesh.normals_make_consistent': ('Recalculate Outside', 'Shift+N'),
    'mesh.remove_doubles': ('Merge by Distance', 'M'),
    # Fusion timeline lessons (tools/f3d_replay/to_lesson.py, 2026-12-17)
    'mesh.primitive_plane_add': ('Add Plane', 'Shift+A'),
    'mesh.primitive_circle_add': ('Add Circle', 'Shift+A'),
    'mesh.extrude_region': ('Extrude', 'E'),
    'transform.rotate': ('Rotate', 'R'),
}


def _mm(x, scale):
    return f'{float(x) * scale:.3g}'


def _pick(step, _key, rest):
    """'Select all (A), …' when the whole mesh is meant; a 'linked' step is
    only the piece the selection touches (Ctrl+L), so the rest stays
    unselected for a later Boolean (2026-12-18)."""
    if step.get('select') == 'linked':
        return 'Ctrl+L to select the whole new piece, ' + rest
    return 'Select all (A), ' + rest


def mechanics(step, scale):
    """Tool, shortcut and exact 'how' text from the computed arguments (mm)."""
    op, a = step['operator'], step['args']
    tool, key = TOOLS.get(op, (step.get('title', 'Operation'), ''))
    if op == 'mesh.primitive_cube_add':
        how = 'Shift+A ▸ Mesh ▸ Cube (it appears at the 3D cursor).'
    elif op == 'mesh.primitive_cylinder_add':
        how = f"Shift+A ▸ Mesh ▸ Cylinder: radius {_mm(a['radius'], scale)} mm, depth {_mm(a['depth'], scale)} mm."
    elif op == 'mesh.primitive_cone_add':
        how = (f"Shift+A ▸ Mesh ▸ Cone: radii {_mm(a['radius1'], scale)} / {_mm(a['radius2'], scale)} mm, "
               f"depth {_mm(a['depth'], scale)} mm.")
    elif op == 'transform.resize' and step.get('starting_shape') == 'plane':
        how = (f"S, then scale the plane to {_mm(2 * float(a['value'][0]), scale)} × "
               f"{_mm(2 * float(a['value'][1]), scale)} mm.")
    elif op == 'transform.resize':
        base = 2 if step.get('group') in ('floor plan', 'stock') or step.get('starting_shape') == 'cube' else 1     # default plane/cube is 2 m, cutters are added at 1
        axes = [(axis, float(v)) for axis, v in zip('XYZ', a['value']) if abs(float(v) - 1) > 1e-6]
        if len(axes) == 1:
            axis, f = axes[0]
            how = f'S, {axis}, then type {f:.4g}: {_mm(f * base, scale)} mm along {axis}.'
        else:
            dims = ' × '.join(_mm(float(v) * base, scale) for v in a['value'])
            how = f'S, then scale to {dims} mm.'
    elif op == 'mesh.extrude_region_move' and 'distance' not in a:
        how = 'With the end edge selected, E, then move it (next step).'
    elif op == 'mesh.extrude_region_move':
        d = float(a['distance'])
        how = f"E, then type {_mm(abs(d), scale)} mm {'up' if d > 0 else 'down'}."
    elif op == 'mesh.inset':
        how = f"Select the top face, I, then type {_mm(a['thickness'], scale)} mm."
    elif op == 'transform.translate':
        moved = ', '.join(f'{axis} {_mm(v, scale)}' for axis, v in zip('XYZ', a['value']) if abs(v) > 1e-9)
        how = f'G, then move it {moved} mm into place.'
    elif op == 'mesh.duplicate_move':
        moved = ', '.join(f'{axis} {_mm(v, scale)}' for axis, v in zip('XYZ', a['value']) if abs(v) > 1e-9)
        how = f'Shift+D, then move the copy {moved} mm.'
        if step.get('select') == 'loose_parts':
            how = f'Select every cutter so far (L over each), Shift+D, then move the copies {moved} mm.'
    elif op == 'mesh.bisect' and a.get('use_fill') is False:
        how = 'Select all (A), Mesh ▸ Bisect along the edge of the outline; enable Clear Outer.'
    elif op == 'mesh.bisect':
        how = 'Mesh ▸ Bisect along the slanted face; enable Clear Outer and Fill.'
    elif op == 'mesh.spin':
        deg = abs(math.degrees(float(a['angle'])))
        turn = 'anticlockwise' if float(a['angle']) < 0 else 'clockwise'    # Blender: positive turns clockwise seen from +Z
        ax = [float(x) for x in a.get('axis', (0, 0, 1))]
        k = max(range(3), key=lambda i: abs(ax[i]))
        if k != 2 or ax[2] < 0:
            # Seen from the tip of the axis a positive angle turns clockwise;
            # the front view looks at the tip of -Y, the right view at +X.
            flip = (ax[k] < 0) != (k == 1)
            turn = (('clockwise' if turn == 'anticlockwise' else 'anticlockwise') if flip else turn) + \
                ' seen from ' + ('the front' if k == 1 else 'the right' if k == 0 else 'above')
        at = ', '.join(f"{n} {_mm(v, scale)}" for i, (n, v) in enumerate(zip('XYZ', a['center'])) if i != k)
        how = (f"Spin about the {'XYZ'[k]} axis at {at} mm: {deg:.4g}° {turn}, {a['steps']} steps"
               + (', Duplicates on.' if a.get('dupli') else '.'))
        if step.get('select') == 'linked':
            how = 'Ctrl+L to select the whole piece, then ' + how[0].lower() + how[1:]
    elif op == 'mesh.merge':
        how = 'Select all (A), M ▸ At Center: the plane becomes one vertex.'
    elif op == 'mesh.extrude_vertices_move':
        how = 'E on the selected vertex, then move it along the edge (next step).'
    elif op == 'mesh.edge_face_add':
        how = _pick(step, 'A', 'then F: the drawn outline becomes one face.')
    elif op == 'mesh.remove_doubles':
        how = _pick(step, 'A', 'M ▸ By Distance: points lying on top of each other become one.')
    elif op == 'mesh.normals_make_consistent':
        how = _pick(step, 'A', 'Mesh ▸ Normals ▸ Recalculate Outside (Shift+N): every face points outward.')
    elif op == 'mesh.intersect_boolean':
        how = f"Ctrl+L to select the new shape, then Face ▸ Intersect (Boolean) ▸ {a.get('operation', 'DIFFERENCE').title()}."
        if step.get('select') == 'keep':
            how = f"With the new shape selected: Face ▸ Intersect (Boolean) ▸ {a.get('operation', 'DIFFERENCE').title()}."
        if step.get('select') == 'loose_parts':
            how = f"Select every cutter (L over each), then Face ▸ Intersect (Boolean) ▸ {a.get('operation', 'DIFFERENCE').title()}."
        if step.get('select') == 'copies':
            how = f"Select the shape and each copy (L over each), then Face ▸ Intersect (Boolean) ▸ {a.get('operation', 'DIFFERENCE').title()}."
        if 'cutter_size' in a:
            how = 'Shift+A ▸ Cube sized to the cutter, then Face ▸ Intersect (Boolean).'
    elif op == 'mesh.primitive_plane_add':
        turned = ', Rotation ' + ' '.join(f'{n} {math.degrees(float(r)):.4g}°' for n, r in zip('XYZ', a.get('rotation', (0, 0, 0))) if abs(float(r)) > 1e-9) \
            if any(abs(float(r)) > 1e-9 for r in a.get('rotation', (0, 0, 0))) else ''
        at = ', '.join(_mm(v, scale) for v in a.get('location', (0, 0, 0)))
        how = f"Shift+A ▸ Mesh ▸ Plane. In the Adjust Last Operation panel: Size {_mm(a.get('size', 2), scale)} mm, Location {at} mm{turned}."
    elif op == 'mesh.primitive_circle_add':
        at = ', '.join(_mm(v, scale) for v in a.get('location', (0, 0, 0)))
        fill = 'N-Gon' if a.get('fill_type') == 'NGON' else 'Nothing'
        how = (f"Shift+A ▸ Mesh ▸ Circle. In the Adjust Last Operation panel: Vertices {a.get('vertices', 32)}, "
               f"Radius {_mm(a['radius'], scale)} mm, Fill Type {fill}, Location {at} mm.")
    elif op == 'mesh.extrude_region':
        how = 'E on the selected face, then move it (next step).'
        if step.get('select') == 'linked':
            how = 'Ctrl+L to select the whole new face, then E and move it (next step).'
    elif op == 'transform.rotate':
        how = f"R, {a.get('orient_axis', 'Z')}, then type {math.degrees(float(a['angle'])):.4g}."
    elif op == 'mesh.bevel' and a.get('affect') == 'VERTICES':
        how = (f"Select the corner vertices, Ctrl+Shift+B (Bevel Vertices): width {_mm(a['offset'], scale)} mm, "
               f"{a.get('segments', 1)} segment(s).")
    elif op == 'mesh.bevel':
        n = len(step['select']['edges_on']) if isinstance(step.get('select'), dict) else 1
        how = f"Select the {n} edge(s), Ctrl+B: width {_mm(a['offset'], scale)} mm, {a.get('segments', 1)} segment(s)."
    else:
        how = ''
    return tool, key, how


def describe_groups(lesson):
    """Compact, measured description of each computed feature group for the AI."""
    scale = lesson['source_scale']['mm_per_unit']
    center = lesson['source_scale']['center_mm']
    groups = []
    for step in lesson['steps']:
        g = step['group']
        if not groups or groups[-1]['group'] != g:
            groups.append({'group': g, 'operations': []})
        a = step['args'];op = step['operator'].split('.')[-1]
        if 'location' in a:
            placed_later = not any(a['location'])        # added at the 3D cursor, moved by the next step
            where = 'the 3D cursor' if placed_later else [round(c * scale + o, 1) for c, o in zip(a['location'], center)]
            if 'radius' in a:
                op += f" r={_mm(a['radius'], scale)}mm depth={_mm(a['depth'], scale)}mm at {where}"
            elif 'radius1' in a:
                op += f" r={_mm(a['radius1'], scale)}->{_mm(a['radius2'], scale)}mm depth={_mm(a['depth'], scale)}mm at {where}"
            else:
                op += f' at {where}'
        elif step['operator'] == 'transform.translate':
            op += ' into place at ' + str([round(c * scale + o, 1) for c, o in zip(a['value'], center)])
        elif step['operator'] == 'mesh.duplicate_move':
            op += ' by ' + '×'.join(_mm(v, scale) for v in a['value']) + ' mm'
        elif 'value' in a and g == 'floor plan':
            op += ' floor plan to ' + '×'.join(_mm(v * 2, scale) for v in a['value'][:2]) + ' mm'
        elif 'value' in a:
            op += ' to ' + '×'.join(_mm(v * (2 if g == 'stock' else 1), scale) for v in a['value']) + ' mm'
        elif 'distance' in a:
            op += f" {_mm(a['distance'], scale)}mm along Z"
        elif 'thickness' in a:
            op += f" {_mm(a['thickness'], scale)}mm (wall thickness)"
        elif 'operation' in a:
            op += ' ' + a['operation']
        elif 'offset' in a:
            op += f" width={_mm(a['offset'], scale)}mm segments={a.get('segments', 1)} on {len(step['select']['edges_on'])} edge(s)"
        groups[-1]['operations'].append(op)
        groups[-1].setdefault('step_ids', []).append(step['id'])
    return groups


def _text(value, limit):
    return re.sub(r'\s+', ' ', str(value or '')).strip()[:limit]


def _enforce_finding(finding, ids, steps, script):
    """A flagged measured finding makes its step a key step with a spoken beat (2026-12-06)."""
    sid = finding.get('step_id')
    if not finding.get('flagged') or sid not in ids:
        return
    step = next(s for s in steps if s['id'] == sid)
    step['teaching'] = dict(step.get('teaching') or {}, emphasis='key')
    step['duration'] = max(step.get('duration', 3), 6)
    beat = next((b for b in script if b['step_id'] == sid and b['speech']), None)
    silent = next((b for b in script if b['step_id'] == sid and b['phase'] == 'WHY'), None)
    if beat is None and silent is not None:
        beat = silent
        beat.update(speech=_text(finding['speech'], 1000), speech_short=_text(finding['speech_short'], 300))
        beat['caption'] = beat['caption'] or _text(finding['measured'] + ': ' + finding['consequence'], 250)
    if beat is None:
        beat = {'step_id': sid, 'phase': 'WHY', 'target': 'result', 'title': _text(finding['measured'], 100).capitalize(),
                'caption': _text(finding['measured'] + ': ' + finding['consequence'], 250),
                'speech': _text(finding['speech'], 1000), 'speech_short': _text(finding['speech_short'], 300),
                'confirm': False}
        rank = (ids.index(sid), list(PHASE_TARGETS).index('WHY'))
        at = next((k for k, b in enumerate(script)
                   if (ids.index(b['step_id']), list(PHASE_TARGETS).index(b['phase'])) > rank), len(script))
        script.insert(at, beat)
    if not beat['confirm'] and beat['caption'] and sum(b['confirm'] for b in script) < 2:
        beat['confirm'] = True


def _feature(title):
    """'Left gusset rib' -> 'left gusset rib' (keeps 'M5', 'L-bracket')."""
    t = title.strip()
    return t[0].lower() + t[1:] if len(t) > 1 and t[1].islower() else t


VERB_START = re.compile(r'^(carve|cut|add|make|create|remove|drill|bore|shape|form|build|join|subtract|trim|round|bevel|chamfer)\b', re.I)
CUT_WORDS = {'DIFFERENCE': 'Cut the {} out', 'UNION': 'Join the {} on', 'INTERSECT': 'Keep where the {} overlaps'}


def _name_steps(steps, group_text):
    """Say what a routine step makes (user request 2026-12-19: no nameless
    'Add a cube'): 'Add a cone for the left shelf mount hole', then 'Size the
    cone along Z', 'Move the cone into place'. Uses the AI's feature title of
    the step's group; without one the title stays."""
    shape = {}
    for step in steps:
        info = group_text.get(step['group'])
        name = _text(info.get('title'), 60) if isinstance(info, dict) else ''
        title = step.get('title') or ''
        m = re.fullmatch(r'Add (cube|cone|cylinder|sphere|plane|torus)', title)
        if m:
            shape[step['group']] = m.group(1)
            if name and not VERB_START.match(name):
                step['title'] = f"Add a {m.group(1)} for the {_feature(name)}"
            continue
        sh = shape.get(step['group'])
        if step['operator'] == 'mesh.intersect_boolean' and sh:
            # A feature cut with two shapes (a countersink cone, then the screw
            # hole's cylinder): each Boolean says which shape it uses; the last
            # one keeps the feature's name (set in merge).
            later = [s for s in steps[steps.index(step) + 1:] if s['group'] == step['group'] and s['operator'] == 'mesh.intersect_boolean']
            if later:
                step['title'] = CUT_WORDS.get((step.get('args') or {}).get('operation'), 'Cut the {} out').format(sh)
            continue
        if sh and title == 'Move into place':
            step['title'] = f'Move the {sh} into place'
        elif sh and title.startswith('Size the cube') and sh != 'cube':
            step['title'] = title.replace('the cube', 'the ' + sh, 1)


def merge(lesson, reply, key_geometry=None):
    """Apply the AI's chapters/explanations to the computed steps; repair order."""
    steps = lesson['steps']
    scale = lesson['source_scale']['mm_per_unit']
    group_text = reply.get('groups') if isinstance(reply.get('groups'), dict) else {}
    for step in steps:
        tool, key, how = mechanics(step, scale)
        info = group_text.get(step['group'], {}) if isinstance(group_text.get(step['group']), dict) else {}
        is_key = step['operator'] in KEY_OPERATORS
        step.update(tool=tool, shortcut=key, how=how[:200], duration=6 if is_key else 3,
                    teaching={'emphasis': 'key' if is_key else 'routine', 'focus': 'detail'})
        step['title'] = _text(info.get('title'), 80) or step.get('title', tool) if is_key else step.get('title', tool)
        if step['operator'] == 'mesh.bisect':
            step['tool_why'] = 'Bisect gives the cutter the exact slanted face; modeling the angle by hand would only approximate it.'
        if is_key and info.get('tool_why'):
            step['tool_why'] = _text(info['tool_why'], 160)
        if is_key and info.get('tip'):
            step['tip'] = _text(info['tip'], 160)
    _name_steps(steps, group_text)
    # Chapter of each group: the AI's choice, repaired to execution order.
    order = []
    for s in steps:
        if s['group'] not in order:
            order.append(s['group'])
    decisions = [d for d in reply.get('decisions', []) if isinstance(d, dict)]
    chosen = {}
    for k, d in enumerate(decisions):
        for g in d.get('groups', []) or []:
            chosen.setdefault(g, k)
    current, assign = 0, {}
    for g in order:
        k = chosen.get(g, current)
        current = max(current, k)            # never jump back to an earlier chapter
        assign[g] = current
    out = []
    for k, d in enumerate(decisions or [{'title': 'Build the part'}]):
        ids = [s['id'] for s in steps if assign.get(s['group'], 0) == k]
        if not ids:
            continue
        script = []
        last = (-1, -1)
        for beat in d.get('script', []) or []:
            if not isinstance(beat, dict) or beat.get('step_id') not in ids:
                continue
            phase = beat.get('phase')
            if phase not in PHASE_TARGETS:
                continue
            target = beat.get('target')
            if target not in PHASE_TARGETS[phase]:
                target = PHASE_TARGETS[phase][0]          # repair: the phase's usual target
            key = (ids.index(beat['step_id']), list(PHASE_TARGETS).index(phase))
            if key <= last:
                continue
            last = key
            clean = {'step_id': beat['step_id'], 'phase': phase, 'target': target,
                     'title': _text(beat.get('title'), 100), 'caption': _text(beat.get('caption'), 250),
                     'speech': _text(beat.get('speech'), 1000), 'confirm': bool(beat.get('confirm')) and bool(beat.get('caption'))}
            if beat.get('speech_short'):
                clean['speech_short'] = _text(beat['speech_short'], 300)   # concise version (2026-12-06)
            for extra in ('visual_prompt', 'image_caption'):
                if beat.get(extra):
                    clean[extra] = _text(beat[extra], 400)
            script.append(clean)
        while sum(b['confirm'] for b in script) > 2:
            next(b for b in reversed(script) if b['confirm'])['confirm'] = False
        decision = {'id': f'd{len(out) + 1}', 'title': _text(d.get('title'), 120) or 'Build the part',
                    'reasoning': _text(d.get('reasoning'), 1800) or 'Steps computed from the uploaded geometry.',
                    'source': 'context-supported' if d.get('source') == 'context-supported' else 'ai-inferred',
                    'step_ids': ids}
        if not any(b['speech'] for b in script):
            key_step = next((i for i in ids if any(s['id'] == i and s['operator'] in KEY_OPERATORS for s in steps)), ids[-1])
            script = [{'step_id': key_step, 'phase': 'WHY', 'target': 'result', 'title': decision['title'],
                       'caption': '', 'speech': decision['title'] + '.', 'confirm': False}]
        for finding in (key_geometry or {}).get('findings', []):
            _enforce_finding(finding, ids, steps, script)
        decision['script'] = script
        out.append(decision)
    result = dict(lesson)
    result['decisions'] = out
    if key_geometry:
        result['key_geometry'] = key_geometry
    for key, limit in (('title', 120), ('description', 1200), ('overview', 600)):
        if reply.get(key):
            result[key] = _text(reply[key], limit)
    result.setdefault('overview', result.get('title', 'Part') + '.')
    result['method'] = 'computed-from-brep'
    return result
