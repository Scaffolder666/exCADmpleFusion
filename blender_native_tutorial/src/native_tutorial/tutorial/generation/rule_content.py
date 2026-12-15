"""Rule-based tutorial content (P1, 2026-12-15): no AI, no semantic guessing.

A reasonable non-AI baseline built only from the validated workflow: which
operators were used, with which measured values, in which order, and how the
decomposition grouped them. Every rule is listed in RULES and is applied the
same way to every part. The content never changes an operation.
"""
from __future__ import annotations

import re
from collections import Counter

try:
    from . import computed_lesson as CL, tutorial_content as TC, workflow as W
except ImportError:
    import computed_lesson as CL
    import tutorial_content as TC
    import workflow as W

VERSION = 'rules-v1'
MAX_CHAPTER_STEPS = 24        # a longer chapter is split at a follow-unit boundary
MAX_UNIT_STEPS = 12           # a longer follow unit is split at an algorithm-group boundary
MAX_KEY_BEATS = 4             # spoken explanations per chapter besides its opening

RULES = [
    'R1 Operation text: tool, shortcut and how-to (exact mm) come from the operator and its arguments (computed_lesson.mechanics); the title is the decomposition\'s own label.',
    'R2 Key steps: Boolean, Bevel and Inset are key (shown longer, explained); every other operation is routine.',
    'R3 Feature family: each algorithm group is mapped by its name to a family (block, cut, add, round shape, edges, holes...).',
    'R4 Phases: families belong to four phases in build order: start the block, shape the body, finish the edges, holes and slots.',
    'R5 Chapters: each run of consecutive operations in one phase is a chapter; one longer than %d operations is split into parts at follow-unit boundaries.' % MAX_CHAPTER_STEPS,
    'R6 Follow units (the learner\'s turns): consecutive operations of one top-level feature (e.g. body3 with all its sub-cuts); one longer than %d operations is split at algorithm-group boundaries.' % MAX_UNIT_STEPS,
    'R7 Spoken script: each chapter opens with a fixed sentence for its phase; then, for the first use of each key operator kind in the chapter (at most %d), one fixed sentence about what that operation does with its measured value.' % MAX_KEY_BEATS,
    'R8 No design intent, purpose or fabrication reason is inferred; chapter reasoning only states what is built and with which operations.',
    'R9 Feature-based (P0-B) groups map to their own phases: outline (draw the flat outline), repeat (Spin duplicates round a circle), join (Union with a base shape), extrude (to thickness).',
]

# R3: algorithm group name -> family; first match wins
FAMILIES = [
    (r'^stock$', 'block'), (r'^floor plan$', 'floor'), (r'^turned body$', 'turned'),
    (r'^wall$', 'wall'), (r'^steps( \d+)?$', 'shaft'), (r'^boss', 'boss'),
    (r'^body\d+', 'cut'), (r'^block\d+', 'add'), (r'^rounds? \d+', 'round'),
    (r'^(fillet|chamfer) ', 'edges'), (r'^(holes|hole\d+|slots)', 'holes'),
    # P0-B feature-based workflows (feature_recon.py, 2026-12-15)
    (r'^block and circle$', 'turned'), (r'^(outline|band|one tooth)$', 'outline'),
    (r'^\d+ teeth$', 'repeat'), (r'^root disk$', 'join'), (r'^extrude$', 'extrude'),
]
# R4: family -> phase
PHASE = {'block': 'start', 'floor': 'start', 'turned': 'start',
         'wall': 'shape', 'shaft': 'shape', 'boss': 'shape', 'cut': 'shape', 'add': 'shape', 'round': 'shape',
         'edges': 'edges', 'holes': 'holes', 'other': 'shape',
         'outline': 'outline', 'repeat': 'repeat', 'join': 'join', 'extrude': 'extrude'}
PHASE_TITLES = {'start': 'Start from a block', 'shape': 'Shape the body',
                'edges': 'Finish the edges', 'holes': 'Holes and slots',
                'outline': 'Draw the outline', 'repeat': 'Repeat it round the circle',
                'join': 'Join into one solid', 'extrude': 'Extrude to thickness'}
PHASE_SPEECH = {
    'start': 'First, make the starting block the size of the whole part.',
    'shape': 'Now shape the body: add a simple shape, move it into place, then cut it away or join it with a Boolean.',
    'edges': 'Next, round or bevel the edges that are sharp in the model.',
    'holes': 'Last, cut the holes and slots: make one cutter, copy it to each place, then cut them all at once.',
    'outline': 'First, draw the outline of the part flat, from a simple shape.',
    'repeat': 'The same shape repeats round a circle: make it once, then copy it with Spin and Duplicates.',
    'join': 'Now add the base shape and join everything into one solid with a Boolean Union.',
    'extrude': 'Last, extrude the flat outline to the thickness of the part.',
}
UNIT_TITLES = {'block': 'Starting block', 'floor': 'Floor plan', 'turned': 'Round main body', 'wall': 'Wall',
               'shaft': 'Shaft steps', 'boss': 'Boss', 'cut': 'Cut away a region', 'add': 'Add a block',
               'round': 'Round shapes', 'edges': 'Edges', 'holes': 'Holes', 'other': 'Feature',
               'outline': 'Outline', 'repeat': 'Circular copies', 'join': 'Join', 'extrude': 'Extrude'}


def family(group):
    for pattern, name in FAMILIES:
        if re.search(pattern, group or ''):
            return name
    return 'other'


def unit_key(group):
    """R6: the top-level feature an algorithm group belongs to."""
    m = re.match(r'^((?:body|block)\d+)', group or '')
    return m.group(1) if m else (group or '')


def _runs(items, key):
    out = []
    for item in items:
        k = key(item)
        if out and out[-1][0] == k:
            out[-1][1].append(item)
        else:
            out.append((k, [item]))
    return out


def follow_units(wf):
    ops = wf['operations']
    units = []
    for key, members in _runs(ops, lambda op: unit_key(op.get('algorithm_group'))):
        parts, current = [], []
        for _, group_ops in _runs(members, lambda op: op.get('algorithm_group')):
            if current and len(current) + len(group_ops) > MAX_UNIT_STEPS:
                parts.append(current);current = []
            current = current + group_ops
        parts.append(current)
        for k, part in enumerate(parts):
            fam = family(part[0].get('algorithm_group'))
            title = _unit_title(fam, part, wf)
            units.append({'id': f'u{len(units) + 1}', 'title': title + (f' ({k + 1})' if len(parts) > 1 else ''),
                          'step_ids': [op['id'] for op in part], 'family': fam})
    return units


def _unit_title(fam, part, wf):
    group = part[0].get('algorithm_group', '')
    if fam == 'edges':
        m = re.match(r'^(fillet|chamfer) ([\d.]+)', group)
        if m:
            return f"{'Round' if m.group(1) == 'fillet' else 'Chamfer'} edges {float(m.group(2)):.3g} mm"
    if fam in ('cut', 'add'):
        added = [op['operator'] for op in part if op['operator'].startswith('mesh.primitive_')]
        shape = ('a cylinder' if 'mesh.primitive_cylinder_add' in added else
                 'a cone' if 'mesh.primitive_cone_add' in added else 'a block')
        ops = Counter(op['args'].get('operation') for op in part if op['operator'] == 'mesh.intersect_boolean')
        adds = fam == 'add' or ops.get('UNION', 0) + ops.get('INTERSECT', 0) > ops.get('DIFFERENCE', 0)
        return ('Add ' if adds else 'Cut away ') + shape
    return UNIT_TITLES[fam]


def _key_sentence(op, scale):
    a = op['args']
    if op['operator'] == 'mesh.intersect_boolean':
        return {'DIFFERENCE': 'Boolean Difference cuts the selected shape out of the part.',
                'UNION': 'Boolean Union joins the selected shape to the part.',
                'INTERSECT': 'Boolean Intersect keeps only the space where the part and the selected shape overlap.'}.get(
            a.get('operation'), 'The Boolean combines the selected shape with the part.')
    if op['operator'] == 'mesh.bevel':
        kind = 'rounds' if a.get('segments', 1) > 1 else 'cuts a flat chamfer on'
        return f"Bevel {kind} the selected edges, {CL._mm(a['offset'], scale)} mm wide."
    if op['operator'] == 'mesh.inset':
        return f"Inset makes a rim {CL._mm(a['thickness'], scale)} mm wide inside the selected face."
    return ''


def chapters(wf, units):
    """R4/R5: runs of one phase, split at unit boundaries when too long."""
    phase_of_unit = [PHASE[u['family']] for u in units]
    out = []
    for phase, members in _runs(list(zip(phase_of_unit, units)), lambda pu: pu[0]):
        parts, current = [], []
        for _, unit in members:
            if current and sum(len(u['step_ids']) for u in current) + len(unit['step_ids']) > MAX_CHAPTER_STEPS:
                parts.append(current);current = []
            current.append(unit)
        parts.append(current)
        for k, part in enumerate(parts):
            out.append((phase, k + 1 if len(parts) > 1 else 0, [i for u in part for i in u['step_ids']]))
    return out


def generate(wf, title=None):
    """Rule-based content for a workflow (R1–R8)."""
    scale = wf.get('source_scale', {}).get('mm_per_unit', 1.)
    ops = {op['id']: op for op in wf['operations']}
    steps = {}
    for op in wf['operations']:                                         # R1, R2
        tool, key, how = CL.mechanics(op, scale)
        key_step = op['operator'] in CL.KEY_OPERATORS
        steps[op['id']] = {'title': op.get('label') or tool, 'tool': tool, 'shortcut': key, 'how': how[:200],
                           'emphasis': 'key' if key_step else 'routine', 'duration': 6 if key_step else 3}
    units = follow_units(wf)                                            # R3, R6
    out = []
    for phase, part, ids in chapters(wf, units):                        # R4, R5
        title_ = PHASE_TITLES[phase] + (f' (part {part})' if part else '')
        script = [{'step_id': ids[0], 'phase': 'TOOL', 'target': 'overview', 'title': title_,
                   'caption': '', 'speech': PHASE_SPEECH[phase], 'confirm': False}]      # R7
        seen = set()
        for i in ids:
            op = ops[i]
            kind = (op['operator'], op['args'].get('operation'))
            if op['operator'] in CL.KEY_OPERATORS and kind not in seen and len(seen) < MAX_KEY_BEATS:
                seen.add(kind)
                script.append({'step_id': i, 'phase': 'WHY', 'target': 'result', 'title': steps[i]['tool'],
                               'caption': '', 'speech': _key_sentence(op, scale), 'confirm': False})
        counts = Counter(steps[i]['tool'] for i in ids)
        used = ', '.join(f'{n}× {t}' for t, n in counts.most_common())
        out.append({'id': f'c{len(out) + 1}', 'title': title_, 'source': 'rule-generated', 'step_ids': ids,
                    'reasoning': f'{len(ids)} operations: {used}.', 'script': script})      # R8
    name = title or (wf.get('source', {}).get('name') or 'Part').rsplit('.', 1)[0].replace('_', ' ')
    return {'format': TC.FORMAT, 'generator': {'name': 'rules', 'version': VERSION, 'rules': RULES},
            'workflow_operations_hash': W.operations_hash(wf),
            'title': name,
            'overview': f'Rebuild {name} in Blender with {len(ops)} operations in {len(out)} chapters.',
            'chapters': out,
            'follow_units': [{k: u[k] for k in ('id', 'title', 'step_ids')} for u in units],
            'steps': steps}
