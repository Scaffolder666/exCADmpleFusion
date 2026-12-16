"""One project workflow for a course folder: all parts in place, one scene.

  python make_project.py COURSE_DIR --generator rules|ai --blender /path/to/blender

The part order is the content's (content.<generator>.json); every part's
operations are the same in both. Writes COURSE_DIR/project/<generator>/
  workflow.json     the project's operations (generation/project.py)
  spec.json         the same, as a lesson the native compiler executes
  compiled.json     Blender's actual result of every operation (frames)
  validation.json   each placed part against the placement plan
  content.json      the one tutorial content (a chapter per part)
  lesson.json       the player's lesson
Each part's geometry is checked against its ORIGINAL validated rebuild put
where the plan puts it (distance from the project's points to that surface).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import (project as P, validation as V, workflow as W,  # noqa: E402
                                                tutorial_content as TC, rule_course as RCo, course as C)

TOL = 0.005      # of the part's size (a 72-step round part may turn about its own axis)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', type=Path)
    ap.add_argument('--generator', choices=('rules', 'ai'), required=True)
    ap.add_argument('--blender', required=True)
    a = ap.parse_args(argv)
    course = json.loads((a.folder / 'course.json').read_text())
    order = course['build_order']
    wfs = {p: W.load(a.folder / 'parts' / p / 'workflow.json') for p in order}
    comp = {p: json.loads((a.folder / 'parts' / p / 'compiled.json').read_text()) for p in order}
    finals = {p: comp[p]['steps'][-1]['frames'][-1] for p in order}
    cc = json.loads((a.folder / f'content.{a.generator}.json').read_text())
    C.check(course, wfs, cc)
    wf, placed = P.build(course, wfs, {p: f['vertices'] for p, f in finals.items()}, order=cc['part_order'])
    out = a.folder / 'project' / a.generator
    out.mkdir(parents=True, exist_ok=True)
    spec = W.to_spec(wf, title=f"{course['name']} project")
    text = json.dumps(spec)
    same = (out / 'spec.json').exists() and (out / 'spec.json').read_text(encoding='utf8') == text and (out / 'compiled.json').exists()
    (out / 'spec.json').write_text(text, encoding='utf8')
    if not same:                        # the same operations were compiled already
        ok, err = V.execute(out / 'spec.json', out / 'compiled.json', a.blender, timeout=3600)
        if not ok:
            raise SystemExit('compile failed: ' + err)
    steps = json.loads((out / 'compiled.json').read_text())['steps']
    last = {}
    for st in steps:
        if st.get('object'):
            last[st['object']] = st['frames'][-1]
    report, worst = [], 0.
    mats = {i['id']: i['matrix'] for p in order for i in course['parts'][p]['instances']}
    for ident, info in placed.items():
        part = info['part']
        ref = finals[part]
        RV = np.array(P.expected_world(ref['vertices'], mats[ident], wf['shift']))
        RT = np.array(ref.get('triangles') or [f[:3] for f in ref['faces']])
        got = np.array(last[ident]['vertices'])
        span = float((RV.max(0) - RV.min(0)).max())
        d = max(V.point_mesh_distance(got, RV, RT).max(), 0.)
        # and the other way: every point of the plan's part near the project's
        GT = np.array(last[ident].get('triangles') or [f[:3] for f in last[ident]['faces']])
        d2 = V.point_mesh_distance(RV, got, GT).max()
        rel = float(max(d, d2)) / span
        worst = max(worst, rel)
        report.append({'instance': ident, 'part': part, 'vertices': len(got), 'max_distance_rel': round(rel, 6),
                       'ok': rel <= TOL})
    good = sum(r['ok'] for r in report)
    wf['validation'] = {'status': 'validated' if good == len(report) else 'failed',
                        'instances': len(report), 'match': good, 'tolerance_rel': TOL,
                        'worst_rel': round(worst, 6), 'report': f'project/{a.generator}/validation.json'}
    (out / 'validation.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    W.save(wf, out / 'workflow.json')
    content = P.content(course, wf, wfs, cc, pretty=RCo.pretty)
    C.save(content, out / 'content.json')
    lesson = TC.assemble(wf, content)
    lesson['project'] = {'name': course['name'], 'parts': len(order), 'instances': len(placed),
                         'unresolved': len(course['unresolved']), 'generator': a.generator}
    from native_tutorial.tutorial import schema
    schema.validate_spec(lesson)          # what the player checks when it opens the lesson
    C.save(lesson, out / 'lesson.json')
    print(f"[project] {a.generator}: {len(content['chapters'])} chapters, {len(content['follow_units'])} turns")
    print(f"[project] {len(wf['operations'])} operations, {len(steps)} compiled; "
          f"{good}/{len(report)} placed parts match the plan (worst {worst:.4%} of part size)")
    if good != len(report):
        print('[project] mismatches:', [r for r in report if not r['ok']][:5])


if __name__ == '__main__':
    main()
