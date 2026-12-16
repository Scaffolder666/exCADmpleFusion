"""Run with pytest from an environment containing CadQuery and native_tutorial."""
import math
import cadquery as cq
import pytest
from native_tutorial.tutorial.generation.feature_recon import recognise_hybrid_planar

@pytest.mark.parametrize("angle", [0, 23, 67])
def test_shaft_flat(tmp_path, angle):
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    cutter = (cq.Workplane("XY").box(10, 30, 40)
              .translate((13, 0, 15)).rotate((0, 0, 0), (0, 0, 1), angle))
    target = shaft.cut(cutter)
    path = str(tmp_path / "shaft.step")
    cq.exporters.export(target, path)
    lesson, solid, frame, info = recognise_hybrid_planar(path)
    assert info["kernel_miss"] <= .001
    assert info["planar_cuts"] >= 1
    assert any(s["operator"] == "mesh.spin" for s in lesson["steps"])
    assert lesson["steps"][-1]["operator"] == "mesh.bisect"
    assert math.isclose(solid.Volume(), target.val().Volume(), rel_tol=1e-6)

def test_plain_cylinder_is_not_hybrid(tmp_path):
    path = str(tmp_path / "plain.step")
    cq.exporters.export(cq.Workplane("XY").circle(10).extrude(30), path)
    with pytest.raises(ValueError):
        recognise_hybrid_planar(path)


# Added during validation (2026-12-16): holes, several flats, flat plus hole.
from native_tutorial.tutorial.generation.feature_recon import recognise_hybrid


def _export(tmp_path, shape, name):
    path = str(tmp_path / f"{name}.step")
    cq.exporters.export(shape, path)
    return path


def _ops(lesson):
    return [s["operator"] for s in lesson["steps"]]


@pytest.mark.xfail(strict=True, reason="structural: the revolve section is cut from the finished part; "
                   "a hole through the axis notches every section, so it touches the axis twice")
def test_shaft_cross_hole(tmp_path):
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    hole = cq.Workplane("YZ").center(0, 15).circle(3).extrude(30, both=True)
    path = _export(tmp_path, shaft.cut(hole), "cross_hole")
    lesson, _, _, info = recognise_hybrid(path)
    assert info["cylindrical_cuts"] >= 1 and info["kernel_miss"] <= .001
    assert "mesh.primitive_cylinder_add" in _ops(lesson)
    assert "mesh.intersect_boolean" in _ops(lesson)


def test_shaft_cross_hole_needs_holes_enabled(tmp_path):
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    hole = cq.Workplane("YZ").center(0, 15).circle(3).extrude(30, both=True)
    path = _export(tmp_path, shaft.cut(hole), "cross_hole_off")
    with pytest.raises(ValueError):
        recognise_hybrid_planar(path)


def test_double_d_two_flats(tmp_path):
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    target = (shaft.cut(cq.Workplane("XY").box(10, 30, 40).translate((13, 0, 15)))
                   .cut(cq.Workplane("XY").box(10, 30, 40).translate((-13, 0, 15))))
    path = _export(tmp_path, target, "double_d")
    lesson, _, _, info = recognise_hybrid_planar(path)
    assert info["planar_cuts"] == 2 and info["kernel_miss"] <= .001
    assert _ops(lesson).count("mesh.bisect") == 2


@pytest.mark.xfail(strict=True, reason="same structural limit: the hole crosses the axis")
def test_flat_plus_cross_hole(tmp_path):
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    flat = cq.Workplane("XY").box(10, 30, 40).translate((13, 0, 15))
    hole = cq.Workplane("XZ").center(0, 15).circle(3).extrude(30, both=True)
    path = _export(tmp_path, shaft.cut(flat).cut(hole), "flat_hole")
    lesson, _, _, info = recognise_hybrid(path)
    assert info["planar_cuts"] >= 1 and info["cylindrical_cuts"] >= 1
    assert info["kernel_miss"] <= .001


def test_partial_length_flat_is_rejected(tmp_path):
    # A flat over only part of the length cannot be one infinite Bisect.
    shaft = cq.Workplane("XY").circle(10).extrude(30)
    target = shaft.cut(cq.Workplane("XY").box(10, 30, 10).translate((13, 0, 25)))
    path = _export(tmp_path, target, "partial_flat")
    with pytest.raises(ValueError):
        recognise_hybrid_planar(path)


def _flange_with_bolt_holes():
    flange = (cq.Workplane("XZ").moveTo(5, 0).lineTo(30, 0).lineTo(30, 6).lineTo(12, 6)
              .lineTo(12, 20).lineTo(5, 20).close().revolve(360, (0, 0, 0), (0, 1, 0)))
    holes = cq.Workplane("XY").polarArray(21, 0, 360, 4).circle(2.5).extrude(10)
    return flange, holes


def test_flange_bolt_holes(tmp_path):
    flange, holes = _flange_with_bolt_holes()
    path = _export(tmp_path, flange.cut(holes), "flange_holes")
    lesson, _, _, info = recognise_hybrid(path)
    assert info["cylindrical_cuts"] == 4 and info["kernel_miss"] <= .001
    assert _ops(lesson).count("mesh.primitive_cylinder_add") == 4


def test_flange_bolt_holes_and_flat(tmp_path):
    flange, holes = _flange_with_bolt_holes()
    flat = cq.Workplane("XY").box(20, 80, 20).translate((37, 0, 3))
    path = _export(tmp_path, flange.cut(holes).cut(flat), "flange_holes_flat")
    lesson, _, _, info = recognise_hybrid(path)
    assert info["planar_cuts"] >= 1 and info["cylindrical_cuts"] == 4
    assert info["kernel_miss"] <= .001
