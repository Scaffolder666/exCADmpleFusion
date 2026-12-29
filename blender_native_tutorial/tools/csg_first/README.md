# CSG first: from a STEP part to simple shapes that are added and cut

From 2026-12-29 the Studio's STEP upload uses it (service `/blend?name=….step`, see "From STEP to a lesson"). Every upload is computed anew; no results are kept.

The idea (suggested by the advisor): first break the part into simple shapes that are added and cut, then make the order of steps.
The search follows the description in ABRA-CAD (arXiv 2611.37420, section 3.3); its code was not found, so this is our own version of the search, without its trained network.

1. Read shapes from the faces: an outline pushed to another face, cylinders, cones, turned sections, an outline turned part of the way (bent pipes).
2. Try additions and cuts on points inside and outside the part (beam search).
3. Rebuild the best one with a CAD kernel; where it is wrong, add points and search again.
4. Rounded edges are taken off first and put back at the end.

A shape that reaches outside the part may only cut, never add.

## Result on the 132 parts of `../feature_probe` (25 s search limit, no AI)

| | Exact before (both older methods, in Blender) | Exact now, CAD kernel | Exact now, built in Blender |
|---|---|---|---|
| all | 60 / 132 | 95 / 132 | 83 / 132 |
| real | 54 / 97 | 81 / 97 | 71 / 97 |
| V8 | 6 / 28 | 12 / 28 | 10 / 28 |
| spider | 0 / 7 | 2 / 7 | 2 / 7 |

Older methods and this one together: 91 / 132 exact in Blender.
Exact = surface at most 0.5 % of the part's size away and volume within 1 %, the same limits as before.

## From STEP to a lesson

`step_to_blend.py` splits the file into its solids and runs `csgfirst.py` on each. If a learner can make every piece, that is written as `.shapes`, in the order it is made. `to_blend.py` makes the pieces in Blender with the same tools and records them, and the result goes the way of any recorded .blend.

- Boxes and cylinders are drawn as such. Any other outline: a plane made into one point, the point pulled from corner to corner (E), filled (F), pulled up (E). Rounded corners are drawn sharp and rounded afterwards with Bevel.
- Something round with steps in it: half the outline is drawn beside its axis, and the Screw modifier turns it all the way round. It is drawn where the part belongs, along the world axis it is turned round; only for a slanted axis upright, and then turned. A part that is one such outline is made this way when that takes fewer actions than stacking cylinders. Checked: S_119123, S_36088, R_37619, R_43928, 5 to 46 of 6000 points wrong. R_45422 becomes a lesson, but its shape was not checked: the checking script did not finish.
- Checked on 14 parts with outlines (6000 points each, in or out compared with the STEP): 0 to 110 points wrong, 12 of the 14 at 33 or fewer. The lessons rebuild their .blend without a difference. Lengths: 8 to 343 steps; the long ones are too long to teach as they are.
- Not made yet: outlines with a curved side that is neither a line nor a circle, half outlines with a curved side, bent pieces, large engine parts. The Studio then says that the shape cannot be turned into steps yet.
- Rounded edges left out by the search are not put back; the Studio says so.

## Compared with others' programs, on the same 132 parts

- GEOUNED (from faces to cuts): finished 120, 114 with the right volume. It only cuts blocks, which nobody would model that way.
- InverseCSG (Du et al. 2018): tried on 17 parts, solved 4; the others ran out of time or stopped with errors.

## Limits

- Not a held-out test: the first run (90 exact in the kernel) showed bent pipes and cones as gaps, and these were then added.
- "Built in Blender" in the table = the found shapes joined and cut with Boolean modifiers in a script, not a lesson.
- In the Blender build the rounded edges are not put back yet; 7 of the 12 parts that got worse there have them.
- The order is the one that fits best, not the designer's own. Nobody has judged yet whether it is a good order to teach.
- Fails: free-form surfaces (branching pipes), gears, the large engine parts (block, cylinder heads, carburetor, crankshaft, connecting rod). The piston is close in the kernel, not in Blender.

## Run

    python csgfirst.py part.step out.json 25          # needs cadquery, numpy, matplotlib
    python grade.py part.step out.json                # independent check
    blender -b --python inblender.py -- <result folder> <out.json> <original meshes .json> part ...
