"""Result comparison and learner-controlled recovery cues."""
from ...visuals import status_card, cue


def result_status(state, message, recovery=None):
    return status_card(state, message, recovery)


def compare_result(anchor='model'):
    return cue(anchor, 'Compare your result with the design goal', 'comparison')
