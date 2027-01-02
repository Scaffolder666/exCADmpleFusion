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
DRAG = 1.5            # one pull
SCROLL = 1.6          # the arrow of a list to scroll
LINK = .9             # a line from one thing to another
UNDERLINE = .6        # a line under one number
LIGHT_FADES = .35      # the light around the hand comes and goes in this time
ON_THE_MODEL = ('handle', 'drag', 'pick', 'part', 'piece', 'rim', 'supports')      # gestures at the work itself
STAYS, FADES = .9, .7 # seconds a drawn mark is kept once it is done, and seconds until it is gone
OPERATIONS = ('INTERSECT', 'UNION', 'DIFFERENCE')       # Blender's three buttons, left to right: middle, half width
OPERATION_AT = {name: (.29 + .26 * i, .13) for i, name in enumerate(OPERATIONS)}
GROUPS = ('Edit', 'Generate', 'Deform', 'Normals', 'Physics')
# Blender 5.3's Generate menu for a mesh
GENERATE = ('Array', 'Array (Legacy)', 'Bevel', 'Boolean', 'Build', 'Curve to Tube', 'Decimate', 'Edge Split', 'Mask', 'Mirror', 'Multiresolution',
            'Remesh', 'Scatter on Surface', 'Screw', 'Skin', 'Solidify', 'Subdivision Surface', 'Triangulate', 'Volume to Mesh', 'Weld', 'Wireframe')


def seconds(way, size=40.):
    """How long a hand takes: near and large things quickly, far and small ones slowly (Fitts's law)."""
    return min(1.15, .2 + .17 * math.log2(way / max(size, 8.) + 1)) if way > 1. else 0.


def fades(since):
    """1 at once, 0 after LIGHT_FADES."""
    return max(0., min(1., 1. - since / LIGHT_FADES))


def around(points, pad):
    """(x, y, w, h) of a box around points."""
    lo, hi = ([f(p[i] for p in points) for i in (0, 1)] for f in (min, max))
    return lo[0] - pad, lo[1] - pad, hi[0] - lo[0] + 2 * pad, hi[1] - lo[1] + 2 * pad


def moved(box, wanted, passed):
    """The light on its way: it follows quickly, without a jump."""
    if box is None:return wanted
    k = 1. - math.exp(-passed / .12)
    return tuple(a + (b - a) * k for a, b in zip(box, wanted))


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


# The menus the lessons use, as Blender 5.3 lists them; a menu that is not here is explained in words.
MENUS = {
    ('Object Mode',): ('Object Mode', 'Edit Mode', 'Sculpt Mode', 'Vertex Paint', 'Weight Paint', 'Texture Paint'),
    ('Edit Mode',): ('Object Mode', 'Edit Mode', 'Sculpt Mode', 'Vertex Paint', 'Weight Paint', 'Texture Paint'),
    ('Add',): ('Search...', 'Mesh', 'Curve', 'Surface', 'Metaball', 'Text', 'Point Cloud', 'Volume', 'Grease Pencil', 'Armature', 'Lattice', 'Empty',
               'Image', 'Light', 'Light Probe', 'Camera', 'Speaker', 'Force Field', 'Collection Instance'),
    ('Add', 'Mesh'): ('Plane', 'Cube', 'Circle', 'Quad Sphere', 'UV Sphere', 'Ico Sphere', 'Cylinder', 'Cone', 'Torus', 'Grid', 'Monkey'),
    ('Mesh',): ('Transform', 'Mirror', 'Snap', 'Duplicate', 'Extrude', 'Merge', 'Split', 'Separate', 'Bisect', 'Knife Project', 'Knife Topology Tool',
                'Convex Hull', 'Symmetrize', 'Snap to Symmetry', 'Normals', 'Shading', 'Weights', 'Set Attribute', 'Sort Elements', 'Show/Hide', 'Clean Up', 'Delete'),
    ('Mesh', 'Extrude'): ('Extrude Faces', 'Extrude Faces Along Normals', 'Extrude Individual Faces', 'Extrude Manifold', 'Extrude Edges', 'Extrude Vertices',
                          'Extrude Repeat', 'Spin'),
    ('Mesh', 'Merge'): ('At Center', 'At Cursor', 'Collapse', 'By Distance'),
    ('Mesh', 'Normals'): ('Flip', 'Recalculate Outside', 'Recalculate Inside', 'Set from Faces', 'Rotate...', 'Point to Target...', 'Merge', 'Split', 'Average'),
    ('Vertex',): ('Extrude Vertices', 'Extrude to Cursor or Add', 'Bevel Vertices', 'New Edge/Face from Vertices', 'Connect Vertex Path', 'Connect Vertex Pairs',
                  'Rip Vertices', 'Rip Vertices and Fill', 'Rip Vertices and Extend', 'Slide Vertices', 'Smooth Vertices'),
    ('Object',): ('Transform', 'Set Origin', 'Mirror', 'Clear', 'Apply', 'Snap', 'Duplicate Objects', 'Duplicate Linked', 'Join', 'Copy Objects', 'Paste Objects',
                  'Asset', 'Collection', 'Library Override', 'Relations', 'Parent', 'Modifiers', 'Constraints', 'Track', 'Link/Transfer Data', 'Shade Smooth',
                  'Shade Auto Smooth', 'Shade Flat', 'Animation', 'Rigid Body', 'Quick Effects', 'Convert', 'Show/Hide', 'Clean Up', 'Delete'),
    ('Object', 'Convert'): ('Curve', 'Mesh', 'Point Cloud', 'Curves', 'Grease Pencil', 'Convert to Mesh Plane', 'Trace Image to Grease Pencil'),
    ('Object', 'Apply'): ('Location', 'Rotation', 'Scale', 'All Transforms', 'Rotation & Scale'),
}
PULLS = {'mesh.extrude_region_move': 'Drag the yellow plus.', 'mesh.bevel': 'Drag the yellow handle.', 'mesh.inset': 'Drag the yellow circle inward.'}


AROUND = ('The yellow handle is in here.', 'Drag it outward.')        # it stands on any side of the marked edges


def beat(say, at, act='click', opens=None, sweep=None, seconds=None):
    """say: the sentence; at: what the hand goes to; act: 'click' (press here), 'circle' (this one), 'trace' (along here),
    'link' (these belong together), 'underline' (this number), 'drag' (this way), 'scroll' (this list, up or down) or 'rest'; opens: what the click opens;
    sweep: which part of the action (0 to 1) this pull shows; seconds: how long the gesture takes, if not as usual."""
    return {'say': say, 'at': at, 'act': act, 'opens': opens, 'sweep': sweep, 'seconds': seconds}


def add(why, piece, group, name, tab_open, first, known=False):
    """Adding a modifier. why: what it is for, said the first time; piece: 'box' or 'piece' it will use, or None; known: they did it before."""
    out = [beat(why, 'part', 'circle')] if why and first else []
    if piece:
        out.append(beat(f'This {piece} cuts this part.', 'piece', 'link', seconds=LINK))
    if known:
        return out + [beat(f'Add {article(name)} here.' if tab_open else f'Open the wrench, and add {article(name)}.', 'add' if tab_open else 'tab', 'circle')]
    if not tab_open:
        out.append(beat('Open the wrench.', 'tab', opens='tab'))
    return out + [beat('Click Add Modifier.', 'add', opens='groups'), beat(f'{group}.', 'group', opens='items'), beat(f'Then {name}.', 'item', opens='')]


def scrolled(acts, way, then):
    """What is to be clicked is further up or down the learner's list: only what is shown on the model, then where to scroll."""
    return [a for a in acts if a['at'] in ('part', 'piece', 'rim')] + [beat(f'Scroll {way} in this list.', ('list', way), 'scroll'), beat(then, ('list', way), 'rest')]


def article(name):
    return ('an ' if name[0] in 'AEIOU' else 'a ') + name


def choose(name, operation=None, cuts=False, known=False):
    """Choosing the part a modifier uses; operation: one that Blender does not start with; cuts: there is an edge to show."""
    out = [beat('It cuts along this line.', 'rim', 'trace')] if cuts else []
    out += [beat(f'Click {operation.title()}.', 'operation')] if operation else []
    if known:
        return out + [beat(f'Choose {name} here.', 'row', 'circle')]
    return out + [beat('Click the Object box.', 'row', opens='names'), beat(f'And choose {name}.', 'name', opens='')]


NOW_YOU = beat('Now you.', 'rest', 'rest')


def reason(explained):
    """What is said the first time before the hand begins: the first sentence of the explanation, if it is short and is not
    already what the hand does ("I drag ...")."""
    first = re.split(r'(?<=[.!?])\s+', explained.strip())[0]
    does = re.match(r"(Now |Then |Here )?(I|we) (?!need\b)|In (the|Object Mode)\b|With\b|This time\b|Up here\b", first, re.I)
    return '' if does or len(first.split()) > 15 else first


def menu(path, anchor, known=False):
    """Through a menu: [beats], or None for one that is not in MENUS; known: the learner went there before."""
    for i in range(1, len(path)):
        if path[i] not in MENUS.get(tuple(path[:i]), ()):
            return None
    if known:
        return [beat(f"{', then '.join(path)}.", ('control', anchor), 'circle')]
    out = [beat(f'Open the {path[0]} menu.', ('control', anchor), opens=1)]
    return out + [beat(f'{name}.' if i < len(path) - 1 else f'Then {name}.' if i > 1 else f'Choose {name}.', ('entry', i), opens=i + 1 if i < len(path) - 1 else '')
                  for i, name in enumerate(path) if i]


def mode(name, known=False):
    """Switching to a mode."""
    if known:
        return [beat(f'Go to {name}.', ('control', 'mode'), 'circle')]
    return [beat('Open this list.', ('control', 'mode'), opens=1), beat(f'Choose {name}.', ('entry', 1), opens='')]


def select(targets, kind, everything=False, say=''):
    """Selecting what an action changes."""
    if everything:
        return [beat('Press A: that selects all of it.', 'part', 'circle')]
    out = [beat(say or f'Click this {kind}.', ('target', 0))]
    if targets > 1:
        out.append(beat('Hold Shift, and click the others.' if targets > 2 else 'Hold Shift, and click this one too.', ('target', 1)))
    return out + [beat('', ('target', i)) for i in range(2, min(targets, 4))]


def pull(hand, tool, held):
    """A whole part by its handle. hand: 'Move tool \u25b8 drag the blue arrow'; held: the tool is in the hand already."""
    name, move = (x.strip() for x in hand.split('\u25b8'))
    if ', holding Ctrl' in move:
        move = 'hold Ctrl, and ' + move.replace(', holding Ctrl', '')
    out = [] if held else [beat(f'Take the {name}.', ('control', ('tool', tool)))]
    return out + [beat(('Now ' + move if held else move[:1].upper() + move[1:]) + '.', 'drag', 'drag', sweep=(0., 1.))]


def draw(kind, tool, hidden):
    """A shape drawn on a face; hidden: its tool is in the list behind the button."""
    name = f'Add {kind.title()}'
    return [beat(f'Hold this button, and take {name}.' if hidden else f'Take {name}.', ('control', ('tool', tool))),
            beat('Drag from corner to corner.', 'drag', 'drag', sweep=(0., .6)),
            beat('Let go, move up, and click.', 'drag', 'drag', sweep=(.6, 1.), seconds=1.)]


def fields(pairs):
    """Numbers in the small panel: one at a time, or X, Y and Z of the same thing together (they are read there, not heard)."""
    out, i = [], 0
    while i < len(pairs):
        name, value = pairs[i]
        if name.endswith(' X') and [n for n, _ in pairs[i + 1:i + 3]] == ['Y', 'Z']:
            out.append(beat(f"{'Then' if out else 'Type'} the three {name[:-2]} numbers.", ('field', i, 3), 'underline', seconds=3 * UNDERLINE))
            i += 3
        else:
            out.append(beat(f'Turn {name} {value}.', ('field', i, 1)) if value in ('on', 'off') else
                       beat(f'Set {name} to {value}.', ('field', i, 1), 'underline', seconds=UNDERLINE))
            i += 1
    return out


def bar(name, value, control):
    """One setting in the tool's own bar at the top."""
    return [beat(f'Set {name} to {value}.', ('control', control))]


def settings(rows):
    """A modifier's settings, in its panel. rows: [(name, value as shown, row in the panel, folded)]; folded: behind its small arrow."""
    out = []
    for name, value, row, folded in rows:
        if folded:
            out += [beat('Open this small arrow.', ('setting', row, 'arrow')), beat(f'There, type {value}.', ('setting', row, None), 'rest', seconds=.2)]
        else:
            out.append(beat({'on': f'Tick {name}.', 'off': f'Untick {name}.'}.get(value, f'Set {name} to {value}.'), ('setting', row, None)))
    return out


def gather(pieces):
    """Selecting several parts, the one that stays last."""
    if not pieces:
        return [beat('Click this part.', ('piece', 0))]
    out = [beat('Click this piece.', ('piece', 0))]
    if pieces > 1:
        out.append(beat('Hold Shift, and click the others.', ('piece', 1)))
        out += [beat('', ('piece', i)) for i in range(2, min(pieces, 4))]
    return out + [beat('Shift-click this part last.', ('piece', pieces))]


def select_parts(count):
    """Selecting a set of parts: one click, then the others with Shift."""
    return [beat('Click this part.', ('piece', 0)), beat('Hold Shift, and click the others.', ('piece', 1))] + [beat('', ('piece', i)) for i in range(2, count)]


def copy():
    """A copy that is moved to its place."""
    return [beat('Shift+D makes a copy.', 'drag', 'circle', sweep=(0., 0.)), beat('It goes here.', 'drag', 'drag', sweep=(0., 1.))]


def copy_here(keys):
    """A copy that stays on top of the first one."""
    return [beat(f'{keys} makes a copy.', 'pick', 'circle'), beat('Right-click: it stays right here.', 'pick')]


def join(pieces):
    """Making one part of several (pieces: how many besides the one that stays)."""
    return beat('Press Ctrl+J: now it is one part.', ('piece', pieces), 'link', seconds=LINK * max(1, min(pieces, 3)))


def takes(item):
    """Seconds a gesture lasts once the hand is there."""
    return item['seconds'] or {'circle': CIRCLE, 'trace': TRACE, 'drag': DRAG, 'scroll': SCROLL}.get(item['act'], PRESS)


def lasts(item):
    """Seconds a beat is given where no voice says how long it takes."""
    return .35 + WORD * len(re.findall(r'\w+', item['say'])) + takes(item) * .3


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


def round_it(line, least):
    """How a person marks a flat face: along its edge or, if that is small on the screen, with a ring around it."""
    lo, hi = ([f(q[i] for q in line) for i in (0, 1)] for f in (min, max))
    if max(hi[0] - lo[0], hi[1] - lo[1]) >= 3 * least:
        return line
    x, y = middle(line)
    wide, high = (max(least, (hi[i] - lo[i]) * .75) for i in (0, 1))
    return [(x + wide * math.cos(math.tau * i / 40), y + .75 * high * math.sin(math.tau * i / 40)) for i in range(41)]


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


def strokes(lines, t):
    """Several lines drawn one after the other with one hand: (the lines as far as they are drawn, where the hand is).
    Between two lines the hand is lifted and moves on."""
    lift = .5       # of the time for a line
    now = min(1., max(0., t)) * (len(lines) + lift * (len(lines) - 1))
    out, at = [], tuple(lines[0][0])
    for i, line in enumerate(lines):
        if now < 0:
            at = along(lines[i - 1][-1], line[0], 1 + now / lift)
            break
        out.append(way(line, now))
        at = out[-1][-1]
        now -= 1 + lift
        if now < -lift:
            break
    return out, at


def left(since):
    """How strong a mark still is this long after it was done, 1 to 0."""
    return min(1., max(0., 1 - (since - STAYS) / FADES))


def middle(spots):
    """The middle of what lies at these places on the screen."""
    return tuple((min(q[i] for q in spots) + max(q[i] for q in spots)) / 2 for i in (0, 1))


def outline(spots):
    """The outer corners of what lies at these places, counterclockwise."""
    spots = sorted({(q[0], q[1]) for q in spots})
    sides = []
    for row in (spots, spots[::-1]):
        side = []
        for q in row:
            while len(side) > 1 and _turn(side[-2], side[-1], q) <= 0:
                side.pop()
            side.append(q)
        sides += side[:-1]
    return sides


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def beside(piece, part):
    """Where on a part a line from the piece in it ends: the middle of the part or, if the piece covers that, the nearest place a
    little inside one of its corners that the piece leaves free; None if it covers all. Both are given by their corners on the screen."""
    around, start, centre = outline(piece), middle(piece), middle(part)
    covered = lambda q: all(_turn(a, b, q) >= 0 for a, b in zip(around, around[1:] + around[:1]))
    if not covered(centre):
        return centre
    free = [(v[0] + .1 * (centre[0] - v[0]), v[1] + .1 * (centre[1] - v[1])) for v in part]
    return min((q for q in free if not covered(q)), key=lambda q: math.dist(q, start), default=None)
