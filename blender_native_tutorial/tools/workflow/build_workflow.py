"""Build and validate the modeling workflow of a STEP part, without AI.

  python build_workflow.py PART.step OUT_DIR --blender /path/to/blender [--repeat]

Run with the CAD Python (CadQuery + numpy). Writes OUT_DIR/:
  workflow.json    ordered native operations (no teaching content), chosen Boolean solver
  reference.json   the ORIGINAL part, tessellated (what the rebuild is compared with)
  validation.json  every solver's run against the original part
  compiled.json    the chosen run: each step's intermediate geometry
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import decompose, validation, workflow as W   # noqa: E402


def generator():
    src = Path(decompose.__file__)
    info = {'name': 'decompose.py', 'sha256': W.file_sha256(src)[:16]}
    try:
        info['commit'] = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'],
                                        capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def build(step, out):
    import cadquery as cq
    out.mkdir(parents=True, exist_ok=True)
    solids = len(cq.importers.importStep(str(step)).val().Solids())
    lesson, part, B = decompose.decompose(str(step), step.stem.replace('_', ' ').title())
    source = {'name': step.name, 'sha256': W.file_sha256(step), 'solids': solids,
              'rebuilt_solid': 'first' if solids > 1 else 'only'}
    wf = W.from_computed(lesson, source, generator())
    W.save(wf, out / 'workflow.json')
    (out / 'reference.json').write_text(json.dumps(decompose.reference_mesh(part, B)), encoding='utf8')
    return wf


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('step', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--blender', required=True)
    ap.add_argument('--timeout', type=float, default=600)
    ap.add_argument('--repeat', action='store_true', help='execute the chosen solver twice and compare every step')
    a = ap.parse_args(argv)
    wf = build(a.step, a.out)
    print(f"[workflow] {len(wf['operations'])} operations from {a.step.name}")
    report = validation.validate(a.out, a.blender, timeout=a.timeout, repeat=a.repeat)
    for r in report['runs']:
        m = r.get('metrics', {})
        dev = f"{100 * m['deviation_max']:.2f}%" if m else '—'
        print(f"  {r['solver']:5s} {r['grade']:7s} dev={dev} {r.get('error', '')}")
    print(f"[workflow] {report['status']} with {report['chosen_solver']}"
          + (f"; reproducible={report['reproducible']}" if 'reproducible' in report else ''))


if __name__ == '__main__':
    main()
