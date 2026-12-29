## This program is a lesson: the way it is built matters as much as the shape

A beginner will rebuild the part by hand, one feature of your program after another.
A program with the right shape that a person could not follow is not finished.

1. **Begin with the plain body**: one disc, block or revolved half profile, without teeth, holes or slots.
2. **Never draw a repeated thing more than once.** Teeth, lobes, spokes, ribs, grooves and holes that come
   back at equal angles are ONE feature with `--pattern "N@AXIS"`. Do not take a section ring that runs
   round all the teeth as an outline. For teeth, the body is a disc as large as the foot of the teeth, and
   one tooth is a small outline added to it, reaching a little into the disc, with `--pattern`. If the
   gaps are simpler than the teeth, the body is a disc as large as the tips and one gap is cut, with `--pattern`.
3. **An outline has at most 12 corners or arcs.** More than that means it holds a repeated thing or several
   features: split it. Name single
   primitives in `--use` (they close themselves), an array (P0), or cut one tooth out with `--split` and `--keep`.
   The core of `section --meridian` is the body with the teeth gone: revolve it for the body.
4. A circle that the mesh shows as a polygon is a circle: use `--op hole` or a circular profile.
5. Order: body, then what is added to it, then what is cut from it. Large before small.
6. Small fillets and chamfers come last, and may be left out.
7. A residual below 2 % of the volume is good enough when a closer fit would break rules 1 to 5. Then reply DONE.

**How to make a wheel with teeth so that a person can follow** (P is `run/reconstruction.py`):

    a) `section part.stl` across the axis at a level inside the teeth. Its `grouped:` line gives how many teeth
       and the point the axis goes through.
    b) `sketch part.stl --meridian <axis> --use R0 --op revolve --emit P --check`: the plain body as large as the tips.
    c) `residual part.stl --built P --export run/res.stl`: every gap between two teeth is now an EXTRA body.
    d) `section run/res.stl` at the same level: find the ring of ONE gap at the rim (not a hole further in).
    e) `sketch run/res.stl --plane .. --at <one end of the teeth> --to <the other end> --use <that ring>
       --combine cut --base P --pattern "<count>@<axis>" --emit P --check`: one gap, copied round.
    f) holes: `sketch part.stl --op hole --use C0,C1,... --base P --emit P --check`; then other openings, each one cut.
    g) a hole that is not round (a bore with a key way, a slot): one cut with its ring from `section part.stl` in the MIDDLE of
       the part, `--at <middle> --to <one end> --both`. At a face it is often wider, from a small bevel, and cuts too much.
       Look at the ring's outline: a round hole with a corner in it has a key way, which has to be cut.

A DONE is refused while any outline has more than 14 sides.
