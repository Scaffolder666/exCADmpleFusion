"""Did the learner make this turn's design move? Pure logic, no Blender.

The learner is trying the design, not copying numbers. Their mesh is first
brought to the teacher's size (so units and exact dimensions do not matter),
then two questions decide:
  1. local: are the surfaces this turn creates there (and the ones it removes
     gone)? Each sample votes "closer to the result than to the start".
  2. global: are the overall proportions roughly the teacher's?
Differences from the teacher's values are returned as feedback, never as a
reason to stop the learner.
"""
import math

NEAR = .004          # fraction of the part size: below this a surface did not change
LOCAL_SHARE = .7     # share of samples that must show the design move
MEAN_MAX = .03       # mean surface distance, fraction of size
P90_MAX = .08        # 90th percentile surface distance, fraction of size
SIZE_RANGE = 1.5     # "about the same size": within 1/1.5 .. 1.5 x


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


# Barycentric weights spread over a triangle: centre, near each corner and
# near each edge. Centroids alone miss growth of low-poly faces: both
# centroids of a stretched rectangle stay inside the original rectangle.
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


def start_state(base_kind, meshes, mode='OBJECT'):
    """The start turn: the learner begins from the teacher's base object.
    meshes: (x, y, z) dimensions of the learner's mesh objects, active first.
    Returns 'match', or the one next thing to do: 'start_mode' (leave Edit
    Mode), 'start_delete' (remove the other shape), 'start_add' (add the base)."""
    def flat(d):
        return max(d) > 0 and min(d) <= .02 * max(d)
    def cube(d):
        return max(d) > 0 and min(d) >= .8 * max(d)
    want = flat if base_kind == 'plane' else cube
    if meshes and want(meshes[0]) and len(meshes) == 1:
        return 'match'
    if any(not want(d) for d in meshes):
        return 'start_mode' if mode != 'OBJECT' else 'start_delete'
    if not meshes:
        return 'start_add'
    return 'start_delete'       # extra copies of the base: keep one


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
    if op == 'mesh.duplicate_move':
        return 'Shift+D copies'
    return str(step.get('tool') or step.get('title') or 'this step')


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
