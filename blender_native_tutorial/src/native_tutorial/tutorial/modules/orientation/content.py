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
          'Let’s design a phone stand for a desk. We want the screen to be easy to see, the phone to stay in place, and the charging cable to remain accessible. In this example, we’ll make it as one piece for an upright 3D print.',
          'frame_model', 'whole_model', _WHOLE_MODEL),
    _beat('design_reasoning',
          'The rear support lets the phone lean backward so the screen faces someone sitting at the desk. Its angle is a design choice: it depends on how and where the phone will be used.',
          'move_camera_to_focus', 'leaning_back', _GEOMETRY_CUE),
    _beat('design_reasoning',
          'When the phone leans back, its weight can make the stand tip. A broad, low base helps keep it steady. We’ll also add a small front lip to resist sliding and leave a gap for the charging cable.',
          'move_camera_to_focus', 'base', _GEOMETRY_CUE),
    _beat('interface_overview',
          'Now let’s see how each of those design goals translates into geometry, and why we use particular Blender tools to create it.',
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
          'And this is EXCAMPLE, our guide inside Blender. It shows how this example was designed and modeled, so you can decide which of its choices make sense for your own design.',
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
