"""Short, design-led opening narration for the authored Phone Stand lesson."""

PHONE_STAND_BEATS = (
    {
        'text': 'Let’s look at the design choices behind this phone stand.',
        'focus': 'model',
    },
    {
        'text': 'The back leans slightly so the screen faces you.',
        'focus': 'back',
    },
    {
        'text': 'The base stays flat on the surface. Its wide and low shape helps resist tipping, and its broad footprint spreads the load across the print bed.',
        'focus': 'base',
    },
    {
        'text': 'We’ll make these features in Blender. This 3D view is where we shape the model.',
        'focus': 'blender_view',
    },
    {
        'text': 'The toolbar on the left contains Blender’s modeling tools.',
        'focus': 'blender_toolbar',
    },
    {
        'text': 'The controls across the top show the current mode and selection.',
        'focus': 'blender_header',
    },
    {
        'text': 'EXCAMPLE is the teaching layer inside Blender. It highlights each modeling move and connects the shape you see to the reason behind it.',
        'focus': 'excam_panel',
    },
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
    return [{'text': text, 'focus': 'model'}]
