# CAD adaptation of Sketch-Sketch Revolution and Pause-and-Play (UIST 2011)

References:
- Fernquist, Grossman & Fitzmaurice, Sketch-Sketch Revolution: An Engaging Tutorial System for Guided Sketching and Application Learning. https://www.research.autodesk.com/publications/sketch-sketch-revolution-an-engaging-tutorial-system-for-guided-sketching-and-application-learning/
- Pongnumkul et al., Pause-and-Play: Automatically Linking Screencast Video Tutorials with Applications. https://grail.cs.washington.edu/wp-content/uploads/2015/08/pongnumkul2011pal.pdf

Feature specification; implementation status refers to code, NOT verified Blender Desktop behavior.

| Interaction | CAD equivalent | Status |
|---|---|---|
| Startup image | Final 3D reference before Play | coded |
| Step navigation | Click operation, phase, scrub timeline | existing |
| Author notes | Authored rationale, Why phase | existing |
| Preview stroke/step/final | Native sampled operation/current frame/end frame/final frame | coded |
| Replay | Replay operation | existing |
| Preview transparency | 0/25/50/75/100% opacity; side-by-side or mesh-aligned overlay | coded |
| Freeform | Freeze progress and remove callouts | coded |
| UI instructions | Geometry-anchored callout with tool shortcut, selection and parameters | existing; actual toolbar widget anchoring pending |
| Reactive feedback | Observe new matching operator + edit mesh signature change | heuristic coded; no parameter/selection correctness proof |
| Pause-and-Play | Hold at operation boundary until evidence or explicit override; don't pause on camera navigation | coded |
| Upcoming tool | Display next operation when watching | coded |
| Automatic completion | Explicit confirmation, run native built-in operation on user selection with authored parameters | coded; undo behavior unverified |
| Foundational concepts | Reveal authored design reason | coded; separate illustrated concept library pending |
| Assistance settings | Reference opacity, overlay alignment and callout visibility | coded; independent opacities and continuous strength pending |
| Step verification | Compare geometric selection and parameters to reference with tolerance | pending |
| Stroke guidance equivalent | Preview corrective parameter/constraint adjustment; explicitly apply only with user consent | pending |
| Timing feedback | Record elapsed time to observation; comparison requires recorded author timestamps | partial |
| Time budget | Choose session time and offer to skip/complete steps | pending |
| Authoring | Record real operations, selections, parameters, before/after geometry, author rationale; segment and export | pending; current lessons remain authored JSON |
| Pause-and-Play refined buffering | Optional short-step coalescing and missed-event queue | pending |
| Navigation shortcuts and timeline tool markers | Keyboard controls without stealing Blender's standard bindings, per-step marker tooltips | pending |

## Interaction flow

Watch plays the expert demonstration, independent of learner progress.
Follow allows the learner to work on the active editable mesh and pauses at
the boundary of a reference operation if no matching evidence is observed.
Once a newly registered operator with matching id and a changed mesh is
observed, playback resumes. Continue explicitly bypasses the gate and is
logged separately from observed completion. Freeform freezes progress.
No geometry is modified by the observer.

The observer polls Blender's window-manager operator history and a bounded
edit-mesh signature. It may miss unregistered operations, reused operator
pointers, rapid edits, or ambiguous mesh changes. It does not validate
selection, exact parameters, intent, or correctness. It must not be used as
a ground-truth study metric without validation. Apply step is intentionally
explicit and asks for confirmation; it uses the user's current selection,
not a copied source mesh. Reference preview changes rendering only.

The reference overlay currently aligns source local geometry to the active
mesh object's world transform, which assumes comparable local coordinates.
It is not a semantic registration algorithm. The existing backend is limited
to its supported native mesh operators and authored selectors; arbitrary
CAD history recording is not yet available.

## Acceptance scenarios (must be run in Blender 5.1+)

1. Open Puree Player, view final result, then Play. Current/Step end/Final
   previews must not modify learner geometry or move the playhead.
2. Switch to Follow, create a practice base, enter Edit Mode, perform the
   displayed operation. If the observer sees evidence, next step starts.
   If not, pause remains and Continue can bypass.
3. Orbit/zoom/select without performing expected operation: do not mark
   completed. Perform unrelated operation: do not mark completed.
4. Freeform: continue native modeling without progression.
5. Apply step with a valid selection, confirm, undo; check actual Undo
   behavior and that the reference remains unchanged.
6. Toggle side-by-side/aligned overlay and opacity; verify native interaction.
7. Close/reopen, import another lesson, switch to fallback HUD.
8. Check layout on small/large viewport and Retina; inspect any Puree errors.

Run pure regression tests from blender_native_tutorial:
`python3 -m unittest discover -s tests -v`.
No live Blender or CI execution is claimed.
