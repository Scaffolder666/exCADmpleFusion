"""Selection-specific mode and target cues."""
from ...visuals import cue


def selection_cue(anchor, label, is_target=False):
    return cue(anchor, label, 'selection' if is_target else 'spotlight')
