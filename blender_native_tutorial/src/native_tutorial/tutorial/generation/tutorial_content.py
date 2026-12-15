"""Tutorial content for a validated modeling workflow (P1, 2026-12-15).

Content says how to TEACH a workflow; it never says what to BUILD. It refers
to the workflow's operations by id and is bound to one exact operation
sequence by `workflow_operations_hash`. Different contents (rule-based now,
AI-assisted later) can share one workflow:

  content = {
    'format': 'excample.content.v1',
    'generator': {'name': 'rules', 'version': ...} | {'name': 'ai', ...},
    'workflow_operations_hash': <workflow.operations_hash>,
    'title', 'overview',
    'chapters': [{'id', 'title', 'reasoning', 'source', 'step_ids', 'script'}],
    'follow_units': [{'id', 'title', 'step_ids'}],          # the learner's turns
    'steps': {step_id: {'title', 'tool', 'shortcut', 'how', 'emphasis',
                        'tool_why', 'tip', 'duration'}}}

`assemble` joins a workflow and a content into the lesson the existing player
plays. The operations are copied from the workflow unchanged; `same_operations`
is checked before anything is returned.

Pure Python: no Blender, CadQuery, numpy or AI.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

try:
    from . import workflow as W
except ImportError:
    import workflow as W

FORMAT = 'excample.content.v1'
STEP_TEXT = ('title', 'tool', 'shortcut', 'how', 'tool_why', 'tip')


def check(wf, content):
    """Raise ValueError unless the content fits this exact workflow."""
    if content.get('format') != FORMAT:
        raise ValueError('not tutorial content')
    if content.get('workflow_operations_hash') != W.operations_hash(wf):
        raise ValueError('content was written for a different operation sequence')
    ids = [op['id'] for op in wf['operations']]
    for name in ('chapters', 'follow_units'):
        flat = [i for part in content.get(name, []) for i in part['step_ids']]
        if flat != ids:
            raise ValueError(f'{name} must cover every operation once, in execution order')
    unknown = set(content.get('steps', {})) - set(ids)
    if unknown:
        raise ValueError(f'content for unknown operations: {sorted(unknown)[:3]}')


def assemble(wf, content):
    """The player's lesson: the workflow's operations, unchanged, with the
    content's chapters, follow units and step text."""
    check(wf, content)
    lesson = W.to_spec(wf, content.get('title'))
    unit_of = {i: (u['id'], u.get('title', '')) for u in content['follow_units'] for i in u['step_ids']}
    for step in lesson['steps']:
        text = content.get('steps', {}).get(step['id'], {})
        for key in STEP_TEXT:
            if text.get(key):
                step[key] = text[key]
        emphasis = text.get('emphasis', 'routine')
        step['teaching'] = {'emphasis': emphasis, 'focus': 'detail'}
        step['duration'] = text.get('duration', 6 if emphasis == 'key' else 3)
        step['follow_unit'], step['follow_title'] = unit_of[step['id']]
    lesson['decisions'] = [{k: copy.deepcopy(c[k]) for k in ('id', 'title', 'reasoning', 'source', 'step_ids', 'script') if k in c}
                           for c in content['chapters']]
    for key in ('overview', 'description'):
        if content.get(key):
            lesson[key] = content[key]
    lesson['method'] = 'computed-from-brep'
    lesson['content_generator'] = dict(content.get('generator', {}))
    lesson['workflow_operations_hash'] = content['workflow_operations_hash']
    if not W.same_operations(wf, lesson['steps']):
        raise ValueError('assembling changed an operation')
    return lesson


EDITABLE_STEP_TEXT = ('title', 'how', 'tip', 'tool_why', 'emphasis')


def _starts(parts, n, what):
    starts = sorted({int(p['start']) for p in parts})
    if not starts or starts[0] != 0 or starts[-1] >= n:
        raise ValueError(f'{what} boundaries must start at the first operation and stay inside the workflow')
    titles = {int(p['start']): str(p.get('title') or '').strip() for p in parts}
    return [(s, (starts[k + 1] if k + 1 < len(starts) else n) - 1, titles[s]) for k, s in enumerate(starts)]


def apply_edits(wf, content, edits):
    """A new content from light authoring (the pipeline viewer, 2026-12-15):
    chapter and follow-unit boundaries and titles, and step text. Operations
    are never touched; the result is checked against the same workflow.
    `edits` = {'chapters': [{'start', 'title'}], 'units': [{'start', 'title'}],
               'steps': {step_id: {field: text}}, 'workflow_operations_hash'?}"""
    check(wf, content)
    if edits.get('workflow_operations_hash') not in (None, content['workflow_operations_hash']):
        raise ValueError('edits were made for a different operation sequence')
    ids = [op['id'] for op in wf['operations']]
    out = copy.deepcopy(content)
    for sid, fields in (edits.get('steps') or {}).items():
        if sid not in out['steps']:
            raise ValueError(f'edit for unknown operation {sid}')
        for key, value in fields.items():
            if key not in EDITABLE_STEP_TEXT:
                raise ValueError(f'{key} is not editable step text')
            if key == 'emphasis' and value not in ('key', 'routine'):
                raise ValueError('emphasis must be key or routine')
            out['steps'][sid][key] = value
    if edits.get('units'):
        out['follow_units'] = [{'id': f'u{k + 1}', 'title': t or out['steps'][ids[a]]['title'], 'step_ids': ids[a:b + 1]}
                               for k, (a, b, t) in enumerate(_starts(edits['units'], len(ids), 'turn'))]
    if edits.get('chapters'):
        old = {(c['step_ids'][0], c['step_ids'][-1]): c for c in content['chapters']}
        beats = sorted((b for c in content['chapters'] for b in c['script']), key=lambda b: ids.index(b['step_id']))
        chapters = []
        for k, (a, b, title) in enumerate(_starts(edits['chapters'], len(ids), 'chapter')):
            span = ids[a:b + 1]
            same = old.get((span[0], span[-1]))
            if same:
                chapter = copy.deepcopy(same)
                if title and title != same['title']:
                    chapter['title'], chapter['source'] = title, 'author-written'
            else:
                title = title or 'Chapter %d' % (k + 1)
                script = [copy.deepcopy(x) for x in beats if x['step_id'] in span]
                if not script or script[0]['step_id'] != span[0] or script[0]['phase'] != 'TOOL':
                    script.insert(0, {'step_id': span[0], 'phase': 'TOOL', 'target': 'overview', 'title': title,
                                      'caption': '', 'speech': f'Next: {title}.', 'confirm': False})
                script[0]['title'] = title
                tools = {}
                for i in span:
                    tool = out['steps'][i].get('tool') or 'operation'
                    tools[tool] = tools.get(tool, 0) + 1
                used = ', '.join(f'{n}× {t}' for t, n in sorted(tools.items(), key=lambda x: -x[1]))
                chapter = {'title': title, 'source': 'author-written', 'step_ids': span,
                           'reasoning': f'{len(span)} operations: {used}.', 'script': script}
            chapter['id'] = f'c{k + 1}'
            chapters.append(chapter)
        out['chapters'] = chapters
    out['generator'] = {'name': 'rules+author', 'base': content.get('generator', {}),
                        'edited_at': edits.get('saved_at')}
    check(wf, out)
    return out


def save(content, path):
    Path(path).write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding='utf8')


def load(path):
    content = json.loads(Path(path).read_text(encoding='utf8'))
    if content.get('format') != FORMAT:
        raise ValueError(f'not tutorial content: {path}')
    return content
