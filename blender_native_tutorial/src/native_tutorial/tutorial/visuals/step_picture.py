"""The small before/after picture on a step card, drawn from the lesson's own meshes.

Grey is what is there already, purple is what this step makes. Nothing is read from
or written to the learner's scene."""
import math

import numpy as np

from ..runtime import camera, turning

EYE = (.55, -.85, .62)          # the same 3/4 view as the library and navigation pictures
GREY = (.70, .73, .78)
CONTEXT = (.86, .88, .91)
PURPLE = (.62, .46, .93)
EDGE = (.27, .30, .35, 1.)
PURPLE_EDGE = (.44, .28, .80, 1.)
PAPER = (.945, .937, .973)       # the card's picture well
MIN_START = .24                 # a tiny starting shape is drawn at least this big next to its goal
MAX_EDGE_FACES = 6000
SMALL = .25                     # a part smaller than this share of the others is drawn alone when it is edited
SHARP = math.cos(math.radians(25))


def _mesh(frame):
    frame = frame.get('shown') or frame
    vertices = np.asarray(frame['vertices'], dtype=np.float64).reshape(-1, 3)
    faces = frame['faces']
    triangles = frame.get('triangles') or [
        (f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]
    return vertices, faces, np.asarray(triangles, dtype=np.int64).reshape(-1, 3)


def _normals(tri):
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def _edges(vertices, faces):
    """The lines a drawing would show: borders and sharp folds."""
    if len(faces) > MAX_EDGE_FACES:
        return np.zeros((0, 3))
    seen = {}
    for face in faces:
        p = vertices[list(face)]
        n = np.cross(p, np.roll(p, -1, axis=0)).sum(axis=0)
        n = n / max(np.linalg.norm(n), 1e-12)
        for a, b in zip(face, list(face[1:]) + [face[0]]):
            seen.setdefault((min(a, b), max(a, b)), []).append(n)
    keep = [e for e, ns in seen.items() if len(ns) != 2 or float(ns[0] @ ns[1]) < SHARP]
    return vertices[np.asarray(keep, dtype=np.int64)].reshape(-1, 3) if keep else np.zeros((0, 3))


def _plane_keys(vertices, triangles, unit):
    """One key per triangle for the plane it lies in, to tell old surface from new."""
    tri = vertices[triangles]
    n = _normals(tri)
    offset = np.einsum('ij,ij->i', n, tri[:, 0]) / unit
    return [tuple(np.round((*a, b), 2) + 0.) for a, b in zip(n, offset)]


def _cutters(steps):
    """Parts already used to cut another part: they are tools, not the model."""
    used = set()
    for step in steps:
        target = ((step.get('args') or {}).get('settings') or {}).get('object')
        if isinstance(target, dict) and target.get('part'):
            used.add(target['part'])
    return used


def scene(steps, first, last, allowed=None):
    """_scene(), without the other parts when this one would be a dot next to them."""
    out = _scene(steps, first, last, allowed)
    mine = np.concatenate([m[0] for m in (out['before'], out['after']) if m is not None])
    around = [m[0] for m in out['context']]
    if around and not out.get('pick') and np.ptp(mine, axis=0).max() < SMALL * float(np.ptp(np.concatenate(around + [mine]), axis=0).max()):
        out['context'] = []
    return out


def cut(steps, index):
    """The part alone once step `index` has cut it, what the cut made in purple: the piece itself hides it in the view."""
    before, after = (_mesh(steps[index]['frames'][k]) for k in (0, -1))
    unit = max(float(np.ptp(after[0], axis=0).max()), 1e-9)
    old = set(_plane_keys(before[0], before[2], unit))
    new = np.array([k not in old for k in _plane_keys(after[0], after[2], unit)], dtype=bool)
    return {'context': [], 'before': None, 'after': after, 'new': new, 'moved': False, 'arrows': [], 'eye': _eye(after, new)}


def _scene(steps, first, last, allowed):
    """What to draw for steps first..last: {'context', 'before', 'after', 'moved', 'arrows'}.

    `before`/`after` are (vertices, faces, triangles); `new` flags the triangles of
    `after` this step made. `moved` is true when the whole part changed size or place."""
    name = steps[last].get('object')
    drawn = camera.is_line(steps[last]['frames'][-1]) and next((s for s in steps[last:] if s.get('object') == name and (s['frames'][-1]['faces'] or 'shown' in s['frames'][-1])), None)
    if drawn:                       # an outline being drawn: the whole of it, pale, and on it the sides so far
        frame, whole = steps[last]['frames'][-1], _mesh(camera.turned_shape(steps, steps.index(drawn)) or drawn['frames'][-1])
        points, sides = np.asarray(frame['vertices'], dtype=float), frame.get('wire_edges') or []
        old = len(steps[last]['frames'][0].get('wire_edges') or []) if first == last else 0
        return {'context': [], 'before': None, 'after': whole, 'new': np.zeros(len(whole[2]), dtype=bool), 'moved': False, 'arrows': [], 'outline':
                [(points[np.asarray(e, dtype=np.int64)].reshape(-1, 3), c) for e, c in ((sides[:old], EDGE), (sides[old:], PURPLE_EDGE)) if len(e)]}
    after = _mesh(camera.turned_shape(steps, last) or steps[last]['frames'][-1])
    earlier = [s for s in steps[:first] if s.get('object') == name and s.get('frames')]
    before = _mesh(earlier[-1]['frames'][-1]) if earlier else None
    cutters = _cutters(steps[:last + 1])
    context = {}
    for step in steps[:first]:
        part = step.get('object')
        if part != name and part not in cutters and step.get('frames') and (allowed is None or step.get('id') in allowed):
            context[part] = _mesh(step['frames'][-1])
    out = {'context': list(context.values()), 'before': before, 'after': after, 'moved': False, 'arrows': []}
    if before is None:
        out['new'] = np.ones(len(after[2]), dtype=bool)
        return out
    pointed = ((steps[last].get('args') or {}).get('settings') or {}).get('object')
    tool = next((s for s in reversed(steps[:last]) if isinstance(pointed, dict) and s.get('object') == pointed.get('part') and s.get('frames')), None)
    if tool is not None:            # a Boolean: the part to pick is what the learner looks for
        out.update(context=[before], before=None, after=_mesh(tool['frames'][-1]), pick=True)
        out['new'] = np.ones(len(out['after'][2]), dtype=bool)
        return out
    same = before[0].shape == after[0].shape and np.allclose(before[0], after[0], atol=1e-6)
    adds = steps[last].get('operator') == 'object.modifier_add' and (steps[last].get('args') or {}).get('type') not in ('ARRAY', 'MIRROR')
    if same or adds:                # only a setting, or the part gets a modifier: the step is about the whole part
        out['new'] = np.ones(len(after[2]), dtype=bool)
        return out
    unit = max(float(np.ptp(after[0], axis=0).max()), 1e-9)
    old = set(_plane_keys(before[0], before[2], unit))
    new = np.array([k not in old for k in _plane_keys(after[0], after[2], unit)], dtype=bool)
    lo0, hi0, lo1, hi1 = before[0].min(0), before[0].max(0), after[0].min(0), after[0].max(0)
    operator = steps[last].get('operator')
    if operator == 'object.transform':
        out['moved'] = True
        size = float(np.ptp(before[0], axis=0).max())
        if size < MIN_START * unit and not np.allclose(hi0 - lo0, hi1 - lo1, rtol=.01, atol=1e-6):
            middle = (lo0 + hi0) / 2            # drawn larger than life, so the start can be seen
            before = (middle + (before[0] - middle) * MIN_START * unit / max(size, 1e-9), *before[1:])
            out['before'] = before
            lo0, hi0 = before[0].min(0), before[0].max(0)
        out['new'] = np.ones(len(after[2]), dtype=bool)
        turn = (steps[last].get('args') or {}).get('transform') == 'rotate' and turning.motion(before[0], after[0])
        if turn:
            out['context'] = []             # the part alone, large enough to see which way it turns
            out['arrows'] = [_turn_arrow(before[0], *turn[:2])]
        else:
            out['arrows'] = _arrows(lo0, hi0, lo1, hi1, unit)
    else:
        if len(after[0]) == 2 * len(before[0]) or not new.any():
            # copies: everything that is not where the part was before
            c = after[0][after[2]].mean(axis=1)
            new = ((c < lo0 - 1e-3 * unit) | (c > hi0 + 1e-3 * unit)).any(axis=1)
        if not new.any():               # drawn flat on a face that was there (a smaller circle on it): what is selected after it
            frame = steps[last]['frames'][-1]
            chosen = [set(frame['faces'][f]) for f in frame.get('selected_faces') or [] if f < len(frame['faces'])]
            if 'shown' not in frame:
                new = np.array([any(set(map(int, t)) <= f for f in chosen) for t in after[2]], dtype=bool)
        out['new'] = new
        out['eye'] = _eye(after, new)
    return out


def _eye(mesh, new):
    """The usual 3/4 view, from the back or a side when what is new faces away."""
    normals = _normals(mesh[0][mesh[2][new]])
    if not len(normals):
        return EYE
    x, y, z = EYE
    views = [EYE, (-x, y, z), (x, -y, z), (-x, -y, z), (x, y, -z), (x, -y, -z)]
    seen = [float((normals @ np.asarray(v) > .1).mean()) for v in views]
    return EYE if seen[0] > .2 else views[int(np.argmax(seen))]


def _arrows(lo0, hi0, lo1, hi1, unit):
    """Where the part grows to (one arrow per clearly growing direction) or moves to."""
    c0, c1 = (lo0 + hi0) / 2, (lo1 + hi1) / 2
    if np.linalg.norm(c1 - c0) > .02 * unit and np.allclose(hi0 - lo0, hi1 - lo1, rtol=.01, atol=1e-6):
        return [(c0, c1)]
    arrows = []
    for axis, side in ((0, 1), (1, -1), (2, 1)):       # the sides that face the viewer
        grow = (hi1[axis] - lo1[axis]) - (hi0[axis] - lo0[axis])
        if grow < .3 * unit:
            continue
        start, end = c0.copy(), c1.copy()
        start[axis] = hi0[axis] if side > 0 else lo0[axis]
        end[axis] = hi1[axis] if side > 0 else lo1[axis]
        arrows.append((start + (end - start) * .08, start + (end - start) * .85))
    return arrows


def _turn_arrow(points, axis, angle):
    """A curved arrow the way the part turns, over its top (around its front when it turns like a wheel lying flat)."""
    middle = (points.min(0) + points.max(0)) / 2
    out = points - middle
    radius = 1.2 * float(np.linalg.norm(out - np.outer(out @ axis, axis), axis=1).max())
    towards = np.asarray(EYE if abs(axis[2]) > .7 else (0, 0, 1), dtype=float)
    towards = towards - axis * (towards @ axis)
    top = middle + towards / np.linalg.norm(towards) * radius
    sweep = min(max(angle, math.radians(70)), math.radians(130))        # which way matters here, not how far
    return tuple(turning.rotated(top[None], axis, a, middle)[0] for a in np.linspace(-sweep / 2, sweep / 2, 17))


def view(points, aspect, eye=EYE):
    """(4x4 matrix as rows, project) framing all points in a picture of this aspect."""
    eye = np.asarray(eye) / np.linalg.norm(eye)
    right = np.cross((0, 0, 1), eye)
    right /= np.linalg.norm(right)
    up = np.cross(eye, right)
    uv = np.stack([points @ right, points @ up], axis=1)
    lo, hi = uv.min(0), uv.max(0)
    middle, size = (lo + hi) / 2, np.maximum(hi - lo, 1e-9)
    depth = points @ eye
    d0, d1 = float(depth.min()), float(depth.max())
    half = max(size[1] / 2, size[0] / 2 / aspect) * 1.14
    sx, sy, sz = 1 / (half * aspect), 1 / half, -1 / max(d1 - d0, 1e-9) * .98 * 2
    rows = [[*(right * sx), -middle[0] * sx], [*(up * sy), -middle[1] * sy],
            [*(eye * sz), -(d0 + d1) / 2 * sz], [0, 0, 0, 1]]

    def project(p):              # 0..1 in the picture
        p = np.asarray(p, dtype=float)
        return (((p @ right - middle[0]) * sx + 1) / 2, ((p @ up - middle[1]) * sy + 1) / 2)
    return rows, project


def shades(tri, colour, alpha=1., eye=EYE):
    """Per-corner RGBA with simple light, so a shape reads as solid."""
    eye = np.asarray(eye) / np.linalg.norm(eye)
    light = eye + np.array((-.35, .2, .65))
    light /= np.linalg.norm(light)
    n = _normals(tri)
    n = np.where((n @ eye)[:, None] < 0, -n, n)
    k = np.clip(.62 + .46 * (n @ light), 0, 1.06)[:, None]
    rgb = np.clip(k * np.asarray(colour), 0, 1)
    rgba = np.concatenate([rgb, np.full((len(rgb), 1), alpha)], axis=1)
    return np.repeat(rgba, 3, axis=0).astype(np.float32)


def render(steps, first, last, width, height, allowed=None, cut_by=None):
    """(GPUOffScreen, arrows as points in 0..1 picture coordinates). Needs a draw context.
    cut_by: a step that cuts; then the picture is the part it leaves."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    from mathutils import Matrix
    data = scene(steps, first, last, allowed) if cut_by is None else cut(steps, cut_by)
    eye = data.get('eye', EYE)
    shown = [data['after']] + ([data['before']] if data['moved'] else []) + data['context']
    rows, project = view(np.concatenate([m[0] for m in shown] + [np.asarray(a) for a in data['arrows'] if len(a) > 2]), width / height, eye)
    off = gpu.types.GPUOffScreen(width, height)
    fill = gpu.shader.from_builtin('SMOOTH_COLOR')
    line = gpu.shader.from_builtin('UNIFORM_COLOR')

    def faces(mesh, colour, alpha=1., only=None):
        tri = mesh[0][mesh[2] if only is None else mesh[2][only]]
        if len(tri):
            fill.bind()
            batch_for_shader(fill, 'TRIS', {'pos': tri.reshape(-1, 3).astype(np.float32),
                                            'color': shades(tri, colour, alpha, eye)}).draw(fill)

    def edges(mesh, colour):
        points = _edges(mesh[0], mesh[1])
        if len(points):
            line.bind()
            line.uniform_float('color', colour)
            batch_for_shader(line, 'LINES', {'pos': points.astype(np.float32)}).draw(line)

    with off.bind():
        gpu.state.active_framebuffer_get().clear(color=(*PAPER, 1.), depth=1.)
        gpu.state.depth_test_set('LESS_EQUAL')
        gpu.state.depth_mask_set(True)
        gpu.state.line_width_set(2.)
        with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
            gpu.matrix.load_matrix(Matrix.Identity(4))
            gpu.matrix.load_projection_matrix(Matrix(rows))
            for mesh in data['context']:
                faces(mesh, CONTEXT)
                edges(mesh, (*EDGE[:3], .45))
            gpu.state.active_framebuffer_get().clear(depth=1.)     # the part shows even inside another one
            if data['moved']:
                faces(data['before'], GREY)
                edges(data['before'], EDGE)
                gpu.state.blend_set('ALPHA')
                gpu.state.depth_mask_set(False)      # see-through goal: the part stays visible inside it
                gpu.state.depth_test_set('NONE')
                faces(data['after'], PURPLE, .26)
                edges(data['after'], PURPLE_EDGE)
            elif 'outline' in data:
                faces(data['after'], CONTEXT)
                gpu.state.depth_test_set('NONE')
                gpu.state.line_width_set(5.)
                line.bind()
                for points, colour in data['outline']:
                    line.uniform_float('color', colour)
                    batch_for_shader(line, 'LINES', {'pos': points.astype(np.float32)}).draw(line)
            else:
                faces(data['after'], GREY, only=~data['new'])
                faces(data['after'], PURPLE, only=data['new'])
                edges(data['after'], EDGE)
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(False)
        gpu.state.line_width_set(1.)
    return off, [tuple(project(p) for p in arrow) for arrow in data['arrows']]


FAINT = (.47, .51, .60)
_WHOLE = {}


def finished(steps):
    """{part: its finished mesh} without the parts that only cut others."""
    cutters = _cutters(steps)
    last = {s.get('object'): s['frames'][-1] for s in steps if s.get('frames') and s.get('object') not in cutters}
    return {name: _mesh(frame) for name, frame in last.items()}


def _whole(steps):
    """The finished parts, kept for the lesson shown last."""
    if id(steps) not in _WHOLE:
        _WHOLE.clear()
        _WHOLE[id(steps)] = finished(steps)
    return _WHOLE[id(steps)]


def place(steps, first, last, chapter):
    """(faint meshes, purple meshes, points to frame): where in the finished model something is.
    A chapter shows the whole model; a part is shown close, with what is around it."""
    whole = _whole(steps)
    names = {s.get('object') for s in steps[first:last + 1]}
    purple = [whole[n] for n in names if n in whole] if chapter else []
    if not purple:                      # one part as it is after these steps; also one that only cuts
        made = {s.get('object'): s['frames'][-1] for s in steps[first:last + 1] if s.get('frames')}
        purple = [_mesh(f) for f in made.values()]
    faint = [m for n, m in whole.items() if n not in names]
    if chapter:
        return faint, purple, np.concatenate([m[0] for m in list(whole.values()) + purple])
    points = np.concatenate([m[0] for m in purple])
    middle, size = (points.min(0) + points.max(0)) / 2, np.ptp(points, axis=0)
    around = np.maximum(size * .62, size.max() * .42)
    return faint, purple, np.array([middle + around * np.array((i, j, k)) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)])


def render_place(steps, first, last, width, height, chapter):
    """GPUOffScreen of place(): the model see-through grey, the part on top in purple, no background."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    from mathutils import Matrix
    faint, purple, points = place(steps, first, last, chapter)
    rows, _ = view(points, width / height)
    everything = np.concatenate([m[0] for m in faint + purple])
    eye = np.asarray(EYE) / np.linalg.norm(EYE)
    d0, d1 = float((everything @ eye).min()), float((everything @ eye).max())
    rows[2] = [*(eye * -1.96 / max(d1 - d0, 1e-9)), .98 * (d0 + d1) / max(d1 - d0, 1e-9)]     # nothing is cut off in depth
    off = gpu.types.GPUOffScreen(width, height)
    fill, line = gpu.shader.from_builtin('SMOOTH_COLOR'), gpu.shader.from_builtin('UNIFORM_COLOR')
    with off.bind():
        gpu.state.active_framebuffer_get().clear(color=(1., 1., 1., 0.), depth=1.)
        gpu.state.depth_mask_set(True)
        gpu.state.depth_test_set('LESS_EQUAL')
        with gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
            gpu.matrix.load_matrix(Matrix.Identity(4))
            gpu.matrix.load_projection_matrix(Matrix(rows))
            for meshes, colour, alpha in ((faint, FAINT, .42), (purple, PURPLE, 1.)):
                gpu.state.active_framebuffer_get().clear(depth=1.)
                tris = [m[0][m[2]] for m in meshes if len(m[2])]
                if not tris:
                    continue
                tri = np.concatenate(tris)
                fill.bind()
                batch_for_shader(fill, 'TRIS', {'pos': tri.reshape(-1, 3).astype(np.float32),
                                                'color': shades(tri, colour, alpha)}).draw(fill)
            gpu.state.line_width_set(1.5)
            for mesh in purple:
                edges = _edges(mesh[0], mesh[1])
                if len(edges):
                    line.bind()
                    line.uniform_float('color', PURPLE_EDGE)
                    batch_for_shader(line, 'LINES', {'pos': edges.astype(np.float32)}).draw(line)
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(False)
        gpu.state.line_width_set(1.)
    return off
