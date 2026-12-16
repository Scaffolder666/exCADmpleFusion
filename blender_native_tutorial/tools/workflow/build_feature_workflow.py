"""P0-B: build and validate a FEATURE-BASED workflow of a STEP part (no AI).

  python build_feature_workflow.py PART.step OUT_DIR --blender /path/to/blender [--mode constructed|imported|hybrid]

--mode hybrid is the experimental entry point (revolve, then planar cuts and
cylindrical holes); it is not part of the default pipeline.

The P0-A counterpart is build_workflow.py (Boolean decomposition); this one
uses feature_recon.py. Same outputs, same validation, so P1's make_tutorial.py
works on either. Writes OUT_DIR/workflow.json, reference.json, validation.json,
compiled.json and feature.json (what was recognised and how the profile is made).
Never writes outside OUT_DIR.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import feature_recon as FR, validation, workflow as W   # noqa: E402


def generator(mode):
    src = Path(FR.__file__)
    info = {'name': 'feature_recon.py', 'sha256': W.file_sha256(src)[:16], 'method': 'P0-B feature-based', 'profile': mode}
    try:
        info['commit'] = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'],
                                        capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def build(step, out, mode):
    import cadquery as cq
    out.mkdir(parents=True, exist_ok=True)
    solids = len(cq.importers.importStep(str(step)).val().Solids())
    if mode == 'hybrid':
        lesson, solid, F, info = FR.recognise_hybrid(str(step))
    else:
        lesson, solid, F, info = FR.recognise(str(step), mode)
    source = {'name': step.name, 'sha256': W.file_sha256(step), 'solids': solids,
              'rebuilt_solid': 'largest' if solids > 1 else 'only'}
    wf = W.from_computed(lesson, source, generator(mode))
    W.save(wf, out / 'workflow.json')
    (out / 'reference.json').write_text(json.dumps(FR.reference_mesh(solid, F)), encoding='utf8')
    (out / 'feature.json').write_text(json.dumps(info, indent=1), encoding='utf8')
    return wf, info


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('step', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--blender', required=True)
    ap.add_argument('--mode', choices=('constructed', 'imported', 'hybrid'), default='constructed')
    ap.add_argument('--timeout', type=float, default=600)
    a = ap.parse_args(argv)
    wf, info = build(a.step, a.out, a.mode)
    print(f"[feature] {info.get('recogniser') or info['profile']}: {len(wf['operations'])} operations from {a.step.name}")
    report = validation.validate(a.out, a.blender, timeout=a.timeout)
    for r in report['runs']:
        m = r.get('metrics', {})
        dev = f"{100 * m['deviation_max']:.2f}%" if m else '—'
        vol = f"{100 * m['volume_error']:.2f}%" if m and m.get('volume_error') is not None else '—'
        print(f"  {r['solver']:5s} {r['grade']:7s} dev={dev} vol={vol} {r.get('error', '')}")
    print(f"[feature] {report['status']} with {report['chosen_solver']}")


if __name__ == '__main__':
    main()
