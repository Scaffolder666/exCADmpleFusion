"""Operation-specific control, cursor and parameter cues."""
from ...visuals import action_card


def action_view(label, instruction, anchor='model', fields=None):
    return action_card(label, instruction, anchor, phase='learner', detail=fields)
