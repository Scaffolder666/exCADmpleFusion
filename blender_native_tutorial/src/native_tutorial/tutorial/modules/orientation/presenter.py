"""Opening narration and synchronized focus supplied by the orientation module."""
from .content import opening_beats
from .visuals import focus_model


def present(lesson, index=0):
    beats = opening_beats(lesson)
    index = max(0, min(int(index), len(beats) - 1)) if beats else 0
    beat = beats[index] if beats else {
        'guidance_type': 'design_task', 'speech': '',
        'visual_focus': 'whole_model', 'participation': 'OBSERVE',
        'teacher_action': 'frame_model', 'learner_action': 'observe',
        'visual_cue': {'kind': 'whole_model', 'accent': 'yellow'}}
    focus_name = beat['visual_focus']
    focus = focus_model() if focus_name == 'whole_model' else {
        'anchor': focus_name, 'label': '', 'kind': 'focus'}
    return {'speaker': 'EXCAMPLE', 'text': beat['speech'], 'focus': focus,
            'guidance_type': beat['guidance_type'],
            'participation': beat['participation'],
            'teacher_action': beat['teacher_action'],
            'learner_action': beat['learner_action'],
            'visual_focus': focus_name,
            'visual_cue': dict(beat['visual_cue']),
            'index': index, 'count': len(beats), 'beats': beats}
