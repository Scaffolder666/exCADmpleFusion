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
