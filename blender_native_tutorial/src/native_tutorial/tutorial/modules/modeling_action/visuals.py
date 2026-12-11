"""Operation-specific control, cursor and parameter cues."""
from ...visuals import action_card, cue


def action_view(label, instruction, anchor='model', fields=None):
    return action_card(label, instruction, anchor, phase='learner', detail=fields)


def control_cue(anchor, label):
    return cue(anchor, label, 'control')
