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
| F03 | Minimal upload | **Since 1.25.0 (user decision 2026-12-28) the first screen only opens lessons: one button "Open a lesson…" (also by drop) and the lessons opened before. Loading a design file, context and Build are no longer in the add-on's interface; the generation code stays. What follows in this row describes the earlier screen.** Studio has Load Model — STEP (.step/.stp), IGES (.igs/.iges), FreeCAD (.FCStd, with its feature tree as real history) and Blender (.blend, modifier stacks as history, read in a background Blender with auto-run scripts disabled) — optional context (.txt/.json), Upload, and Tutorial Library (labels per the 2026-12-06 wording audit: "New tutorial from a design", "Design file", "Design intent & fabrication notes (optional)", "Build tutorial"; status "Building with real Blender operations…"). Proprietary CAD files (Fusion, SolidWorks, Inventor, Creo) and meshes get a plain message asking for a STEP export. File picker and drag/drop paths supported by code. No exposed AI connection, manual authoring, practice-base or frame-reference controls. **A lesson exported by the Studio** (`*.lesson.json`, user-approved 2026-12-25) goes in the same way, by Design file or drag and drop: it is added to the library and opens at once, with no key and no building. | S |
| F04 | Automatic generation | Upload initiates model analysis, Gemini planning, schema validation and isolated native compilation. For STEP files (user-approved), the build steps are computed from the exact B-rep by `decompose.py` (stock block, alternating cut/add envelopes, Bevel on the exact sharp edges, cylinder/cone/box cutters for holes and slots). Where a recipe fits, the same exact features are built the way a Blender modeler works (user-approved 2026-12-05): an open box as floor plan → Extrude up → Bevel → Inset → Extrude down; repeated holes, slots and bosses as each shape added at the 3D cursor then moved into place with G; one cutter, Shift+D copies (`mesh.duplicate_move`) and one Boolean on all loose cutters (`loose_parts` selector); slot cutters as a cube with a full-round Bevel; Scale one axis at a time as in Blender (S, X, factor; then S, Y), user-approved 2026-12-05; the teacher's header, Adjust Last Operation panel and drag label show lengths in mm when the lesson's scale is known; Gemini only groups them into decisions and writes explanations, and `computed_lesson.py` applies that text without changing any operator, argument, selection or order. Other formats keep AI-planned steps. Successful tutorial is saved and opens Player automatically. Failure reports the issue, not a fake successful tutorial. | S/P: computed STEP steps verified on two engineering examples and two designer examples (soap dish with r26 soft corners and drain slots, desk tidy with pen holes and phone slot) — volume within 2%, mean surface deviation <0.5% of size; blend removals that OCC turns into filling a pocket are rejected by a volume check, and pocket corners that Inset rounds by itself (r_out − wall) are not taught as extra steps; arbitrary parts and full geometry validation not solved |
| F05 | Persistent library | (No built-in examples on the first screen since 1.25.0, user decision 2026-12-28; the same lesson opened again is one tile and keeps its progress.) Ready tutorials remain available across sessions, shown as a two-column grid of tiles with a thumbnail of the finished model (compiled result, else the uploaded STEP mesh, else a placeholder; drawn live, no files written); selecting a tile opens it. Return and reopen without losing learner work or saved tutorials. | S |
| F06 | Interactive opening | Show the complete reconstructed geometry, then play a short authored sequence that connects each spoken design choice to its relevant geometry or interface focus. The Phone Stand opening covers the leaning back, stable base, Blender workspace and EXCAMPLE teaching layer. Each unit explicitly records its guidance type, speech, teacher action, learner action, participation state, visual focus and visual treatment. Play automatically on opening; the overview can be selected again. | S/P: Phone Stand sequence authored; desktop timing pending |
| F07 | Decision chapters | **A lesson of parts (user decision 2026-12-28): no page to choose a chapter first. One timeline with a block per chapter; above it the step it stands at. Dragging shows each step on the way, letting go starts that step.** Group ordered operations into fabrication-related design decisions; clicking any chapter starts it immediately, clicking again replays it. Prev/Next (round ↑/↓) move between chapters; Play/Pause, timeline, Library remain (the speed slider and the seconds readout were removed by user decision 2026-12-06: generic media controls serve no research claim). Chapters appear as a vertical History-in-Motion-style timeline of coloured decision cards (picture, title, number badge; no subtitle or counter, user decision 2026-12-06) with chips for their native operations. Each row's picture (user-approved 2026-12-05, after SSR's step-complete/final images) is the teacher's model at the end of that decision, and the Overview row shows the finished model; rendered once into an offscreen texture (depth-tested), draw-only. No Repeat or Watch/Follow UI. | S |
| F08 | Persistent reasoning | **No standing rationale panel (user decision 2026-12-08) and no lecture-like card headings (user decision 2026-12-11):** convey design reasoning in short, conversational teaching beats tied to visible geometry; do not label card copy "Goal" or "Decision" or repeat a full rationale beside an action. Action cards default to the step and current operation, with necessary learner instructions visible. Keep step-specific `why` separate from intermediate mode/tool/selection holds; offer it on the completed modeling turn, tied to its resulting geometry. When an authored illustration exists for that step, reveal it with the rationale, led by the image and supported by its caption. Omit the optional control when no extra authored context exists. The opening connects the design task, design choices, Blender workspace/functions and EXCAMPLE's teaching role in natural spoken sequence. Model each unit with independent fields for guidance type, speech, teacher action, learner action, participation mode, visual focus and visual cue. The Phone Stand opening is explicitly `OBSERVE`: the teacher frames or highlights; the learner observes. Do not add a text label for this state; signal it through the synchronized visual focus. Use one yellow accent for focus arrows, frames and target geometry. When geometry is the focus, dim surrounding teacher geometry; when a specific Blender interface area is the focus, keep that area bright and dim other interface regions lightly, including the EXCAMPLE panel when it is not the referent. Spotlight the panel when it is introduced. Avoid full-screen darkening. Teach selection modes when their controls are visible in Edit Mode. Keep the overall Blender introduction visually quiet with a single viewport frame. Only the current spoken beat is shown under the chapter list. | S/P: Phone Stand opening authored; desktop timing pending |
| F09 | Fabrication-first AI | Explain cause, geometric consequence and relevant manufacturing trade-off. Use supplied process/material/constraints; otherwise label assumptions. Routine operations are grouped and demonstrated quietly. Do not revert to general design or a tutorial organized around software tools. **Designer voice (user-approved 2026-12-06):** when the supplied context states design intent (look, feel, use), each decision opens with it in everyday words, then the fabrication reason in plain words ("corners lift off the bed", not "thermal warping"); decision titles name the design move ("Soft corners that print flat"). Intent is never invented; decisions remain fabrication-driven (`DESIGNER VOICE` in the generation prompt). **Key geometry (user-approved 2026-12-06, `key_geometry.py`):** for computed STEP lessons the worker measures fabrication-critical geometry on the reference mesh in mm, using CAD Observer's issue vocabulary restricted to what geometry can show — 3D printing: `wall_thickness_nozzle` (thinnest wall by inward rays, flagged under three 0.4 mm passes), `solid_vs_shell` (thickest region by shrinking balls, flagged over 10 mm, grams from volume and the named material), `print_orientation` (faces more than 45° past vertical above the bed, ≥ 20 mm²), `warping_risk` (sharp vertical corners on the bed; rounded corners noted unflagged); CNC: `internal_corners`, `tool_access` (cutters open at the top deeper than 3× their width), `undercuts`. The process comes from the context, else 3D printing labelled as assumed (laser: no detectors). Each finding is tied to the build group whose box holds it (whole-part issues to the Inset/first group) and that group's key step. Gemini receives the findings and must speak every flagged one on its step with the measured value and consequence, using only these numbers (`KEY GEOMETRY` in the prompt); `computed_lesson.merge` enforces it: the step becomes a key step, a beat from the finding is added if the AI gave none, and it gets a confirm if the decision has fewer than two. Findings are stored as `key_geometry` on the lesson. | S/P: generated content needs evaluation; key geometry checked on two real generations (soap dish: nothing flagged; desk valet: 0.9 mm wall where the phone slot cuts the R20 corner — confirmed analytically — and 35 mm solid, both spoken on their steps); thresholds are FDM/CNC rules of thumb, not printer-specific |
| F10 | Native modeling results | Use actual Blender operators in isolated background Blender to compile ordered geometry samples. Allowed operators (user-approved): the original eight shorthand operations, Loop Cut and Slide (`mesh.loopcut_slide`, 2026-12-08), plus every tool in `tool_catalog.json`, generated from Blender's own operator descriptions (parameters, types, ranges) and kept only if it runs headless on a test mesh; file, script, render and selection operators are never candidates. Arguments are checked against Blender's own types and ranges; foreground displays those results. Do not replace them with hand-authored fake geometry animation or inject learner input. | S/P: foreground is reference playback, not live native teacher Edit Mode |
| F11 | Tool attention | Learners are Blender novices (user decision 2026-12-08, replacing "learners know general modeling"): basic transforms (Move/Rotate/Scale) get a compact card naming the tool on first use, none afterwards (adding a primitive is taught by the start turn); core tools (Extrude, Subdivide) get a quiet compact cue; CAD-specific tools (Bevel, Inset, Boolean) are explained the first time they appear with WHY they suit this design. Tip, how-to and menu location are a deeper, optional layer: the card offers "How ›" (renamed from Tip, 2026-12-06); choosing it adds a step (the tip is spoken and shown, playback holds) until Next; ignoring it continues normally. Show which Blender tool is used, where to find it, and shortcut if available. The tool card shows Blender's real tool icon (from Blender's own icon data), name, toolbar location and shortcut key cap. In a single-column Edit Mode toolbar, frame the tool's button at a slot estimated from Blender's own toolbar definition (never by activating the tool); otherwise point at the toolbar region or show the shortcut/F3. | S/P: per-button slot calibrated against real Blender 5.3 toolbar pixels (within 2 px at display scale 1.04); Retina/other layouts still need a desktop look |
| F12 | Interaction demonstration | Virtual teacher cursor (large, high-contrast) shows Blender's own sequence: Object Mode → Tab → Edit Mode, select-mode key (1/2/3), clicking the toolbar tool or pressing its shortcut (key caps), click/select, drag/push/transform, Boolean shown as adding the cutter cube (Shift+A, a real native primitive in the compiled frames) and then Intersect (Boolean), modal header value with axis constraint, Adjust Last Operation panel and changing geometry. The Phone Stand Boolean practice decomposes its existing native cutter shorthand into Add, X/Y/Z scale, Y/Z move, and Difference learner actions, with read-only checks for the selected cutter's dimensions and center, and for the cutter being consumed by Difference (as many loose parts as at the step start, mesh changed; a whole-model match would never tick after an earlier step that was only close); novice action turns are separate, while pair turns combine cutter setup and leave Difference separate. The reference mesh is drawn in Blender's Object/Edit Mode look using the learner's own theme colours (wire, selected edge/face, vertex size) and viewport lighting, its solid in the teacher's own lavender (never the learner's grey, 2026-12-08), and labelled Teacher; it is never a real object in the learner's scene. Keep learner cursor, mode and UI independent. | P: drawn imitation of Blender UI and generated gestures, not modal event replay; theme colours approximate |
| F13 | Anchored visual guidance | At meaningful teaching beats, use geometry highlight/spotlight, visible arrow and local explanatory bubble next to the referent. Avoid covering player or learner work where possible. Ordinary operations get compact cues, not full spotlight every time. | S/P: latest restored arrows/callouts need desktop checks |
| F14 | Camera guidance | Overview and important geometry should be clearly framed. During the authored opening, smoothly follow the spoken referent from the whole model to the relevant geometry and interface region. Elsewhere, smoothly re-frame (view only) once at the start of each design chapter and at a first-visit Next stop; keep the learner's orbit when the referent is already visible. Never refocus within 1.5 s of learner input, and abandon a move as soon as the learner changes the view. In a lesson made of parts the learner begins with the whole model beside the panel, a section opens on all its parts, and the view then goes to each step's work when that is out of the picture, too small or seen from too near; adding, scaling and turning one part share one view. A **Reset view** button appears in the HUD while the learner's view has left the teacher's latest framing, and returns to it. A View clip (F15) goes round to the angle the author chose, under the same rules. | S/P: opening focus timing and desktop feel need checks |
| F15 | Coherent teaching script | Bind meaningful spoken explanation, highlighted referent, view, operation and result into one teaching beat. Explain before the relevant change or review its result; do not mechanically speak every tool or phase. Wait for actual audio completion before automatically advancing. Text budget (user-approved): one idea per spoken step. **Two lengths (user-approved 2026-12-06):** each spoken beat is generated as a detailed `speech` (at most 30 words: cause, geometric consequence, trade-off) and a concise `speech_short` (at most 10 words, same point); the player speaks and shows the concise one only while Practice turns are whole decisions, and the detailed one in one-step and one-feature turns, in Watch and whenever the learner replays a turn (`_concise`); tutorials made earlier have only `speech`, used for both; tool reasons at most 18 words, tips at most 20 words. The chapter-intro line/banner "Decision N: title" was removed by user decision 2026-12-06 (the title lives in the timeline list); a chapter opens with the Tab demonstration, then the tool card (one thing at a time). **Card density (user decision 2026-12-11):** action cards default to step name, current action, and the learner's necessary short instruction; no `Goal`/`Decision` heading or repeated full rationale. "Tell me more" reveals distinct step-specific design/fabrication reasoning from `why`; it does not repeat or replay the action cue. Design-reason beats remain visible verbatim while spoken; silent beats show their caption. The authored Phone Stand lesson separates Blender command knowledge, geometric construction and design/fabrication context across its steps; the overview establishes an upright one-piece FDM assumption, and the spoken text keeps printability claims conditional on actual dimensions and slicer checks. Design explanations should sound like a person noticing how the visible shape serves its use or fabrication condition, not a lecture or a tool definition; keep the reason and the modeling instruction in separate short beats. A beat may carry one illustration of a fabrication consequence, prepared at generation time (never generated during playback), with its caption and a provenance label (AI-generated illustration / web image with credit / author image). Like SSR's foundational concept button (user-approved 2026-12-05), the card then shows a "Why ›" button only (renamed from Concept, 2026-12-06); the picture appears when the learner opens it (playback holds while open) and closes on the next cue. **Clips (user-approved 2026-12-25):** before a step, the author can put in a clip in the Studio: Mode (say to switch mode, the hand on the mode menu), View (turn to an angle), Tool (what the tool is for; the step's motion is shown once and taken back). The player speaks its sentence, shows it large with the tool's icon, and lasts until the sentence has ended. | S/P: macOS say/afplay, timing and camera integration need runtime verification |
| F16 | First-visit guidance | Walkthrough stops: on a first visit, the first use of each CAD-specific tool waits with "Your turn" and a local Next after narration; it continues by itself as soon as the learner picks the same tool. Selected consequential beats also stop. Next is in the local card, not the main player. Acknowledgements persist per tutorial/cue. Replay proceeds automatically for acknowledged cues. No obligatory clicks for routine operations. | S; auto-continue reads the learner's active tool only |
| F17 | Learner autonomy / isolation | User and tutorial coexist in the same viewport. **While the teacher demonstrates, the learner's clicks and keys do not reach Blender (user decision 2026-12-28, `learner_lock.py`); turning the view and the player's own controls work.** On the learner's turn, while paused and after the end the learner can add/edit/delete their own objects, change mode/tool, orbit and use Undo independently at any tutorial position. Seeking, replay, close, library switch and generation never alter their geometry, selection, objects, scene, active tool or files. **No follow-along (user decision 2026-12-06, replacing the earlier Tab/select-mode and toolbar-tool follow-along):** the player never changes the learner's mode, select mode or active tool. On the learner's turn a checklist of their UI actions appears under the header (`turn_check.checklist`: Tab · Edit Mode, 2 · Edge select, Select the yellow edges m/n, Ctrl+B · Bevel), each with a check mark read from their own Blender state, and a callout arrow from the current action to its control (mode menu and select-mode buttons: estimated header positions, arrow ends just below the header; toolbar icon: `blender_look.toolbar_slot`; selection: the model). Draw-only. The first-visit tool stop still continues when the learner picks the tool themselves. **Tracing paper (user-approved 2026-12-05, replacing the teacher shown beside the learner):** the teacher's model and its whole demonstration are drawn on the learner's own model, at the origin of their active mesh (following it as it moves; read only), at the teacher's size, always present: in its own lavender colour (`TEACHER_SOLID`, user feedback 2026-12-08: the learner's grey made the two models look alike), nearly solid while the teacher models (`DEMO_ALPHA`), then semi-transparent during the learner's turn (`TRACE_ALPHA`, user-approved 2026-12-06) and on top of the learner's solid (depth pre-pass so only the teacher's front surface shows). **Target highlight:** during the learner's turn, in Edit Mode, the region this turn changes is additionally drawn in yellow with its outline on the traced teacher; when that region is most of the shape (> 60%, e.g. Each feature), only the yellow outline is drawn so the see-through teacher stays visible (2026-12-06). **Selection guide (user-approved 2026-12-06):** when a turn's tool needs a partial selection (Bevel: edges; Inset/Extrude: faces; from the teacher's first frame, `turn_check.selection_target`), those edges/face outlines are drawn in yellow on the traced teacher, and the card reads the learner's own Edit Mode selection (read only, every 0.7 s) as "Select the 4 yellow edges: 2/4", "Deselect 1 other edge" or "✓ 4 edges selected · now Ctrl+B". Draw-only: no data, selection, mode or Undo change. **Start turn (user-approved 2026-12-05):** after the overview, playback holds on "Your turn · Start from a Plane/Cube" so the learner begins from the teacher's base object with normal Blender operations, one prompt at a time ("Tab back to Object Mode", "Delete the other shape: X ▸ Delete", "Add it: Shift+A ▸ Mesh ▸ Plane", then ✓); the learner's scene is only read (`turn_check.start_state`), and while it is on the teacher shows only its traced base (no cursor, headers or follow-along). Since 2026-12-08 (user request) the learner builds their own base; since 2026-12-10 (user request) a cube lesson starts from Blender's default cube when it is the only mesh (no delete/add); other shapes already there are deleted first ("Delete the existing shape: X ▸ Delete"), then the base added with Shift+A; Skip is always available. **Turn-taking (user-approved 2026-12-05, Sketch-Sketch Revolution flow):** the teacher demonstrates one turn, then playback holds on a "Your turn" card (Replay, Skip). **Practice only (user decision 2026-12-08):** the Watch | Practice switch was removed; there is no mode row and the teacher always waits for the learner. (History: the learner chose the turn size in the HUD (user decision 2026-12-06: a two-mode switch **Watch | Practice**, default Practice. Practice turns are one feature each, fixed by design; Watch is freeform and never holds. The earlier Step/Feature/Decision/No-stops row was removed; `engine.turn_bounds` still supports STEP/CHAPTER internally but the UI no longer offers them; in Step a run of Shift+D copies is one operation, then the rest together).) Only now the target overlay appears; the teacher's explanation card is hidden. Every 0.7 s the learner's active mesh is read (never written) and judged on the design move, not exact numbers (user-approved 2026-12-05, `turn_check.py`): it is first fitted to the teacher's size and position (units and absolute size do not matter), then at least 70% of samples (spread over each triangle, not only centroids, so a skipped axis scale on a low-poly face is caught) of the surfaces this turn creates must be closer to the result than to the starting shape (surfaces it removes must be gone), and overall proportions must be roughly the teacher's (mean deviation < 3%, 90th percentile < 8% of size). The model must be roughly the teacher's size, shown or real (within 1/1.5–1.5×), else "Much bigger/smaller than the teacher's"; a missing design move is reported first ("Blue part not there yet"), so an untouched model is never called "smaller" — including when the turn only changes proportions (bounding-box proportions still the starting shape's, `turn_check.still_before`, 2026-12-06). The card follows Sketch-Sketch Revolution's minimal panels (user-approved 2026-12-05): "Your turn · step name" with ↺ Replay and Skip; after a match only "✓ Done" and Next, continuing after 2.5 s — no score (user decision 2026-12-05); how close to the teacher in mm, the teacher's value and reason appear only behind "Why?" (playback holds while open). The details report the deviation, not the learner's own value (e.g. their wall thickness). **No stops and closing the checklist (user decision 2026-12-06, replacing the short-lived Assist button and its sliders/toggles):** the turn-size row had a Watch option (removed 2026-12-08), and the turn checklist has its own × that hides it for the session. **Always one step, one card (user decision 2026-12-26):** every turn is one UI action, however well the learner does; the growing and shrinking of turns described next, and the thinning of help with it, no longer happen. **Shown once, then done (user decision 2027-01-02):** an action is demonstrated until the learner has done it right once; after that the step is named in one sentence and it is their turn at once. **Former adaptive turn size (user-approved 2026-12-06, removed 2026-12-26, `adapt.py`):** Practice turns start at one feature (since 2026-12-08: at one UI action, see below); two clean turns in a row (matched, no Replay, no Skip) grow the next turn one level (feature → whole decision); a struggling turn (Skip, two or more Replays, over 60 s without a match, or a wrong shape — "Differs from the teacher’s"/"Much bigger/smaller" — for over 20 s) shrinks it one level at once (→ one step) and shows the checklist again if the learner had closed it; at most one level per turn. "Next ›" after a match counts as a pass. A grown turn starts after the last passed step, never repeating it. The change is silent (no UI text, user decision). Each finished turn appends one line to a local study log `<Blender config>/excadmple/practice_log.jsonl` (lesson, steps, level, result, replays, seconds, wrong-shape seconds, next level); never committed or uploaded. Only playback state changes; the learner's scene is never touched. **One UI action at a time (user request 2026-12-08, Fusion-style):** turn sizes start finer than a step: ACTION → PAIR → STEP → FEATURE → CHAPTER (`adapt.LEVELS`, start ACTION). At ACTION the teacher stops inside a step's demonstration right after each UI action it shows — Tab into Edit Mode, the toolbar tool, the select mode, the selection — with its hand frozen, and a "Your turn" card names that one action ("Tab · Edit Mode", "Loop Cut · in the toolbar", "3 · Face select", "Select the yellow faces"); the action is checked read-only in the learner's own Blender (mode, active tool or a vertex-count change when a shortcut already ran the tool, select mode, selection) and playback continues 0.9 s after the ✓. Actions the learner has already done are not held. PAIR merges them into two holds (Tab + tool, select mode + selection); from STEP on only operation turns remain. The operation itself is the normal turn at the end of the step. Fine levels need longer clean streaks to grow (ACTION 4, PAIR 3). Asking for more — ↺ Replay or "How ›" — makes turns one level finer at once (e.g. 4 → 6 → 8 holds). Action holds never mark a step as built. **Spotlight (user feedback 2026-12-08: too many elements, no clear place to look):** while the teacher waits for the learner, everything is darkened (`DIM`) except the one place to look: the real toolbar button or header control (Blender's toolbar and header regions are dimmed around it, with the pulsing yellow frame), or the part of the model to click or build (screen box of the yellow items or of the region the turn changes); the HUD panel and the teacher's demonstration are dimmed too; the darkening lifts as soon as the learner presses a key or clicks in that turn (user feedback 2026-12-08: bright while operating), and the yellow frame (around the model part too) and arrow stay; the turn card stays bright and a big yellow arrow runs from it to the real control. During a one-action hold the top-left checklist is hidden (the card says the action). Draw-only. Positions of toolbar buttons are computed from Blender's own toolbar definition and UI scale; header positions are estimates at UI scale 1. **Say what first (user feedback 2026-12-08):** the overview opens with a greeting ("Hi everyone! Today, let’s design a phone stand.", `engine.greeting`, user feedback 2026-12-10); the start turn then says what we are doing ("Blender already gives us a cube, so we will start from it and change its shape step by step."), spoken and shown; before each step's demonstration the teacher says "Step 2 of 8: <step title>." and the hand starts only after that sentence; a banner at the top shows the current step while the teacher demonstrates; turn cards name the step ("Step 1 of 8 · Flatten the cube into the base") above "Now you · <action>" instead of a bare "Your turn". Step titles are spoken, so the generation prompt asks for plain novice actions of at most 7 words. **Explained, goal first, never blocking (user feedback 2026-12-08):** every hold says why that action, spoken and shown on the card (spoken = shown; full the first time each action is held, one line afterwards), and shows the step's goal first ("Goal: Extrude 2.4 · to the blue outline", from `turn_check.teacher_value`), with the result's blue outline visible during holds. A hold never cuts the teacher's sentence: it starts only once the voice has ended, and after the ✓ waits until its own explanation is read. The tool and the selection are held only after the teacher has finished explaining that stage. Selection is one item at a time: the next face/edge to click flashes on the traced teacher (filled for a face), selected ones turn green, and the card reads "Click the flashing face" / "Shift-click the next flashing edge · 2/4". At fine levels the operation turn says how to drag and finish (`blender_look.DRAG_HOW`). A learner who does a whole step in one go (tool, selection, drag) is not held back: once their model matches this step's result, the teacher skips its own demonstration to the step's reason (WHY) and the step counts as passed (`_learner_ahead`). A model untouched since the step began never passes a check (fingerprint `_learner_signature`), so small changes such as a lean or an inset cannot pass by themselves. Turn size changes per step, not per UI action; a skipped action makes the step's turn count as not clean. A loop-cut turn, which adds no surface, passes only when the learner's mesh has a new loop (≥ 4 vertices strictly inside along the ring axis, `turn_check.has_cut`). **Help that fades and comes back (user-approved 2026-12-06, `adapt.help_shown`):** guidance thins out as turns grow and returns where the learner is stuck. One-step turns show every guide at once; feature turns hold the yellow selection guide (and its count in the card and checklist, which then reads "Select the edges") back for 15 s; decision turns also hold the checklist back for 30 s. A wrong shape for 10 s brings the guides back and shows the teacher's value and reason directly on the turn card (no "Why?" button before a match, user decision 2026-12-06; no verdict on the learner's value); the highlighted part still missing after 40 s highlights ↺ with "↺ watch it again". The help that fits is ringed in yellow on the turn card. A guide once shown stays for the turn; no new controls. The wrong-shape status reads "Differs from the teacher’s · keep going or Ctrl+Z" (was "Shape differs").  **Real controls lit (user request 2026-12-08):** while the teacher picks a tool, and on the learner's turn for the current checklist action, a pulsing yellow frame is drawn on Blender's own interface, not on a drawn copy: the tool's button in the real toolbar (`toolbar_slot`) when the learner is in Edit Mode, else the real mode menu, because mesh tools exist in the toolbar only in Edit Mode; in the start turn, the real Add menu. Header positions are estimated from Blender's default header at UI scale 1 (`HEADER_BOXES`). Header and toolbar draw handlers only draw; nothing is activated. **Teacher first, then the learner; the operation in single actions (user request 2026-12-08):** every hold has two phases. First the teacher shows the action and explains what and why in its own voice ("I press Tab to go into Edit Mode: …"), card title "Watch", no dimming, at least `SHOW_SECONDS` and until the sentence ends; then "Now you" with one spoken instruction ("Your turn: press Tab."), spotlight and arrow. Doing it during the teacher's part counts. The operation itself is split into its own UI actions (`op_actions.py`): Add Cube/Cylinder/Cone → Shift+A ▸ Mesh ▸ <kind> · size typed in the Adjust Last Operation panel (Radius/Depth/Size) · a quarter-turn Rotation when the part lies another way · Location; Boolean → Face ▸ Intersect (Boolean) · its Operation in the panel when not Difference; typed Scale/Move → S or G, one axis, the number, Enter, one axis at a time (no toolbar tool hold for these); Duplicate → Shift+D, right-click · G per axis. Numbers are Blender units as the learner types them (printed mm said too); **scene in mm (user decision 2026-12-17, "改毫米", an approved exception to the no-scene-change rule):** while a lesson with `source_scale.mm_per_unit` is open, the player sets the scene's Unit System Metric, Unit Scale mm_per_unit/1000 and Length Millimeters (`runtime/scene_units.py`), so Blender shows and reads typed lengths in mm, and every typed length on the cards is in mm ("Location 0, 0, 8 mm"); display only, geometry and Undo untouched; the learner's own units are put back when the lesson closes (player closed, add-on disabled), unless the learner changed them meanwhile; lessons without a scale (Phone Stand) leave the units alone; each is checked read-only on the learner's mesh (vertex count up, selected part's size, axis-aligned size, centre, per-axis factor or move against the selection when the operation began, any change, or the step's match). The teacher shows each action in turn during OPERATE (key cap, label, its Adjust panel rows, hidden on the learner's turn where Blender's own panel sits) and holds before the next; the real Add or Face menu is framed in the header, Blender's Adjust panel (HUD region) when shown. PAIR merges the menu action alone and the typed values together. Drags (Extrude, Inset, Bevel, Loop Cut) stay one action. Generation allows up to 80 steps (`engine.MAX_STEPS`). | R: source-level confinement tested; desktop regression is release-critical; header frame positions need a check on macOS/Retina |
| F18 | Readability / input | Simple, readable UI scaled by Blender's display scale (Retina-aware; user-tuned to about two thirds of the earlier enlarged size): white rounded cards with black frames and a blue accent, large type and buttons, independently scrollable reasoning, movable/resizable panel. Clicks outside HUD/local Next pass through to Blender. No incidental mouse capture, duplicate entry points, or unrelated controls. | S/P: small-window and Retina fit need testing |
| F19 | Local configuration and persistence | Gemini API key configured once locally, never stored in Git or shown in Studio. Existing library, generation cache and confirmations survive upgrades; no hidden credential or data deletion. | S |
| F20 | Packaging and compatibility | Build/install native extension; stable extension ID maintained; syntax checks, registered regression tests and fresh-process backend import check. Legacy files may exist but are not the active UI. | S; no claim that all tests have passed on this exact revision |

**Do not reintroduce by default:** manual teacher recording/authoring, exposed AI settings, separate incompatible Studio UI, Watch/Follow or Repeat controls, including the Watch | Practice switch (removed by user decision 2026-12-08) (exception, user-approved 2026-12-05: the Replay/Skip buttons on the "Your turn" card), mandatory explanations for each operation, destructive live teacher scene changes, Puree, or arbitrary AI-generated executable Python.

## Code ownership and boundaries

All paths below are relative to `blender_native_tutorial/`. This is the current module map. The root add-on package is a lazy facade; `src/native_tutorial/tutorial/runtime/blender_adapter.py` still coordinates multiple runtime concerns and is the next cleanup target.

| Module | Owns | Features / dependencies |
|---|---|---|
| `puree_ui/native_extension.py` | Studio actions, macOS picker/drop, upload entry, library-to-player transitions, registration | F01–F06, F19; calls store/jobs/backend |
| `src/native_tutorial/tutorial/storage/library.py` | Persistent tutorial library and local files | F03–F05, F19 |
| `puree_ui/extension/studio_store.py` | Compatibility facade for tutorial storage | Existing Studio imports |
| `puree_ui/extension/studio_jobs.py` | Worker orchestration, credentials, isolated compile, ready callback, coarse dimensional check | F04, F10, F19 |
| `src/native_tutorial/tutorial/generation/worker.py` | B-rep/model analysis and Gemini prompts; structured lesson generation and illustrations, outside Blender UI | F04, F06, F09, F15 |
| `src/native_tutorial/tutorial/generation/decompose.py` | STEP B-rep to computed native steps (CadQuery/OCP, outside Blender) | F04, F10 |
| `src/native_tutorial/tutorial/generation/computed_lesson.py` | Joins computed steps with AI teaching text; repairs order/beats; exact mm 'how' text | F04, F07, F09, F15; pure logic |
| `src/native_tutorial/tutorial/generation/workflow.py` | Modeling workflow: executed operations only (operator, args, selection, mode, order, algorithm group); hash of what Blender executes; spec for the compiler. No teaching content | F04, F10; pure logic |
| `src/native_tutorial/tutorial/generation/validation.py`, `tools/workflow/build_workflow.py` | Executes a workflow with each Boolean solver in isolated Blender, compares with the original part, keeps the best run (solver written into the workflow), per-step geometry hashes, optional repeat check | F04, F10; numpy + Blender, no AI |
| `src/native_tutorial/tutorial/generation/tutorial_content.py`, `rule_content.py` | Tutorial content bound to one workflow by its operations hash (chapters, follow units, step text); `assemble` makes the player's lesson without changing an operation. Rule-based content R1–R8 (no AI) | F04, F07, F15; pure logic |
| `src/native_tutorial/tutorial/generation/model_readers.py`, `key_geometry.py`, `blend_reader.py` | Tutorial upload formats, measured geometry, isolated Blender file reader | F04, F10, F15 |
| `src/native_tutorial/tutorial/engine.py` | Lesson schema, native operator catalog validation, operation timeline, and geometry helpers | F06–F10, F15; pure logic |
| `src/native_tutorial/__init__.py` | Add-on metadata and lazy `register/unregister` forwarding | Blender package entry |
| `src/native_tutorial/engine.py` | Compatibility facade for `tutorial.engine` | Existing imports and direct `runpy` callers |
| `src/native_tutorial/tutorial/` | Public tutorial loading boundary; resolves one manifest and loads its declared lesson modules | F06–F17; lazy API, Blender-independent |
| `src/native_tutorial/tutorial/content/phone_stand/` | Built-in Phone Stand manifest and lesson data | F06–F10, F12–F16 |
| `src/native_tutorial/tutorial/modules/orientation/` | Opening narration, Blender vs. EXCAMPLE orientation, and overview presentation | F06–F08; pure content/view model |
| `src/native_tutorial/tutorial/modules/design_goal/` | Decision language/alternatives, validation, grouping, rationale, and presentation | F06, F09, F15; pure logic/view model |
| `src/native_tutorial/tutorial/modules/target_selection/` | Mode/target instructions, selection detection/progress, and presentation | F11, F12, F17; pure logic/view model |
| `src/native_tutorial/tutorial/modules/modeling_action/` | Teacher/participant action language, one-action choreography, control anchors, and checks | F11–F17; pure logic/view model |
| `src/native_tutorial/tutorial/modules/verification_recovery/` | Success/recovery language, geometry verdicts, progress, and learner-controlled recovery | F17; pure logic/view model |
| `src/native_tutorial/tutorial/visuals/` | Shared semantic cues and view-model primitives consumed by module-specific visual cue builders | F12, F14, F16; no Blender API |
| `src/native_tutorial/tutorial/runtime/teaching.py` | Teaching script validation, meaningful beat selection, cue keys, wait conditions | F09, F13–F16; pure logic |
| `src/native_tutorial/tutorial/runtime/guidance.py` | First-visit / repeat acknowledgement state | F16; pure logic |
| `src/native_tutorial/tutorial/compiler/native_compiler.py`, `compiler_cli.py` | Native operator allowlist execution and samples in isolated Blender | F10, F17; never execute teacher ops in learner scene |
| `src/native_tutorial/compiler_cli.py` | Compatibility entry point for the package compiler CLI | Existing build and subprocess callers |
| `src/native_tutorial/tutorial/runtime/teacher.py` | Reference frame state, offset/framing, virtual gesture timing, speech rendering/playback | F10, F12, F14–F17; no learner object/scene/tool/selection mutation |
| `src/native_tutorial/tutorial/runtime/camera.py` | Pure framing targets, view direction choice, easing and learner-idle rule | F14; no Blender API |
| `src/native_tutorial/tutorial/runtime/outline.py` | The panel's outline of a lesson made of parts: chapters, sections, parts, their tools, what is done and where to go on | F02, F07; no Blender API |
| `src/native_tutorial/tutorial/runtime/plain_steps.py` | One plain sentence per step for recorded lessons exported without wording; the author's own words win | F12, F15; no Blender API |
| `src/native_tutorial/tutorial/runtime/following.py` | What the card says when the learner's mode, selection or part is not what the step builds on | F17; no Blender API |
| `src/native_tutorial/tutorial/runtime/properties_guide.py` | Where the wrench tab, "Add Modifier" and the taught modifiers' rows are in Blender's Properties editor | F12; no Blender API |
| `src/native_tutorial/tutorial/runtime/turning.py` | Which way a turned part faces, and the turn between two meshes | F12; no Blender API |
| `src/native_tutorial/tutorial/runtime/blender_look.py` | Pure Blender-look vocabulary: mode/select-mode, modal header text, Adjust Last Operation rows, toolbar slot estimate | F11, F12; no Blender API |
| `src/native_tutorial/op_actions.py` | Lazy compatibility facade for `tutorial/modules/modeling_action/actions.py` | F17; pure logic |
| `src/native_tutorial/turn_check.py` | Lazy compatibility facade for `tutorial/modules/target_selection/` and `tutorial/modules/verification_recovery/` | F12, F17; pure logic |
| `src/native_tutorial/tutorial/runtime/adapt.py`, `guidance.py`, `teaching.py`, `attention.py` | Turn size (always one action) and help, acknowledgement state, semantic beats, and attention policy | F09, F13–F17; pure logic |
| `src/native_tutorial/tutorial/runtime/viewport_hud.py` | Shared Studio/Player layout, transport, overview text, scrolling, drag/resize and hit testing | F02, F03, F05–F08, F18 |
| `src/native_tutorial/tutorial/runtime/blender_adapter.py` | Blender runtime integration, clock/transport, draw handlers, modal routing, visual cues | F07, F10–F18; still the large coordinator |
| `src/native_tutorial/tutorial/content/phone_stand/` | Built-in Phone Stand manifest, lesson content, baseline fixture and geometry | F06–F10, F12–F16 |
| `puree_ui/build_native.py`, `build.py` | Native packaging, install, tests and local configuration | F01, F19–F20 |

### Interfaces to preserve

1. **Generation → playback:** structured, validated lesson containing overview, base, ordered steps, decisions and teaching scripts. Decisions partition steps; scripts reference operation IDs and phases. Keep older saved lessons readable or provide a non-destructive migration.
2. **Compiler → reference:** compiled native geometry frames and metadata are read-only input to playback. The compiler runs in an isolated process.
3. **Player → teaching:** transport selects semantic chapters; teaching selects cues, narration and confirmation. The visual layer must not redefine the timeline or write learner geometry.
4. **HUD → controller:** semantic commands and shared layout/hit testing. Contextual Next acknowledges the local teaching cue, not the next chapter.
5. **Teacher → learner:** read-only observation/projection in the learner viewport. Only the learner's own input or an explicitly requested modeling command may mutate learner CAD data. Legacy commands that do mutate data must never be invoked by automatic playback.
6. **Storage → generation/player:** local stable IDs, ready/error states, saved lesson paths and acknowledgement keys; no automatic deletion on navigation or update.

### Integration boundary and next extraction

`src/native_tutorial/tutorial.load_tutorial(...)` is the public loading boundary. It resolves a tutorial ID or file path, validates the lesson through the existing engine, and imports the modules named by that tutorial's manifest. `tutorial.run_generation_worker(...)` is the external-process generation entry point; generation implementation now lives under `tutorial/generation/`. Tutorial library persistence lives under `tutorial/storage/`. The built-in Phone Stand lesson and manifest live under `tutorial/content/phone_stand/`. Root-level engine/runtime and `puree_ui/extension/` modules remain compatibility entry points. The Blender draw handlers and modal routing now live in `tutorial/runtime/blender_adapter.py`; next, split that adapter into controller, event bridge and renderer modules. Keep the learner's scene, selection, mode, tool, and Undo stack read-only during teacher playback. Remove compatibility facades only after all in-repository consumers use the new package paths.

## Regression gate

The native builder invokes these existing pure-Python tests before packaging:

| Test | Scope |
|---|---|
| `puree_ui/test_playback_clock.py` | Phase/audio gating and decision grouping |
| `puree_ui/test_guidance.py` | First-time acknowledgement and replay |
| `puree_ui/test_teaching.py` | Script validity and meaningful teaching beats |
| `puree_ui/test_player_hud.py` | HUD controls, overview and scaled layout, no mode switch (Practice only) |
| `puree_ui/test_adaptive_turns.py` | Practice turns always one action; read-only, silent wiring; local study log; fading help by turn size and stuck type; detailed/concise explanation choice |
| `puree_ui/test_learner_isolation.py` | Source-level guards against teacher mutation, native compiler presence |
| `puree_ui/test_model_readers.py`, `puree_ui/test_tool_catalog.py` | Upload format rules; tool catalog validation |
| `puree_ui/test_computed_lesson.py` | AI cannot change computed geometry; order/beat repair; edges_on selector; Blender-habit recipe steps (floor plan, Inset, Shift+D, loose_parts) valid with exact mm text; designer soap dish decomposes to a 5-step tray with natural inner corners (needs CadQuery, skipped otherwise); explain-only prompt names the habits |
| `puree_ui/test_workflow.py` | Workflow holds no teaching fields; hash depends only on executed fields; solver choice changes only Booleans; spec executes exactly the workflow and validates; solver choice ranking and grade thresholds (numpy) |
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
- [ ] Phone Stand opens directly into a short final-model overview; select 01/02/03 and reselect same chapter; Play/Pause/Prev/Next/seek and Library behave as specified.
- [ ] All three fabrication-oriented decisions have matching readable rationale; ordinary operations remain quiet; actual visible selection, drag and geometry result agree.
- [ ] Tool arrow points to a valid region/cue in Object and Edit Mode; in Edit Mode the framed toolbar slot sits on the named tool's button (check default and changed UI scale, Retina, scrolled toolbar); header frames (mode menu, Add, select-mode buttons) are placed from Blender's own UI font widths and UI scale at runtime, not fixed Linux pixel positions (Mac report 2026-12-08); when that layout cannot be trusted (translated UI, folded header menus, add-on items drawn before Blender's, scrolled or too-narrow header, wide/multi-column or scrolled toolbar) the whole header or toolbar is framed instead, no arrow points at a guessed spot, and the words say where to look plus a shortcut (Shift+A, 1/2/3) (2026-12-08); geometry arrow, spotlight and bubble are visible, legible and do not unnecessarily cover learner workspace.
- [ ] UI is large on both a Retina and a non-Retina display; tool card shows the real Blender icon; cards avoid the teacher model and HUD where space allows.
- [ ] Follow-along: from Object Mode with your mesh active, start a chapter: when the teacher presses Tab your mesh enters Edit Mode with the same select mode; nothing else changes and one Toggle Edit Mode undo step appears. With no mesh active, or while you are dragging/typing, nothing switches and the card says what to do. Picking the shown tool continues a waiting tool cue.
- [ ] Teacher demonstration reads like Blender: Object → Tab → Edit Mode header, select-mode key and icons, toolbar click or key cap, modal header value with axis line, Adjust Last Operation panel. The learner's own mode, tool and header are unchanged.
- [ ] Chapter start and first-visit Next stops reframe smoothly once; orbiting, zooming or modeling during or shortly before a move is never overridden.
- [ ] First viewing: narration finishes, local Next appears on important cues and continues the same decision. Replay and reopen: acknowledged cues do not block; no Next in main HUD.
- [ ] Long narration finishes without truncation or overlap. Camera/focus does not prevent independent learner interaction.
- [ ] **Critical isolation test:** start a lesson, jump to decision 03, pause, create a learner Cube in Object Mode, change its dimensions and name, jump to 01, replay, pause, switch Library and reopen. Cube and edits remain. Repeat with an existing mesh in Edit Mode (add geometry, select, change tool, Undo); verify topology, active selection/mode, scene and Undo history are not overwritten by teacher playback.
- [ ] While tutorial plays, model with Blender tools, orbit/zoom and use keyboard shortcuts; unrelated mouse and keyboard events are not swallowed.
- [ ] With valid Gemini credentials, upload a simple STEP and optional TXT/JSON, verify generated script and native compilation, auto-open and persistent library. Try a malformed input and unsupported geometry: failures are explicit. Verify no key appears in logs or files committed to Git.
- [ ] Reinstall without losing saved tutorials, acknowledgement history, or credentials.

Use the built-in Phone Stand as a stable regression fixture; do not casually replace its semantic teaching behaviors just to make a new test pass. User-approved extension: it now has six native operations in five fabrication decisions (continuous body; lean within the self-supporting angle; printed edge detail; lip; cable notch open to the bed). **Rebuilt from the default cube (user-approved 2026-12-08, as the reference workflow for future generation prompts):** the learner starts from Blender's default Cube like the teacher; the first decision now flattens it (Scale) and splits the top with **Loop Cut and Slide** (Ctrl+R, hovered on a side edge, slide factor 0.652) before Extrude raises only the back strip — eight native operations. The earlier pre-split starter mesh hid the step learners need to select part of a face. Loop Cut is compiled as native Subdivide on the selected edge ring plus Move of the new loop (Blender's loopcut operators crash without a viewport region; the topology is the same); the teacher demonstrates it as Ctrl+R with a hover (no select-mode switch or selecting click, `blender_look.HOVER_OPERATORS`), the factor counting up in the header and the Adjust Last Operation panel; it is a CAD-specific (advanced) tool with the real toolbar icon. Steps carry feature groups (base; loop cut + back extrude; lean; edge; lip; notch), so a Practice turn on the back support covers the cut and the extrusion and four author-made schematic illustrations (`tools/make_example_visuals.py`). `tests/blender_live_test.py` compiles it with real Blender and checks the loop cut, the lean and the Boolean notch geometry (eight operations, 2026-12-08); it passed on Blender 4.2.3 and 5.3.0 (Linux, background mode), which is not a desktop/GPU check. On 5.3.0 the toolbar order, tool icon data, theme fields and the builtin shader names used by the player were also confirmed present. Add representative cases for complex geometry or new operations separately.

## Known gaps — not approved feature removals

- Per-icon toolbar positions are estimated, not read from Blender; true mouse-event replay is not implemented. Gestures and Blender-look headers are generated imitations, not recordings.
- The follow-along mode switch and camera framing rely on an input heuristic (pass-through events and window modal operators) that needs desktop validation. Tool icons are read from Blender's icon data files; a missing file falls back to the shortcut letter.
- Computed STEP steps cover prismatic bodies, slanted planar faces, cylindrical/conical holes and bosses, slots, and straight-edge fillets/chamfers. Other features (free-form surfaces, fillets on curved edges, rotated boxes) stay in the body envelope or are listed as simplified. Recipes cover open boxes with equal walls along Z and repeated identical holes/slots/bosses; other shapes (e.g. the L bracket) still use stock + envelopes. Full-round slot bevels use 99.5% of the radius because an exact half-width bevel leaves doubled vertices. Computed Booleans use Blender's Fast solver because in Edit Mode the Exact solver leaves a cut-through cavity inside-out and later Unions vanish. Long computed lessons (64 steps) play slower than their nominal time on the Linux test machine. Non-STEP reconstruction is limited to the operation and selector whitelist. Current dimensional comparison is not shape equivalence, fabrication validation, or original feature history recovery.
- Illustrations are AI-generated (Gemini image model, `EXCAM_GEMINI_IMAGE_MODEL`) at generation time and labelled as such; they illustrate assumed consequences, not measured outcomes. Web-image sourcing is supported by the schema (credit required) but not yet automated. The isolated compiler converts them to `<image>.rgba.z`; the player never adds images to the learner's .blend data.
- Pure Python and source checks are not proof of real Blender/macOS execution. v1.17.0 passed a full real-GUI playthrough on Linux/OpenGL; macOS/Metal and audio are not verified by the coding agent.
- v1.17.0 removed legacy code paths that were no longer reachable from the Library/Player: the Follow/Watch session, preview/overlay modes, the old dark side panel and N-panel player, the HTML player, the Puree web UI, and the legacy `apply_step` / `practice` operators (which could modify learner data).
- Previous generated lessons may retain older design reasoning; re-generation is needed for the revised prompt. Do not automatically overwrite them.

## Change report: Phone Stand teaching pass (2026-12-08)

Request: Improve the existing Phone Stand walkthrough as a complete novice Blender lesson, including command location, selected geometry, design rationale, intentional learner turns and adaptive compression.

Target feature IDs: F12, F15, F17.

Protected neighboring features: preserve the eight authored geometry operations and their compiled native Boolean result; preserve read-only learner-scene monitoring and the existing adaptive practice levels.

Files changed and why:
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: rewrite the overview, eight step instructions, five design-decision introductions and phase-bound teaching beats.
- `src/native_tutorial/op_actions.py`: expose the existing cutter shorthand as seven learner actions; check individual cutter dimensions and coordinates and the final geometry; group setup only at the pair level.
- `PHONE_STAND_TUTORIAL_DESIGN.md`: document the lesson progression, rationale layers, adaptive path, assumptions and next desktop review.

Behavior changes approved by user: Make the existing example teach every new Blender action to novices and compress familiar actions adaptively; preserve geometry compilation.

Regression tests run / outcomes: Not run in this pass.

Desktop checks performed / remaining: Blender desktop playthrough not performed; inspect the cutter selection and Difference action, loop-cut placement, bevel visibility and bed contact in the next playthrough.

Known limitations or unintended effects: Cutter feedback uses the active Edit Mode mesh and existing shape matcher; actual phone fit, print strength and slicer behavior are not established by this tutorial.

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

## Change report: Phone Stand install fix (2026-12-08)

Request: `build_native.py --install` stopped on the Mac after the Phone Stand teaching pass (test_teaching failed).

Target feature IDs: F12, F15, F17 (tests and the cutter check only; the lesson text is unchanged).

Files changed and why:
- `puree_ui/test_teaching.py`: the lesson now has authored OPERATE beats; the test checks the beat names the step's own typed value instead of asserting silence.
- `tests/test_native_tutorial.py`: timeline seek uses a fraction of the first step's duration (durations grew 4 s → 8 s).
- `puree_ui/test_adaptive_turns.py`: the cutter Boolean is now taught as Add, X/Y/Z scale, Y/Z move, Boolean; new check `joined` test.
- `src/native_tutorial/op_actions.py`: `cutter_center` optional; final cutter Boolean check `joined` (loose-part count via `islands`) instead of whole-model `match`.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: `_learner_parts` reports loose-part count (read-only).
- `tests/gui_playthrough.py`: simulated learner adds the cutter cube and types per-axis factors and moves.

Regression tests run / outcomes: unit 221 passed, 1 skipped; each `puree_ui/test_*.py` run standalone passes; GUI playthrough (Phone Stand, Xvfb) PASS with add, scale_x/y/z, move_y/z and boolean ticked.

Desktop checks remaining: on the Mac, the OPERATE beat ("Press G, Y…") is spoken in addition to the teacher's action narration ("I press G, Y…"); confirm whether that repetition is wanted.

## Change report: Script review batch 1 — voice and wording (2026-12-10)

Request: the user's script review (`SCRIPT_REVIEW_2026-12-10.md`): talk like a person, no key lists or shortcuts, no "Your turn", no "Step N of M", explain a mode/tool/concept before using it (in full the first time, "Tell me more" or Replay afterwards), and use a free natural macOS voice.

Target feature IDs: F11, F12, F15, F17 (narration, cards, turn text); generation prompt.

Protected neighboring features: learner autonomy (no scene writes added), local first-visit Next, STEP + context workflow, native operation results, turn checks.

Files changed and why:
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: each step has `intro` (reason first), `tool_intro` (first use of a tool) and `select_say`; SELECT/OPERATE script beats that spoke key lists removed; WHY beats rewritten.
- `src/native_tutorial/engine.py`: validates the new step fields.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: step label = step title only; step intro spoken; rewritten teacher lines (`_action_explain`) and learner lines (`_you_do`, `_you_line`) in mouse/menu words; "Tell me more" button on the turn card for concepts already explained; Replay explains in full again; card and status labels without shortcut keys.
- `src/native_tutorial/op_actions.py`: Add, panel, scale, move, Boolean and duplicate texts without key lists or "Your turn"; Boolean explained (Difference, cutter vs. cut).
- `src/native_tutorial/turn_check.py`: checklist labels without shortcut keys.
- `src/native_tutorial/attention.py`: tool cards no longer show the key-list `how`; not spoken again when the step has `tool_intro`.
- `src/native_tutorial/teacher.py`: `pick_voice` chooses an installed English Premium voice (Ava first), then Enhanced, else the system default; passed to `say -v`.
- `puree_ui/extension/step_worker.py` + `GenerationPromptTests`: prompt asks for `intro`/`tool_intro`/`select_say`, forbids key lists, "Your turn" and step numbers.
- Tests updated to the new wording; new `VoiceTests`, tool-intro-not-repeated test.

Behavior changes approved by user: all of the above (script review 2026-12-10; voice "免费的按推荐").

Regression tests run / outcomes: unit 228 passed, 1 skipped; each `puree_ui/test_*.py` standalone passes; GUI playthrough (Phone Stand, Xvfb) PASS, stops 2, tips 2, turns 6.

Desktop checks remaining: Mac voice (Ava Premium must be downloaded in System Settings ▸ Accessibility ▸ Spoken Content; otherwise the default voice is used); "Tell me more" button placement; overall flow by ear.

Known limitations: actions are still demonstrated by the teacher hand with keycaps and checked by typed-precision values (mouse drags to the real controls, approximate drag checks, camera focus, idle repeat and the ending recap are batches 2 and 3).

## Change report: Script review batch 2 — teaching with the mouse (2026-12-10)

Request: the teacher's hand goes to the real controls (no key caps); select first, then the tool; drag roughly instead of typed values; while the learner should drag, a looping arrow shows which way (the user's clarification of "repeat after ~10 s": a hint of the drag direction, not a repeated demonstration); Scale X, Y, Z shown separately.

Target feature IDs: F11, F12, F15, F17; generation prompt.

Protected neighboring features: learner autonomy (all new code reads the learner's scene only; the hint and the hand are draw-only), local first-visit Next, turn checks for non-drag operations, native operation results.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: `_control_point` (centre of a real header/toolbar control), `_toward` (hand travels and clicks), gesture phases `TOOLPICK`/`WAIT` (tool after the selection), `_handle_drag` (Scale/Move handle drags on the cutter or the selection), `_draw_drag_hint` (looping axis-coloured arrow from the learner's selection, the teacher's hand hidden meanwhile), `_late_points`, tool action for Scale/Move steps, `tool` sub-action check; fixed `_header_control_x` (used the box height as width).
- `src/native_tutorial/teacher.py`: `tool_after_select`; gesture durations; teacher frame for Scale/Move synthesized one axis at a time.
- `src/native_tutorial/adapt.py`: PAIR level groups select mode + selection, then the tool alone, when the tool comes after the selection.
- `src/native_tutorial/op_actions.py`: rough-drag checks (`TOL_DRAG` 15 %, `TOL_DRAG_SPAN` 4 %; stopping short counts only past half way), cutter `scale_tool`/`move_tool` actions, drag wording ("Drag the red handle · about 1.65×", no minus signs), `axis_frame`.
- `src/native_tutorial/blender_look.py`: `axis_progress`; modal header shows the axis being dragged.
- `puree_ui/extension/step_worker.py` + `GenerationPromptTests`.
- `tests/gui_playthrough.py`: optional `EXCAM_TEST_ROUGH` (drags off by a factor) and `EXCAM_TEST_SHOTS` (screenshots of each hold); simulated learner picks the Scale/Move tools.

Behavior changes approved by user: all of the above (script review 2026-12-10 and follow-up message).

Regression tests run / outcomes: unit 233 passed, 1 skipped; each `puree_ui/test_*.py` standalone passes; GUI playthrough (Phone Stand, Xvfb, drags 10 % off) PASS, all action holds ticked; screenshots checked: hand on the mode menu, the Face select button, the toolbar tools, the Add menu and the Scale/Move handles; looping arrow on the learner's turn.

Desktop checks remaining: on the Mac, the real gizmo handle position vs. the drawn handle at other zoom levels; whether 15 % feels right by hand; Retina scale of the arrow.

Known limitations: in the cable-notch step the teacher's model still shows the finished cut while its hand drags the cutter (the native compiler records the Boolean as one operation); extrude/inset/bevel drags keep their whole-step check.

## Change report: Calmer voice (2026-12-10)

Request: "说话也太快了"; the first sentence said only "Hi" and the player went on to the next action.

Target feature IDs: F11 (narration).

Files changed and why:
- `src/native_tutorial/teacher.py`: `voice_rate` (145 wpm, the playback speed changes it at most ±25 %, before 165 × speed up to 2×), `spoken_script` (350 ms after each sentence); `say` speaks directly instead of rendering a file for `afplay`; if the chosen Premium voice fails, the system voice is used once.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: `OVERVIEW_PAUSE` 2 s after the greeting/overview (was 1 s).
- Tests: `VoicePaceTests`; voice test follows the new call.

Regression tests run / outcomes: unit 236 passed, 1 skipped; each `puree_ui/test_*.py` standalone passes; GUI playthrough PASS (Linux plays no audio).

Desktop checks remaining: the cause of "only Hi" is not confirmed (no audio on the Linux test machine); check on the Mac that the whole greeting and overview are spoken before the first action.

## Change report: How to use each tool (2026-12-10)

Request: from Loop Cut on, the teacher did not say which select mode, which face, or how to use the tool ("how do I pull it up? the plus handle?").

Target feature IDs: F12, F15, F17; generation prompt.

Files changed and why:
- `src/native_tutorial/op_actions.py`: `_tool_use` — Extrude, Loop Cut, Bevel and Inset get one held action `use` ("Now I use it. A yellow handle with a plus sign…"), checked by the step's result; Bevel adds `segments` in the Adjust panel.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: the selection always names the select mode ("We are in Face select, so a click picks a whole face."); the hand's drag for `use`; Loop Cut: the hand points at a side edge the loop crosses, then slides along it (`_loop_hover`); looping arrow for the Extrude drag.
- `puree_ui/extension/step_worker.py` + `GenerationPromptTests`; `tests/gui_playthrough.py` skips `use`/`segments` (a real mouse is needed).

Regression tests run / outcomes: unit 237 passed, 1 skipped; standalone test files pass; GUI playthrough PASS (one earlier run failed at the start turn by catching its first 'waiting' state; the rerun passed); screenshots checked for Loop Cut, Extrude and the select-mode line.

Desktop checks remaining: whether the yellow handles are where the words say on the Mac; the first-turn 'waiting' flake in the GUI test.

## Change report: One arrow to a control (2026-12-10)

Request: "有些时候有两套箭头，一个是黄箭头，一个蓝箭头" — the two arrows pointing at the toolbar.

Target feature IDs: F12 (teaching card / spotlight). No other behaviour changed.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: `_turn_points_at_ui()`; while the learner's turn is open (not yet matched) the teaching card no longer draws its blue arrow to the control, so only the turn's yellow arrow points there. With no open turn the blue card arrow stays as before; during the teacher's demonstration the hand alone points.
- Tests: `MouseTeachingTests.test_one_arrow_to_a_control`.

Regression tests run / outcomes: unit 238 passed, 1 skipped; standalone test files pass; GUI playthrough PASS; screenshots checked (Bevel tool: one yellow arrow on your turn, the hand alone while watching).

Desktop checks remaining: confirm on the Mac that no second arrow appears in other turns (mode menu, select mode, Add menu).

## Change report: Verification of the module refactor (2026-12-11)

Request: verify the user's refactor commit 6e4ec8b ("Refactor EXCAMPLE tutorial modules and fix guidance").

Target feature IDs: F16 (local first-visit Next). No other behaviour changed.

Finding: `puree_ui/native_extension.py` set `backend.TOUR=...` when opening a tutorial. After the refactor `backend` is the lazy root facade, so this only added a shadow attribute there; the player kept its own empty `TOUR` in `tutorial/runtime/blender_adapter.py`. Effect: Next stops already acknowledged were asked again on every opening, and anything reading `native_tutorial.TOUR` (the GUI playthrough) saw no stop while the player waited on one, so the GUI test hung at step 0.

Files changed and why:
- `puree_ui/native_extension.py`: set `TOUR` on the runtime adapter module (`tutorial.runtime.blender_adapter`).
- `puree_ui/test_guidance.py`: `FacadeStateTests` — the Studio never rebinds an attribute of `backend` (fails without the fix).
- `tests/gui_playthrough.py`: the start turn's initial `'waiting'` state (before its first check) is not counted as a request to rebuild the cube.

Regression tests run / outcomes: unit 239 passed, 1 skipped; each `puree_ui/test_*.py` standalone passes; `build_native.py --install` passes (packaged backend verified); GUI playthrough PASS (before the fix: timeout at (0, TOOL) in 3 of 3 runs; eb97849 in the same container passed step 0); learner-scene writes (`bpy.ops`, `mode_set`, tool/selection setters) are identical before and after the refactor; screenshots checked (Bevel tool turn: one arrow; Boolean turn).

Desktop checks remaining: on the Mac, open the Phone Stand twice and confirm the Next stops seen the first time are not asked again; the longer Boolean card text is cut after three lines ("Difference subtracts the box from…").

## Change report: Compact action cards with transcript (2026-12-11)

Request: keep action cards simple; explain design reasoning in natural, conversational language rather than lecture-like blocks, and let learners review what was spoken on demand.

Target feature IDs: F08, F15.

Protected neighboring features: required mode/selection/tool prompts remain visible on the learner's turn; audio timing and first-visit stops remain unchanged; learner geometry and Blender state remain read-only.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: teacher action cards stay collapsed to step + action; learner action cards retain their concise current instruction. Removed the duplicate `Goal:` paragraph; the changed region is already shown in the viewport. `Tell me more` reveals the action explanation; if it is the same text just spoken, it is not spoken a second time.
- `src/native_tutorial/tutorial/generation/worker.py`: generation prompt asks for conversational, geometry-grounded rationale, no abstract Goal/Decision labels or lecture-like stacked explanations, and preserves concise action prompts.
- `FEATURE_CONTRACT.md`: F08/F15 now document compact defaults and the on-demand transcript rule.
- `puree_ui/test_adaptive_turns.py`, `puree_ui/test_teacher_presentation.py`: regression checks cover the compact action card, optional transcript and matching generation guidance.

Behavior changes approved by user: compact default action card; action explanations remain available through `Tell me more`; conversational reasoning, without `Goal`/`Decision` headings.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_adaptive_turns puree_ui.test_teacher_presentation puree_ui.test_computed_lesson` — 173 tests passed; `git diff --check` passed.

Desktop checks performed / remaining: no Blender GUI available in this environment; verify that `Tell me more` expands in place and that mode/selection prompts remain readable on macOS.

Known limitations or unintended effects: none identified in source-level review.

## Change report: Give “Tell me more” distinct design context (2026-12-11)

Request: align EXCAMPLE's “Tell me more” with aCADemy/CAD Observer: reveal additional information, rather than repeat the action narration. Keep the action card compact.

Target feature IDs: F08, F15.

Protected neighboring features: keep the current action prompt and explicit mode/selection guidance; do not change narration timing, lesson geometry, learner-scene autonomy or other controls.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: the optional expansion now uses the step's authored `why` (design/fabrication consequence, trade-off or verification cue), not the spoken action explanation. The button is omitted if the step has no distinct authored context; opening it only expands text and does not replay audio.
- `src/native_tutorial/tutorial/generation/worker.py`: align future generated tutorials with this information distinction.
- `puree_ui/test_adaptive_turns.py`, `puree_ui/test_teacher_presentation.py`: guard against falling back to an action transcript and keep the generation prompt aligned.
- `FEATURE_CONTRACT.md`: update F08/F15 and record this behavior.

Behavior changes approved by user: the user clarified that “Tell me more” should provide a different information layer, informed by aCADemy/CAD Observer, and should not merely expose the just-spoken line as a transcript.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_adaptive_turns puree_ui.test_teacher_presentation puree_ui.test_computed_lesson` — 173 passed; `blender --background --factory-startup --python tests/blender_live_test.py` — PASS (eight real native Blender operations); `git diff --check` — PASS.

Desktop checks performed / remaining: no GUI/display available (`DISPLAY` unset; `xvfb-run` unavailable); still need to verify the expanded text in Blender and capture the requested screenshots on a display-equipped machine.

Known limitations or unintended effects: the existing `why` content is authored step-specific reasoning; it may overlap conceptually with a chapter intro but is not the action narration. No new visual-generation path was added.

## Change report: Tie rationale to the completed visual turn (2026-12-11)

Request: keep design reasoning available, but make the teaching phase visual rather than labeling it with text; do not repeat a step-wide `why` at unrelated intermediate action pauses. Pair authored visual explanations with the completed geometry where available.

Target feature IDs: F08, F12, F13, F15.

Protected neighboring features: explicit mode/selection/tool actions remain; teacher playback and visual overlays remain read-only with respect to learner geometry, Blender mode, selection, active tool and Undo history.

Files changed and why:
- `src/native_tutorial/tutorial/modules/design_goal/presenter.py`, `modules/design_goal/__init__.py`: added and exported a pure `turn_context` view model that selects step rationale and its authored WHY illustration for the completed turn.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: removed step-level `why` from intermediate mode/tool/selection action cards; completed modeling turns can reveal that rationale and its authored illustration together. Removed the textual “Watch” title; the teacher cursor marks demonstration, while the learner spotlight/arrow marks the action phase. The card's accent follows those visual phases.
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: removed exact numeric targets from two `why` paragraphs; modeling values remain in the operation data and Blender-style operation display. Linked the existing bevel-resolution diagram to its reasoning beat.
- `src/native_tutorial/tutorial/generation/worker.py`: aligned generated content with the completed-turn and image-led disclosure rule.
- `puree_ui/test_adaptive_turns.py`, `puree_ui/test_teacher_presentation.py`, `tests/test_native_tutorial.py`: regression checks cover phase visuals, rationale timing and image pairing.

Behavior change approved by user: visual cues, not “Watch”/“Your turn” text labels, distinguish demonstration from learner action; rationale remains available at the completed operation/decision turn.

Regression tests run / outcomes: all six `puree_ui/test_*.py` regression files pass (139 tests total); `python3 -m unittest discover -s blender_native_tutorial/tests` passes (14 tests); Blender background live test passes all eight real native operations and prepares all three linked illustrations; `git diff --check` passes.

Desktop checks performed / remaining: no desktop GUI/display is available here (`DISPLAY` unset and `xvfb-run` unavailable). The three authored schematics were inspected, but the live card expansion and phase colours still need a GUI screenshot check.

Known limitations or unintended effects: illustrations appear only where the lesson has an authored illustration; this change does not add new illustrations to every step.

## Change report: Design-led synchronized opening (2026-12-11, superseded details)

Request: replace the object-naming introduction with a concise explanation of the Phone Stand's design choices, and move visual focus in sync with each spoken beat across the geometry, Blender interface and EXCAMPLE teaching layer.

Target feature IDs: F08, F12, F13, F14.

Protected neighboring features: learner scene, model, selection, mode, active tool and Undo history remain untouched; the opening only changes the view and draw-only overlays.

Files changed and why:
- `src/native_tutorial/tutorial/modules/orientation/content.py`, `presenter.py`, `__init__.py`: author design-led beats, each with a guidance type, speech, teacher action, learner action, participation mode and visual target; expose one beat plus its focus target at a time. The following report supersedes the beat count and cue colors.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: start camera/geometry focus alongside each sentence; transition only after both speech and camera motion finish; outline Blender regions and the EXCAMPLE HUD. The following report supersedes the blue/yellow distinction.
- `puree_ui/test_teacher_presentation.py`, `tests/test_native_tutorial.py`: cover beat order, rationale wording, synchronized runtime focus and phase colour semantics.
- `FEATURE_CONTRACT.md`: update opening and camera behavior; record this change.

Behavior changes approved by user: the opening teaches design reasoning rather than labeling visible parts; focus follows the narration; Blender's workspace and EXCAMPLE's teaching layer are introduced separately. The subsequent user decision uses yellow consistently for teaching and learner focus.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 85 passed; `python3 -m unittest discover -s tests` — 15 passed; `blender --background --factory-startup --python tests/blender_live_test.py` — PASS, all eight real native operations; `py_compile` and `git diff --check` — PASS.

Desktop checks performed / remaining: no desktop display is available here (`DISPLAY` unset; `xvfb-run` unavailable), so no live UI screenshots were captured. On Mac, verify the back/base geometry focus and Blender/EXCAMPLE interface frames remain synchronized with the spoken lines.

Known limitations or unintended effects: this report's beat count and color details are superseded by the following report; other lessons retain their generic overview until authored design-led beats are added.

## Change report: Separate opening content, actions and visual focus (2026-12-11)

Request: organize every spoken beat as modular teaching content, with instructional type, speech, teacher behavior, learner behavior/participation, visual referent and visual treatment stored separately. Revise the Phone Stand opening to start with the design task, explain the whole Blender workspace before individual regions, and synchronize geometry focus with speech.

Target feature IDs: F06, F08, F13, F14, F17.

Files changed and why:
- `src/native_tutorial/tutorial/modules/orientation/content.py`, `presenter.py`: represent each opening beat with independent fields; author eight units covering design task/reasoning, workspace overview, Blender region functions and the EXCAMPLE teaching layer.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: frame the whole workspace then its regions; move the camera to the leaning back/base, dim surrounding teacher geometry, and show a pulsing yellow arrow and target highlight. Use yellow consistently for teacher focus and learner action targets.
- `puree_ui/test_teacher_presentation.py`, `tests/test_native_tutorial.py`: check field separation, beat order, participation, focus cues and unified yellow behavior.
- `FEATURE_CONTRACT.md`: align opening, focus and target-color behavior with the module schema.

Behavior change approved by user: the opening begins “Let’s design a phone stand”; design reasoning, Blender interface functions and EXCAMPLE are separate spoken units. Teacher actions and visual focus are independent fields. Learners observe during this opening; later tutorial turns can use follow or do modes.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 85 passed; `python3 -m unittest discover -s tests` — 15 passed; `blender --background --factory-startup --python tests/blender_live_test.py` — PASS, all eight real native operations; `py_compile` and `git diff --check` — PASS.

Desktop checks performed / remaining: no desktop display is available in this environment (`DISPLAY` unset and `xvfb-run` unavailable), so live UI screenshots could not be captured. Verify yellow geometry/arrow and workspace focus on Mac.

Known limitations or unintended effects: geometric focus currently uses the authored Phone Stand's z-oriented geometry; other lesson types retain the generic overview until authored units are added.

## Change report: Separate geometry and interface spotlights (2026-12-11)

Request: make a focused Blender interface region visually dominant by dimming the other interface regions; reserve geometry dimming for geometry-focused beats; avoid layering multiple broad outlines during the workspace overview.

Target feature IDs: F08, F12, F13, F14.

Protected neighboring features: learner geometry, selection, mode, active tool and Undo history remain untouched. All dimming and focus marks are draw-only.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: map each interface beat to its Blender region, dim other interface regions, keep the EXCAMPLE teaching panel bright, limit geometry material dimming to the leaning back/base beats, and reduce workspace overview to one viewport frame.
- `puree_ui/test_teacher_presentation.py`: assert that geometry and interface focus use separate dimming paths.
- `FEATURE_CONTRACT.md`: record the corrected visual-focus rule.

Behavior change approved by user: interface focus now highlights one interface area while the other areas are dimmed; geometry is dimmed only when the narrated referent is geometry.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 85 passed; `python3 -m unittest discover -s tests` — 15 passed; Blender background live test — PASS, all eight real native operations; `py_compile` and `git diff --check` — PASS.

Desktop checks performed / remaining: screenshots provided by the user show the previous over-broad viewport/toolbar framing and dark model during interface focus. This environment has no Blender desktop display, so the corrected live appearance needs a screenshot check on Mac.

Known limitations or unintended effects: the EXCAMPLE panel is kept bright during other interface spotlights so the narration remains visible.

## Change report: Restore the lavender geometry focus (2026-12-11)

Request: keep the teacher model lavender, lightly strengthen the leaning back with a lighter lavender overlay, and make the pointing arrow use a distinct accent color.

Target feature IDs: F08, F12, F14.

Protected neighboring features: interface region spotlighting and learner geometry remain unchanged; all geometry emphasis is draw-only.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: remove the dark purple teacher material during geometry focus; replace the opaque gold face fill with a translucent light-lavender fill and edge; use the yellow arrow as a separate high-contrast cue.
- `puree_ui/test_teacher_presentation.py`: guard the lavender base, translucent focus, and distinct arrow treatment.
- `FEATURE_CONTRACT.md`: record the color correction.

Behavior change approved by user: geometry remains purple, the back is subtly brighter purple, and a yellow arrow points to it.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 85 passed; `python3 -m unittest discover -s tests` — 15 passed; Blender background live test — PASS, all eight real native operations; `py_compile` and `git diff --check` — PASS.

Desktop checks performed / remaining: user-provided screenshot confirms the previous gold-on-dark-purple result; the corrected live appearance still needs a Mac screenshot.

Known limitations or unintended effects: none identified in source-level checks.

## Change report: Connect the opening narration and interface focus (2026-12-11)

Request: add a visual arrow to Blender's highlighted interface regions, connect the Phone Stand design rationale to the Blender workspace in natural spoken language, and clarify the awkward base-object instruction.

Target feature IDs: F08, F12, F13, F14.

Protected neighboring features: only draw overlays and opening narration change; learner geometry, selection, mode, active tool and Undo history remain untouched.

Files changed and why:
- `src/native_tutorial/tutorial/modules/orientation/content.py`: connect the design task, leaning back, base, Blender workspace, interface regions and EXCAMPLE panel as one continuous spoken walkthrough.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: add a pulsing yellow arrow from the viewport toward the currently highlighted header or toolbar; replace “First we need a cube to start from” with “Let’s add a cube and shape it into the stand.”
- `puree_ui/test_teacher_presentation.py`, `tests/test_native_tutorial.py`: cover the interface arrows, conversational base prompt and narration/focus sequence.
- `FEATURE_CONTRACT.md`: record the scoped changes.

Behavior changes approved by user: the opening speaks about the design choices and their implementation as a connected walkthrough; the arrow identifies the focused Blender header/toolbar while each region is introduced.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 86 passed; `python3 -m unittest discover -s tests` — 15 passed; Blender background live test — PASS, all eight native operations; `py_compile` and `git diff --check` — PASS.

Desktop checks performed / remaining: reviewed the user-provided Blender screenshot. No desktop display is available in this environment, so the live arrow placement still needs a Blender screenshot check.

Known limitations or unintended effects: the interface arrow points to the highlighted region's edge, not a specific control within that region.

## Change report: Avoid previewing a tool in the design introduction (2026-12-11)

Request: remove the repeated Scale introduction before the Edit Mode and tool-selection actions.

Target feature IDs: F08, F11, F15.

Protected neighboring features: preserve the action order (Edit Mode before Scale in the toolbar), first-use tool teaching, learner action prompts and all scene-state invariants.

Files changed and why:
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: keep the step intro about the wide, low base and its stability; make `tool_intro` explain resizing the base without repeating the tool name.
- `src/native_tutorial/tutorial/generation/worker.py`: keep generated step introductions about design reasons, reserve tool explanation for `tool_intro`, and name the tool once when the teacher points to its control.
- `tests/test_native_tutorial.py`, `puree_ui/test_teacher_presentation.py`: guard the distinct design/tool lines and generation rule.
- `FEATURE_CONTRACT.md`: record the copy rule and regression results.

Behavior changes approved by user: the narration no longer previews Scale before the mode change; after entering Edit Mode, the teacher explains the tool's purpose while pointing to it, then asks the learner to click it.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation` — 86 passed; `python3 -m unittest discover -s tests` — 16 passed; `py_compile`, JSON validation and `git diff --check` — PASS. Running `puree_ui.test_adaptive_turns` alongside the teacher tests exposed three existing expectation mismatches outside this copy change (old opening text and old teacher-phase/arrow source assertions); these were left untouched.

Desktop checks performed / remaining: no desktop GUI screenshot available in this environment. The change is spoken copy only; the existing Edit Mode → Scale teacher action → learner click sequence is unchanged.

Known limitations or unintended effects: none identified in the scoped checks.

## Change report: Implement the reviewed Phone Stand storyboard (2026-12-11)

Request: implement the reviewed 00–05 storyboard with a connected design-led opening, explicit selection guidance, visual teacher-to-learner steps, concise visual sizing prompts, and the Boolean cutter selection clarified.

Target feature IDs: F06, F08, F11, F12, F13, F14, F15, F17.

Protected neighboring features: no automatic changes to learner geometry, selection, mode, select mode, active tool or Undo history; existing read-only action detection remains the source of learner progress.

Files changed and why:
- `src/native_tutorial/tutorial/modules/orientation/content.py`: connect the product purpose and design choices to a short Blender workspace tour, distinguish Object Mode from Edit Mode, and identify EXCAMPLE as the in-Blender teaching layer.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: add the EXCAMPLE-panel arrow, apply light local dimming during opening interface focus, and retain the spoken focus sequence.
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: make the first base turn a transition into shaping; state that every starting face is selected; remove participant-facing exact dimensions; specify the four Bevel edges; and avoid an irrelevant select-all hold before Boolean.
- `src/native_tutorial/tutorial/modules/modeling_action/actions.py`: use the teacher's visible geometry as the target for Scale, Move, Extrude, Inset, Bevel and cutter setup prompts, while retaining the existing read-only checks and the explicit four-segment Bevel adjustment.
- `tests/test_native_tutorial.py`, `puree_ui/test_adaptive_turns.py`, `puree_ui/test_teacher_presentation.py`: cover the revised opening, visible-target language, Boolean prerequisite and focus treatment.
- `FEATURE_CONTRACT.md`: align the current opening spotlight rule and document the implementation.

Behavior change approved by user: the opening and each modeling action follow the reviewed storyboard. Participants are told which mode, selection mode, geometry and control to use; they match the teacher's visible outline instead of being asked to interpret unexplained Scale/Inset/Move ratios. Boolean practice adds a separate cutter mesh part inside the stand object and guides selection of only that cutter before Difference.

Regression tests run / outcomes: `python3 puree_ui/build_native.py --install --blender /usr/bin/blender` — PASS, packaging suites passed, extension archive built and installed to a temporary Blender profile, and the installed backend imported successfully; the seven standalone UI suites including adaptive-turn coverage — PASS; `python3 -m unittest discover -s tests -v` — 17 passed; `blender --background --factory-startup --python tests/blender_live_test.py` — PASS, all eight native Blender operations; `py_compile`, JSON validation and `git diff --check` — PASS.

Desktop checks performed / remaining: Blender 4.3.2 is available, but this environment has no Xvfb/display, so the interactive GUI walkthrough and screenshots could not be captured. The background native-operation test verifies geometry only; it does not verify live arrows, dimming, audio or control placement.

Known limitations or unintended effects: check the local dimming strength, EXCAMPLE arrow placement, and live Blender control highlighting on the Mac before treating the storyboard visuals as fully verified.

## Change report: Fix opening overlays and selection guidance (2026-12-11)

Request: implement the external GUI review findings for f1244cb; this is our implementation work, while the other AI supplied verification.

Target feature IDs: F11, F12, F14, F15, F17.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: keep the learner-turn spotlight out of the opening sequence (the opening has its own region spotlight); flatten geometry line endpoints for Blender's `LINES` batch; state the count and Shift-click behavior for multi-edge selection.
- `src/native_tutorial/tutorial/modules/target_selection/logic.py`: replace confusing extra-selection counts such as “Deselect 24 other edges” with “Deselect the extra edges/faces.”
- `src/native_tutorial/tutorial/content/phone_stand/lesson.json`: make clear the default cube already starts with all faces selected and orange, so there is no separate selection action to perform.
- `src/native_tutorial/tutorial/generation/worker.py`: align generated drag instructions with the visual target: name the visible handle/direction and match the teacher outline; do not invent a rough ratio or magnitude.
- `puree_ui/test_teacher_presentation.py`, `puree_ui/test_adaptive_turns.py`, `tests/test_native_tutorial.py`: add regression coverage for line endpoint shape, spotlight layering, selection language, and generation-prompt alignment.

Behavior change: bug fixes and clarification only. Learner scene, geometry, selection, mode, active tool and Undo remain read-only.

Regression tests run / outcomes: `python3 -m unittest puree_ui.test_teacher_presentation puree_ui.test_adaptive_turns` — 167 passed; `python3 -m unittest discover -s tests` — 17 passed; all 11 standalone `puree_ui/test_*.py` suites passed; `python3 puree_ui/build_native.py --install --blender /usr/bin/blender` — packaging checks, archive build, install and fresh-process backend import passed; `blender --background --factory-startup --python tests/blender_live_test.py` — all eight native operations passed; `py_compile`, lesson JSON validation and `git diff --check` — passed.

Desktop checks performed / remaining: no Xvfb or desktop display is available here, so I could not produce GUI screenshots or verify live panel readability, opening arrow placement, and geometry highlights in Blender.

Known limitations or unintended effects: the default cube's all-face selection is already complete when the tutorial begins, so the participant observes that state rather than being asked to repeat an action Blender has already done.

## Change report: Restore readable panel focus and keep the HUD visible (2026-12-12)

Request: repair the corrupted `4cd7f46` files, make the light EXCAMPLE panel tint actually transparent, and keep the HUD clear of Blender's open right sidebar.

Target feature IDs: F02, F06, F08, F18.

Protected neighboring features: preserve the reviewed opening sequence, speech and focus cues, learner scene state, selection, mode, active tool and Undo history.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: restore the full text file from `340831e`; apply alpha blending locally when drawing the light panel tint; compute the visible HUD width before Blender's right `UI` region and use it for drawing, focus placement, callout collision and mouse hit testing.
- `puree_ui/test_teacher_presentation.py`: check alpha blending in the panel tint and ensure the HUD width ends before Blender's right sidebar.
- `FEATURE_CONTRACT.md`: restore the full text document from `340831e` and record this repair.

Behavior change: the 12% tint is composited transparently instead of replacing the HUD panel with a dark opaque rectangle. When Blender's right sidebar is open, EXCAMPLE's HUD and controls remain in the unobscured portion of the viewport. No narration or modeling behavior changes.

Regression tests run / outcomes: `python3 puree_ui/test_teacher_presentation.py` — 82 passed; `python3 -m unittest discover -s tests -v` — 17 passed; all 11 standalone `puree_ui/test_*.py` suites passed; `python3 puree_ui/build_native.py --install --blender /usr/bin/blender` — packaging suites passed, extension built and installed, installed backend import passed; `py_compile`, UTF-8/NUL checks and `git diff --check` — PASS.

Desktop checks performed / remaining: this environment has Blender 4.3.2 but no Xvfb or desktop display, so live GUI screenshots are unavailable. The corrected panel tint and sidebar placement still need the requested desktop screenshot check.

Known limitations or unintended effects: a narrow viewport may leave less width for the HUD while the sidebar is open; that layout still needs a live screenshot check.

## Change report: Keep the model and arrows visible beside the panel (2026-12-12)

Request: fix the issues found when checking `73946a4`. With Blender's right sidebar open, the panel moved left and covered the model and the teacher's header pill. The Object Mode and toolbar arrows were missing in the opening. The Bevel card said "Click the flashing edge" while four edges were expected.

Target feature IDs: F06 and F08 (opening focus arrows), F11 and F12 (teacher cues and action card), F14 (teacher camera framing).

Protected neighboring features: the reviewed opening sequence and narration, the HUD layout and sidebar avoidance from `73946a4`, the transparent panel tint, and learner autonomy. Learner scene, selection, mode, select mode, active tool and Undo stay untouched; only the view moves, as before.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/teacher.py`: new `VIEW_SHIFT` hook and `shifted_location`. When the teacher frames a referent, the view centre moves sideways so the referent sits in the middle of the area the panel leaves free. `view_goal` stays unshifted, so "is the view framed" checks still work.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`:
  - `_free_right` and `_free_view_shift` give the free screen area, between the toolbar and the open panel.
  - The teacher header pill is clamped to that area.
  - New `_visible_top` and `_visible_left`: with region overlap the 3D view runs beneath the header, tool header and toolbar. The Object Mode, header and toolbar arrows now end at those visible edges instead of being drawn underneath them.
  - The select action card counts the target elements, for example "Select the 4 flashing edges".
- `puree_ui/test_teacher_presentation.py`: new regressions for the four-edge card title, the free-view shift, and the visible arrow edges. Updated the old pinned arrow coordinates.

Behavior change: with the sidebar open, framed parts appear left of the EXCAMPLE panel, and the teacher pill no longer sits behind it. The Object Mode and toolbar arrows are visible during the opening. Multi-element selection cards name the count. No narration, generation rule or modeling behavior changes, so the generation prompt is unchanged.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 255 passed, 1 skipped.
- All standalone `puree_ui/test_*.py` suites: passed.
- Build and install into a Blender 5.3 test profile: passed.

Desktop checks performed / remaining: GUI runs used Blender 5.3 under Xvfb at 1600×1000 with the sidebar open.
- Opening capture: PASS, 0 tracebacks. The mode and toolbar arrows are visible, and the model sits left of the panel.
- Full playthrough: PASS (272 s, cues 37), 0 tracebacks. All action holds were ticked. The Bevel card read "Select the 4 flashing edges", and the model and pill were left of the panel in the step screenshots.
- Not checked: a real Mac desktop (Retina scale, a different sidebar width) and audio.

Known limitations or unintended effects:
- The shift applies only when the teacher frames a referent. If the learner orbits the view themselves, the model can still be behind the panel.
- The Object Mode arrow ends at the tool-header strip just below the menu, because Blender draws that strip above the 3D view.
- The Bevel holds repeating once in the full run is not a product bug. Instrumented run (PASS, 269 s): `tests/gui_playthrough.py` deliberately presses Replay on the second learner turn, which is step 4 (Bevel). The rewind re-asks select, drag and Segments. The Edge button and Bevel tool holds stay ticked because they are still satisfied. A learner sees the repeat only after pressing Replay.

## Change report: Tool card after the selection in select-first steps (2026-12-12)

Request (user report): in the first step a Scale card flashed up with nothing said. Then the learner was asked to pick Face select, and only after that to use Scale. The order looked wrong.

Cause (verified with a traced GUI run):
- The generated first-use tool card is tied to the timeline's TOOL stage.
- In select-first steps (`teacher.tool_after_select`), the teacher's hand and the action holds already pick the tool after the selection.
- The card is silent because every step has a `tool_intro`, which the tool hold speaks instead.
- Because it has a tip, the card also stopped for Next before the selection.
- Affected steps: 0 Scale, 2 and 6 Extrude, 3 Move, 4 Bevel, 5 Inset.

Target feature IDs: F11 and F12 (teacher cues and action cards), first-visit tool cards.

Protected neighboring features:
- Tool-first steps keep their TOOL-stage card unchanged: hover tools such as Loop Cut, and steps with no selection.
- Scripted beats are unchanged.
- Learner autonomy, narration text and generation rules are unchanged, so the generation prompt does not change.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`:
  - New `_stage_beat`: in select-first steps the generated tool card is not shown in the TOOL stage.
  - With action holds (ACTION and PAIR levels), the card's words (why this tool, tip, menu path) become "Tell me more" on the tool hold, through `_tool_card_more`. The hold still speaks `tool_intro` when the learner is asked to pick the tool.
  - Without action holds, the card appears in the SELECT stage once the teacher's hand moves to the tool (gesture phase TOOLPICK).
- `puree_ui/test_teacher_presentation.py`: new regression covering the TOOL and SELECT stages, holds on and off, a tool-first step, and the tool hold's "Tell me more".
- `tests/gui_playthrough.py`: the simulated learner may open "Tell me more" on a tool hold, and that counts toward the required tips. It fails if the button does not open.

Behavior change:
- Card order in step 0 is now Edit Mode, then Face select, then "Click Scale" with "Tell me more".
- At action-hold levels, select-first steps no longer stop for a separate first-visit Next on the tool card. Its content is one click away on the tool hold.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 256 passed, 1 skipped.
- All standalone `puree_ui/test_*.py` suites: passed.
- Traced step-0 GUI run (Blender 5.3, Xvfb): no Scale card before Face select. "Click Scale" shows "Tell me more".
- Full GUI playthrough: PASS (249 s; Next stops 2, previously 5; tips 2, both from tool holds), 0 tracebacks. All action holds were ticked.

Desktop checks remaining: a real Mac, with audio.

Known limitations: none known. The card without action holds was checked only by unit test, not in a GUI run.

## Change report: One spoken card per toolbar tool (2026-12-12)

Request (user report): tool cards look like a second system next to the narration. Seen on Scale and Loop Cut.

Cause (verified by a traced GUI run that logged speech and cards side by side):
- In Loop Cut, the generated first-use tool card ("Loop Cut divides the base across its full width…", Next) appeared while the voice read the step introduction. The card itself was never spoken.
- About 1.4 s later the spoken tool hold replaced it with different words ("Loop Cut draws a line… I click Loop Cut").
- The earlier select-first fix covered only steps that select first. Loop Cut picks its tool first.

Target feature IDs: F11, F12 and F15 (teacher cues, action cards, spoken = shown).

Protected neighboring features:
- Scripted beats are unchanged.
- Cards for operations that are not toolbar tools are unchanged. Intersect (Boolean) is spoken and shown with the same words.
- Levels without action holds keep the tool card, after the selection in select-first steps.
- Narration, generation rules and learner autonomy are unchanged, so the generation prompt does not change.

Files changed and why:
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: `_stage_beat` drops the generated tool card whenever action holds are on and the step has a toolbar tool. The spoken tool hold is then the only tool card. `_tool_card_more` now gives "Tell me more" (why this tool, tip, menu path) to every first-use tool hold, including tool-first steps.
- `puree_ui/test_teacher_presentation.py`: the regression covers Loop Cut with and without holds, and checks that authored beats are untouched.

Behavior change: at action-hold levels, the learner sees one tool card, the "Click <tool>" card, while hearing its words. The former card's content is behind "Tell me more".

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 256 passed, 1 skipped.
- All standalone `puree_ui/test_*.py` suites: passed.
- Full GUI playthrough with speech and card logging (Blender 5.3, Xvfb): PASS (251 s), 0 tracebacks.
  - The only remaining generated tool card was Intersect (Boolean), with speech equal to its card text.
  - Tips 2: Scale and Loop Cut "Tell me more".
  - All action holds were ticked.

Desktop checks remaining: a real Mac with audio.

Known limitations:
- If the learner already holds the right tool, the tool hold is skipped and its "Tell me more" is not offered for that step.
- The Boolean card explains the subtraction before the cutter box is added.

## Change report: Say what is over-selected and how to fix it (2026-12-12)

Request (user report): "Deselect the extra edges" was not understandable. It said neither which edges nor how to deselect them.

Target feature IDs: F12 (learner action card, live selection guide).

Protected neighboring features: selection checking, counts, check marks and the one-at-a-time guide are unchanged. Text only, plus a wider card when the line is long. No teaching or generation rule changes, so the generation prompt does not change.

Files changed and why:
- `src/native_tutorial/tutorial/modules/target_selection/logic.py`: new `extra_text`, used by `selection_text` and `pick_text`. Example: "24 other edges also selected · click a flashing edge without Shift to start over". A plain click replaces Blender's selection.
- `src/native_tutorial/tutorial/runtime/blender_adapter.py`: the action card widens to fit its unwrapped status line.
- `puree_ui/test_teacher_presentation.py`, `puree_ui/test_adaptive_turns.py`: expected texts updated.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 256 passed, 1 skipped.
- All standalone `puree_ui/test_*.py` suites: passed.
- Full GUI playthrough: PASS (252 s). A screenshot of the Bevel step (4 of 4 edges selected, 24 extra) shows the full line on the card.

Desktop checks remaining: a real Mac.


## Change report: Separate the modeling workflow and its validation (2026-12-15)

Request (user, research plan P1): keep the modeling workflow apart from tutorial content, so one validated operation sequence can be reused with different content (rule-based now, AI-assisted later in P2). Do not fix one Boolean solver for all models: try both during validation and keep the one that matches the original part. Keep Gemini generation; add rule-based content later (approved F04 change).

Target feature IDs: F04 (generation pipeline), F10 (native results).

Protected neighboring features: the existing upload → Gemini → compile path, saved tutorials, the player and every teaching feature are unchanged. Nothing in the running product calls the new modules yet.

Files changed and why:
- `src/native_tutorial/tutorial/generation/workflow.py` (new): `workflow.json` = operations only (`id`, `operator`, `args`, `select`, `mode`) plus `algorithm_group` and `label` from the decomposition; source file sha256 and solid count; decompose version. `operations_hash` covers only what Blender executes. Three groupings are named apart: algorithm group (workflow), chapter and follow unit (content, next step).
- `src/native_tutorial/tutorial/generation/validation.py` (new): executes the workflow with Fast (`FLOAT`) and `EXACT`, compares each final mesh with the original part (same measures and grades as the benchmark), keeps the better run (grade, then deviation), writes the solver into the workflow with a validation summary, saves `validation.json` (all runs, per-step geometry hashes) and `compiled.json` (the chosen run's intermediate geometry). `--repeat` executes the chosen run again and records whether every step's geometry is identical.
- `tools/workflow/build_workflow.py` (new): STEP → workflow, reference, validation, compiled geometry.
- `puree_ui/test_workflow.py` (new).

Regression tests run / outcomes:
- `python3 puree_ui/test_workflow.py`: 5 passed (2 skipped without numpy); with the CAD Python: 7 passed.
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 259 passed, 9 skipped, 5 failed. The 5 failures are the Phone Stand narration tests that already failed after merging remote commits (e.g. `test_greeting_before_the_overview`); unchanged by this work.
- Two synthetic parts end to end: `C08_cyl_boss_on_box` (both solvers exact; EXACT kept, deviation 0.06 %), `B04_leaning_wall` (Fast wrong 23 %, EXACT exact). Repeat check: every step's geometry identical for both.

Desktop checks remaining: none (no player change).

Known limitations: when a STEP holds several solids only the first is rebuilt and compared (recorded as `source.rebuilt_solid`); the reference is tessellated at 0.05 mm, coarse for very small parts; reproducibility checked on two parts only; ties between solvers go to the smaller sampled deviation.


## Change report: Rule-based tutorial content for a validated workflow (2026-12-15)

Request (user, research plan P1): a non-AI tutorial from the validated workflow, with written rules; algorithm group, tutorial chapter and learner follow unit as three separate things; several contents can reuse one workflow (P2 compares rule-based and AI content on the same operations). Keep the Gemini path.

Target feature IDs: F04 (generation), F07 (decision chapters: new provenance `rule-generated`), F15 (script), and the player's turn unit (`timeline.turn_unit`).

Protected neighboring features: Gemini generation, saved tutorials and the Phone Stand are unchanged; lessons without `follow_unit` keep the algorithm-group turn exactly as before. Learner autonomy, HUD and interaction modules are untouched.

Files changed and why:
- `generation/tutorial_content.py` (new): content format `excample.content.v1` (chapters, follow units, step text), `check` (hash and coverage) and `assemble` (lesson = workflow operations unchanged + content; refuses content made for other operations).
- `generation/rule_content.py` (new): rules R1–R8 stored in every generated content: operation text from operator and measured arguments; Boolean/Bevel/Inset are key; algorithm group → family → phase (start block, shape body, edges, holes); chapters = runs of one phase (split over 24 operations); follow units = one top-level feature (split over 12); one fixed opening sentence per chapter and one fixed sentence per first use of each key operation; no inferred design intent.
- `timeline.py`: `turn_unit` uses the step's `follow_unit` when present, else the algorithm group as before.
- `modules/design_goal/logic.py`, `runtime/viewport_hud.py`: chapter provenance `rule-generated` ("Generated by rules from the build steps").
- `puree_ui/test_workflow.py`: rule content tests.

Regression tests run / outcomes:
- `python3 puree_ui/test_workflow.py`: 12 passed (2 more with numpy).
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 264 passed, 9 skipped, 5 failed (the same pre-existing Phone Stand narration failures).
- Assembled rule lessons for `C08_cyl_boss_on_box` and `B04_leaning_wall` compiled in Blender: every step's geometry hash equals the validated run's.
- Full GUI playthrough (Blender 5.3, Xvfb) of the rule-based `B04_leaning_wall` tutorial from the Library: PASS (247 s, 6 learner turns, auto-check accepted a built turn, 0 tracebacks). `C08` (7 operations) played every action hold but ends with the harness check "no learner turn was auto-checked": too short for the adaptive level to reach a whole-feature turn.
- Phone Stand GUI playthrough: FAIL ("action hold did not tick move_y") on this change AND on the previous commit without it, so it comes from the merged Phone Stand narration commits, like the 5 unit failures. Not addressed here.

Desktop checks remaining: a real Mac; a person following a rule-based tutorial.

Known limitations: rules know only operator kinds, measured values and decomposition names, so chapters are build phases, not design decisions, and spoken text is generic; long carved parts become long "Shape the body" chapters; cut/add titles name the primitive, not the feature's purpose.

## Change report: Pipeline viewer and light authoring of tutorial content (2026-12-15)

Request (user): a separate, Blender-independent page that shows how far each part gets through the pipeline (NoteIt-style chapters/steps/notes), with light authoring; then (user, after the P1 playthroughs) verify that viewer edits are saved, read back and exported as content without changing the workflow, and explain why the GUI harness's turn count differs from the content's follow units. Reordering or changing operations is explicitly out of scope (it is workflow generation, needs re-validation).

Target feature IDs: F04 (generation: a second content from authoring, bound to the same workflow). Player features are unchanged.

Protected neighboring features: workflow.json, validation.json and the rule content.json are never modified (edits go to `content.<name>.json` / `lesson.<name>.json`); Gemini generation, saved tutorials, Phone Stand and the player are untouched.

Files changed and why:
- `tools/workflow/export_viewer.py` (new): packs workflow, validation runs, rule content, playthrough result, reference mesh and each step's final geometry into one JSON for the viewer.
- `tools/workflow/viewer/index.html` (new): original part and per-step geometry (3D), both Boolean solver runs, algorithm groups vs chapters vs learner turns on one operation axis, volume vs original per step, rule notes (concise/verbose, text/text+image), and authoring of chapter/turn titles and boundaries and step title/how. Edits save to the artifact's shared store (`edits/<model id>`, with the workflow hash). Model data is not committed.
- `generation/tutorial_content.py`: `apply_edits(wf, content, edits)`: new chapters/follow units/step text from an edits document; refuses edits for another operation sequence, non-text fields, bad emphasis or boundaries; re-checks coverage; chapter provenance `author-written` when changed; generator `rules+author`.
- `tools/workflow/apply_edits.py` (new): FOLDER + edits JSON → `content.author.json`, `lesson.author.json`.
- `puree_ui/test_workflow.py`: `test_viewer_edits_change_teaching_not_operations`, `test_viewer_edits_cannot_touch_operations`.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui/test_workflow.py`: 14 passed.
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 266 passed, 9 skipped, 5 failed (the same pre-existing Phone Stand narration failures).
- Viewer page in Chromium with an in-memory store: renaming a chapter, editing a how-text, adding a turn and a chapter boundary saved one `edits/<id>` document; after reload the page showed the edited chapters. That document written to and read back from the real artifact store was identical (test document then deleted).
- `apply_edits` on S_45007 with that document: workflow.json and content.json unchanged (sha256), schema valid, same operations hash; the player's FEATURE turns equal the edited follow units and CHAPTER turns the edited chapters; the edited lesson compiled in Blender with every step's geometry hash equal to the validated run.
- Turn count: the GUI harness counts only multi-step turns. The player's turn size is adaptive (ACTION → PAIR → STEP → FEATURE → CHAPTER) and follow units apply at FEATURE; the simulated learner, which skips actions needing real clicks, stayed at ACTION/PAIR in all five P1 playthroughs, so follow units were not exercised there. Checked directly instead: for all five P1 lessons, `turn_bounds(FEATURE)` equals content.json's follow units and `turn_bounds(CHAPTER)` its chapters.

Desktop checks remaining: the viewer's save inside claude.ai by a person (only the store write/read and the page with a stand-in store were tested); a GUI playthrough that reaches FEATURE-level turns.

Known limitations: authoring cannot reorder, add or change operations; a new chapter's spoken opening is the generic "Next: <title>."; edits are keyed by model folder name.

## Change report: No upper limit on a lesson's operations (2026-12-15)

Request (user): "那个上限不应该存在的…可以很多很多的步骤" — the 80-operation limit must go; a part is rebuilt with as many operations as it needs, understood later.

Target feature IDs: F04 (generation: AI prompt and draft check), lesson/compiled schema.

Protected neighboring features: every other schema check (operators, selectors, frames, decisions, script) is unchanged; existing lessons are unaffected. The v14 benchmark kept running on the previous code (this change was made in a separate worktree) so its results stay as recorded.

Files changed and why:
- `tutorial/schema.py`: lessons and compiled walkthroughs need at least one operation; no maximum (`MAX_STEPS=None`).
- `generation/worker.py`: the build prompt says "at least 1, no upper limit"; the draft step-limit check is removed. `puree_ui/test_teacher_presentation.py` (GenerationPromptTests) asserts the new prompt text.
- `puree_ui/test_workflow.py`: `test_no_upper_limit_on_operations` (a 200+ operation lesson validates).

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 267 passed, 9 skipped, 5 failed (the same pre-existing Phone Stand narration failures).
- Rerun of the V8 and spider parts that failed only on the limit: see the P0 report.

Desktop checks remaining: playing a lesson with several hundred operations in the Blender player (HUD lists, compile time, memory).

Known limitations: long decompositions are long because the method builds from primitive blocks, not because the part needs that many design steps; very long lessons may be slow to compile and tedious to follow.

## Change report: Feature-based reconstruction P0-B, stage 1: Extrude (2026-12-15)

Request (user): start stage 1 of Hybrid Feature-based Reconstruction — Extrude on four parts, new module and output folders, P0-A (v14 Boolean decomposition) kept untouched as the baseline; besides volume, report surface distance and IoU; distinguish an imported section from one built with learner operations; count Blender operations, not CAD features; feed at least one part that P0-A fails into the existing P1 pipeline as a full interactive tutorial. No AI.

Target feature IDs: F04 (generation): a second workflow generator; P1 rule-based content (R9) for its operation groups.

Protected neighboring features: `decompose.py` (P0-A) is unchanged; the five P1 lessons regenerate to identical content (checked: only the appended R9 line differs in the recorded rule list); the player, schema, compiler and validation are unchanged; no operator was added to the catalog.

Files changed and why:
- `generation/feature_recon.py` (new): recognises a single extrude from the B-rep and writes a computed lesson. Section made either `imported` (exact outline as the starting mesh, one Extrude) or `constructed` with learner operations: polygon (rectangle + Bisect), segment (block ∩ cylinder), strip (end edge pushed along lines, Spin round arcs), pattern (one tooth, Spin with Duplicates, root cylinder, Union), trace (one vertex, Extrude/Spin along the outline, Make Face). Measured Blender facts are written next to the code: Spin turns clockwise about +Z for a positive angle; Make Face orients the face away from the object origin; flush top/bottom faces make the Union drop a tooth, so the root disk is 0.2 % taller.
- `tools/workflow/build_feature_workflow.py` (new): P0-B counterpart of `build_workflow.py`; same validation (FLOAT and EXACT), writes `feature.json`.
- `tools/feature_probe/compare_methods.py` (new): deviation, volume, IoU and symmetric difference (generalised winding number, 30 000 points) plus operation, selection and operator-kind counts.
- `generation/workflow.py`: carries an optional, non-executed `starting_shape` note (not in the operations hash).
- `generation/computed_lesson.py`: how-to text for Spin, Merge, Extrude vertices, Make Edge/Face, the starting plane's size, Bisect without Fill. Existing texts unchanged.
- `generation/rule_content.py`: R9 maps the P0-B group names to their own phases (Draw the outline / Repeat it round the circle / Join into one solid / Extrude to thickness).
- `tools/workflow/viewer/index.html`: names the new parts and the method (P0-A / P0-B) in the part list.
- `puree_ui/test_workflow.py`: FeatureWorkflowTests (hash ignores the note, exact new how-texts, gear chapters, old groups keep their phases).

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 271 passed, 9 skipped, 5 failed (the same pre-existing Phone Stand narration failures).
- Four parts validated in Blender (both solvers), constructed section: R_37040 exact (7 ops), S_141067 exact (4), R_56793 exact (34), V27 exact (8). Imported section: all exact (1 op each). P0-A on the same parts: exact (31), wrong (72), failed (259), failed (803, no output).
- GUI playthroughs (simulated learner): V27 PASS (140 s, 0 tracebacks); S_141067 FAIL only on the harness criterion (the 4-operation lesson ends before any multi-step turn is auto-checked; 0 tracebacks); R_56793 FAIL, timeout at step 30 (0 tracebacks): the player's auto-check cannot accept turns whose result is vertices/edges without faces (traced outline).

Desktop checks remaining: a person following Spin with Duplicates, Merge to one vertex and Make Face in the real player (the simulated learner may skip actions that need clicks).

Known limitations: one slab, one outer outline without holes; flank of an involute tooth approximated by a straight Bisect (0.28 % deviation); trace is sketch-like (one action per outline edge) and teaches tracing rather than structure; IoU from random points has about ±0.5 % noise on thin parts; no Revolve/Spin parts yet.

## Change report: Turn checks for vertex/edge outlines, Spin guidance, held-out test of P0-B rules (2026-12-15)

Request (user): before stage 2, (1) explain which P0-B rules are general geometry recognition and which are strategies designed by hand for the four development parts, and test the unchanged rules on parts not used in their development, without adding rules for them; (2) make the player validate intermediate states made only of vertices/edges, and check the GUI test's criterion for the 4-operation lesson; (3) guide Spin (Angle, Steps, Duplicates) so a learner who never used it can follow. Re-validate the four tutorials, keep the five P1 tutorials unaffected. No AI.

Target feature IDs: F16/F15 turn checks (auto-check of the learner's turn) and operation actions (op_actions) for `mesh.spin`; F10 compiler output (frames record loose edges). F04 unchanged (`feature_recon.py` untouched).

Protected neighboring features:
- Learner autonomy (F17): the new code reads the learner's mesh, edges and Blender's record of the last operation (`window_manager.operators`) only. Nothing is written to the learner's scene, selection, mode or undo history.
- Solid-only lessons: frames without loose geometry are written exactly as before, and their turns keep the surface check unchanged.
- Generation prompt: not changed. Operation actions are derived by the player from operator arguments, not by the prompt; no teaching rule changed.

Files changed and why:
- `compiler/native_compiler.py`: a frame gets `wire_edges` (edges no face uses), and only when there are some.
- `modules/verification_recovery/logic.py`: `wire_samples` (points along loose edges plus loose vertices) and `is_wire`.
- `runtime/blender_adapter.py`:
  - A turn whose start or result has a wire part is judged on distances to faces (BVH) plus points along loose edges (KD-tree), with the same `judge` rule. A result smaller than 5 % of the model (e.g. one vertex) is judged in place, without resizing.
  - `_learner_parts` adds `last_op` (read-only).
  - The Mesh menu is an anchor for the hand and the checklist arrow.
- `modules/modeling_action/actions.py`:
  - Spin as four actions: Mesh ▸ Extrude ▸ Spin; Adjust panel Center/Axis; Angle/Steps (the sign explained as clockwise or anticlockwise seen from above); Use Duplicates (only when used).
  - Each panel action is checked on the values of the learner's own last Spin. The menu action also needs a changed mesh.
  - At the PAIR level the menu action stays alone and the panel values are grouped.
- `tests/gui_playthrough.py` (simulated learner):
  - Builds turns with their loose edges.
  - Does Spin through its menu and panel values: Spin is recorded like a menu click, and the panel is redone from its own copy of the mesh, never with global undo.
  - Selects the teacher's parts when its mesh is the teacher's (otherwise it skips, as before).
  - A lesson that ends while turns are still single actions or pairs must instead pass the same auto-check on the learner's finished model against the result.
- `tools/feature_probe/HOLDOUT.md`, `holdout_results.json` (new): rule audit (general vs designed for the four parts) and the held-out results (names and metrics only).
- Tests: `puree_ui/test_adaptive_turns.py` SpinGuidanceTests and WireTurnCheckTests; two source pins updated for the Mesh anchor.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 281 passed, 9 skipped, 5 failed (the same pre-existing Phone Stand narration failures).
- Held-out test, rules unchanged, 132 parts:
  - 33 recognised (25 %); 99 outside stage 1 (58 not one extrude, 22 holes, 18 stepped, 1 outline not recognised).
  - Of the 33 (both solvers): 27 exact, 3 close (thin rods: absolute arc tolerance), 3 wrong (2 traces inside-out although the shape is right, IoU ≥ 0.998; strip wrong on its only part).
  - Pattern never fired.
- GUI playthroughs (Blender 5.3, Xvfb, simulated learner), the four P0-B tutorials rebuilt with the new compiler. V27 ran with the final harness. R_37040, S_141067 and R_56793 first ran with the harness before its last change (Spin recorded like a menu click, panel redone from its own mesh copy, selection of the teacher's parts); their rerun with the final harness, finished after the commit, gave the same results:
  - R_37040 PASS (5 turns).
  - S_141067 PASS: the lesson ends at the PAIR level, and the learner's finished model passed the auto-check against the result.
  - R_56793 PASS: 34 turns, 0 built turns rejected (stage 1: 30 rejected and a timeout).
  - V27 PASS: all four Spin actions ticked by the player's own check.
  - 0 tracebacks.
- The five P1 tutorials (final harness and player): R_21822 PASS (5 turns), R_116762 PASS (4), S_45007 PASS (1), S_119123 PASS (5), R_37040 PASS (6); 0 tracebacks.

Desktop checks remaining:
- A person doing Spin from the Mesh menu and typing values in the real Adjust panel.
- The yellow arrow to the Mesh menu and the Adjust panel on a real screen.
- A person drawing an outline vertex by vertex and being accepted.

Known limitations:
- The wire check compares positions, not edge order; a learner's outline with the same points but other connections can pass.
- The simulated learner reproduces the Adjust panel by re-running Spin from its own copy of the mesh, not through the panel itself.
- The held-out failures are reported, not fixed, as asked: a general fix for the inside-out traces (Recalculate Outside) and an arc tolerance relative to the radius are proposals awaiting approval.

## Change report: Two general P0-B fixes — face direction and arc segments (2026-12-15)

Request (user): fix the two general problems found by the held-out test (inside-out traced parts; too few segments on thin rods), keep the results from before and after, then go to stage 2. Also check, without implementing, whether the pipeline and the original STEP files keep what a multi-part modeling workflow needs, and compute the combined coverage of P0-A and P0-B.

Target feature IDs: F04 P0-B generator (`feature_recon.py`); F10 tool catalog (verified Blender tools); F16/F15 operation actions and turn checks for the new Recalculate Outside step.

Protected neighboring features:
- Learner autonomy (F17): the new check reads Blender's record of the learner's last operation and the face winding of the learner's mesh only.
- Recognition rules: unchanged (same 33 / 132 parts recognised). No rule was added for any particular part.
- P0-A, P1 lessons and the generation prompt: unchanged. The prompt lists catalog tools generically; no teaching rule changed.

Files changed and why:
- `generation/feature_recon.py`:
  - A traced outline is extruded upward and the lesson ends with Recalculate Outside, instead of relying on which way Make Face (F) points the new face.
  - Arc segments: the allowed bow is the smaller of the old absolute value and 0.1 % of the arc's own radius.
- `generation/computed_lesson.py`: name, shortcut and how-text for Recalculate Outside.
- `tutorial/tool_catalog.py` / `tool_catalog.json`:
  - The verifier's mesh signature includes face directions.
  - Two test setups were added: one face flipped, and a stacked copy of a face. They let tools that only fix face direction, or only merge vertices, show a change.
  - Regenerated catalog: 63 tools. Added: `flip_normals`, `normals_make_consistent`, `remove_doubles`, `fill_grid`, `extrude_manifold`, `convex_hull`. None removed, none changed.
  - The last four came from the stacked setup, which stage 2 needs for Merge by Distance.
- `modules/modeling_action/actions.py`: Recalculate Outside is one menu action (Mesh ▸ Normals, Shift+N), checked on the learner's own last operation (`inside` off).
- `runtime/blender_adapter.py`:
  - The learner signature notices face winding.
  - A turn made only of face-direction steps passes when the learner's last operation is that tool.
- `tests/gui_playthrough.py`: the simulated learner does Recalculate Outside.
- `puree_ui/test_adaptive_turns.py`: `test_recalculate_outside_is_a_menu_action`.
- `tools/feature_probe/`:
  - `holdout_results_after_fixes.json` and a before/after table in `HOLDOUT.md`. `holdout_results.json` (before) is kept unchanged.
  - `COVERAGE.md`, `combined_coverage.json` and `combined_coverage_after_fixes.json`: names and grades only.
  - `MULTIPART.md`: the multi-part check.
- `tools/decompose_bench/assembly_tree.py`: read-only assembly structure report.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 282 passed, 9 skipped, 5 failed. These are the same pre-existing failures: 4 Phone Stand narration tests and the greeting test.
- Held-out, same 33 recognised parts, both solvers:
  - Before: 27 exact, 3 close, 3 wrong.
  - After: 32 exact, 0 close, 1 wrong.
  - The 2 inside-out traces and the 3 thin rods became exact. The strip part is still wrong.
  - Operation counts are unchanged.
- Combined coverage, exact on either method: 51 → 54 of 132.
- The four development parts were rebuilt and all are still exact.
- GUI playthroughs (Blender 5.3, Xvfb, simulated learner, extension reinstalled):
  - R_37040 PASS (5 turns).
  - S_141067 PASS (final check).
  - R_56793 PASS (34 turns, including Recalculate Outside).
  - V27 PASS (4 turns).
  - 0 tracebacks.
- The five P1 tutorials, same player: R_21822 PASS (5 turns), R_116762 PASS (4), S_45007 PASS (1), S_119123 PASS (5), R_37040 PASS (6); 0 tracebacks.
- Stage-2 code (Revolve, next report) was added after these GUI runs; the GUI is rerun there.

Desktop checks remaining:
- A person finding Mesh ▸ Normals ▸ Recalculate Outside, and the arrow to the Mesh menu, on a real screen.

Known limitations:
- The face-direction turn trusts Blender's record of the last operation. It does not compare normals with the teacher's.
- Multi-part workflow: not implemented. The split drops instance placements, tree and instance names, but the original files keep them (MULTIPART.md).

## Change report: P0-B stage 2 — full Revolve built with Spin (2026-12-16)

Request (user): after the two general fixes, go to stage 2 (Revolve/Spin). No AI; no rules for particular parts; evaluate on the held-out parts.

Target feature IDs:
- F04 P0-B generator (`feature_recon.py`).
- F10 tool catalog: Merge by Distance passes the verifier.
- F16/F15 operation actions and turn checks: Merge by Distance; Spin wording for a Y axis.

Protected neighboring features:
- Stage 1: Extrude is tried first and is unchanged. All 33 stage-1 parts get the same lessons.
- Spin about Z: action texts and how-texts are word for word the same as before (tested).
- Learner autonomy (F17): the new check reads the learner's last operation only.
- P0-A, P1 lessons and the generation prompt: unchanged. No teaching rule changed.

Files changed and why:
- `generation/feature_recon.py`: `recognise` tries Extrude, then a full Revolve.
  - Revolve is decided geometrically:
    - axes come from the part's curved faces;
    - the half-section is cut on a half-plane through the axis;
    - turning that section 360° in OpenCascade must give the part back within 0.1 % of its volume;
    - the section must be one piece, have no hole, and contain only lines and arcs.
  - The lesson:
    - the section is drawn in the front view (E along lines, Spin about Y along arcs);
    - a closed section is joined with Merge by Distance;
    - then Spin 360° about Z;
    - then Merge by Distance for the points left stacked on the axis;
    - then Recalculate Outside.
- `generation/computed_lesson.py`: Merge by Distance text; the Spin how-text names its axis and view. It is unchanged for Z.
- `modules/modeling_action/actions.py`:
  - Merge by Distance is one menu action (Mesh ▸ Merge ▸ By Distance), checked on the learner's last operation.
  - Spin's Axis and turn words follow the axis. Z is unchanged; Y says "seen from the front".
- `runtime/blender_adapter.py`: a turn made only of Merge by Distance is judged on the learner's last operation, like Recalculate Outside.
- `tests/gui_playthrough.py`: the simulated learner does Merge by Distance.
- `puree_ui/test_adaptive_turns.py`: `test_merge_by_distance_is_a_menu_action`, `test_spin_words_follow_its_axis`.
- `tools/feature_probe/`:
  - `STAGE2.md`;
  - `stage2_results.json` (scan of 132 parts and metrics of the 19 revolves; names and numbers only);
  - `combined_coverage_stage2.json`.

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 284 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Held-out, 132 parts, rules unchanged:
  - 19 new parts recognised as full revolves; 19 / 19 exact (deviation ≤ 0.06 %).
  - The 33 stage-1 parts are unchanged.
  - 79 rejected with a reason, 1 timeout (V18, 240 s).
  - Of the 19: 10 are plain tubes/washers (13 operations), 4 stepped shafts, 5 have arcs.
  - P0-A fails or is wrong on 5 of them.
- Combined coverage, exact:
  - P0-B 32 → 51 of 132.
  - Either method 54 → 60 of 132.
- Synthetic development parts (a shaft touching the axis, a grooved ring): exact, closed mesh. GUI PASS (18 and 16 turns), all Spin, Merge by Distance and Recalculate Outside actions ticked by the player's own check.
- GUI regression with the stage-2 code: the 4 P0-B and 5 P1 tutorials PASS, same turn counts, 0 tracebacks.
- Two held-out revolve tutorials where P0-A fails or is wrong, full lessons in the player: V21 piston pin PASS (11 turns), S_51018 PASS (29 turns); no action skipped, 0 tracebacks.

Desktop checks remaining:
- A person drawing a section in the front view and doing Spin about Y from the Adjust panel.
- A person using Mesh ▸ Merge ▸ By Distance on a real screen.

Known limitations:
- Full turns only. Partial revolves (bent pipes) and revolves with extra features (flats, cross holes, keyways: 9 parts within 5 % of a revolve) are not handled; they need Hybrid.
- The volume test uses the first three axes. A part whose axis comes only from small faces may be missed.
- Thin tubes: the sampled IoU is 0.98–0.99 although the surface deviation is ≤ 0.05 %.

## Change report: Validation of experimental Hybrid reconstruction and multi-part placement (2026-12-16)

Request (user): validate another contributor's Hybrid (revolve + planar cuts + cylinder holes) and multi-part commits without assuming they are right and without re-implementing them. Fix small compatibility problems; record structural ones.

Target feature IDs:
- F04 P0-B generator: experimental Hybrid path only (`recognise_hybrid_planar`), opt-in.

Protected neighboring features:
- Default pipeline: Extrude and Revolve recognition are unchanged; Hybrid is not called unless `--mode hybrid` is given.
- P0-A v14, P1 content, the player and learner autonomy (F17): no changes.
- No teaching rule changed, so `step_worker.py` and GenerationPromptTests are unchanged.

Files changed:
- `generation/feature_recon.py` (Hybrid only):
  - a cut that leaves nothing is skipped instead of discarding the candidate;
  - hole length from the cylinder face's parameter range;
  - hole cutters get 0.1 % overshoot first (a flush cutter left skins and non-manifold edges in Blender).
- `tools/workflow/build_feature_workflow.py`: opt-in `--mode hybrid`.
- `tools/decompose_bench/multipart_plan.py`: identity rotation for P0-A frames.
- `tools/feature_probe/test_hybrid_planar.py`: 7 new tests (2 strict xfail for a structural limit).
- `tools/feature_probe/HYBRID_VALIDATION.md`, `hybrid_results.json` (names and numbers only).

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py`: 284 passed, 9 skipped, 5 failed (the same pre-existing failures).
- `test_hybrid_planar.py`: 9 passed, 2 xfailed.
- Default pipeline, 4 held-out parts (2 segment, 2 revolve): same operations and grades as stored.
- Hybrid kernel bench: 9 near-revolve parts → 1 candidate (R_89527, exact in Blender, already exact by P0-A); other 64 → 0 candidates. Combined exact coverage stays 60 / 132.
- GUI: Hybrid lessons double-D (13 turns), flange holes + flat (26), R_89527 (15) PASS; V21 and S_51018 revolves PASS; the 4 P0-B and 5 P1 tutorials PASS, 0 tracebacks.
- Multi-part: V8 assembly regenerated identical; 212 / 212 placed solids match world solids (≤ 0.0008 mm). One-scene V8 rebuild: 46 instances from 7 meshes, 155 parts unresolved; ≤ 0.454 % surface deviation.

Desktop checks remaining:
- A person doing Bisect and Cylinder + Intersect (Boolean) in a Hybrid lesson on a real screen.

Known limitations (structural, not fixed):
- Section is taken from the finished part, so a hole through the axis blocks recognition.
- Subtractive only; infinite planes and through holes only; one solid; 8 section angles; ±25 % excess.
- The Hybrid bench is kernel-only.

## Change report: P2 first step — multi-part V8 course, rule-based and AI-assisted contents (2026-12-16)

Request (user): pause geometry work and start P2 on the saved V8 data: 7 reconstructed parts, 46 instances, unresolved parts kept unresolved. Build a rule-based and an AI-assisted multi-part tutorial on the same validated workflows, parameters and player, without the AI changing operations; compare them in the viewer or Blender player.

Target feature IDs:
- F04 generation: new course layer (`generation/course.py`, `rule_course.py`, `ai_course.py`) on top of the P1 workflow/content split.

Protected neighboring features:
- Player, runtime, turn checks, learner autonomy (F17): unchanged. Course lessons are ordinary single-part lessons; the player reads their follow units as before.
- P1 rule content (`rule_content.py`) and single-part prompt (`worker.py`): unchanged. The course prompt restates the same teaching rules; `test_course.py` checks both files state them.
- Workflows: assembled lessons must execute exactly the workflow's operations (`same_operations`), checked per part.

Files changed:
- `src/native_tutorial/tutorial/generation/course.py`, `rule_course.py`, `ai_course.py` (new).
- `tools/course/build_course.py`, `make_course.py`, `export_course_viewer.py`, `P2_V8.md`, `v8/ai_reply.json`, `v8/comparison.json` (text and numbers only).
- `tests/test_course.py` (8 tests).

Regression tests run / outcomes:
- `tests/test_course.py`: 8 passed. `python3 -m pytest -q puree_ui tests/test_native_tutorial.py tests/test_course.py`: 292 passed, 9 skipped, 5 failed (the same pre-existing failures).
- GUI playthrough of the 7 rule-based course lessons: all PASS, 0 tracebacks.
- GUI playthrough of the 7 AI-assisted lessons: all PASS, 0 tracebacks (after the two fixes below).
- AI lessons first failed in the player with "Design decision needs provenance" (source 'ai-generated' is not an accepted value); they now use the existing 'ai-inferred'. A chapter with no speech (the practice part) had empty reasoning, which the player rejects; reasoning now falls back to the intro or title.

Desktop checks remaining:
- A person comparing both versions in the player and the viewer.

Known limitations:
- The AI reply was produced in this Claude Code session with the exact prompt (no API key in the container); `make_course.py --generator ai` calls the API when ANTHROPIC_API_KEY is set.
- The player plays one part per lesson; linked copies and placement are spoken in the player and shown only in the course viewer.
- A "practice" part is one learner turn, but the player still demonstrates first.
- The player labels 'ai-inferred' chapters "Inferred by AI from the shape".

## Change report: One V8 project tutorial with object placement and linked copies (2026-12-16)

Request (user): no separate course interface; build parts in their assembly positions; one complete tutorial that reproduces the project, with one hierarchy row per part. Approved 2026-12-16: "一个播放难道不是复现一个项目吗？那肯定必须要对" — the player must handle multiple objects.

Target feature IDs:
- F04 generation: `generation/project.py` joins the validated part workflows into one project workflow (unit scale, assembly location, rotation, Alt+D copies). Each part's operations are unchanged; only lengths are scaled and absolute points shifted.
- F10/F12 player steps: new Object Mode operations `object.part_add`, `object.place`, `object.duplicate_linked` (schema, compiler, sub-actions, gestures, teacher mode).
- F17 turn bounds, project lessons only: a turn includes every step shown since the learner's last turn.
- F17 turn checks: `_check_objects` matches the world bounding boxes of all expected objects (3 % tolerance). It only reads the scene.

Protected neighboring features:
- Learner autonomy: object checks and `_part_offset` read the learner's scene; nothing writes learner data, selection, mode, tool or Undo history.
- Single-part lessons: `_part_offset` and world-space capture apply only when an object is not at the identity transform, which never happens in single-part lessons. `OP_FIELDS` is unchanged; `EXEC_FIELDS` adds `object`.
- Teaching rules: unchanged. `ai_course.py` prompt (version `course-ai-v2`) now describes one project tutorial; the existing AI reply was made with v1 and the operations do not depend on it.
- Viewer: the existing NoteIt-style viewer gains greyed finished parts in place; no new controls. The separate course viewer was removed.

Files changed:
- `src/native_tutorial/tutorial/generation/project.py` (new), `generation/workflow.py`, `generation/ai_course.py`, `schema.py`, `compiler/native_compiler.py`, `runtime/blender_adapter.py`, `runtime/teacher.py`, `modules/modeling_action/actions.py`.
- `tools/course/make_project.py`, `export_project_viewer.py` (new); removed `tools/course/viewer/index.html`, `export_course_viewer.py`.
- `tools/workflow/viewer/index.html`, `tests/test_course.py` (6 project tests), `tests/gui_playthrough.py` (object steps), `tools/course/P2_V8.md`.

Regression tests run / outcomes:
- Project compile + per-instance validation (point-to-mesh both ways): rules and AI versions 46/46 instances, worst 0.0163 % of part size.
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py tests/test_course.py`: 298 passed, 9 skipped, 5 failed (the same pre-existing failures).
- GUI playthrough of the whole project lesson: rule version PASS (25 learner turns, 919 s), AI version PASS (9 turns, 887 s), 0 tracebacks. The only unaccepted built turns are the known Merge by Distance / Recalculate Outside steps (10, 12), judged on the learner's own last operation.
- Found by the GUI runs and fixed: (1) the test learner built only the Object Mode steps of a grown turn; it now also builds the part's edit steps in order. (2) Player: after a Tip shrank the turn size mid-chapter, the step that added the camshaft was shown but never became a learner turn, so the learner's scene lacked the part. In project lessons only (not at the one-action levels), a turn now starts right after the learner's last turn (`_maybe_start_turn`).

Desktop checks remaining:
- A person typing Location/Rotation in the Sidebar and using Alt+D on a real screen.

Known limitations:
- 155 of 201 V8 instances (64 part types) are not reconstructed and are absent from the tutorial.
- Rotations are typed as Euler XYZ; a few round parts need three angles (e.g. V38 38.18°, −25.9°, −60.95°).
- The compiled project lesson is large (about 33 MB); the viewer leaves out in-between frames for object steps.

## Change report: Given parts in Fusion lessons (2026-12-17)

Request (user): every uploaded Fusion file must give a complete tutorial; a part the converter cannot build is "given" whole ("整件给出"), shown in Blender like the Phone Stand's starting shape ("不能够解析下然后转化成blender能显示的？像是之前的phonestand"), not added through a file dialog or a button.

Target feature IDs:
- F10 player steps: new Object Mode operation `object.part_given` {vertices, faces, location} (schema `_validate_mesh`, the same limits as a starting mesh: 3–12000 vertices and faces). The compiler builds it in the isolated process as its own object; it never becomes the object the next built part starts from.
- F13/F17 display only: `_given_meshes` draws every given part shown so far (all of them in the overview) with the teacher's shading. Nothing is added to the learner's scene.
- F17 turns: a turn made only of given steps is skipped (`_maybe_start_turn`); placements mark given parts and `_check_objects` and the Add check count only the parts the learner builds.

Protected neighboring features:
- Learner autonomy: given parts are GPU drawing only; no learner data, selection, mode, tool or Undo change.
- Lessons without given steps: unchanged (the new branches run only for `object.part_given`).
- Teaching rules: the STEP generation prompt is unchanged; given parts come only from the Fusion converter (`tools/f3d_replay/to_lesson.py`, content rules f3d-rules-v2, rule F7).

Files changed:
- `src/native_tutorial/tutorial/schema.py`, `compiler/native_compiler.py`, `runtime/blender_adapter.py`, `modules/modeling_action/actions.py`.
- `tools/f3d_replay/to_lesson.py` (given parts: Fusion's final mesh, flat regions joined, decimated to a shared 15 000-vertex budget; compact JSON).
- `tests/test_course.py` (`test_given_part_is_shown_not_built`), `tests/gui_playthrough.py` (the test learner builds nothing for a given step).

Regression tests run / outcomes:
- `python3 -m pytest -q puree_ui tests/test_native_tutorial.py tests/test_course.py`: 299 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Converter on six Fusion files: all give valid lessons (before: five of six wrote nothing). fusion.f3d 127 steps (2 given parts), ramie, przegub2, bevelgear and flexspline one given part each (0 built). V8 not finished (its replay is slow).
- fusion.f3d compiled with the player's compiler and compared with Fusion's meshes: given Body2 0.06 mm, Body17 0.01 mm; built parts unchanged (≤ 0.11 mm).
- GUI (Xvfb): the given housing stays drawn while part 1 is built; no learner turn at the given step. Full playthrough not yet finished.

Desktop checks remaining:
- How a given part reads on a real screen next to the part being built (same lavender as the teacher).

Known limitations:
- A part with one untranslatable feature is given whole; its other steps are not taught.
- The reason names fillet/chamfer when known, otherwise "its Fusion features are not taught yet".
- A lesson made only of given parts still opens with the start turn (add a plane).

## Change report: Unit display — the scene shows mm (2026-12-17)

Request (user): "先修单位显示", then, offered a text-only fix or a mm scene, "改毫米". In the Fusion lesson the card said "move it 8.0 mm" but asked to type "Location 0, 0, 0.4", and Blender's sidebar showed "0.4 m". A first text-only version (typed numbers followed by "(= … mm)") was replaced the same day by this one.

Target feature IDs:
- F17 learner autonomy: approved exception, scene length units only (Unit System, Unit Scale, Length unit) while a lesson with a mm scale is open; restored on close. AGENTS.md notes the exception.
- F17 operation actions (`modules/modeling_action/actions.py`): typed lengths (Size, Location, Radius, Depth, Radius 1/2, Location X/Y/Z, Spin Center) are given in mm (`_len`, `_lenvec`); the teacher's Adjust panel rows show the same mm values Blender shows. Rotation, Axis, Angle, Steps, Vertices and Operation are unchanged.
- F04 generated text: the Object Mode add/copy instructions in `generation/project.py` and `tools/f3d_replay/to_lesson.py` give Size and Location in mm (new lessons only). The STEP lessons' how-texts were already in mm.

Protected neighboring features:
- Geometry, selection, mode, tool and Undo history: untouched (Unit Scale is display only; the timer writes no Undo step).
- Lessons without `source_scale.mm_per_unit` (Phone Stand): units never written.
- A learner's unit change during a lesson is kept, also after closing.
- Teaching rules: the STEP generation prompt does not mention typed units; unchanged.

Files changed:
- `src/native_tutorial/tutorial/runtime/scene_units.py` (new, pure), `runtime/blender_adapter.py` (`_sync_units` in the timer, on add-on disable and file load), `modules/modeling_action/actions.py`, `generation/project.py`, `tools/f3d_replay/to_lesson.py`, `tests/test_unit_display.py` (new), `puree_ui/test_adaptive_turns.py` (cylinder fields now in mm), `AGENTS.md`.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 307 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Headless Blender: meters → open lesson (20 mm/unit) → Metric, 0.02, Millimeters; 0.4 units shown as "8 mm"; "8" typed with the mm reference → 0.4 units; closed → back to Metric 1.0 Meters; a learner's switch to cm during the lesson is kept after closing.
- GUI playthrough (fusion lesson, Xvfb): PASS, stops 0, tips 2, turns 14, 805 s; the sidebar shows Location in mm and Dimensions 60 mm × 60 mm × 4 mm; the copy card reads "Location 0, 0, 8 mm".

Desktop checks remaining:
- Typing a plain number into a real sidebar field on a desktop (the Xvfb harness sets values in code).

Known limitations:
- Saving the .blend while a lesson is open stores the mm settings in the file.
- The viewport grid follows the unit scale (finer lines).

## Change report: Answer-key search in the Fusion replay; fewer frames on dense meshes (2026-12-17)

Request (user): the two parts of fusion.f3d that were given whole (Body2 housing, Body17 revolved part) must be built too ("对啊，这两个肯定也要改"); approved plan: fix them in code now, an AI-candidate step for V8 later ("可以可以可以。").

Target feature IDs:
- F04 generation (Fusion converter, `tools/f3d_replay/`): when Fusion's record is missing or impossible, the replay tries candidates and keeps the one whose end result matches Fusion's final bodies.
- F10 compiler: a step keeps all 15 frames up to 4000 vertices in total (`SAMPLE_VERTEX_BUDGET`), fewer beyond (never under 3), so long lessons on dense parts stay under the player's 50 MB limit. Each frame is still a real `bpy.ops` result.

What the search does (`replay.py`):
- An unknown choice raises `Ambiguous` with options: revolve axis (sketch x/y axes through the frame origin, straight profile edges) when the recorded axis is not in the profile plane; offset faces (smooth surface regions of the body, largest first) when Fusion did not record which faces.
- Each option is played to the end of the timeline and scored against Fusion's final bodies (relative volume and box error per body, 2 per missing body, 0.1 per extra one). The best is kept only if it beats leaving the step out; the step is then "inferred" and the report lists every try (`searches`). Total time is capped at 300 s; later choices are skipped as before.
- The lesson converter follows the choice: an offset of a revolved part's end moves that edge of the revolve profile (`offset_revolve_end`), so the taught Spin makes the offset shape.

Protected neighboring features:
- Exports without Fusion's final bodies (older exports): no search; seven older exports replay exactly as before.
- Learner autonomy, player, turns, teaching prompt: unchanged. The STEP generation prompt is unchanged (no teaching rule changed).
- Meshes up to 266 vertices (Phone Stand and the STEP lessons' typical parts) keep 15 frames; first and last frames are the same as before.

Files changed:
- `tools/f3d_replay/replay.py`, `tools/f3d_replay/to_lesson.py`, `src/native_tutorial/tutorial/compiler/native_compiler.py`, `tests/f3d_replay_search_blender.py` (new), `tests/blender_live_test.py` (frame budget check).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 307 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Blender: `f3d_replay_search_blender.py` SEARCH-OK (synthetic wrong axis + unrecorded offset: Z axis and the top face chosen, final shape matched); `f3d_replay_faces_blender.py` FACES-OK; frame budget check OK, Phone Stand all 15 frames. (`blender_live_test.py` already failed before this change: it expects 8 Phone Stand steps, the lesson has 9.)
- fusion.f3d replay: all 11 bodies match Fusion (Body2 volume error 1e-5, Body17 0.0012); 50 done, 10 inferred, 0 unsupported; about 25 s.
- Lesson: 267 steps (was 127), no given parts. Compiled with the player's compiler and compared with Fusion: Body2 volume 44.63 vs 44.73 (0.24 %), every Fusion surface point within 0.17 mm of the lesson; Body17 within 0.07 mm. Compiled file 40 MB (91 MB with 15 frames everywhere); the same shapes as with 15 frames except round-off on 4–6 seam vertices of two exact Booleans.
- GUI playthrough (fusion lesson, 267 steps, Xvfb): PASS, stops 2 (first-visit tool stops), tips 2, turns 50, 1647 s; Body2 is now taught step by step (part 1 of 9, Spin and Merge by Distance turns shown). Before this change the player refused the lesson ("Compiled native lesson too large", 91 MB).

Desktop checks remaining:
- Smoothness of the shorter animations on dense parts (3–8 frames) on a real screen.

Known limitations:
- Body2 carries a paper-thin loose chip (5 vertices, up to 5.8 mm from Fusion's surface) where a Blender Boolean cutter grazes the plate's arc; volume is unaffected.
- The search only knows revolve axes and offset faces; other missing references still fall back as before. Each try replays the rest of the timeline, so large models (V8) may hit the 300 s cap.
- The 50 MB limit still applies; a much longer lesson on dense parts could exceed it.

## Change report: Sheet metal flanges in the Fusion replay; "close" bodies taught (2026-12-17)

Request (user): make the Fusion path stable by code before harder models ("现在把现在这个做好…做的稳定一点，我们再到下一个更难的 model"); of the next fixes, the order was left to me ("听你的"). Of four other Fusion files, two (ramie bracket, przegub2 hinge) stopped at sheet-metal flanges.

Target feature IDs:
- F04 generation (Fusion converter, `tools/f3d_replay/`): `FlangeFeature` translated. Fusion records only the faces each flange made (read at the end of the timeline):
  - Face flange: the sketch regions on the sheet, extruded through its thickness (from the faces' box); a round region matching a hole's cylinder is left out; regions are merged by cancelling shared curves; which regions Fusion used is found by the answer-key search (all combinations up to 4 regions, else all / all but one / all but two).
  - Edge flange (90° only): the bend's inner and outer quarter cylinders give centre, radius and thickness; the square of the sheet the bend takes is cleared (Fusion shortens the sheet), then the bend (a quarter Spin of the sheet's end) and the straight part (Extrude) out to the faces' far end. Pieces overlap by 0.01 mm and slivers under 0.02 mm are welded, so no Boolean meets touching solids.
  - The lesson recipe gets the same pieces (extrude, cut, quarter revolve, extrude); no new player operation.
- F04 answer-key score: adds the two-way mean surface gap (Fusion → replay and replay → Fusion), so a choice with the right volume but material in the wrong place loses.
- F04 replay status: new "close" (volume within 1 %, mean gap under 0.2 % of the diagonal, largest gap above the "match" limit); such bodies are taught, not given whole.
- F04 lesson text: round holes under 5 mm radius are added with 12 vertices instead of 32 (at most 0.17 mm off).
- F10 compiler: vertex budget per step 2500 (was 4000): 15 frames up to 166 vertices, at least 3.

Protected neighboring features:
- fusion.f3d: replay still matches all 11 bodies, lesson 267 steps, none given; compiled 29 MB; deviations as before (Body2's chip 7.4 mm now, volume unaffected).
- Player, turns, learner autonomy, teaching prompt: unchanged. Phone Stand keeps 15 frames per step.

Files changed:
- `tools/f3d_replay/replay.py`, `tools/f3d_replay/to_lesson.py`, `src/native_tutorial/tutorial/compiler/native_compiler.py`, `tests/f3d_replay_sheet_blender.py` (new), `tests/blender_live_test.py`.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 307 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Blender: SHEET-OK (synthetic sheet with a hole, a slot decoy and a 90° flange: the two sheet regions chosen, not the slot; final shape within 0.01 mm), SEARCH-OK, FACES-OK; frame budget check, Phone Stand 15 frames.
- ramie: replay 13 done + 1 inferred, volume 0.18 %, mean gap 0.08 mm ("close"); lesson 243 steps, compiled 43 MB; lesson result within 1.0 mm of Fusion except the bottom corner fillets (not taught).
- przegub2: replay 15 done + 1 inferred, volume 0.41 %, mean gap 0.10 mm, max 3.6 mm ("close"); lesson 272 steps, compiled 47.5 MB.
- GUI playthrough (ramie lesson, 243 steps, Xvfb): PASS — 2 first-visit stops, 2 tips, 8 turns, 1067 cues, 1230 s, no traceback. Live desktop behaviour with a real learner is not verified.

Desktop checks remaining:
- How the quarter Spin of a sheet end reads to a learner on a real screen.

Known limitations:
- Edge flanges other than 90°, flanges with reliefs or miters, hems, and flanges whose bend faces are not recorded are not translated.
- Fillets are still not in lesson recipes (bracket corners, hinge transitions).
- Bevel gear and flexspline remain given whole: their starting body comes from outside the timeline (gear generator, mesh file).
- przegub2's compiled lesson is close to the 50 MB limit.

## Change report: Repeated holes as one turn; finer answer key from Fusion; same search on a busy machine (2026-12-17)

Request (user): do both — use more of Fusion's B-rep, and shorten the long lessons ("都做"); then rerun the three examples and show per example how far the lesson gets ("一张图来看一遍…哪一步…不能够显现的").

Target feature IDs:
- F04 generation (Fusion converter, `tools/f3d_replay/to_lesson.py`): new rule F3b — identical extruded holes or bosses in a row (same outline up to a translation, possibly starting at another curve, same depth, boxes apart) are one learner turn: the first tool (outline, extrude, Recalculate Outside), one Shift+D + move (`mesh.duplicate_move`) per other place, one Boolean on the tool and its copies. Turn title gets "(×n)". `CONTENT_VERSION` f3d-rules-v3.
- F04/F10 new selector `copies`: the selected loose piece and every loose piece with the same vertex count and size (a tool and its Shift+D copies); the select mode is left as it is. Needed because `loose_parts` (every piece but the biggest) also took a not-yet-joined plate of the hinge and cut it away. Added to `schema.SELECTORS`, the compiler (`_select_copies`), and the two "no select-mode / tool-after-select" lists in `teacher.py` and `blender_adapter.py` next to `loose_parts`; `computed_lesson.py` how-text "Select the shape and each copy (L over each)". `loose_parts` and the STEP path are unchanged.
- F04 replay (`tools/f3d_replay/replay.py`): the answer-key search budget is counted in timeline items replayed (3000), not seconds, so the same file gets the same search however busy the machine is (two conversions in parallel had made przegub2 skip its search and be given whole). A 1200 s wall-clock cap stays as a safety stop.
- Website exporter (`history-based-studio`, `fusion-history-script.js`): final bodies are meshed with a 0.02 mm surface tolerance (was normal quality, chords up to ~0.09 mm on the bracket's holes and bends) within a 600k-vertex budget; checkpoints unchanged. Final bodies' B-rep faces (type, axis, radius, area, adjacency) were already exported since 05:38; the two sheet-metal exports predated that and were re-exported.

Protected neighboring features:
- Player, turns, learner autonomy, teaching prompt: unchanged (no new UI; Shift+D and Boolean already taught).
- STEP lessons (`decompose.py`, `loose_parts`): unchanged.

Files changed:
- `tools/f3d_replay/to_lesson.py`, `tools/f3d_replay/replay.py`, `src/native_tutorial/tutorial/schema.py`, `src/native_tutorial/tutorial/compiler/native_compiler.py`, `src/native_tutorial/tutorial/runtime/teacher.py`, `src/native_tutorial/tutorial/runtime/blender_adapter.py`, `src/native_tutorial/tutorial/generation/computed_lesson.py`, `tests/f3d_lesson_repeats_blender.py` (new).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 307 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Blender: REPEATS-OK (plate with three Ø10 holes and a Ø4: 2 Shift+D steps and one `copies` Boolean, the Ø4 its own turn; executed with the compiler's step runner next to a loose block that survives; volume within 0.05 %).
- Re-exported files, converted, compiled and compared:
  - ramie: lesson 182 steps (was 243), compiled 31 MB (was 43); replay "close", volume 0.28 %, mean gap 0.054 mm (0.082 against the old coarse answer key); lesson gaps as before (2.1 / 1.0 mm, fillets).
  - przegub2: lesson 219 steps (was 272), compiled 38 MB (was 47.5); replay "close", volume 0.28 %, mean gap 0.081 mm (was 0.10), max 3.8 mm.
  - fusion.f3d: lesson 247 steps (was 267), compiled 25 MB (was 29); all 11 bodies "match"; Body2's chip 7.4 mm as before.
- GUI playthrough of the shorter lessons (2026-12-18, Xvfb harness): ramie PASS (8 turns, 775 cues, 920 s), fusion.f3d PASS (40 turns, 1032 cues, 1641 s); przegub2 FAIL at its first Boolean turn — fixed in "Selection words follow the step's selector" below, then PASS.

Desktop checks remaining:
- A learner's turn with Shift+D copies and the "Select the shape and each copy" Boolean, on a real screen.

Known limitations:
- Drawn outlines that are mirrored or turned copies of each other (the bracket's four corner cut-outs) are still built one by one.
- Fillets are still not in lesson recipes; the B-rep faces now exported (adjacency, radii) are not used yet.

## Change report: Fillets and chamfers taught as Bevel in Fusion lessons (2026-12-17)

Request (user): after the progress figures showed fillets as the only steps not taught, teach them ("我同意", to "播完后，接着做圆角吗？").

Target feature IDs:
- F04 generation (Fusion converter): rule F3c — a Fusion fillet or chamfer is one Bevel (Ctrl+B, `mesh.bevel`) on the mesh edges the replay rounded, with an `edges_on` selection, at the replay's width (6 segments for a fillet, 1 for a chamfer). Each segment reaches 3·EPS past its ends, since joined lesson pieces stick out EPS past theirs. More than 64 edges are left out and reported ("too many to pick one by one"); `schema.valid_selector` allows at most 200. After a Bevel (Edge select), a drawn outline's first plane uses `all_verts` so the teacher switches to Vertex select first.
- `replay.py` keeps what each edge round bevelled (`rounded`) for the recipe; replay geometry unchanged.
- No new player operation or selector (Bevel with `edges_on` already taught on STEP lessons).

Protected neighboring features:
- Player, turns, learner autonomy, teaching prompt: unchanged. STEP lessons unchanged.

Files changed:
- `tools/f3d_replay/to_lesson.py`, `tools/f3d_replay/replay.py`, `tests/f3d_lesson_bevel_blender.py` (new).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 307 passed, 9 skipped, 5 failed (the same pre-existing failures).
- Blender: BEVEL-OK (block with an R5 fillet on one edge then a drawn cut: one Bevel step, segment past both ends, Vertex select before the outline; volume within 0.06 %), REPEATS-OK, SHEET-OK, SEARCH-OK.
- ramie: both fillets taught; lesson 184 steps, 31 MB; lesson result vs Fusion 1.0 / 0.45 mm (was 2.1 / 1.0 mm without fillets).
- przegub2: Fillet1 (1 edge) and Fillet2 (32 edges) taught, Fillet3 (331 edges) left out; lesson 221 steps, 39 MB; 1.5 / 3.8 mm.
- GUI playthrough of a lesson with Bevel steps (2026-12-18, Xvfb harness): ramie with both fillets PASS (8 turns, 795 cues, 949 s; again 925 s with stage screenshots). Steps 19 and 55 shown by the teacher: Edge select, the two corner edges highlighted, Bevel panel Width 5 mm, Segments 6. Neither fillet was a learner turn in that run.

Known limitations:
- Fillets along curved edges with hundreds of mesh edges (przegub2's Fillet3) are not taught; selecting them needs edge-loop selection (Alt+click), which the lessons do not teach yet.

## Change report: Selection words follow the step's selector; Phone Stand tests follow the 2026-12-14 content (2026-12-18)

Request (user): find out why five tests failed instead of calling them pre-existing ("你得要搞清楚这五个问题到底为什么失败"); then fix the tests, and fix the conversion rule behind przegub2's GUI failure so that models not seen before also work ("一个是你这边你要改，一个是可能是转换的规则").

Target feature IDs:
- F04 generation (`generation/computed_lesson.py`): how-to text for Make Edge/Face, Merge by Distance, Recalculate Outside and Extrude on a `linked` step says "Ctrl+L to select the whole new piece"; "Select all (A)" stays for whole-mesh selectors.
- F11/F15 action language (`modules/modeling_action/actions.py`): the Recalculate Outside and Merge by Distance cards on a `linked` step say "Pick the whole new piece: Select menu, Select Linked, Linked (Ctrl+L)" instead of "With everything selected". Cause: przegub2 step 28 (a Boolean right after a cutter's Recalculate Outside) — a learner who selected everything as told left the Boolean with no tool, and nothing happened.
- Tests only: the five Phone Stand assertions (`tests/test_native_tutorial.py`, `puree_ui/test_adaptive_turns.py`) now check the content from the 2026-12-14 commits (lip moved to the front edge, 9 steps; goal-first opening). The cube's initial selection is said in `select_say`; lesson content unchanged. The GUI learner (`tests/gui_playthrough.py`) does what the card says (Select Linked on `linked` steps) and can shoot chosen steps at every stage (`EXCAM_TEST_STAGE_SHOTS`).

Protected neighboring features:
- Operators, arguments, selectors and compiled geometry unchanged; learner autonomy unchanged (text and test harness only). Phone Stand lesson content unchanged.

Files changed:
- `src/native_tutorial/tutorial/generation/computed_lesson.py`, `src/native_tutorial/tutorial/modules/modeling_action/actions.py`, `tests/test_native_tutorial.py`, `puree_ui/test_adaptive_turns.py`, `puree_ui/test_computed_lesson.py` (new `SelectionWordsTests`), `tests/gui_playthrough.py`.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 314 passed, 9 skipped, 0 failed.
- GUI (Xvfb harness): przegub2 reconverted with these rules PASS (36 turns, 912 cues, 1383 s); at step 27 the card says Select Linked, at step 28 only the round cutter is selected and the Boolean ticks.

Desktop checks remaining:
- A real learner following the Select Linked card on a real screen.

Known limitations:
- Make Edge/Face and Extrude keep their earlier cards (no "select" wording on the card); only their how-to text changed.


## Change report: Recorded .blend files play in the Blender player (2026-12-18)

Request (user): "做 Blender 播放" — a .blend made with the exCAMple recorder should play as a tutorial in the Blender player, not only in the web Studio. Plan agreed with the user: record the exact selection, convert the recording into a player lesson, add the missing Object Mode operations and index selection to the player; parts the player cannot replay yet are given (shown finished).

Target feature IDs:
- F04 generation: new converter `tools/f3d_replay/recording_to_lesson.py` (recording → `excadmple.native-ops.v1`). Every taught part is proven: the lesson is compiled and each part's final vertex count and box must equal the recording's; parts that differ, or use a tool not replayed yet (curves, Join, Shift+D copies, Knife, proportional editing, local orientations), are given.
- F10 native results (`schema.py`, `compiler/native_compiler.py`): selector `{'indices', 'mode'}` (the author's exact vertices/edges/faces); legacy Extrude takes an optional `direction` (along the face normal, signed distance); Object Mode operations `object.primitive_add` (Shift+A with the author's panel settings), `object.transform` (G/R/S typed value), `object.transform_apply` (Ctrl+A); base `{'kind': 'empty'}` (no starting object).
- F11/F12 actions (`modules/modeling_action/actions.py`, `runtime/blender_look.py`): cards for Add ▸ Mesh ▸ kind + Adjust panel fields, "Press S, type Z 0.1, then Enter", Ctrl+A ▸ Apply; Extrude with `direction` says "out of the part" / "into the part", header "along normal Z", panel Orientation Normal; `select_mode` follows an index selector's mode.
- F17-adjacent start turn (`runtime/blender_adapter.py`, `verification_recovery/logic.py`): with an empty base the start turn asks to clear the scene (`start_clear`: Select ▸ All, Object ▸ Delete) — the learner does it; nothing is deleted by the player.
- Turn check in project lessons (`_learner_points`, `_learner_parts`): the learner's mesh is read in scene coordinates (full object matrix), so a part turned with R before it is edited is judged correctly. For unturned parts this is the same as before (scale + location).

Protected neighboring features:
- Learner autonomy unchanged: all new checks read only. Phone Stand, STEP and Fusion lessons unchanged (legacy Extrude without `direction`, single-part learner points, other bases).

Files changed and why:
- `src/native_tutorial/tutorial/schema.py`, `compiler/native_compiler.py`, `modules/modeling_action/actions.py`, `modules/verification_recovery/logic.py`, `runtime/blender_adapter.py`, `runtime/blender_look.py`: as above.
- `tools/f3d_replay/recording_to_lesson.py` (new).
- `tests/test_course.py` (`RecordedLessonTests`), `tests/gui_playthrough.py` (simulated learner does Shift+A with settings, G/R/S, Ctrl+A, clears the scene).
- Recorder (history-based-studio branch, 87c7bf8): each edit step stores `before_indices`.

Behavior changes approved by user:
- Recorded lessons in the player; parts not replayable yet are given (2026-12-18 plan).
- Objects that were in the scene before recording began and never changed (Blender's default cube) are left out of the lesson (user decision 2026-12-18, "Remove default cube"); a start object the author changed is given.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 318 passed, 9 skipped, 0 failed.
- Recorder GUI test (history-based-studio): 12/12 PASS, including the new face-number check.
- Converter on a recording of V8 batches 5 and 9 (11 parts, 89 recorded tools): 9 parts taught, 2 curve parts and the starting cube given; every taught part's compiled shape equals the recording on the first attempt; lesson 73 steps.
- GUI playthrough (Xvfb harness) of that lesson: PASS — 73 steps, 43 learner turns all auto-checked, 45 stops, 1050 s. Before the scene-coordinate fix, Inset/Extrude turns on turned parts were rejected ("shape"/"missing").

Desktop checks remaining:
- A real learner on a real screen; Extrude header/panel wording (changed after the PASS run, text only).

Known limitations:
- Modifiers are not taught yet: a taught part is its base mesh. Curves, Join, Object Mode copies and Knife parts are given.
- The recording's numbers are typed as recorded (e.g. 2400 mm moves); no rounding to design intent yet.

## Change report: Teacher/student layers; modifiers, copies, joins and loop cuts in recorded lessons (2026-12-18)

Request (user): separate the teacher's parts from the learner's and the current part from finished ones ("老师建的都是线框…已经建完的就是线框加上稍微深一点的半透明"; "紫色…不够显眼"; "现在都是一团…几何的那种感觉就出不来了"); same look in the website player; teach modifiers when they are an important part of Blender modeling ("如果那是很重要的一 part， 那你需要教").

Target feature IDs:
- F13 3D teacher drawing (`runtime/blender_adapter.py`, `timeline.py`): in project lessons the part being taught is bright magenta (`TEACHER_NOW`); finished teacher parts are feature-edge wireframes (edges where faces meet at more than 20°, plus open edges) over a faint dark fill, faded when far (> 0.3 × model span) from the current part; parts still to come are hidden. Single-part lessons are unchanged. A part with live modifiers is drawn as its evaluated shape (`frame['shown']`).
- F10 native results (`schema.py`, `compiler/native_compiler.py`): `object.modifier_add` / `modifier_set` / `modifier_apply` (Mirror, Array, Bevel, Solidify, Subdivision, Boolean, Screw, Weld, Triangulate; object fields refer to parts), `object.duplicate` (Shift+D / Alt+D with a typed move), `object.join` (Ctrl+J), loop cut on a recorded edge (`edge_index`, up to 32 cuts). Modifiers stay live (not applied) unless the author applied them.
- F11/F12 actions (`modules/modeling_action/actions.py`): cards "Properties ▸ Modifiers (wrench) ▸ Add Modifier ▸ Generate ▸ Array", "Modifier panel ▸ Count 4 · …", Duplicate, Join; turn checks read the learner's modifier stack (type + settings).
- F04 generation (`tools/f3d_replay/recording_to_lesson.py`): recorded modifiers, copies, joins, loop cuts, Alt+E on one face and Inset with extra settings become steps; steps keep the author's order.
- Website viewer (history-based-studio 5f8dec8): the same layers in project tutorials; the blue "original" overlay is off in projects.

Protected neighboring features:
- Learner autonomy unchanged: drawing and checks only read the scene. Single-part lessons keep `TEACHER_SOLID`.

Behavior changes approved by user: the layer design above (mockups 2026-12-18); modifiers taught.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 324 passed, 9 skipped, 0 failed (two source-text tests updated for the project colour).
- Recorder GUI test (history-based-studio): 15/15 PASS including modifier add and modifier fields.
- GUI playthrough of the recorded V8 lesson (72 steps): PASS, 43 turns, 1044 s (installed build before the magenta was brightened).
- Website viewer JS tests: 9 passed; screenshot of the V8 project package checked.

Desktop checks remaining: real screen; the brightened magenta in the installed player; a full lesson with modifier steps in the GUI harness.

Known limitations: Alt+E on several faces and curves stay given; fade is by distance only.

## Change report: One stage per part; stage pictures build up the whole model (2026-12-18)

Request (user): more, smaller design stages with the same card look ("样子还是原来的样子，只是步骤肯定是更多"), and stage pictures that grow into the engine instead of showing a lone rod or block ("它应该是逐渐叠加，然后越来越具体的").

Target feature IDs:
- F04 generation (`tools/f3d_replay/recording_to_lesson.py`, `chapters`): one chapter per part; the author's sections only name them ("Engine block · Bores") and the first chapter of a section speaks its intro ("Section 1 of 9: … We build …"), the others "Now the Bores."; given parts show the chip "Shown finished".
- F07 chapter pictures (`runtime/blender_adapter.py`, `_thumb_triangles`): in project lessons a card's picture is the whole teacher model at the end of that chapter (every part's latest shape so far), framed on the finished model so all cards share one view, with the chapter's own part in a soft magenta (`THUMB_NEW`). Single-part lessons are unchanged. Card layout, navigation and controls are unchanged.

Protected neighboring features:
- F07 navigation (click a card to start or replay it, ↑/↓, timeline) and F17 learner autonomy unchanged; pictures are draw-only offscreen renders.

Behavior changes approved by user: the two requests above (2026-12-18). The step-list mockup was declined.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 327 passed, 9 skipped, 0 failed (sections test updated; new source test for cumulative pictures).
- Installed player under Xvfb, V8 lesson regrouped into 48 chapters: card screenshots at chapters 1, 4, 8, 20 and 48 show the engine growing part by part.

Desktop checks remaining: picture legibility at 48 cards on a real screen; a full GUI playthrough of the 48-chapter lesson.

Known limitations: small parts are hard to see in the whole-engine picture; the website viewer's chapter list is not changed yet.

## Change report: Finished teacher parts drawn as dashed lines (2026-12-18)

Request (user): "那个线本身…有没有可能是虚线啊？然后现在还有点稍微明显".

Target feature IDs:
- F13 3D teacher drawing (`runtime/blender_adapter.py`, `timeline.dashed`): finished teacher parts' feature edges are dashed (dash = gap = 0.8% of the finished model's size; both ends of each edge kept; at most 60 dashes per edge) and quieter (near 0.70, far 0.22 opacity, was 0.95 / 0.30). The current part (magenta) and the learner's parts are unchanged.
- Website viewer (history-based-studio): the same dashes (`LineDashedMaterial`) and opacities.

Protected neighboring features: draw-only; learner autonomy unchanged.

Behavior changes approved by user: the request above (2026-12-18).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 328 passed, 9 skipped, 0 failed (new `test_finished_parts_are_dashed`).
- Website viewer JS tests: 9 passed; screenshot without page errors.
- Installed player under Xvfb: chapter 20 screenshot shows dashed, quieter finished parts.

Desktop checks remaining: the look on a real (Retina) screen.

Known limitations: none new.

## Change report: Design stages, whole model first (2026-12-18)

Request (user): a card is a design stage, following a designer's logic ("你作为一个设计师…先考虑的就是结构…然后再铺柱网，然后再内饰"); chosen option: whole model first, then detail ("那先整体再细节吧").

Target feature IDs:
- F04 generation (`tools/f3d_replay/recording_to_lesson.py`, `design_order`, `stage_chapters`; replaces the one-chapter-per-part grouping of earlier today): recorded projects are re-ordered into five stages across the whole model — Layout (big parts' adding, moving, scaling), Main forms (their Edit Mode shaping), Repeats and cuts (their modifiers, copies, joins), Components (parts under 20% of the model's size), Details (bevels, Bevel/Subdivision modifiers, parts shown finished). A part's own steps keep their order (a step never moves before an earlier step of its part, so a part's stage never goes back), and a step that reads another part (copy source, join pieces, modifier object) keeps every step of that part on the same side of it. One chapter per run of (stage, author's group): "Layout · Engine block"; the first chapter of a stage says what it is for ("Stage 1 of 5: Layout. …").
- F07 chapter pictures: every part the stage works on is in soft magenta.
- Generation prompt (`generation/worker.py`, WHOLE FIRST, THEN DETAIL) and `GenerationPromptTests` updated together.

Protected neighboring features: card look and navigation unchanged; learner autonomy unchanged.

Behavior changes approved by user: the request above (2026-12-18).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 328 passed, 9 skipped, 0 failed (`test_design_stages_whole_model_first` replaces the per-part sections test).
- The recorded V8 (396 steps) re-ordered into 30 chapters, compiled in Blender and checked against the recording: every part's final shape matches (`check` → {}).
- Installed player under Xvfb: card screenshots at chapters 4, 9, 15 and 30.

Desktop checks remaining: a full GUI playthrough of the re-ordered lesson (switching between parts in Edit Mode more often than before).

Known limitations: a part's step after a detail step stays in Details (e.g. an extrude after a bevel); the size threshold is a rule, not AI judgement yet; the website's .blend upload needs a Cloud Run redeploy.

## Change report: Steps that move to another part say which part (2026-12-18)

Request (user): follows the approved whole-first order ("那先整体再细节吧", "可以"). Once steps of different parts sit side by side, the learner must be told to pick the part the next step works on; before, the step silently assumed the right object was active.

Target feature IDs:
- F04/F05 lesson data (`timeline.mark_part_switches`, called by `schema.read_compiled`): a step on a different part than the step before (not an add, copy, join or shown-finished step) carries `part_switch` = that part's name and box.
- F17 actions (`runtime/blender_adapter.py`, `runtime/teacher.py`): an Object Mode step first asks "Click the <part>." (checked: that part is the active object); an Edit Mode step asks "Switch to Object Mode, click the <part>, then switch to Edit Mode." (checked: Edit Mode on that part). The teacher demo shows the same mode switch.
- F04 generation (`recording_to_lesson.design_order`): a whole-part selection in Edit Mode is tracked per part, so a whole-part edit move counts as Layout.

Protected neighboring features: learner autonomy unchanged (the player only asks and checks; it never selects the part); card look unchanged.

Behavior changes approved by user: the whole-first request above (2026-12-18).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 329 passed, 9 skipped, 0 failed (new `test_step_on_another_part_says_which`).
- Re-ordered V8 recompiled and checked: every part's final shape matches (`check` → {}); 20 steps carry `part_switch`.
- Installed player under Xvfb at ACTION level: step 68 (Block loop cut) shows the Object Mode ▸ click the Block ▸ Edit Mode hold; step 83 (Bores Array modifier) shows "Click the Bores" with the pointer on the part.
- Full GUI playthrough of the re-ordered V8 (`tests/gui_playthrough.py`, harness picks the part as asked): earlier run failed at step 88 (edit on the wrong part); with this change and three harness fixes (a fresh copy on its source counts as a second part; a typed rotation follows the viewport's sign; join pieces are found where they were before the join) it PASSED all 396 steps: 34 turns, 0 stops, 1970 cues, 3014 s.

Known limitations: the part is named by its object name (e.g. "Bores"), which is only as clear as the author's naming.

## Change report: Curve parts taught; the camera follows the curve being drawn (2026-12-19)

Request (user): "Teach the curves" (curves in recorded lessons were given, not taught), then "把曲线放大一点，镜头对准正在画的曲线" (make the curve bigger and aim the camera at the curve being drawn), then "继续跟着" (keep following it while it is scaled and moved).

Target feature IDs:
- F04/F05 lesson data (`schema.py`, `timeline.py`, `compiler/native_compiler.py`, `tools/f3d_replay/recording_to_lesson.py`): four new steps, `object.curve_add`, `curve.point_move` (EDIT_CURVE mode; extrude or move control points), `object.curve_settings` (Bevel depth/resolution) and `object.convert` (to mesh). Frames are the evaluated curve plus its control points.
- F17 actions (`modules/modeling_action/actions.py`, `runtime/blender_adapter.py`, `runtime/teacher.py`): Add ▸ Curve, Edit Mode, click the point (arrow on it), E/G with typed values, Curve tab ▸ Bevel, Object ▸ Convert ▸ Mesh; each is checked against the learner's curve.
- F14 camera (`runtime/camera.py` `curve_target`, `runtime/blender_adapter.py` `_request_curve_focus`): while steps build one curve (points, Bevel, Convert), the view moves once to a close-up of that curve; each later scale/move/rotate of that curve moves the view again, close on where it lands, sized by the curve rather than the trip. View only (RegionView3D), only when the learner has been idle (`may_refocus`).
- F07 drawing (`_draw_curve`): the teacher's curve is drawn as a thick line over the solids, with its control points as dots in Edit Mode, so a thin wire inside a solid part stays visible.

Protected neighboring features: learner autonomy unchanged (the camera change is view only; the player never adds, selects or edits curves); card look unchanged; the chapter-start refocus rule is unchanged for non-curve steps.

Behavior changes approved by user: the two requests above (2026-12-19).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 331 passed, 9 skipped, 0 failed (new `test_curves_are_taught`, `test_camera_frames_the_curve_being_drawn`).
- Recorded V8 with curves (411 steps) compiled and checked: every part's final shape matches, curves included (`differs {}`).
- Installed player under Xvfb at ACTION level: step 347 (SparkWire) shows the close-up, the thick magenta curve, the pick arrow on the end point and the "Extrude (E) ▸ type Y 500 mm ▸ Enter" hold; step 349 shows the beveled tube; steps 350–352 (scale 0.4, two moves) keep the curve large in view.

Desktop checks remaining: the full GUI playthrough of the 411-step curve lesson was started before the camera/drawing change and is still running.

Known limitations: the close-up radius is three times the curve's size (at least 0.3 units); the website's .blend upload needs a Cloud Run redeploy for curves.

## Change report: SOLIDWORKS practice rebuilds as recorded lessons (2026-12-19)

Request (user): "用SolidWorks题库，先挑几道给我看" then "四道都做": rebuild CSWA practice problems 1.2, 2.3, 6.1 and 7.2 in Blender with recorded UI operations, check them against the official volumes, and make lessons.

Target feature IDs:
- F04/F05 lesson data (`tools/f3d_replay/recording_to_lesson.py`): a loop cut no longer needs a selection with element numbers (Ctrl+R cuts at the edge under the pointer); an extrude that does not move (E, then right-click, before a Scale) becomes `mesh.extrude_region` in place instead of handing the part over as given.
- F05 compiler (`compiler/native_compiler.py`, `_loop_cut`, `_loop_cut_at`): after the cut, the new loop's edges are recorded as selected (`bm.select_flush(True)`), as after a real Ctrl+R. Before, the Edge-mode flush dropped the bare points, so frames showed no selection and the next Move had nothing to point at.

Protected neighboring features: learner autonomy unchanged (the player never edits the learner's mesh); the teacher's geometry is unchanged (the compiled shapes match the recordings, `differs {}` for all four); card look, voice and adaptive levels unchanged.

Behavior changes approved by user: the request above. The teacher hand and selection overlay now point at the new loop after a loop cut (they read `selected_edges`).

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 333 passed, 9 skipped, 0 failed (new `test_loop_cut_and_extrude_in_place`; it fails on the old converter).
- Volumes (official / Blender): 1.2 70039 / 70039 (0.00 %); 2.3 325633 / 321990 (−1.12 %, pocket R3 fillets left out); 6.1 5996 / 5938 (−0.97 %, polyline arcs); 7.2 334754 / 333845 (−0.27 %, slot R5 fillets left out, 48-sided domes).
- GUI playthroughs (installed player, Xvfb): 1.2 PASS (21 turns), 6.1 PASS (19 turns). 2.3 and 7.2 reach the end but fail the harness's "an Edit Mode hold was shown" criterion: their first 12+ steps are Add/Scale/Move, so the simulated learner (always clean) grows to CHAPTER level before the first Edit Mode step.
- Harness fixes (`tests/gui_playthrough.py`): parts matched one to one as the player does (a 246 mm plate was taken for a 260 mm cube still 2 mm thick); a restored teacher state keeps selected edges; a Boolean whose Add step had no hold is added before its settings; a rejected built turn logs the learner's parts.

Desktop checks remaining: a real person playing 2.3 and 7.2.

Known limitations: whether a learner at a large turn size should still get a hold the first time a new kind of action appears (Edit Mode, Loop Cut) is a user decision, not changed here. The 7.2 lesson's compiled file is 34.5 MB (limit 50 MB); 64-sided domes made 62.6 MB.

## Change report: A new kind of action is always held (2026-12-19)

Request (user): asked "should a new kind of action (Edit Mode, Loop Cut) always get a hands-on hold, whatever the turn size?", the user answered "要" (yes); further advanced rules later.

Target feature IDs:
- F17 adaptive turn size (`runtime/adapt.py`: `step_kinds`, `new_kind_steps`, `split_at_new`; `runtime/blender_adapter.py`: `_level_at`, `_new_steps`). A step's kinds are its tool (Move, Scale and Rotate count the same in Object and Edit Mode), the modifier type it adds, and Edit Mode. When the learner has grown past PAIR, a step with a kind they have not yet done by hand is a turn of its own at ACTION level (one UI action at a time, with its holds); the larger turn stops just before it and continues after it. The learner's level and streak are not changed by this. A kind becomes known when a turn containing it ends with a pass (or partial); a skip leaves it new. Known kinds are kept for the open lesson only (the level also restarts per lesson). Given parts are never held.

Protected neighboring features: learner autonomy unchanged (only playback state is read and written); the turn-size rules in `next_level`, the help delays and the concise/detailed choice are unchanged; Watch-free behavior, cards and voice unchanged. The generation prompt has no turn-size rule, so `step_worker.py` is unchanged.

Behavior changes approved by user: the answer above.

Regression tests run / outcomes:
- `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 335 passed, 9 skipped, 0 failed. New `test_new_kind_of_action_is_its_own_turn` and `test_player_uses_step_level_for_holds_and_turns`; `test_turn_size_comes_from_adapt_not_a_setting` now checks `_level_at`; the stage-beat test stubs `_holds_active(index)`.
- GUI playthroughs (installed player, Xvfb): 2.3 PASS (21 turns, 856 s), 7.2 PASS (25 turns, 922 s). Both failed before on "an Edit Mode hold was shown"; now the first Loop Cut / Edit Mode step is held action by action (Tab, Loop Cut tool, drag) while the learner's level is CHAPTER.

Desktop checks remaining: a real person reaching a first Edit Mode step at a large turn size.

Known limitations: known kinds are not kept across lessons. A first Move in Object Mode after Edit Mode Moves is not new (same kind).

## Change report: Generation prompts follow a person's modeling logic (2026-12-19)

Request (user): "其他的就是要说人话，以人的建模逻辑来 … 应该是下次自动生成的考量，可能要在对应的提示词中出现": the authoring-page changes (part names in titles, detail pictures for select / command / view, Tree numbered as Notes) are rules for real tutorials, so automatic generation must follow them.

Target feature IDs: F15 teaching script (generation prompts only). `generation/worker.py` TEACHING_RULES and `generation/ai_course.py` TEACHING_RULES gain "HUMAN MODELING LOGIC": the order a person models in; a step that starts a part names the part and its starting shape (never a nameless 'Add a cube'); section and turn titles name their part so Tree and Notes read the same; each step's fields make clear what is selected (element and mode), the command with the same value and unit as its text (spoken = shown), and the view that shows the change. Speech still never lists keys. The website copies (history-based-studio) and its `api/translate.js` / `api/plan.js` prompts carry the same rule.

Protected neighboring features: the player, lesson schema and existing lessons are unchanged; only future generation is affected.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 335 passed, 9 skipped (`GenerationPromptTests` and `test_course_prompt_states_the_player_rules` check the new phrases). Website: `tests/test_course.py` + `tests/test_blend_to_player.py` 22 passed; `tests/test_aps_api.js` 19 passed.

Desktop checks remaining: a new generation run reviewed by the user (not run here: it needs the API key and costs a call).

## Change report: Computed steps name what they make (2026-12-19)

Request (user): "好，生成一份看看" — generate one tutorial with the new prompts. Generating the bracket sample (`examples/upload_samples/bracket.step`, same context as the earlier run) showed that STEP lessons take their step titles from code, not from the AI, so "Add cube" stayed nameless.

Target feature IDs: F15 (generation only). `generation/computed_lesson.py` `_name_steps`: with the AI's feature title, "Add cube" becomes "Add a cube for the left reinforcing gusset", "Move into place" becomes "Move the cone into place", "Size the cube" follows the shape; a feature cut with two shapes says which one each Boolean uses ("Cut the cone out"), the last keeps the feature's name; a verb-like AI title is not glued after "for the". `generation/decompose.py`: "Stock block along X" → "Size the starting block along X". `generation/worker.py` COMPUTED_RULES: group titles must be noun phrases.

Protected neighboring features: geometry, step order, operators and args unchanged (`test_geometry_is_never_changed_by_the_ai`); the player unchanged.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 336 passed, 9 skipped (new `test_routine_steps_name_what_they_make`). Live run (Gemini): bracket, 48 steps, 4 chapters, every Add step named.

Desktop checks remaining: playing the new bracket lesson in Blender. The Cloud Run replay service needs `computed_lesson.py` copied on its next deploy.

## Change report: Recorded models taught one subassembly at a time (2026-12-19)

Request (user): "AI 的作用更多的是…对于章节的分类…就像我们拼乐高一样…一个大部分一个大部分的那种拼…不会说是专门讲解一个杆件"; little explanation, no learner Q&A; test on complex models. Then "step的先不改，其他需要": recorded models (web Studio and Blender player) change, STEP generation does not.

Target feature IDs: F04 (recorded-lesson generation, `tools/f3d_replay/recording_to_lesson.py`); the web Studio change is on `history-based-studio` (`api/assemble.js`, viewer Tree/Notes).

Protected neighboring features: STEP-to-tutorial generation and its WHOLE FIRST, THEN DETAIL rule (`generation/worker.py`, user decision 2026-12-18) are unchanged and still apply to STEP projects; `design_order`/`stage_chapters` stay the default for `run` without `--groups` (the shared dependency code was moved into `_before`/`_topo`, same result, `test_design_stages_whole_model_first` passes); the player, schema and compiler are unchanged; learner autonomy unchanged (grouping happens when the lesson is written).

Files changed and why:
- `tools/f3d_replay/recording_to_lesson.py`: `ASSEMBLY_PROMPT` (same text as the Studio's `api/assemble.js`), `assembly_parts` (what the AI sees: part name, size, centre, step count, tools, parts it uses; never the steps), `ask_assemblies` (Gemini, `GEMINI_ASSEMBLE_MODEL`, default gemini-3.8-flash), `normalize_assemblies` (known parts only, each once; a left-out part follows the part recorded before it), `assembly_order` (group by group, part by part; each part's steps keep their order and a part that reads another part still waits for it), `assembly_chapters` (one chapter per group, source `ai-inferred`, one spoken line "Group k of N: title. why"), `assemble` CLI and `run … --groups`. The grouping is saved as `*.assemblies.json` and reused.
- `tests/test_course.py`: `test_subassemblies_group_by_group`.

Behavior changes approved by user: chapters of a recorded multi-part model are AI subassemblies (4–8), each with at most one short sentence; STEP lessons keep design stages.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 337 passed, 9 skipped. Studio: `node --test tests/*.test.js` 13 passed (new `assemble.test.js`), `tests/test_aps_api.js` 19 passed, `test_course.py`+`test_blend_to_player.py` 22 passed.
Live run on the recorded V8 (40 parts with copies, 411 steps): 8 groups (Engine block, Crank train, Cylinder head, Intake system, Exhaust system, Accessory belt drive, Cooling system, Electrical and accessories), every chapter one contiguous group; compiled and checked: every taught part's final shape equals the recording (`check` → {}).

Desktop checks performed / remaining: GUI playthrough of the grouped V8 (`rec-v8g`, 411 steps): first run stopped at step 312 (FAIL) because the harness's simulated learner could not do a Ctrl+J join inside a chapter-sized turn (harness fixed: `join_target` is found at the join itself); rerun PASS, stops 1, tips 2, turns 69, 3603 s, all eight group cards seen in order. Run with the earlier (smaller) card pictures.

Known limitations or unintended effects: the AI's grouping varies between runs (6–8 groups seen on the V8); it is saved once per lesson so a lesson stays stable. The "why" line may name a plausible function from part names (e.g. "route coolant"); the prompt forbids invented function but this is not checked.

## Change report: Bigger pictures on the chapter cards (2026-12-19)

Request (user): "卡片上的小图太小了，放大点".

Target feature IDs: the player HUD chapter cards only (`runtime/viewport_hud.py`, `runtime/blender_adapter.py` `_step_thumb`).

Protected neighboring features: card order, colours, chips, badges, click targets and the Overview card unchanged; the same picture (teacher's model at the end of the chapter, the model so far in grey) is drawn.

Files changed and why: `viewport_hud.py`: card height 60 → 92 and row pitch 86 → 118, so the square picture is 84 px instead of 52 px. `blender_adapter.py`: the card render frames the model closer (0.8 of the half-diagonal), so the model fills the picture.

Behavior changes approved by user: bigger card pictures; the panel shows about three cards at a time instead of five and scrolls for the rest.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 337 passed, 9 skipped. GUI screenshot on the grouped V8 (`rec-v8g`): before/after compared. Full GUI playthrough of `rec-v8g` with the bigger pictures: PASS, stops 0, tips 2, turns 69, 3501 s.

Desktop checks remaining: a model whose corners stick out past 0.8 of its half-diagonal in the 3/4 view could touch the picture edge; not seen on the V8.

Known limitations or unintended effects: fewer cards visible at once.

## Change report: Four chapter cards in the panel (2026-12-20)

Request (user): "要，压矮一点放4张" — after the bigger pictures left room for only three cards.

Target feature IDs: the player HUD chapter cards only (`runtime/viewport_hud.py`).

Protected neighboring features: everything in "Bigger pictures on the chapter cards (2026-12-19)" stays; only the sizes change.

Files changed and why: `viewport_hud.py`: card height 92 → 82, row pitch 118 → 106; the picture is 74 px (52 px before 2026-12-19).

Behavior changes approved by user: four cards visible in a 1600×1000 Blender window.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 337 passed, 9 skipped. GUI screenshot on `rec-v8g`: Overview and three chapter cards visible with no empty band.

Desktop checks remaining: a full playthrough with this size has not been run (the 92 px version passed).

Known limitations or unintended effects: in smaller windows fewer cards fit, as before.

## Change report: Group cards name their parts; the model's name in the header (2026-12-20)

Request (user): "前三个都做，零件名标签、模型名、组内零件列表".

Target feature IDs: player HUD chapter cards and header for lessons taught group by group (`runtime/viewport_hud.py`, `runtime/blender_adapter.py` `_hud_state`); F04 recorded-lesson generation (`tools/f3d_replay/recording_to_lesson.py`); compiler pass-through (`compiler/native_compiler.py`).

Protected neighboring features: lessons without `assemblies` (STEP, Fusion, older recorded lessons) keep tool chips and their cards exactly as before; card pictures, colours, badges, click targets, the Overview card and the teaching flow are unchanged; learner autonomy unchanged (read-only state).

Files changed and why:
- `recording_to_lesson.py`: `ASSEMBLY_PROMPT` also asks for `"model"` (the whole model's name, at most 3 words, never a file name; same text as the Studio's `api/assemble.js`); `normalize_assemblies` keeps it; `assemble` sets the lesson title and project name from it.
- `native_compiler.py`: passes `assemblies` (title, parts) to the compiled lesson.
- `blender_adapter.py` `_hud_state`: for a lesson with `assemblies`, each chapter gets its parts in order (Fan.001 is a Fan), each marked done / being made / still to come; the chips show part names.
- `viewport_hud.py`: the current group lists every part as a small pill under its card (done ticked, current filled, others outlined), in place of its chips; the cards below move down; slots are laid out by height.
- Tests: `test_group_cards_list_their_parts` (`puree_ui/test_player_hud.py`), model-name checks in `test_subassemblies_group_by_group`.

Behavior changes approved by user: part-name chips, model name in the header, part list under the current group.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 338 passed, 9 skipped. Studio `node --test tests/*.test.js`: 13 passed. Live run on the recorded V8: the AI named it "V8 engine", 6 groups this time (Engine block, Rotating assembly, Cylinder heads and ignition, Induction system, Exhaust system, Accessory drive and cooling); compiled and checked: every taught part equals the recording.

Desktop checks performed / remaining: full GUI playthrough of `rec-v8g2` (V8, 411 steps, 6 groups) under Xvfb: PASS (stops 1, tips 2, turns 69, 3529 s). Screenshots show the active group's part list with ticks and the header "V8 ENGINE". Real macOS desktop and audio not checked.

Known limitations or unintended effects: a group with many parts takes more of the panel (V8 Engine block: 9 parts in 3 rows); the AI's one-line "why" in this run names functions from part names ("converting combustion power into rotational motion"), which the prompt forbids but nothing checks yet.

## Change report: Group → part → small steps on the card; labelled teaching aids (2026-12-20)

Request (user): "点开之后可以更加细致些？然后有些步老师的可以为了让学生看懂进一步加强可视化？不过要明说". Clarified: "类似于大步骤小步骤吧一样的可视化只是不同的层级"; aids chosen: "目标形状虚影, 其他零件淡出, 移动/缩放的箭头和尺寸".

Target feature IDs: player HUD chapter cards for lessons taught group by group (`runtime/viewport_hud.py`, `runtime/blender_adapter.py` `_hud_state`); the teacher's demonstration drawing for project lessons (`runtime/blender_adapter.py`).

Protected neighboring features: lessons without `assemblies` keep their cards; STEP, Fusion and single-part lessons get no aids (aids need `project`); the learner's turn is unchanged (aids show only while the teacher demonstrates); the existing Edit Mode target ghost, drag hint, turn card and callouts are unchanged; STEP generation and its prompt are unchanged (user: "step的先不改"); learner autonomy unchanged: aids are drawn only, nothing is added to or changed in the learner's scene, selection, mode, tool or Undo.

Files changed and why:
- `blender_adapter.py`: `_substeps` gives the part being made its small steps (repeats of one action merged, "Scale the OilPan (S) ×3"; at most 5 rows around the current one, the rest as "✓ k earlier" / "+k more"). `aids_for` / `_aids` pick the aids for a demonstrated step: `goal` (the part's finished shape: last step of the part's run), `fade` (other parts), `move` / `scale` (object transforms, in mm when the lesson has `source_scale`). `_draw_goal` draws the goal as dashed yellow lines and a faint fill; `_draw_references` fades the other parts further; `_draw_aid_marks` draws the move arrow or scale arrows with their number and a legend "TEACHING AID · not part of your model" naming each aid shown; `_announce_aids` says each kind once per lesson ("Teaching aid: …, not part of your model"), before the step's own sentence. `_reference_mesh` factored out of `_part_references` (same output).
- `viewport_hud.py`: under the part row of the active card, one indented row per small step (✓ done, ▸ current with a tinted box, · to come); the cards below move down.
- Tests: `test_part_being_made_lists_its_small_steps` (`puree_ui/test_player_hud.py`); `HierarchyAndAidTests` (`tests/test_course.py`): step merging and window, aid choice and texts, every spoken aid starts "Teaching aid:" and says it is not part of the model, the marks code calls no operators.

Behavior changes approved by user: the three levels on the card; the three aids, stated on screen and aloud.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 342 passed, 9 skipped.

Desktop checks performed / remaining: short GUI runs of `rec-v8g2` (recorded V8) under Xvfb to step 37: no errors; screenshots at steps 2 (goal outline of the Block), 15 (Bores: goal = all eight bores, "Move Y −1500 mm" arrow; label moved above the arrow after the first run overlapped the action caption), 24 (OilPan: goal outline, others faded, "Scale X ×1.2" arrows, legend) and 27 ("Move Z −1200 mm" arrow) show the aids during the demonstration and none during the learner's turn; the card shows Engine block → OilPan → its steps. The spoken lines were not heard (audio is macOS only); a full 411-step run with this change has not been done.

Known limitations or unintended effects: aids cover object moves and scales only (not Edit Mode moves, rotations or modifiers); the goal outline is the end of the part's continuous run of steps, so a part revisited later shows an intermediate goal; the legend takes a small box at the bottom left.

## Change report: Teaching aids quieter, in the player's style, for more operations (2026-12-20)

Request (user): "TEACHING AID · not part of your model太defensive了吧？？？图加了太多奇怪的东西，和整体的ui看起来不协调；• 辅助目前只管物体的移动和缩放。编辑模式里的移动、旋转和修改器还没有。知道还不改？"

Target feature IDs: the teacher's demonstration drawing for project lessons (`runtime/blender_adapter.py`); the small-step rows on the group card (`runtime/viewport_hud.py`).

Protected neighboring features: as in the previous report; the learner's turn, STEP lessons and learner autonomy unchanged.

Files changed and why:
- `blender_adapter.py`: the legend box and the per-aid "Teaching aid: … not part of your model" sentences are removed; one spoken line remains, once per lesson: "The dashed outline shows the finished part." The goal outline is thin dashed lines in the taught part's own magenta (no yellow, no fill), like the other parts' outlines. Number tags use the step banner's white card. `_change` covers object and Edit Mode moves (G, Shift+D, curve point moves), extrudes, scales, rotations (an arc with "−45° around Y"), and labels for inset, push out, bevel, loop cut, spin, curve thickness and modifier settings (Array copies and spacing, Mirror object, Boolean cutter, Bevel width, Solidify wall, Subdivision level).
- `viewport_hud.py`: the "k earlier" row puts its tick in the tick column.
- Tests: `test_aids_cover_object_and_edit_changes`, `test_aids_stay_quiet_and_view_only`, updated step-window tests.

Behavior changes approved by user: quieter aids matching the UI; aids for Edit Mode moves, rotations and modifiers.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 342 passed, 9 skipped.

Desktop checks performed / remaining: short GUI runs of `rec-v8g2` (recorded V8) under Xvfb, screenshots of the teacher's demonstration at steps 4 (Edit Mode extrude: arrow, "Extrude 1000 mm"), 5 (Edit Mode rotate: arc, "−45° around Y"), 13 (object rotate), 18 (Array: "4 copies, 1000 mm apart in Y"), 24 (scale: arrows, "X ×1.2") and 28 (inset: "Inset 150 mm"); the goal outline is thin magenta dashes; no legend box. Found and fixed in these runs: a constant used before its definition (NameError at load), compiled lessons name Edit Mode `EDIT_MESH` (the selection centre was missed), a 3D rotation arc seen edge-on (now a screen-space arc like Blender's rotate gizmo; its sweep is at least 80° and the label gives the exact angle), number tags over the action caption (now left of the arrow, kept inside the viewport). The spoken line was not heard (audio is macOS only). Full GUI playthrough of `rec-v8g2` (411 steps) with this change: PASS (stops 0, tips 2, turns 69, 3579 s).

Known limitations or unintended effects: steps without a number (subdivide, merge, delete, join, Boolean add before its cutter is set) get the outline only; the rotation arc shows the turning direction, not the true angle size, when the angle is below 80°.

## Change report: Teacher's action caption no longer hidden by the turn card (2026-12-20)

- Request: "修一下重叠" — at V8 step 391 the teacher's caption "Modifier panel ▸ Thickness 15 mm" was half hidden behind the learner turn card; at step 267 it nearly touched it.
- Target feature IDs: teacher gesture caption and turn card layout (view-only drawing).
- Protected neighboring features: turn card content and position, teaching aids, learner autonomy (nothing in the scene is written).
- Files changed and why: `runtime/blender_adapter.py` — the turn card stores its rect (`S['turn_card_rect']`); new pure helper `_clear_of` lifts the caption just above the card when they overlap, or moves it beside the card when there is no room above. `tests/test_course.py` — `test_teacher_caption_keeps_clear_of_turn_card`.
- Behavior changes approved by user: the caption moves only when it would overlap the card.
- Regression tests run: `pytest tests puree_ui` — 343 passed, 9 skipped.
- Desktop checks: rec-v8g2 GUI run (Xvfb) to step 23; at steps 20 and 22 (Mirror and Boolean "Set the … modifier") the caption sits above the turn card, fully visible. Steps 267 and 391 were not re-run.
- Known limitations: the card rect is from the previous frame, so the caption can lag by one frame when the card first appears.

## Change report: Multi-part teacher traced in place (2026-12-20)

- Request: "为什么感觉虚线和模型对不上啊？…师徒制的意义就是说，你在原地按照他那个建模…就像画画描边" — in the Elmer engine lessons the dashed teacher model sat beside the learner's model.
- Target feature IDs: teacher tracing layer (view-only drawing) for multi-part (project) lessons.
- Protected neighboring features: single-part lessons keep tracing on the learner's active object; learner autonomy (nothing in the scene is written); teaching aids, turn checks, cards.
- Files changed and why: `runtime/teacher.py` — `learner_origin(..., world)` returns the world origin for a multi-part lesson, whose compiled frames are already in world coordinates; `Teacher.world` flag. `runtime/blender_adapter.py` — sets `TEACHER.world` from `lesson['project']` before each teacher update and passes it when following the learner. `tests/test_course.py` — `test_multi_part_teacher_is_traced_in_place`.
- Behavior changes approved by user: in a multi-part lesson the teacher no longer moves with whichever part the learner selects; it stays where the finished parts go, so the learner traces in place.
- Regression tests run: `pytest tests puree_ui` — 346 passed, 9 skipped.
- Desktop checks: rec-v4wobbler GUI run (Xvfb). Before: at steps 53 and 94 the dashed model was offset by the selected part's location (−30.8, −15.9, 59.4 mm). After: the dashed parts and the magenta current part sit on the learner's parts.
- Known limitations: none known for recorded lessons; a single-part lesson whose learner object is moved still traces on that object, as before.

## Change report: Teacher hand on the part to click; picked part stands out (2026-12-21)

- Request: "那两个鼠标位置的问题现在就修吧" — in the V4 (detailed) playthrough the hand pointed at empty floor for "Click the Bearing" (step 560) and sat in the bottom-left corner for "Modifier panel ▸ …" (steps 700, 886). Added during the fix: "为了显示我选中哪一个，你也可以把周围的稍微有一些视觉的变化，这样突出那一个我要选中的。"
- Target feature IDs: teaching gestures (teacher hand) and learner-turn spotlight, view-only drawing; compiled frame target for whole-part steps.
- Protected neighboring features: learner autonomy (nothing in the scene, selection or mode is written); Edit Mode gestures and the teacher's Adjust panel; turn checks; cards and captions.
- Files changed and why: `compiler/native_compiler.py` — whole-part frames passed the object's location as a local point and it was moved by the object's matrix a second time (target z 143 mm for a part at z 72 mm); `_capture(obj, None)` now uses the middle of the part's box. `runtime/blender_adapter.py` — a pick action's hand goes to the middle of the part's box; while the teacher clicks it the rest of the view dims slightly (`PICK_DIM`) and a yellow ring frames the part; on the learner's turn the spotlight hole is that part's box. The teacher's Adjust panel is drawn in Edit Mode only, so in Object Mode the hand no longer goes there: modifier actions go toward the real Properties editor (else stay by the part), Sidebar (N) actions go beside the open sidebar. `tests/test_course.py` — `test_pick_hand_and_spotlight_go_to_the_part_to_click`, `test_whole_part_target_is_not_transformed_twice`.
- Behavior changes approved by user: the hand points at the part to click and the modifier hand leaves the empty corner; the part to click is highlighted by dimming its surroundings.
- Regression tests run: `pytest tests puree_ui` — 349 passed, 9 skipped.
- Desktop checks: a 50-step cut of the V4 lesson in the GUI (Xvfb). Step 44 "Click the Foot": the hand is on the Foot, the view around it dims and a ring frames it; on the learner's turn only the Foot stays bright. Step 45 "Modifier panel ▸ Object Seats": the hand stays by the part (the test window has no Properties editor). The cut lesson ends with the harness's "no learner turn was auto-checked", caused by cutting it short. The full V4 lesson was not re-run; pointing toward a real Properties editor was not seen, because the test layout has none.
- Known limitations: the highlight is the part's screen-space box, not its outline; a part hidden inside others is framed but still hidden.

## Change report: Compiled lesson size cap raised to 150 MB (2026-12-22)

- Request: the recorded Open Duck Mini lesson (25 printed part types, 3024 steps) compiles to 85 MB and the player refused it ("Compiled native lesson too large", limit 50 MB). Asked the user to raise the cap or split the lesson into three; the user chose raising the cap ("1").
- Target feature IDs: lesson loading (`schema.read_compiled` size check) only.
- Protected neighboring features: everything else in the player; lesson content, compiler frame budget (`SAMPLE_VERTEX_BUDGET`) and the 2 MB spec cap are unchanged.
- Files changed and why: `src/native_tutorial/tutorial/schema.py` — the cap is now the named constant `MAX_COMPILED_BYTES = 150_000_000`; `tests/test_compiled_size.py` — the cap admits at least 100 MB and an oversize file is refused before it is read.
- Behavior changes approved by user: lessons up to 150 MB open. Reading the 85 MB robot lesson's JSON took 2.2 s outside Blender.
- Regression tests run: `pytest tests puree_ui` — 353 passed, 9 skipped.
- Desktop checks: the installed add-on was rebuilt into the test profile; the full robot playthrough (Xvfb) gets past loading and is running (step 17 reached). Its result is not yet in.
- Known limitations: the size comes mostly from each step storing the whole scene's part boxes (`placements`, 41 MB) and animation frames (43 MB); a lesson past 150 MB would still be refused.

## Change report: A long part list stays inside the panel (2026-12-22)

- Request: the robot playthrough showed the torso group's 70 part names spilling out under the player panel (step 426). The user asks that known problems be fixed rather than listed.
- Target feature IDs: the current group's part list under its card ("Group cards name their parts", 2026-12-20).
- Protected neighboring features: the chips of other groups, the small steps under the part being made, card pictures, scrolling, every scene write (none).
- Files changed and why: `runtime/viewport_hud.py` — when the rows do not fit the panel, it shows the rows around the part being made and one last row counting the rest ("40 earlier", "+29 more"); `puree_ui/test_player_hud.py` — `test_long_part_list_stays_inside_the_panel` (fails without the fix).
- Behavior changes approved by user: none new; this keeps the approved part list inside its panel.
- Regression tests run: `pytest tests puree_ui` — 354 passed, 9 skipped.
- Desktop checks: a short robot run (Xvfb, steps 1–84) with the fix installed in a second profile. At step 83 the torso group lists the rows around FloorHoles and ends with "+54 more" inside the panel; before the fix the same step drew about ten rows below the panel. The full robot playthrough running now uses the build from before this fix.
- Known limitations: the counted parts are not clickable; their names show again as the current part moves.

## Change report: Group outline is one kind of row (2026-12-22)

- Request: "我一直觉得这个UI很奇怪，怎么会有好多不同类型的label…哪些信息是必要的" — a mockup was shown (one row style, three indented levels, three part rows, "part k of N" on the group card, other groups as cards with a part count); the user approved it: "我觉得右边的好多了".
- Target feature IDs: the group → part → small-step outline under the current group card (2026-12-20 reports), which this replaces.
- Protected neighboring features: card pictures and titles, Overview card, timeline dots, scrolling, Library/↑/Ⅱ/▶/↓/Teacher view controls, the turn card and captions; lessons without parts (Phone Stand, STEP lessons) keep their tool chips; every scene write (none).
- Files changed and why: `runtime/viewport_hud.py` — the current group shows the part just made (✓), the part being made (▸) with its small steps and the next part, all as plain rows of one width; the group card's subtitle is "part k of N" with a progress bar; other groups show "N parts" (or "✓ N parts") instead of chips; the "k earlier" / "+k more" counter rows are not drawn. This supersedes the earlier same-day windowed part list. `puree_ui/test_player_hud.py` — `test_group_outline_is_one_kind_of_row`, `test_long_group_shows_three_parts`, `test_part_being_made_lists_its_small_steps` (counters dropped), `test_lessons_without_parts_keep_their_chips`.
- Behavior changes approved by user: the mockup above; the 2026-12-06 "no subtitle" rule now has one exception, the part count of a group of parts.
- Regression tests run: `pytest tests puree_ui` — 355 passed, 9 skipped.
- Desktop checks: a short robot run (Xvfb, steps 1–32) with the new panel installed in a second profile, no Python errors. At step 31 the Torso shell card reads "part 4 of 53" with a bar; under it CavityRear ✓, BottomCavity ▸ with its small steps, then BottomCornerR. The full robot playthrough still running uses the build from before both panel changes. The website player was not changed.
- Known limitations: at 1600×1000 the panel shows the Overview, the current group and its outline; later group cards are reached by scrolling.

## Change report: Groups cut into sections named like video chapters (2026-12-23)

- Request: "可以借鉴一下 YouTube 的 video…自动分组…每名字是怎么样子" — after a short survey (YouTube chapters; VidChapters-7M: about 8 chapters a video, about 142 s each; titles specific, never "Intro"), the user approved the rules ("对对对，可以按照这个规则帮我整一下") and then the player change ("Blender 面板也改成‘章 → 节’吗？" — "要").
- Target feature IDs: AI subassembly chapters of recorded lessons (2026-12-19) and the outline under the current group card (2026-12-22 report), which now lists sections instead of parts.
- Protected neighboring features: recorded steps, their order and every number (unchanged; replay still matches the recording); card pictures and titles, Overview card, timeline dots, scrolling, the controls, the turn card and captions; groups without sections (older lessons) keep the part rows; lessons without parts keep their tool chips; every scene write (none).
- Files changed and why: `tools/f3d_replay/recording_to_lesson.py` — the grouping prompt also cuts each group into sections of about 10–20 steps, one visible result each, titled verb + result in 2–5 words (never generic, never only a part name; Boolean cutters named by what they cut); `normalize_sections` keeps each part once in following sections; each chapter stores its sections as step runs, and a part back after its section closed (a Boolean waiting for its cutter) stays in the section before it. `runtime/blender_adapter.py` — `_use_sections`: under the current group, the rows are its sections (✓ done, ▸ being made with its small steps, next) and the card reads "section k of N". `runtime/viewport_hud.py` — the count word comes from the step ("part" or "section"). Tests: `test_sections_named_like_video_chapters`, `test_group_cut_into_sections_lists_sections` in `tests/test_course.py`. The Studio (history-based-studio) uses the same prompt and shows the same outline in its Tree, Layers and Notes.
- Behavior changes approved by user: the rules and the player change above. The AI's role grows from naming groups to also cutting and naming sections; recorded content is unchanged.
- Regression tests run: `pytest tests puree_ui` — 357 passed, 9 skipped.
- Desktop checks: robot body lesson regrouped by Gemini with sections (6 chapters, 57 sections of 10–36 steps), converted (replay matches the recording), played on Xvfb for 36 steps with no Python errors: the Lower body frame card reads "section 1 of 6", then "section 2 of 6" with "Shape bottom cavity corners" ✓ and "Cut bottom interior cavity" ▸ listing its steps, then "Bevel lower corner edges".
- Known limitations: some AI section titles are still plain ("Shape front cavity cuts"); the author can rename them in the Studio and export the outline. The full robot lesson and the V8/Radial/H-Quad lessons have not been regrouped with sections yet.

## Change report: The Blender player plays what the Studio exports (2026-12-23)

- Request: "应该blender play只是play authoring导出的东西不是吗" — the plan was approved ("好"): the author uploads a .blend to the Studio, the AI groups chapters and sections only there, the author edits there, Export lesson downloads the edited lesson, Blender's Library imports and plays it. Added by the user: per-step text edits must carry over ("这个肯定要解决") and the 2,000-step upload limit goes ("处理上限问题…毕竟我们是学术的prototype").
- Target feature IDs: how recorded (.blend) lessons get their chapters, sections and step texts (2026-12-19 and 2026-12-23 reports); the .blend upload service.
- Protected neighboring features: recorded steps, their order and every number; the compiler, the player and its panel (unchanged); STEP generation and its prompt (unchanged, so `GenerationPromptTests` is untouched); the F3D replay route and its Download Blender lesson button; every scene write (none).
- Files changed and why: `tools/f3d_replay/recording_to_lesson.py` — the Gemini prompt and call are removed; `author_lesson(lesson, outline, texts)` applies the Studio's outline (chapters with why and sections) and the author's step texts, keyed by `rec`, the recorded action each step comes from (a saved modifier by part and name); `run --outline FILE` / `assemble LESSON OUTLINE OUT` replace `--groups`. Without an outline, chapters stay the per-part rules. `tools/f3d_replay/blend_to_player.py` (synced with the Studio's copy) — each viewer step carries the recorded action number (`args.recorded.seq`); the step limit is 20,000 (the snapshot vertex limit stays). `tools/f3d_replay/server.py` — `POST /blend` also writes and proves the Blender lesson for a recorded .blend (`models[0].blender_lesson`); new `POST /lesson` returns the lesson as the author left it (no Blender, no AI). `Dockerfile`, `prepare_image.sh`, `.gcloudignore`, `.gitignore`, `README.md` — the image carries the tutorial package for compile + check. Studio (history-based-studio, `index.html`) — "Export lesson" sends the lesson, the outline and the edited step texts to `/lesson` and downloads `NAME.lesson.json`. Test: `test_blender_lesson_is_what_the_author_exported`.
- Behavior changes approved by user: the plan above. Blender no longer groups or calls an AI.
- Regression tests run: `pytest tests puree_ui` — 358 passed, 9 skipped. Studio: `node --test` assemble, plan, translate — pass.
- Desktop checks: local service (not Cloud Run) with the robot body .blend: one upload gave the web package (938 steps) and the Blender lesson (1,060 steps, every one keyed to its recorded action). In the Studio (headless Chromium) the AI outline was applied, chapter 1 renamed "Body shell" and one step retitled; Export lesson downloaded the lesson with both edits. Imported into the Library and played on Xvfb to step 55 with no Python errors: the card reads "BODY SHELL · section 1 of 6" and the step row and turn card read the author's title. The full robot .blend (refused before, over 2,000 steps) now goes through the same local service in 124 s: 2,651 web steps and the proved 3,024-step Blender lesson in one 11 MB reply.
- Known limitations: the deployed Cloud Run service needs a redeploy (with `./prepare_image.sh`) before the live site can export. An author's "how" text is the spoken/transcript line in Blender; the key line on the turn card is still computed from the real operation.

## Change report: The Studio video shows the real Blender view (2026-12-23)

- Request: "我总觉得左边的视频播放器应该是…展示在blender中user是怎么看到老师指导" — of two options (record the real Blender window, or imitate it in the web page) the user chose the real window ("1").
- Target feature IDs: the Studio's left video player for recorded .blend models (history-based-studio); the Blender service.
- Protected neighboring features: the Blender player itself (unchanged: the capture drives the installed player with its own HUD actions, in a separate throwaway Blender session and profile, and never saves); the learner's own Blender session, data and Undo history (never touched: the capture is not a learner session); the Studio's 3D view (one click away, "3D"); Notes, Tree, Layers, Export lesson.
- Files changed and why: `tools/f3d_replay/capture_view.py` (new) — in Blender under Xvfb, adds the lesson to a temporary Library, opens it, jumps to each requested step at its OPERATE stage and screens the window once the teacher holds at the action (or after the demonstration when a step has no hold). `tools/f3d_replay/server.py` — `POST /view {lesson, outline, texts, keys}` applies the author's edits, maps each recorded action to its lesson step and returns JPEG frames; it needs `PLAYER_PROFILE`. `Dockerfile`, `prepare_image.sh` — the image gets Xvfb, ImageMagick and the player installed into `/app/profile`. Studio `index.html` — a Blender | 3D switch on the video (Blender first); the open section's frames are asked for once and kept for the page's life; a frame opens large on click. Test: `test_studio_blender_view_is_screened_in_a_throwaway_session`.
- Behavior changes approved by user: the choice above.
- Regression tests run: `pytest tests puree_ui` — 359 passed, 9 skipped.
- Desktop checks: local service, robot body lesson with the AI outline: 6 frames in 29 s including the compile; in headless Chromium the video showed "Getting the Blender view of this section…", then the section's 18 frames (the Lower body frame card, "section 1 of 6", the teacher's cursor and "Scale (S) ▸ type X 80 ▸ Enter").
- Full robot (same day, "机器人的教程不应该是从头到尾嘛"): the whole Open Duck Mini .blend (273 parts) went through the flow end to end. The Studio's grouping endpoint took up to 600 parts (was 200) and 290 s (Gemini took about 260 s): 8 chapters, 151 sections ("Inner trunk frame" … "Head and antenna"). In the Studio the video showed the real Blender view; Export lesson gave one 3,024-step lesson (1.3 MB), imported into the Library and played on Xvfb to step 28 with no Python errors ("ROBOTIC DUCK · INNER TRUNK FRAME · section 2 of 9"). The service image was built and run locally with Docker (one sandbox-only change: trusting this sandbox's proxy certificate); /blend and /view answered from the container. Size limits at the robot's density per step: the 2 MB lesson file and the 150 MB compiled lesson both run out at about 4,500–5,000 steps, so the robot needs no splitting; a larger model would be exported in parts.
- Known limitations: about 2.8 s per step, so a section of 18 steps takes about a minute the first time; frames are kept only while the page is open. The capture session has no learner model, so earlier parts appear as the teacher's traced outline rather than solid parts the learner would have built.

## Change report: The whole model as a faint ghost from the first step (2026-12-23)

Request (user): "之前很好的一点就是说，它有那个模型的虚影嘛。理论上来说，是不是其实我 Blender 的模式里面也应该从一开始就有那种模型的虚影啊".

Target feature IDs: the teacher's part references in project lessons (`runtime/blender_adapter.py` `_draw_references`).

Protected neighboring features: parts built so far, the goal outline of the part being taught, the fade aid and the Edit Mode target ghost are unchanged; the overview is unchanged (it already shows every part); STEP, Fusion and single-part lessons are unchanged (references need `project`); learner autonomy unchanged: the ghost is drawn only, nothing is added to or changed in the learner's scene, selection, mode, tool or Undo; STEP generation and its prompt are unchanged.

Files changed and why:
- `blender_adapter.py`: `future_parts` lists the parts not started before the current step, each at its finished shape; `_future_references` caches their meshes per step; `_draw_references` draws them as faint dashed lines only (`FUTURE_EDGE`, fainter than built parts; no fill, so a 273-part model stays cheap to draw).
- `tests/test_course.py`: `test_whole_model_ghost_shows_parts_still_to_come`.

Behavior changes approved by user: the finished model's outline is visible from the first step of a project lesson.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 360 passed, 9 skipped.

Desktop checks performed / remaining: the installed player captured by `capture_view.py` (Xvfb) on the recorded V8 lesson at its first steps: the whole engine shows as faint dashed lines around the first cube. Not yet watched on a real desktop or on the full robot (273 parts) for drawing speed.

Known limitations or unintended effects: a part made in several separate runs is shown at its last shape; the ghost is lines only, so it can look busy on dense models.

## Change report: The Studio's Blender view covers the whole tutorial (2026-12-23)

Request (user): "怎么就只有一小块有那个在 Blender 里面，不应该是全程吗？"; then, of the two ways offered, "一吧" (keep Blender open on the service).

Target feature IDs: the Studio's left player in Blender view (`tools/f3d_replay/server.py` `POST /view`, `tools/f3d_replay/capture_view.py`; the Studio page on `history-based-studio`).

Protected neighboring features: the Blender player itself is unchanged by this change (the capture drives the installed player as before and never saves); `POST /blend` and `POST /lesson` are unchanged; learner autonomy is not involved (the capture runs in its own throwaway profile on the service).

Files changed and why:
- `capture_view.py`: `--serve JOB_DIR` keeps one Blender open and takes job files one at a time; a lesson is opened again only when it changed; before each step the view is put back as the fresh session showed it (a Blender kept open drifted: the camera stayed zoomed on earlier parts, the sidebar closed); the one-off form still works (the area is looked up again after going full screen).
- `server.py`: `Viewer` starts that Blender on the first request, restarts it when it exits, and stops it when a job takes too long.
- `README.md`: deploy with 8 GiB (the open Blender holds about 1.7 GB with the full robot, and an upload starts another Blender).
- Studio page (`history-based-studio`): asks for the section in view first, then the next sections, 40 steps a request, one request at a time.
- `tests/test_course.py`: the serve mode, the view reset and the restart are asserted.

Behavior changes approved by user: the Blender view is fetched ahead through the whole tutorial while the author watches.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 360 passed, 9 skipped; Studio `node --test` assemble/plan/translate: 0 failures.

Desktop checks performed / remaining: local service with the installed player: V8 3 steps 19 s on first request, then 10 steps 22 s and 40 steps 89 s with Blender kept open; full robot 10 steps 83 s (opening the lesson), then 40 steps 130 s (about 3.3 s a step, against about 3 s a step of Studio playback). Robot screens at steps 190 and 209 show the whole model from the same view. Not yet run on Cloud Run.

Known limitations or unintended effects: editing a step's text changes the lesson, so the next request opens it again (about 50 s for the robot); on the robot the capture is slightly slower than playback, so a long uninterrupted play can catch up with it.

## Change report: Authoring logic — merged moves, plainer step text, touching parts, author titles (2026-12-23)

Request (user): "我现在想要专门整一下authoring interface里面处理信息的逻辑", then "都改" for the four points offered; of the choices asked, "两边都合并（推荐）" (merge repeated small moves in the Studio and in the Blender player) and, for author edits, "改名字和说明" only (rename chapters and sections, edit their descriptions; no merging, splitting or moving).

Target feature IDs: the recorded-.blend authoring path (`tools/f3d_replay/blend_to_player.py`, `tools/f3d_replay/recording_to_lesson.py`), the Studio page on `history-based-studio` (`partsSummary`, `api/assemble.js`, Notes editing), and in the player only Object Mode transform steps (`native_compiler.py`, `modules/modeling_action/actions.py`, `runtime/blender_adapter.py`, `schema.py`).

Protected neighboring features: STEP generation and its prompt (`puree_ui/extension/step_worker.py`) are unchanged, so `GenerationPromptTests` needed no change; learner autonomy is unchanged (a merged step still waits for the learner to make each move); every other step kind plays as before; the AI's role stays grouping and naming.

Files changed and why:
- `recording_to_lesson.py`: `merge_moves` joins back-to-back Object Mode moves, scales or turns of one part with the same orientation (and the same axis, for turns) into one step listing each move (`args.moves`); `convert` uses it.
- `blend_to_player.py`: uses the same merge, so the Studio and the player agree; a merged step reads "Press S, type 0.12, Enter. Then S, then Z, type 15, Enter."; keystroke text is shorter ("Press G, then X, type 300 mm, Enter."); "Keep the selection from the last step." is no longer written; a modifier step no longer ends with "Result: W × D × H mm", and a hidden Boolean cutter reads "Then hide X (select it, H) to see the cut."
- `native_compiler.py`: a merged step runs each move in turn and keeps the part's placement after each (`stages`).
- `actions.py`: a merged step has one sub-action per move (`obj_resize`, `obj_resize:2`, …), each checked against its stage or a later one (checks are live, so a later move does not untick an earlier one).
- `blender_adapter.py`: `obj_at` accepts a list of places.
- `schema.py`: `object.transform` accepts `moves` (2–12 moves of one kind, each validated as its own step).
- Studio (`history-based-studio`): the parts summary sent to the grouping AI lists, for each part, the parts it touches (boxes meet or overlap within 1% of the model); the prompt says to use it. The Source Timeline lists every command of a merged step. Chapter and section titles stop at 40 characters and descriptions at 140 while typing (what the Blender lesson keeps); renaming a section refreshes the hierarchy.
- `tests/test_course.py`: `MergedMoveTests` (merge rule, lesson step and player sub-actions, schema); the export test asserts the chapter title and description. `tests/gui_playthrough.py` performs each move of a merged step.

Behavior changes approved by user: repeated small moves appear as one step with one tick per move in Studio and player; plainer, shorter step text; grouping sees which parts touch; author renames and descriptions reach the Blender lesson.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 363 passed, 9 skipped; Studio `node --test` assemble (7, incl. the new touch test)/plan/translate: 0 failures. V8 export: 318 steps, 60 merged, all 48 parts taught, final shapes exact. Robot Studio package: 2651 → about 1609 steps. Grouping with and without the touch list (gemini, 3 runs each): touching pairs kept in one group V8 23/23/30% → 32/30/23%, robot 63/58/58% → 65/61/60% — a small, noisy gain.

Desktop checks performed / remaining: full GUI walkthrough of the merged V8 lesson under Xvfb (installed player, `rec-v8merge`): merged steps 4 (scale, then scale Z) and 7 (move X, Y, Z) were each performed move by move and passed; the run was still in progress (step 44 of 318) when this report was written. Not yet watched on a real desktop.

Known limitations or unintended effects: only moves with no other action between them are merged; a learner who makes the moves in another order is not counted until the part reaches a recorded stage.

## Change report: Chapter order graph and chapter recap (2026-12-23)

Request (user): asked how grouping works and whether to learn from NoteIt (UIST 2025); of the three ideas offered (chapter order graph, chapter recap, a hand-made reference grouping), "前俩" (the first two).

Target feature IDs: the Studio Tree and Notes (`history-based-studio`); the chapter script written by `tools/f3d_replay/recording_to_lesson.py` for recorded lessons. A player check fix found by the V8 walkthrough (`runtime/blender_adapter.py` `_refresh_op_ref`).

Protected neighboring features: STEP generation and its prompt are unchanged; the player code that shows beats is unchanged (the recap is an ordinary non-stopping WHY beat); learner autonomy is unchanged.

Files changed and why:
- Studio `index.html`: `chapterNeeds()` reads from the recording which chapters must come first (a part of chapter k uses a part made in chapter j: Boolean cutter, mirror or array object); the Tree draws an orange dashed arrow from j to k and writes "After j", "Before k" or "Any order" on each chapter. `recapText(k)` shows "Done: … Next: …" after a chapter's last section in Notes.
- `recording_to_lesson.py`: `chapter_recap` and one WHY beat on each chapter's last step (target result, no stop), same words as the Studio.
- `blender_adapter.py`: the operation's start selection is taken again when the learner picks another part in the step; before, a step that began on another part measured from the previous part (V8 step 55: Supercharger scaled 0.35 read as 0.42 and never ticked).
- `tests/test_course.py`: the recap beat (and that the chapter script still validates); the part-switch reference.

Behavior changes approved by user: the Tree shows which chapters must come first; each chapter ends with a one-line recap in the Studio and the Blender lesson. The check fix makes an existing check measure what it was meant to.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 364 passed, 9 skipped; Studio `node --test` assemble/plan/translate: 0 failures. V8 lesson assembled with the AI outline validates (`validate_spec`, `validate_decisions`); 7 recaps. V8 Tree: chapters 2–5 after chapter 1, 6 and 7 any order; robot: 4 and 5 after 1.

Desktop checks performed / remaining: the earlier V8 walkthrough failed at step 55 (the part-switch measure above); the rerun with the fix was in progress when this report was written. The recap beat was not yet seen in the Blender player.

Known limitations or unintended effects: only Boolean, mirror and array objects count as "needs"; parts that merely touch or sit on each other do not; the Tree's arrows lie left of the spine and can be many on large models (at most 8 lanes).

## Change report: AI grouping by understanding, not by contact (2026-12-23)

Request (user): after comparing the AI's V8 groups with a reference grouped by function, "我觉得是按照理解分组？" (group by understanding).

Target feature IDs: the Studio's AI grouping (`api/assemble.js` prompt, `partsSummary` in `index.html`, on `history-based-studio`).

Protected neighboring features: sections, ordering rules, dependency order, the Blender export and the player are unchanged.

Files changed and why: the "touches" list added earlier today is removed (with it the AI grouped by location: ignition parts into the heads, the ECU into the exhaust); the prompt now says a subassembly is a set of parts that do one job a learner can name, decided from what each part is for, with position only breaking ties. `tests/assemble.test.js` asserts the rule.

Behavior changes approved by user: grouping by what parts do together.

Regression tests run / outcomes: Studio `node --test` assemble: 7 passed. V8 against the functional reference (ARI, 3 runs each): with touches 0.75/0.71/0.94; without touches, old prompt 0.94/0.95/0.83; new prompt 0.85/1.00/1.00 (the 0.85 run put cooling with the belt drive). Robot: 7 groups in all 3 runs, same top-level split.

Desktop checks performed / remaining: not run on the live site yet.

Known limitations or unintended effects: the reference grouping is one person's (made by Claude for discussion), not a user study.

## Change report: AI writes the step wording for a 14-year-old beginner (2026-12-23)

Request (user): after a novice read-through of V8 chapter 2, "这些信息其实都应该是 AI 生成的…调节它的 prompt 就好了…类似一个十四岁的 young person…不要 defensive，就是要跟他讲清楚". This widens the AI's role from grouping and naming chapters and sections to the wording of recorded steps.

Target feature IDs: Studio step wording (`history-based-studio`: new `api/wording.js`, `api/_prompts/wording.js`, `api/_lib/wording.js`, `index.html`); the audience rule in the STEP generation prompt (`generation/worker.py`, re-exported by `puree_ui/extension/step_worker.py`) and `GenerationPromptTests`.

Protected neighboring features: every number, key, menu name and part name stays as recorded; the player's checks, actions and runtime phrases ("your turn" lines) are unchanged; author edits still win over AI wording; grouping, export format and player code are unchanged.

Files changed and why: the Studio sends one section at a time (part, mode, rule draft title and instruction) to `/api/wording`; Gemini rewrites title and instruction for a 14-year-old; `checkWording` keeps the model's text only if it contains every number, key and the part name of the draft, otherwise the step keeps its draft. The wording is shown in Notes, cached per model in the browser and sent with the author's texts on export, so the Blender lesson gets it. The chapter-naming prompt and the STEP prompt's AUDIENCE line say the same audience: "write so a 14-year-old understands: plain, direct words, a Blender word explained the first time it appears, no hedging or warnings".

Behavior changes approved by user: AI-written step wording for a 14-year-old; the audience level in both prompts.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py` : 366 passed, 9 skipped; Studio `node --test` assemble/plan/translate/page/wording: 0 failures; the wording flow with a stubbed endpoint: 20 sections requested for V8, AI text shown in Notes, a refused step kept its draft, export carries the AI text.

Desktop checks performed / remaining: real Gemini output not yet seen: the Gemini key returns HTTP 402 (billing) both on Vercel and locally. The Blender player with an exported AI-worded lesson not yet run.

Known limitations or unintended effects: the player's own runtime phrases (e.g. "In the modifier panel set Mirror Object Block", "Drag the white circle…") are templates, not AI text; the novice audit lists four of them for a later, approved change. The fact check is textual: it cannot tell if the AI explains a step wrongly while keeping its numbers.

## Change report: The Blender card shows the author's plain words for recorded lessons (2026-12-24)

Request (user): after the V8 walkthrough showed AI-written titles but template action lines ("Modifier panel ▸ Count 8 · Constant Offset on …"), asked whether the action line should also be the AI's instruction: "要".

Target feature IDs: the learner turn card in `runtime/blender_adapter.py` (`_draw_turn_card`, new `_told_how`).

Protected neighboring features: STEP-generated lessons are unchanged (the rule applies only to lessons whose steps carry a recorded action, `rec`); the hint at the cursor still shows the exact keys ("Scale (S) ▸ type X 1.2 ▸ Enter"); checks, spotlight, arrow, Skip, replay, selection status and Tell me more are unchanged; no learner data is touched.

Files changed and why: when a recorded lesson's step has a `how` (only the Studio's author or AI wording sets one on a recorded lesson), the card shows it (up to 4 wrapped lines, card up to 640 px) in place of the action label and the "your turn" line. `puree_ui/test_teacher_presentation.py`: `AuthorWordsOnCardTests`.

Behavior changes approved by user: the AI's plain instruction is the card's text in recorded lessons.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 366 passed, 9 skipped before the new test; `puree_ui/test_teacher_presentation.py`: 97 passed with it. V8 GUI walkthrough of the lesson exported from the live Studio (AI wording): PASS (stops 1, tips 2, turns 82, cues 1399, 3701 s).

Desktop checks performed / remaining: screenshot of V8 step 21 under xvfb shows the AI sentence on the card and the keys at the cursor. A first attempt keyed on the lesson's `method`, which the compiler overwrites; it now keys on `rec`.

Known limitations or unintended effects: the AI sentence covers the whole step, so on a step split into several turns (three scales) the same sentence stays while the cursor hint moves through the keys. Follow-up the same day (user: "要啊"): the step's name moved into the row beside the buttons, so the card has no empty row; checked under xvfb on V8 steps 21–22 (the full walkthrough was not rerun for this layout change).

## Change report: The teacher's cursor says one thing at a time, in its own colour (2026-12-24)

Request (user): liked the cursor of another tool, where the pointer and its label share one colour and the label names only the current action; after seeing a before/after picture on a real player screenshot: "好多了！…你这一改明显多了".

Target feature IDs: F12 (virtual teacher cursor and its label), draw-only.

Protected neighboring features: the exact keys stay in full on the learner's turn; checks, holds, timing of the demonstration, cards, spotlight, arrows and spoken text are unchanged; nothing of the learner's is written (F17).

Files changed and why: `tutorial/modules/modeling_action/actions.py`: `cue_parts` splits an action's label into single actions ("Scale (S) ▸ type X 3 ▸ Enter" becomes "Press S", "Type X 3", "Press Enter"; the values of a modifier panel one by one), `cue_now` picks the current one, each for at least 0.9 s. `runtime/blender_adapter.py`: `_cue`; the cursor, its click ring and its label are drawn in `TEACHER_HAND` (the teacher lavender's deep tone) with a white outline. `puree_ui/test_adaptive_turns.py`: `TeacherCueTests`.

Behavior changes approved by user: colour of the cursor and label; one action at a time while the teacher demonstrates.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 370 passed, 9 skipped.

Desktop checks performed / remaining: first 5 steps of the recorded Radial lesson under xvfb in Blender 5.3, screenshots of the teacher's and the learner's turn. A full walkthrough of a recorded lesson was not rerun for this change.

Known limitations or unintended effects: for modifier steps the cursor still goes only as far as the viewport's edge nearest the Properties editor, or stays near the part when no such editor is open; it does not reach the real button. A long value list can still be on an earlier value when the learner's turn begins; the full line then appears.

## Change report: What is being changed stays lit, and the current step is solid purple (2026-12-24)

Request (user): from before/after pictures of the player, approved "轮到你时，要改的零件保持亮" and "做到哪一步，用实心紫色标出来" ("其他都很好"). The third picture, keys drawn as keycaps, was not approved as drawn and is not built.

Target feature IDs: F12, F13 (learner-turn spotlight and the panel's step list), draw-only.

Protected neighboring features: the darkening still lifts when the learner starts operating; when the place to look is a real Blender control only that control is lit; cards, checks, holds and spoken text unchanged; nothing of the learner's is written (F17).

Files changed and why: `runtime/blender_adapter.py`: `_model_hole` also covers sizing, moving, turning and adding (`_change_box`: from the start to the goal), `_dim_except` can fade out softly, the teacher's hand and label are drawn above the darkening when the place to look is on the model (`_hand_lit`). `runtime/viewport_hud.py`: `NOW`, the current small step is a solid bar with white text. `puree_ui/test_adaptive_turns.py`: two regressions.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 372 passed, 9 skipped.

Desktop checks performed / remaining: first 5 steps of the recorded Radial lesson under xvfb in Blender 5.3, screenshots of learner and teacher turns. No full walkthrough was run.

Known limitations or unintended effects: a part whose goal fills the view leaves little of the view dark. The Phone Stand walkthrough stops at step 4 ("action hold did not tick move_y") with this change's predecessor and with the code before it; not caused by these changes, not yet explained.

## Change report: The teacher's cursor names the task being completed (2026-12-24)

Request (user): "鼠标上点的就是显示的应该是那个任务才对": the cursor should say which task is being completed, as in the tool the user likes, not only what is pressed.

Target feature IDs: F12 (the teacher cursor's label), draw-only.

Protected neighboring features: keys and values stay, as the smaller second line (one at a time while the teacher shows it, the full line on the learner's turn); checks, holds, cards and spoken text unchanged; nothing of the learner's is written (F17).

Files changed and why: `runtime/blender_adapter.py`: `_task_name` (the step's section in the outline, else the step's own name); the label has two lines during an operation. `puree_ui/test_adaptive_turns.py`: one regression.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 373 passed, 9 skipped.

Desktop checks performed / remaining: first 5 steps of the recorded Radial lesson under xvfb in Blender 5.3, screenshots looked at. No full walkthrough was run.

Known limitations or unintended effects: section names are as written when the lesson was generated ("Model the base plate"); chapter names still name parts ("Engine stand"). The turn card still explains steps by shortcuts. Both wait for the user's decision.

## Change report: Step cards show a picture and what to do; sizes and keys are folded away (2026-12-24)

Request (user): "主要是要做什么而不是数值" (what to do matters, not the values); on the mock-up: "那个图我觉得非常好，信息量也对"; then asked to see it for real.

Target feature IDs: F12 (the turn card and the teacher cursor's label), draw-only.

Protected neighboring features: only steps that carry the new optional text `do` use the new card, all other lessons keep theirs; Replay, Skip/Next, status lines, checks, holds and spoken text unchanged; the picture is drawn from the lesson's own meshes and nothing of the learner's is read or written for it (F17).

Files changed and why: `visuals/step_picture.py` (new): grey is what is there, purple is what the step makes, arrows show growing and moving. `runtime/blender_adapter.py`: `_draw_task_card`, `_step_picture`, `_step_do`; the cursor's second line names the step in place of keys and numbers until the card's bottom line is opened, mouse moves ("Drag the yellow handle…") stay. `modules/modeling_action/actions.py`: `is_typing`. `tools/f3d_replay/recording_to_lesson.py`: an author's text may carry `do`. Tests: `tests/test_step_picture.py` (new), `puree_ui/test_teacher_presentation.py`, `puree_ui/test_adaptive_turns.py`.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 380 passed, 9 skipped.

Desktop checks performed / remaining: first 5 steps of a trial lesson (the recorded Radial engine's first chapter, 45 steps) under xvfb in Blender 5.3, screenshots looked at, the bottom line opened by calling its action. No full walkthrough; the bottom line was not clicked with a mouse.

Known limitations or unintended effects: (whole-part sizes and places had to be within 3 % of the part's size; changed by the next report.) A very small starting shape is drawn larger than life in the picture. The Studio does not write `do` yet; the trial texts came from a separate script and the generation prompt is unchanged.

## Change report: Sizing and placing whole parts by eye counts as right (2026-12-24)

Request (user): "对，拉到差不多就算对了" (yes, dragging it close enough is right).

Target feature IDs: F12 (the checks of whole-part actions and the hint at the cursor).

Protected neighboring features: parts made by typed values are recognised first and exactly as before; the teacher's model stays exact; modifier settings are still checked as typed and still shown; checks only read, the learner's parts are never corrected (F17).

Files changed and why: `modules/modeling_action/actions.py`: `box_fits` (size within 25 % each way, each side of the box within 15 % of the part's size or 3 % of the model so far, less for small parts; a visible change counts only past half way), the box before the step in the check, `hand` (the same change with the mouse). `runtime/blender_adapter.py`: `_same_place` accepts either way, `_match_places` pairs exact parts first and then the closest, the cursor says "Scale tool ▸ drag the red handle" on task cards until the exact values are opened. `tests/gui_playthrough.py`: `EXCAM_TEST_ROUGH` also applies to whole parts. `puree_ui/test_by_hand.py` (new).

Behavior changes approved by user: as in the request. It applies to every recorded and project lesson, not only to lessons with task cards.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 385 passed, 9 skipped. Calculated over the whole Radial lesson with sizes 8 % off and places 1 % of the model off: 11 of 461 moves refused, all on parts 2 to 4 mm large.

Desktop checks performed / remaining: the whole first chapter of the recorded Radial engine (45 steps) under xvfb in Blender 5.3, played to the end three times by the simulated learner: by typed values, and with sizes 8 % and places 1 % of the model too far or too short. The simulated learner's part is set to the lesson's shape at Edit Mode steps, so a slip does not carry past those. A small V8 lesson stops at step 7 (an Edit Mode "scale_x" that is not ticked); it stops at the same step with the code before this change. The Phone Stand walkthrough stops in a similar place (step 4). Neither is explained yet.

Known limitations or unintended effects: small parts still need care or the exact values. A change too small to see (under 3 % of the part) may be ticked before the learner does it. Growing a 2 mm cube to 50 mm takes several drags of the handle; no person has tried it. The teacher still says the keys and numbers aloud.

## Change report: Done actions are ticked again, large growth uses S, and task steps are spoken as tasks (2026-12-24)

Request (user): "几个问题都改了" (fix all of them), the three problems listed under the previous report.

Target feature IDs: F12 (the checks of Edit Mode actions, the cursor's hint) and the spoken lines of steps that carry `do`.

Protected neighboring features: tolerances unchanged; lessons without `do` keep their spoken lines; checks only read, the learner's model is never changed (F17); recorded steps unchanged.

Files changed and why: `runtime/blender_adapter.py`: `_refresh_op_ref` takes the start again when the number of points changed before a move or scale; Replay keeps where a step really began, so an action already done stays done; `_action_explain` and `_you_do` use `hand_lines`. `modules/modeling_action/actions.py`: `hand_lines` says the tool and the handle, no numbers; growing three times or more is taught as "point next to the part, press S and the axis, pull away, click", also in the cursor's hint. `tests/gui_playthrough.py`: after the script swaps in the teacher's mesh, the step's start is taken again. `puree_ui/test_by_hand.py`: regressions.

Behavior changes approved by user: as in the request. The S way for large growth is the implementer's choice and applies to every lesson that shows the mouse way.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 389 passed, 9 skipped. The two tests about a step's start read the source text, they do not run it.

Desktop checks performed / remaining: under xvfb in Blender 5.3, simulated learner. The small V8 lesson, which stopped at step 7, plays to the end; the same run with the old code still stops. The Phone Stand, which stopped at step 4, plays to the end after a fix to the script (its mesh swap counted as an added cube). The Radial engine's first chapter (45 steps, sizes 8 % off) plays to the end. With simulated mouse events one pull of the Scale handle made a 2 mm cube about 1.8 times larger; S from 25 pixels away made it 26 times larger.

Known limitations or unintended effects: no person has tried the S way. Large growth needs two keys, so its spoken line names them. The generation prompt is unchanged: it does not write `do`.

## Change report: Turning parts and turning the view (2026-12-24)

Request (user): modeling also needs turning ("有时候建模也要转角度对吧"); then "要" (yes) to both proposals: turning parts, and turning the view.

Target feature IDs: F12 (turn picture, check of a turned part, hints and spoken lines), F14 (the learner turns the view the first time).

Protected neighboring features: only the view is read for the new action, and the player does not turn it (F17); model checks stay read-only; sizes and places keep their tolerances; lessons without `do` keep their cards.

Files changed and why: `runtime/turning.py` (new): compares how far a part reaches in 64 directions, so a part turned the other way is told apart, a part that looks the same either way is right either way, and about ten degrees off is still right. `runtime/blender_adapter.py`: `_placed`, `_by_shape`, `_turned_wrong` use it; a new action `look` ("hold the mouse wheel and drag") comes before a selection that faces away and is done once that side is in sight; at a first-visit stop the teacher leaves the view alone until the learner has done this once, then turns it as before. `runtime/camera.py`: `in_sight`. `visuals/step_picture.py`, `visuals/blender_draw.py`: a curved arrow the way the part turns, that part alone; an edited side is drawn from where it can be seen, and a small edited part alone. `modules/modeling_action/actions.py`: the hint and voice for turning, with Ctrl held for even steps. `tests/gui_playthrough.py`: turns the view, and with `EXCAM_TEST_WRONG_TURN` turns parts the wrong way first. Tests: `tests/test_step_picture.py`.

Behavior changes approved by user: as in the request. The stricter check of turned parts and the `look` action apply to every lesson, not only to those with task cards.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 395 passed, 9 skipped. Calculated on real lessons: all 59 turns of the Radial engine and all 31 of the V8 are accepted when right; the wrong way is refused in 19 and 18 of them, and looks the same in the others (cylinders). Five degrees off is accepted everywhere but on one fan blade.

Desktop checks performed / remaining: an 18-step trial from the Radial crankcase with hand-written `do` texts under xvfb in Blender 5.3, simulated learner: a cylinder tilted the wrong way was not ticked and was ticked once put right; the `look` action appeared for a screw's back face and was ticked after the view turned. The trial, the Phone Stand and the Radial engine's first chapter (45 steps, sizes 8 % off) play to the end. After those runs only the card picture changed (a smaller face drawn on an existing one is marked); it was checked by rendering 12 cards. The script turns the view by setting it; separately, a real wheel drag of 400 pixels turned Blender's view by 121 degrees. The Rotate tool's ring was not dragged with a mouse. No person has tried it.

Known limitations or unintended effects: `look` knows which way a face points, not whether another part stands in front. When faces on two sides must be selected, one in sight is enough. The EXCAMPLE panel can cover the ball at the top right. In 14 of the Radial engine's 33 face selections the face points away from the usual view. The generation prompt is unchanged.

## Change report: Teacher view becomes Reset view (2026-12-25)

Request (user): it was unclear what the "Teacher view" button does ("我其实一直不大理解那个 teacher view 那个 button 是干什么的"); then "可以" (yes) to renaming it and showing it only when it does something.

Target feature IDs: F14 (the button in the panel).

Protected neighboring features: what the button does (it returns to the teacher's framing), the automatic framing, the rest of the panel; the learner's model, selection, mode, tool and Undo (F17).

Files changed and why: `runtime/viewport_hud.py`: the button reads "Reset view" and is drawn only when the state says so. `runtime/teacher.py`, `runtime/camera.py`: `view_away` compares the learner's view with the teacher's framing; more than about 15 degrees, half the distance sideways or nearly twice the zoom counts as away. `runtime/blender_adapter.py`: passes this to the panel; it only reads the view.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 396 passed, 9 skipped.

Desktop checks performed / remaining: Radial lesson under xvfb in Blender 5.3: no button at the teacher's framing, the button after the view was turned by script, none again after the reset. Not tried by a person.

Known limitations or unintended effects: the button also appears when the teacher held back a re-framing because the learner was moving the view. The limits for "away" are the implementer's choice.

## Change report: Exported lessons open, and their clips play (2026-12-25)

Request (user): "那就是导出的东西为什么 Blender 不能接受呢" (why does Blender not accept what is exported), and a voice for the clips the author puts in.

Target feature IDs: F03 and F05 (opening an exported lesson), F14 and F15 (clips).

Protected neighboring features: files of design notes (.txt / .json) are still notes; building from a model is unchanged; lessons without clips play as before; the learner's model, selection, mode, tool and Undo (F17).

Files changed and why: `puree_ui/native_extension.py`: the file window and drag and drop recognize an exported lesson, add it to the library and open it. `tutorial/loader.py`: `is_lesson_file`. `runtime/clips.py` (new): reads the clips, finds their steps, and turns the Studio's camera into a view. `runtime/blender_adapter.py`: `_play_clips`, `_clip_view`, `_draw_clip`. `tutorial/compiler/native_compiler.py`: keeps the clips in the compiled lesson. `runtime/viewport_hud.py`: the button reads "Design file or exported lesson". `tools/f3d_replay/recording_to_lesson.py`: a reason from the Studio says whose it is, and texts keep to the player's length; before this, the player refused every exported lesson that had one.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 408 passed, 9 skipped.

Desktop checks performed / remaining: under xvfb in Blender 5.3. The whole Radial engine (672 steps), uploaded as a .blend and exported by the website, opened through the file window's code path; a shorter lesson was opened by the drop operator from add-on 1.18.0 in a clean profile. In both, a Mode, a View and a Tool clip played before a Bevel, and the script saw the learner's objects, selection and mode unchanged. After the service was deployed, the live website's export was opened again, untouched, by the drop operator from add-on 1.18.0. Lessons without clips play to the end as before: the Radial engine's first chapter (45 steps, sizes 8 % off) and the 18-step turning trial (exact sizes, wrong turns first). With sizes 8 % off the turning trial stops at a Move of 16.7 mm that ends 0.7 mm off; it had only been run with exact sizes before. The voice was not heard: it is the Mac's own, and there is none here. macOS file window and a real drag with the mouse are not checked. No person has tried it.

Known limitations or unintended effects: a View clip without an angle keeps the usual framing. Clips are also shown again after a seek to the start of their step. The generation prompt is unchanged: only the author's Studio writes clips.

## Change report: A part turned a little off still counts in later steps (2026-12-25)

Request (user): "解决啊都" (solve them all), about the open points of the report above: a rough drag that is sometimes not ticked, V8 and H-Quad not yet opened from the website, the whole Radial engine not yet played. Earlier: "对，拉到差不多就算对了" (close is right).

Target feature IDs: F12 (checks of whole-part actions), F14 and F15 (the picture on a clip's card).

Protected neighboring features: a part that was not moved, or was turned the other way, is still not ticked; sizes are checked as before; the learner's model, selection, mode, tool and Undo (F17).

Files changed and why: `runtime/blender_adapter.py`: `_same_place` also accepts a part by its own shape and middle (`_tilted_there`). A thin screw turned 97 instead of 90 degrees fills a clearly wider box, so every later move of it was refused although it was in place. `runtime/turning.py`: `shape_in_box`, `middle_near`, `moved_there` (also for a part the learner is asked to click); the half-way rule now holds for every move that can be seen, not only for long ones; `faces_right` also compares a part made a little too big or small at its right size, because a thin rod 8 % too long and 9.6 degrees off was refused although each alone is close. `modules/modeling_action/actions.py`: `TOL_SMALL`: a small part may be off by half of itself (before: a quarter), still at most 3 % of the model. `runtime/clips.py` `icon`, `visuals/icons/`, `tools/make_clip_icons.js`: the clip card shows Blender's own icon, as the Studio does; before, tools without a toolbar button showed a letter. `puree_ui/build_native.py`: version 1.18.1, and it stops when the icons are missing. `tests/gui_playthrough.py`: the simulated learner's slip is at most 40 % of a step's change and 8 degrees; before, it could undo a small step.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 412 passed, 9 skipped. Calculated on recorded lessons, parts turned about 7 degrees too far: before, 194 of 279 later checks of the Radial engine, 79 of 104 of the V8 and 137 of 301 of the H-Quad were accepted; now all are. No part counts before it was moved (three moves in V8 and H-Quad are too short to see, see below) or turned; one turned the other way counts only where the two ways look nearly the same. Of 4779 turns of the Radial engine with size and angle both 8 % off, 54 are refused (before: 111), all of them more than ten degrees off.

Desktop checks performed / remaining: under xvfb in Blender 5.3. The live website's exports of the Radial engine (672 steps), V8 (318) and H-Quad (735) opened by the drop operator, and all 63 clips in them played, with the learner's objects, selection and mode unchanged. The 18-step turning trial passes with sizes 8 % off (it stopped before). A simulated learner whose drags are 8 % off built all 672 steps of the Radial engine, in chapters and shorter pieces played side by side, each with the parts it refers to; not in one sitting from start to end, and chapter 1 with the version before these changes. The first tries stopped at a moved screw, a turned thin rod and a part to click, which led to the changes above; those steps were played again. V8 and H-Quad were not built through. The voice, the macOS file window and a real drag with the mouse are not checked. No person has tried it.

Known limitations or unintended effects: a part smaller than about 2 % of the model is refused when it is 1 % of the model off, since that is more than half of the part. A move shorter than 3 % of the part itself cannot be seen and is ticked at once, as before. Subdivide, Join, Merge, Bridge, Apply and Convert have no icon in Blender and show a letter.

## Change report: The teacher's hand points at the real modifier button (2026-12-25)

Request (user): "修改器，光标那个问题当然要改了" (of course fix the cursor in the modifier steps). It pointed at the model while the button is in the Properties editor.

Target feature IDs: F12 (teacher cursor, spotlight and cursor label of modifier steps), draw-only.

Protected neighboring features: the turn card, the checks and the wording of modifier steps; every other step's cursor and spotlight; F17: the player never switches the learner's Properties tab, it lights the wrench until the learner opens it.

Files changed and why: `runtime/properties_guide.py` (new): places of the wrench tab, "Add Modifier" and the rows of Boolean, Mirror, Bevel, Array and Solidify, measured in Blender 5.3. `runtime/blender_adapter.py`: the hand crosses into the Properties editor, the button is framed and the rest is darkened on the learner's turn; the label beside it names only the click to make now. With a maximized 3D view it says Ctrl+Space brings the editor back. Read-only: the shown tabs are read from Blender's refusal of an unknown tab name. `tests/gui_playthrough.py`: `EXCAM_TEST_LAYOUT=1` keeps Blender's normal layout and opens the wrench tab as a learner would.

Behavior changes approved by user: as in the request.

Regression tests run / outcomes: `python3 -m pytest -q tests puree_ui --ignore=tests/blender_live_test.py`: 418 passed, 9 skipped (new: `tests/test_properties_guide.py`).

Desktop checks performed / remaining: Radial's Array steps in Blender 5.3 under xvfb, normal layout and maximized view; places compared with screenshots at interface sizes 1 and 1.5. Not checked on a Mac; not tried by a person.

Known limitations or unintended effects: Blender does not tell scripts where its buttons are. Under another kind of modifier, a folded one, a changed sub-panel or a scrolled list, the whole list is framed or the frame can be off. The menu that opens after "Add Modifier" is not marked.

## Change report: Choose a chapter by its picture, then follow it part by part (2026-12-25)

Request (user): match the player's small panel to the new authoring interface, with a better visual way to choose and follow; "我觉得现在方向对的，你就把 usability 做到极致就好，就做这一个案例" (the direction is right, take usability to the extreme on this one case, the Radial engine).

Target feature IDs: F02, F07 (panel of lessons made of parts), F12 (hand and tool light when a whole part is dragged), F13 (faint goal model), F14 (view after a jump), F18.

Protected neighboring features: lessons of one part keep their chapter list; Library, Studio view, voice, clips and the turn card's picture are unchanged; F17 stays read-only.

Files changed and why: `runtime/outline.py`, `runtime/plain_steps.py` (new). `runtime/viewport_hud.py`: chapters as a picture grid with minutes and progress; inside a chapter the open section shows its parts and Blender's own tool icons; one block timeline is the seek bar. `runtime/blender_adapter.py`: the panel's state, the part pictures, the hand clicks the tool first and then shows the pull again and again, one pointer instead of two, the view goes to the work after a jump into the middle of a chapter, a tutorial opened again goes on where the learner was, other chapters' faint lines fade when the view is close. The panel no longer asks the view and the view the panel in a circle (about a thousand calls deep in each redraw; it also stopped the learner's place from being saved). `visuals/step_picture.py`: pictures of a chapter or part in the finished model. `storage/library.py`, `puree_ui/native_extension.py`: `progress.json` next to the library. `runtime/attention.py`: plain texts for whole-part tools. `modules/design_goal/logic.py`, `runtime/compilation.py`: chapters are checked once per lesson, not in every redraw.

Behavior changes approved by user: the panel as above; round up/down chapter buttons are gone for lessons made of parts (the grid replaces them).

Regression tests run / outcomes: `pytest tests` 131 passed; `pytest puree_ui` 302 passed, 9 skipped (new: `tests/test_outline.py`, panel tests in `puree_ui/test_player_hud.py`). The tests of the replaced part list were replaced with it.

Desktop checks performed / remaining: Radial, V8 and H-Quad panels in Blender 5.3 under xvfb; the first steps of the Radial played by a simulated learner; the learner's place is saved and read again. Not checked on a Mac, with a real mouse, with real voice, or by a person.

Known limitations or unintended effects: a redraw of the Radial takes 60-85 ms with software drawing here; not measured on a graphics card. Part names are the model's own ("Cyl").

## Change report: The player follows what the learner really did (2026-12-25)

Request (user): the player should read the learner's state: steps have an order, and "I selected only one face and then followed you to the tool; it works, but the result is different".

Target feature IDs: F17 (checks and recovery on the learner's turn), F12 (hand and light), read-only.

Protected neighboring features: learner autonomy: nothing is selected, undone or switched for the learner; Skip always goes on.

Files changed and why: `runtime/following.py` (new): the wording. `runtime/blender_adapter.py` (`_follow`, `_follow_part`, `_follow_tick`): on the learner's turn the step's earlier actions are read again, not only the one asked for. A lost selection, another mode or another part is asked for again before the tool. When the shape was changed from a wrong selection, or another part was changed, the card says what happened and asks for Ctrl+Z until it is back; the step gets no check mark before that. `tests/gui_playthrough.py`: `EXCAM_TEST_LOST=1` plays a learner who goes wrong on purpose.

Behavior changes approved by user: as in the request; the wording and the four cases are the developer's proposal, to be confirmed.

Regression tests run / outcomes: as above (new: `tests/test_following.py`).

Desktop checks performed / remaining: in Blender 5.3 under xvfb on the Radial: another part clicked, another part moved, Edit Mode left on, a face not selected, and the tool used without it, at a whole-part step (16), a face step (12) and a Boolean step (28). Each was named and the message went away once put right. The state was put back by script, not with a real Ctrl+Z.

Known limitations or unintended effects: in Edit Mode the selection is followed for Extrude, Inset and Bevel only. A mistake made while the teacher is still showing is named when the learner's turn begins. A right selection with a wrong distance keeps the earlier behavior (the step waits).

## Change report: One case taken to the end with a real mouse (2026-12-25)

Request (user): "usability 做的特别特别好，不是我们的目标吗" (is very, very good usability not our goal?), on the Radial engine.

Target feature IDs: F12 (hand, caption, light), F14 (view), F17 (checks and recovery, read-only), F18 (going on where the learner was), F13 (card picture).

Protected neighboring features: learner autonomy: nothing is selected, undone, switched or saved for the learner. Lessons of one part keep their framing and checks.

Files changed and why:
- `runtime/teacher.py`, `runtime/scene_units.py`: Ctrl+Z gives every scene a new Python object, which stopped the player; the scene is now known by its number. After an undo past the start, millimetres come back.
- `runtime/blender_adapter.py`: a face picked on a turned part was never recognised, because the check left out the part's angle and place; the three checks now share `_as_teacher`. The hand points at Blender's real arrow and ring, and the caption stays off them. A wrong arrow, ring or size handle is named, and so are missing parts. A tutorial opened again goes on only when its parts are in the scene; otherwise a "Welcome back" card offers the start. At the start of a section with unsaved work: "Good moment to save: press Ctrl+S."
- `runtime/camera.py`: see F14 above. `runtime/turning.py`: the ring is held half way between the other rings.
- `runtime/following.py`: the new wordings. `runtime/outline.py`, `runtime/plain_steps.py`: plain part names ("Second cylinder head") in the panel and in titles.
- `visuals/step_picture.py`: for a cut the part to pick is purple; a very small part is drawn alone.
- `tests/gui_playthrough.py`: can start and stop at any step.

Behavior changes approved by user: the goal, not each item; the wordings, the save reminder and the "Welcome back" card are the developer's proposal, to be confirmed.

Regression tests run / outcomes: `pytest tests` 135 passed; `pytest puree_ui` 306 passed, 9 skipped.

Desktop checks performed / remaining: in Blender 5.3 under xvfb with real mouse and key events: move by three arrows, scale by handles and by S with an axis key, rotate by the ring; wrong part, wrong arrow and wrong ring, each put right with a real Ctrl+Z. Opened again with and without the parts. V8 and H-Quad panels open without errors. All 672 steps are being played in sections by a script that calls Blender's tools (some with the build before the last fixes); that script skips a click on given faces when it cannot make it, so it does not prove those clicks. Not checked: Mac, real voice, a real person.

Known limitations or unintended effects: turning is accepted within about 10 degrees.

## Change report: Face steps done with a real mouse (2026-12-26)

Request (user): the same goal, Radial engine only.

Target feature IDs: F12 (hand, caption), F14 (view), F17 (checks and recovery, read-only), F13 (card texts).

Protected neighboring features: learner autonomy, as above. Lessons of one part keep their checks and hints.

Files changed and why:
- `modules/target_selection/logic.py`: a Bevel around one face picked in Face select asks for "the flashing face", not "the 4 flashing edges". Scaling a face that was kept selected now notices a lost selection.
- `runtime/blender_adapter.py`: the hand takes Blender's own handle for Extrude (yellow plus), Inset (yellow circle), Bevel (yellow dot) and Scale on a face (coloured box). One pull is judged as a pull: within about a fifth, or a few pixels on the learner's screen, counts; twice as far no longer does. Judged only once the mouse is let go. "Choose Object Mode" is said at the mode menu.
- `runtime/camera.py`, `runtime/teacher.py`: before a pull the view leans when the handle points at the eye, comes nearer for a very small pull, and goes back when an inset is wider than its circle. View only, once per step, never within 1.5 s of learner input.
- `runtime/following.py`: "A little further", "That went too far", "That edge is too thin".
- `runtime/plain_steps.py`: a kept selection of one face is "the marked face".

Behavior changes approved by user: the goal, and "about there counts" (2026-12-24); the limits above are the developer's proposal.

Regression tests run / outcomes: `pytest tests` 138 passed; `pytest puree_ui` 310 passed, 9 skipped. New: no function may be defined twice in a module.

Desktop checks performed / remaining: in Blender 5.3 under xvfb with real mouse events, starting at the step with the earlier parts in place: all 33 Edit Mode steps of the lesson passed, each at least once (some before the last wording changes). A pull too short and one too far were each named and put right. Redraw time is unchanged. Not checked: Mac, real voice, a real person.

Known limitations or unintended effects: a very small Bevel is accepted from about a third to two and a half times its width.

## Change report: Adding parts, modifiers and Apply Scale with a real mouse (2026-12-26)

Request (user): the same goal, Radial engine only.

Target feature IDs: F12 (hand, caption, light), F14 (view), F17 (checks and recovery, read-only), F13 (card texts).

Protected neighboring features: learner autonomy, as above. Nothing in the scene or the view's settings is written for this.

Files changed and why:
- `runtime/new_shape.py` (new), `runtime/blender_adapter.py`, `modules/modeling_action/actions.py`: a part added from Blender's menu never passed (86 steps). In a lesson in mm it is 2000 mm wide, and it has 32 sides where the recording has 16, 64 or 6. The check now reads the shape: another shape is named ("You added “Cube”. Press Ctrl+Z, then choose Cylinder"), and the hand goes to the one box to change in Blender's small panel ("Radius ▸ 1 mm"). Any cylinder of 12 sides or more is round enough; a hexagon needs six. Pulls and insets on a round face are measured with any number of sides.
- `runtime/blender_adapter.py`, `runtime/following.py`: "Add a modifier" was ticked at once when an earlier modifier of the same kind was there (67 of 118 steps); only a new one counts, and a wrong one is named. Apply Scale always ticked itself (86 steps); the part's real scale is read. The card adds one line saying what to choose ("Generate ▸ Array (Legacy)", "In the list it is called Part.003").
- `modules/modeling_action/actions.py`: the plain "Array" in Blender 5 is another tool; the lesson names "Array (Legacy)".
- `runtime/properties_guide.py`: one box at a time in the modifier panel, with measured heights; the hand opens folded modifiers and says when to scroll.
- `runtime/camera.py`: before a pull of a few pixels the view comes near to the face itself.
- The step card moves beside Blender's small panel when that is open.

Behavior changes approved by user: the goal, and "about there counts" (2026-12-24); the 12 sides and the wordings are the developer's proposal.

Regression tests run / outcomes: `pytest tests` 149 passed; `pytest puree_ui` 311 passed, 9 skipped (new: `tests/test_new_shape.py`).

Desktop checks performed / remaining: in Blender 5.3 under xvfb with real mouse and key events, starting at the step with the earlier parts in place. Adding: cylinders of 16, 64 and 6 sides, a cube, a cone, and a cube by mistake. Modifiers: 16 steps, also with all modifiers folded, a wrong modifier and a wrong object. Apply Scale: 2 steps. With a cylinder of 32 sides: the face steps of the back screw, the cover, the valve crank and the flywheel, each played in a row. The other steps of these kinds were not each played. A script that calls Blender's tools played steps 0 to 33 in one go. Not checked: Mac, real voice, a real person.

Known limitations or unintended effects: every new part asks for two or three numbers, because Blender's own default is 2 m. Shapes other than cube, cylinder and cone keep the earlier check, by number of points.

## Change report: A new part has the right size at once (2026-12-26)

Request (user): "要，让零件一加出来大小就对" (yes, make a part the right size as soon as it is added), after being asked whether the player may change one more display setting while a tutorial is open.

Target feature IDs: F17, extending the approved mm exception (2026-12-17): the grid scale of the tutorial's own 3D view.

Protected neighboring features: geometry, selection, mode, tool, Undo and every other view setting. Lessons without `source_scale.mm_per_unit` write nothing.

Files changed and why: `runtime/scene_units.py` (`plan_grid`), `runtime/blender_adapter.py` (`_sync_grid`): Blender makes a new shape 2 m large divided by the unit scale, times the grid scale. The grid scale is set to the unit scale with the mm units and put back when the lesson closes or the add-on is turned off; a value the learner changed meanwhile is kept. `AGENTS.md`: the exception.

Behavior changes approved by user: as in the request (2026-12-26).

Regression tests run / outcomes: `pytest tests` 150 passed; `pytest puree_ui` 311 passed, 9 skipped.

Desktop checks performed / remaining: in Blender 5.3 under xvfb. Real mouse: cylinders of 16 and 64 sides and a cube pass as soon as they are added; a hexagon asks only for its 6 sides, the first cone for its two radii. Grid scale .5 before, .001 during, .5 after closing; .25 set by the learner during the lesson stays. Not checked: Mac.

Known limitations or unintended effects: replaces "every new part asks for two or three numbers" in the report above. Saving the file during a lesson stores the grid scale, like the mm units. Blender remembers the last numbers typed in its panel, so the cylinder after a hexagon asks for its sides again.

## Change report: Playing the lesson on and on with a real mouse (2026-12-26)

Requested change: "把 usability 做到极致，就做这一个案例": play the Radial engine step after step with a real mouse and fix where a novice gets stuck.

Feature IDs changed: F12, F17 (what is asked, shown and said in the learner's turn). View and drawing only; nothing of the learner's scene is written.

Files changed: `runtime/following.py`, `runtime/camera.py`, `runtime/blender_adapter.py`; tests in `tests/test_following.py`, `puree_ui/test_teacher_presentation.py`.

What the learner sees:
- A part turned, moved or sized too far, or not far enough: the card says "It turned too far. Turn the green ring back a little …", without Ctrl+Z, and the hand shows what is left from where the part is now.
- A ring is not seen from its edge, and a sizing handle does not point at the eye: the view turns aside first.
- A move of a few pixels is seen from nearer; a move that ends outside the picture is seen from farther.
- A part to click: the hand is on a spot that no other part covers. When all of it is covered, the card gives its name in the list at the top right.
- A modifier whose adding step was skipped is asked for before its settings.
- A size change too small to see is shown as a pull that can be seen.
- The hand's caption stays below Blender's bars.
- Moved in X, then Y, then Z: a direction that is right stays ticked while the next one is not right yet.
- A part put near its place by eye: the face to click and the outline to pull to follow the learner's own part; the dashed rest of the model stays where it is.
- Before one face of a small part is clicked, the view comes nearer (a part at least 3.5 % of the view distance, 1.7 % before).

Protected features checked: learner autonomy (F-invariant) unchanged; the checks only read the scene.

Regression tests run / outcomes: `pytest tests` 152 passed; `pytest puree_ui` 314 passed, 9 skipped.

Desktop checks performed / remaining: in Blender 5.3 under xvfb with real mouse events, each section starting from parts built by the script. Every step that had stopped the run (23, 100, 107, 117, 199, 203, 205, 208, 344, 360, 379, 512, 524, 532, 547) passes after the change. The run through all 672 steps ended on 2026-12-26 (see the report below). Not checked: Mac, a person.

Known limitations or unintended effects: a hidden part has to be found in the list by the learner: the list gets a yellow frame, not a hand on the name. Checked at step 360 with the wrong part selected; the script then chose the part itself, without scrolling the list.

## Change report: One place to look, then hands off (2026-12-26)

Request (user): when the learner is told what to do there must be one clear focus, not two bright places; when they model by themselves, agency goes back to them, "可能就不要设置 focus".

Feature IDs changed: F13 (anchored visual guidance), F12 (hand), F17 (more autonomy). Replaces the rule of 2026-12-08 that the yellow frame and the arrow stay while the learner operates.

Behavior:
- Something new is asked: one bright place with the hand; all else in the 3D view is darker. A hidden part: only the list at the top right is framed. The light does not spill onto the EXCAMPLE panel.
- The learner clicks or presses a key: hand, frame, arrow and darkening go; the coloured goal shape and the step card stay, and the EXCAMPLE panel is slightly darker.
- A pull or turn that is only too short is no mistake: the card says "A little further" at once, the hand and the light wait for the pause.
- They come back for the next thing asked, after a mistake, or after 6 seconds without a click or key (6 seconds: user decision 2026-12-26; never in the middle of a drag).

Files changed: `runtime/following.py` (`working`), `runtime/blender_adapter.py` (`_hands_off`, `_asked`, `_draw_spotlight`); tests in `tests/test_following.py`, `puree_ui/test_adaptive_turns.py`, `puree_ui/test_teacher_presentation.py`.

Regression tests run / outcomes: `pytest tests` 154 passed; `pytest puree_ui` 314 passed, 9 skipped.

Desktop checks performed / remaining: real mouse under xvfb, steps 116–119, 199 and 360 pass with it; at step 199 a short pull followed by a pause was timed; pictures taken before and during a drag. Not checked: whether 6 seconds feels right to a person; Mac; the areas outside the 3D view are not darkened.

## Change report: End of the first run through all 672 steps (2026-12-26)

Request (user): the Radial engine lesson usable to the end; "拉到差不多就算对了".

Feature IDs changed: F12, F14 (behavior repaired, no new requirement). Version 1.19.4.

Found by the run and repaired:
- Step 600: a disc turned by eye a few degrees off; the right face was clicked and not accepted. The face clicked now counts as the lesson's face it lies nearest to (`target_selection/logic.py`, `snap`). The old version stops with a turn of 5.5 % too far, the new one goes on.
- Step 136: a part moved in three directions; the view was always chosen for the first one, so the arrow of the third left the picture. The view follows the direction asked for now, and comes back when the arrow or the goal is hidden (`_asked_keys`, `_move_hidden`).
- A view change cut short by a click is finished when the learner pauses, unless they turned the view themselves (found by reading the code; not seen to matter in a run).

Regression tests run / outcomes: `pytest tests` 155 passed; `pytest puree_ui` 315 passed, 9 skipped.

Desktop checks performed / remaining: real mouse under xvfb. Every step was played at least once, in pieces and by several versions, not in one go by this version. Steps 154 and 630 (a pull of about 10 pixels) stopped only because the script always pulled the same few pixels; it now pulls farther each time, and they pass. Step 144 stopped once and passed when replayed; the cause is not known. A second run with 1.19.4 is to follow. Not checked: a person, a Mac, a real voice.

## Change report: The whole model at the end (2026-12-26)

Request (user): after the last step the picture stayed on one small part. Asked whether the view should step back and go once round the finished engine: "同意".

Feature IDs changed: F14 (view), F13 (one card). Version 1.20.0. No new control.

Behavior: in a lesson made of parts, when playback reaches the end the teacher's marks go, the view steps back to the whole model and goes round it once in 14 seconds. A click, a key or turning the view stops it for good; Reset view returns to the whole model. One card: "You built it: <title>", how to turn the view, and Ctrl+S when the file is not saved. With parts missing from the learner's scene the card says "The whole model: <title>" and the missing parts are shown as dashed lines. On a Mac the title and the first sentence are spoken. Only the view moves; seeking to the end does not start it.

Files changed: `runtime/blender_adapter.py` (`_start_ending`, `_ending`, `_ending_tick`, `_draw_ending`, `_rest_panel`), `runtime/teacher.py` (`go_round`, `step_round`), `runtime/camera.py` (`round_angle`), `runtime/following.py` (`finished`).

Regression tests run / outcomes: `pytest tests` 156 passed; `pytest puree_ui` 315 passed, 9 skipped.

Desktop checks performed / remaining: real mouse under xvfb on the Radial engine: one full round, a round stopped by dragging the view, and one with every second part removed. Not checked: the voice, a Mac, other lessons.

## Change report: Second run through all 672 steps (2026-12-26)

Request (user): "把 usability 做到极致，就做这一个案例" (the Radial engine).

Feature IDs changed: F14 (view), F12 (gestures), F16 (turn check). Version 1.20.1. No new control.

Method: real mouse under xvfb. Steps 0-335 with 1.19.4, the rest with 1.20.0. 665 steps passed; 376, 532, 600, 663 stopped or were cut off, 578 and 580 were passed over, 671 was played apart.

Found and repaired:
- 376, 532: seen from near its end, an arrow is short and the pull only a few pixels long; the script stopped there. Replayed from other sides, the arrow also lay beside Blender's small square of the same colour: the mouse took the square and the part went two other ways. For a move or a resize the view now leans until the axis is at least 52 degrees from the eye, on the learner's side (`camera.handle_eye`).
- Turning (seen at 598, 378, 73 from other sides): a ring seen flat lies on Blender's white circle, and that one was taken. The view keeps the ring between 39 and 53 degrees (`turning_eye`), and the hand takes it at its clearest place (`turning.ring_spot`).
- 663: the resize was accepted by eye, then a second, stricter check held the learner with an old list. Each direction accepted now ends the step (`_check_turn`).
- 578, 580: two holes side by side; the first one counted as the second, so the second was never cut. Only the part nearest to the lesson's place counts (`_there`).
- 600: a click on the right face did not count once in the long run. It passed in five replays from four sides; cause found in the third run, see below.

Desktop checks: 12 turns from 12 directions, 9 moves or resizes from other sides, 574-580 and 520-527 in a row, 663-664: all passed. The third run is reported below. Not checked: a Mac, a real person.

## Change report: Third run, not finished (2026-12-26)

Request (user): "把 usability 做到极致，就做这一个案例" (the Radial engine).

Feature IDs changed: F14 (view), F16 (turn check, following). Version 1.20.2. No new control.

Method: real mouse under xvfb, 1.20.1, three runs side by side. Stopped by the time limit of two hours: 419 steps passed, seven stopped (107, 116, 254, 376, 385, 587, 600), the rest was not played.

Found and repaired:
- 254, 376, 587: the leaned view of 1.20.1 could put two arrows in one line on the screen; the mouse took the other one. The view now goes to the nearest side from which all three arrows can be taken, and stays there for the next directions (`camera.handle_eye`). It also counts that the part lies beside the middle and that the picture makes room for the panel (`camera.aside`, `teacher.looking_at_part`).
- 385, 600: a cylinder turned by eye, a few degrees off, with 32 sides where the author's has 64: the click on the right end did not count. Now the face counts that is the nearest of theirs to the marked one (`target_selection.snap`). This is the cause of the open question at 600.
- 116: the same few degrees took a tick away: Y was done, Z a little too short, and Y was asked again. One direction is now also judged by the part's own shape (`_tilted_there`).
- A part not made small enough was told "It is too big now ... back". It says "It is too big. Drag the green box a little toward the middle".
- 107: the test's own mouse was too fast; not a fault of the player.

Automated tests: `tests` 156 passed; `puree_ui` 319 passed, 9 skipped.

Desktop checks with 1.20.2: 254, 376, 587, 116, 107, 598 from the bad sides, 378-386 and 594-601 in a row with parts turned by hand: all passed. The full run with this version is reported below. Not checked: a Mac, a real person.

## Change report: Fourth run (2026-12-26)

Request (user): "把 usability 做到极致，就做这一个案例" (the Radial engine).

Feature IDs changed: F14 (view). Version 1.20.3. No new control.

Method: real mouse under xvfb, 1.20.2, four runs side by side. 638 steps logged as passed, eight stopped (11, 113, 154, 323, 356, 379, 537, 542); the time limit cut off the last steps of three runs (163-167, 325-335, 664-671).

Found and repaired:
- 113, 323, 356, 537, 542: from the corner of the model, the green arrow ends beside Blender's small square of the same colour; the mouse took the square and the part went two other ways. `camera.handle_eye` now measures how far the end of the arrow is from that square on the screen.
- 11: the part lay behind Blender's own small panel at the bottom left, left open after its numbers were typed. The view now comes to the part (`_move_hidden`).
- 379: after the first direction the view turned round the middle of the whole step, and the part was out of the picture. It now turns round the part (`_request_tool_view`).
- 154: put down to the test's own mouse, which pulled further each time it tried again. The fifth run showed a fault of the player too, see below.

Automated tests: `tests` 156 passed; `puree_ui` 320 passed, 9 skipped.

Desktop checks with 1.20.3: all eight replayed and passed (the five green ones, and 379, from the bad sides), 342-345 and 505-508 from the corner too. The full run with this version is reported below. Not checked: a Mac, a real person.

## Change report: Fifth run, first half (2026-12-26)

Request (user): "继续跑第二批，把剩下的步骤都测完" (the Radial engine).

Feature IDs changed: F14 (view). Version 1.20.4. No new control.

Method: real mouse under xvfb, 1.20.3. Steps 0-83, 168-251, 336-419, 504-587: all passed except 402. Steps 9 and 21 have no line of their own in the log. The other half is running.

Found and repaired:
- 402: the part to scale lay behind Blender's own small panel at the bottom left. In 1.20.3 the view came to a hidden part only when it was to be moved; now also when it is to be scaled or turned (`_part_hidden`).

Automated tests: `tests` 156 passed; `puree_ui` 320 passed, 9 skipped.

Desktop checks: 402 replayed with 1.20.4 and passed, see below. Not checked: a Mac, a real person.

## Change report: Fifth run, second half (2026-12-26)

Request (user): "继续跑第二批，把剩下的步骤都测完" (the Radial engine).

Feature IDs changed: F16 (turn check). Version 1.20.5. No new control.

Method: real mouse under xvfb, 1.20.3. Steps 84-167, 252-335, 420-503, 588-671: all passed except 154, with the ending. With the first half, every one of the 672 steps has been played; two stopped (154, 402).

Found and repaired:
- 154: the coloured shape follows a part that was put near its place by eye, by the middle of its box. In a thin part a pull moves that middle too, so the shape ran ahead of the face by half of the pull and "A little further" came again and again. The place is now measured once a step, before the pull (`_part_shift`).

Automated tests: `tests` 156 passed; `puree_ui` 321 passed, 9 skipped.

Desktop checks: with 1.20.4, scaling, turning and moving with Blender's small panel open (402, 404, 505, 507, 11, 344) passed. With 1.20.5, all 17 extrusions passed with a first pull that is too short, and 146-154 in a row with the part placed by hand. The other 16 steps that edit faces (inset, bevel, resize) passed too. The other steps were not played again with 1.20.4 or 1.20.5. Not checked: a Mac, a real person.

## Change report: Slim panel and step card (2026-12-26)

Request (user): the panel takes too much room; "或者能够纤细一点？"; approved from a picture ("对，我也感觉好像和右边那个看起来好一些").

Feature IDs changed: F02, F18. Version 1.21.0. Lessons made of parts only.

- While the learner works, the panel is slim (about 5 % of the 3D view, before 20 %): chapter, the parts before and after by name, this part with its tools, the timeline. When a section opens it is whole; its first request folds it. "+" keeps it whole, "–" folds it again (in these lessons "–" no longer leaves the title bar alone). Emphasis dots are on the whole panel only.
- The step card has the picture, one sentence, Skip, Watch again and "+" (exact sizes and shortcuts). The title, already at the hand, shows only when it says something else (what to put right).

Automated tests: `tests` 156 passed; `puree_ui` 323 passed, 9 skipped.

Desktop checks (real mouse, Radial engine): steps 12, 19-20, 60-63, 113-114, 117-120, 145-146, 401-402, 662 passed. The other steps were not played with 1.21.0. Not checked: a Mac, a small screen, a real person.

Known limitation found: every part is added at the world origin. Seen from the opening view the part being made is at least 90 % hidden by other parts in 429 of 672 steps; 86 parts need 207 drags along single axes. No change made; a decision is pending.

## Change report: A part drawn on its face, pilot (2026-12-26)

Request (user): parts should be made where they belong, as a designer does, not at the origin and then moved; "好" to a trial with one fastener of the Radial engine.

Feature IDs changed: F10, F12, F16 (a new kind of step), F02 (panel position). Version 1.22.0.

- New step `object.primitive_draw`: with Blender's own Add Cylinder tool the learner drags the base on the face, moves up for the height and clicks. It replaces add, scale, apply, turn and move. A shape with few sides then gets its Vertices in Blender's small panel. Close is right (a quarter of the size); otherwise the card says what is off, and to press Ctrl+Z and draw again. The player reads only; it never picks the tool or adds the part.
- The panel stays below Blender's tool settings bar, which is long for this tool.
- No published lesson has this step yet. The converter does not make it: a trial lesson was made by hand for the three head nuts (672 steps become 661). The screw first meant for the trial has no face to sit on yet when it is made; at that point of the lesson 50 of the 86 parts have one.

Automated tests: `tests` 158 passed; `puree_ui` 325 passed, 9 skipped.

Desktop checks (real mouse): in the usual lesson, steps 145-147 and 322-324 passed as before. In the trial lesson, the three nuts, two of them on a slanted face, landed within 0.15 mm; a nut drawn too small and one too flat were noticed, undone and drawn again. Not checked: a Mac, a real person.

Known limitation: Blender keeps the Add Cylinder tool after the step. In a later step that asks for a click on a part in the view, that click could draw a cylinder; to be solved before more parts change.

## Change report: Parts made near their place (2026-12-26)

Request (user): build the way a designer does: on the face where a part sits; if that is not possible, away from the model in empty space, then moved in. Change the converter code first, not only the prompt. Then: test on the model with the fewest steps, again and again.

Feature IDs changed: F10, F12, F14, F16. Version 1.23.0.

- `tools/f3d_replay/place_parts.py` (new, plain code, no AI): the opening of each cube or cylinder part becomes one drawn shape, on its face, on a face in front of it (then pushed straight in), or on the floor beside the model (then moved in). It avoids faces that are hidden, seen through a gap only, or look down, and places where the shape would stick through another part. The compiled result is compared with the recording; a part that differs keeps its recorded steps.
- Boxes can be drawn, not only cylinders. The view turns to a side from which the face, or the floor beside the model, is free.
- What was drawn by eye is the base for what follows: the coloured shape sits on the learner's own face, and a shape drawn on a face that was turned a little off is judged by that face. A long thin part may be a little thicker or thinner than a quarter.
- After drawing, the player asks for the Select tool before a part has to be clicked or copied (the limitation of 1.22.0). It never changes the tool itself.
- Found and repaired on the way: a copied part was not accepted because the first tick went away; the copy step named the new part instead of the one to copy; for edges on two sides the view showed only one; the hand did not point at the yellow handle of Bevel on edges.
- Correction of the 1.22.0 report: "50 of the 86 parts have a face" was an overestimate. In the Radial engine 12 parts are drawn right where they sit, 52 on a face and pushed in, 20 beside the model.

Steps (recorded -> new) and moves along one axis: small V4 102 -> 66, 35 -> 23; Radial 672 -> 448, 207 -> 110; H-Quad 735 -> 495, 264 -> 135. The final shapes equal the recordings; in the partial V8 two parts keep their recorded steps.

Automated tests: `tests` 173 passed; `puree_ui` 326 passed, 9 skipped.

Desktop checks (real mouse, small V4, 66 steps, played in four stretches at the same time, each starting from the lesson's own parts): all 66 steps and the ending passed, most of them in two runs with different stretches. No shape had to be drawn twice. The turn size was held at one step in the second run (see below). Not checked: one learner's model from the first step to the last, the Radial and H-Quad lessons with this version, the voice, a Mac, a small screen, a real person.

Known limitations: when a learner does well, turns grow (F17, unchanged here; removed in 1.24.0, see the next report): the player then shows an older card, and for a copy it says "Duplicate · in the toolbar", which is wrong. A decision is pending. The website's wording step and the STEP prompt do not know the three ways yet.

## Change report: Always one step, one card (2026-12-26)

Request (user): "要，一直保持一步一卡" (keep one step, one card, always), after turns that grew showed an older card with wrong words.

Feature IDs changed: F17 (turn size). Version 1.24.0. This replaces the adaptive turn size of 2026-12-06 and the "new kind of action" rule of 2026-12-19, which only mattered once turns had grown.

- However well the learner does, the teacher shows one action and waits for it. The rules that made turns larger or smaller are removed.
- Seeing a step again, or having a hard time with it, brings the closed guides back, as before.
- Consequence: the short spoken version (`speech_short`, F15) was used only in the largest turns, so it is not heard any more. The generation prompt still writes it; whether to drop it is a separate decision.

Automated tests: `tests` 173 passed; `puree_ui` 320 passed, 9 skipped (the tests of growing turns were replaced by a test that they never grow).

Desktop checks (real mouse, small V4, turn size not held by the test): steps 15-31 and 34-49 passed in a row, each with the step card; before, the card changed at step 30. The other steps were not played again with 1.24.0. Not checked: the voice, a Mac, a real person.

## Change report: The Studio shows the steps the learner gets (2026-12-26)

Request (user): what is uploaded to the site should be turned into the tutorial there; the Studio still showed the recording (80 recorded steps and 11 modifiers for the small V4), and only the export was rewritten.

Service (`tools/f3d_replay`), no player change and no new player version: `/lesson` takes `"draft": true` and answers with the final steps, marked `placed`. The Studio asks for it as soon as the parts are grouped, shows and edits those steps, and sends them back at export; a placed lesson keeps its steps and their order, also when chapter borders were moved. No AI is used for it. How many steps come out depends on the model and on its chapters. Studio side: `assets/placed.js` on `history-based-studio`.

Tests: `tests` 174 passed. Checked in a browser with the small V4: the exported lesson has the same 66 steps as the one played in Blender with a real mouse.

## Change report: The AI chooses how a part is made, the program checks (2026-12-26)

Request (user): after a trial on the small V4, "好" to: the AI proposes, the program checks, and the rule decides when the proposal cannot be done.

Service (`tools/f3d_replay`), no player change and no new player version: `/lesson` takes `"ways"`, for each part the number of a measured place or `"beside"`. A place is refused when its face is not there, the shape would stick through a part that stands already, or it is seen from too few sides; then the rule of `place_parts.py` decides. The AI may ask for a longer push than the rule makes (0.7 of the model's size, not 0.45). Studio side (`history-based-studio`): `assets/ways.js` offers only places that are free when the part's turn comes, `/api/ways` asks once per model, the answer is kept in the browser. Without an answer the lesson is made by rule, as before. The order of the parts still comes from the grouping.

Tried with the real AI, four runs per model: small V4 66 -> 65 steps in all four (the crankshaft is drawn on the front bushing and slid in); Radial 448, 448, 447, 448. One lesson of each was compiled in Blender: the final shapes equal the recordings.

Tests: `tests` 175 passed. In a browser with the small V4 the export equals the lesson made directly. The lesson made on the live site with the real AI (small V4, 65 steps) was then played with a scripted real mouse in eight stretches, each starting from the lesson's own parts: all 65 steps and the ending passed; one drag went too far, the player said so and it was corrected. Not checked: one learner's model from the first step to the last, the Radial lesson with this change, the voice, a Mac, a real person.

## Change report: The learner cannot operate while the teacher shows; simpler screens (2026-12-28)

Request (user): "教师演示的时候，学生操作不了" (really locked, not a written reminder); the first screen only loads lessons, without examples; no choosing of a chapter first, only the timeline with its numbered parts and the step above it.

Feature IDs changed: F17, F03, F05, F07, F02 (panel). Version 1.25.0.

- Lock: while the lesson plays and it is not the learner's turn, clicks and keys in this Blender window are kept back: 3D view, toolbar, menus, Properties, Outliner. The pointer becomes Blender's "not here" sign; no text. Turning, moving and zooming the view (middle button, wheel, trackpad) and the player's panel and cards work. Pause, the learner's turn and the end give everything back at once. Only events are kept back: nothing of the learner's is read or written. It replaces "doing it during the teacher's part counts".
- First screen: "Open a lesson…" and the lessons opened before, each with a picture of the whole finished model. Building a lesson from a design file has no button any more.
- Player: the chapter page and "All chapters" are removed. The timeline stays under the pointer while it is dragged; letting go starts the step it stands at and goes on if the lesson was playing.
- Repaired: a panel picture made for the first time could make the panel vanish until the next redraw.

Repaired afterwards (F07), found on the radial engine (86 parts), "Move the flywheel in" with another part selected: the hand pointed so close to the cover that a click took the cover, and the cover, exactly as high as the flywheel has to go, ticked the move. The hand now points where no nearer part is within 8 px, and another part never ticks a move. Checked with a real mouse on that step and on the small V4, step 16.

Tests: `tests` 178 passed; `puree_ui` 324 passed, 9 skipped.

Desktop checks (real mouse and keys under xvfb, small V4): at step 19, during the demonstration, clicks and keys in the view and clicks on the toolbar, a menu, a Properties tab and the Outliner changed nothing; the view could be turned; after Pause, X deleted. Dragging the timeline from the whole and the slim panel looked at in pictures. With the lock, steps 0-5, 14-21, 24-29 and 40-48 were done as asked. Not checked: a Mac (its file window, trackpad), other Blender windows of the same session (not locked), clicking the axis ball at the top right (kept back like other clicks), a real person.

## Change report: The Blender cards follow the Studio's card (2026-12-28)

Request (user): "Blender 里的卡片也同样改一下", after the Studio's card was changed: what is only to look at apart from what one operates, no exact sizes, the simplest words, nothing said twice, no signs that need explaining.

Feature IDs changed: F07, F11, F13, F18; F09 (words of the STEP prompt). Version 1.26.0. No new control, one removed.

- Step card: picture, sentence and a short grey reason (at most 16 words, no numbers) at the left; Skip and Watch again on their own ground at the right. The "+" with exact sizes and shortcuts is gone; the lesson file keeps them.
- Panel: no orange frame or dot on tools; tools are pictures without a frame, the current one purple. The dots on the timeline stay. A part worked on again is "Finish the …" or "Cut the …". Chapter titles are in sentence case.
- Words: one short sentence per tool, as in the Studio. A card's text does not repeat its heading, and the banner at the top goes while the hand says the same. New lessons no longer say "Group 1 of 4" or count operations; the player leaves "Group 1 of 4" out of older ones.

Automated tests: `tests` 180 passed; `puree_ui` 326 passed, 9 skipped.

Desktop checks (real mouse, Blender 5.3 under xvfb): small V4 step 0, Radial steps 2 (with the wrong part selected first) and 10. A first try found a missing import that no test had caught; a test now checks it. Not checked: the other steps with 1.26.0, the voice, a Mac, a real person.

Known limitations: words the AI wrote into lessons exported earlier stay as they are ("Draws box shapes. Use it to block out the base foot."); exporting again from the Studio gives the short ones.

## Change report: No emphasis on the view; the best view is chosen by itself (2026-12-28)

Request (user): emphasis is only for the tool and the mode; "正常来说，就是应该要选择直接默认选择最好的 view，为什么还要再加强呢？没必要。"

Feature IDs changed: F13 (clips), F14 (camera). Version 1.27.0.

- The Studio has no View button, and the player shows no View clip. A view saved in an older draft or lesson is left out silently.
- Before the learner's turn the player now also checks whether other parts stand in front of the work. If more than a third of it is hidden, the view turns to the nearest side from which it is seen clearly better: always from above, and one from which the face can be pulled or the part moved. Otherwise the view stays. Only the view moves, and never while the learner is turning it.

Automated tests: `tests` 184 passed; `puree_ui` 326 passed, 9 skipped; website 83 passed.

Measured on the lessons' own shapes: steps with more than a third of the work hidden, small V4 23 of 65 -> 11, Radial 222 of 445 -> 160, with 4 and 10 extra turns.

Desktop checks (real mouse, Blender 5.3 under xvfb): small V4 steps 22, 36, 37, 44; Radial steps 366, 372. A first version turned below the model at V4 step 37; that is no longer possible. Not checked: the other steps, a Mac, a real person.

Known limitations: work that lies inside other parts stays hidden from every side. Opening the small V4 directly at step 37 and dragging the bore did not tick in the test, with 1.26.0 as well; coming from step 36 it does.

## Change report: Hiding a part that is in the way, first trial (2026-12-28)

Request (user): "可以教如何隐藏一些文件？", then "好" to one step on the small V4 as a sample.

Feature IDs changed: F07, F13, F14 (only for steps that carry the mark). Version 1.28.0.

- A step of a lesson may say `hide: [part id]` and `show: [part id]`. The learner then clicks that part and presses H before the step's own work, and presses Alt H (Option H on a Mac) after it. The player hides nothing itself. No converter or Studio writes these marks yet, so lessons made so far play as before.
- While the part in the way is being hidden the teacher's own part waits; the hand points at the part to hide, away from the coloured goal. Doing the step without hiding counts too. Another part hidden by mistake: the player says so and asks for Ctrl+Z.
- For all lessons: a part the learner hid with H still counts as being in its place. Before, it was taken for a changed one.

Automated tests: `tests` 189 passed; `puree_ui` 326 passed, 9 skipped.

Desktop checks (real mouse and keys, Blender 5.3 under xvfb): small V4 "Push the crank pin in" with the end plate hidden, the copy after it, and the plate brought back; the same step with the wrong part hidden first. Without marks: small V4 step 35, Radial step 10. Not checked: a Mac, the voice, a real person.

Open: which steps get the mark. A simple rule (one part is pushed straight through another one and ends behind it) finds one step in the small V4; it is not in the converter.

## Change report: The Studio decides which part is hidden (2026-12-28)

Request (user): yes to adding it automatically, and the author must be able to control it in the authoring interface.

Feature IDs changed: none in the player; the Studio (`history-based-studio`, `assets/hiding.js`) now writes `hide` and `show` into the lesson it exports.

- First choice, by rule and without AI: a part that is pushed straight through exactly one other part and ends behind it. That part is hidden for the push and for copies made right after it. A part that is only moved past others hides nothing.
- On the step's card "Hide end plate" (H) and "Show end plate" (Alt H) stand among the Steps, since the learner does them (user, same day: not beside Emphasize). The author adds, changes or removes them in the card's ⋯ menu; the parts that stand at that moment are listed, the nearest first. The 3D view shows the hidden part as an outline.
- Offered for whole-part steps in Object Mode (draw, move, rotate, scale, copy). Not in Edit Mode, where H hides faces, and not for modifiers.

Checked: website tests 88 passed. In a browser, small V4: the rule picks "Push the crank pin in" and its copy, the end plate; H-Quad one step, Radial (99-step recording) none. Two lessons exported from the Studio, imported into Blender 5.3 under xvfb and played with a real mouse: the rule's one from "Draw the crank pin" on, and one where the author hides the end plate for "Draw the cylinder". Not checked: a Mac, the voice, a real person. Lessons exported earlier must be exported again.

## Change report: Hiding a part is taken out of the Studio (2026-12-28)

Request (user): "不对别加了", about Hide in the authoring interface.

The Studio no longer offers, chooses or exports hidden parts; it is as it was before the report above. Do not add it again without approval. The player still understands `hide` and `show` on a step (1.28.0), but nothing writes them, so no lesson exported now asks for it.

## Change report: Hidden work shows through by itself (2026-12-28)

Request (user): "挡住的零件你自动处理一下": parts in the way are the software's business, not the author's or the learner's.

Feature ID changed: F13 (drawing only). Version 1.29.0.

- During the learner's turn in Object Mode, where another part stands in front of the part they work on (or its fresh copy), their part shows through it in a pale colour. The visible side looks as before. The teacher's coloured part already showed through.
- F17 unchanged: the learner's part is only read; nothing is hidden, selected or changed. No button, setting or text was added.
- Studio (`history-based-studio`): the part being made shows through the parts in front of it in the 3D view.
- Studio card: a line leads from the tool, or from the name of the mode, to the added explanation about it.

Automated tests: `tests` 189 passed; `puree_ui` 326 passed, 9 skipped; website 83 passed. The new drawing itself has no automated test.

Desktop checks (real mouse, Blender 5.3 under xvfb), small V4: steps 31-32, 45, and 48-49 played through. Not checked: the other steps, a Mac, a real person.

Known limitation: in the test, step 49 opened directly, with parts placed by the test script, ends in an empty view after a drag that went too far; 1.28.0 does the same. Coming from step 48 it works.

## Change report: A callout can be added to a step (2026-12-28)

Request (user): the callout line is one more thing the author can add, next to explaining the tool and the mode (not lines on the card, which were a misunderstanding and are gone).

Feature IDs changed: F13, F14 (only for steps that carry a callout). Version 1.30.0.

- Studio: "+ Callout" on a step's card, a click on the model, and a sentence. It gets a dot on the timeline, its seconds and a × like the other explanations. Only the author adds callouts; the AI does not. One per step. Until words are written it says "This is the <part>.".
- Lesson file: `emphasis[action].callout = {say, sec, at: [x, y, z]}`, in the lesson's own coordinates. Older players leave it out.
- Player (`clips.callouts`, `_maybe_callout`, `_draw_callout`): once the learner has done the step (in Watch mode, once the teacher has shown it), the sentence stands beside the model with a line to the spot, and is spoken. It keeps clear of the panel and changes side with the spot. If the spot is out of the picture, the view goes back until it is in. Drawing and view only (F17).

Automated tests: `tests` 190 passed; `puree_ui` 326 passed, 9 skipped; website 84 passed.

Checked: in a browser on the live site, add, write, play, turn the view, take out, export; the exported lesson imported into Blender 5.3 under xvfb and played with a real mouse, steps 31-32 of the small V4, and with the spot moved to another part and out of the picture. Not checked: the voice, Watch mode, a callout on the very last step, a Mac, a real person.

## Change report: A callout is seen among the steps (2026-12-28)

Request (user): the callout should also show in the steps.

Feature IDs changed: F13 (only for steps that carry a callout). Version 1.31.0.

- Studio: a Callout tile stands after its step in the card's Steps row, and is the lit one while it plays; a click plays it. A closed part shows the same picture among its tools.
- Player: the same picture after its tool in the panel, lit while the callout plays, and a dot on the timeline of the large panel. A click goes to the step it belongs to.

Automated tests: `tests` 191 passed; `puree_ui` 326 passed, 9 skipped; website 85 passed.

Checked: in a browser (step plays, callout plays, tile clicked, taken out) and in Blender 5.3 under xvfb with a real mouse on step 31 of the small V4, in the slim panel. Not checked by eye: the large panel.

## Change report: One word says where the learner stands; the box to draw in is marked (2026-12-28)

Request (user): shapes that look right by eye are refused, because Blender draws a cylinder in the box around it: mark that. And say clearly right or wrong at every stage, "do not make me guess"; wrong: try again, right: go on.

Feature IDs changed: F12, F16 (cards and checks of a turn). Version 1.32.0.

- Every card starts with one coloured word (`following.verdict`): Watch, Your turn, Not right yet, Right. This replaces the earlier choice to show the phase by the cursor only.
- Right was never shown when a step was finished in one go: the player went straight on. Now the green card stays 1.3 s first.
- `object.primitive_draw`: the box is drawn in yellow with "1 Press here", "2 Let go here", "3 Click up here". Dragged across the visible circle, a cylinder comes out at 71 % of its size, under the 75 % that is accepted. The limits themselves did not change.
- A shape drawn too small from the right corner is now called too small, not "another place".

Automated tests: `tests` 194 passed; `puree_ui` 325 passed, 9 skipped.

Desktop checks (real mouse, Blender 5.3 under xvfb, small V4): steps 5, 25, 28, 31-33, 41 and 63, and most of 17, some with a mistake made on purpose (too small, too flat, wrong arrow). Not checked: the other steps with this version, the voice, a Mac, a real person.

## Change report: The mouse goes exactly to the points of the yellow box (2026-12-28)

Request (user): something like snapping, to draw accurately. The temporary points and snap settings were asked about and approved, as an exception to F17.

Feature IDs changed: F16 (drawing turns), F17 (one more approved exception, below). Version 1.33.0.

- `runtime/snapping.py`: for as long as the learner is asked to draw, three lone points stand at 1, 2 and 3 of the box, and Blender's own Snap is on, to points only. No key to press. Within about 10 pixels the mouse goes exactly to the point; further away the tool draws freely, as before. Checks and limits did not change.
- The points cannot be seen, selected or rendered, are left out of every list of the learner's parts, and are not saved in a file. Nothing changes while the draw tool runs. Afterwards the learner's own snap settings come back, also after Undo and Redo.
- Dot 1 stands at most 4 pixels inside the corner (it has to lie on the face), dots 2 and 3 on the corners themselves.

Automated tests: `tests` 198 passed; `puree_ui` 325 passed, 9 skipped.

Desktop checks (real mouse, Blender 5.3 under xvfb): all 15 drawing steps of the small V4, the mouse 4 to 9 pixels beside each point. 14 came out exactly as in the lesson, where without snapping they were 1 to 19 % off, small ones more. Undo, Redo, saving and the learner's own settings were checked too. Not checked: a Mac, a real person.

Known limitation: a point that is behind another part in the view cannot be snapped to. In the small V4 that is step 29 (End disk): 2.6 % off, still called right.

## Change report: Draw the outline, then pull it up; STEP upload in the Studio (2026-12-29)

Request (user): the Studio should read a STEP file and make a tutorial from it, the .blend only in between; where a part cannot be made of simple shapes, "teach: first draw the outline, then pull it up".

Feature IDs changed: F11, F12, F16 (camera, cards and turns of the new steps). Version 1.34.0.

- New steps: Merge at Center (the plane becomes the first point), extrude of a single point ("Draw the next side"), Fill. The learner drags the point itself to the next corner; the menu path of Merge and Fill is on the cursor.
- For the whole outline the view stands still and looks straight at it. The card shows the outline pale, the sides drawn so far dark, the new one purple.
- Studio: "Upload STEP or .blend". The same drawing steps, lines and words as in the player.
- Snapping (F16, F17) is unchanged: it helps with boxes and cylinders only, not with outline corners.
- The STEP generation prompt is not used by this upload and is unchanged, so `GenerationPromptTests` needed no change.

Automated tests: `tests` 204 passed; `puree_ui` 325 passed, 9 skipped; website 89 passed.

Desktop checks (Blender 5.3 under xvfb, simulated learner): a small part (8 steps) and a bracket with a round end (38 steps) played from start to end. Drawing three sides with a real mouse was checked in plain Blender, outside a lesson. Not checked: a real mouse inside an outline lesson, a Mac, a real person.

Known limitations: see `tools/csg_first/README.md`. Outlines with free curves, turned and bent pieces are refused. Some lessons get far too long (up to 343 steps).

## Change report: Draw half the outline, then turn it round (2026-12-29)

Request (user, on the proposal): "yes, first teach drawing half the outline and turning it round".

Feature IDs changed: F11, F12, F16 (camera, cards and turns of the new steps). Version 1.35.0. No new control.

- STEP upload: a round part with steps in it becomes a half outline and Blender's Screw modifier. No 3D cursor to place, and nothing to fill when the outline begins and ends on the axis.
- It is drawn where the part belongs. For a part lying down, Screw first turns it round Z; the next step sets the right axis, and its card says so.
- While drawing, the view looks straight at the outline. At Screw it goes back to the usual slanted view. The card and the coloured shape show the finished round part, not the one before its settings.
- Studio: the same words, and Blender's own icon for Screw.
- The STEP generation prompt is not used by this upload and is unchanged.

Automated tests: `tests` 207 passed; `puree_ui` 325 passed, 9 skipped; website 89 passed.

Desktop checks (Blender 5.3 under xvfb, simulated learner): a stepped rod lying down (13 steps) and a ring with steps (19 steps), from start to end. Not checked: a real mouse in these lessons, a Mac, a real person.

Known limitations: half outlines with a curved side are not made; bent pieces neither.

## Change report: Hard STEP parts go to an AI (2026-12-29)

Request (user): "yes, connect it to the website, let me upload the STEP directly".

Feature IDs changed: none in the player; the Studio's STEP upload only. No new control.

- A STEP body that our own search cannot take apart, or only with an outline of more than 24 sides, is rebuilt by CADMAGEDDON (arXiv 2611.22563) with a cheap AI (`tools/csg_first/ai_program.py`): plain body first, a tooth gap once and then copied round with Spin.
- Everything else goes the old way, free of cost. A recorded .blend is not touched by it.
- Limits: 0.30 dollars for a part, 3 dollars a day on one server, one such body in a file. Under 90 % overlap with the original the result is refused.
- The Studio says that the AI rebuilt the part and how much it is like the original, and asks the author to compare them.
- The free search comes first and gets a second, longer try; the AI is asked only if that is less than 99 % the same, and the closer of the two is used (user decision 2026-12-29). Bodies that do not work are left out and counted in the Studio.
- 1.35.1 (F11): when an edge faces away, the hand again shows which way to turn the view. It failed with an error for edges, only faces worked. Found on the spider robot's thigh.
- STEP and .blend upload: when a part comes out differently on the check, its edges are picked by where they lie instead of by number before the part is given up. The thigh had two cutters shown finished; the learner could not cut with them, because a shown part is not in their scene.
- The service holds no key: it asks through the website, which uses the key it has and answers only this service (a token signed by Google).
- The STEP generation prompt is not used by this upload and is unchanged.
- A drawn outline is pulled up and then gets Recalculate Outside (Shift+N), one step more. Which side F looks to is up to Blender and changes when a learner leaves Edit Mode on the way; an inside-out shape cuts nothing, without a word. Found when the learner's finished gear had no teeth although every step was ticked.
- The last piece of a closing arc is drawn by F, so Merge by Distance is not needed: it found nothing to merge with Blender's own distance and was never ticked.

Automated tests: `tests` 211 passed; website 89 passed.

Known limitations: tried on two parts (gear 97 %, 3 min, 0.09 dollars; sprocket 98 %, 6 min, 0.22 dollars). Free-form surfaces, sweeps and lofts cannot be taught. A turned body (Screw) comes out inside out, and Booleans do not cut it, if the learner leaves Edit Mode exactly between the first and the second stroke of its outline. The outcome differs from run to run. The price of the AI doubles on 2027-01-01, so the limit then allows half as many calls.

## Change report: STEP files with many parts (2026-12-29)

Request (user): no limit of 12 bodies; no AI for taking parts apart, only the free way as far as it gets; equal parts are worked out and taught once and then copied; parts that cannot be made get another colour, on the website and in the tutorial.

Feature IDs changed: F13 (colour of parts without steps). Version 1.37.0. One new button in the Studio, none in the player.

- STEP upload: replaces "Hard STEP parts go to an AI". All bodies are taken; a broken one (negative volume) is dropped. Equal bodies, also turned or mirrored ones, are one part and its copies (Shift+D, Scale by -1, Rotate).
- A part that cannot be taken apart closely enough is shown finished, in blue. Not orange: that is Blender's colour for selected things. In the player it is drawn only, as given parts always were, never put in the learner's scene.
- Chapters: one for each different part, with its copies; first the finished ones, one by one (user request 2026-12-30), then the taught ones.
- Names: the chapters stay one for each part, but the AI names them in plain words and says what each is for (user: names and purpose are the AI's job). Without the AI the names from the file are used. In the exported lesson the parts are called the same.
- On a part that is only shown the author can add "Your idea": how they would build it, as a teacher would (user request 2026-12-30: in the way of a Callout). It is a Callout: a spot, a sentence, a time. The player shows and says it once the part has appeared (`part:NAME` in the lesson's `emphasis`). Such a card has no tool or mode to explain.
- F17: Join is ticked only when the pieces are no longer separate. The joined part can be about as large as its biggest piece, and the step was skipped.
- In a file with several parts each part ends as one object (Apply, Join). A single part keeps its modifiers.
- Lesson check: pieces that were joined into a wrong part are looked at too, and a Boolean that leaves nothing counts as different instead of stopping the check. An applied Boolean may differ by 1 % of its corners: Blender does not always give the same count.
- A ring of equal teeth is not drawn side by side (user decision 2026-12-30): a cylinder is added, and one tooth that Spin with Use Duplicates copies all the way round it. From 12 teeth on, and only if the part stays as close to the file. The spider's servo went from 341 steps to 67.
- A lost connection does not lose the model (user request 2026-12-30): each upload has a job ID; the service goes on working and keeps the answer in memory for half an hour, and the page asks for the same job again until it has it (`assets/upload.js`, `start_job` in `server.py`). Only when the server does not know the job is the file sent again. The service therefore runs as one instance (with two, a page came back to the wrong one, seen live); a second model waits for the first. The page also keeps the computer awake while it waits, and no longer stops by itself after 25 minutes.
- Shorter parts (user decision 2026-12-30, 1.38.0): before the pieces of a part are joined, all their modifiers are applied at once (Object ▸ Convert ▸ Mesh on every piece, step `object.apply_all`), and Recalculate Outside is done once for the joined part. Only a drawn shape that cuts is still turned outward at once: inside out it cuts nothing, and which way F looks depends on where the shape stands and on leaving Edit Mode. Lessons with this step need player 1.38.0.
- Outlines pulled up (user request 2026-12-30: "is that not just a face pulled out?"): a part the search does not get is sliced between its flat levels, as a person would draw it (`tools/csg_first/layers.py`). Small rounded edges and raised letters are left out. Body, foot and battery are taught now.
- Understood as a person would (user decision 2026-12-30, instead of a limit on the number of shapes): after a part is taken apart, equal shapes at equal distances become one that is copied (Array, or Spin round a centre; `repeats.py`), and the AI gives the order and the names of the shapes (`understand.py`). The AI takes nothing apart. The result is compared with the original again and dropped if it is less like it. The top plate is taught now: one hole, a row of 23, 9 rows.
- A drawn shape that cuts also sticks out at its sides where it is flush with the piece it cuts; the thigh had a skin without thickness there.
- Lesson files are written without line breaks, and may be 20 MB large.
- The STEP generation prompt is not used by this upload and is unchanged.

Automated tests: `tests` 215 passed (and 4 in `tests/test_csg_first.py`, which needs cadquery); `puree_ui` 326 passed, 9 skipped; website 21 test files passed.

Known limitations: on the spider robot (28 bodies, 7 different) all seven are taught (27 of 27 usable bodies). Rounded edges and raised letters are left out.

## Change report: Modules (2026-12-31)

Request (user): every step belongs to a module, by one template, so that a tool is never added long before it is used, and so that it is clear what the program fills in and what the AI fills in.

Feature IDs changed: F04 (order and sections of a lesson made from a STEP file), F06 (rows of the card). Version 1.39.0. No new controls.

- The program cuts such a lesson into modules (`tools/f3d_replay/modules.py`): make, round, cut, repeat, join, copy. A module does one thing. What it needs comes before it, and its steps stay together: Add Modifier and choosing the cutting shape are no longer apart.
- Every step has a sentence; a step the AI has no words for gets the template's.
- The AI orders the parts and names the chapters as before. For a module it writes only its name and what it is for (`/api/wording`). A name that is too long, has a number or stands twice is dropped, and the template's stays. It does not change shapes, sizes or steps.
- On the website the modules are the sections; the author renames, splits and joins them, and the export keeps that. In the player the card has a row for each module.
- Only a chapter opens with the view of the whole model, not each module.
- Recorded .blend files are not changed.
- The STEP generation prompt is not used by this upload and is unchanged.

Automated tests: `tests` 224 passed, 1 skipped; `tests/test_csg_first.py` 12 passed; `puree_ui` 327 passed, 9 skipped; website tests passed. The spider robot made in the new order is the same as the original (`check`).

Desktop checks: the cuts of the chassis and the top plate played in Blender 5.3 on Linux with the scripted learner (steps 108 to 153 and 170 to 203); the card shows a row for each module. Not checked by a person.

## Change report: The Studio's voice (2026-12-31)

Request (user): the Studio plays without sound.

Feature IDs changed: none of the player's. Studio only.

- The Studio no longer uses the browser's own speech, which was silent on the user's computer without an error. Each sentence is an MP3 from our service (`GET /say`, `tools/f3d_replay/voice.py`): Piper with the LJ Speech voice (public domain). It costs nothing for each sentence.
- The Studio says what the card shows, also before the AI has written better words. Until now such steps were silent.
- The Blender player keeps the computer's own voice.

Automated tests: website tests passed. In Chromium the sound was measured at the audio output of the page while a lesson played; it was not heard by a person.

## Change report: One outline, one step (2026-12-31)

Request (user): drawing a line should be one smooth line, not many steps; the points to snap to also stand at its corners. The aim is that a learner understands and can do it, not a small number of steps.

Feature IDs changed: F04 (steps of a recorded lesson), F06 (its card), the turn of an outline (its actions, marks, view and hints) and the approved snap points (more than three). Version 1.40.0. No new controls.

- Recorded sides of an outline (a single point pulled out, again and again) are one step, `mesh.draw_outline`, with the Merge and Move that make its first point and the Fill that closes it (`recording_to_lesson.merge_outlines`, used by the Studio and by the lesson). An arc (Spin) in between stays a step of its own. Other work on points is unchanged.
- The learner makes one point, presses G and clicks on 1, then presses E and clicks on each next number, selects all (A) and fills (F). Ctrl+right-click is not taught: Blender does not snap there. A drag that starts exactly on the point is not taught either: it moves the point.
- Only the next four numbers show. The side that is drawn already is the learner's own line. A corner is right when it is near its place and joined to the one before. A side to another place is said at once: Press Ctrl+Z, then E and click on the number.
- While an outline is drawn it is seen straight from the front and large. This also works from straight above or below; until now the view stayed slanted there. No label of the player lies on it.
- For as long as the learner is asked for the first corner or the line, a hidden point that cannot be selected stands at each corner, and Snap is on (user approval 2026-12-31). Then they are gone and the learner's own snap settings are back, as before (`runtime/snapping.py`).
- An outline can lie inside a part or in front of older parts. While its corners are asked for, the learner's view is a parallel one that begins at the outline, as Blender's own front view with a section (`snapping.open_view`), and a clear pane just behind it keeps the mouse from the corners of older parts. Only the view changes; turning it, or the end of the action, brings the learner's own view back.
- How far beside a corner still counts depends on the distance to the next corner, for each corner by itself.
- The Studio draws the line on top, also when it lies inside another part.
- Outlines made from a STEP file have no corners a hand cannot tell apart: an arc or a corner that stands out by less than 1 % of the outline is straight, two corners closer than 3 % are one (`to_blend.fewer`).
- The STEP generation prompt is not used by this upload and is unchanged; it still writes one side for each step.
- A short piece of a larger outline whose corners are close together is seen from nearer, so that each can be hit.

Automated tests: `tests` 242 passed, 1 skipped; `puree_ui` 327 passed, 9 skipped; `test_csg_first` 12 passed; website tests passed. In a real Blender window, all 24 outlines of the spider robot were drawn with simulated keys and mouse, each click some pixels beside the number and one of them wrong and undone; the player accepted each one. The last changes were made during these runs; after the very last one four of the 24 were drawn again. Not tried by a person.

Complete run (2026-12-31): the spider robot's STEP file uploaded to the live website, its lesson exported there (373 steps) and played in a real Blender window by a scripted learner, in 12 sections run apart; the parts of earlier sections were put in by the player. All steps were accepted. One section failed first: the mouse went to the corner of an older part in the same plane as the outline. The clear pane now stands just before that plane and the points just before the pane; that section and outlines of the other kinds passed after the change, the rest was not repeated. Known: the pieces used for cutting stay in the scene after their cut has been applied.

## Change report: A cut is told, checked and shown (2026-12-31)

Request (user, after a review by another AI; the user approved five points before any code was changed): teaching hints must not get lost in the export; the card must not be a click ahead of the hand; the result of a cut must be seen; the view must stay at the part that is cut; choosing Union, or another part, must not count as right.

Feature IDs changed: F06 (the card of a cut and its check), F13 (the hand's words while a modifier is set), F14 (view of a step that adds or sets a modifier), F15 (spoken line of the same steps). Version 1.41.0. No new controls.

- **Check.** A lesson only holds what differs from Blender's start. For a Boolean with a piece chosen, the operation the teacher left alone (Difference) is now wanted too; a lesson that says Union or Intersect wants that. The check is stricter than before. Another operation: "Choose Difference". Another part: "That is another part", with the name to choose. The hand stays at the place to click.
- **Words.** The hand names the click to make now ("Click the Object box"), the card what follows ("Then choose Cube.001, the piece you just made"), and only once the hand is at that place. The voice says the same. A sentence that only repeats the title "Set the … modifier" is replaced by what the step does.
- **Result.** Once the cut is right, the card shows the part alone with the new faces purple and says "It is cut. The piece you cut with still covers it.", or, when a later step cuts with it again, that it is kept and for what. The hand is gone meanwhile. Nothing in the learner's scene is hidden or changed.
- **Purpose.** The first step of a piece that cuts says what it will cut and shows the part as it will be. A reason written by the author stays.
- **View.** A part that gets a modifier fills about a third of the picture.
- All of it follows from the lesson's own data (`runtime/cutting.py`); no part, step or model is named in the code. The STEP generation prompt writes no modifier steps and is unchanged.
Automated tests: `tests` 249 passed, 1 skipped; `puree_ui` 327 passed, 9 skipped; `test_csg_first` 12 passed; website tests passed. In a real Blender 5.3 window a scripted learner played the slot of the spider robot (normal and maximized layout; right, Union first, another part first), the hollow of its body, where one piece cuts twice, and a bracket with one join. Exported from the live page with the changed script put in its place: 14 of 14 clips arrive, those of the first Boolean and Array among them. The scripted learner sets modifier values directly; opening Blender's lists by hand, and the sound, were not tried by a person.

## Change report: The teacher's hand moves and speaks as a person does (2026-12-31)

Request (user): the teacher should work the software as a real person would, and its gestures should say the same as its words and the text on the screen. Shown to the user on films, first for a Boolean, then for the other kinds of step; approved to go live.

Feature IDs changed: F13 (the hand and what it shows), F15 (the spoken line of each action while it is shown). Version 1.42.0. No new controls, no AI, no cost while playing.

- An action is shown as short sentences, each with one gesture (`runtime/performing.py`): a circle means "this", a pause and a click "press here", a line along an edge "this gets cut", a pull "this way". Then "Now you." and the hand steps aside. It comes back after a pause to help, as before.
- The hand has one place on the screen. It moves in slightly bent ways, faster over long distances, and waits a moment before it clicks.
- This covers modes, tools, selecting, menus, drawn shapes, outlines, moving, turning, sizing, Extrude, Bevel, the small panel at the bottom left, Boolean and Array, copying, joining and Convert. Menus are drawn, not opened. A menu, place or setting that is not known, or is out of view, is explained as a whole, as before.
- What is spoken of is seen: the numbers of an outline, the coloured ring or arrow of a tool the learner does not hold yet. The teacher's shape follows the hand, and changes only with the click that changes it.
- No silence before a gesture and no circling after the last action of a step.
- A wrong choice is answered at once, also in the middle of a sentence.
- The small panel is no longer under the learner's card.
- Only drawing and playback changed: nothing in the learner's scene, selection, mode, tool or Undo is touched. The STEP generation prompt writes none of these sentences and is unchanged.

Automated tests: `tests` 264 passed, 1 skipped; `puree_ui` 327 passed, 9 skipped. In a real Blender 5.3 window a scripted learner played about fifteen parts of the spider robot's lesson and the start of a bracket. Not done: the whole lesson of 373 steps in one go, a Mac, a trial by a person. Still explained as a whole: edges for which the view must be turned first, and some parts sized or moved with the keyboard.

## Change report: The teacher's hand draws (2026-12-31)

Request (user): learn the remaining movements of teachers from the studies in `RELATED_WORK.md`. Three were proposed and approved, then seen on film and approved to go live.

Feature IDs changed: F13 (what the hand draws), F15 (two spoken lines: "This box cuts this part.", and the numbers of the small panel). Version 1.43.0. No new controls.

- A circle stays for about a second and then fades. It is gone at once when the part it was drawn around is pulled.
- A line joins what belongs together: from the piece that cuts to the part it cuts, and from the pieces to the part they are joined with. It ends where the part can be seen. If the piece covers the part, the hand draws a circle as before.
- Numbers to type in the small panel are underlined, X, Y and Z one after the other. A tick is still clicked. Values in the learner's own modifier are not underlined: they are not right yet.
- The sentence at the hand no longer lies on these numbers or under the learner's card.
- Drawn only; nothing in the learner's scene is touched. The STEP generation prompt writes none of these sentences and is unchanged.

Automated tests: `tests` 269 passed, 1 skipped; `puree_ui` 327 passed, 9 skipped. In a real Blender 5.3 window a scripted learner played several parts of the spider robot's lesson and the start of a bracket. Not done: the whole lesson in one go, a Mac, a trial by a person.

## Change report: Usability round (2026-12-31)

Request (user): test the usability widely and improve it. Kept local until the user approved going live.

Feature IDs changed: F13 (known actions, the scroll gesture, copies, wrong part before a copy), F14 (where the picture goes), F15 (titles and short tool names). Version 1.44.0. No new controls.

- A copy is made in place (Shift+D, right-click) and then pulled by the coloured arrows, one after the other. No coordinates are typed. Copies along a part's own axes are still typed.
- Another part clicked before a copy is told at once. If the right part is hidden, the learner is sent to its name in the list at the top right.
- An action the learner has done several times is only pointed at, not explained again.
- When a list has to be scrolled, a moving arrow shows which way.
- After a jump to a step the work is in the picture. The shift that keeps it clear of the panel no longer uses Blender's picture from before the move.
- In a lesson of parts the view goes to a hidden edge or face by itself. Lessons of one part still teach turning the view.
- Titles say the task, without angles or keys. The panel says "Fill" and "Outside" where Blender's long names pushed out the part's name. The small panel has Blender's own title.
- A finished chapter's spoken line says the chapter's name once.
- Playback still changes nothing in the learner's scene, selection, mode, tool or Undo. The STEP generation prompt is unchanged.

Automated tests: `tests` 279 passed, 1 skipped; `puree_ui` 327 passed, 9 skipped. In a real Blender 5.3 window a scripted learner played the spider robot's 373 steps in sections, while the code was still being changed, and two brackets of 20 steps from start to end. It also chose a wrong part, operation and mode, and pulled ten percent too far. Not done: all sections again with the final code, the whole robot in one go, a Mac, a trial by a person. Spin still needs typed numbers.

## Change report: The learner's turn is free, fewer numbers to type (2027-01-01)

Request (user): darkening is for focus, so it belongs to the teacher's work, and the learner should feel free. Draw bends with clicks instead of typed numbers. Improve the usability further. Every upload is still generated anew. Kept local until the user approved going live.

Feature IDs changed: F12 (darkening), F13 (marks of an outline, the tool's own bar), F14 (the view comes back), F15 (a reason is given once), F04 (outlines of STEP parts). Version 1.45.0. No new controls.

- Darkening follows the teacher's hand while it works. On the learner's turn the whole picture is bright. This replaces the darkening of the learner's turn (2026-12-08 and 2026-12-24). A yellow frame, an arrow and the hand still show what is asked.
- After the learner has pulled something far, the view comes back to the work.
- A reason that is not the author's is said at its first step only.
- STEP parts: a bend in an outline is a few points, clicked like the corners, instead of a Spin with six numbers. It stays within 1.5 % of the outline's size. Copies round a centre are still a Spin with typed numbers, and so is a Spin a person recorded.
- Drawing an outline: the key stands beside the next number. While the point is taken to the first corner, only number 1 is shown.
- Bevel: Segments is set in the tool's own bar before the drag. Blender keeps it there, so it is asked for only when it differs. The panel at the bottom left forgets it (checked with a simulated mouse in Blender 5.3). The player only reads the learner's value.
- The STEP generation prompt names the new place of Segments. Playback still changes nothing in the learner's scene, selection, mode, tool or Undo.

Automated tests: `tests` 280 passed, 1 skipped; `puree_ui` 329 passed, 9 skipped; `test_csg_first` 12 passed; website 102 passed. In a real Blender 5.3 window a scripted learner played all 406 steps of the spider robot, in sections, with the final code. Edges and faces to click and the drag of a handle are skipped by this learner. Not done: the whole robot in one go, a Mac, a trial by a person. One outline of the robot has 37 corners.

## Change report: The card says what to do now (2027-01-01)

Request (user): five points from a second review by another AI, approved one by one before any code was changed.

Feature IDs changed: F02 and F07 (the slim panel), F04 (wording of generated steps, the spoken count), F15 (the card on the learner's turn). Version 1.46.0. No new controls, gestures or pass rules.

- On the learner's turn the card's large line is the next action ("Take the Move tool from the toolbar on the left.", then "Drag the red arrow until it matches the coloured shape."), in the words that are spoken. The goal stands under it in grey. The reason is shown while the teacher works.
- Edges that are still selected from the step before are not called a mistake.
- Where a part is copied several times, the slim panel shows one copy: "Copy 7 of 7" and its tools. The whole panel still has every tool.
- Outline, Recalculate Outside, Convert and Join have Blender's own icons instead of letters. Blender has none for Join; the one for merging stands in.
- Generated words: a step that only turns a part never says "spin"; a real Spin keeps its name. A Bevel of a few edges names how many. Names such as "Servo horns.005" are spelled as words. What an author wrote is not touched by the website's check.
- The opening counts finished parts with their copies, not the pieces that cut or are joined: 27 for the spider robot, not 56.
- The STEP generation prompt has the same rule for words. Playback still changes nothing in the learner's scene, selection, mode, tool or Undo.

Automated tests: `tests` 285 passed, 1 skipped; `puree_ui` 329 passed, 9 skipped; `test_csg_first` 12 passed; website 105 passed. A model of two parts went from the page, with the real AI, into Blender. In a real Blender 5.3 window a scripted learner played steps 1 to 12, 33, 128 to 129, 166 to 170 and 298 to 300 of the spider robot. Not done: the whole robot in one go, a Mac, a trial by a person.

## Change report: The teacher shows what came of it; each step has a skill (2027-01-01)

User request: some operations work, but one does not see that they did. The hand should go back to the model and point at what changed. Steps should also be marked by what is learned in them, in the background only.

Feature IDs changed: F12, F13 and F15 (the result of a step), F04 (the skill of a step), F15 (the status line while edges are selected). Version 1.47.0. No new controls, no changed pass rules.

- After "Right", the hand goes back where the result is easily missed (`runtime/outcome.py`): along the edge of a cut and then round the piece that still covers it; round a copy that lies on the first one and then to Blender's list of parts; round a part whose sides were turned outward; round the tiny square an outline starts from. Each has one short sentence, also on the card. The first two times of each kind it is shown; later only the card tells of a cut. If the place is out of the picture, the card says it.
- The picture stays bright and the learner is not held back meanwhile; if they begin to drag, the hand leaves. Nothing in the learner's scene, selection, mode, tool or Undo is changed.
- "Too many edges selected" is left out only as long as the selection is exactly what it was when the learner's turn began. Before, a first mistake could go without a word.
- Every exported step has a `skill` (outline, pull, round, cut, copy, move, rotate ...), the same whatever part it is done on, and every module lists its `skills` (`tools/f3d_replay/modules.py`). Nothing shows or uses it yet.
- Studio: the piece that cuts stays in the large picture, as in Blender; the small pictures still show the cut. The tiny square an outline starts from is drawn in front, and the view goes near it.

Still true: one step, one card. The learner's help does not fade with skill (user decision 2026-12-26).

## Change report: Faults found by running other models from end to end (2027-01-01)

User request: run the whole way, with other models too. Feature IDs changed: F04 (generated steps), F13 (the line around what a turn changes). Player 1.47.1.

- A hole was sometimes drawn on a wall that was only an outline yet. The wall then stayed flat while other parts were made, and was pulled up eight steps later (a chain link, a recorded thigh). Now a part can be drawn only on a face of a part that is a solid (`place_parts.measure`).
- "Open CASCADE STEP translator 7.8 1 4" is what the CAD kernel writes when nobody gave a name. It is no longer used as one; the part is "Part 4" until the AI or the author names it.
- When "Part" gets its name, "Part 5" is not changed with it.
- Studio: a cut that leaves as many points as before no longer pulls the part out of shape in the animation; a cut that is made fast later says what it cuts with, with the icon of Boolean; a Boolean is never called Bevel.
- Player: the yellow line around what a turn changes follows only edges of the shape. Before, rounding a corner of a large flat plate drew lines criss-cross over it (`_around`).
- Player: a model larger than about 10 cm could lie further away than Blender shows (1000 units, in mm one metre): of a shelf of 80 cm the learner saw almost nothing. While a lesson is open, Clip Start and End of the tutorial's own 3D view now fit the model (`scene_units.reach`); they are put back with the grid scale. A learner who sees further keeps that.
- Player: a drawn board whose diagonal happened to fit its height was measured as a cube, and the step never became right, however well it was drawn (`_new_part`).
- A part more than ten times the size of Blender's own new shape is added at its size (Size 800 mm), then only made flatter or narrower. Before, a table top began as a cube of 2 mm that nobody can see or pull out 400 times (`to_blend.begin`). It is not drawn from corner to corner: 6 mm of height on a board of 80 cm are two pixels (tried with a simulated mouse).
- Player 1.47.2: a step that goes back to another part (Object Mode, click it, Edit Mode) remembers how that part looked, not the one before. Going there counted as a change, and a small rounding then passed without being made: three parts of the thigh stayed sharp although the playthrough said PASS (`_signatures`, `_untouched`).
- Recorded .blend files (checked with a model recorded by hand): a part begun from Blender's default cube is taught also when the first thing the author picked was one face, and a loop cut is found by where its new points lie. Before, both left the whole part without steps in the exported lesson while the Studio showed them (`recording_to_lesson._default_cube`, `_cut_edge`).
- Lessons recorded by hand get the table of modules too (user decision 2027-01-01): what was only for STEP files (`lesson["modular"]`). The Studio's sections and the player's rows come from it. Shaping a part again after rounding it is called "Go on with the ...". The sentences of such lessons are the player's (`plain_steps.py`); the service writes them in, so the Studio shows the same ones. A lesson of one part that has modules gets the same panel as one of many parts (`_outline`), in the same version 1.47.2.
- Small parts of a STEP model are not forgotten (user decision 2027-01-01): a likeness by volume hardly sees a thin pin, and a relay came back as a box without its four pins at 0.9957. The result is laid over the original; every solid lump that is missing (not the thin skin a rounded edge leaves) becomes one more shape (`tools/csg_first/small.py`). Checked on models never used before: relay, potentiometer, switch, connector. A small hole that is missing is not looked for yet.
- Copies in a STEP model are turned no more than needed (usability check on five complex models, 2027-01-01; live since 2027-01-01). A copy is made from the one already there that needs the fewest turns, a part that looks the same turned over is not turned over, and a turn that nobody would see is left out (`least`, `way`, `looks_same` in `tools/csg_first/to_blend.py`); a box is called so that it needs the fewest turns (`straight`). Mirroring only where turning cannot do it. Adirondack chair 43 turns to 29, motor driver board 11 to 5, sliding door 7 to 0; final shapes checked against the recording. A step's title has no degrees, axis or ".001", and one of several equal parts has a name for one (`modules.one_of`: "Backrest slat" in the chapter "Backrest slats").
- Two conversion failures found with the same five models and one more (2027-01-01; live since 2027-01-01): parts that are only shown stand chapter by chapter, so a battery holder of 59 parts gives a lesson (before: none at all); and a corner or two that a Boolean leaves or not is no other shape, so 14 pins of a display are taught and no longer handed over finished.
- Player 1.48.0 (F05, F17; user decision 2027-01-01 "好啊"; live since 2027-01-01): after the last cut of a piece that is only a tool, the learner clicks it and presses H (`put_away` on that step, written by `cutting.put_away`; the tools are the cutting parts that the .blend file itself keeps hidden). A piece that is used again stays, and so does a part of the model that also cuts. The player hides nothing itself. This replaces "the piece you cut with still covers it". The Studio's large picture leaves the piece out from the next step on; no button was added there. Seen in Blender 5.3 under xvfb for one cut of the chair, with H pressed by a script, not with a real key.
- Player 1.48.0 (turn checks): a long part turned about its own length counted as turned while it still lay flat; the seat slats of a chair were never turned. It is now also judged by its width, seen along the axis (`turning._seen_from_the_end`). A round part is right either way, as before. The whole chair was played under xvfb: all 29 turns were asked for and made. Known limitation: a small move of a thin long part (here up to 37 mm on a chair of 1.5 m) still counts as made, because "near enough" is measured by the whole model.
- The Studio's AI gets one card per skill (`api/_prompts/skills.js`, after CADObserver's question templates; user decision 2027-01-01): only those of the steps it words, and which skills earlier chapters taught. The names are those of `modules.SKILLS`. Player 1.47.3: the same two new rules in the generation prompt (a cylinder is a round bar, not a tube; what cuts is not itself cut out).

## Change report: Hold to compare; what a part rests on (2027-01-02)

User request: two parts of `docs/teaching-tasks/02-guided-reconstruction` (branch `history-based-studio`), each approved after its pictures. Feature IDs changed: F12, F13, F17, F18 (F10 read only). Version 1.49.0.

- One new control, `Hold to compare`, beside the replay button on the learner's turn in a lesson made of parts (`runtime/comparing.py`). While it is held down, the finished part is drawn over the learner's own, labelled `Original` for a model recorded in Blender and `Reconstruction` for one rebuilt from STEP. Clicks and keys are kept from the model meanwhile; the view can be turned. Letting go, leaving the button, another window in front, pause, replay or a jump end it. It decides nothing about right or wrong.
- Before a part is moved or copied into place, the teacher goes round the top faces it will rest on and then draws a line from the part to them: "Look at the tops of these two parts." "This one rests on them." (`runtime/relating.py`). Found in the shapes alone: the faces touch, and the part covers most of them. It is left out when a face is hidden or out of the picture, when the support is much wider than the part, and for pieces that only cut. A face that is small on the screen gets a ring, a large one its edge.
- No pass rule changed. Learner model, selection, mode, tool and Undo are untouched by both.

Automated tests: `tests` 324 passed, 1 skipped; `puree_ui` 331 passed, 9 skipped; `test_csg_first` 17 passed. In a real Blender 5.3 window under xvfb, with a scripted learner and a simulated mouse: the chair (steps p3, p7:5, p18:5, p37:4), a shelf, a gear motor, the spider robot (one cut, one copy) and a model recorded by hand. Not done: a Mac, a real person, another window in front while held, the V4 engine.

Known limitations: only "rests on" is known, not a shaft in its sleeve; the Studio does not show it yet; where a part is moved or repeated later, the finished part is shown where it ends up, away from the one in hand. Older faults seen on the way and left alone: a beam 40 mm above its posts or 80 mm to one side still counts as right on a chair of 1.5 m, and when a part is off to one side the card can name the wrong arrow.

## Change report: a set of parts that comes again is copied in one go (2027-01-02)

User request: part C of `docs/teaching-tasks/02-guided-reconstruction`, with the user's correction that identical parts are not a choice: the teacher says to copy them. And: an unknown model must get the same result. Feature IDs changed: F12, F13, F17, F18. Version 1.50.0.

- In a lesson made from a STEP file, the first set of parts is made in full; where the same parts stand again, only moved, one step says "We need the same 4 parts once more. Copy them together." The learner clicks the parts with Shift, presses Shift+D and drags the copies to the coloured shape (`tools/f3d_replay/whole_sets.py`, `object.duplicate` with `args.with`). No button, no choice, nothing is made for the learner.
- Found from shapes and places alone, never from names: at least two different parts that touch each other, all moved by the same amount. Mirrored sets, sets at another distance, parts that are changed or needed on their own afterwards, and recorded .blend lessons stay as they were.
- The player follows all the parts: it says when Shift was not held, when something else is selected too, when only some were copied, when they went another way. The view turns until each part of the set can be clicked.
- Of equal parts the lowest, then the one nearest one side, is now made first, whatever order the file has (`csg_first/same.py`), so the first set is complete. A part that lies twice in the same place in the file is made once.
- Drawing a part where its base ends at the edge of another: mark 1 now stands off both edges (at most 7.5 pixels from the corner, which the mouse still snaps to). Before, a hand 3 pixels off caught the side face in three of four directions and the part came out wrong.
- The other pass rules are unchanged. Learner model, selection, mode, tool and Undo are untouched by the program.

Automated tests: `tests` 332 passed, 1 skipped; `puree_ui` 331 passed, 9 skipped; `test_csg_first` 19 passed; website 25 files, none failed. In a real Blender 5.3 window under xvfb, with a scripted learner: the table and a rack from start to end, by simulated mouse, 3 pixels beside each mark and 5 % off; five wrong ways of copying, each answered and put right; an LED and a desk from a public parts library, each laid down twice, and the desk again as exported from the website; the question when a lesson is reopened. 23 of 24 models from that library that were never used for this before became lessons (not the recycling sign; in six some parts are shown finished, not taught). Where nothing comes again as a set, nothing was taken for one. A 102-part ventilator was not done after eight minutes.

Known limitations: a set that is mirrored or turned as a whole is copied part by part; a row of one single part too. Not done: a Mac, a real person, the V8 (no file).

### 2027-01-02: what one step accepts never blocks a later one (1.51.0)

User request: "make usability very good". Feature IDs changed: F12, F13, F17. Version 1.51.0.

- A part that a step ticked although it is a little different from the lesson's is the learner's own from then on. Its copies, and the copies of these, are judged by how it really stands. Before, a board drawn a little short was accepted, but the next step (copy it) could then never be ticked. No rule is stricter than before.
- Drawing a shape on a face: the view turns only as far as needed so that the corner where the drag starts, the one where it ends and the top are all in sight, with a little room. Blender does not snap to a corner that it does not show. The learner's own angle stays only when it shows as much. In 45 lessons, 5 of 300 such steps still have a hidden end (13 before): they are closed in on all sides.
- The drag starts at a corner that no part the learner made covers.
- A move or a scale in several directions at once is now one pull after another, as everywhere else. Before, 32 steps in these lessons only said "Scale the table top." and not how.
- The small plane that an outline starts from is added at its place: its Location is typed in the panel that adds it, and the box to fill in is marked. Before, it was 2 mm large, had to be dragged up to 2 m and be right within 1 mm. This is in the converter, so it holds for newly made lessons; the service has to be deployed for it.

Automated tests: `tests` 340 passed, 1 skipped; `puree_ui` 331 passed, 9 skipped; `test_csg_first` 19 passed; website 25 files, none failed. In a real Blender 5.3 window under xvfb, with a scripted learner and a simulated mouse 3 to 4 pixels off and moves 5 % off: desk, shelf, and window from start to end, and the last 22 steps of a folding table.

Known limitations: while the place of an outline's start is typed, the view can stand against a neighbouring board and show little; the outline itself is in sight. Not done: a Mac, a real person.

### 2027-01-02: the teacher points at the supports only when it is new (1.52.0)

User request: teaching task 03 (`docs/teaching-tasks/03-teachable-moments` on `history-based-studio`), "first time a full demonstration; the same relation again, the learner looks; changed, pointed out again; replayed, shown in full". Feature IDs changed: F12, F13. Version 1.52.0. Only for what a part rests on.

- The two support gestures before a move ("Look at the tops of these two parts.", "This one rests on them.") are left out when the learner has just seen them to the end, put that part there, and this step is the same placing somewhere else. Everything else of the step stays: goal, tool, voice, check, replay, and there is no silent gap.
- The same placing (`relating.same`): one part, the same tool and kind of move, the same shape the same way round, and the same support faces at the same spots of it. Names and list order do not count. Tolerance: 0.002 of the part's size, not the looser one of the check. A mirrored or turned part, another size, another span, a whole set, or anything not certain is shown in full.
- Compared only with the last placing in the same chapter (the task said section; widened by the user), in this sitting. Skipped, hidden or cut off does not count as seen. A jump, another chapter, another lesson or opening it again forgets it. Nothing is saved.
- Whether the faces are in sight is judged when the hand sets off, after the view has come to rest. Before, it was judged too early, and a chair's upper rail was not explained although its posts came into sight a moment later.

Automated tests: `tests` 348 passed, 1 skipped; `puree_ui` 331 passed, 9 skipped; `test_csg_first` 19 passed; website 25 files, none failed. In a real Blender 5.3 window under xvfb, a hand-written lesson of three frames (not a real project): 2, 0 and 2 support gestures; 2 again in a replay of the second. Adirondack chair, steps 19, 88 and 89: shown at 19; at 88 and 89 the faces are hidden.

Known limitations: in 45 lessons made so far no step is left out, because equal sets are copied in one step and the one pair that is the same stands in two chapters. So the second case is only tested with the made-up lesson. Not done: a real person, a Mac.

### 2027-01-02: shown once, then the learner does it (1.53.0)

User request: as little talk as possible, procedural learning; approved: "the first time a full demonstration, from the second time one sentence and straight to work, wrong or stuck: shown". Feature IDs changed: F12, F15, F17. Version 1.53.0.

- Once the learner did an action right by themselves, the same tool, menu, mode or setting (`_habit`) is not demonstrated again, whatever part it is for. The step is named and it is their turn; no "Now you.", and no waiting for the view. Before, it was shown in full every time, or after two times in a shorter form.
- The demonstration comes back in full after 10 s without a click or key, 3 s after a mistake that was put right, in a replay, and at the next step that uses it if the learner needed help, made a mistake or took more than 30 s. A mistake is still named at once. Skipping does not count as done.
- One step, one card stays. The card, the yellow box, the frame around the tool, the checks and the locking are unchanged.
- What a part rests on is still pointed out when it is new (1.52.0), now without the tool's demonstration after it.
- A chapter of one part without AI or author words no longer says "Add the plate." after "Draw the plate." Words of an author or of AI are kept.
- What came of an action (it is cut, both copies are there) is said the first time only.
- Counted for this sitting only; another lesson starts again. Nothing is saved.

Automated tests: `tests` 353 passed, 1 skipped; `puree_ui` 331 passed, 9 skipped; `test_csg_first` 19 passed; website 25 files, none failed. In a real Blender 5.3 window under xvfb: shelf with simulated mouse drawing 38 sentences before, 17 now; table, three-part window, potentiometer 28 to 33 and gear motor 20 to 28 played through; an idle learner was shown the action after 10 s; a wrong Boolean was named and put right.

Known limitations: whether one time is enough for a novice, and whether 10 s is right, is not tested with people. Not done: a real person, a Mac, the sound.

### 2027-01-02: help is offered, not forced (1.53.1)

User request: a learner who pauses may be thinking; do not take the work from them. Feature IDs changed: F12, F17. Version 1.53.1.

- With an action the learner knows, a pause of 10 s or a mistake no longer starts the demonstration or locks their clicks. The card's own ↺ button is lit, with "Show me" under it. It is not spoken.
- Pressing ↺ there shows only the action they are at, in full, not the whole step from its beginning. After that it counts as not yet known.
- Thinking for a while is no mistake. More than 30 s on one action still means that it is shown the next time.
- The STEP prompt says the same: do not teach again what an earlier step taught, and do not describe what the player points at.

### 2027-01-02: slow is not wrong (1.53.2)

User request: a learner who did it right but took more than 30 s was shown it again the next time; drop that limit. Feature IDs changed: F12, F17. Version 1.53.2.

- How long the learner takes no longer counts. The demonstration comes back at the next step that uses the action only after a mistake or after they asked to see it. This replaces the 30 s rule of 1.53.0 and 1.53.1.
