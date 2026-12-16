"""Collect validated part workflows and a placement plan into a course folder.

  python build_course.py OUT_DIR --plan PLAN.json --sources SOURCES.json [--assembly assembly.json] [--name V8]

SOURCES.json maps each resolved part to its compiled.json ('source'), the
file with its full frame ('frame': workflow.json for P0-B, lesson.json for
P0-A) and its method. Writes
  OUT_DIR/course.json               what is built: parts, instances, unresolved, facts
  OUT_DIR/parts/<part>/workflow.json, compiled.json
Geometry stays in OUT_DIR; only names and numbers go into course.json.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import course as C, workflow as W   # noqa: E402


def load_part(part, src):
    compiled = json.loads(Path(src['source'][part]).read_text())
    frame = Path(src['frame'][part])
    if frame.name.endswith('workflow.json') or frame.name == 'workflow.json':
        wf = W.load(frame)
    else:                                   # P0-A v14: workflow from the computed lesson
        lesson = json.loads(frame.read_text())
        wf = W.from_computed(compiled, source={'name': part + '.step'},
                             generator={'name': 'decompose.py', 'method': 'P0-A Boolean decomposition (v14)'})
        wf['source_scale'] = lesson['source_scale']
        wf['validation'] = {'status': 'validated', 'grade': 'exact', 'report': 'P0-A v14 benchmark'}
    if not W.same_operations(wf, compiled['steps']):
        raise SystemExit(f'{part}: compiled steps differ from the workflow')
    return wf, compiled


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    ap.add_argument('--plan', type=Path, required=True)
    ap.add_argument('--sources', type=Path, required=True)
    ap.add_argument('--assembly', type=Path)
    ap.add_argument('--name', default='V8')
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text())
    src = json.loads(a.sources.read_text())
    wfs, comp = {}, {}
    for part in src['source']:
        wfs[part], comp[part] = load_part(part, src)
        d = a.out / 'parts' / part
        d.mkdir(parents=True, exist_ok=True)
        W.save(wfs[part], d / 'workflow.json')
        shutil.copyfile(src['source'][part], d / 'compiled.json')
    assembly = json.loads(a.assembly.read_text()) if a.assembly else None
    course = C.build(a.name, plan, wfs, comp, assembly)
    C.save(course, a.out / 'course.json')
    f = course['facts']
    print(f"[course] {len(course['build_order'])} parts, "
          f"{sum(len(p['instances']) for p in course['parts'].values())} instances, "
          f"{len(course['unresolved'])} unresolved; same operations: {f['same_operations']}; "
          f"touching: {[r['parts'] for r in f['relations']['touching']]}; "
          f"coaxial: {[r['parts'] for r in f['relations']['coaxial']]}")


if __name__ == '__main__':
    main()
