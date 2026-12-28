"""While the teacher demonstrates, the learner's clicks and keys do not reach Blender (user decision 2026-12-28).
Pure rules; blender_adapter's event handler asks them. Nothing of the learner's is read or changed: an event is only kept back."""

# Turning, moving and zooming the view stays theirs, and is noticed by the teacher's camera as before.
LOOK = {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'WHEELINMOUSE', 'WHEELOUTMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM',
        'MOUSEROTATE', 'MOUSESMARTZOOM', 'NDOF_MOTION'}
# Blender's own bookkeeping, and the pointer itself: no input that changes anything.
QUIET = {'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'NONE', 'WINDOW_DEACTIVATE', 'ACTIONZONE_AREA', 'ACTIONZONE_REGION'}


def locked(state, waiting=False):
    """state: the player's; waiting: the lesson has stopped until the learner does something."""
    if not (state.get('hud_open') and state.get('playing') and state.get('lesson')) or state.get('studio_mode') or waiting or state.get('tip_hold'):
        return False
    turn = state.get('turn')
    return not turn or turn.get('phase') == 'show'


def keeps_back(kind, value, over_view, pressed_before=False):
    """Is this event kept from Blender while locked? over_view: the pointer is over the 3D view itself, not over a panel,
    where the wheel can change a number; pressed_before: the button went down before the lock, so Blender still gets its release."""
    if kind in QUIET or kind.startswith('TIMER'):
        return False
    if value == 'RELEASE' and (kind != 'LEFTMOUSE' or pressed_before):
        return False
    return not (over_view and kind in LOOK)
