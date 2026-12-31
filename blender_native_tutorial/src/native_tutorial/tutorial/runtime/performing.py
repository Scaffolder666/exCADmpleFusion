"""The teacher's hand, moved as a person moves it, and what it says meanwhile (user decision 2026-12-31): one short sentence
and one gesture at a time, so that the hand is at a thing while its name is heard. What Blender would open is drawn, never
opened. Pure logic; no Blender API."""
import math
import re

SETTLE = .16          # a person looks once more before clicking
PRESS = .16           # how long the click is seen
CIRCLE = 1.15         # once round a thing
TRACE = 1.6           # once along an edge
CALL = 4.             # seconds the learner is left alone before the hand comes to help
WORD = .30            # seconds to read a word where there is no voice
OPERATIONS = ('INTERSECT', 'UNION', 'DIFFERENCE')       # Blender's three buttons, left to right: middle, half width
OPERATION_AT = {name: (.29 + .26 * i, .13) for i, name in enumerate(OPERATIONS)}
GROUPS = ('Edit', 'Generate', 'Deform', 'Normals', 'Physics')
# Blender 5.3's Generate menu for a mesh
GENERATE = ('Array', 'Array (Legacy)', 'Bevel', 'Boolean', 'Build', 'Curve to Tube', 'Decimate', 'Edge Split', 'Mask', 'Mirror', 'Multiresolution',
            'Remesh', 'Scatter on Surface', 'Screw', 'Skin', 'Solidify', 'Subdivision Surface', 'Triangulate', 'Volume to Mesh', 'Weld', 'Wireframe')


def seconds(way, size=40.):
    """How long a hand takes: near and large things quickly, far and small ones slowly (Fitts's law)."""
    return min(1.15, .2 + .17 * math.log2(way / max(size, 8.) + 1)) if way > 1. else 0.


def along(start, goal, t):
    """Where the hand is on its way: it gathers speed, slows down before the goal, and its path is a little bent."""
    t = min(1., max(0., t))
    done = t * t * t * (10 - 15 * t + 6 * t * t)
    dx, dy = goal[0] - start[0], goal[1] - start[1]
    bow = .09 * math.sin(math.pi * done) * (1 if dx >= 0 else -1)
    return start[0] + dx * done - dy * bow, start[1] + dy * done + dx * bow


class Hand:
    """One hand for the whole lesson, in window pixels: every way begins where the last one ended."""

    def __init__(self):
        self.start = self.goal = None
        self.since = self.takes = 0.

    def put(self, at):
        self.start = self.goal = tuple(at)
        self.takes = 0.

    def aim(self, goal, now, size=40.):
        goal = tuple(goal)
        if self.goal is None:
            return self.put(goal)
        if math.dist(goal, self.goal) > 3.:
            here = self.at(now)
            self.start, self.goal, self.since, self.takes = here, goal, now, seconds(math.dist(here, goal), size)

    def at(self, now):
        return along(self.start, self.goal, (now - self.since) / self.takes) if self.takes else self.goal

    def there(self, now):
        return now - self.since >= self.takes


def beat(say, at, act='click', opens=None):
    """say: the sentence; at: what the hand goes to; act: 'click', 'circle', 'trace' or 'rest'; opens: what the click opens."""
    return {'say': say, 'at': at, 'act': act, 'opens': opens}


def add(why, piece, group, name, tab_open, first):
    """Adding a modifier. why: what it is for, said the first time; piece: 'box' or 'piece' it will use, or None."""
    out = [beat(why, 'part', 'circle')] if why and first else []
    if piece:
        out.append(beat(f'We cut with this {piece}.', 'piece', 'circle'))
    if not tab_open:
        out.append(beat('Open the wrench.', 'tab', opens='tab'))
    return out + [beat('Click Add Modifier.', 'add', opens='groups'), beat(f'{group}.', 'group', opens='items'), beat(f'Then {name}.', 'item', opens='')]


def choose(name, operation=None, cuts=False):
    """Choosing the part a modifier uses; operation: one that Blender does not start with; cuts: there is an edge to show."""
    out = [beat('It cuts along this line.', 'rim', 'trace')] if cuts else []
    out += [beat(f'Click {operation.title()}.', 'operation')] if operation else []
    return out + [beat('Click the Object box.', 'row', opens='names'), beat(f'And choose {name}.', 'name', opens='')]


NOW_YOU = beat('Now you.', 'rest', 'rest')


def takes(act):
    """Seconds a gesture lasts once the hand is there."""
    return {'circle': CIRCLE, 'trace': TRACE}.get(act, PRESS)


def lasts(item):
    """Seconds a beat is given where no voice says how long it takes."""
    return .35 + WORD * len(re.findall(r'\w+', item['say'])) + takes(item['act']) * .3


def window(names, wanted, most=8):
    """The part of a long list around the wanted name."""
    names = list(names)
    at = names.index(wanted) if wanted in names else 0
    first = max(0, min(at - most // 2, len(names) - most))
    return names[first:first + most]


def rims(triangles, new, key):
    """The lines a cut leaves on a part, where new surface meets old: lists of corners, the longest first.
    new: which triangles the cut made; key: corner -> what tells it from others, as two may lie in one place."""
    sides = {}
    for triangle, made in zip(triangles, new):
        for a, b in zip(triangle, (*triangle[1:], triangle[0])):
            sides.setdefault(frozenset((key(a), key(b))), []).append((bool(made), a, b))
    after = {}
    for side, found in sides.items():
        if len(side) == 2 and len({made for made, _, _ in found}) == 2:
            a, b = found[0][1:]
            after.setdefault(key(a), []).append(b)
            after.setdefault(key(b), []).append(a)
    out = []
    while after:
        at = next((k for k, v in after.items() if len(v) == 1), next(iter(after)))      # an open line from its end
        line = []
        while after.get(at):
            corner = after[at].pop()
            back = after[key(corner)]
            start = next(c for c in back if key(c) == at)
            back.remove(start)
            line = line or [start]
            line.append(corner)
            if not after[at]:
                del after[at]
            at = key(corner)
        if not after.get(at, True):
            del after[at]
        if line:
            out.append(line)
    return sorted(out, key=len, reverse=True)


def way(points, t):
    """The part of a line on the screen drawn by now, at an even pace that starts and ends gently."""
    t = min(1., max(0., t))
    left = (t * t * (3 - 2 * t)) * sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    out = [tuple(points[0])]
    for a, b in zip(points, points[1:]):
        long = math.dist(a, b)
        if long >= left:
            if long:
                out.append((a[0] + (b[0] - a[0]) * left / long, a[1] + (b[1] - a[1]) * left / long))
            break
        out.append(tuple(b))
        left -= long
    return out
