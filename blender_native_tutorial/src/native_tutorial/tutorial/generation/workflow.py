"""The modeling workflow: the ordered native operations that rebuild a part,
kept apart from any teaching content (P1, 2026-12-15).

A workflow holds only what Blender executes (operator, arguments, selection,
mode, order) plus where each operation came from in the decomposition
(`algorithm_group`, `label`). It never holds chapters, explanations, timing or
learner turns: those live in a separate content file that refers to the
operations by id, so several contents can share one validated workflow.

Three groupings are kept apart on purpose:
  algorithm_group  how the decomposition produced the operation (workflow)
  chapter          how a tutorial explains the build (content)
  follow unit      how much the learner does per turn (content)

Pure Python: no Blender, CadQuery or numpy needed.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

FORMAT = 'excample.workflow.v1'
LESSON_FORMAT = 'excadmple.native-ops.v1'
OP_FIELDS = ('id', 'operator', 'args', 'select', 'mode')      # what Blender executes
EXEC_FIELDS = OP_FIELDS + ('object',)                         # 'object': which part, in a project (only there)
SOLVERS = ('FLOAT', 'EXACT')                                   # Blender's Fast and Exact Boolean


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def from_computed(lesson, source=None, generator=None):
    """Workflow from a computed lesson (decompose.py output). Teaching-only
    fields (title as text, duration, tool, how, teaching...) are dropped."""
    ops = []
    for step in lesson['steps']:
        op = {k: copy.deepcopy(step[k]) for k in OP_FIELDS if k in step}
        op.setdefault('mode', 'EDIT_MESH')
        op['algorithm_group'] = step.get('group', '')
        op['label'] = step.get('title', '')          # the decomposition's own name for the operation
        if 'starting_shape' in step:                  # P0-B: this resize sizes the starting plane/cube (text only)
            op['starting_shape'] = step['starting_shape']
        ops.append(op)
    wf = {'format': FORMAT,
          'source': dict(source or {}),
          'generator': dict(generator or {}),
          'base': copy.deepcopy(lesson.get('base', {'kind': 'cube'})),
          'unit': lesson.get('unit', 'Blender units'),
          'source_scale': copy.deepcopy(lesson.get('source_scale', {})),
          'simplified': list(lesson.get('simplified', [])),
          'not_removed': dict(lesson.get('not_removed', {})),
          'operations': ops,
          'validation': None}
    return wf


def execution_record(wf):
    """Everything that decides the geometry, and nothing else."""
    return {'base': wf['base'], 'operations': [{k: op[k] for k in EXEC_FIELDS if k in op} for op in wf['operations']]}


def operations_hash(wf):
    text = json.dumps(execution_record(wf), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(text.encode('utf8')).hexdigest()


def booleans(wf):
    return [op for op in wf['operations'] if op['operator'] == 'mesh.intersect_boolean']


def with_solver(wf, solver):
    """The same workflow with every Boolean on one solver (Fast = FLOAT, Exact)."""
    if solver not in SOLVERS:
        raise ValueError(f'unknown Boolean solver {solver!r}')
    out = copy.deepcopy(wf)
    for op in booleans(out):
        op['args']['solver'] = solver
    out['validation'] = None
    return out


def to_spec(wf, title=None):
    """A lesson the native compiler can execute: the workflow's operations in
    order, unchanged, with plain labels and no teaching content."""
    steps = []
    for op in wf['operations']:
        step = {k: copy.deepcopy(op[k]) for k in EXEC_FIELDS if k in op}
        step.update(title=op.get('label') or op['operator'], group=op.get('algorithm_group', ''), duration=3)
        if op.get('part'):
            step['part'] = op['part']
        steps.append(step)
    spec = {'format': LESSON_FORMAT, 'title': title or wf.get('source', {}).get('name') or 'Part',
            'base': copy.deepcopy(wf['base']), 'unit': wf.get('unit', 'Blender units'), 'steps': steps,
            'source_scale': copy.deepcopy(wf.get('source_scale', {})),
            'simplified': list(wf.get('simplified', [])), 'not_removed': dict(wf.get('not_removed', {}))}
    return spec


def same_operations(wf, steps):
    """True when `steps` (a lesson's or a compiled lesson's) execute exactly
    the workflow's operations, in the same order."""
    if len(steps) != len(wf['operations']):
        return False
    for op, step in zip(wf['operations'], steps):
        for k in EXEC_FIELDS:
            if k in op and step.get(k) != op[k]:
                return False
    return True


def save(wf, path):
    Path(path).write_text(json.dumps(wf, indent=1), encoding='utf8')


def load(path):
    wf = json.loads(Path(path).read_text(encoding='utf8'))
    if wf.get('format') != FORMAT:
        raise ValueError(f'not a modeling workflow: {path}')
    return wf
