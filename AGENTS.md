# exCAMple development instructions

## Current branch and protected behavior

On `blender-puree-ui`, the active implementation is the Blender-native
exCAMple tutorial, not Puree. Read
[the feature contract](blender_native_tutorial/FEATURE_CONTRACT.md) before
changing code. It defines the protected feature IDs F01–F20, module boundaries,
regression checks and known limitations.

- A request to change one feature authorizes that feature only. Preserve every
  other protected behavior. If requirements conflict, explain the conflict and
  obtain explicit approval before changing another feature.
- Before editing, identify requested feature IDs, affected files, dependencies
  and relevant regression tests. Avoid unrelated UI changes and refactors.
- Learner autonomy is a hard invariant: automatic tutorial playback,
  generation, seeking and navigation must never modify learner model data,
  selection, scene, mode, select mode, active tool or Undo history. The
  former F17 follow-along exceptions were removed by user decision
  (2026-12-06) in favour of turn callouts with check marks; do not
  reintroduce them without explicit approval.
  One approved exception (user decision 2026-12-17): while a lesson with
  `source_scale.mm_per_unit` is open, the player sets the scene's length
  units to mm (`runtime/scene_units.py`) and restores the learner's own
  units on close; nothing else in the scene is written. With it, and put
  back the same way, goes the grid scale of the tutorial's own 3D view (user
  decision 2026-12-26), so that Add ▸ Mesh makes parts of the right size.
  For a large model that view also sees further (Clip Start and End, put back
  the same way; user approval 2027-01-01).
  While the teacher demonstrates, the learner's clicks and keys are kept from
  Blender (user decision 2026-12-28, `runtime/learner_lock.py`); their turn,
  Pause and the end give everything back at once. The same holds while the
  learner keeps "Hold to compare" pressed (user approval 2027-01-02).
  While the learner is asked to draw a shape, three invisible points that
  cannot be selected stand at 1, 2 and 3 of the yellow box (for an outline, one
  at each corner; user approval 2026-12-31), and Snap is on
  (user approval 2026-12-28, `runtime/snapping.py`); then both are gone and the
  learner's own snap settings are back. The points are never saved in a file.
- Preserve the STEP + optional context workflow, consistent Studio/Player HUD,
  fabrication-oriented chapters, actual native operation results, teaching
  gestures, contextual visual/audio guidance and local first-visit Next.
- Teaching principle (user decision 2027-01-02): what they can do is not taught
  again, what can be pointed at is not said, what they can do themselves is not
  done for them. Help comes back when they ask for it; it is offered, not forced.
- Teaching rules live in two places that must stay in sync: the player
  (`attention.py`, `__init__.py`, `lesson.json`) and the STEP-to-tutorial
  generation prompt in `puree_ui/extension/step_worker.py`. When a rule
  changes (audience level, tool tiers, progressive disclosure, spoken = shown,
  illustrations, beat structure), update the prompt and
  `GenerationPromptTests` in the same change.
- Do not reintroduce removed modes, settings, dependencies or extra controls
  without explicit approval.
- Keep local credentials and user data out of commits. Do not overwrite saved
  tutorials or prior learner work.
- Run relevant existing tests and add focused regressions when appropriate.
  Report the actual results and any unverified Blender desktop behavior.
  Do not claim a source change or automated test proves live behavior.
- Update the contract only when user-approved requirements or verified
  implementation status change. Use its change-report template.

For how the project is positioned as research (HCI contribution, related
work such as TutorialPlan, the planned novice study), read
[the research framing](blender_native_tutorial/RESEARCH_FRAMING.md).

The root README and historical branch documents are not substitutes for
the feature contract. Older Puree and Fusion instructions describe prior
implementations, not the active Blender UI.
