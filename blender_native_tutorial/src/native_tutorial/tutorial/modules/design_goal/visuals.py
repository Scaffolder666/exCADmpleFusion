"""Decision-specific geometry and rationale cues."""
from ...visuals import action_card, cue


def emphasize_feature(title, reasoning, target='model'):
    return {'card': action_card(title, reasoning, target, phase='teacher'),
            'geometry': cue(target, title, 'design_goal')}
