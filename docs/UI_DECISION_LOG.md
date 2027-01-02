# UI decision log

Maintain this log whenever a UI element or interaction is added, changed or removed. Record the reason alongside the decision so future edits can be checked against the original intent.

## Entry format

- **Element and location** — Screen, control or interaction.
- **Decision** — What it does and when it appears.
- **User need** — The problem it addresses.
- **Rationale** — Why this design was chosen. Link evidence when available and label assumptions.
- **Status** — Implemented, proposed, verified, or removed. Include relevant files and verification if known.

## Initial decisions

### Authoring Studio

| Element | Decision and reason | Evidence / status |
| --- | --- | --- |
| CAD model, Chapters and Notes | Keep geometry, structure and instructions visible together so authors can compare a step with the model while editing. | Existing studio layout. Rationale is a design assumption. |
| Pane dividers | Allow dragging to resize adjacent panes when the author needs more room for the graph or notes. | Existing studio interaction. Rationale is a design assumption. |
| Tree and Layers | Offer different views of the same tutorial structure for navigating groups and individual operations. | Existing studio controls. Comparative usefulness remains untested. |
| Chapter and Section | Group operations by a meaningful teaching result, with editable titles and boundaries. | Existing grouping direction. See the research note for related precedents. |
| Dependency links | Show prerequisites between parts or steps and allow review of their evidence. Display branches and joins only when supported. | Proposed direction. TutoAI provides a close precedent, with limited evidence for authoring efficiency. |
| Color key | Explain semantic annotation colors where they appear in the map. | Existing control. Check readability and avoid relying on color alone. |
| Source Timeline | Show where steps fall in the recorded source so authors can locate and compare them. | Existing display. Keep it subordinate to the main editing workflow. |
| Notes | Show the selected section's instructions and visual stages together for reviewing and editing. | Existing display. Rationale is a design assumption. |
| AI suggestions | Offer editable initial grouping and optional teaching information to reduce initial organization work. | Existing workflow direction. Authoring effort reduction in exCAMple remains unmeasured. |

### Learner player

| Element | Decision and reason | Evidence / status |
| --- | --- | --- |
| Step navigation | Allow learners to browse, replay and move between steps at their own pace. | Existing player behavior. Segmentation research offers general support for meaningful pacing. |
| Visual guidance and callouts | Link instructions to relevant geometry and tools so learners can locate the action. Preserve control of the native CAD model. | Existing design requirement. See `blender_native_tutorial/FEATURE_CONTRACT.md` for protected behavior. |

## Research references

- [Tutorial authoring research rationale](TUTORIAL_AUTHORING_RESEARCH.md), including TutoAI (CHI 2024) and limits of its evidence.
- [UI design notes](UI_DESIGN_NOTES.md) for prior Fusion interface references and implementation gaps.

The entries above summarize current intent. Verify the implementation before treating a proposed behavior as available.

## Retrospective — Authoring Studio

The reasons below come from the existing design notes, code comments and recorded user decisions where available. “Inferred” marks a rationale reconstructed from the interface. These entries do not imply a usability study was run.

| Element | Reason | Basis / status |
| --- | --- | --- |
| Open draft and Upload Blender file | Reopen an authored package or start from a recorded model. Keep the entry points visible and few. | Existing UI in `blender_native_tutorial/tools/workflow/viewer/index.html`; reason inferred. |
| Source-format help | Explain what a .blend can reveal and what requires a recording, before authors expect a complete modeling history. | Existing help link and `docs/blender-source.html`; reason inferred. |
| Upload status and progress | Make processing visible during long model extraction. Show failure and preserve the current draft. | User requested progress and clearer status; implementation varies by import path. |
| CAD model viewport | Keep the model available while checking steps. Playback, seek, view rotation and framing help inspect the source and current result. | Existing viewer; rationale inferred. |
| Source Timeline | Locate a step in the original recording and compare source position with the edited tutorial. | User requested adding the timeline below the CAD view. |
| Tree and Layers | Offer spatial grouping and a compact ordered list for the same content. Keep both inside the existing map area. | User requested tree/list navigation and no extra panel. |
| Chapter / Section / Step | Group actions into meaningful results. Let the author inspect finer steps when needed. A Section can contain several operations. | User requested editable sections and grouping; TutoAI and subgoal research give related support. |
| Expand (+) | Reveal the next level in place so a large model stays navigable. The control should make its scope clear. | Existing tree controls; reason inferred. |
| Selection and grouping | Let authors box-select related items and group them in the existing canvas. Show selected items and group membership visually. | User requested direct grouping and visible grouping. Verify current behavior before changing it. |
| Graph links | Distinguish membership from prerequisites. Show supported parallel work and joins when dependencies warrant them; explain links and avoid inventing edges. | User requested branching/merging. TutoAI is a close precedent; CAD authoring benefit remains untested. Current chapter-level links may hide individual dependencies. |
| Drag handles between panes | Allocate space to the model, map or notes as the current task demands. | User explicitly requested draggable dividers. |
| Zoom and Show all | Navigate a large graph and recover the overview after zooming or panning. | Existing controls; reason inferred. |
| Color key | Explain annotation categories consistently across cards and the map. Pair color with a label for identification. | User requested a legend for small colored blocks. |
| Teaching tiles and emphasis | Make optional guidance visible at its relevant section or step. Let authors add, remove, hide or emphasize suggested information. | User requested AI suggestions followed by manual adjustment. Category and emphasis are separate choices. |
| Notes and step images | Show the selected section's text alongside before/after and intermediate results so authors can check what each operation changes. | User requested Notes sections and more visible intermediate steps. |
| Detailed and Edit Notes | Keep the default view concise while allowing the author to inspect and revise instructions. | Existing UI; rationale inferred. |
| Active highlighting | Synchronize the current map item, notes and model position to reduce ambiguity about the selected step. | Existing behavior; rationale inferred. |
| Export lesson | Carry reviewed structure and edited text into the Blender player package. | Existing workflow; rationale inferred. Verify exported content after changes. |
| Undo and direct edits | Allow correction during grouping and boundary edits without altering the original recording. | Existing implementation includes tree undo and boundary handling. Scope is limited by supported edits. |

## Retrospective — Blender learner player

Feature IDs refer to [the protected feature contract](../blender_native_tutorial/FEATURE_CONTRACT.md). The contract is authoritative for behavior and contains detailed limitations. Reasons marked as inferred are interpretations of the design, not historical user statements.

| Feature / UI | Reason | Basis |
| --- | --- | --- |
| F01 Native Blender | Keep modeling and tutorial interaction in the learner's working environment. | Contract requirement. |
| F02 Shared floating HUD | Preserve a familiar location and interaction model across Studio, Library and Player. | Contract requirement. |
| F03 Upload and optional context | Keep onboarding short while allowing authors to supply design intent and fabrication constraints. | Contract requirement. |
| F04 Generation status | Tell users that the model is being processed and surface failures honestly. | Contract behavior; reason inferred. |
| F05 Library thumbnails | Recognize and reopen previous tutorials by their finished models. | Contract behavior; reason inferred. |
| F06 Interactive opening | Introduce the complete design and connect its features to the relevant workspace and guidance. | Authored opening specified in contract. |
| F07 Decision chapters | Navigate by fabrication-related decisions. Use visual cards and operation chips to locate the relevant work. | User decisions recorded in contract. Speed slider and seconds readout were removed to keep the player focused. |
| F08 Conversational reasoning | Tie short explanations to the visible action or result. Avoid a persistent rationale panel and lecture-like headings. | Explicit user decisions in contract. |
| F09 Fabrication explanations | Connect geometric choices to manufacturing consequences. Label assumptions when process or material is unknown. | Contract requirement. |
| F10 Native operation results | Show the actual result of supported Blender operations so the lesson remains grounded in executable geometry. | Contract requirement; coverage has limits. |
| F11 Tool attention | Give novice learners more guidance on unfamiliar tools and less repeated guidance on routine operations. | User decision recorded in contract. |
| F12 Virtual cursor and key cues | Show where to click and which keys to press for Blender's own controls. | Contract requirement. |
| F13 Anchored highlights | Place guidance near the referenced geometry or control to make the referent clear. | Contract requirement. |
| F14 Camera guidance | Frame relevant geometry at meaningful moments so the action can be seen. | Contract requirement. |
| F15 Synchronized teaching | Align narration, visual focus, action and result; wait for speech to finish before advancing automatically. | Contract requirement. |
| F16 Local Your turn / Next | Pause on first use of selected tools or consequential beats and let learners continue locally. | Contract requirement. |
| F17 Learner autonomy | Keep the learner's model, selection, mode and Undo independent of tutorial playback. | Explicit protected invariant. |
| F18 Readable HUD | Use scalable type, restrained accents and scrollable content while allowing the panel to move or resize. | Contract records user-tuned sizing and input behavior. |
| F19 Local persistence | Keep credentials out of the UI and repository and preserve saved tutorials across sessions. | Contract requirement. |
| F20 Packaging | Preserve extension identity and compatibility when updating the interface. | Engineering support for the UI. |

## Retrospective sources

- [Feature contract](../blender_native_tutorial/FEATURE_CONTRACT.md) — protected behavior and dated user decisions.
- [Earlier UI design notes](UI_DESIGN_NOTES.md) — Fusion interface references and known gaps.
- [Tutorial authoring research](TUTORIAL_AUTHORING_RESEARCH.md) — evidence and limitations.
- [Studio implementation](../blender_native_tutorial/tools/workflow/viewer/index.html) — current code and comments.

## Academic evidence map — Authoring Studio

This map records research connections for the UI decisions above. A direct precedent means the paper implements or studies a closely related feature. It does not mean the paper proves the benefit of our exact interface. Indirect support is a design inference. No CAD-specific authoring benefit is claimed without evaluation.

| UI decision | Research connection | Strength and limit |
| --- | --- | --- |
| CAD Model and synchronized selection | Torii links source code, snippets and outputs so authors can keep them consistent. [1] | Direct precedent for linked source and output; applying it to CAD geometry is an inference. |
| Source Timeline | VT-Revolution captures programming workflow history and links it to tutorial browsing. [2] | Direct precedent for recorded history; its study focuses on viewers. |
| Chapter / Section / Step | NoteIt extracts chapter and step structure. TutoAI represents procedural steps and their relations. [3, 4] | Direct structural precedent. Exact CAD grouping boundaries remain a design choice. |
| Tree | NoteIt represents vertical and horizontal structure and provides hierarchical navigation. [3] | Direct precedent for hierarchy. Our tree layout remains to be evaluated. |
| Layers | NoteIt offers alternative presentations of structured content. [3] | Indirect support for a complementary list view. No direct comparison of our Tree and Layers modes. |
| Dependency graph, branches and joins | TutoAI builds a DAG from shared objects and temporal order, with editable links and parallel-step examples. CAD research examines parent–child feature dependencies and reuse. [4, 5] | Direct precedent for tutorial dependency editing and CAD dependencies separately. Their combined authoring benefit is untested. |
| Box selection and Group | TutoAI supports editing extracted components and links. [4] | Indirect support for author control. The box-selection gesture and grouping workflow are our design choices. |
| Group boundaries and expand controls | TutoAI documents spatial grouping of steps; NoteIt supports navigation across levels. [3, 4] | Related precedents. The specific borders and plus buttons have no isolated evaluation. |
| Color key and annotation colors | NoteIt extracts visual and verbal cues, including warnings and tips. [3] | Indirect support for representing types of guidance. Validate palette readability and label comprehension separately. |
| AI grouping and suggested notes | NoteIt extracts hierarchy and key information. SPROUT exposes stages of AI-assisted tutorial generation to authors. [3, 6] | Direct precedent for AI-assisted structuring and review. Our suggestion quality needs testing. |
| Edit Notes, emphasis, hide and Undo | TutoAI allows creators to revise or dismiss generated components. Human-AI interaction guidelines recommend efficient correction and dismissal. [4, 7] | Direct support for editing suggestions and general support for recovery. Specific emphasis levels and Undo behavior remain our choices. |
| Notes and before / after / intermediate images | Torii links explanations with source outputs. Colaroid links tutorial stages to project snapshots and changes. [1, 8] | Related precedent for aligned explanations and artifacts. CAD geometry and intermediate-state accuracy require verification. |
| Detailed / Concise | NoteIt offers multiple levels of detail and modalities. [3] | Direct precedent for adjustable detail. |
| Resizable panes | Overview and detail navigation studies report task-dependent trade-offs in screen space and switching. [9] | Indirect support. Adjustable divider positions have not been validated for this workflow. |
| Zoom / Show all | Zoomable-interface research compares navigation with and without overview, finding mixed performance results. [9] | Relevant navigation evidence. Keep the controls testable against actual author tasks. |
| Export lesson | Torii exports linked tutorial content and outputs for distribution. [1] | Direct workflow precedent. Blender export compatibility is a separate engineering verification. |

### Evidence boundaries

TutoAI reports that 17 of 24 general participants rated the dependency diagram useful, and two YouTube creators expressed differing views. This is perceived usefulness, with a small creator sample. It does not establish that a dependency graph reduces CAD authoring time. [4]

For exCAMple, the main authoring hypothesis is that linking CAD history and geometry to editable teaching groups helps authors detect missing prerequisites and maintain consistent explanations during reorganization. Test this with CAD authors and matched editing tasks, recording completion time, invalid reorderings, missed dependencies and corrections.

### References

1. Head et al. *Composing Flexibly-Organized Step-by-Step Tutorials from Linked Source Code, Snippets, and Outputs*. CHI 2020. https://doi.org/10.1145/3313831.3376798
2. *VT-Revolution: Interactive Programming Video Tutorial Authoring and Watching System*. https://research.monash.edu/en/publications/vt-revolution-interactive-programming-video-tutorial-authoring-an/
3. Zhao et al. *NoteIt: A System Converting Instructional Videos to Interactable Notes Through Multimodal Video Understanding*. UIST 2025. https://zhaorunning.github.io/NoteIt/
4. Chen et al. *TutoAI: A Cross-domain Framework for AI-assisted Mixed-media Tutorial Creation on Physical Tasks*. CHI 2024. https://doi.org/10.1145/3613904.3642443
5. Camba, Contero and Company. *Parametric CAD Modeling: An Analysis of Strategies for Design Reusability*. Computer-Aided Design, 2016. https://doi.org/10.1016/j.cad.2016.01.003
6. Liu et al. *SPROUT: An Interactive Authoring Tool for Generating Programming Tutorials With the Visualization of Large Language Models*. IEEE TVCG, 2025. https://doi.org/10.1109/TVCG.2024.3410523
7. Amershi et al. *Guidelines for Human-AI Interaction*. CHI 2019. https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/
8. *Colaroid: A Literate Programming Approach for Authoring Explorable Multi-Stage Tutorials*. CHI 2023. https://hcirxiv.org/2023.chi.829/
9. *Navigation Patterns and Usability of Zoomable User Interfaces with and without an Overview*. https://doi.org/10.1016/B978-155860915-0/50018-4

## 2026-12-24 — Authoring Studio map and Notes

| Element | Decision and user need | Rationale and status |
| --- | --- | --- |
| Color key | Start collapsed in the tutorial map; authors can open it when needed. | Keeps the map visible while retaining annotation meanings. Implemented in viewer/index.html. |
| Section expansion | Clicking a section opens its steps in the existing map. The existing expand control still toggles them. | Authors need to see the relationship between a section and its operations in place. Implemented. |
| Grouping | Show applicable actions beside a multi-selection or on right-click. Hide unavailable actions. | Makes box selection discoverable and keeps editing controls out of the permanent header. Existing grouping rules still require contiguous ranges. Implemented. |
| Notes | Selecting a chapter shows its overview and section links. Section and step navigation show the section content with a short chapter label. | Reduces repeated chapter summaries while preserving access to chapter editing. Implemented. |
| Geometry | Retain the existing solid blue-grey treatment for completed objects in the current recorded section and translucent context for earlier sections. | Helps distinguish the current section. This uses recorded object history when available; arbitrary partial geometry cannot be inferred from a final mesh. Existing behavior retained. |

These are design hypotheses informed by the author's feedback and the research overview in TUTORIAL_AUTHORING_RESEARCH.md. Usability benefits have not been measured. Viewer tests cover parsing and grouping logic. Browser interaction and visual verification remain pending.

## 2026-12-24 — Compact recorded Notes

| Element | Decision and reason | Status |
| --- | --- | --- |
| Step cards | Keep titles and short instructions visible. Show images and commands through a disclosure on the active step. Recorded V8 expanded every step's images and command tiles, making the list hard to scan. | Implemented in viewer/index.html for recorded lessons. Detailed mode opens the active step's disclosure. |
| Section strip | Show Before, a representative intermediate step and After for longer sections. Individual step details remain available. | Implemented. Limits thumbnail volume while preserving access to recorded frames. |

The live deployed V8 test showed the previous layout. These compact changes are local and still need browser verification.

## 2026-12-24 — Restore visible step imagery

| Element | Decision and reason | Status |
| --- | --- | --- |
| Notes step visuals | Show the active step's before/after images and command guidance inline, as in the earlier layout. The author needs to see the geometry change immediately. Keep other steps compact. | Implemented in viewer/index.html. Live preview verification pending. |

## 2026-12-24 — Recorded map information markers

Recorded viewer packages now use the existing teaching markers and color key as well as compiled Blender lessons. Previously the map gated these controls on the presence of a compiled lesson, so recorded V8 packages showed no markers. When AI suggestions fail, the Studio can show selection, operation and result notes grounded in the recording. These are marked as originating from the recording and do not infer design intent. Existing author notes are preserved. Browser verification is recorded separately.

## 2026-12-24 — Chapter references and captions

Chapter summaries show named references in place of legacy “Do chapter N first” wording. The graph retains recorded dependency details. This avoids implying that an entire chapter must precede another when only one operation uses a reference. Saved text is preserved for editing and export.

The CAD caption now keeps its natural height and wraps. The left pane scrolls when needed so long instructions remain readable.

## 2026-12-24 — Linked navigation

Seeking in the CAD pane or selecting a section in the map brings the corresponding chapter and section into view. Notes scroll to the active step when it falls outside the visible area. Chapter selection shows its first section during navigation; chapter overview remains available in editing. Explicit navigation also works while editing. This keeps the three views aligned with the playhead.

## 2026-12-25 — Before and after in recorded Notes

Each recorded step keeps a small Before / After pair visible in the compact list. Selecting a step enlarges the pair and keeps text-based selection and command guidance. Extra close-up and orthographic images are omitted from these step cards. This responds to the author's request to compare changes across steps while keeping the list compact. Preview images load as they approach the visible Notes area. Implemented in viewer/index.html; visual verification pending.

## 2026-12-25 — Section cards in Notes

The map provides the chapter and section framework. Notes now shows a separate card for each section in the current chapter, with its full ordered sequence of recorded steps. A section can contain any number of steps. Its overview strip includes intermediate states where available, and individual steps retain their Before / After pairs. Selecting a map section or a Notes heading moves the playhead and highlights the corresponding card. This addresses the user's confusion between section numbers and step numbers. Visual verification is pending.

## 2026-12-25 — Complete section sequences

The section overview now includes every available recorded step in order, with its title and navigation target. A horizontal strip keeps the section card compact. Expanded steps show recorded intermediate meshes when available, followed by the result. Endpoint-only recordings remain endpoint-only. Missing geometry is not reconstructed. This preserves the distinction between the section framework and its detailed operations.

## 2026-12-25 — Information serves understanding

Show supplementary teaching information only when it adds a distinct, supported explanation. Recorded actions, modes and results already appear in the step display. The offline fallback no longer generates repetitive teaching blocks, and previously generated fallback blocks are hidden in reading view while remaining editable. Author-written notes remain available. The AI may return no supplementary modules.

## 2026-12-25 — Place explanations where they help

The step list already shows the operation sequence. Generated section-level Essential operations summaries are therefore omitted in reading view and export. Specific generated tips and checks appear beside their evidence step. Section goals and author-written notes remain at the section level. The original suggestions remain available in editing.

## 2026-12-25 — Step numbers and teaching markers

The map expands the active section into numbered steps such as 1.1.1 and 1.1.2. Notes uses the same numbers and one action sentence in the concise view. Teaching squares use the same note placement as Notes, so a square on a step opens its specific explanation. Detailed view retains command and selection guidance. This makes emphasis visible at the step where it helps the reader.

## 2026-12-25 — Dependencies and pictures within sections

The expanded section shows individual step cards with recorded geometry. Steps editing the same object follow its latest recorded state, and object references can join separate branches. Unrelated operations remain separate. These links express available recording evidence and do not establish independence when references are missing. Notes keeps a consistent result preview per step and shows the available sequence on selection.

## 2026-12-25 — Uniform step cards and explicit graph edges

The default Notes card uses a single result image with its action and shared step number; selecting it changes the highlight, not its visual format. Detailed view still exposes available recorded before/intermediate/after states and command guidance. The map and Notes use identical result-image rendering. Within sections, directed edges represent recorded state transitions or references, and long links are routed outside intermediate cards. Explicitly recorded duplication sources are retained by the Blender exporter; absent sources are not guessed. The same map is available for drafts that lack optional AI grouping. This is a presentation and evidence-preservation change, not a change to ordering or geometry.

Live Wooden Gear Clock inspection (section 1.1: 13 images, 12 step-dependency edges, verified selection on 1.1.13) showed that whole-assembly thumbnails obscured small cutter geometry and the initial viewport clipped the second branch. Follow-up: use part-focused result previews in Map and Notes, retain assembly context in the section overview and CAD panel, stabilize object lanes, and give each merge edge its own visible incoming port. Center the section initially so both branches fit.

## 2026-12-25 — Studio workspace styling

The browser Studio now uses one compact toolbar and three contiguous panes. The Map receives more default width and has a lightly dotted canvas, neutral node surfaces and a shared selection color with Notes. Notes uses compact rows, keeps the operation text and result geometry together, and uses the section strip for visual scanning. The style takes cues from the restrained separation of Treellis's workspace while preserving exCAMple's authoring layout and interaction model.

## 2026-12-25 — Restore the afternoon Studio proportions

The user's Radial Engine screenshot is the visual reference for a larger modeling pane, separated panels, a thumbnail-led Layers list and chapter-to-section reading order in Notes. Restore the two-row header and approximately 32/29/39 desktop split, with the existing resizers. In Layers, Notes includes a compact image, chapter title and step count, and larger section sequence previews. The annotated instruction blocks are not reproduced.

## 2026-12-25 — Restore inline step cards in Notes

The user's Engine Block reference shows an independent card per step, with the selected card expanding in place. Restore the card borders and default Before/After, selection, command and close-up on the active step. Inactive cards retain concise text and a thumbnail. The extra viewing angle remains in Detailed. Chapter and section navigation, source replay and the existing edit mode retain their current behavior.

## 2026-12-25 — Notes list what happens, not every operation

User decision: the Studio showed too much and did not focus; the recorded geometry steps are not all worth emphasis, but some are. This replaces the step cards described in the entries above.

- **Notes, default view.** Operations on one part that belong together are one numbered line with one plain sentence (`assets/moments.js`), for example "Make the crankcase". Clicking a line opens it: sentence, reason, two pictures and the mode it happens in. Radial Engine: 559 operations become 213 lines; V8: 296 become 156.
- **Star.** The first line of each kind of action is starred and shown open. The author can star or unstar any line; the choice is kept with the draft.
- **Map.** Shows chapters and the open chapter's sections, never single steps. Notes shows only the section selected in the map, under the same number. A section shows its stars.
- **Text.** The written sentences and reasons are shown again; tool-and-axis sentences are removed from the page and the export.
- **Removed.** Automatic teaching hints and their AI request, the color key, and the "+" on every map card. Dependency lines are drawn only to the open chapter.
- **AI cost.** Wording is requested for the chapter being read; the export requests the rest.
- **Unchanged.** Detailed still lists every operation. Edit Notes still edits texts, sections and chapters.
- **Status.** Implemented; checked in a browser on Radial Engine and V8. Not tried with authors.

## 2026-12-25 — Remove "What a .blend can show"

User decision: the link in the top bar did not tell the author anything useful. Removed from the toolbar; the size error no longer refers to it. The page itself stays in `docs/blender-source.html`.

## 2026-12-25 — One editing screen for recorded lessons

User decision, after several mock-ups on the Radial Engine. For a recorded .blend this replaces the map, the list of moments with stars, the seek bar and Detailed; F3D drafts keep their screen.

- **Player.** Same signs as the Blender player: purple is what is being done, light grey parts with dark edges, blue arrows, pale lavender ground. Choosing a step plays it once and stops on the finished shape.
- **Timeline.** One block per chapter, as wide as it is long, with the time; red line is now, orange dots are emphasized steps. It is the seek bar.
- **Section opening.** The whole model, the section's parts light up, the camera goes in. It replaces the idea of a small picture of the whole model.
- **Outline and cards.** Chapters, sections, then the parts of the open section. The open part shows where it is, what to do in one sentence, and its tools by mode. Exact sizes are folded away.
- **Emphasis.** Tool, View and Mode, per step. The AI chooses the first round of Tool and Mode (marked "AI"); the author removes or adds. View needs an angle, so only the author sets it. Without the AI, each tool is marked at its first use and each mode where it is first entered.
- **AI cost.** The plain sentence and the marks come in the wording call that was already made. One chapter of 120 steps used 7.9k tokens in and 13.6k out.
- **Chapters without the AI.** While grouping is on the way or fails, parts are grouped by rule into at most seven chapters. Before, every change of part in the recording started a chapter: 164 for H-Quad (user report). The AI makes 6.
- **Export.** The lesson carries the emphasis; the Blender player does not show it yet.
- **Status.** Checked in a browser on Radial Engine, V8 and H-Quad. Not tried with authors.

## 2026-12-25 — An emphasis is a clip; tools carry Blender's own icons

User decision: the author works as in a simple video editor, but the video is three-dimensional. An emphasis is therefore a short clip put in before its step, not a bubble over it.

- **Tool.** The lesson stops, the teacher says what the tool is for, and the step's motion is shown once and taken back. Then the step itself plays.
- **View.** The camera goes round to the angle the author chose and stays there. **Mode.** The teacher says to switch mode; the mode label changes.
- **Editing.** A second strip under the player shows the steps of the open part (grey) with its clips (orange). Drag a clip's end or use − / + for its length; the sentence is edited in the card; the Tool, View and Mode buttons add or remove a clip.
- **Words.** The AI writes the first version in the wording call that was already made; a fixed sentence stands in without it. Subtitles only, no voice.
- **Icons.** The hand-drawn icons are gone. Toolbar tools, added shapes, modifiers and modes use the icons of Blender 5.3 (GPL-2.0-or-later) on the dark ground they have there, from `make_blender_icons.py`. Where none was found, the key or the name is shown.
- **Export.** Each clip has its sentence and seconds, a View clip also its camera. The Blender player does not play clips yet.
- **Status.** Checked in a browser on Radial Engine, V8 and H-Quad. Not tried with authors.

## 2026-12-25 — Blender's ground, a voice, and an export that Blender opens

User decision: the player should have the background of Blender's own 3D view, the lesson needs a voice, and Blender must accept what is exported.

- **Ground.** The dark grey of Blender's 3D view (measured on a screenshot), its grid, the red X line and the green Y line. Small pictures keep their pale ground.
- **Voice.** The computer's own English voice, the most natural one installed (Ava Premium first), at the calm pace of the Blender player. It says a section's name, the words of a clip and the sentence of a step; the playhead waits for the end of a sentence. No AI and no cost. A button in the player turns it off; the choice is kept.
- **Export.** Blender's file window and drag and drop now take a lesson, and it opens at once. Exports that contained reasons were refused by the player; fixed in the service. Clips are played in Blender.
- **Old drafts.** A draft saved without a Blender lesson inside used to export only an outline; it now says to upload the .blend file again.
- **Status.** Checked in a browser on Radial Engine, V8 and H-Quad with a stand-in voice; the real voice has not been heard. Not tried with authors.

## 2026-12-31 — A cut is told, checked and shown

User decision after a review by another AI; the user approved five points before any code was changed.

| Change | Need | Reason and evidence | Assumption |
|---|---|---|---|
| Clips of a saved modifier are exported by its recorded number | The first Boolean and Array explanations did not arrive in Blender | The export gives parts new names, and the clips were kept by the old ones: 2 of 16 were lost in the spider robot | Without exactly one matching modifier the key stays as it was |
| The card says "Then choose …" only once the hand is at that place | The card was a click ahead of the hand | It spoke of a list that was not open | An open list cannot be seen by the player, so the card says "then" |
| After a cut: the part alone, new faces purple, and what becomes of the piece | The result was not visible | The piece that cuts covers it | A picture on the card is enough; the piece is not hidden |
| The view stays near the part that gets a modifier | It went back to the whole robot | The part was about a tenth of the picture | A third of the picture shows enough around it |
| Union, or another part, is not accepted | A wrong result counted as right | Reproduced in Blender 5.3 | The operation the teacher left alone is meant |

- **Not done, on purpose.** No Hide button, no step that removes the pieces, no new control.
- **Status.** Exported from the page with this change: all clips arrive. Played in Blender 5.3 by a scripted learner. Not tried with a person.

## 2026-12-31 — A finished chapter is said once

| Change | Need | Reason and evidence | Assumption |
|---|---|---|---|
| "That finishes the battery." and "That finishes the main chassis: lower body, corner holes." | The spoken line repeated the chapter's name in front of every part | Heard in the spider robot: "the main chassis: main chassis lower body, main chassis corner holes" | A part whose name begins with the chapter's name is still known without it |

- **Status.** The same rule makes the lines for Blender. Approved by the user to go live.

## 2027-01-01 — A reason is said once

| Change | Need | Reason and evidence | Assumption |
|---|---|---|---|
| The same reason stands only at the first step that has it | Many steps in a row gave the same sentence | Seen in the spider robot; what is repeated is no longer read | The first step is enough to remember it by |
| The AI is asked for a reason of the step's own, and has no example to copy | It copied the example in the prompt | The example's words came back in the lesson | A step without a reason is better than a borrowed one |
| A doubled word in a title is removed | "the mounting plate plate" | The part's name ended with the word that the rule adds | The same word twice in a row is never meant |

- **Status.** Covered by tests. The new prompt is tried with the real AI after going live.

## 2027-01-01 — What the words say is what is done

User decision after a second review by another AI; the user approved five points before any code was changed.

| Change | Need | Reason and evidence | Assumption |
|---|---|---|---|
| Drawing an outline is a tile of its own, with Blender's polyline icon | The page showed "Extrude ×2" for drawing and for giving thickness | Two different things a learner does; the Blender player already had two tiles | The name "Outline" is understood without an explanation |
| A step that only turns a part never says "spin" | 8 of 30 such steps in the spider robot did | Spin is another tool in Blender; a real Spin keeps its name | "Turn" fits wherever the AI wrote "spin" |
| A Bevel speaks of the edges it rounds: "Round these four edges." | "Smooth off all sharp borders." stood at a step that rounds four | The AI now gets the operator and the number of edges; a sentence with another number is replaced | The edges are marked in the picture, so "these" is enough |
| No "Servo horns.005" in a sentence | It is a name for the computer | Seen at four copies | Which copy is meant is shown on the model |
| Icons for Recalculate Outside, Convert and Join | They had letters or nothing | Blender's own icons; Join has none there, so the one for merging is used | |

- **Status.** Covered by tests. Tried with the real AI on a few steps and on one part. Not live.

## 2027-01-01 — The large picture shows what Blender shows

- **Before.** A tiny square that an outline starts from lay hidden inside the model, and the view went into the walls. Pieces that cut were left out if the file hid them, though they stay in the way in Blender.
- **Now.** The square is seen from outside the model, in front of everything, with the same yellow circle the teacher draws in Blender. Pieces that cut stay in the large picture. The small pictures in the Notes still show what the cut left.
- **Rule.** It goes by size (under 3 % of the model) and by what a modifier uses, not by names or step numbers.
- **Undo.** Remove `tinyStart`, `circleRound` and `cutters` in `index.html`.
- **Status.** Looked at on the spider robot in a browser with this code. Not live.

## 2027-01-01 — Every cut is shown and named the same way

- **Before.** Cuts of a part whose cuts are made fast later were called "Add Modifier", without an icon or what cuts. Half-way through some cuts the part was pulled into a strange shape, when by chance it had as many points after as before. The AI could call such a cut "Bevel". A new part name could stand twice ("table top top").
- **Now.** Such a step reads "Cut with a Boolean · upper pocket", with Blender's icon. A part slides only if it still has the same faces. "Cut", not "Bevel". A word is not said twice.
- **Undo.** `saved` in `placed.js`, the faces check in `tweenPlan`, `turning` in `api/_lib/wording.js`, the last line of `plain` in `edit.js`.
- **Status.** Seen in a browser with this code on the spider robot. Found with seven other files. Not live.

## 2027-01-01 · Models recorded by hand get the same sections as STEP files (user decision)

- **Before.** Only a STEP file came with a table of modules. A hand-recorded model had the older grouping, and its saved modifiers stood last, with one shown twice ("Fine-tune the shape", then "Array").
- **Now.** The service sends the modules for both. The sections are "Make the …", "Round the …", "Go on with the …", "Repeat the …". A saved modifier stands where the lesson has it, once.
- **Undo.** `saved_at` in `placed.js`; `lesson["modular"]` in `recording_to_lesson.py`.
- **Status.** Live. Seen on the site with two models.

## 2027-01-01 · The Studio and Blender say the same (user: "确保统一")

- **Before.** Without AI words the Studio had its own sentences: "Trim the sharp edges." where Blender said "Round the edges of the marked face.", and "Pull the face out." for a face that is pushed in. A lesson of one part also had other chapter names in Blender, and section names edited here were not exported.
- **Now.** The service writes the sentence and the Studio shows it. Chapters and sections are exported for one part too. 61 lines of style of the old tree view are gone.
- **Checked.** Three models, 117 steps: every sentence, chapter and section the same, but for capital letters in 3.
- **Undo.** `lines` in `placed.js`, `lessonOutline` in `index.html`.
- **Status.** Live. Seen on the site with two models.

## 2027-01-01 · The AI gets a card for each skill (user: "学 CADObserver 的形式", then "都可以改")

- **Before.** One long text with every rule went along with every chapter, and nothing said what was taught already.
- **Now.** `api/_prompts/skills.js` has one card per skill (draw, pull, cut, round, copy ...): what it does, what to look at, what is easily said wrong, one example. A chapter gets the cards of its own steps, and the list of skills that earlier chapters taught.
- **Checked.** The same steps of two models worded with the old and the new text by the real AI: no solid bar is called a tube any more; about the same cost.
- **Not taken over.** Questions to the learner, and layers that open only after an answer.
- **Undo.** `prompt()` in `api/_prompts/wording.js`.
- **Status.** Live. Seen on the site with two models.

## 2027-01-01 · Usability on complex models (user: "先试试复杂模型，然后确保 usability")

Found with five assemblies never used before: a chair (36 parts), a motor driver board (76), a sliding door, a circuit breaker, a display.

- **Before.** "Rotate the Encosto 31.06° around Z (R)", "Copy Backrest slats to Backrest slats.001", "Draw the Backrest slats" for one slat. Nothing said that the AI was still writing. A sentence was silent when the service was busy. A small part was seen from so near that nobody could tell where on the board it is, and the video ended there.
- **Now.** No degrees, axes or file numbers in a title. One of several equal parts has a name for one, and a copy is "Backrest slat 2". "Writing the words…" stands over the notes until they are all there. The voice asks again after 1 and 3 seconds. A whole part is seen with what is around it, as in Blender, and the video ends with the finished model.
- **Undo.** `oneOf` and `numbered` in `emphasis.js`, `calledPart` and `WRITING` in `index.html`, `AGAIN` in `voice.js`, the `.32` in `followPart`, `showWhole`.
- **Status.** Seen in a browser with this code and the real AI. Live since 2027-01-01, checked there with the chair.

## The piece that cut is gone after its last cut (2027-01-01)

Request (user): yes, to a step where the learner hides the cutting disc with H. A large disc stood in front of a chair to the end.

- **Now.** In the large picture a piece that is only a tool is shown until its last cut, then no more, as in Blender, where the learner hides it. The video ends without it. "How" of that step says to click it and press H. No button, no setting: the rule is the lesson's own (`tools`, `put_away`).
- **Undo.** `uses` in `blendBuilt`, the last line of `showWhole`, `put_away` in `placed.js`.
- **Status.** Seen in a browser with this code (chair). Live since 2027-01-01, checked there with the chair.

## A repeated set of parts stays together (2027-01-02)

Request: task `docs/teaching-tasks/01-section-boundaries`.

- **Now.** In the simple chapters shown without the AI's, a set of parts that is built three times or more in a row is no longer split between two sections (`findRepeatedUnits`, `byRule` in `assets/grouping.js`). Anything in doubt keeps the old sections.
- **Seen.** Seven real uploads look as before: six of them show the sections that come with the lesson.
- **Undo.** `groupByRule` in `index.html`, `byRule`, `findRepeatedUnits` and `inOneGo` in `grouping.js`.
- **Status.** Tests only. Live since 2027-01-02.

## The same set of parts again is one step (2027-01-02)

Request: part C of task `docs/teaching-tasks/02-guided-reconstruction`. User: when it is identical, tell the student to copy it, no choice.

- **Now.** The second set is one card, "Copy the whole set", as in Blender. In the large picture all its parts slide out of the first set together; any copy now comes from the part it is made of, where it used to grow out of nothing.
- **Undo.** `sets` and the `from` lines in `assets/placed.js`, the `A.from` line in `tweenPlan` in `index.html`.
- **Status.** Seen in a browser with this code, without the AI's words (no credit). Live since 2027-01-02.
