"""What a part rests on (user decision 2027-01-02): before a part is moved to its place, the teacher shows the finished parts that
decide where that is. Found in the geometry alone, never by a name or a step's number; whatever is not certain is not said.
Pure logic; no Blender API."""
import numpy as np

from . import comparing, performing

NEAR = .002       # of the part's size: closer than this, two faces touch
DOWN = .5         # the part's face looks at least this much down: it rests, it does not only lean
MOSTLY = .5       # this much of a support's face is under the part: a small part on a wide board is not placed by the board
MOST = 4          # more supports than this are a surface, not something to look at one by one
TOPS = {1: 'top of this part', 2: 'tops of these two parts', 3: 'tops of these three parts', 4: 'tops of these four parts'}


def moves(step):
    """Does this step bring a part that is there already to another place?"""
    args = step.get('args') or {}
    if step.get('operator') == 'object.duplicate':
        return any(args.get('value') or ())
    return step.get('operator') == 'object.transform' and (args.get('transform') == 'translate' or any(m['transform'] == 'translate' for m in args.get('moves') or ()))


def built(steps, index):
    """part -> its shape just before this step. Without the pieces that only cut, or that are joined to another part, and the hidden ones."""
    gone = {p for s in steps for p in comparing.uses(s)} | {p for s in steps[:index] for p in s.get('put_away') or ()}
    return {s['object']: _shape(s) for s in steps[:index] if s.get('frames') and s.get('object') not in gone}


def supports(steps, index):
    """The outlines of the faces that this step sets its part down on, one for each part below, as [(part, points, the way the face looks)]; [] when it is none or not certain."""
    step = steps[index]
    if not moves(step) or not step.get('frames') or any(step['object'] in comparing.uses(s) for s in steps):
        return []
    mine = _faces(_shape(step))
    if mine is None:
        return []
    mine = tuple(x[mine[1][:, 2] < -DOWN] for x in mine)        # what looks down
    if not len(mine[0]):
        return []
    points = np.asarray(_shape(step)['vertices'], float)
    near = NEAR * float(np.ptp(points, axis=0).max())
    low, high = mine[0].min(axis=(0, 1)) - near, mine[0].max(axis=(0, 1)) + near
    out = []
    for name, frame in built(steps, index).items():
        theirs = name != step['object'] and _faces(frame, low, high)
        found = theirs and _touched(mine, theirs, near)
        if found:
            out.append((name, *found))
    return out if len(out) <= MOST else []


def same(steps, before, now):
    """Is this step the same placing once more, only somewhere else: one part, the same tool, shape and way round, on the same
    faces in the same spots of it? Names and orders do not count. Whatever is not certain is not the same."""
    a, b = steps[before], steps[now]
    kind = lambda s: (s.get('operator'), {(s.get('args') or {}).get('transform')} | {m['transform'] for m in (s.get('args') or {}).get('moves') or ()})
    if kind(a) != kind(b) or any((s.get('args') or {}).get('with') for s in (a, b)):
        return False
    rests, again = supports(steps, before), supports(steps, now)
    if not rests or len(rests) != len(again):
        return False
    one, other = (np.asarray(_shape(s)['vertices'], float).reshape(-1, 3) for s in (a, b))
    near = NEAR * float(np.ptp(one, axis=0).max())
    way = other.min(axis=0) - one.min(axis=0)
    if len(one) != len(other) or not _alike(one + way, other, near):
        return False
    area = [float(_faces(_shape(s))[2].sum()) for s in (a, b)]
    if abs(area[0] - area[1]) > 2 * NEAR * area[0]:       # the same corners, but another side is open
        return False
    for _, line, up in rests:
        its = next((r for r in again if np.dot(r[2], up) > .999 and _alike(np.asarray(line, float) + way, np.asarray(r[1], float), near)), None)
        if its is None:
            return False
        again.remove(its)
    return True


def _alike(points, others, near):
    """Each point has one of the others close to it, and the other way round."""
    if len(points) == len(others) and (np.abs(points - others) < near).all():
        return True
    return all((np.linalg.norm(x[i:i + 200, None] - y[None], axis=2).min(axis=1) < near).all() for x, y in ((points, others), (others, points)) for i in range(0, len(x), 200))


def beats(found):
    """The teacher goes round what is there already, and then says that the part comes on it."""
    return [performing.beat(f'Look at the {TOPS[len(found)]}.', 'supports', 'trace', seconds=performing.TRACE * len(found) ** .5),
            performing.beat(f"This one rests on {'it' if len(found) == 1 else 'them'}.", 'supports', 'link', seconds=performing.LINK * len(found))]


def _shape(step):
    frame = step['frames'][-1]
    return frame.get('shown') or frame


def _faces(frame, low=None, high=None):
    """(triangles, the way each looks, its area), without empty ones and only of a part that reaches this box; None when nothing is left."""
    points = np.asarray(frame['vertices'], float).reshape(-1, 3)
    if low is not None and (not len(points) or (points.min(axis=0) > high).any() or (points.max(axis=0) < low).any()):
        return None
    corners = frame.get('triangles') or [(f[0], f[i], f[i + 1]) for f in frame['faces'] for i in range(1, len(f) - 1)]
    t = points[np.asarray(corners, int).reshape(-1, 3)]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    long = np.linalg.norm(n, axis=1)
    keep = long > 1e-9 * max(float(long.max(initial=0.)), 1e-12)
    return (t[keep], n[keep] / long[keep, None], long[keep] / 2) if keep.any() else None


def _touched(mine, theirs, near):
    """The flat face of another part that the part lies on most, if the part covers most of it: (outline, the way it looks), or None."""
    (a, na, _), (b, nb, size_b) = mine, theirs
    lowest, highest = b.min(axis=1) - near, b.max(axis=1) + near
    touching = {}
    for face, way in zip(a, na):
        close = (nb @ way < -.999) & (np.abs((b - face[0]) @ way).max(axis=1) < near) & (lowest < face.max(axis=0)).all(axis=1) & (highest > face.min(axis=0)).all(axis=1)
        for j in np.flatnonzero(close):
            shared = _overlap(face, b[j], way)
            if shared > 0:
                touching[int(j)] = touching.get(int(j), 0.) + shared
    best, left = (0., None), set(touching)
    while left:
        first = left.pop()
        flat = np.flatnonzero((nb @ nb[first] > .999) & (np.abs((b - b[first][0]) @ nb[first]).max(axis=1) < near))
        face = _connected(b, flat, first, near)
        left -= face
        shared = sum(touching.get(j, 0.) for j in face)
        if shared > max(best[0], MOSTLY * size_b[list(face)].sum()):
            best = (shared, face)
    if best[1] is None:
        return None
    face = best[1]
    key = lambda p: tuple(int(round(c / near)) for c in p)
    its = {key(p) for j in face for p in b[j]}
    beside = [j for j in range(len(b)) if j in face or sum(key(p) in its for p in b[j]) > 1]
    lines = performing.rims([[tuple(p) for p in b[j].tolist()] for j in beside], [j in face for j in beside], key)
    return lines and (lines[0], tuple(float(x) for x in nb[next(iter(face))]))


def _connected(triangles, among, first, near):
    """The triangles that hang together with the first one."""
    corners = {int(j): {tuple(np.round(p / near).astype(int)) for p in triangles[j]} for j in among}
    face, edge = {int(first)}, [int(first)]
    while edge:
        at = corners[edge.pop()]
        new = [j for j in corners if j not in face and len(at & corners[j]) > 1]
        face.update(new)
        edge += new
    return face


def _overlap(a, b, normal):
    """The area two triangles in one plane share."""
    u = np.cross(normal, (1., 0., 0.) if abs(normal[0]) < .9 else (0., 1., 0.))
    u /= np.linalg.norm(u)
    w = np.cross(normal, u)
    flat = lambda t: [(float(p @ u), float(p @ w)) for p in t]
    shape, cut = flat(a), flat(b)
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(*cut) < 0:
        cut.reverse()
    for p, q in zip(cut, cut[1:] + cut[:1]):
        kept = []
        for r, s in zip(shape, shape[1:] + shape[:1]):
            dr, ds = side(p, q, r), side(p, q, s)
            if dr >= 0:
                kept.append(r)
            if dr * ds < 0:
                t = dr / (dr - ds)
                kept.append((r[0] + t * (s[0] - r[0]), r[1] + t * (s[1] - r[1])))
        shape = kept
        if len(shape) < 3:
            return 0.
    return abs(sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(shape, shape[1:] + shape[:1]))) / 2
