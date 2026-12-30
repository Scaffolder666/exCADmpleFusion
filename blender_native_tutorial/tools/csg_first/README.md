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

`step_to_blend.py` splits the file into its solids. Equal ones (`same.py`: the same shape turned, moved or mirrored) are worked out once and taught once; the others are copies (Shift+D, mirror, Rotate). It runs `csgfirst.py` on each different part (30 s, then twice more for 90 s with other test points if it is less than 99 % the same). There is no limit on the number of parts.
A part that stays under 99 % after the first 30 s, or has more than 60 sides to draw, also goes through `layers.py`: it is sliced between its flat levels, each slice is an outline that is pulled up, neighbours with the same outline are one, then pockets and holes are cut. Small rounded edges and raised letters are left out. The result is taken if it is closer, or about as close (two points) with less to draw; from 95 % on there is no further search. ABRA-CAD has the same idea as its fallback for meshes ("section stack"); this is our own version, with the holes from the side added.
A part that comes less than 90 % close is not taught: it stands there finished, in blue, in the Studio and in the player.
`teeth.py`: an outline with the same tooth all the way round becomes a cylinder and one tooth that is copied round it.
`repeats.py`: three or more equal shapes at equal distances become one, copied in a row and in rows (Array), or round a centre (Spin). A cut of 50 or more copies comes last, because Blender works it out again after every change to the part.
`understand.py`: how would a person make this? All parts of the file go to the AI in one question, as a list of shapes in words and numbers. It gives back an order and a name for each shape ("Screw holes"). It takes nothing apart and changes no shape. An answer that leaves something out, cuts before the piece is there, or makes the part less like the original is not used. About $0.006 for the spider robot.

Of a file with several parts, each taught part becomes one object: its modifiers are applied and its pieces joined, so that it can be copied. If a learner can make every piece, that is written as `.shapes`, in the order it is made. `to_blend.py` makes the pieces in Blender with the same tools and records them, and the result goes the way of any recorded .blend.

- Boxes and cylinders are drawn as such. Any other outline: a plane made into one point, the point pulled from corner to corner (E), filled (F), pulled up (E). Rounded corners are drawn sharp and rounded afterwards with Bevel.
- Something round with steps in it: half the outline is drawn beside its axis, and the Screw modifier turns it all the way round. It is drawn where the part belongs, along the world axis it is turned round; only for a slanted axis upright, and then turned. A part that is one such outline is made this way when that takes fewer actions than stacking cylinders. Checked: S_119123, S_36088, R_37619, R_43928, 5 to 46 of 6000 points wrong. R_45422 becomes a lesson, but its shape was not checked: the checking script did not finish.
- Checked on 14 parts with outlines (6000 points each, in or out compared with the STEP): 0 to 110 points wrong, 12 of the 14 at 33 or fewer. The lessons rebuild their .blend without a difference. Lengths: 8 to 343 steps; the long ones are too long to teach as they are.
- Not made yet: outlines with a curved side that is neither a line nor a circle, half outlines with a curved side, bent pieces, large engine parts. If there is nothing else in the file, the Studio says that the shape cannot be turned into steps yet.
- Rounded edges left out by the search are not put back; the Studio says so.

Spider robot, run locally on 2026-12-30 (4 minutes): all 7 different parts are made, before that 6, and at first 3. Volume shared with the original: body .975 (14 shapes), foot .987 (4), battery .985 (1), servo .997 (11), thigh .999 (17), horn .997 (10).
The top plate has 217 holes: 218 shapes became 7, .996. This number is about volume: a small missing hole hardly changes it.

### Parts it was not made for

The numbers in `step_to_blend.py` and `layers.py` were chosen while looking at the spider. So the same code was run, without a change, on 64 parts of other people's models: FreeCAD's public parts library, drawn at random, at most two files a folder, one solid a file (2026-12-30, 30 s search, no second search).

| | Taught (90 % or more the same, at most 40 shapes) |
|---|---|
| Search only | 44 / 64 |
| Search, then `layers.py` | 55 / 64 |
| The same with `repeats.py`, no limit on the number of shapes | 56 / 64 |

No part was lost. The new ones just above 90 % (key, can, pipe fitting) can be recognized; slanted sides, threads and rounded edges are missing or become steps. Not taught: bent pipes, cut stones, a cup, a crystal, a camera case, and the like. Shapes were compared, not built in Blender. `repeats.py` found copies in 9 of the parts (a heat sink went from 96 sides to draw to 40). The AI's order was asked for 43 parts and could be used for all of them; in a run before it broke a rule for 7 of 41.

## Harder parts: CADMAGEDDON writes the program

CADMAGEDDON (arXiv 2611.22563, github.com/kulibinai/cadmageddon, MIT) turns a mesh of one part into a CadQuery program; an AI chooses, its geometry tools measure. We use it unchanged except for two additions: `teaching_rules.md` at the end of its prompt (plain body first, one gap, copy it round), and a refusal of "done" while one outline has more than 14 sides. The AI was a cheap one, not the one used in the paper.

`program_to_shapes.py` turns that program into `.shapes`, with outlines reduced to the corners a person would draw, and `to_blend.py` makes it with Spin for copies round an axis.

| One part each, not the whole benchmark | Program, overlap with the original | Built in Blender | Steps |
|---|---|---|---|
| MCB, gear with 24 teeth | 0.98 | 0.98 | 35 |
| CADENA-Bench, sprocket with 15 teeth and key slot | 0.96 | 0.96 | 36 |

Without the two additions the overlap was 1.00 and 0.99, but all teeth were one outline of over 100 sides, which nobody would draw. The sprocket's run stopped at its money limit ($0.30); its last version was used, which has the key slot but leaves slightly more unfilled than the one before.

This was used by the service on 2026-12-29 and is not any more (user decision, the same day). `ai_program.py` is kept for experiments.

While it was in the service, a STEP body went to the AI when our own search does not come close enough, or finds only an outline with more than
24 sides. One such body in a file, for now. The run ends as soon as the program can be taught, has the right number of holes and leaves at most 2.5 %. and has looked once more for a forgotten hole or slot. Of all versions that are about as close as the closest one, the last is taken: a key way is a tiny part of the volume. The result is compared
with the original; under 90 % overlap it is refused, and the Studio shows the number. Nothing said is shortened on
the way (`KEEP_REASONING`, `--keep-outputs`), so that repeated words cost a tenth.

## Compared with others' programs, on the same 132 parts

- GEOUNED (from faces to cuts): finished 120, 114 with the right volume. It only cuts blocks, which nobody would model that way.
- InverseCSG (Du et al. 2018): tried on 17 parts, solved 4; the others ran out of time or stopped with errors.
- InverseCSG on the 28 V8 parts (2026-12-29, 5 minutes a part, eps 0.01): 6 right (overlap 0.98 or more: V05, V06, V19, V21, V38, V40), all of them straight round bars or tubes and one flat plate. 18 ran out of time or ended with a wrong piece.
  4 were not accepted: V25 and V02 have more than one closed surface; V01 and V03 have meshes with gaps, which is our input and not its fault. Ours on the same parts: 12 exact, 2 close.
- CADMAGEDDON on the 14 V8 parts that our search does not get (2026-12-29, the cheap AI, $0.30 a part, 30 calls, with our teaching rules): 1 came close, the valve with its spring (V24, 0.97, for $0.05; our 20-minute limit ended the run). The spring is a sweep, which cannot be taught yet.
  Best of the others: bevel gear 0.88, connecting rod 0.67, crankshaft 0.46, one pipe 0.04; five had no program yet when the money limit stopped them. One of these, the pipe V12, was run again with $1: it used its 30 calls ($0.49) and reached 0.45.
  Rotor, carburetor, one cylinder head and the block were stopped by us before they were done, to save money. The paper spends $1.05 a part on its hardest set, so this is a result for our limits, not for the method.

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
