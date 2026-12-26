"""Where the wrench tab, "Add Modifier" and a modifier's rows are (measured in Blender 5.3)."""
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1]/'src/native_tutorial/tutorial/runtime/properties_guide.py'
spec = importlib.util.spec_from_file_location('properties_guide', PATH)
g = importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
TABS = ['TOOL', 'RENDER', 'OUTPUT', 'SCENE', 'VIEW_LAYER', 'COMPOSITOR', 'WORLD', 'COLLECTION', 'OBJECT', 'MODIFIER', 'DATA']


def middle(place, scale):return (place[0]+place[1]/2)*g.unit(scale)


# Pixels from the top of the region to the middle of the button, read from screenshots at interface sizes 1 and 1.5.
@pytest.mark.parametrize('scale, tab, add, object_, mirror', [(1.0416667, 307, 56, 173, 198), (1.5694444, 447, 81, 249, 286)])
def test_places_match_blender(scale, tab, add, object_, mirror):
    near = lambda place, px:abs(middle(place, scale)-px) <= 6*scale
    assert near(g.tab(TABS), tab)
    assert near(g.ADD, add)
    assert near(g.setting([('BOOLEAN', True)], 0, 'object'), object_)
    assert near(g.setting([('MIRROR', True)], 0, 'mirror_object'), mirror)


def test_the_tab_moves_with_the_tabs_shown():
    assert g.tab(TABS)[0] > g.tab([t for t in TABS if t != 'COMPOSITOR'])[0]
    assert g.tab(['TOOL', 'SCENE']) is None                 # nothing selected: no wrench tab


def test_a_modifier_below_others():
    one = g.setting([('BOOLEAN', True)], 0, 'object')[0]
    assert g.setting([('BOOLEAN', True), ('BOOLEAN', True)], 1, 'object')[0] == pytest.approx(one+169/g.unit(1.0416667), abs=.01)
    assert g.setting([('BOOLEAN', False), ('BOOLEAN', True)], 1, 'object')[0] == pytest.approx(one+28/g.unit(1.0416667), abs=.01)


def test_unknown_places_are_not_guessed():
    assert g.setting([('WAVE', True), ('BOOLEAN', True)], 1, 'object') is None
    assert g.setting([('BOOLEAN', True)], 0, 'solver') is None
    assert g.setting([], 0, 'object') is None


def test_tabs_are_read_from_blenders_refusal():
    text = 'bpy_struct: item.attr = val: enum "" not found in (\'TOOL\', \'VIEW_LAYER\', \'MODIFIER\')'
    assert g.tabs_from_error(text) == ['TOOL', 'VIEW_LAYER', 'MODIFIER']


def test_the_small_arrow_of_constant_offset():
    shut = [[0]*7, [0, 0, 1, 0, 0, 0, 0], [0, 0, 0, 1, 0, 0, 0], [0, 0, 0, 0, 1, 0, 0], [0, 0, 0, 1, 0, 0, 0], [0, 0, 1, 0, 0, 0, 0], [0]*7]
    assert g.is_open(shut) is False
    assert g.is_open([list(r) for r in zip(*shut)]) is True
    assert g.is_open([[0]*7]*7) is None
    stack = [('ARRAY', True), ('ARRAY', True)]
    assert g.setting(stack, 1, 'use_constant_offset', {0})[0] == pytest.approx(g.setting(stack, 1, 'use_constant_offset')[0]+g.OFFSET)


@pytest.mark.parametrize('scale, pixel, size', [(1.0416667, 1, 169), (1.5555556, 1, 242), (2.0833333, 2, 338)])
def test_the_eighteenth_modifier_is_still_found(scale, pixel, size):
    # Radial engine: the crankcase has 18 Booleans. Sizes measured in Blender; at 2 as on a Mac.
    row = lambda i: g.setting([('BOOLEAN', True)]*18, i, 'object', ui=(scale, pixel))[0]*g.unit(scale, pixel)
    assert row(17)-row(0) == pytest.approx(17*size, abs=10)


def test_a_folded_modifier_is_opened_first():
    top, high = g.setting([('BOOLEAN', False)], 0, 'object')
    assert (top+high/2)*g.unit(1.0416667) == pytest.approx(90, abs=3)
