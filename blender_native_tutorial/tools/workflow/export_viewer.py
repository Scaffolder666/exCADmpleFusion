"""Pack validated workflow folders into one JSON file for the pipeline viewer.

Usage: export_viewer.py OUT.json FOLDER [FOLDER ...]

Each FOLDER is the output of build_workflow.py + make_tutorial.py
(workflow.json, validation.json, compiled.json, reference.json, content.json).
Pure Python: no Blender, numpy or CAD kernel needed.
"""
import json
import os
import sys


ANIM_FRAMES = 5


def _load(folder, name):
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        return None
    with open(path) as handle:
        return json.load(handle)


def _tris(faces):
    out = []
    for face in faces:
        for i in range(1, len(face) - 1):
            out.append([face[0], face[i], face[i + 1]])
    return out


def _volume(vertices, tris):
    total = 0.0
    for a, b, c in tris:
        ax, ay, az = vertices[a]
        bx, by, bz = vertices[b]
        cx, cy, cz = vertices[c]
        total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return abs(total) / 6.0


def _mesh(vertices, faces, selected=()):
    tris = _tris(faces)
    owner = []
    for index, face in enumerate(faces):
        owner.extend([index] * max(len(face) - 2, 0))
    chosen = set(selected)
    return {
        'v': [round(x, 4) for vertex in vertices for x in vertex],
        't': [i for tri in tris for i in tri],
        's': [k for k, face in enumerate(owner) if face in chosen],
        'volume': round(_volume(vertices, tris), 6),
    }


def _playthrough(folder):
    path = os.path.join(folder, 'gui.log')
    if not os.path.exists(path):
        return None
    with open(path, errors='replace') as handle:
        for line in handle:
            if 'GUI PLAYTHROUGH' in line:
                return line.split('GUI PLAYTHROUGH', 1)[1].strip()
    return 'running or incomplete'


def pack(folder):
    workflow = _load(folder, 'workflow.json')
    validation = _load(folder, 'validation.json') or {}
    compiled = _load(folder, 'compiled.json')
    reference = _load(folder, 'reference.json')
    content = _load(folder, 'content.json')
    lesson = _load(folder, 'lesson.json') or {}
    if not (workflow and compiled and reference):
        raise SystemExit('incomplete folder: %s' % folder)
    ref = _mesh(reference['vertices'], reference['faces'])
    frames, anim = {}, {}
    for step in compiled['steps']:
        last = step['frames'][-1]
        frames[step['id']] = _mesh(last['vertices'], last['faces'], last.get('selected_faces') or ())
        count = len(step['frames'])                     # a few in-between frames for the video
        picks = sorted({round(k * (count - 1) / (ANIM_FRAMES - 1)) for k in range(ANIM_FRAMES)})[:-1]
        anim[step['id']] = [_mesh(f['vertices'], f['faces'], f.get('selected_faces') or ())
                            for f in (step['frames'][i] for i in picks)]
    runs = [{key: run.get(key) for key in ('solver', 'grade', 'metrics', 'execute_s')}
            for run in validation.get('runs', [])]
    return {
        'id': os.path.basename(os.path.normpath(folder)),
        'title': lesson.get('title') or (content or {}).get('title'),
        'source': workflow.get('source'),
        'generator': workflow.get('generator'),
        'simplified': workflow.get('simplified'),
        'not_removed': workflow.get('not_removed'),
        'operations': workflow['operations'],
        'validation': {
            'status': (workflow.get('validation') or {}).get('status'),
            'solver': validation.get('chosen_solver'),
            'grade': validation.get('grade'),
            'reproducible': validation.get('reproducible'),
            'thresholds': validation.get('thresholds'),
            'operations_hash': validation.get('workflow_operations_hash'),
            'runs': runs,
        },
        'content': content,
        'playthrough': _playthrough(folder),
        'reference': ref,
        'frames': frames,
        'anim': anim,
    }


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    models = [pack(folder) for folder in argv[2:]]
    with open(argv[1], 'w') as handle:
        json.dump({'format': 'excample.viewer.v1', 'models': models}, handle, separators=(',', ':'))
    print('wrote %s (%d models, %d bytes)' % (argv[1], len(models), os.path.getsize(argv[1])))


if __name__ == '__main__':
    main(sys.argv)
