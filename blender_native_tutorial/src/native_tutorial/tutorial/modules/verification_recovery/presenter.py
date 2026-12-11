"""Concise verification and learner-controlled recovery view models."""
from .logic import feedback, state
from .content import STATUS_TEXT, recovery_choices
from .visuals import result_status


def present(result, size, step, mm=None):
    current = state(result, size)
    recovery = 'Replay this step or keep your version.' if recovery_choices(current) else None
    return result_status(current, STATUS_TEXT.get(current, 'Keep shaping the model.'), recovery)
