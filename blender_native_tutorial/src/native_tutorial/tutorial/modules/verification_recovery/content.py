"""Concise success and recovery language for tutorial steps."""

STATUS_TEXT = {
    'missing': 'The feature is not there yet.',
    'shape': 'The shape differs from the reference.',
    'bigger': 'The model is larger than the reference.',
    'smaller': 'The model is smaller than the reference.',
    'match': 'This step is complete.',
}


def recovery_choices(state):
    return [] if state == 'match' else ['Replay this step', 'Keep your version']
