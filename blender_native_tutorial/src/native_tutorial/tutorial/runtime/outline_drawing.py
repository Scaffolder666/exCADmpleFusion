"""An outline drawn from corner to corner as one step (user decision 2026-12-31): G to the first corner, then E and a click
for each next one. Which corners the learner has reached, what the hand says and shows next, and the teacher's picture in
between. Points are in the lesson's own coordinates. Pure; no Blender API."""
import math

OPERATOR = 'mesh.draw_outline'
CLOSE = .08             # a corner is right this near to its place, as a share of the outline's size


def corners(step):
    return step['args']['points']


def near(points):
    """For each corner how far from it still counts; never so far that two corners could be mixed up."""
    size = max(max(p[i] for p in points) - min(p[i] for p in points) for i in range(3))
    return [min(CLOSE * size, .45 * min(d for q in points if (d := math.dist(p, q)) > 1e-6)) for p in points]


def reached(points, verts, edges):
    """The learner's own points at the corners in order, one for each until the first that is missing or has no line to it."""
    joined = {frozenset(e) for e in edges}
    close = lambda p, reach: sorted((i for i in range(len(verts)) if math.dist(verts[i], p) <= reach), key=lambda i: math.dist(verts[i], p))
    reach, best = near(points), []
    for first in close(points[0], reach[0]):          # the end of an arc has other points close by: the one the line goes on from
        found = [first]
        for p, r in zip(points[1:], reach[1:]):
            free = next((i for i in close(p, r) if i not in found and frozenset((i, found[-1])) in joined), None)
            if free is None:
                break
            found.append(free)
        best = max(best, found, key=len)
    return best


def done(kind, step, state):
    """Has the learner done this part of it? state: {'verts', 'edges', 'faces': how many, 'picked': indices}, or None while a tool is at work."""
    if not state or not state['verts']:
        return False
    points = corners(step)
    found = reached(points, state['verts'], state['edges'])
    whole = len(found) == len(points)
    return {'merge': len(state['verts']) == 1 or bool(found) and not state['faces'], 'first': bool(found), 'line': whole,
            'all': whole and (len(state['picked']) == len(state['verts']) or bool(state['faces'])), 'fill': whole and bool(state['faces'])}[kind]


def astray(step, state):
    """A side was drawn, but not to the next corner: the number of the corner it should go to, or None."""
    points = corners(step)
    found = reached(points, state['verts'], state['edges'])
    if not found or len(found) == len(points) or len(state['picked']) != 1 or state['picked'][0] == found[-1]:
        return None
    return len(found) + 1 if any(frozenset(e) == frozenset((state['picked'][0], found[-1])) for e in state['edges']) else None


def frame(step, key, t):
    """The teacher's picture at t (0..1) of one of its actions: a line that grows from corner to corner."""
    frames, a = step['frames'], step['args']
    first = 2 if a['start'] else 0                  # the frame in which the first corner is there
    if key == 'merge':
        return frames[1 if t > .6 else 0]
    if key == 'first':
        return _between(frames[1], frames[2], t)
    if key == 'line':
        n = len(a['points']) - 1
        i = min(n - 1, int(t * n))
        return _between(frames[first + i], frames[first + i + 1], min(1., (t * n - i) * 1.25))
    whole = frames[first + len(a['points']) - 1]
    return frames[-1] if key == 'fill' and t > .6 else dict(whole, selected_edges=whole.get('wire_edges') or [])


def _between(old, new, t):
    """The last point of `new` on its way there."""
    if t >= 1:
        return new
    here, there = (old['vertices'][-1] if len(new['vertices']) == len(old['vertices']) else old.get('target') or old['vertices'][-1]), new['target']
    if len(new['vertices']) > len(old['vertices']):
        moving = next((i for i, v in enumerate(new['vertices']) if math.dist(v, there) < 1e-3), len(new['vertices']) - 1)
        other = next((b if a == moving else a for a, b in new.get('wire_edges') or () if moving in (a, b)), None)
        here = new['vertices'][other] if other is not None else here
    else:
        moving = len(new['vertices']) - 1
    at = [a + (b - a) * t for a, b in zip(here, there)]
    return dict(new, vertices=[at if i == moving else v for i, v in enumerate(new['vertices'])], target=at)


def says(key, corner, pressed):
    """What the hand says: one thing at a time. corner: the number to go to; pressed: the key is down already."""
    return f'Click on {corner}' if pressed else f"Press {'G' if key == 'first' else 'E'}"


def hint(corner):
    return {'key': 'undo', 'title': 'That is another place', 'text': f'Press Ctrl+Z. Then press E and click on {corner}.'}
