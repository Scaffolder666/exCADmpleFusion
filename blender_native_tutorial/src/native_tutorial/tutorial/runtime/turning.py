"""Turned parts: which way a part faces, and what a turn did. Pure geometry, no Blender API.

A part's box says too little about a turn: a wedge turned left or right fills the same box. Its
reach (how far it goes from its middle, in many directions) tells them apart. A part that looks
the same either way, such as a plain cylinder, has the same reach and is right either way."""
import math

import numpy as np

TOL_REACH = .10          # of the part's longest side: about ten degrees off for a long part
TOL_BIGGER = .25         # a part made this much too big or small is still judged by its turn alone
TOL_SEEN = .02           # a smaller difference cannot be seen
TOL_MOVED = .03          # a smaller move cannot be seen (as actions.TOL_SEEN)
TOL_CENTRE = .05         # of the part's longest side, or the 3 % of the model used for places,
TOL_SMALL = .5           # but at most half of a small part (as actions.TOL_SMALL)


def _directions(n=64):
    """Directions spread evenly over a sphere."""
    k = np.arange(n) + .5
    z = 1 - 2 * k / n
    a = math.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), r * np.sin(a), z], axis=1)


DIRECTIONS = _directions()


WHITE = 1.14       # Blender's white circle around the three rings, for a ring of 1 (measured)


def ring_spot(axis, towards, angle):
    """Where to take a turning ring: a direction from the part's middle, on the side the learner sees and, on the
    screen, clear of the other two rings and of the white circle (there Blender may take one of those).
    None when the turn is not about X, Y or Z. towards: the direction to the eye."""
    axis, towards = np.asarray(axis, dtype=float), np.asarray(towards, dtype=float)
    main = int(np.argmax(np.abs(axis)))
    if abs(axis[main]) < .999:
        return None
    towards = towards / np.linalg.norm(towards)
    round_ = np.arange(72) * math.tau / 72
    ring = lambda k: np.outer(np.cos(round_), np.eye(3)[(k + 1) % 3]) + np.outer(np.sin(round_), np.eye(3)[(k + 2) % 3])
    flat = lambda p: p - np.outer(p @ towards, towards)       # as on the screen
    n = axis / np.linalg.norm(axis)
    spots = ring(main)
    others = np.concatenate([q[q @ towards > -.05] for q in (ring((main + 1) % 3), ring((main + 2) % 3))])
    near = np.linalg.norm(flat(spots)[:, None] - flat(others)[None], axis=2).min(axis=1)
    clear = np.minimum(near, WHITE - np.linalg.norm(flat(spots), axis=1))
    after = spots * math.cos(angle) + np.cross(n, spots) * math.sin(angle)
    return spots[np.argmax(np.where(spots @ towards > .15, clear + .1 * (after @ towards), -9.))]


def middle(points):
    return (points.min(0) + points.max(0)) / 2


def reach(points):
    return ((points - middle(points)) @ DIRECTIONS.T).max(axis=0)


def _close(now, want, tol, start, seen):
    """Near enough, and past half way where the difference from the start can be seen."""
    limit = np.full(np.shape(want), tol, dtype=float)
    if start is not None:
        short = (want - start) * (want - now) > 0
        limit = np.where(short & (np.abs(want - start) > seen), np.minimum(tol, .5 * np.abs(want - start)), limit)
    return np.abs(now - want) <= limit


def faces_right(now, want, start=None):
    """Whether the points `now` are turned like `want`. `start`: the part before the turn.
    Its size had its own step: made a little too big or small, it is also compared at the right size."""
    now, want = np.asarray(now, dtype=float), np.asarray(want, dtype=float)
    span = float(np.ptp(want, axis=0).max()) or 1.
    here, goal = reach(now), reach(want)
    others = [reach(other) for other in _others(start, want)]
    turn = motion(start, want) if start is not None else None
    if turn and not _seen_from_the_end(now, want, start, turn):
        return False
    size = goal.max() / max(here.max(), 1e-9)
    return _alike(here, goal, others, span) or (1 / (1 + TOL_BIGGER) <= size <= 1 + TOL_BIGGER and _alike(here * size, goal, others, span))


def _seen_from_the_end(now, want, start, turn):
    """A long part turned around its own length hardly changes its reach: it is also judged as seen along the axis,
    by its width (the slats of a seat, 2027-01-01). A round part looks the same either way and is right."""
    axis, angle, pivot = turn
    flat = lambda points: np.asarray(points, dtype=float) - np.outer(np.asarray(points, dtype=float) @ axis, axis)
    goal = flat(want)
    wide = float(2 * reach(goal).max()) or 1.
    here = reach(flat(now))
    here = here * np.clip(reach(goal).max() / max(here.max(), 1e-9), 1 / (1 + TOL_BIGGER), 1 + TOL_BIGGER)      # its size had its own step
    return _alike(here, reach(goal), [reach(flat(start)), reach(flat(rotated(start, axis, -angle, pivot)))], wide)


def _alike(here, goal, others, span):
    off = np.abs(here - goal).max()
    if off > TOL_REACH * span:
        return False
    # Near the goal is not enough for a small turn or a nearly even part: it must look more like the
    # goal than like the part not turned yet, or turned the other way.
    return not any(np.abs(far - goal).max() > TOL_SEEN * span and off >= np.abs(here - far).max() for far in others)


def _others(start, want):
    if start is None:
        return
    start = np.asarray(start, dtype=float)
    yield start
    turn = motion(start, want)
    if turn:
        axis, angle, pivot = turn
        yield rotated(start, axis, -angle, pivot)


def in_place(now, want, start=None, model_tol=0., axis=slice(None)):
    """Turned like `want` and with its middle where `want` has it, by eye. `axis`: judge its place in this direction only."""
    now, want = np.asarray(now, dtype=float), np.asarray(want, dtype=float)
    span = float(np.ptp(want, axis=0).max()) or 1.
    tol = max(TOL_CENTRE * span, min(model_tol, TOL_SMALL * span))
    before = middle(np.asarray(start, dtype=float)) if start is not None else None
    return bool(_close(middle(now), middle(want), tol, before, TOL_MOVED * span)[axis].all()) and faces_right(now, want, start)


def _box(box):
    return np.asarray(box['lo'], dtype=float), np.asarray(box['hi'], dtype=float)


def middle_near(lo, hi, want, model_tol, axis=slice(None)):
    """A quick first look, before a part's points are read."""
    a, b = _box(want)
    limit = max(TOL_CENTRE * (b - a).max(), min(model_tol, TOL_SMALL * (b - a).max())) * 1.5 + 1e-9
    return bool((np.abs((np.asarray(lo) + hi) / 2 - (a + b) / 2)[axis] <= limit).all())


def shape_in_box(steps, want):
    """The teacher's part want['id'] as last seen with the size of the box `want`, put into that box, or None.
    The place of a part to click has no id: then it is the last part of that size."""
    lo, hi = _box(want)
    span = float((hi - lo).max()) or 1.
    for step in reversed(steps):
        if want.get('id') not in (None, step.get('object')) or not step.get('frames'):
            continue
        points = np.asarray(step['frames'][-1]['vertices'], dtype=float)
        if len(points) and np.abs(np.ptp(points, axis=0) - (hi - lo)).max() <= 2e-3 * span:
            return points + (lo + hi) / 2 - middle(points)
    return None


def moved_there(now, shape, want, start=None, model_tol=0., axis=slice(None)):
    """`now` has the teacher's shape at the box `want`. `start`: the box before a move; a step that turns or
    sizes the part has its own checks."""
    lo, hi = _box(want)
    before = None
    if start is not None:
        a, b = _box(start)
        if np.abs((b - a) - (hi - lo)).max() > 2e-3 * ((hi - lo).max() or 1.):
            return False
        before = shape + (a + b) / 2 - (lo + hi) / 2
    return in_place(now, shape, before, model_tol, axis)


def motion(before, after):
    """(axis, angle, pivot) of the turn that takes `before` to `after`, point by point, or None."""
    a, b = np.asarray(before, dtype=float), np.asarray(after, dtype=float)
    if a.shape != b.shape or len(a) < 3:
        return None
    ca, cb = a.mean(0), b.mean(0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    d = np.sign(np.linalg.det(vt.T @ u.T)) or 1.
    r = vt.T @ np.diag([1, 1, d]) @ u.T
    if np.abs((a - ca) @ r.T + cb - b).max() > 1e-3 * max(float(np.ptp(a, axis=0).max()), 1e-9):
        return None                      # resized or bent as well: not a plain turn
    angle = math.acos(max(-1., min(1., (np.trace(r) - 1) / 2)))
    if angle < 1e-4:
        return None
    if math.pi - angle < 1e-4:
        w, v = np.linalg.eigh(r)
        axis = v[:, int(np.argmax(w))]
    else:
        axis = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]) / (2 * math.sin(angle))
    axis = axis / np.linalg.norm(axis)
    pivot = np.linalg.pinv(np.eye(3) - r) @ (cb - r @ ca)
    return axis, angle, pivot + axis * ((ca - pivot) @ axis)


def rotated(points, axis, angle, pivot):
    p = np.asarray(points, dtype=float) - pivot
    c, s = math.cos(angle), math.sin(angle)
    return p * c + np.cross(axis, p) * s + np.outer(p @ axis, axis) * (1 - c) + pivot
