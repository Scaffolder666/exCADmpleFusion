"""Run the decomposition capability benchmark.

For every STEP part: decompose.py (computed, no AI) -> native Blender steps;
the background Blender compiler executes the steps; the final mesh is compared
with the exact B-rep (tessellated). Run with the CAD Python (needs numpy):

  python run_bench.py PARTS_DIR OUT_DIR --blender /path/to/blender [--only NAME ...]

Writes OUT_DIR/results.json and OUT_DIR/results.md.

Grades (sizes relative to the part's largest dimension):
  exact  surface deviation <= 0.5 % and volume error <= 1 %
  close  surface deviation <= 3 %   and volume error <= 5 %
  wrong  anything larger
  failed decomposition or compilation crashed or timed out
"""
import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DECOMPOSE = ROOT / 'puree_ui' / 'extension' / 'decompose.py'
COMPILER = ROOT / 'src' / 'native_tutorial' / 'compiler_cli.py'
SPAN = 4.0                      # decompose.TARGET_SPAN: the largest part dimension in Blender units
EXACT, CLOSE = (.005, .01), (.03, .05)


# --- mesh measures ----------------------------------------------------------------

def arrays(mesh, tri_key):
    return np.asarray(mesh['vertices'], float), np.asarray(mesh[tri_key], int).reshape(-1, 3)


def volume(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6)


def area(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def sample(V, T, n, rng):
    w = area(V, T)
    idx = rng.choice(len(T), n, p=w / w.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    a, b, c = V[T[idx, 0]], V[T[idx, 1]], V[T[idx, 2]]
    return (1 - r1)[:, None] * a + (r1 * (1 - r2))[:, None] * b + (r1 * r2)[:, None] * c


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(np.einsum('...k,...k->...', p - a, ab) / np.maximum(np.einsum('...k,...k->...', ab, ab), 1e-18), 0, 1)
    return np.linalg.norm(p - (a + t[..., None] * ab), axis=-1)


def point_mesh_distance(P, V, T, chunk=64):
    """Exact distance from each point to the triangle mesh (brute force, chunked)."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    nn = np.linalg.norm(n, axis=1)
    ok = nn > 1e-12
    n = n / np.where(ok, nn, 1)[:, None]
    out = np.empty(len(P))
    for s in range(0, len(P), chunk):
        p = P[s:s + chunk, None, :]
        d_plane = np.einsum('ptk,tk->pt', p - a, n)
        q = p - d_plane[..., None] * n
        inside = ok & (np.einsum('ptk,tk->pt', np.cross(b - a, q - a), n) >= 0) \
            & (np.einsum('ptk,tk->pt', np.cross(c - b, q - b), n) >= 0) \
            & (np.einsum('ptk,tk->pt', np.cross(a - c, q - c), n) >= 0)
        edge = np.minimum(np.minimum(_seg_dist(p, a, b), _seg_dist(p, b, c)), _seg_dist(p, c, a))
        out[s:s + chunk] = np.where(inside, np.abs(d_plane), edge).min(axis=1)
    return out


def open_edges(T):
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    return int((counts == 1).sum()), int((counts > 2).sum())


def compare(ref, out, samples=2500, seed=0):
    rng = np.random.default_rng(seed)
    Vr, Tr = arrays(ref, 'faces')
    Vo, To = arrays(out, 'triangles')
    d_ro = point_mesh_distance(sample(Vr, Tr, samples, rng), Vo, To)
    d_or = point_mesh_distance(sample(Vo, To, samples, rng), Vr, Tr)
    vr, vo = volume(Vr, Tr), volume(Vo, To)
    boundary, nonmanifold = open_edges(To)
    return {'deviation_max': float(max(d_ro.max(), d_or.max()) / SPAN),       # Hausdorff (sampled)
            'deviation_p95': float(np.percentile(np.concatenate([d_ro, d_or]), 95) / SPAN),
            'missing_max': float(d_ro.max() / SPAN),        # reference surface absent from the rebuild
            'extra_max': float(d_or.max() / SPAN),          # rebuilt surface absent from the reference
            'volume_error': float((vo - vr) / abs(vr)) if vr else None,
            'open_edges': boundary, 'nonmanifold_edges': nonmanifold,
            'triangles': int(len(To))}


def grade(m):
    dev, vol = m['deviation_max'], abs(m['volume_error'] or 0)
    if dev <= EXACT[0] and vol <= EXACT[1]:
        return 'exact'
    if dev <= CLOSE[0] and vol <= CLOSE[1]:
        return 'close'
    return 'wrong'


# --- one part ----------------------------------------------------------------------

def run_part(step, out, blender, timeout, solver=None):
    name = step.stem
    lesson, ref, comp = out / f'{name}.lesson.json', out / f'{name}.ref.json', out / f'{name}.compiled.json'
    rec = {'name': name}
    t = time.monotonic()
    try:
        r = subprocess.run([sys.executable, str(DECOMPOSE), str(step), str(lesson), str(ref)],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        rec.update(status='failed', stage='decompose', error='timeout');return rec
    rec['decompose_s'] = round(time.monotonic() - t, 2)
    if r.returncode or not lesson.exists():
        rec.update(status='failed', stage='decompose', error=(r.stderr or r.stdout).strip().splitlines()[-1:])
        return rec
    L = json.loads(lesson.read_text())
    steps = L['steps']
    if solver:                    # compare Blender Boolean solvers on the same plan
        for s in steps:
            if s['operator'] == 'mesh.intersect_boolean':
                s['args']['solver'] = solver
        lesson.write_text(json.dumps(L), encoding='utf8')
    rec.update(steps=len(steps), groups=list(dict.fromkeys(s['group'] for s in steps)),
               operators=dict(Counter(s['operator'] for s in steps)), base=L['base']['kind'],
               simplified=L.get('simplified', []), not_removed=L.get('not_removed', {}))
    t = time.monotonic()
    try:
        r = subprocess.run([blender, '-b', '--factory-startup', '--python', str(COMPILER), '--',
                            '--spec', str(lesson), '--output', str(comp)],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        rec.update(status='failed', stage='compile', error='timeout');return rec
    rec['compile_s'] = round(time.monotonic() - t, 2)
    if not comp.exists():
        err = [l for l in (r.stdout + r.stderr).splitlines() if 'Error' in l or 'rror:' in l]
        rec.update(status='failed', stage='compile', error=err[-2:] or ['no output'])
        return rec
    final = json.loads(comp.read_text())['steps'][-1]['frames'][-1]
    if not final.get('triangles'):
        rec.update(status='wrong', error='rebuilt mesh is empty');return rec
    m = compare(json.loads(ref.read_text()), final)
    rec.update(metrics=m, status=grade(m))
    return rec


# --- report ------------------------------------------------------------------------

def pct(x):
    return '—' if x is None else f'{100 * x:.2f}%'


def markdown(results, meta):
    by = {m['name']: m for m in meta}
    lines = ['| Part | Category | Grade | Max deviation | Volume error | Steps | Not rebuilt | Note |',
             '|---|---|---|---|---|---|---|---|']
    for r in results:
        m = r.get('metrics', {})
        nr = r.get('not_removed', {})
        lost = ', '.join(f"{v} {k}" for k, v in nr.items() if v) or ''
        if r.get('simplified'):
            lost = (lost + '; ' if lost else '') + f"{len(r['simplified'])} simplified"
        note = r.get('error') and ' '.join(map(str, r['error'] if isinstance(r['error'], list) else [r['error']]))[:80] or ''
        lines.append(f"| {r['name']} | {by.get(r['name'], {}).get('category', '')} | {r['status']} | "
                     f"{pct(m.get('deviation_max'))} | {pct(m.get('volume_error'))} | {r.get('steps', '—')} | {lost} | {note} |")
    count = Counter(r['status'] for r in results)
    lines += ['', 'Totals: ' + ', '.join(f'{k} {v}' for k, v in sorted(count.items()))]
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('parts');ap.add_argument('out')
    ap.add_argument('--blender', required=True)
    ap.add_argument('--timeout', type=float, default=240)
    ap.add_argument('--only', nargs='*')
    ap.add_argument('--solver', choices=('FLOAT', 'EXACT'),
                    help='override the Boolean solver chosen by decompose (default: keep it)')
    a = ap.parse_args(argv)
    parts, out = Path(a.parts), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((parts / 'parts.json').read_text()) if (parts / 'parts.json').exists() else []
    steps = sorted(p for p in parts.glob('*.st*p') if not a.only or p.stem in a.only)
    results = []
    for step in steps:
        try:
            rec = run_part(step, out, a.blender, a.timeout, a.solver)
        except Exception as exc:          # one broken part must not stop the benchmark
            rec = {'name': step.stem, 'status': 'failed', 'stage': 'measure', 'error': repr(exc)[:120]}
        m = rec.get('metrics', {})
        print(f"{rec['name']:28s} {rec['status']:7s} dev={pct(m.get('deviation_max')):>8s} "
              f"vol={pct(m.get('volume_error')):>8s} steps={rec.get('steps', '—')} {rec.get('error', '')}", flush=True)
        results.append(rec)
    (out / 'results.json').write_text(json.dumps(results, indent=1), encoding='utf8')
    (out / 'results.md').write_text(markdown(results, meta), encoding='utf8')


if __name__ == '__main__':
    main()
