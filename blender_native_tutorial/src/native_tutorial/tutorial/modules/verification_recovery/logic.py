"""Pure geometry checks, verdicts, and recovery feedback."""
import math

NEAR = .004

LOCAL_SHARE = .7

MEAN_MAX = .03

P90_MAX = .08

SIZE_RANGE = 1.5

def judge(appeared, vanished, global_d, span):
    """appeared: (d_learner, d_before) at samples of surfaces this turn creates.
    vanished: (d_learner, d_after) at samples of surfaces it removes.
    global_d: learner<->target distances both ways. All in teacher units."""
    tiny = NEAR * span
    votes = [dl <= .5 * db + .5 * tiny for dl, db in appeared if db > tiny]
    votes += [dl >= .5 * da for dl, da in vanished if da > tiny]
    local = sum(votes) / len(votes) if votes else 1.
    g = sorted(global_d)
    mean = sum(g) / len(g) if g else 0.
    p90 = g[int(.9 * (len(g) - 1))] if g else 0.
    result = {'local': local, 'mean': mean / span if span else 0., 'deviation': 0.}
    if votes and local < LOCAL_SHARE:
        return dict(result, ok=False, reason='missing')
    if mean > MEAN_MAX * span or p90 > P90_MAX * span:
        return dict(result, ok=False, reason='shape')
    result['deviation'] = max((dl for dl, db in appeared if db > tiny), default=0.)
    return dict(result, ok=True, reason='match')

SURFACE_WEIGHTS = ((1/3, 1/3, 1/3),
                   (.8, .1, .1), (.1, .8, .1), (.1, .1, .8),
                   (.45, .45, .1), (.1, .45, .45), (.45, .1, .45))

def surface_samples(vertices, triangles, limit):
    """About `limit` points spread over the triangles' surface (tuples)."""
    per = len(SURFACE_WEIGHTS)
    pts = []
    for a, b, c in triangles[::max(1, len(triangles) * per // max(1, limit))]:
        va, vb, vc = vertices[a], vertices[b], vertices[c]
        pts += [tuple(wa * va[i] + wb * vb[i] + wc * vc[i] for i in range(3))
                for wa, wb, wc in SURFACE_WEIGHTS]
    return pts

WIRE_POINTS = 12      # samples along each wire edge

def wire_samples(vertices, faces, edges=(), per_edge=WIRE_POINTS):
    """Points of the parts of a mesh that have no surface: vertices no face or
    given edge uses, and points along edges no face uses (an outline being
    drawn vertex by vertex). `edges` may list every edge; those of faces are
    left out. Pure; tuples."""
    used = {i for f in faces for i in f}
    keys = {tuple(sorted((f[k], f[(k + 1) % len(f)]))) for f in faces for k in range(len(f))}
    wire = [(a, b) for a, b in edges if tuple(sorted((a, b))) not in keys]
    pts = []
    for a, b in wire:
        va, vb = vertices[a], vertices[b]
        pts += [tuple(va[i] + (vb[i] - va[i]) * t / per_edge for i in range(3)) for t in range(per_edge + 1)]
    on_edge = {i for e in wire for i in e}
    pts += [tuple(vertices[i]) for i in range(len(vertices)) if i not in used and i not in on_edge]
    return pts

def is_wire(frame):
    """A teacher frame with a wire part (loose vertices or edges): the surface
    check alone cannot judge it."""
    used = {i for f in frame.get('faces') or () for i in f}
    return bool(frame.get('wire_edges')) or any(i not in used for i in range(len(frame.get('vertices') or ())))

def _proportions(dims):
    top = max(dims) or 1.
    return [d / top for d in dims]

def still_before(learner_dims, before_dims, after_dims, margin=.1):
    """True when the learner's bounding-box proportions are still clearly the
    turn's starting shape's, not its result's (e.g. an untouched plane before
    "S X 2"). Fitting to the teacher's size alone hides a missed axis scale
    and would report "smaller" instead of "not there yet"."""
    l, b, a = (_proportions(d) for d in (learner_dims, before_dims, after_dims))
    if sum(abs(x - y) for x, y in zip(b, a)) < margin:
        return False        # the turn does not change proportions
    to_b = sum(abs(x - y) for x, y in zip(l, b))
    to_a = sum(abs(x - y) for x, y in zip(l, a))
    return to_b + margin / 2 < to_a

def fill_target(changed, same, share=.6):
    """Fill the blue target only when it is a part of the shape; when the turn
    builds most of it, the outline alone keeps the see-through teacher visible."""
    total = changed + same
    return bool(total) and changed / total <= share

def size_verdict(learner_span, teacher_span, real_span=None):
    """'ok' when the learner's model is roughly the teacher's size, either as
    shown (Blender units) or real (metres); else 'bigger' / 'smaller'."""
    refs = [r for r in (teacher_span, real_span) if r]
    if not learner_span or not refs:
        return 'ok'
    ratios = [learner_span / r for r in refs]
    if any(1 / SIZE_RANGE <= q <= SIZE_RANGE for q in ratios):
        return 'ok'
    nearest = min(ratios, key=lambda q: abs(math.log(q)))
    return 'bigger' if nearest > 1 else 'smaller'

def state(result, size):
    """What the card says first: a missing design move before a size remark,
    so an untouched model reads "not there yet", not "much smaller"."""
    if result.get('reason') == 'missing' or size == 'ok':
        return result.get('reason', 'shape')
    return size

def start_state(base_kind, meshes, mode='OBJECT', fresh=None):
    """The start turn: the learner begins from the teacher's base object.
    meshes: (x, y, z) dimensions of the learner's mesh objects, active first.
    Returns 'match', or the one next thing to do: 'start_mode' (leave Edit
    Mode), 'start_delete' (remove the other shape), 'start_add' (add the base)."""
    def flat(d):
        return max(d) > 0 and min(d) <= .02 * max(d)
    def cube(d):
        return max(d) > 0 and min(d) >= .8 * max(d)
    if base_kind == 'empty':
        # A recorded lesson builds every part itself: begin from an empty scene.
        if not meshes:
            return 'match'
        return 'start_mode' if mode != 'OBJECT' else 'start_clear'
    want = flat if base_kind == 'plane' else cube
    # fresh[i]: mesh i was added after the tutorial opened. A cube lesson
    # starts from Blender's own default cube when it is there (user feedback
    # 2026-12-10: "there is a cube already, so we modify that cube"); any other
    # shape already there is deleted first.
    fresh = list(fresh) if fresh is not None else [True] * len(meshes)
    if meshes and want(meshes[0]) and len(meshes) == 1 and (fresh[0] or base_kind == 'cube'):
        return 'match'
    if mode != 'OBJECT' and meshes:
        return 'start_mode'
    if any(not f for f in fresh):
        return 'start_delete'
    if any(not want(d) for d in meshes):
        return 'start_mode' if mode != 'OBJECT' else 'start_delete'
    if not meshes:
        return 'start_add'
    return 'start_delete'

def has_cut(points, axis, need=4, margin=.05):
    """A loop cut changes topology only, so the surface check cannot see it:
    the learner's mesh must have at least `need` vertices strictly inside its
    extent along the cut ring's axis (0, 1, 2)."""
    vals=[p[axis] for p in points]
    if not vals:return False
    lo,hi=min(vals),max(vals);m=(hi-lo)*margin
    return hi-lo>1e-9 and sum(1 for v in vals if lo+m<v<hi-m)>=need

def score(result):
    """Match percentage, as in Sketch-Sketch Revolution's stroke score."""
    return max(0, min(100, round(100 * (1 - result.get('mean', 0.) / MEAN_MAX))))

def _fmt(x, mm):
    return f'{abs(float(x)) * mm:.3g} mm' if mm else f'{abs(float(x)):.3g}'

def teacher_value(step, mm=None):
    """The teacher's choice in this step, in a few words."""
    op, a = step.get('operator', ''), step.get('args', {})
    if op == 'mesh.extrude_region_move':
        return 'Extrude ' + _fmt(a['distance'], mm)
    if op == 'mesh.inset':
        return 'Inset ' + _fmt(a['thickness'], mm)
    if op == 'mesh.bevel':
        return 'Bevel ' + _fmt(a['offset'], mm)
    if op == 'mesh.primitive_cylinder_add':
        return 'Cylinder radius ' + _fmt(a['radius'], mm)
    if op == 'mesh.primitive_cone_add':
        return 'Cone radius ' + _fmt(a['radius1'], mm)
    if op == 'mesh.intersect_boolean':
        return 'Boolean ' + str(a.get('operation', 'DIFFERENCE')).title()
    if op == 'mesh.loopcut_slide':
        return 'Loop Cut, factor ' + format(float(a['factor']), '.2f')
    if op == 'mesh.duplicate_move':
        return 'Shift+D copies'
    if op == 'transform.resize' and a.get('value'):
        return 'Scale ' + '  '.join(f'{k} ×{float(v):g}' for k, v in zip('XYZ', a['value']) if abs(float(v) - 1) > 1e-6)
    if op == 'transform.translate' and a.get('value'):
        return 'Move ' + '  '.join(f'{k} {_fmt(float(v), mm)}' for k, v in zip('XYZ', a['value']) if abs(float(v)) > 1e-6)
    return str(step.get('tool') or step.get('title') or 'this step')

def differs_feedback(step, mm=None):
    """Shown directly on the turn card while the shape is not yet the teacher's: what the teacher
    chose and why, so the learner can compare (no verdict on their own value)."""
    lines = [f"The teacher used {teacher_value(step, mm)}."]
    if step.get('tool_why'):
        lines.append("Teacher's reason: " + str(step['tool_why']))
    return lines

def feedback(result, step, mm=None):
    """Details behind "Why?": how close to the teacher, the teacher's value
    and reason. Shown only when the learner asks."""
    lines = []
    if result.get('ok'):
        dev = result.get('deviation', 0.)
        value = teacher_value(step, mm)
        if mm and dev * mm < .1:
            lines.append(f"Same as the teacher's result ({value}).")
        elif mm:
            lines.append(f"Within about {dev * mm:.2g} mm of the teacher's result ({value}).")
        else:
            lines.append(f"Close to the teacher's result ({value}).")
        if step.get('tool_why'):
            lines.append("Teacher's reason: " + str(step['tool_why']))
    return lines
