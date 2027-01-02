"""Is the shape the learner just added the one the lesson starts from, and if not, which box of Blender's small
"Add Cylinder" panel puts it right (user request 2026-12-25: say what is wrong, one thing at a time)?

Two things differ from the recording. Blender adds a 2 m shape, and in a lesson measured in mm that is a thousand
times too big; and it keeps the last numbers typed into that panel, so after a six-sided nut the next cylinder has
six sides too. Points are relative to the shape's own origin. Pure; no Blender API."""
import math

ROUND = 12              # with this many sides or more a circle looks round: 16, 32 and 64 are equally right
CLOSE = .02
EYE = .25               # sizes judged by eye (a long thin shape: actions.TOL_THIN)
# Blender's panel in widget units (5.3, interface sizes 1 and 2): middle of the first row and of its head from the
# top, from row to row, height; Location X, Y, Z are counted from the bottom.
FIRST, HEAD, PITCH, HIGH = 2.12, .62, 1.11, 1.05
PLACE = (6.02, 5.05, 4.05)


def measure(points):
    """(kind, its numbers) of a level plane, an upright cube, cylinder or cone, or None."""
    low, high = min(p[2] for p in points), max(p[2] for p in points)
    tall = high - low
    if tall <= 0:
        wide = [max(p[i] for p in points) - min(p[i] for p in points) for i in (0, 1)]
        return ('plane', {'size': wide[0]}) if len(points) == 4 and 0 < wide[0] and abs(wide[0] - wide[1]) < CLOSE * wide[0] else None
    ends = [[p for p in points if abs(p[2] - z) < 1e-4 * tall] for z in (low, high)]
    if sum(map(len, ends)) != len(points):
        return None
    reach = [max(math.hypot(p[0], p[1]) for p in e) for e in ends]
    n = max(map(len, ends))
    if n == 4 and len(points) == 8 and abs(reach[0] / math.sqrt(2) * 2 - tall) < CLOSE * tall:
        return 'cube', {'size': tall}
    if len(ends[0]) == len(ends[1]) and abs(reach[0] - reach[1]) < CLOSE * max(reach):
        return 'cylinder', {'vertices': n, 'radius': reach[0], 'depth': tall}
    return 'cone', {'vertices': n, 'radius1': reach[0], 'radius2': reach[1], 'depth': tall}


def same_sides(mine, theirs):
    """The faces selected here are the lesson's: the same number of them, each with as many sides, or both round."""
    return len(mine) == len(theirs) and all(a == b or min(a, b) >= ROUND for a, b in zip(sorted(mine), sorted(theirs)))


def wrong(kind, want, points, off=(0, 0, 0)):
    """None when it is right; 'shape' for another shape; else (row, number to type).
    want: the panel's numbers in its own order; `off`: how far its origin is
    from where the lesson adds it."""
    found = measure(points)
    if found is None or found[0] != kind:
        return 'shape'
    have = found[1]
    size = max(v for k, v in want.items() if k != 'vertices')
    for row in want:
        if row == 'vertices':
            if have[row] != want[row] and min(have[row], want[row]) < ROUND:
                return row, want[row]
        elif abs(have[row] - want[row]) > CLOSE * size:
            return row, want[row]
    axis = next((i for i, d in enumerate(off) if abs(d) > CLOSE * size), None)
    return None if axis is None else ('xyz'[axis], None)


def sizes(shape):
    """The box around a drawn shape, along its own X, Y and Z."""
    return tuple(float(shape[k]) for k in 'xyz') if 'x' in shape else (2. * shape['radius'],) * 2 + (float(shape['depth']),)


def drawn(points, shape, near):
    """What is wrong with a shape drawn on a face, or None: 'away' (another place or another face), 'small', 'big',
    'flat' or 'tall'. points: seen from the lesson's own shape, whose Z points away from the face. Its sides do not
    matter here, and close is right: a quarter of its size, and `near` for its place."""
    *across, depth = sizes(shape)
    low, high = min(p[2] for p in points), max(p[2] for p in points)
    tall = high - low
    if tall <= 0 or any(min(p[2] - low, high - p[2]) > .02 * tall for p in points):
        return 'away'                       # it stands on another face
    x, y = ((min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in (0, 1))
    aside = math.hypot(x, y) > near
    if aside and any(abs(v) > a / 2 for v, a in zip((x, y), across)) or abs(low + depth / 2) > max(.25 * depth, .05 * max(across)):
        return 'away'
    if 'radius' in shape:           # its corners need not lie along X or Y
        wide = [max(math.hypot(p[0] - x, p[1] - y) for p in points) / shape['radius']]
    else:
        wide = [(max(p[i] for p in points) - min(p[i] for p in points)) / across[i] for i in (0, 1)]
    by = [max(EYE, min(.02 * max(*across, depth) / a, .4)) for a in across]
    if any(w < 1 - b for w, b in zip(wide, by)):
        return 'small'
    if any(w > 1 + b for w, b in zip(wide, by)):
        return 'big'
    if aside:                       # as big as asked, but beside its place; one drawn too small from the right corner is 'small'
        return 'away'
    if not 1 - EYE <= tall / depth <= 1 + EYE:
        return 'flat' if tall < depth else 'tall'
    return None


def place(want, row, high):
    """(middle from the top, height) of a row in widget units; `high`: the panel's whole height. None: its head."""
    if row is None:
        return HEAD, HIGH
    return (high - PLACE['xyz'.index(row)] if row in 'xyz' else FIRST + PITCH * list(want).index(row)), HIGH
