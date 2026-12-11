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
          'Let’s design a phone stand that holds your phone at a comfortable viewing angle and stays steady on the desk.',
          'frame_model', 'whole_model', _WHOLE_MODEL),
    _beat('design_reasoning',
          'We’ll lean the back toward you so the screen is easy to see while the phone rests against it.',
          'move_camera_to_focus', 'leaning_back', _GEOMETRY_CUE),
    _beat('design_reasoning',
          'We’ll keep the base broad and low so it can support the phone without tipping.',
          'move_camera_to_focus', 'base', _GEOMETRY_CUE),
    _beat('interface_overview',
          'Let’s see how we can shape those parts in Blender.',
          'frame_workspace', 'blender_interface',
          {'kind': 'workspace_overview', 'accent': 'yellow', 'dim_surroundings': True}),
    _beat('interface_function',
          'This 3D view is where we shape the stand and check how it looks.',
          'frame_interface_region', 'blender_view', _REGION_CUE),
    _beat('interface_function',
          'The toolbar on the left holds the tools we’ll use to shape it.',
          'frame_interface_region', 'blender_toolbar', _REGION_CUE),
    _beat('interface_function',
          'The menu up here starts in Object Mode, where we work with the whole stand. Edit Mode lets us change its mesh.',
          'frame_interface_region', 'blender_mode',
          {'kind': 'control_focus', 'accent': 'yellow', 'dim_surroundings': True, 'arrow': True}),
    _beat('teaching_layer_orientation',
          'And this is EXCAMPLE, our teaching layer inside Blender. It guides each modeling move and connects the shape to why we chose it.',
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
