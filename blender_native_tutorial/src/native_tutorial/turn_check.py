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

NEAR = .004          # fraction of the part size: below this a surface did not change
LOCAL_SHARE = .7     # share of samples that must show the design move
MEAN_MAX = .03       # mean surface distance, fraction of size
P90_MAX = .08        # 90th percentile surface distance, fraction of size
SCALE_NOTE = .05     # mention a size difference above 5 %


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


def feedback(result, step, mm=None, scale_ratio=1.):
    """Lines comparing the learner's attempt with the teacher's choice."""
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
    if abs(scale_ratio - 1) > SCALE_NOTE:
        lines.append(f"Your model is {scale_ratio:.3g}× the teacher's size; the shape is what counts.")
    if result.get('ok') and step.get('tool_why'):
        lines.append("Teacher's reason: " + str(step['tool_why']))
    return lines
