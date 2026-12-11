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
          'Let’s design a phone stand.',
          'frame_model', 'whole_model', _WHOLE_MODEL),
    _beat('design_reasoning',
          'The back leans slightly so the screen faces you.',
          'move_camera_to_focus', 'leaning_back', _GEOMETRY_CUE),
    _beat('design_reasoning',
          'The base stays flat and broad, so it resists tipping and spreads the load across the print bed.',
          'move_camera_to_focus', 'base', _GEOMETRY_CUE),
    _beat('interface_overview',
          'Blender is where we’ll build it. The center is where we shape the model; tools and controls sit around it.',
          'frame_workspace', 'blender_interface',
          {'kind': 'workspace_overview', 'accent': 'yellow', 'dim_surroundings': True}),
    _beat('interface_function',
          'The 3D view is where we shape and inspect the stand.',
          'frame_interface_region', 'blender_view', _REGION_CUE),
    _beat('interface_function',
          'The toolbar gives us modeling tools when we need them.',
          'frame_interface_region', 'blender_toolbar', _REGION_CUE),
    _beat('interface_function',
          'The controls across the top switch modes and selection types.',
          'frame_interface_region', 'blender_header', _REGION_CUE),
    _beat('teaching_layer_orientation',
          'EXCAMPLE is the teaching layer inside Blender. It guides each modeling move and connects visible changes to why we make them.',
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
