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


# Selection guide (2026-12-06): which edges/faces this turn's tool needs, and
# how many of them the learner has selected. Read-only, pure.
SELECT_KIND = {'mesh.bevel': 'edges', 'mesh.inset': 'faces', 'mesh.extrude_region_move': 'faces'}


def selection_target(step):
    """{'kind', 'mids', 'lines'} for a step whose tool needs a partial selection
    of edges or faces (from the teacher's first frame), else None."""
    kind = SELECT_KIND.get(step.get('operator'))
    frames = step.get('frames') or []
    if not kind or not frames:
        return None
    f = frames[0]
    vs = f['vertices']
    mid = lambda ids: tuple(sum(vs[i][k] for i in ids) / len(ids) for k in range(3))
    if kind == 'edges':
        chosen = [list(e) for e in f.get('selected_edges') or []]
        total = len({tuple(sorted(e)) for poly in f['faces'] for e in zip(poly, poly[1:] + poly[:1])})
        lines = [(tuple(vs[a]), tuple(vs[b])) for a, b in chosen]
        items = [[(tuple(vs[a]), tuple(vs[b]))] for a, b in chosen]
        polys = [[] for _ in chosen]
    else:
        ids = f.get('selected_faces') or []
        chosen = [f['faces'][i] for i in ids]
        total = len(f['faces'])
        count = {}
        for poly in chosen:
            for a, b in zip(poly, poly[1:] + poly[:1]):
                e = tuple(sorted((a, b)))
                count[e] = count.get(e, 0) + 1
        lines = [(tuple(vs[a]), tuple(vs[b])) for (a, b), n in count.items() if n == 1]
        items = [[(tuple(vs[a]), tuple(vs[b])) for a, b in zip(poly, poly[1:] + poly[:1])] for poly in chosen]
        polys = [[tuple(vs[i]) for i in poly] for poly in chosen]
    if not chosen or len(chosen) >= total:
        return None         # nothing or everything selected: no guide needed
    return {'kind': kind, 'mids': [mid(c) for c in chosen], 'lines': lines, 'items': items, 'polys': polys,
            'bounds': [[min(v[k] for v in vs) for k in range(3)], [max(v[k] for v in vs) for k in range(3)]]}


def fit(points, lo, hi, tlo, thi):
    """Map points from the learner's box (lo, hi) onto the teacher's (tlo, thi)."""
    span = max(h - l for h, l in zip(hi, lo)) or 1.
    tspan = max(h - l for h, l in zip(thi, tlo)) or 1.
    k = tspan / span
    c = [(h + l) / 2 for h, l in zip(hi, lo)]
    tc = [(h + l) / 2 for h, l in zip(thi, tlo)]
    return [tuple((p[i] - c[i]) * k + tc[i] for i in range(3)) for p in points], tspan


def selection_matches(target_mids, learner_mids, tol):
    """Per target item: has the learner selected it? (one at a time, 2026-12-08)"""
    near = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) <= tol * tol
    return [any(near(t, m) for m in learner_mids) for t in target_mids]


def next_pick(matches):
    """Index of the next item to click, or None when all are selected."""
    return next((i for i, ok in enumerate(matches) if not ok), None)


def pick_text(matches, kind, extra=0):
    """Card line for selecting one item at a time."""
    n = len(matches); m = sum(matches); noun = kind[:-1]
    if extra and m == n:
        return f'Deselect {extra} other {kind if extra != 1 else noun}  (click it with Shift)'
    if m == n:
        return f'✓ {n} {noun if n == 1 else kind} selected'
    if m == 0:
        return f'Click the flashing {noun}' + (f'  ·  1/{n}' if n > 1 else '')
    return f'Shift-click the next flashing {noun}  ·  {m + 1}/{n}'


def selection_progress(target_mids, learner_mids, tol):
    """(matched, total, extra): target items with a selected learner item
    within tol, and selected learner items that match no target."""
    near = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) <= tol * tol
    matched = sum(any(near(t, m) for m in learner_mids) for t in target_mids)
    extra = sum(not any(near(t, m) for t in target_mids) for m in learner_mids)
    return matched, len(target_mids), extra


def selection_text(progress, kind, shortcut=''):
    """One line for the turn card: what to select and how far the learner is."""
    m, n, extra = progress
    noun = kind if n != 1 else kind[:-1]
    if m == n and not extra:
        return f'✓ {n} {noun} selected' + (f'  ·  now {shortcut}' if shortcut else '')
    if m == n:
        return f'Deselect {extra} other {kind if extra != 1 else kind[:-1]}'
    return f'Select the {n} yellow {noun}:  {m}/{n}'


SELECT_KEYS = {'edges': ('2', 'EDGE', 'Edge'), 'faces': ('3', 'FACE', 'Face')}


def checklist(steps, learner, target_kind=None, guided=True):
    """The learner's UI actions for this turn, in order, each with a check mark
    (user decision 2026-12-06: callouts next to the controls replace the
    automatic follow-along). learner: {'mode', 'select_mode', 'sel', 'ok'}.
    Returns [{'key', 'text', 'anchor', 'done'}]; anchor names the control the
    callout points at ('mode', 'selectmode', 'tool:<operator>', 'model').
    guided=False: the yellow guide is not shown yet, so the select item names
    no colour and no count (help fades with turn size, adapt.help_shown)."""
    items = []
    if any(st.get('mode', 'EDIT_MESH') == 'EDIT_MESH' for st in steps):
        items.append({'key': 'mode', 'text': 'Mode menu  ▸  Edit Mode', 'anchor': 'mode',
                      'done': learner.get('mode') == 'EDIT'})
    if target_kind in SELECT_KEYS:
        key, mode, label = SELECT_KEYS[target_kind]
        items.append({'key': 'selectmode', 'text': f'{label} select  ·  at the top', 'anchor': 'selectmode',
                      'done': learner.get('mode') == 'EDIT' and learner.get('select_mode') == mode})
        sel = learner.get('sel')
        m, n, extra = sel if sel else (0, 0, 0)
        text = (f'Select the yellow {target_kind}' + (f'  {m}/{n}' if n else '')) if guided else f'Select the {target_kind}'
        items.append({'key': 'select', 'text': text,
                      'anchor': 'model', 'done': bool(sel) and n > 0 and m == n and not extra})
    seen = set()
    for st in steps:
        name = st.get('tool') or st.get('title') or 'Tool'
        if name in seen:
            continue
        seen.add(name)
        # No shortcut keys on the callouts (user feedback 2026-12-10).
        items.append({'key': 'op:' + name, 'text': name + '  ·  in the toolbar',
                      'anchor': 'tool:' + str(st.get('operator', '')), 'done': bool(learner.get('ok'))})
    if learner.get('ok'):
        for it in items:
            it['done'] = True       # the result is there: every action counts as done
    return items


def current_item(items):
    """Index of the first action not yet done, else None."""
    return next((i for i, it in enumerate(items) if not it['done']), None)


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
    return 'start_delete'       # extra copies of the base: keep one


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
