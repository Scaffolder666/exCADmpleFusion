# CSG first: from a STEP part to simple shapes that are added and cut

Trial of 2026-12-29. Not connected to the Studio or the player.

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

## Limits

- Not a held-out test: the first run (90 exact in the kernel) showed bent pipes and cones as gaps, and these were then added.
- "Built in Blender" = the found shapes joined and cut with Boolean modifiers in a script. It is not a lesson, and nobody clicked through it.
- In the Blender build the rounded edges are not put back yet; 7 of the 12 parts that got worse there have them.
- The order is the one that fits best, not the designer's own. Nobody has judged yet whether it is a good order to teach.
- Fails: free-form surfaces (branching pipes), gears, the large engine parts (block, cylinder heads, carburetor, crankshaft, connecting rod). The piston is close in the kernel, not in Blender.

## Run

    python csgfirst.py part.step out.json 25          # needs cadquery, numpy, matplotlib
    python grade.py part.step out.json                # independent check
    blender -b --python inblender.py -- <result folder> <out.json> <original meshes .json> part ...
