"""Opening narration and synchronized focus supplied by the orientation module."""
from .content import opening_beats
from .visuals import focus_model


def present(lesson, index=0):
    beats = opening_beats(lesson)
    index = max(0, min(int(index), len(beats) - 1)) if beats else 0
    beat = beats[index] if beats else {
        'guidance_type': 'design_choice', 'speech': '', 'focus': 'model',
        'participation': 'WATCH', 'teacher_action': 'frame_model',
        'learner_action': 'watch', 'visual': 'whole_model'}
    focus = focus_model() if beat['focus'] == 'model' else {
        'anchor': beat['focus'], 'label': '', 'kind': 'focus'}
    return {'speaker': 'EXCAMPLE', 'text': beat['speech'], 'focus': focus,
            'guidance_type': beat['guidance_type'],
            'participation': beat['participation'],
            'teacher_action': beat['teacher_action'],
            'learner_action': beat['learner_action'],
            'visual': beat['visual'],
            'index': index, 'count': len(beats), 'beats': beats}
