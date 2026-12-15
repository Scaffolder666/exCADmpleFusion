"""Capability benchmark parts for decompose.py (STEP B-rep -> native Blender steps).

Each part isolates one geometry or feature type, from plain prisms to freeform
surfaces, so the benchmark shows which geometry the computed (no-AI)
decomposition can rebuild. Run with the CAD Python (cadquery/OCP):

  python gen_parts.py OUT_DIR

Writes OUT_DIR/<name>.step and OUT_DIR/parts.json (name, category, description).
All sizes in mm.
"""
import json
import math
import sys
from pathlib import Path

import cadquery as cq

PARTS = []


def part(name, category, description):
    def deco(fn):
        PARTS.append((name, category, description, fn))
        return fn
    return deco


W = cq.Workplane

# --- A. Axis-aligned prisms ------------------------------------------------------

@part('A01_box', 'A axis-aligned prisms', 'Plain box')
def _():
    return W().box(60, 40, 20)


@part('A02_L_bracket', 'A axis-aligned prisms', 'L bracket (two boxes)')
def _():
    return W().box(60, 40, 10).union(W().box(10, 40, 40).translate((-25, 0, 15)))


@part('A03_tray_equal_walls', 'A axis-aligned prisms', 'Open tray, equal 5 mm walls')
def _():
    return W().box(60, 40, 20).faces('>Z').workplane().rect(50, 30).cutBlind(-15)


@part('A04_offset_pocket', 'A axis-aligned prisms', 'Blind pocket off centre (unequal walls)')
def _():
    return W().box(60, 40, 20).faces('>Z').workplane().center(10, 5).rect(20, 20).cutBlind(-10)


@part('A05_through_rect_hole', 'A axis-aligned prisms', 'Rectangular through hole')
def _():
    return W().box(60, 40, 10).faces('>Z').workplane().rect(20, 10).cutThruAll()


@part('A06_rect_boss', 'A axis-aligned prisms', 'Rectangular boss on top')
def _():
    return W().box(60, 40, 10).union(W().box(20, 20, 10).translate((0, 0, 10)))


@part('A07_channel', 'A axis-aligned prisms', 'Open channel across the top')
def _():
    return W().box(60, 40, 20).cut(W().box(60, 10, 10).translate((0, 0, 5)))


@part('A08_cross_channels', 'A axis-aligned prisms', 'Two crossing channels (interacting features)')
def _():
    return (W().box(60, 60, 20).cut(W().box(60, 10, 10).translate((0, 0, 5)))
            .cut(W().box(10, 60, 10).translate((0, 0, 5))))


@part('A09_steps_stair', 'A axis-aligned prisms', 'Three-step staircase')
def _():
    s = W().box(60, 30, 10)
    s = s.union(W().box(40, 30, 10).translate((10, 0, 10)))
    return s.union(W().box(20, 30, 10).translate((20, 0, 20)))


# --- B. Inclined planes -----------------------------------------------------------

@part('B01_wedge', 'B inclined planes', 'Sloped top (wedge)')
def _():
    return W('XZ').polyline([(0, 0), (60, 0), (60, 10), (0, 30)]).close().extrude(40)


@part('B02_chamfer_top', 'B inclined planes', 'Chamfer on the top edges')
def _():
    return W().box(60, 40, 20).edges('>Z').chamfer(3)


@part('B03_rotated_box', 'B inclined planes', 'Box rotated 30 deg about Z')
def _():
    return W().box(60, 20, 10).rotate((0, 0, 0), (0, 0, 1), 30)


@part('B04_leaning_wall', 'B inclined planes', 'Base with a wall leaning back 15 deg')
def _():
    wall = W().box(60, 6, 60).translate((0, 0, 30)).rotate((0, 0, 0), (1, 0, 0), -15)
    return W().box(60, 50, 6).translate((0, 8, 0)).union(wall)


@part('B05_hexagon_prism', 'B inclined planes', 'Hexagonal prism')
def _():
    return W().polygon(6, 40).extrude(15)


@part('B06_triangular_gusset', 'B inclined planes', 'L bracket with a triangular rib')
def _():
    base = W().box(60, 40, 6).union(W().box(6, 40, 40).translate((-27, 0, 17)))
    rib = W('XZ').polyline([(-24, 3), (10, 3), (-24, 37)]).close().extrude(3).translate((0, 1.5, 0))
    return base.union(rib)


# --- C. Holes and rotational features ---------------------------------------------

@part('C01_cylinder', 'C rotational', 'Cylinder')
def _():
    return W().circle(15).extrude(30)


@part('C02_stepped_shaft', 'C rotational', 'Stepped shaft (coaxial cylinders)')
def _():
    return W().circle(15).extrude(10).faces('>Z').workplane().circle(10).extrude(20).faces('>Z').workplane().circle(5).extrude(15)


@part('C03_hole_pattern', 'C rotational', 'Plate with 4 through holes')
def _():
    return W().box(60, 40, 6).faces('>Z').workplane().rect(44, 24, forConstruction=True).vertices().hole(6)


@part('C04_cbore_csk', 'C rotational', 'Counterbore and countersink')
def _():
    p = W().box(60, 30, 10).faces('>Z').workplane()
    return p.pushPoints([(-15, 0)]).cboreHole(6, 11, 4).faces('>Z').workplane().pushPoints([(15, 0)]).cskHole(6, 12, 90)


@part('C05_slot', 'C rotational', 'Rounded through slot')
def _():
    return W().box(60, 30, 6).faces('>Z').workplane().slot2D(30, 8).cutThruAll()


@part('C06_inclined_hole', 'C rotational', 'Hole drilled at 30 deg')
def _():
    drill = W().circle(3).extrude(60).translate((0, 0, -30)).rotate((0, 0, 0), (1, 0, 0), 30)
    return W().box(60, 40, 10).cut(drill)


@part('C07_side_hole', 'C rotational', 'Horizontal hole through the side')
def _():
    return W().box(60, 40, 20).cut(W('YZ').circle(4).extrude(60).translate((-30, 0, 0)))


@part('C08_cyl_boss_on_box', 'C rotational', 'Cylindrical boss on a box')
def _():
    return W().box(60, 40, 10).union(W().circle(8).extrude(15).translate((15, 0, 5)))


@part('C09_blind_hole', 'C rotational', 'Blind hole with a flat bottom')
def _():
    return W().box(40, 40, 20).faces('>Z').workplane().hole(10, 12)


# --- D. Edge blends ----------------------------------------------------------------

@part('D01_vertical_fillets', 'D blends', 'Fillets on the 4 vertical edges')
def _():
    return W().box(60, 40, 10).edges('|Z').fillet(5)


@part('D02_all_edges_fillet', 'D blends', 'Fillet on every edge (rounded corners meet)')
def _():
    return W().box(60, 40, 20).edges().fillet(3)


@part('D03_circular_edge_fillet', 'D blends', 'Fillet on a circular edge')
def _():
    return W().circle(15).extrude(30).faces('>Z').edges().fillet(4)


@part('D04_pocket_inner_fillets', 'D blends', 'Pocket with rounded inner corners')
def _():
    return W().box(60, 40, 20).cut(W().box(30, 20, 10).edges('|Z').fillet(4).translate((0, 0, 5)))


@part('D05_big_round_corners', 'D blends', 'Plate with large round corners (r = 1/3 width)')
def _():
    return W().box(60, 40, 6).edges('|Z').fillet(19)


@part('D06_fillet_chamfer_mix', 'D blends', 'Fillets on vertical edges, chamfer on the top')
def _():
    return W().box(60, 40, 20).edges('|Z').fillet(5).edges('>Z').chamfer(2)


@part('D07_variable_size_fillets', 'D blends', 'Two different fillet radii')
def _():
    return W().box(60, 40, 20).edges('|Z and >X').fillet(8).edges('|Z and <X').fillet(3)


# --- E. Curved profiles and freeform -------------------------------------------------

@part('E01_arc_profile', 'E curved / freeform', 'Plate with one arched side')
def _():
    return W().moveTo(-30, -20).lineTo(30, -20).lineTo(30, 10).threePointArc((0, 25), (-30, 10)).close().extrude(10)


@part('E02_spline_profile', 'E curved / freeform', 'Extruded spline outline')
def _():
    pts = [(-30, 0), (-15, 12), (0, 6), (15, 16), (30, 0)]
    return W().moveTo(-30, -15).lineTo(30, -15).lineTo(30, 0).spline(list(reversed(pts))[1:], includeCurrent=True).close().extrude(10)


@part('E03_dome', 'E curved / freeform', 'Box with a spherical dome')
def _():
    return W().box(40, 40, 10).union(W().sphere(15).translate((0, 0, 5)).cut(W().box(40, 40, 40).translate((0, 0, -15))))


@part('E04_torus_ring', 'E curved / freeform', 'Torus ring (revolved circle)')
def _():
    return W('XZ').center(20, 0).circle(5).revolve(360, (-20, 0, 0), (-20, 1, 0))


@part('E05_loft', 'E curved / freeform', 'Loft from a square to a circle')
def _():
    return W().rect(30, 30).workplane(offset=30).circle(10).loft()


@part('E06_sweep_pipe', 'E curved / freeform', 'Swept pipe along a bend')
def _():
    path = W('XZ').moveTo(0, 0).lineTo(0, 20).radiusArc((20, 40), 20).lineTo(40, 40)
    return W('XY').circle(4).sweep(path)


@part('E07_tapered_extrude', 'E curved / freeform', 'Tapered (draft) extrusion')
def _():
    return W().rect(40, 30).extrude(20, taper=10)


@part('E08_closed_shell', 'E curved / freeform', 'Hollow closed box (internal void)')
def _():
    return W().box(40, 30, 20).shell(-2)


@part('E09_cone', 'E curved / freeform', 'Cone frustum on a plate')
def _():
    return W().box(50, 50, 5).union(W().circle(15).workplane(offset=20).circle(6).loft().translate((0, 0, 2.5)))


# --- F. Realistic composites ---------------------------------------------------------

@part('F01_phone_stand', 'F composites', 'Phone stand: base, leaning back, front lip, cable notch, top round')
def _():
    base = W().box(80, 70, 6).translate((0, 10, 3))
    back = W().box(80, 6, 75).translate((0, 0, 37.5)).edges('>Z').fillet(2.5).rotate((0, 0, 0), (1, 0, 0), -18).translate((0, 30, 4))
    lip = W().box(80, 5, 12).translate((0, -22.5, 6))
    stand = base.union(back).union(lip)
    return stand.cut(W().box(14, 20, 30).translate((0, -20, 10)))


@part('F02_enclosure', 'F composites', 'Enclosure: tray, 4 screw bosses with holes, round outer corners')
def _():
    box = W().box(80, 60, 30).edges('|Z').fillet(6).faces('>Z').shell(-2.5)
    for x in (-30, 30):
        for y in (-20, 20):
            box = box.union(W().circle(4).extrude(24).translate((x, y, -12.5)))
            box = box.cut(W().circle(1.5).extrude(24).translate((x, y, -10)))
    return box


@part('F03_wall_hook', 'F composites', 'Wall hook: plate, two countersunk holes, curved hook')
def _():
    plate = W().box(30, 6, 60).faces('<Y').workplane().pushPoints([(0, 15), (0, -15)]).cskHole(4, 8, 90)
    hook = W('YZ').moveTo(0, -30).lineTo(25, -30).threePointArc((32, -22), (25, -15)).lineTo(20, -15).threePointArc((25, -22), (20, -25)).lineTo(0, -25).close().extrude(12).translate((-6, 0, 0))
    return plate.union(hook.translate((0, -3, 0)))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = Path(argv[0] if argv else 'parts')
    out.mkdir(parents=True, exist_ok=True)
    meta = []
    for name, category, description, fn in PARTS:
        try:
            shape = fn()
            solid = shape.val() if hasattr(shape, 'val') else shape
            if not solid.isValid():
                raise ValueError('invalid solid')
            cq.exporters.export(shape, str(out / f'{name}.step'))
            meta.append({'name': name, 'category': category, 'description': description,
                         'faces': len(solid.Faces()), 'volume_mm3': round(solid.Volume(), 2)})
            print(f'ok   {name}  faces={len(solid.Faces())}')
        except Exception as exc:     # a broken generator must not hide the rest
            meta.append({'name': name, 'category': category, 'description': description, 'error': str(exc)})
            print(f'FAIL {name}: {exc}')
    (out / 'parts.json').write_text(json.dumps(meta, indent=1), encoding='utf8')


if __name__ == '__main__':
    main()
