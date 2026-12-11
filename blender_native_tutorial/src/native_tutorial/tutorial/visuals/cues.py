"""Shared presentation vocabulary consumed by Blender draw handlers.

These helpers describe intent and anchoring. They do not draw or mutate Blender UI.
"""

def cue(anchor, label, kind='spotlight', target=None):
    """A semantic cue for the viewport/header/toolbar renderer."""
    return {'anchor': anchor, 'label': str(label), 'kind': kind, 'target': target}


def action_card(title, instruction, anchor, phase='learner', detail=None):
    """Consistent view model for one watch/follow action."""
    return {'title': str(title), 'instruction': str(instruction), 'phase': phase,
            'cue': cue(anchor, title), 'detail': detail}


def status_card(state, message, recovery=None):
    """Compact verification state; recovery stays optional and non-blocking."""
    return {'state': state, 'message': str(message), 'recovery': recovery}
