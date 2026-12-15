"""Execution validation of a modeling workflow (P1, 2026-12-15).

The workflow's operations are executed by real Blender (the isolated native
compiler) and the final mesh is compared with the ORIGINAL part: the exact
B-rep tessellated before any hole or blend was removed. Each Boolean solver
(Fast = FLOAT, Exact) is tried on the same operations; the one that matches the
part best is written into the workflow, so a tutorial later executes exactly
the operations and arguments that were validated.

Writes, next to the workflow:
  workflow.json     the operations, with the chosen solver and a validation summary
  validation.json   every solver's run: metrics, grade, per-step geometry hashes
  compiled.json     the chosen run's intermediate geometry (every step's frames)

Needs numpy and a Blender executable (not the AI, not CadQuery).
Grades use the largest part dimension (TARGET_SPAN Blender units):
  exact  max surface deviation <= 0.5 % and volume error <= 1 %
  close  max surface deviation <= 3 %   and volume error <= 5 %
  wrong  anything larger; failed: Blender could not execute the operations.
A workflow is VALIDATED when its best run is exact or close.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np

try:
    from . import workflow as W
except ImportError:          # run directly
    import workflow as W

SPAN = 4.0                                    # decompose.TARGET_SPAN
EXACT, CLOSE = (.005, .01), (.03, .05)
RANK = {'exact': 0, 'close': 1, 'wrong': 2, 'failed': 3}
COMPILER = Path(__file__).resolve().parents[2] / 'compiler_cli.py'


# --- mesh measures (same as tools/decompose_bench/run_bench.py) -----------------------

def arrays(mesh, tri_key):
    return np.asarray(mesh['vertices'], float), np.asarray(mesh[tri_key], int).reshape(-1, 3)


def volume(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6)


def _area(V, T):
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return .5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def sample(V, T, n, rng):
    w = _area(V, T)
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
    return {'deviation_max': float(max(d_ro.max(), d_or.max()) / SPAN),
            'deviation_p95': float(np.percentile(np.concatenate([d_ro, d_or]), 95) / SPAN),
            'missing_max': float(d_ro.max() / SPAN),
            'extra_max': float(d_or.max() / SPAN),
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


def frame_hash(frame):
    """Geometry fingerprint of one frame (vertices to 1e-4, faces)."""
    v = np.round(np.asarray(frame.get('vertices', []), float), 4) + 0.
    text = json.dumps([v.tolist(), frame.get('faces', [])], separators=(',', ':'))
    return hashlib.sha256(text.encode('utf8')).hexdigest()[:16]


# --- execution ------------------------------------------------------------------------

def execute(spec_path, compiled_path, blender, timeout=600):
    """Run the native compiler in background Blender. Returns (ok, error)."""
    compiled_path = Path(compiled_path)
    if compiled_path.exists():
        compiled_path.unlink()
    try:
        r = subprocess.run([str(blender), '-b', '--factory-startup', '--python', str(COMPILER), '--',
                            '--spec', str(spec_path), '--output', str(compiled_path)],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, 'timeout'
    if not compiled_path.exists():
        err = [l for l in (r.stdout + r.stderr).splitlines() if 'Error' in l or 'rror:' in l]
        return False, ' '.join(err[-2:]) or 'no output'
    return True, ''


def run(wf, solver, reference, folder, blender, timeout=600):
    """Execute the workflow with one Boolean solver and measure it against the part."""
    folder = Path(folder)
    trial = W.with_solver(wf, solver)
    spec, compiled = folder / f'spec_{solver}.json', folder / f'compiled_{solver}.json'
    spec.write_text(json.dumps(W.to_spec(trial)), encoding='utf8')
    rec = {'solver': solver, 'operations_hash': W.operations_hash(trial)}
    t = time.monotonic()
    ok, error = execute(spec, compiled, blender, timeout)
    rec['execute_s'] = round(time.monotonic() - t, 2)
    if not ok:
        rec.update(grade='failed', error=error)
        return rec, trial
    steps = json.loads(compiled.read_text())['steps']
    rec['step_geometry'] = [frame_hash(s['frames'][-1]) for s in steps]
    final = steps[-1]['frames'][-1]
    if not final.get('triangles'):
        rec.update(grade='wrong', error='rebuilt mesh is empty')
        return rec, trial
    m = compare(reference, final)
    rec.update(metrics=m, grade=grade(m))
    return rec, trial


def _better(a, b):
    """Is run a better than run b? Grade first, then the smaller deviation."""
    if RANK[a['grade']] != RANK[b['grade']]:
        return RANK[a['grade']] < RANK[b['grade']]
    da = a.get('metrics', {}).get('deviation_max', float('inf'))
    db = b.get('metrics', {}).get('deviation_max', float('inf'))
    return da < db


def validate(folder, blender, solvers=W.SOLVERS, timeout=600, repeat=False):
    """Validate folder/workflow.json against folder/reference.json (the original
    part). Rewrites workflow.json with the chosen solver; writes validation.json
    and compiled.json. With repeat, the chosen run is executed once more and
    its per-step geometry must be identical (reproducibility check)."""
    folder = Path(folder)
    wf = W.load(folder / 'workflow.json')
    reference = json.loads((folder / 'reference.json').read_text())
    runs, best, chosen = [], None, None
    for solver in solvers:
        rec, trial = run(wf, solver, reference, folder, blender, timeout)
        runs.append(rec)
        if best is None or _better(rec, best):
            best, chosen = rec, trial
    status = 'validated' if best['grade'] in ('exact', 'close') else 'not_validated'
    report = {'workflow_operations_hash': best['operations_hash'], 'reference': 'reference.json (original part, not simplified)',
              'thresholds': {'exact': EXACT, 'close': CLOSE, 'relative_to': 'largest part dimension'},
              'status': status, 'chosen_solver': best['solver'], 'grade': best['grade'], 'runs': runs}
    if repeat and best['grade'] != 'failed':
        again, _ = _repeat(wf, best['solver'], reference, folder, blender, timeout)
        report['reproducible'] = again.get('step_geometry') == best.get('step_geometry')
    chosen['validation'] = {'status': status, 'solver': best['solver'], 'grade': best['grade'],
                            'operations_hash': best['operations_hash'], 'report': 'validation.json'}
    W.save(chosen, folder / 'workflow.json')
    (folder / 'validation.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    source = folder / f"compiled_{best['solver']}.json"
    if source.exists():
        (folder / 'compiled.json').write_bytes(source.read_bytes())
    for solver in solvers:                    # the chosen run is kept as compiled.json
        for name in (f'spec_{solver}.json', f'compiled_{solver}.json'):
            p = folder / name
            if p.exists():
                p.unlink()
    return report


def _repeat(wf, solver, reference, folder, blender, timeout):
    sub = Path(folder) / 'repeat'
    sub.mkdir(exist_ok=True)
    rec, _ = run(wf, solver, reference, sub, blender, timeout)
    for p in sub.iterdir():
        p.unlink()
    sub.rmdir()
    return rec, None
