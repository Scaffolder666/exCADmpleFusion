"""Turned parts: which way a part faces, and what a turn did. Pure geometry, no Blender API.

A part's box says too little about a turn: a wedge turned left or right fills the same box. Its
reach (how far it goes from its middle, in many directions) tells them apart. A part that looks
the same either way, such as a plain cylinder, has the same reach and is right either way."""
import math

import numpy as np

TOL_REACH = .10          # of the part's longest side: about ten degrees off for a long part
TOL_SEEN = .02           # a smaller difference cannot be seen
TOL_CENTRE = .05         # of the part's longest side, or the 3 % of the model used for places


def _directions(n=64):
    """Directions spread evenly over a sphere."""
    k = np.arange(n) + .5
    z = 1 - 2 * k / n
    a = math.pi * (1 + 5 ** .5) * k
    r = np.sqrt(1 - z * z)
    return np.stack([r * np.cos(a), r * np.sin(a), z], axis=1)


DIRECTIONS = _directions()


def middle(points):
    return (points.min(0) + points.max(0)) / 2


def reach(points):
    return ((points - middle(points)) @ DIRECTIONS.T).max(axis=0)


def _close(now, want, tol, start):
    """Near enough, and past half way where the difference from the start can be seen."""
    limit = np.full(np.shape(want), tol, dtype=float)
    if start is not None:
        short = (want - start) * (want - now) > 0
        limit = np.where(short & (np.abs(want - start) > tol), np.minimum(tol, .5 * np.abs(want - start)), limit)
    return np.abs(now - want) <= limit


def faces_right(now, want, start=None):
    """Whether the points `now` are turned like `want`. `start`: the part before the turn."""
    now, want = np.asarray(now, dtype=float), np.asarray(want, dtype=float)
    span = float(np.ptp(want, axis=0).max()) or 1.
    here, goal = reach(now), reach(want)
    off = np.abs(here - goal).max()
    if off > TOL_REACH * span:
        return False
    # Near the goal is not enough for a small turn or a nearly even part: it must look more like the
    # goal than like the part not turned yet, or turned the other way.
    for other in _others(start, want):
        far = reach(other)
        if np.abs(far - goal).max() > TOL_SEEN * span and off >= np.abs(here - far).max():
            return False
    return True


def _others(start, want):
    if start is None:
        return
    start = np.asarray(start, dtype=float)
    yield start
    turn = motion(start, want)
    if turn:
        axis, angle, pivot = turn
        yield rotated(start, axis, -angle, pivot)


def in_place(now, want, start=None, model_tol=0.):
    """Turned like `want` and with its middle where `want` has it, by eye."""
    now, want = np.asarray(now, dtype=float), np.asarray(want, dtype=float)
    span = float(np.ptp(want, axis=0).max()) or 1.
    tol = max(TOL_CENTRE * span, min(model_tol, .25 * span))
    before = middle(np.asarray(start, dtype=float)) if start is not None else None
    return bool(_close(middle(now), middle(want), tol, before).all()) and faces_right(now, want, start)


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
