"""A Boolean, taught as a person would (user decision 2026-12-31): first what will be cut away, then which
part is chosen, then what came of it. The piece that cuts stays in the way afterwards, and a later step may
use it again, so the card says so and shows the part without it. Pure logic; no Blender API."""
from .outline import plain
from .plain_steps import modifier_kind

DEFAULT = {'BOOLEAN': {'operation': 'DIFFERENCE'}}     # what Blender starts with; a lesson only holds what differs from it


def settings(kind, taught):
    """The settings the learner's modifier has to have: those of the lesson, and for a Boolean with a piece chosen
    also the operation the teacher left as it was."""
    return {**DEFAULT[kind], **taught} if kind in DEFAULT and 'object' in taught else taught


def piece(steps, index):
    """(id of the part that cuts, id of the part it cuts) if this step chooses the piece of a cut, else None."""
    step = steps[index]
    if step.get('operator') != 'object.modifier_set' or modifier_kind(steps, index) != 'BOOLEAN':
        return None
    taught = settings('BOOLEAN', (step.get('args') or {}).get('settings') or {})
    chosen = taught.get('object')
    if not isinstance(chosen, dict) or not chosen.get('part') or taught['operation'] != 'DIFFERENCE':
        return None
    return chosen['part'], step.get('object')


def _name(steps, part):
    return plain(next((s.get('part') for s in steps if s.get('object') == part and s.get('part')), '')).lower() or 'part'


def _cuts(steps, tool):
    """Every step that cuts with this part, in order."""
    return [i for i in range(len(steps)) if (piece(steps, i) or (None,))[0] == tool]


def begins(steps, index):
    """The first cut made with the part that this step starts, or None: then it shows what will be cut away."""
    step = steps[index]
    if step.get('operator') not in ('object.primitive_draw', 'object.primitive_add') or any(s.get('object') == step.get('object') for s in steps[:index]):
        return None
    return next(iter(_cuts(steps, step.get('object'))), None)


def purpose(steps, index):
    """What the piece is for, as it is begun; '' for any other step."""
    if begins(steps, index) is None:
        return ''
    names = list(dict.fromkeys(_name(steps, piece(steps, i)[1]) for i in _cuts(steps, steps[index]['object'])))
    return f'It will cut a piece out of the {names[0]}' + (f' and the {names[1]}' if len(names) == 2 else ' and other parts' if names[2:] else '') + '.'


def result(steps, index):
    """What to say once the cut is made; '' for any other step."""
    found = piece(steps, index)
    if not found:
        return ''
    later = next((i for i in _cuts(steps, found[0]) if i > index), None)
    if steps[index].get('put_away'):
        return 'It is cut. The piece is only hidden, and it still cuts.'
    if later is None:
        return 'It is cut. The piece you cut with still covers it.'
    return f'It is cut. Keep the piece: we use it again on the {_name(steps, piece(steps, later)[1])}.'


def put_away(steps, tools):
    """Marks the last cut of each piece that is only a tool: the learner hides it there (H), because it covers what it
    cut (user decision 2027-01-01). tools: the ids of those pieces. A piece that is still needed is not marked."""
    for step in steps:
        step.pop('put_away', None)
    for tool in tools:
        last = max((i for i, s in enumerate(steps) if s.get('object') == tool or tool in _used(s.get('args'))), default=None)
        if last is not None and (piece(steps, last) or (None,))[0] == tool:
            steps[last]['put_away'] = [tool]


def _used(value):
    """Every text in a step's arguments: a part is named by its id, however deep."""
    if isinstance(value, dict):
        value = list(value.values())
    return [t for v in value for t in _used(v)] if isinstance(value, (list, tuple)) else [value] if isinstance(value, str) else []


def which(steps, index):
    """How to tell the piece in Blender's list: ', the piece you just made', or used before."""
    found = piece(steps, index)
    if not found:
        return ''
    if _cuts(steps, found[0])[0] < index:
        return ', the same piece again'
    made = max((i for i, s in enumerate(steps[:index]) if s.get('object') == found[0]), default=-1)
    between = {s.get('object') for s in steps[made + 1:index]} - {found[1]}
    return ', the piece you just made' if made >= 0 and not between else ''
