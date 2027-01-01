"""Scene length units in mm while a lesson plays (user decision 2026-12-17: "改毫米").

A lesson with ``source_scale.mm_per_unit`` is modeled in Blender units of that
many mm. While it is open, the learner's scene shows lengths in mm: Unit
System Metric, Unit Scale mm_per_unit / 1000, Length Millimeters. Blender then
shows 0.4 units of a 20 mm lesson as "8 mm" and reads a typed 8 as 8 mm, so the
numbers on the cards are the numbers in Blender's fields. Geometry is not
changed (Unit Scale is display only), and no Undo step is added.

The learner's own settings are kept and put back when the lesson closes, unless
the learner changed the units in the meantime (then theirs stay).
Pure: works on plain tuples; the adapter reads and writes ``scene.unit_settings``.
"""

KEYS = ('system', 'scale_length', 'length_unit')


def target(mm_per_unit):
    """(system, scale_length, length_unit) for the lesson, or None without a scale."""
    try:
        mm = float(mm_per_unit or 0)
    except (TypeError, ValueError):
        return None
    if mm <= 0:
        return None
    return ('METRIC', mm / 1000., 'MILLIMETERS')


def same(a, b):
    return a is not None and b is not None and a[0] == b[0] and a[2] == b[2] and abs(float(a[1]) - float(b[1])) < 1e-9


def reach(span):
    """(Clip Start, End) of a view that can show a model of this size from outside, or None where Blender's own .01 to 1000
    units are enough. In mm Blender sees only 1 m far: of a shelf nothing was seen. Powers of two, so that Blender gives
    back exactly what was written; the start grows too, or the surfaces flicker."""
    times = 1
    while 1000 * times < 10 * span:
        times *= 2
    return (times / 32, 1000. * times) if times > 1 else None


def plan_grid(current, want, saved):
    """As plan(), for one number of a 3D view, as its grid scale; want there: target()'s Unit Scale. With it Add ▸ Mesh makes a shape
    2 units large, as without a lesson (user decision 2026-12-26); in mm alone Blender makes it 2 m, far too big."""
    row = lambda v: None if v is None else ('', v, '')
    write, keep = plan(row(current), row(want), saved and (row(saved[0]), row(saved[1])))
    return write and write[1], keep and (keep[0][1], keep[1][1])


def plan(current, want, saved, undone=False):
    """What to do now.

    current: the scene's units; want: target() of the playing lesson (None when
    no lesson with a scale is open); saved: (learner's units, units we set) or None;
    undone: Ctrl+Z was just used, which can bring back the units from before the lesson.
    Returns (units to write or None, new saved).
    """
    if want is not None:
        if saved is None:
            return (None if same(current, want) else want), (current, want)
        if undone and same(current, saved[0]):
            return want, saved
        if same(saved[1], want):
            return None, saved                      # already ours, or the learner changed them: leave it
        return want, (saved[0], want)               # another lesson with another scale
    if saved is None:
        return None, None
    learner, ours = saved
    return (learner if same(current, ours) and not same(current, learner) else None), None
