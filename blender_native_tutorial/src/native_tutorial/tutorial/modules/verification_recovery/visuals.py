"""Result comparison and learner-controlled recovery cues."""
from ...visuals import status_card


def result_status(state, message, recovery=None):
    return status_card(state, message, recovery)
