"""One-action-at-a-time teacher/learner presentation."""
from .actions import sub_actions
from .content import teacher_line, participant_line
from .visuals import action_view


def present(step, mm=None):
    actions = sub_actions(step, mm)
    return [{'key': item['key'], 'label': item['label'], 'teacher': teacher_line(item),
             'learner': participant_line(item), 'check': item['check'],
             'card': action_view(item['label'], item['you'], item.get('anchor') or 'model',
                                 fields=item.get('fields'))}
            for item in actions]
