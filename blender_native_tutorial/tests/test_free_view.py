"""The best view is chosen by itself (user decision 2026-12-28): never a step behind another part when a side is free."""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / 'src'
sys.path.insert(0, str(SRC))
from native_tutorial.tutorial.runtime import camera          # noqa: E402

WORK = [(x, y, z) for x in (-.1, .1) for y in (-.1, .1) for z in (0, .2)]
EYE = (0., -1., .3)


def wall(point, origin):
    """A wall at y=-1 in front of the work, 6 wide and 6 high."""
    if (point[1] + 1) * (origin[1] + 1) >= 0: return False
    t = (-1 - origin[1]) / (point[1] - origin[1])
    return abs(origin[0] + t * (point[0] - origin[0])) < 3 and abs(origin[2] + t * (point[2] - origin[2])) < 3


def test_a_free_view_stays():
    assert camera.free_eye(EYE, WORK, 10, lambda p, o: False) is None


def test_goes_round_what_stands_in_front_and_not_below():
    eye = camera.free_eye(EYE, WORK, 10, wall)
    assert not any(wall(p, tuple(10 * x for x in eye)) for p in WORK) and eye[2] > 0


def test_never_goes_below_the_model():
    roof = lambda p, o: o[2] > 0
    assert camera.free_eye(EYE, WORK, 10, roof) is None
    assert camera.free_eye((0., -1., -.5), WORK, 10, wall)[2] > 0


def test_work_hidden_from_everywhere_does_not_turn_the_view():
    assert camera.free_eye(EYE, WORK, 10, lambda p, o: True) is None


def test_only_a_side_from_which_the_part_can_be_moved():
    step = {'operator': 'object.transform', 'args': {'transform': 'translate', 'value': [5, 0, 0]}}
    eye = camera.free_eye(EYE, WORK, 10, wall, camera.suits(step))
    assert camera.handle_eye((1, 0, 0), eye) is None


def test_the_work_is_what_changes():
    frame = lambda x: {'vertices': [(0, 0, 0), (1, 0, 0), (x, 1, 0)]}
    assert camera.work_points({'frames': [frame(0), frame(2)]}) == [(2, 1, 0)]
    assert camera.work_points({'frames': []}) == []
