# exCAMple — Feature contract and development baseline

**Baseline:** native v1.17.0, branch `blender-puree-ui` (historical branch name), 2026-11-29. Earlier baseline: v1.16.1.
Code baseline: [4db6ad29](https://github.com/Scaffolder666/exCADmpleFusion/commit/4db6ad29b964887269dba0fb047df92bbe931f4f).
This is the current interaction contract, not a claim that every item is runtime-verified. It supersedes conflicting older READMEs and design notes. Preserve feature IDs across releases.

## Research scope

exCAMple turns a shared STEP model and optional context into an interactive CAD tutorial about **how fabrication considerations influence design decisions**. Show how those decisions are realized through Blender's native modeling tools. Organize chapters by design decisions, not individual operators. The learner may model freely beside the tutorial.

The geometry alone does not establish the original design history, designer's intent, fabrication method, or manufacturability. Label inferred explanations and manufacturing assumptions; do not fabricate dimensions, material properties, machine limits, or validated outcomes.

## Change policy (binding for implementation and refactoring)

- The following features are a protected baseline. A request to change one feature is not permission to remove, replace, weaken, or redesign another.
- Before editing, identify the requested feature IDs, affected modules and dependencies. Read this contract and relevant code. Preserve the externally visible behavior of all other IDs.
- If a requested change cannot coexist with a protected feature, explain the specific conflict and seek explicit user approval before making that behavioral change. Do not silently substitute a less capable implementation.
- Internal refactoring is allowed only when behavior is preserved. Keep unrelated fixes and experiments separate; do not add extra UI, modes, buttons, or dependencies without a request.
- Add or update regression coverage for the changed behavior and affected neighboring features. Run existing tests, and perform relevant Blender desktop checks when available. Report actual test outcomes and unverified areas; a commit, build, syntax check, or mock test is not desktop verification.
- Update this contract only for expressly approved behavior changes or accurate implementation/verification status. A bug fix must restore, not redefine, a protected requirement.
- Never delete or overwrite a learner's geometry, scene, file, settings, tutorial library, or API credential as part of playback, navigation, installation, migration, or testing.

## Protected functional baseline

Status notation: **S** = code path exists in baseline; **P** = partial/known limitation; **R** = required invariant with runtime verification pending. These are not pass/fail results. The latest build and complete interaction flow have not been independently exercised on a Mac by the coding agent.

| ID | Feature | Behavior that must be preserved | Status |
|---|---|---|---|
| F01 | Native platform | Blender-native UI and execution; no Puree/Rust/ModernGL UI dependency, browser-based UI or new framework required. macOS file loading avoids the problematic Blender file browser. | S, desktop check pending |
| F02 | Unified Studio / Player | One consistent draggable, resizable, collapsible floating HUD. Studio and Player are two views of it; Library returns to Studio. Sidebar is a launcher only. | S |
| F03 | Minimal upload | Studio has Load Model — STEP (.step/.stp), IGES (.igs/.iges), FreeCAD (.FCStd, with its feature tree as real history) and Blender (.blend, modifier stacks as history, read in a background Blender with auto-run scripts disabled) — optional context (.txt/.json), Upload, and Tutorial Library. Proprietary CAD files (Fusion, SolidWorks, Inventor, Creo) and meshes get a plain message asking for a STEP export. File picker and drag/drop paths supported by code. No exposed AI connection, manual authoring, practice-base or frame-reference controls. | S |
| F04 | Automatic generation | Upload initiates model analysis, Gemini planning, schema validation and isolated native compilation. For STEP files (user-approved), the build steps are computed from the exact B-rep by `decompose.py` (stock block, alternating cut/add envelopes, Bevel on the exact sharp edges, cylinder/cone/box cutters for holes and slots). Where a recipe fits, the same exact features are built the way a Blender modeler works (user-approved 2026-12-05): an open box as floor plan → Extrude up → Bevel → Inset → Extrude down; repeated holes, slots and bosses as each shape added at the 3D cursor then moved into place with G; one cutter, Shift+D copies (`mesh.duplicate_move`) and one Boolean on all loose cutters (`loose_parts` selector); slot cutters as a cube with a full-round Bevel; Gemini only groups them into decisions and writes explanations, and `computed_lesson.py` applies that text without changing any operator, argument, selection or order. Other formats keep AI-planned steps. Successful tutorial is saved and opens Player automatically. Failure reports the issue, not a fake successful tutorial. | S/P: computed STEP steps verified on two engineering examples and two designer examples (soap dish with r26 soft corners and drain slots, desk tidy with pen holes and phone slot) — volume within 2%, mean surface deviation <0.5% of size; blend removals that OCC turns into filling a pocket are rejected by a volume check, and pocket corners that Inset rounds by itself (r_out − wall) are not taught as extra steps; arbitrary parts and full geometry validation not solved |
| F05 | Persistent library | Ready tutorials, including the built-in Phone Stand, remain available across sessions, shown as a two-column grid of tiles with a thumbnail of the finished model (compiled result, else the uploaded STEP mesh, else a placeholder; drawn live, no files written); selecting a tile opens it. Return and reopen without losing learner work or saved tutorials. | S |
| F06 | Short opening | Show complete reconstructed geometry and give a concise overview (at most 30 words) of artifact, use and fabrication context/assumption. Play automatically on opening. Overview is selectable again. | S; prompt target, not a strict length guarantee for older lessons |
| F07 | Decision chapters | Group ordered operations into fabrication-related design decisions; clicking any chapter starts it immediately, clicking again replays it. Prev/Next (round ↑/↓) move between chapters; Play/Pause, timeline, speed (slower/faster slider), Library remain. Chapters appear as a vertical History-in-Motion-style timeline of coloured decision cards (real tool icon, title, operation count, number badge) with chips for their native operations. No Repeat or Watch/Follow UI. | S |
| F08 | Persistent reasoning | Current chapter's readable, scrollable fabrication rationale remains in the main HUD as a compact, secondary "Why · background" card (user-approved: auxiliary, not a reading tutorial; the live spoken card is primary), including while paused; show provenance for inferred reasoning. Do not put transient instructional prompts or confirmation buttons here. | S |
| F09 | Fabrication-first AI | Explain cause, geometric consequence and relevant manufacturing trade-off. Use supplied process/material/constraints; otherwise label assumptions. Routine operations are grouped and demonstrated quietly. Do not revert to general design or a tutorial organized around software tools. | S/P: generated content needs evaluation |
| F10 | Native modeling results | Use actual Blender operators in isolated background Blender to compile ordered geometry samples. Allowed operators (user-approved): the original eight shorthand operations plus every tool in `tool_catalog.json`, generated from Blender's own operator descriptions (parameters, types, ranges) and kept only if it runs headless on a test mesh; file, script, render and selection operators are never candidates. Arguments are checked against Blender's own types and ranges; foreground displays those results. Do not replace them with hand-authored fake geometry animation or inject learner input. | S/P: foreground is reference playback, not live native teacher Edit Mode |
| F11 | Tool attention | Learners are assumed to know general modeling (user-approved): basic transforms (Move/Rotate/Scale) get no tool card, only the teacher gesture and key cap; core tools (Extrude, Subdivide) get a quiet compact cue; CAD-specific tools (Bevel, Inset, Boolean) are explained the first time they appear with WHY they suit this design. Tip, how-to and menu location are a deeper, optional layer: the card offers "Tip ›"; choosing it adds a step (the tip is spoken and shown, playback holds) until Next; ignoring it continues normally. Show which Blender tool is used, where to find it, and shortcut if available. The tool card shows Blender's real tool icon (from Blender's own icon data), name, toolbar location and shortcut key cap. In a single-column Edit Mode toolbar, frame the tool's button at a slot estimated from Blender's own toolbar definition (never by activating the tool); otherwise point at the toolbar region or show the shortcut/F3. | S/P: per-button slot calibrated against real Blender 5.3 toolbar pixels (within 2 px at display scale 1.04); Retina/other layouts still need a desktop look |
| F12 | Interaction demonstration | Virtual teacher cursor (large, high-contrast) shows Blender's own sequence: Object Mode → Tab → Edit Mode, select-mode key (1/2/3), clicking the toolbar tool or pressing its shortcut (key caps), click/select, drag/push/transform, Boolean shown as adding the cutter cube (Shift+A, a real native primitive in the compiled frames) and then Intersect (Boolean), modal header value with axis constraint, Adjust Last Operation panel and changing geometry. The reference mesh is drawn in Blender's Object/Edit Mode look using the learner's own theme colours (wire, selected edge/face, vertex size) and viewport shading colour/lighting, and labelled Teacher; it is never a real object in the learner's scene. Keep learner cursor, mode and UI independent. | P: drawn imitation of Blender UI and generated gestures, not modal event replay; theme colours approximate |
| F13 | Anchored visual guidance | At meaningful teaching beats, use geometry highlight/spotlight, visible arrow and local explanatory bubble next to the referent. Avoid covering player or learner work where possible. Ordinary operations get compact cues, not full spotlight every time. | S/P: latest restored arrows/callouts need desktop checks |
| F14 | Camera guidance | Overview and important geometry should be clearly framed. Smoothly re-frame (view only) once at the start of each design chapter and at a first-visit Next stop; keep the learner's orbit when the referent is already visible. Never refocus within 1.5 s of learner input, and abandon a move as soon as the learner changes the view. A **Teacher view** button in the HUD lets the learner return to the teacher's latest framing whenever they choose. | S/P: implemented with learner-idle guard; desktop feel and timing need checks |
| F15 | Coherent teaching script | Bind meaningful spoken explanation, highlighted referent, view, operation and result into one teaching beat. Explain before the relevant change or review its result; do not mechanically speak every tool or phase. Wait for actual audio completion before automatically advancing. Text budget (user-approved): one idea and at most 20 words per spoken step, tool reasons at most 18 words, tips at most 20 words. Each chapter opens with one spoken and shown line, "Decision N: title"; then the Tab demonstration, then the tool card (one thing at a time). The on-screen card shows exactly the spoken words (plus the spoken "Your turn"/Next invitation at a first-visit stop); silent beats show their caption. A beat may show one illustration of a fabrication consequence, prepared at generation time (never generated during playback), with its caption and a provenance label (AI-generated illustration / web image with credit / author image). | S/P: macOS say/afplay, timing and camera integration need runtime verification |
| F16 | First-visit guidance | Walkthrough stops: on a first visit, the first use of each CAD-specific tool waits with "Your turn" and a local Next after narration; it continues by itself as soon as the learner picks the same tool. Selected consequential beats also stop. Next is in the local card, not the main player. Acknowledgements persist per tutorial/cue. Replay proceeds automatically for acknowledged cues. No obligatory clicks for routine operations. | S; auto-continue reads the learner's active tool only |
| F17 | Learner autonomy / isolation | User and tutorial coexist in the same viewport. Learner can add/edit/delete their own objects, change mode/tool, orbit and use Undo independently at any tutorial position. Seeking, replay, close, library switch and generation never alter their geometry, selection, objects, scene, active tool or files. **User-approved follow-along exception:** at the moment the teacher demonstrates Tab or a select-mode key during playback, the learner's own active mesh is put into Edit Mode / the same select mode (as if they pressed it), unless they are busy (input in the last 1.5 s or a modal operation). Blender records its usual Toggle Edit Mode undo step. **User-approved tool follow-along (2026-12-03, trial; fallback is the drawn frame only):** when the teacher picks a toolbar tool, the learner's own active Edit Mode tool is set to it (`_follow_tool`), so Blender itself highlights the icon in any toolbar layout; only toolbar tools, only in Edit Mode on their own mesh, never while busy; no geometry/selection/mode change and no Undo step. The teacher cursor no longer travels to the toolbar (user-approved); a first-visit tool stop is not skipped by this switch. **Target overlay (user-approved, 2026-12-03):** while the learner's own mesh is in Edit Mode, the finished shape of the current turn is drawn on it, faint white, with the region this turn changes in blue with its outline, visible through their solid. Placed by the object's location/rotation only (the target is already at real size). Draw-only: no data, selection, mode or Undo change. **Turn-taking (user-approved 2026-12-05, Sketch-Sketch Revolution flow):** the teacher demonstrates one turn, then playback holds on a "Your turn" card (Replay, Skip). The learner chooses the turn size in the HUD (one compact row: Each step / Each feature / Each decision, default Each feature; in Step a run of Shift+D copies is one operation, then the rest together). Only now the target overlay appears; the teacher's explanation card is hidden. Every 0.7 s the learner's active mesh is read (never written) and judged on the design move, not exact numbers (user-approved 2026-12-05, `turn_check.py`): it is first fitted to the teacher's size and position (units and absolute size do not matter), then at least 70% of samples of the surfaces this turn creates must be closer to the result than to the starting shape (surfaces it removes must be gone), and overall proportions must be roughly the teacher's (mean deviation < 3%, 90th percentile < 8% of size). The model must be roughly the teacher's size, shown or real (within 1/1.5–1.5×), else "Much bigger/smaller than the teacher's"; a missing design move is reported first ("Blue part not there yet"), so an untouched model is never called "smaller". The card follows Sketch-Sketch Revolution's minimal panels (user-approved 2026-12-05): "Your turn · step name" with ↺ Replay and Skip; after a match only "✓ N% match" and Next, continuing after 2.5 s; how close to the teacher in mm, the teacher's value and reason appear only behind "Why?" (playback holds while open). The overlay is drawn at the learner's fitted size. The details report the deviation, not the learner's own value (e.g. their wall thickness). Adaptive turn size is planned, not implemented. | R: source-level confinement tested; desktop regression is release-critical |
| F18 | Readability / input | Simple, readable UI scaled by Blender's display scale (Retina-aware; user-tuned to about two thirds of the earlier enlarged size): white rounded cards with black frames and a blue accent, large type and buttons, independently scrollable reasoning, movable/resizable panel. Clicks outside HUD/local Next pass through to Blender. No incidental mouse capture, duplicate entry points, or unrelated controls. | S/P: small-window and Retina fit need testing |
| F19 | Local configuration and persistence | Gemini API key configured once locally, never stored in Git or shown in Studio. Existing library, generation cache and confirmations survive upgrades; no hidden credential or data deletion. | S |
| F20 | Packaging and compatibility | Build/install native extension; stable extension ID maintained; syntax checks, registered regression tests and fresh-process backend import check. Legacy files may exist but are not the active UI. | S; no claim that all tests have passed on this exact revision |

**Do not reintroduce by default:** manual teacher recording/authoring, exposed AI settings, separate incompatible Studio UI, Watch/Follow or Repeat controls (exception, user-approved 2026-12-05: the turn-size switch Each step/Each feature/Each decision and the Replay/Skip buttons on the "Your turn" card), mandatory explanations for each operation, destructive live teacher scene changes, Puree, or arbitrary AI-generated executable Python.

## Code ownership and boundaries

All paths below are relative to `blender_native_tutorial/`. This is the current module map, not a promise of completed modularization. `src/native_tutorial/__init__.py` still coordinates multiple concerns; keep its interfaces stable while extracting them in future explicitly scoped refactors.

| Module | Owns | Features / dependencies |
|---|---|---|
| `puree_ui/native_extension.py` | Studio actions, macOS picker/drop, upload entry, library-to-player transitions, registration | F01–F06, F19; calls store/jobs/backend |
| `puree_ui/extension/studio_store.py` | Persistent library, local files and seen-cue acknowledgements | F03–F05, F16, F19 |
| `puree_ui/extension/studio_jobs.py` | Worker orchestration, credentials, isolated compile, ready callback, coarse dimensional check | F04, F10, F19 |
| `puree_ui/extension/step_worker.py` | B-rep/STEP analysis and Gemini system prompts (shared teaching rules; build or explain-only); structured lesson generation | F04, F06, F09, F15 |
| `puree_ui/extension/decompose.py` | STEP B-rep to computed native steps (CadQuery/OCP, outside Blender) | F04, F10 |
| `puree_ui/extension/computed_lesson.py` | Joins computed steps with AI teaching text; repairs order/beats; exact mm 'how' text | F04, F07, F09, F15; pure logic |
| `src/native_tutorial/engine.py` | Lesson validation, operation timeline, design-decision grouping, geometry helpers | F06–F10, F15; pure logic |
| `src/native_tutorial/teaching.py` | Teaching script validation, meaningful beat selection, cue keys, wait conditions | F09, F13–F16; pure logic |
| `src/native_tutorial/guidance.py` | First-visit / repeat acknowledgement state | F16; pure logic |
| `src/native_tutorial/native_compiler.py`, `compiler_cli.py` | Native operator allowlist execution and samples in isolated Blender | F10, F17; never execute teacher ops in learner scene |
| `src/native_tutorial/teacher.py` | Reference frame state, offset/framing, virtual gesture timing, speech rendering/playback | F10, F12, F14–F17; no learner object/scene/tool/selection mutation |
| `src/native_tutorial/camera.py` | Pure framing targets, view direction choice, easing and learner-idle rule | F14; no Blender API |
| `src/native_tutorial/blender_look.py` | Pure Blender-look vocabulary: mode/select-mode, modal header text, Adjust Last Operation rows, toolbar slot estimate, follow-along hint | F11, F12; no Blender API |
| `src/native_tutorial/viewport_hud.py` | Shared Studio/Player layout, transport, reasoning, scrolling, drag/resize and hit testing | F02, F03, F05–F08, F18 |
| `src/native_tutorial/__init__.py` | Blender integration, clock/transport, draw handlers, modal routing, visual cues | F07, F10–F18; coordinates, not an excuse to couple features |
| `src/native_tutorial/lesson.json`, `starter.py` | Built-in Phone Stand baseline fixture and geometry | F06–F10, F12–F16 |
| `puree_ui/build_native.py`, `build.py` | Native packaging, install, tests and local configuration | F01, F19–F20 |

### Interfaces to preserve

1. **Generation → playback:** structured, validated lesson containing overview, base, ordered steps, decisions and teaching scripts. Decisions partition steps; scripts reference operation IDs and phases. Keep older saved lessons readable or provide a non-destructive migration.
2. **Compiler → reference:** compiled native geometry frames and metadata are read-only input to playback. The compiler runs in an isolated process.
3. **Player → teaching:** transport selects semantic chapters; teaching selects cues, narration and confirmation. The visual layer must not redefine the timeline or write learner geometry.
4. **HUD → controller:** semantic commands and shared layout/hit testing. Contextual Next acknowledges the local teaching cue, not the next chapter.
5. **Teacher → learner:** read-only observation/projection in the learner viewport. Only the learner's own input or an explicitly requested modeling command may mutate learner CAD data. Legacy commands that do mutate data must never be invoked by automatic playback.
6. **Storage → generation/player:** local stable IDs, ready/error states, saved lesson paths and acknowledgement keys; no automatic deletion on navigation or update.

### Suggested future extraction (not implemented or authorized by this document)

When an actual change requires it, separate the existing coordinator into playback controller, reference renderer, gesture renderer, attention/callout renderer, and input router. Keep semantic state machines pure where possible. Do not reorganize the repository or rename the historical `puree_ui` path as part of a feature fix. Extract one responsibility at a time with before/after regression checks; preserve all public behavior and install commands.

## Regression gate

The native builder invokes these existing pure-Python tests before packaging:

| Test | Scope |
|---|---|
| `puree_ui/test_playback_clock.py` | Phase/audio gating and decision grouping |
| `puree_ui/test_guidance.py` | First-time acknowledgement and replay |
| `puree_ui/test_teaching.py` | Script validity and meaningful teaching beats |
| `puree_ui/test_player_hud.py` | HUD controls, overview and scaled layout, three-level turn-size switch |
| `puree_ui/test_learner_isolation.py` | Source-level guards against teacher mutation, native compiler presence |
| `puree_ui/test_model_readers.py`, `puree_ui/test_tool_catalog.py` | Upload format rules; tool catalog validation |
| `puree_ui/test_computed_lesson.py` | AI cannot change computed geometry; order/beat repair; edges_on selector; Blender-habit recipe steps (floor plan, Inset, Shift+D, loose_parts) valid with exact mm text; designer soap dish decomposes to a 5-step tray with natural inner corners (needs CadQuery, skipped otherwise); explain-only prompt names the habits |
| `puree_ui/test_teacher_presentation.py` | Illustration schema/provenance, worker rendering with mocked API, no bpy.data image loading in the player; camera targets and idle rule, Blender-look header/redo/select mode, toolbar slot estimate, read-only Next preview, focus writes only the view, key tool-cue walkthrough stop, card placement, follow-along confinement (mode/select-mode only, busy guard); turn sizes, turn starts only after the demonstration, overlay only on the learner's turn, turn check reads but never writes |

Run all six from repository root, e.g.:

```bash
for f in blender_native_tutorial/puree_ui/test_{playback_clock,guidance,teaching,player_hud,learner_isolation,teacher_presentation}.py; do
  python3 "$f" || exit 1
done
```

Also run `python3 -m unittest discover -s blender_native_tutorial/tests` (engine/HUD regressions, all passing as of v1.17.0) and, with a Blender binary:

- `tests/blender_live_test.py` (background): compiles the Phone Stand with real native operators and checks the lean and notch geometry.
- `tests/gui_playthrough.py` (real GUI, see its docstring; works headless with Xvfb and `--gpu-backend opengl`): drives the installed add-on through the whole Phone Stand with first-visit stops and optional tips and fails on any player error. v1.17.0 passed on Blender 5.3.0 Linux/OpenGL. Note: Blender 5.3 on the software Vulkan driver (lavapipe) crashes even without the add-on, so use OpenGL there.

These are necessary but insufficient. They do not prove Metal/macOS rendering, audio playback or every native modal/Undo interaction.

### Desktop acceptance checklist (run after changes that affect interaction)

- [ ] Fresh install/update launches Library without crash or legacy duplicate panel; load files via buttons and drop; no exposed AI settings.
- [ ] Phone Stand opens directly into a short final-model overview; select 01/02/03 and reselect same chapter; Play/Pause/Prev/Next/seek/speed and Library behave as specified.
- [ ] All three fabrication-oriented decisions have matching readable rationale; ordinary operations remain quiet; actual visible selection, drag and geometry result agree.
- [ ] Tool arrow points to a valid region/cue in Object and Edit Mode; in Edit Mode the framed toolbar slot sits on the named tool's button (check default and changed UI scale, Retina, scrolled toolbar); geometry arrow, spotlight and bubble are visible, legible and do not unnecessarily cover learner workspace.
- [ ] UI is large on both a Retina and a non-Retina display; tool card shows the real Blender icon; cards avoid the teacher model and HUD where space allows.
- [ ] Follow-along: from Object Mode with your mesh active, start a chapter: when the teacher presses Tab your mesh enters Edit Mode with the same select mode; nothing else changes and one Toggle Edit Mode undo step appears. With no mesh active, or while you are dragging/typing, nothing switches and the card says what to do. Picking the shown tool continues a waiting tool cue.
- [ ] Teacher demonstration reads like Blender: Object → Tab → Edit Mode header, select-mode key and icons, toolbar click or key cap, modal header value with axis line, Adjust Last Operation panel. The learner's own mode, tool and header are unchanged.
- [ ] Chapter start and first-visit Next stops reframe smoothly once; orbiting, zooming or modeling during or shortly before a move is never overridden.
- [ ] First viewing: narration finishes, local Next appears on important cues and continues the same decision. Replay and reopen: acknowledged cues do not block; no Next in main HUD.
- [ ] Long narration finishes without truncation or overlap. Camera/focus does not prevent independent learner interaction.
- [ ] **Critical isolation test:** start a lesson, jump to decision 03, create a learner Cube in Object Mode, change its dimensions and name, jump to 01, replay, pause, switch Library and reopen. Cube and edits remain. Repeat with an existing mesh in Edit Mode (add geometry, select, change tool, Undo); verify topology, active selection/mode, scene and Undo history are not overwritten by teacher playback.
- [ ] While tutorial plays, model with Blender tools, orbit/zoom and use keyboard shortcuts; unrelated mouse and keyboard events are not swallowed.
- [ ] With valid Gemini credentials, upload a simple STEP and optional TXT/JSON, verify generated script and native compilation, auto-open and persistent library. Try a malformed input and unsupported geometry: failures are explicit. Verify no key appears in logs or files committed to Git.
- [ ] Reinstall without losing saved tutorials, acknowledgement history, or credentials.

Use the built-in Phone Stand as a stable regression fixture; do not casually replace its semantic teaching behaviors just to make a new test pass. User-approved extension: it now has six native operations in five fabrication decisions (continuous body; lean within the self-supporting angle; printed edge detail; lip; cable notch open to the bed) and four author-made schematic illustrations (`tools/make_example_visuals.py`). `tests/blender_live_test.py` compiles it with real Blender and checks the lean and the Boolean notch geometry; it passed on Blender 4.2.3 and 5.3.0 (Linux, background mode), which is not a desktop/GPU check. On 5.3.0 the toolbar order, tool icon data, theme fields and the builtin shader names used by the player were also confirmed present. Add representative cases for complex geometry or new operations separately.

## Known gaps — not approved feature removals

- Per-icon toolbar positions are estimated, not read from Blender; true mouse-event replay is not implemented. Gestures and Blender-look headers are generated imitations, not recordings.
- The follow-along mode switch and camera framing rely on an input heuristic (pass-through events and window modal operators) that needs desktop validation. Tool icons are read from Blender's icon data files; a missing file falls back to the shortcut letter.
- Computed STEP steps cover prismatic bodies, slanted planar faces, cylindrical/conical holes and bosses, slots, and straight-edge fillets/chamfers. Other features (free-form surfaces, fillets on curved edges, rotated boxes) stay in the body envelope or are listed as simplified. Recipes cover open boxes with equal walls along Z and repeated identical holes/slots/bosses; other shapes (e.g. the L bracket) still use stock + envelopes. Full-round slot bevels use 99.5% of the radius because an exact half-width bevel leaves doubled vertices. Computed Booleans use Blender's Fast solver because in Edit Mode the Exact solver leaves a cut-through cavity inside-out and later Unions vanish. Long computed lessons (64 steps) play slower than their nominal time on the Linux test machine. Non-STEP reconstruction is limited to the operation and selector whitelist. Current dimensional comparison is not shape equivalence, fabrication validation, or original feature history recovery.
- Illustrations are AI-generated (Gemini image model, `EXCAM_GEMINI_IMAGE_MODEL`) at generation time and labelled as such; they illustrate assumed consequences, not measured outcomes. Web-image sourcing is supported by the schema (credit required) but not yet automated. The isolated compiler converts them to `<image>.rgba.z`; the player never adds images to the learner's .blend data.
- Pure Python and source checks are not proof of real Blender/macOS execution. v1.17.0 passed a full real-GUI playthrough on Linux/OpenGL; macOS/Metal and audio are not verified by the coding agent.
- v1.17.0 removed legacy code paths that were no longer reachable from the Library/Player: the Follow/Watch session, preview/overlay modes, the old dark side panel and N-panel player, the HTML player, the Puree web UI, and the legacy `apply_step` / `practice` operators (which could modify learner data).
- Previous generated lessons may retain older design reasoning; re-generation is needed for the revised prompt. Do not automatically overwrite them.

## Change report template

```text
Request:
Target feature IDs:
Protected neighboring features:
Files changed and why:
Behavior changes approved by user:
Regression tests run / outcomes:
Desktop checks performed / remaining:
Known limitations or unintended effects:
```
