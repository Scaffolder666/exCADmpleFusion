"""Selection preparation view models: mode, target, then tool."""
from .logic import checklist, selection_target
from .content import mode_instruction, target_instruction
from .visuals import selection_cue


def present(steps, learner, guided=True):
    target = next((selection_target(step) for step in steps if selection_target(step)), None)
    items = checklist(steps, learner, target['kind'] if target else None, guided=guided)
    guidance = ([mode_instruction()] if target else [])
    if target:
        guidance.append(target_instruction(target['kind'], len(target.get('mids') or [])))
    return {'target_kind': target['kind'] if target else None,
            'items': items,
            'guidance': guidance,
            'cues': [selection_cue(item['anchor'], item['text'], item['key'] == 'select')
                     for item in items]}
