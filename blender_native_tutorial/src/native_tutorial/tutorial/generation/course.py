"""Multi-part course: several validated part workflows plus their placement
in one assembly (P2, 2026-12-16).

A course holds what is BUILT, never how it is taught:
  - one validated workflow per part (unchanged, bound by its operations hash);
  - the placement plan (multipart_plan.py): every instance of a part, with
    the matrix from the part's lesson frame to the assembly scene;
  - the unresolved parts (no validated workflow; never replaced by imported
    geometry);
  - facts computed from these, for the tutorial generators: part sizes,
    intermediate geometry after each operation, which parts share an
    operation sequence, and how instances sit relative to each other.

A course content (rules or AI) says how to TEACH the course and is checked
against it by `check`; `assemble` turns course + content into one player
lesson per part, each with its operations copied from the workflow
unchanged.

Pure Python: no Blender, CadQuery, numpy or AI.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections import Counter, defaultdict

try:
    from . import computed_lesson as CL, tutorial_content as TC, workflow as W
except ImportError:
    import computed_lesson as CL
    import tutorial_content as TC
    import workflow as W

FORMAT = 'excample.course.v1'
CONTENT_FORMAT = 'excample.course-content.v1'
TREATMENTS = ('full', 'guided', 'practice')
PLACEMENTS = ('demo', 'brief', 'practice')


# ----------------------------------------------------------------- geometry

def _apply(m, p):
    return [sum(m[r][c] * p[c] for c in range(3)) + m[r][3] for r in range(3)]


def _bbox(points):
    lo = [min(p[i] for p in points) for i in range(3)]
    hi = [max(p[i] for p in points) for i in range(3)]
    return lo, hi


def _r(x, n=3):
    return float(f'{x:.{n}g}')


def _signature(wf):
    """The operation sequence without its numbers."""
    out = []
    for op in wf['operations']:
        a = op.get('args', {})
        out.append(op['operator'] + (':' + a['operation'] if 'operation' in a else ''))
    return out


def _stage_name(wf, i):
    return wf['operations'][i].get('algorithm_group') or ''


def part_facts(name, wf, compiled):
    """Size and the intermediate geometry after each operation (from the
    validated compile's own frames)."""
    scale = wf.get('source_scale', {}).get('mm_per_unit', 1.)
    states = []
    for op, step in zip(wf['operations'], compiled['steps']):
        fr = step['frames'][-1]
        vs = fr['vertices']
        lo, hi = _bbox(vs) if vs else ([0] * 3, [0] * 3)
        tool, key, how = CL.mechanics(op, scale)
        states.append({'id': op['id'], 'stage': op.get('algorithm_group', ''), 'operator': op['operator'],
                       'tool': tool, 'how': how[:200],
                       'after': {'vertices': len(vs), 'faces': len(fr['faces']),
                                 'size_mm': [_r((hi[i] - lo[i]) * scale) for i in range(3)]}})
    final = states[-1]['after'] if states else {}
    return {'part': name, 'operations': len(wf['operations']),
            'method': (wf.get('generator') or {}).get('method', ''),
            'stages': [k for k, _ in _runs([s['stage'] for s in states])],
            'size_mm': final.get('size_mm'), 'states': states}


def _runs(items):
    out = []
    for x in items:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return out


# ------------------------------------------------------------------- course

def build(name, plan, workflows, compiled, assembly=None):
    """The course for one assembly. `workflows`/`compiled` map part -> dict.
    Every resolved part must be validated; unresolved parts stay listed."""
    parts, order = {}, []
    for a in plan['actions']:
        p = a['part']
        if p not in workflows:
            raise ValueError(f'no workflow for resolved part {p}')
        if p not in parts:
            wf = workflows[p]
            if (wf.get('validation') or {}).get('status') != 'validated':
                raise ValueError(f'{p}: workflow is not validated')
            parts[p] = {'operations_hash': W.operations_hash(wf), 'instances': []}
            order.append(p)
        parts[p]['instances'].append({'id': a['id'], 'parent': a.get('parent'), 'matrix': a['matrix'],
                                      'action': a['action'], 'source': a.get('source')})
    names = {}
    if assembly:
        names = {n['id']: n.get('product') or n.get('instance') for n in assembly['nodes']}
    course = {'format': FORMAT, 'name': name, 'mm_per_unit': plan['mm_per_unit'],
              'build_order': order,            # first appearance in the STEP file
              'parts': parts,
              'unresolved': [{'id': u['id'], 'part': u['part']} for u in plan.get('unresolved', [])],
              'assembly_names': {k: v for k, v in names.items() if '/' not in k or k.count('/') == 1}}
    course['facts'] = facts(course, workflows, compiled)
    return course


def course_hash(course):
    rec = {'parts': {p: v['operations_hash'] for p, v in sorted(course['parts'].items())},
           'instances': {p: [i['id'] for i in v['instances']] for p, v in sorted(course['parts'].items())}}
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def facts(course, workflows, compiled):
    """What the generators may use. Everything is measured, nothing inferred."""
    per = {p: part_facts(p, workflows[p], compiled[p]) for p in course['build_order']}
    for p in per:
        per[p]['instances'] = len(course['parts'][p]['instances'])
        per[p]['assemblies'] = dict(Counter(course['assembly_names'].get(i['parent'], i['parent'])
                                            for i in course['parts'][p]['instances']))
    # parts that share an operation sequence (same steps, other numbers)
    sig = defaultdict(list)
    for p in course['build_order']:
        sig[tuple(_signature(workflows[p]))].append(p)
    same = [v for v in sig.values() if len(v) > 1]
    # parts that share the sequence of their stages (e.g. profile -> revolve)
    stage = defaultdict(list)
    for p in course['build_order']:
        stage[tuple(per[p]['stages'])].append(p)
    similar = [{'stages': list(k), 'parts': v} for k, v in stage.items() if len(v) > 1]
    # where the instances are: world box centre and size, per instance
    boxes = []
    mm = course['mm_per_unit']
    for p in course['build_order']:
        last = compiled[p]['steps'][-1]['frames'][-1]['vertices']
        for inst in course['parts'][p]['instances']:
            pts = [_apply(inst['matrix'], v) for v in last[::max(1, len(last) // 400)]]
            lo, hi = _bbox(pts)
            boxes.append({'part': p, 'id': inst['id'], 'lo': lo, 'hi': hi,
                          'axis': _axis(inst['matrix']) if 'revolve' in per[p]['stages'] else None})
    return {'parts': per, 'same_operations': same, 'same_stages': similar,
            'relations': relations(boxes, mm),
            'unresolved_count': len(course['unresolved']),
            'unresolved_parts': dict(Counter(u['part'] for u in course['unresolved']))}


def _axis(m):
    d = [m[r][2] for r in range(3)]
    n = math.sqrt(sum(x * x for x in d)) or 1.
    return [x / n for x in d]


def relations(boxes, mm):
    """Pairs of different parts whose instances touch (boxes overlap within
    1 % of the smaller part) or share an axis line."""
    pair = Counter()
    coaxial = Counter()
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a['part'] == b['part']:
                continue
            size = min(max(h - l for l, h in zip(x['lo'], x['hi'])) for x in (a, b))
            tol = .01 * size
            if all(a['lo'][k] - tol <= b['hi'][k] and b['lo'][k] - tol <= a['hi'][k] for k in range(3)):
                pair[tuple(sorted((a['part'], b['part'])))] += 1
            if a['axis'] and b['axis']:
                ca = [(l + h) / 2 for l, h in zip(a['lo'], a['hi'])]
                cb = [(l + h) / 2 for l, h in zip(b['lo'], b['hi'])]
                dot = abs(sum(x * y for x, y in zip(a['axis'], b['axis'])))
                d = [y - x for x, y in zip(ca, cb)]
                along = sum(x * y for x, y in zip(d, a['axis']))
                off = math.sqrt(max(0., sum(x * x for x in d) - along * along))
                if dot > .999 and off < tol:
                    coaxial[tuple(sorted((a['part'], b['part'])))] += 1
    return {'touching': [{'parts': list(k), 'pairs': v} for k, v in pair.most_common()],
            'coaxial': [{'parts': list(k), 'pairs': v} for k, v in coaxial.most_common()]}


# ------------------------------------------------------------------ content

def check(course, workflows, content):
    """Raise ValueError unless the content fits this exact course."""
    if content.get('format') != CONTENT_FORMAT:
        raise ValueError('not course content')
    if content.get('course_hash') != course_hash(course):
        raise ValueError('content was written for a different course')
    order = content.get('part_order', [])
    if sorted(order) != sorted(course['build_order']) or len(set(order)) != len(order):
        raise ValueError('part_order must list every resolved part once')
    flat = [p for s in content.get('sections', []) for p in s['parts']]
    if flat != order:
        raise ValueError('sections must cover part_order once, in order')
    for p in order:
        pc = content['parts'][p]
        if pc.get('treatment') not in TREATMENTS:
            raise ValueError(f'{p}: unknown treatment {pc.get("treatment")!r}')
        ref = pc.get('refers_to')
        if ref and (ref not in order or order.index(ref) >= order.index(p)):
            raise ValueError(f'{p}: refers to a part that is not taught earlier')
        if pc.get('treatment') != 'full' and not ref:
            raise ValueError(f'{p}: a {pc["treatment"]} part must refer to an earlier part')
        if (pc.get('placement') or {}).get('treatment') not in PLACEMENTS:
            raise ValueError(f'{p}: unknown placement treatment')
        TC.check(workflows[p], pc['content'])


def assemble(course, workflows, content):
    """One player lesson per part, in teaching order. Operations are the
    workflow's own; the course context is spoken in the first chapter's
    opening and a closing beat on the last operation."""
    check(course, workflows, content)
    order = content['part_order']
    section_of = {p: s for s in content['sections'] for p in s['parts']}
    lessons = []
    for k, p in enumerate(order):
        pc = content['parts'][p]
        lesson = TC.assemble(workflows[p], pc['content'])
        lesson['title'] = f"{content['title']} · {k + 1}/{len(order)} · {pc['content']['title']}"
        _closing_beat(lesson, (pc.get('placement') or {}).get('speech', ''))
        lesson['course'] = {'name': course['name'], 'title': content['title'], 'index': k + 1, 'total': len(order),
                            'section': section_of[p]['title'], 'part': p, 'treatment': pc['treatment'],
                            'refers_to': pc.get('refers_to'), 'instances': len(course['parts'][p]['instances']),
                            'placement': copy.deepcopy(pc['placement']),
                            'generator': dict(content.get('generator', {})),
                            'course_hash': content['course_hash']}
        if not W.same_operations(workflows[p], lesson['steps']):
            raise ValueError(f'{p}: assembling changed an operation')
        lessons.append(lesson)
    return lessons


def _closing_beat(lesson, speech):
    """The placement sentence, spoken after the last operation. Joined to an
    existing WHY beat on that operation so there is one beat per stage."""
    if not speech or not lesson.get('decisions'):
        return
    last = lesson['steps'][-1]['id']
    script = lesson['decisions'][-1].setdefault('script', [])
    for beat in script:
        if beat.get('step_id') == last and beat.get('phase') == 'WHY':
            beat['speech'] = (beat.get('speech', '') + ' ' + speech).strip()
            return
    script.append({'step_id': last, 'phase': 'WHY', 'target': 'result', 'title': 'In the assembly',
                   'caption': '', 'speech': speech, 'confirm': False})


def save(obj, path):
    with open(path, 'w', encoding='utf8') as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
