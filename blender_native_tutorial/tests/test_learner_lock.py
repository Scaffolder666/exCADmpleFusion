import runpy
from pathlib import Path

RULES = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src/native_tutorial/tutorial/runtime/learner_lock.py'))
locked, keeps_back = RULES['locked'], RULES['keeps_back']
PLAYING = {'hud_open': True, 'playing': True, 'lesson': {'steps': []}}


def test_locked_only_while_the_teacher_demonstrates():
    assert locked(PLAYING)
    assert locked(dict(PLAYING, turn={'phase': 'show'}))
    assert not locked(dict(PLAYING, turn={'phase': 'you'}))         # their turn
    assert not locked(dict(PLAYING, turn={'first': 0}))             # the start turn, and the turn after a step
    assert not locked(PLAYING, waiting=True)                        # the lesson waits for them
    for off in ({'playing': False}, {'hud_open': False}, {'lesson': None}, {'studio_mode': True}, {'tip_hold': (0, 'TOOL')}):
        assert not locked(dict(PLAYING, **off))


def test_clicks_and_keys_are_kept_back_but_the_view_turns():
    for kind in ('LEFTMOUSE', 'RIGHTMOUSE', 'TAB', 'X', 'G', 'A', 'RET', 'NUMPAD_1'):
        assert keeps_back(kind, 'PRESS', True) and keeps_back(kind, 'PRESS', False)
    for kind in ('MIDDLEMOUSE', 'WHEELUPMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'):
        assert not keeps_back(kind, 'PRESS', True)
        assert keeps_back(kind, 'PRESS', False)                     # over a panel the wheel can change a number
    for kind in ('MOUSEMOVE', 'TIMER', 'TIMER_AUTOSAVE', 'WINDOW_DEACTIVATE'):
        assert not keeps_back(kind, 'NOTHING', False)


def test_a_button_pressed_before_the_lock_is_let_go():
    assert not keeps_back('LEFTMOUSE', 'RELEASE', True, pressed_before=True)
    assert keeps_back('LEFTMOUSE', 'RELEASE', True)
    assert not keeps_back('G', 'RELEASE', True)
