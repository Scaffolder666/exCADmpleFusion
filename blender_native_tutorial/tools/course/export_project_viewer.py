"""Pack project lessons (make_project.py) for the existing pipeline viewer
(tools/workflow/viewer): one model per content generator, so the rule-based
and AI-assisted tutorials of the same project are compared in one interface.

  python export_project_viewer.py OUT.json COURSE_DIR/project/rules COURSE_DIR/project/ai

The viewer's frames show the part being worked on; `pool` + `ctx` add the
parts already finished, in grey, where they sit in the scene.
Pure Python: no Blender needed.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'workflow'))
import export_viewer as EV  # noqa: E402


def _merge(meshes):
    v, t = [], []
    for m in meshes:
        base = len(v) // 3
        v.extend(m['v'])
        t.extend(i + base for i in m['t'])
    return {'v': v, 't': t, 's': [], 'volume': round(sum(m['volume'] for m in meshes), 6)}


def pack(folder, name):
    wf = EV._load(folder, 'workflow.json')
    compiled = EV._load(folder, 'compiled.json')
    content = EV._load(folder, 'content.json')
    lesson = EV._load(folder, 'lesson.json') or {}
    report = EV._load(folder, 'validation.json') or []
    steps = compiled['steps']
    frames, anim, ctx, pool, done = {}, {}, {}, [], {}
    last_of = {}
    for i, st in enumerate(steps):
        last_of[st['object']] = i
    for i, st in enumerate(steps):
        last = st['frames'][-1]
        frames[st['id']] = EV._mesh(last['vertices'], last['faces'], last.get('selected_faces') or ())
        count = len(st['frames'])
        picks = sorted({round(k * (count - 1) / (EV.ANIM_FRAMES - 1)) for k in range(EV.ANIM_FRAMES)})[:-1]
        anim[st['id']] = [] if st.get('mode') == 'OBJECT' else [      # a whole part only moves: its end is enough
            EV._mesh(f['vertices'], f['faces'], f.get('selected_faces') or ()) for f in (st['frames'][j] for j in picks)]
        ctx[st['id']] = [done[o] for o in done if o != st['object']]
        if last_of[st['object']] == i:                 # this part is finished: grey from now on
            done[st['object']] = len(pool)
            pool.append(EV._mesh(last['vertices'], last['faces']))
    reference = _merge(pool)
    good = sum(r['ok'] for r in report)
    return {
        'id': name,
        'title': lesson.get('title') or content.get('title'),
        'source': wf.get('source'),
        'generator': dict(content.get('generator', {})),
        'simplified': [], 'not_removed': {},
        'operations': wf['operations'],
        'validation': {'status': (wf.get('validation') or {}).get('status'), 'solver': 'EXACT',
                       'grade': f'{good}/{len(report)} parts placed as planned', 'reproducible': None,
                       'thresholds': None, 'operations_hash': content.get('workflow_operations_hash'), 'runs': []},
        'content': content,
        'playthrough': EV._playthrough(folder),
        'reference': reference,
        'frames': frames, 'anim': anim, 'pool': pool, 'ctx': ctx,
        'project': lesson.get('project'),
    }


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    models = []
    for folder in argv[2:]:
        gen = os.path.basename(os.path.normpath(folder))
        models.append(pack(folder, 'V8_project__' + {'rules': 'rule-based', 'ai': 'AI-assisted'}.get(gen, gen)))
    with open(argv[1], 'w') as handle:
        json.dump({'format': 'excample.viewer.v1', 'models': models}, handle, separators=(',', ':'))
    print('wrote %s (%d models, %d bytes)' % (argv[1], len(models), os.path.getsize(argv[1])))


if __name__ == '__main__':
    main(sys.argv)
