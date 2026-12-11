"""Orientation-specific focus and part-label cues."""
from ...visuals import cue


def focus_model(label='Tutorial orientation'):
    return cue('model', label, 'focus')


def label_part(anchor, label):
    return cue(anchor, label, 'part_label')
