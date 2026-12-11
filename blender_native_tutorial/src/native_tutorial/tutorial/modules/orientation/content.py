"""Modular, design-led opening content for authored lessons."""


def _beat(guidance_type, speech, teacher_action, visual_focus, visual_cue,
          learner_action='observe the current focus', participation='OBSERVE'):
    """Keep instructional purpose, actors and visual treatment independent."""
    return {
        'guidance_type': guidance_type,
        'speech': speech,
        'teacher_action': teacher_action,
        'learner_action': learner_action,
        'participation': participation,
        'visual_focus': visual_focus,
        'visual_cue': dict(visual_cue),
    }


_WHOLE_MODEL = {'kind': 'whole_model'}
_GEOMETRY_CUE = {
    'kind': 'geometry_focus',
    'accent': 'yellow',
    'dim_surroundings': True,
    'arrow': True,
}
_REGION_CUE = {'kind': 'region_outline', 'accent': 'yellow', 'dim_surroundings': True}


PHONE_STAND_BEATS = (
    _beat('design_task',
          'Let’s design a phone stand that keeps the screen easy to see and sits steadily on the print bed.',
          'frame_model', 'whole_model', _WHOLE_MODEL),
    _beat('design_reasoning',
          'The back leans toward you, so the screen stays easy to see while the phone rests here.',
          'move_camera_to_focus', 'leaning_back', _GEOMETRY_CUE),
    _beat('design_reasoning',
          'A broad, flat base keeps that leaning shape steady and gives it a stable footprint on the print bed.',
          'move_camera_to_focus', 'base', _GEOMETRY_CUE),
    _beat('interface_overview',
          'To make those choices, we’ll shape the stand in Blender. The 3D view is where we work; tools and controls around it change how we shape it.',
          'frame_workspace', 'blender_interface',
          {'kind': 'workspace_overview', 'accent': 'yellow', 'dim_surroundings': True}),
    _beat('interface_function',
          'Here in the 3D view, we can shape and inspect each part.',
          'frame_interface_region', 'blender_view', _REGION_CUE),
    _beat('interface_function',
          'When we want to change a shape, we choose a modeling tool from the toolbar on the left.',
          'frame_interface_region', 'blender_toolbar', _REGION_CUE),
    _beat('interface_function',
          'The controls across the top change how we work, including the mode and what we can select.',
          'frame_interface_region', 'blender_header', _REGION_CUE),
    _beat('teaching_layer_orientation',
          'This panel is EXCAMPLE, the teaching layer inside Blender. It follows each modeling move and connects the visible change to why we make it.',
          'frame_interface_region', 'excam_panel', _REGION_CUE),
)


def opening_beats(lesson):
    """Return authored opening units or a single overview fallback."""
    title = str(lesson.get('title') or '').strip().casefold()
    if title == 'phone stand':
        return [dict(beat, visual_cue=dict(beat['visual_cue']))
                for beat in PHONE_STAND_BEATS]
    speech = str(lesson.get('overview') or lesson.get('description') or '').strip()
    if not speech:
        speech = 'We’ll explore the design choices behind this model.'
    return [_beat('design_task', speech, 'frame_model', 'whole_model', _WHOLE_MODEL)]


def greeting(lesson):
    """Compatibility entry point for callers that still request one greeting."""
    return opening_beats(lesson)[0]['speech']


def overview_text(lesson, design_decisions=None):
    """Compatibility entry point; live playback uses separate authored units."""
    return ' '.join(beat['speech'] for beat in opening_beats(lesson))
