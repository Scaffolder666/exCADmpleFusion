"""Opening narration and synchronized focus supplied by the orientation module."""
from .content import opening_beats
from .visuals import focus_model


def present(lesson, index=0):
    beats = opening_beats(lesson)
    index = max(0, min(int(index), len(beats) - 1)) if beats else 0
    beat = beats[index] if beats else {'text': '', 'focus': 'model'}
    focus = focus_model() if beat['focus'] == 'model' else {
        'anchor': beat['focus'], 'label': '', 'kind': 'focus'}
    return {'speaker': 'EXCAMPLE', 'text': beat['text'], 'focus': focus,
            'index': index, 'count': len(beats), 'beats': beats}
