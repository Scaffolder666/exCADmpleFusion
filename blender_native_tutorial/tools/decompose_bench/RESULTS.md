# Decomposition capability benchmark — results (2026-12-15)

Computed (no-AI) pipeline: `decompose.py` → background-Blender compiler → final mesh
compared with the B-rep. 43 generated parts (`gen_parts.py`) + the repo bracket.
Grades: **exact** ≤0.5% max surface deviation (of the largest dimension) and ≤1% volume;
**close** ≤3% / ≤5%; **wrong** larger; **failed** = no rebuild. Cells show
(max deviation / volume error) when not exact. Two runs of the *same plans*: the solver
decompose ships (FLOAT, "Fast") and an override to EXACT.

| Part | What | FLOAT (shipped) | EXACT | Steps | Cause when not exact |
|---|---|---|---|---|---|
| A01_box | Plain box | exact | exact | 3 |  |
| A02_L_bracket | L bracket (two boxes) | exact | exact | 9 |  |
| A03_tray_equal_walls | Open tray, equal 5 mm walls | exact | exact | 5 |  |
| A04_offset_pocket | Blind pocket off centre (unequal walls) | exact | exact | 9 |  |
| A05_through_rect_hole | Rectangular through hole | exact | exact | 8 |  |
| A06_rect_boss | Rectangular boss on top | exact | exact | 15 |  |
| A07_channel | Open channel across the top | exact | exact | 9 |  |
| A08_cross_channels | Two crossing channels (interacting features) | wrong (16.7% / -18.7%) | exact | 33 | FLOAT Boolean on coplanar faces |
| A09_steps_stair | Three-step staircase | wrong (16.7% / +1.8%) | exact | 13 | FLOAT Boolean on coplanar faces |
| B01_wedge | Sloped top (wedge) | wrong (33.1% / -8.3%) | exact | 9 | FLOAT Boolean |
| B02_chamfer_top | Chamfer on the top edges | exact | exact | 4 |  |
| B03_rotated_box | Box rotated 30 deg about Z | wrong | exact | 31 | FLOAT Boolean |
| B04_leaning_wall | Base with a wall leaning back 15 deg | wrong (18.0% / +61.0%) | wrong (18.0% / +61.0%) | 25 | added inclined wall rebuilt wrong (not yet diagnosed) |
| B05_hexagon_prism | Hexagonal prism | wrong | exact | 31 | FLOAT Boolean |
| B06_triangular_gusset | L bracket with a triangular rib | wrong (27.6% / -7.1%) | exact | 16 | FLOAT Boolean |
| C01_cylinder | Cylinder | failed | failed | 123 | convex cylinder not used as base; box carving explodes past the 80-step cap |
| C02_stepped_shaft | Stepped shaft (coaxial cylinders) | failed | failed | 17 | plan removes all stock then adds cylinders; mesh empties |
| C03_hole_pattern | Plate with 4 through holes | exact | exact | 9 |  |
| C04_cbore_csk | Counterbore and countersink | close (1.5% / -0.3%) | close (1.5% / -0.3%) | 14 | countersink cone approximated |
| C05_slot | Rounded through slot | exact | exact | 8 |  |
| C06_inclined_hole | Hole drilled at 30 deg | exact | exact | 5 |  |
| C07_side_hole | Horizontal hole through the side | exact | exact | 5 |  |
| C08_cyl_boss_on_box | Cylindrical boss on a box | exact | exact | 12 |  |
| C09_blind_hole | Blind hole with a flat bottom | exact | exact | 5 |  |
| D01_vertical_fillets | Fillets on the 4 vertical edges | exact | exact | 4 |  |
| D02_all_edges_fillet | Fillet on every edge (rounded corners meet) | failed | failed | 29 | rounded box: carving unresolved, mesh empties |
| D03_circular_edge_fillet | Fillet on a circular edge | failed | failed | 123 | fillet on circular edge: >80 steps |
| D04_pocket_inner_fillets | Pocket with rounded inner corners | exact | exact | 10 |  |
| D05_big_round_corners | Plate with large round corners (r = 1/3 width) | failed | failed | 123 | large round corners: >80 steps |
| D06_fillet_chamfer_mix | Fillets on vertical edges, chamfer on the top | failed | failed | 101 | fillet+chamfer mix: >80 steps |
| D07_variable_size_fillets | Two different fillet radii | exact | exact | 5 |  |
| E01_arc_profile | Plate with one arched side | wrong (19.6% / -43.2%) | wrong (23.2% / -28.8%) | 63 | curved profile: boxes cannot match |
| E02_spline_profile | Extruded spline outline | wrong (30.0% / -32.3%) | wrong (29.0% / -41.2%) | 33 | spline: boxes cannot match |
| E03_dome | Box with a spherical dome | wrong (51.6% / -27.2%) | wrong (37.4% / -30.1%) | 33 | dome: boxes cannot match |
| E04_torus_ring | Torus ring (revolved circle) | failed | failed | 28 | torus: mesh empties |
| E05_loft | Loft from a square to a circle | failed | failed | 28 | loft: mesh empties |
| E06_sweep_pipe | Swept pipe along a bend | failed | failed | 141 | sweep: >80 steps |
| E07_tapered_extrude | Tapered (draft) extrusion | failed | failed | 16 | tapered extrude: mesh empties |
| E08_closed_shell | Hollow closed box (internal void) | failed | failed | — | internal void crashes decompose |
| E09_cone | Cone frustum on a plate | exact | exact | 11 |  |
| F01_phone_stand | Phone stand: base, leaning back, front lip, cable notch, top round | wrong (65.4% / -35.7%) | wrong (65.3% / -36.8%) | 56 | leaning back + round: unresolved region |
| F02_enclosure | Enclosure: tray, 4 screw bosses with holes, round outer corners | exact | exact | 18 |  |
| F03_wall_hook | Wall hook: plate, two countersunk holes, curved hook | wrong (11.6% / +13.9%) | wrong (43.4% / -17.1%) | 47 | hook curve: unresolved region |
| F04_repo_bracket | repo sample bracket | exact | exact | 14 |  |

**FLOAT totals:** close 1, exact 20, failed 11, wrong 12

**EXACT totals:** close 1, exact 26, failed 11, wrong 6
