# Phone Stand: Teaching Design

## Purpose

This is an authored teaching example for the existing Phone Stand walkthrough. It makes the shared model useful as a learning resource by explaining how to reconstruct its geometry in Blender and why its form reflects a particular use and fabrication assumption.

The tutorial does not claim to recover the original designer's real modeling history. It presents an explicit, reviewable path from a shared mesh to an editable construction lesson. Each explanation is attributed to the authored example. The assumed process is an upright, one-piece FDM print; the model's Blender dimensions are teaching values, not verified product dimensions.

The immediate learner is a Blender novice. The sequence should help them perform the operations, understand what each operation changes, and connect the change to a design or fabrication consequence. These are distinct learning targets. A learner can know which keys to press without understanding why a cable route is open, and can understand the design rationale without yet knowing where a Blender command lives.

## Teaching model

Every step has three layers:

1. **Software fluency:** recognize the mode, selection, tool, menu or shortcut, parameters, and confirmation action.
2. **Geometric construction:** see which face, edge, or component changes and how it contributes to the stand.
3. **Design and fabrication context:** connect the change to phone support, viewing angle, handling, clearance, cable access, or the assumed print orientation.

The first two layers answer “what do I do, and what changes?” The third answers “why is this feature here, and what should I check before reusing it?” The tutorial should not make a fabrication claim stronger than the available model and assumptions support.

A step follows a teacher-like rhythm: establish the goal; show the relevant part; demonstrate the command and its location; state the value and expected result; give the learner a turn; then reconnect the result to the design decision. For operations with several independent UI actions, the novice path pauses after each action. For familiar learners, the adaptive player may join routine actions into a setup turn and keep the consequential design operation as its own turn.

## Opening

**Overview shown before modeling**

> Build a one-piece FDM phone stand from Blender's default cube. Learn how each cut and extrusion creates the base, viewing angle, retaining lip, and open cable route.

The opening sets a concrete model, process assumption, and construction arc. It should prepare learners to follow the geometry without explaining every decision before they can see it. The support chapter introduces the one-piece assumption; later chapters attach each feature to a specific trade-off.

## Authored lesson plan

| Step | What the teacher demonstrates | What a novice practices | Why this change matters | Read-only success cue |
| --- | --- | --- | --- | --- |
| 1. Make a wide, low base | In Edit Mode, select the cube and scale X to 1.65, Y to 1.15, and Z to 0.12. Say which axis each key constrains. | `A`; then `S`, axis, value, `Enter` for X, Y, and Z. | A broad, low footprint can help resist tipping and gives the print a flat bed-contact region. Actual stability still depends on phone mass, dimensions, contact and setup. | Compare the learner's shape with the teacher's traced base; invite a stability check with the actual phone. |
| 2. Separate the rear support face | Show the Loop Cut preview on a side edge running front to back. Click once to begin, slide toward the back, and click again. | `Ctrl+R`, choose the correctly oriented side edge, then place one loop near the rear. | The default cube top is one face. The cut makes a rear strip that can rise while the front remains a base. | Show the resulting two top regions; the cut should leave a rear strip and a larger front area. |
| 3. Grow the rear support | Select the rear top face and extrude upward by 2.4. Point to the face before showing the command. | Select the rear face, then `E`, `Z`, `2.4`, `Enter`. | Growing the wall from the base keeps one continuous mesh and avoids a separate joining step. It does not establish print strength by itself. | The teacher highlights the wall; prompt a visual wall-thickness check. |
| 4. Lean the support back | Move only the wall's top face toward positive Y by 0.32; leave the foot and base fixed. | Select the support's top face, then `G`, `Y`, `0.32`, `Enter`. | The top shift sets a viewing angle. It is about 8 degrees in this model; inspect actual layer support in the slicer. | Compare the new silhouette and show the overhang schematic as optional deeper context. |
| 5. Soften the exposed upper edge | Select the upper contact edges and demonstrate a 0.08 bevel with 4 segments. | `Ctrl+B`, type 0.08, set 4 segments with the wheel or Adjust Last Operation, then confirm. | The edge feels and prints differently after beveling. A detail smaller than the nozzle/layer scale may not appear as intended. | Show the selected edges and optional layer-scale schematic; ask the learner to compare the value with their printer. |
| 6. Define the retaining lip footprint | Select the front top face and inset by 0.18. Make clear that this creates a smaller face for the next step. | `I`, 0.18, `Enter`. | The inset controls the width of the face that becomes the lip; it affects phone placement and removal clearance. | Highlight the inset face; remind the learner to check the device and case. |
| 7. Raise the front lip | Extrude the inset face upward by 0.38. | `E`, `Z`, 0.38, `Enter`. | A low front wall can help stop sliding while leaving the display open. Its height must fit the phone, buttons and plug. | Compare the completed lip to the teacher trace and check device clearance. |
| 8. Cut an open cable route | Demonstrate a separate box cutter, each scale axis, each non-zero move axis, then Face > Intersect (Boolean) > Difference. | In Edit Mode, add a cube; scale X by 0.25, Y by 0.35 and Z by 0.6; move Y to -0.95 and Z to 0.3; run Difference with only the cutter selected. | The notch opens through the front and down to the bed. A closed roof could sag or need support; the opening and remaining bed contact must be checked against the real plug and slicer. | The novice path checks vertex count, each selected cutter dimension, each center coordinate, and the final mesh match. Show the notch-versus-bridge schematic as optional deeper context. |

The sequence keeps the modeled geometry and the spoken lesson aligned. It does not introduce a new model outcome or claim that the values are optimal. If a learner changes the phone, material, nozzle, layer height or print orientation, the lesson should make clear which dimensions and decisions need to be revisited.

## Cable-cutter practice: action-level choreography

The Boolean operation used by this example already compiles the cutter and cut as one authored native operation. Replacing that path with separate compiler operations would change mode and selection behavior and risks changing the resulting mesh. Instead, the practice layer decomposes the shorthand into actions the novice can reproduce on their own mesh:

1. **Add:** `Shift+A > Mesh > Cube` in Edit Mode. The new cube is a separate loose part inside the stand mesh.
2. **Set X width:** `S, X, 0.25, Enter`. This makes the cutter 0.5 units wide.
3. **Set Y depth:** `S, Y, 0.35, Enter`. This makes it 0.7 units deep.
4. **Set Z height:** `S, Z, 0.6, Enter`. This makes it 1.2 units tall.
5. **Move toward the front:** `G, Y, -0.95, Enter`.
6. **Raise through the lip:** `G, Z, 0.3, Enter`. The cutter extends below the base and above the lip.
7. **Subtract:** keep the cutter selected and choose `Face > Intersect (Boolean)`; Difference is the intended operation.

For each size action, the player reads the selected component's bounding box and checks only the relevant dimension. For each move, it checks that axis of the selected component's center. After Difference, it compares the learner's result to the authored target shape. The player reads the learner's Blender state; it does not edit the scene, selection, mode, tool or Undo history.

At the novice action level, these seven actions are taught and checked separately. At the pair level, the six add/scale/move actions form one “set up the cutter” turn; Difference remains a separate turn because it changes the stand. Coarser adaptive levels can complete the operation as part of a larger step or feature. Replay or struggle restores finer, more explicit guidance. The detail is reduced through turn size and concise phrasing, while the model's critical design consequence remains available in the chapter explanation and replay.

## Reasoning and adaptation

The lesson distinguishes three kinds of explanation instead of treating all reasoning as one block:

- **Command knowledge:** what `Ctrl+R`, `E`, `G`, `S), `I), or `Ctrl+B) does in Blender, where it is found, what needs to be selected, and how to confirm it.
- **Geometric reasoning:** why a particular face or edge is selected, which regions should remain fixed, and how a local operation creates a larger feature.
- **Design/fabrication reasoning:** what the footprint, lean, edge, lip or notch is intended to do, what print assumption it depends on, and what must be checked for a new use.

At action and pair turns, detailed speech provides enough command-level instruction to reproduce the action. At larger turns, concise speech preserves its point and the player asks the learner to complete a larger unit. If the learner replays or struggles, detailed speech returns. This progressive release should remove repetition after competence, not erase context needed to judge a design when reusing the model.

The chapter-level reasoning is kept short enough to introduce one decision: continuous body and bed footprint; viewing lean; edge detail at printer scale; lip footprint and height; open cable path. Each operation then teaches only the piece of that decision that is visible at that moment.

## Teaching quality review

Before treating this tutorial as complete, review it in Blender from the learner's point of view:

- Can a novice tell whether Blender is in Object Mode or Edit Mode and which mesh component is selected?
- Does each shortcut specify the axis, typed value, and confirmation where needed?
- Does the demonstrated cursor target match the spoken selection instruction?
- Does the student receive a genuine chance to perform each new UI action before playback continues?
- Does the Boolean sequence leave the cutter selected and the stand as the subtraction target?
- Are the check marks caused by the learner's own operations and based on the intended dimension, position or result?
- Are assumptions stated at the moment they matter: FDM, upright orientation, print resolution, phone and cable fit?
- Can a learner explain both how to make the feature and why this stand uses it?
- Does the concise path remain understandable, and does Replay restore enough command detail?
- Does the model remain a teaching example rather than being presented as validated, ready-to-print hardware?

## Current limits and next development

This pass improves authored content and the existing adaptive practice path. The example remains based on a hand-authored Phone Stand; it does not validate the STEP-to-community-tutorial conversion on a user-provided case, infer the original designer's intent, simulate a slicer, calculate phone fit, or prove print strength.

The next useful development is a full desktop playthrough with a novice, followed by targeted changes based on observed pauses and errors. In particular, inspect the loop-cut placement, the exact selected component during the Boolean exercise, whether the 0.08 bevel is visible at the chosen scale, and whether the cable notch leaves adequate bed contact. After the content works as a lesson, the same separation between command knowledge, geometric construction and design context can guide the broader conversion pipeline.
