"""Compare P0-A (Boolean decomposition) and P0-B (feature-based) runs of the
same parts: geometry and modeling process. Measurement only.

  python compare_methods.py OUT.json NAME=FOLDER [NAME=FOLDER ...]

Each FOLDER is a validated workflow folder (workflow.json, reference.json,
compiled.json). For the final Blender mesh against the original part it reports
  deviation_max / p95   two-sided surface distance (validation.compare)
  volume_error          signed, relative
  iou, sym_diff         from 30 000 random points in the joint bounding box,
                        inside/outside by generalised winding number
and for the process
  operations            Blender operator calls in the workflow
  selections            operations that need the learner to pick something
                        new (any selector other than 'keep')
  operator_kinds        distinct Blender operators
  profile               how the section was made (feature.json), if P0-B
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from native_tutorial.tutorial.generation import validation as V   # noqa: E402


def winding(P, Vt, T):
    """Generalised winding number of points P for the closed mesh (Vt, T)."""
    A, B, C = Vt[T[:, 0]], Vt[T[:, 1]], Vt[T[:, 2]]
    out = np.empty(len(P))
    chunk = max(16, int(3e6 // len(T)))
    for s in range(0, len(P), chunk):
        p = P[s:s + chunk, None, :]
        a, b, c = A[None] - p, B[None] - p, C[None] - p
        la, lb, lc = (np.linalg.norm(x, axis=2) for x in (a, b, c))
        det = np.einsum('ijk,ijk->ij', a, np.cross(b, c))
        den = la * lb * lc + np.einsum('ijk,ijk->ij', a, b) * lc + np.einsum('ijk,ijk->ij', b, c) * la + np.einsum('ijk,ijk->ij', c, a) * lb
        out[s:s + chunk] = np.arctan2(det, den).sum(1) / (2 * np.pi)
    return out


def iou(ref, out, n=30000, seed=1):
    Vr, Tr = V.arrays(ref, 'faces')
    Vo, To = V.arrays(out, 'triangles')
    lo = np.minimum(Vr.min(0), Vo.min(0))
    hi = np.maximum(Vr.max(0), Vo.max(0))
    P = np.random.default_rng(seed).uniform(lo, hi, (n, 3))
    a = np.abs(winding(P, Vr, Tr)) > .5
    b = np.abs(winding(P, Vo, To)) > .5
    inter, union = (a & b).sum(), (a | b).sum()
    return float(inter / union) if union else None, float((a ^ b).sum() / max(a.sum(), 1))


def measure(folder):
    folder = Path(folder)
    wf = json.loads((folder / 'workflow.json').read_text())
    ops = wf['operations']
    row = {'operations': len(ops),
           'selections': sum(1 for o in ops if o.get('select', 'keep') != 'keep'),
           'operator_kinds': dict(Counter(o['operator'] for o in ops)),
           'generator': wf.get('generator', {}).get('name'),
           'grade': (wf.get('validation') or {}).get('grade')}
    if (folder / 'feature.json').exists():
        f = json.loads((folder / 'feature.json').read_text())
        row['profile'] = f.get('profile')
        row['recogniser'] = f.get('recogniser')
    base = wf.get('base', {})
    row['imported_vertices'] = len(base.get('vertices', [])) if base.get('kind') == 'mesh' else 0
    comp = folder / 'compiled.json'
    if not comp.exists():
        row['geometry'] = None
        return row
    ref = json.loads((folder / 'reference.json').read_text())
    out = json.loads(comp.read_text())['steps'][-1]['frames'][-1]
    m = V.compare(ref, out)
    row['geometry'] = {k: m[k] for k in ('deviation_max', 'deviation_p95', 'volume_error')}
    row['geometry']['iou'], row['geometry']['sym_diff'] = iou(ref, out)
    return row


def main():
    out, pairs = sys.argv[1], sys.argv[2:]
    res = {}
    for pair in pairs:
        name, folder = pair.split('=', 1)
        res[name] = measure(folder)
        r, g = res[name], res[name]['geometry'] or {}
        fmt = lambda k: f"{100 * g[k]:.2f}%" if g.get(k) is not None else '—'
        print(f"{name:34} {str(r['grade']):6} ops={r['operations']:4} picks={r['selections']:3} kinds={len(r['operator_kinds']):2} "
              f"dev={fmt('deviation_max')} p95={fmt('deviation_p95')} vol={fmt('volume_error')} "
              f"IoU={g.get('iou', float('nan')):.4f} symdiff={fmt('sym_diff')} profile={r.get('profile', '-')}/{r.get('recogniser', '-')} "
              f"imported_v={r['imported_vertices']}", flush=True)
    Path(out).write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
