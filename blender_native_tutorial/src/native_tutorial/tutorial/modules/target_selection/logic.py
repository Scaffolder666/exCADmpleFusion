"""Pure selection target, progress, and checklist logic."""
SELECT_KIND = {'mesh.bevel': 'edges', 'mesh.inset': 'faces', 'mesh.extrude_region_move': 'faces'}

def _kind(step, frame):
    """What the learner clicks. Whole faces when the step was made in Face select and the selected edges are just
    the edges of the selected faces: a click on the face takes all of them (user goal 2026-12-26)."""
    kind = SELECT_KIND.get(step.get('operator'))
    if step.get('operator') == 'transform.resize' and step.get('select') == 'keep':
        kind = 'edges'
    ids, select = frame.get('selected_faces') or [], step.get('select')
    if kind != 'edges' or not ids or not (select == 'keep' or isinstance(select, dict) and select.get('mode') == 'FACE'):
        return kind if step.get('operator') in SELECT_KIND else None
    around = {tuple(sorted(e)) for i in ids for e in zip(frame['faces'][i], frame['faces'][i][1:] + frame['faces'][i][:1])}
    if around == {tuple(sorted(e)) for e in frame.get('selected_edges') or []}:
        return 'faces'
    return kind if step.get('operator') in SELECT_KIND else None

def selection_target(step):
    """{'kind', 'mids', 'lines'} for a step whose tool needs a partial selection
    of edges or faces (from the teacher's first frame), else None."""
    frames = step.get('frames') or []
    kind = _kind(step, frames[0]) if frames else None
    if not kind:
        return None
    f = frames[0]
    vs = f['vertices']
    mid = lambda ids: tuple(sum(vs[i][k] for i in ids) / len(ids) for k in range(3))
    if kind == 'edges':
        chosen = [list(e) for e in f.get('selected_edges') or []]
        every = sorted({tuple(sorted(e)) for poly in f['faces'] for e in zip(poly, poly[1:] + poly[:1])})
        lines = [(tuple(vs[a]), tuple(vs[b])) for a, b in chosen]
        items = [[(tuple(vs[a]), tuple(vs[b]))] for a, b in chosen]
        polys = [[] for _ in chosen]
    else:
        ids = f.get('selected_faces') or []
        chosen = [f['faces'][i] for i in ids]
        every = f['faces']
        count = {}
        for poly in chosen:
            for a, b in zip(poly, poly[1:] + poly[:1]):
                e = tuple(sorted((a, b)))
                count[e] = count.get(e, 0) + 1
        lines = [(tuple(vs[a]), tuple(vs[b])) for (a, b), n in count.items() if n == 1]
        items = [[(tuple(vs[a]), tuple(vs[b])) for a, b in zip(poly, poly[1:] + poly[:1])] for poly in chosen]
        polys = [[tuple(vs[i]) for i in poly] for poly in chosen]
    if not chosen or len(chosen) >= len(every):
        return None         # nothing or everything selected: no guide needed
    return {'kind': kind, 'mids': [mid(c) for c in chosen], 'every': [mid(c) for c in every], 'lines': lines, 'items': items, 'polys': polys,
            'bounds': [[min(v[k] for v in vs) for k in range(3)], [max(v[k] for v in vs) for k in range(3)]]}

def fit(points, lo, hi, tlo, thi):
    """Register learner selection points to the teacher's bounding box.

    Fit each axis independently. A uniform fit makes selections drift whenever
    the learner's current proportions differ from the reference, so real face
    and edge clicks can fail to register even when they target the same region.
    Degenerate axes stay centred rather than exploding to an infinite scale.
    """
    spans = [h - l for h, l in zip(hi, lo)]
    target_spans = [h - l for h, l in zip(thi, tlo)]
    learner_c = [(h + l) / 2 for h, l in zip(hi, lo)]
    target_c = [(h + l) / 2 for h, l in zip(thi, tlo)]
    scales = [target / span if span > 1e-9 else 0. for span, target in zip(spans, target_spans)]
    tspan = max(target_spans) or 1.
    return [tuple((p[i] - learner_c[i]) * scales[i] + target_c[i] for i in range(3))
            for p in points], tspan

def snap(every, own, learner_mids, reach):
    """A part turned or placed by eye is a little off, and so is the face clicked on it: each picked item counts as the
    lesson's item it lies nearest to, within reach, when no other pick shares it. `own`: all items of the learner's part.
    With another number of them (a cylinder with fewer sides), the pick must also be the nearest one they have."""
    away = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b))
    nearest = lambda items, p: min(range(len(items)), key=lambda i: away(items[i], p))
    near = [nearest(every, m) for m in learner_mids]
    same = len(own) == len(every)
    meant = lambda i, m: near.count(i) == 1 and away(every[i], m) <= reach * reach and (
        same or away(own[nearest(own, every[i])], m) < 1e-9)
    return [tuple(every[i]) if meant(i, m) else m for i, m in zip(near, learner_mids)]

def selection_matches(target_mids, learner_mids, tol):
    """Per target item: has the learner selected it? (one at a time, 2026-12-08)"""
    near = lambda a, b: sum((x - y) ** 2 for x, y in zip(a, b)) <= tol * tol
    return [any(near(t, m) for m in learner_mids) for t in target_mids]

def next_pick(matches):
    """Index of the next item to click, or None when all are selected."""
    return next((i for i, ok in enumerate(matches) if not ok), None)

def extra_text(kind, extra):
    """Too much is selected: say how to fix it (user 2026-12-12: "Deselect the extra edges" did not say
    which or how). A plain click replaces the selection. Short: it is one line of the card."""
    return f'Too many {kind} selected  ·  click a flashing {kind[:-1]} again'

def pick_text(matches, kind, extra=0):
    """Card line for selecting one item at a time."""
    n = len(matches); m = sum(matches); noun = kind[:-1]
    if extra and m == n:
        return extra_text(kind, extra)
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
        return extra_text(kind, extra)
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
