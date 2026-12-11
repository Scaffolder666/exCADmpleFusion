"""Short, design-led opening narration for the authored Phone Stand lesson."""

def _watch_beat(guidance_type, text, focus, teacher_action, visual):
    """One authored unit: guidance purpose, speech, actor, action and referent."""
    return {
        'guidance_type': guidance_type,
        'speech': text,
        'participation': 'WATCH',
        'teacher_action': teacher_action,
        'learner_action': 'watch',
        'focus': focus,
        'visual': visual,
    }


PHONE_STAND_BEATS = (
    _watch_beat('design_choice',
                'Let’s look at the design choices behind this phone stand.',
                'model', 'frame_model', 'whole_model'),
    _watch_beat('design_choice',
                'The back leans slightly so the screen faces you.',
                'back', 'focus_geometry', 'highlight_geometry'),
    _watch_beat('design_choice',
                'The base stays flat on the surface. Its wide and low shape helps resist tipping, and its broad footprint spreads the load across the print bed.',
                'base', 'focus_geometry', 'highlight_geometry'),
    _watch_beat('workspace_orientation',
                'We’ll make these features in Blender. This 3D view is where we shape the model.',
                'blender_view', 'frame_workspace', 'outline_viewport'),
    _watch_beat('interface_orientation',
                'The toolbar on the left contains Blender’s modeling tools.',
                'blender_toolbar', 'point_to_interface', 'outline_toolbar'),
    _watch_beat('interface_orientation',
                'The controls across the top show the current mode and selection.',
                'blender_header', 'point_to_interface', 'outline_header'),
    _watch_beat('teaching_layer_orientation',
                'EXCAMPLE is the teaching layer inside Blender. It highlights each modeling move and connects the shape you see to the reason behind it.',
                'excam_panel', 'point_to_interface', 'outline_excam_panel'),
)


def opening_beats(lesson):
    """Return authored beats only for the matching lesson; other lessons keep
    their own concise overview until they have authored opening content."""
    title = str(lesson.get('title') or '').strip().casefold()
    if title == 'phone stand':
        return [dict(beat) for beat in PHONE_STAND_BEATS]
    text = str(lesson.get('overview') or lesson.get('description') or '').strip()
    if not text:
        text = 'We’ll explore the design choices behind this model.'
    return [_watch_beat('design_choice', text, 'model', 'frame_model', 'whole_model')]


def greeting(lesson):
    """Compatibility entry point for callers that still request one greeting."""
    return opening_beats(lesson)[0]['speech']


def overview_text(lesson, design_decisions=None):
    """Compatibility entry point; live playback uses the separate beats."""
    return ' '.join(beat['speech'] for beat in opening_beats(lesson))
