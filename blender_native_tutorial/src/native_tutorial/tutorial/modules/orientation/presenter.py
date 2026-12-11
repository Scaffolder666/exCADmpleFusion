"""Opening view model for the add-on's first orientation beat."""
from .content import greeting, overview_text
from .visuals import focus_model


def present(lesson, decision_resolver=None):
    text = overview_text(lesson, decision_resolver)
    return {'speaker': 'EXCAMPLE', 'text': text,
            'focus': focus_model()}
