# Research framing: how exCAMple differs (HCI contribution)

Agreed framing (2026-12-20). Use it when writing about the project, comparing it
with related work, or deciding what to build next. It is a research position,
not a feature contract; [FEATURE_CONTRACT.md](FEATURE_CONTRACT.md) still governs code.

## One-line position

Prior work treats tutorial generation as planning: find the most efficient
command sequence that reproduces an artifact. We treat it as instructional
design: preserve how a model was actually built, structure it into subgoals a
novice can hold, and teach it in situ by demonstrate-then-do on the learner's
own model.

Do not frame exCAMple as a "better generation algorithm": TutorialPlan has a
formal optimality guarantee and we do not.

## Contributions (Wobbrock & Kientz 2016 types)

1. Artifact / system (main): a pipeline from design provenance (recorded .blend
   session, Fusion 360 history, or STEP + optional context) to an interactive
   lesson inside Blender, at real complexity (V8: 411 steps, 48 objects, 26
   operator types, every part checked against the source, full GUI playthrough
   passes).
2. Design principles / concept, grounded in cognitive apprenticeship (Collins,
   Brown & Newman 1989):
   - modeling: the teacher demonstrates on the learner's own model (overlay);
   - coaching: the learner performs each turn; the player checks the result;
   - scaffolding: goal-shape outline, move/scale/rotate arrows with values, the
     group → part → step card hierarchy;
   - fading: not automatic. Turns used to grow and hints to shrink as the
     learner got better; removed 2026-12-26 for one step, one card, always.
   Plus our own: provenance-first (in 3D the procedure is the lesson; the final
   shape does not fix it) and learner autonomy (playback never edits the
   learner's model, selection, mode, tool or Undo).
3. Subgoal structure: AI-grouped subassembly chapters = subgoal labels
   (Catrambone; Margulieux; Kim et al. 2014 ToolScape; Weir et al. 2015
   learnersourcing subgoal labels), generated automatically for procedures of
   hundreds of steps.
4. Empirical (NOT DONE YET, required): novice study, exCAMple vs the same steps
   as static text + screenshots (TutorialPlan-style baseline), optionally
   without chapters. Measures: completion, measured time, errors, shape
   accuracy, next-day transfer task, NASA-TLX. Also report KLM-estimated time
   so we can be compared on TutorialPlan's own metric.

## Why neither generation nor raw history is a tutorial (added 2026-12-26)

A key point of the project, from the user, who is a designer. Generated steps and
recorded histories both reach the right shape, and both skip what a person decides
before touching the mouse:

- which tool to take;
- from which angle to look, so that the place to click is seen and not covered;
- where to start: on the face where the part will sit, on a face in front of it
  and then pushed in, or in the empty space beside the model and then moved in.

Each decision looks trivial. Together they set the number of steps, the speed and
how easy the work is to follow. A machine has no reason to care: a part made at
the origin, inside other parts, and moved by exact numbers is just as correct.
That is the difference between a procedure that is right and one a person would do.

So the history is the raw material, not the lesson. The shape of every part and
the order of its details stay as recorded; the opening of each part (where it is
made and how it gets to its place) is planned again the way a designer works, and
the result is checked against the recorded shape. "Preserve how a model was
actually built" above means its design, not every mouse move.

First evidence, one small model (V4 engine, 22 parts): 102 steps become 66 and the
moves along an axis go from 35 to 23, with the same final shape. These are counts,
not learning results; whether novices work faster or learn more is for the study.
A fair condition for it: the same model taught from the raw history.

### First trial: who chooses the strategy, rules or AI? (2026-12-26)

One small model (V4 wobbler, 22 parts, 18 of them with a choice). The program lists the feasible ways to make each part
(which face, how far to push, or beside the model); the AI picks one per part and the order of the parts; the program
refuses what cannot be done and falls back to its own rule. Six runs of one language model, 5-6 s each.

| | steps | moves | same way as the rules (18 parts) | refused |
| --- | --- | --- | --- | --- |
| Rules | 66 | 23 | - | - |
| AI, told the designer's principles (3 runs) | 65, 65, 65 | 22, 22, 22 | 17, 17, 17 | 0, 1, 1 |
| AI, not told (3 runs) | 67, 65, 65 | 24, 22, 22 | 16, 17, 17 | 1, 1, 0 |

- All six runs differ from the rules in the same place: the crankshaft is drawn on the front bushing and slid through the
  frame, as a real shaft is fitted. The rules forbid so long a push and make it beside the model (3 steps instead of 2).
  With a scripted real mouse: 47 s and 80 s.
- The three refusals were the same: a crank pin drawn on a face that is hidden by then. The check is needed.
- The final shape was proved equal in Blender for two of the six plans.

Built into the site the same day, with the order of parts taken from the grouping. Three things mattered while doing so:

- Offering only the places that are free when a part's turn comes: before, 6 to 9 of 73 choices for the Radial engine could
  not be done; after, 1 of 66.
- Asking for one short reason per choice. The runs without it (one run each way is not proof) put cutting shapes beside the model.
- Stating the designer's order of preference (on the face; in front and pushed in; beside). Then four of four runs agreed
  on the V4 (65 steps) and three of four gave the rules' plan on the Radial engine (448 steps, one 447).

Limits: one model; the list of ways already holds much of the strategy, so agreement does not show that the AI would find
these ways alone; counts are after the program's corrections; no person has compared the two versions.

## Closest work and the difference

| Line of work | Examples | Their output | Ours |
| --- | --- | --- | --- |
| Generated from the final artifact | TutorialPlan (Li, Zhang, Fitzmaurice; Autodesk Research) | Static text + images, KLM-optimal, 2D AutoCAD, 4 command families, ≤12 objects / 41 actions, 6-expert rating study, no novices | 3D, procedure from provenance, interactive, 411-step V8 |
| Generated from demonstrations / logs | Grabler et al. 2009; MixT (Chi et al. 2012) | Tutorials to read or watch | Tutorials to do, checked |
| In-app guidance | Sketch-Sketch Revolution (Fernquist et al. 2011); GamiCAD (Li et al. 2012); Pause-and-Play (Pongnumkul et al. 2011) | Guided practice on simple tasks | Hundreds of steps of 3D modeling |
| Interface rebuilt by AI for a task | TaskLens (Liu & Sra, DIS 2026) | Simplified Blender interfaces, 32 beginners: lower task load, better performance | A whole model taught step by step, each result checked. Closest new work; compare head-on |
| 3D construction history | MeshFlow (Denning et al., SIGGRAPH 2011) | Hierarchical history to watch | Hierarchical history to learn by doing. Reviewers will ask; compare head-on |

## Expected objections and answers

- "It is just replay": the lesson is a pedagogical transformation of the
  history (subgoal grouping, dependency-safe order, demonstrate-then-do, aids).
- "Why not compare with TutorialPlan directly": different domain (2D vs 3D);
  the baseline is its output form (static text + images), not its algorithm.
- Our real weakness vs TutorialPlan: our best lessons need a recorded or
  exported history; from a bare STEP file the steps are inferred and less
  reliable.

## To do before claiming novelty

Which paper supports which feature, checked on the web: [LITERATURE_SUPPORT.md](LITERATURE_SUPPORT.md).
Related work chapter (draft, 100 papers, with the limits stated): [RELATED_WORK.md](RELATED_WORK.md). The list by theme, in Chinese: [RELATED_WORK_100.md](RELATED_WORK_100.md).
Citations in this file that are not in that table come from memory. Run a systematic search for 2020–2026
work, especially LLM-generated software tutorials and 3D/CAD tutorial
generation, before submission.

Full TutorialPlan comparison: Claude Doc "exCAMple vs. TutorialPlan"
(https://claude.ai/artifact/VUU1MFdb7h8Z6y5XgxyRLc).
