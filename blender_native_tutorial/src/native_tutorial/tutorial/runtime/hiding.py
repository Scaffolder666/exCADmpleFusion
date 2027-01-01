"""Hiding a part that is in the way, and bringing it back (user decision 2026-12-28). A lesson step may say
    'hide': [part id]   before its own work: the learner clicks that part and presses H
    'show': [part id]   after its work: Alt H brings it back
    'put_away': [part id]   after its work: the piece that cut is clicked and hidden for good (2027-01-01)
The learner does all of it; the player never hides anything. Pure wording and places; no Blender API."""
import sys

KEYS = ('hide_part', 'show_parts', 'put_away')
BACK = 'Option H' if sys.platform == 'darwin' else 'Alt H'


def _places(step, field):
    ids = step.get(field) or ()
    return [p for p in step.get('placements') or () if p.get('id') in ids and not p.get('given')]


def actions(step, plain):
    """(before, after): the actions around the step's own. plain: a part's name in plain words."""
    before, after = [], []
    for place in _places(step, 'hide'):
        name = plain(place['part']).lower()
        before.append({'key': 'hide_part', 'keycap': 'H', 'anchor': None, 'title': f'Hide the {name}', 'label': 'Click it  ▸  press H',
                       'hand': 'Click it, then press H', 'why': 'It is in the way. It comes back later.',
                       'say': f'The {name} is in the way, so I hide it. I click it and press H.', 'again': f'I hide the {name}.',
                       'you': f'Click the {name}, then press H', 'check': {'type': 'obj_hidden', 'place': place}})
    for place in _places(step, 'show')[:1]:        # Alt H brings all of them back at once
        name = plain(place['part']).lower()
        after.append({'key': 'show_parts', 'keycap': BACK, 'anchor': None, 'title': f'Bring back the {name}', 'label': f'Press {BACK}',
                      'hand': f'Press {BACK}', 'why': '',
                      'say': f'Now I bring the {name} back with {BACK}.', 'again': f'I bring the {name} back.',
                      'you': f'Press {BACK} to bring back the {name}', 'check': {'type': 'obj_shown', 'place': place}})
    for place in _places(step, 'put_away')[:1]:
        name = plain(place['part']).lower()
        after.append({'key': 'put_away', 'keycap': 'H', 'anchor': None, 'title': f'Hide the {name}', 'label': 'Click it  ▸  press H',
                      'hand': 'Click it, then press H', 'why': '',
                      'say': f'The {name} did its cut and only covers it now. I click it and press H to hide it.', 'again': f'I hide the {name}.',
                      'you': f'Click the {name}, then press H', 'check': {'type': 'obj_put_away', 'place': place}})
    return before[:1], after


def own_time(step, t, count):
    """How far the step's own work is (0..1) at time t (0..1) of all its actions; count: how many are its own."""
    before, after = actions(step, str)
    return max(0., min(1., (t * (count + len(before) + len(after)) - len(before)) / max(1, count)))


def other(name):
    """H was pressed with another part selected."""
    return {'key': 'undo', 'title': 'Go back a little', 'text': f'That hid another part. Press Ctrl+Z, then click the {name} and press H.'}
