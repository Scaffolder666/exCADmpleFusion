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


def save(content, path):
    Path(path).write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding='utf8')


def load(path):
    content = json.loads(Path(path).read_text(encoding='utf8'))
    if content.get('format') != FORMAT:
        raise ValueError(f'not tutorial content: {path}')
    return content
