# exCAMple — Fabrication-aware interactive CAD tutorials

git pull

python3 blender_native_tutorial/puree_ui/build_native.py --install

**Current implementation: Blender-native v1.16.1** · branch `blender-puree-ui`
(historical name only; Puree is no longer a runtime dependency).

exCAMple generates interactive tutorials from STEP models and optional context,
showing how fabrication considerations influence design decisions and how those
decisions can be realized using native Blender modeling operations. Learners
can model independently beside the tutorial.

## Protected features and development rules

**Read the [Feature Contract](blender_native_tutorial/FEATURE_CONTRACT.md) before editing.**
It is the authoritative current specification: F01–F20, protected interaction
behavior, module ownership, regression checklist and known limitations.
[AGENTS.md](AGENTS.md) applies these rules to future coding agents.

A change to one feature must not silently remove or weaken another. In
particular, tutorial playback and navigation must never change the learner's
geometry, scene, selection, modeling mode, active tool or Undo history.

The current Studio has STEP upload, optional TXT/JSON context and a persistent
Tutorial Library. The same floating HUD becomes the Player, with a short
overview, directly playable fabrication-related decisions, persistent reasoning,
and basic transport. Tool/geometry attention, cursor gestures, speech and local
first-visit Next appear in context. There is no Watch/Follow, Repeat, manual
authoring, or exposed AI connection panel.

## Install / update

Close Blender. In Terminal at the repository root:

```bash
git pull origin blender-puree-ui
python3 blender_native_tutorial/puree_ui/build_native.py --install
```

For initial STEP setup only, add `--with-step`. For initial Gemini credential
setup only, add `--configure-gemini`. The credential stays on the local machine.
Do not commit it. Disable the earlier legacy native_tutorial add-on to avoid
registration conflicts. Reopen Blender, press N in the 3D Viewport and choose
**exCAMple → Open Tutorial Library**. See [native build instructions](blender_native_tutorial/puree_ui/README.md).

The builder runs the current regression scripts and syntax/package/import
checks before reporting a successful install. Desktop interaction remains
a separate verification requirement. The latest baseline is committed but
the complete v1.16.1 Mac flow has not been independently verified by the coding
agent. Exact native tool-button coordinates, safe selective camera focus and
general STEP reconstruction remain known gaps; see the contract.

## Earlier implementations

The following archived content is retained for project history only. It does
**not** describe current controls, installation or dependencies. If it
conflicts with the feature contract above, follow the current contract.

<details>
<summary>Historical README (before v1.16.1 documentation baseline)</summary>

> **On the blender-puree-ui branch:** The Studio is now the primary entry point.
> Do NOT install only `src/native_tutorial` if you want Studio. Follow the
> [v1.4.0 installation/update instructions](blender_native_tutorial/puree_ui/README.md).
> The following legacy HUD instructions remain for reference.

# exCAMple — Puree UI research branch (v1.3)

The new Player uses the actual Puree declarative GPU UI framework, with YAML
components, SCSS styles and Python event handlers. The original Blender
geometry/lesson backend is retained; the older native HUD remains available.

**Start here:** [Puree build and installation instructions](blender_native_tutorial/puree_ui/README.md).
The Puree source is pinned to an inspected upstream revision. Blender 5.1+
and a local native build are required; the extension has not yet been
validated in Blender Desktop.

---

# exCAMple — Native Blender Viewport Player (v1.2)

The Blender tutorial now uses a **draggable, resizable HUD drawn directly
inside the existing 3D Viewport**. No Chrome, separate browser window, HTTP
server, or Qt dependency. Open with **N → exCADmple → Open Floating Player**
or F3 search; close the sidebar to reclaim space.

Click any operation or its Tool / Select / Operate / Param / Why submoment.
Follow checkboxes, Follow all / Skip all, transport, scrubbing, speed,
Explore, Fit 3D and JSON import are in the HUD. Drag its header, drag the
bottom-right corner to resize, or collapse to the header. Scroll the step
list to reach longer lessons. The actual expert operation preview,
geometry, selection, and reasoning stay in the same Blender viewport as
the learner's editable model.

[Installation and HUD guide](blender_native_tutorial/README.md).
**Blender Desktop runtime verification is pending.** The older descriptions
below document earlier iterations and Fusion branches.

---

# exCADmple — Native Blender Interactive Tutorial

**Current canonical Blender implementation:** [Blender native tutorial source and installation](blender_native_tutorial/README.md).

This branch replaces hand-coded fake Extrude geometry with a native Blender
operator-based tutorial. The authored operation sequence uses existing
`bpy.ops.mesh.extrude_region_move`, `bpy.ops.mesh.bevel` and
`bpy.ops.mesh.inset`. A separate background Blender process executes and
samples the original operators; the learner's one real Blender viewport
plays their results through GPU draw calls, alongside the learner's editable
model. The native student modeling context, Scene and Undo remain separate
from the expert demonstration.

The N sidebar contains playback controls **only**. All tool, selection,
operation, parameter and reasoning guidance is anchored in the actual 3D
viewport. An original-operation recorder and .blend feature-history
reconstructor are not required.

- [Install/run and technical documentation](blender_native_tutorial/README.md)
- [Native Blender Add-on source](blender_native_tutorial/src/native_tutorial/)
- [Authored phone stand tutorial](blender_native_tutorial/src/native_tutorial/lesson.json)
- [Source tests](blender_native_tutorial/tests/test_native_tutorial.py)
- [Isolated bpy.ops compiler](blender_native_tutorial/src/native_tutorial/native_compiler.py)

**Verification:** pure-Python regression tests pass; live Blender Desktop
and native bpy.ops execution remain unverified in this environment because
Blender Desktop is unavailable.

---

# exCADmple — Blender Interactive Extrude Walkthrough (MVP)

**This branch is the new Blender-first interactive-tutorial experiment.**
The existing Fusion implementation remains in its own branches.

- **[Blender add-on source](blender_expert/viewport_tutorial/)**
- **[Install, Play, and model-along instructions](blender_expert/viewport_tutorial/README.md)**
- **[Pure geometry and playback tests](blender_expert/viewport_tutorial/tests/test_core.py)**

A read-only, virtual expert draws a subdivided phone-stand base and animates
a REAL 3D extrusion **inside the same Blender viewport** as the learner.
The five authored moments teach Tool → Select Face → Extrude upward →
Set distance **2.4** → Why. The expert consists only of GPU draw calls;
nothing from the lesson enters the user's Blender Scene, selections or
Undo history. The N sidebar is **playback controls only**. Learner can create
a genuinely selectable/editable practice mesh explicitly through F3 search.

No .blend Feature History reader or operation recorder is used or needed.
No claim is made that these authored instructions reconstruct the original
designer's click stream. An authentic screen-recording clip system and
native toolbar-button spotlight are future extensions, not part of this
first-operation MVP.

**Status:** code and tests committed. Blender Desktop runtime verification
is pending; a GitHub Actions workflow runs independent unit tests and builds
an installable add-on ZIP.

---

## NEW — One-Viewport Blender Virtual Expert prototype

**This branch contains a native Blender add-on** for watching a virtual expert
build a complete phone stand while you independently model in the SAME
3D Viewport. The expert model is nonselectable, the animated expert cursor
does not grab your mouse, and reasoning/audio can be attached to key steps.

**Start here:** [Install Blender add-on, build .blend example, and test](blender_expert/README.md).

Main entry: [excadmple_blender.py](blender_expert/excadmple_blender.py).
Generate an actual .blend lesson with [build_demo_blend.py](blender_expert/build_demo_blend.py).

The expert's mouse and native-operation display are a **nonblocking visual
reconstruction**, not a second Blender command context. The fallback
for arbitrary .blend meshes is explicitly marked reconstructed.

---

# exCADmple — Autodesk Fusion add-in · version A (History in Motion style)

**Supporting Design Reasoning Through Shared CAD Models** · project overview on [`main`](https://github.com/Scaffolder666/exCADmpleFusion)

Play another designer's recorded design process inside your own Fusion design: the whole tutorial or one step at a time, with the designer's spoken reasons as audio and text. You keep modeling in your own design at any time.

> **This branch = `fusion-him` + the authoring tool.** Implemented and covered by automated tests on a stubbed Fusion API; **not yet tested in Fusion Desktop** (checklist: [`docs/AUTHORING_TEST.md`](docs/AUTHORING_TEST.md)).

## Authoring tool: prepare a tutorial while you design

Toolbar → **exCADmple: Author tutorial** opens the "exCADmple · Author" panel.

1. **Record.** Press **Record**, model as usual and say why you do what you do, then press **Stop**. The panel records your voice (saved as `voice.wav`), and the add-in logs when each Timeline feature appears. If the panel cannot use the microphone, your modeling is still logged; import a recording made with another app afterwards.
2. **Transcript.** **Import** an `.srt` / `.vtt` / `.json` transcript, or press **Transcribe** to run `tools/transcribe.py` locally (`pip install faster-whisper`). Each sentence goes to the step it was said in.
3. **Group by reasoning.** At first each sketch goes with the feature made from it. Then you can:
   - **merge** neighbouring steps when one reason covers several operations; they play one after another;
   - **✂ split** a step between two features;
   - move a sentence to the previous or next step;
   - edit titles and the "Why" text, and listen to a step's slice of the recording.
4. **Preview** plays the tutorial in the player, in your own viewport.
5. **Save into .f3d…** writes the tutorial into the design itself (Fusion attributes, group `exCADmple`) and exports one `.f3d`, with the recording beside it. Share the `.f3d` (and the recording); the player's **+ Import** opens it directly. Reopening the design in the authoring panel continues where you left off.

The geometry and Timeline are never changed; only the `exCADmple` attributes are written, on Save or Preview.
Code: `core/tutorial/authoring_draft.py` (grouping and edits), `core/authoring_fusion.py` (Fusion side), `ui/author/` (panel).

## How version A works

- **Two separate histories, one viewport.** The designer's `.f3d` is opened as its own document (a copy that is never saved), with its real Feature Timeline. It is drawn into *your* viewport beside your model as Custom Graphics. Your Design stays the active, editable document, and nothing is added to your Timeline.
- **History in Motion playback.** The reference Timeline is rolled to each feature, and features with a parameter (extrude, revolve, fillet, chamfer, shell, hole, pattern, …) grow for real: Fusion recomputes the parameter from about 0 to its value. A few operations without a usable parameter (mirror, move, combine, …) use a short illustrative motion, which the panel labels as illustrative.
- **What you see per step.** The model before the step is translucent white with a dark outline. The new or changed faces are teal; the inputs (profile, edges) are blue.
- **Player panel (right).** Play, pause, step back and forward, replay, overall progress, speed and auto-focus. A vertical list of steps shows each step's transcript, audio and tools.
- **Tools.** The tools of each step are pinned to an "exCADmple" panel in the toolbar. A small "exCADmple · Tool" window on the left shows the current tool; **Use** starts it in your design.
- **Filter by geometry.** Select a face, edge or vertex in the reference document's tab to play only the steps that made it.

## Install

1. Download this branch as ZIP and unzip it; keep the `exCADmpleFusion` folder whole.
2. `config.json` must say `"layout": "reference"` (the default on this branch).
3. In Fusion: open or create a **Design**, then **Utilities → Scripts and Add-Ins → Add-Ins → +**, choose the folder and **Run**.

## Load a tutorial

- **+ Import** a JSON file that sits next to its `.f3d` (`"format": "excadmple-pair"`). With `"auto_generate": true`, one step per Timeline feature is generated, with a stand-in reason per step, and saved as an editable `*.generated.json`. See [`docs/JSON_F3D_PAIR.md`](docs/JSON_F3D_PAIR.md).
- `.excadmple` packages are still supported.
- `tools/fusion_demo` is a Fusion script that builds a small test model (Sketch → Extrude → Fillet → Sketch → Extrude → Mirror) and its tutorial.

## Diagnostics and tests

- Every start of the add-in writes `logs/latest.log` (Fusion version, the loaded tutorial, how each feature was played, slow frames, errors). Send it after a test run.
- Fusion Desktop checklist: [`docs/SAME_VIEWPORT_TEST.md`](docs/SAME_VIEWPORT_TEST.md).
- Automated tests run on a stubbed Fusion API (they check the add-in's logic, not Fusion's geometry):

```bash
python -m unittest discover -s tests -v
node tests/test_him_frame_clock.js && node tests/test_reference_scrubbing.js
```

## Code map

```text
exCADmpleFusion.py                 entry point: panels, playback commands, save safety, diagnostics
config.json                        layout: reference (version A) or overlay (version B)
core/playback/him_reference.py     the reference session: opens the .f3d copy, plays and filters it
core/playback/same_viewport.py     draws the reference into your viewport
core/playback/him_fusion.py, him_motion.py, him_filter.py   HiM parameter animation and filtering
core/playback/fast_motion.py, manipulator.py                illustrative motion, arrows and values
core/playback/tool_guide.py        the step's Fusion tools (toolbar panel, tool window)
core/tutorial/                     tutorial files: packages.py, example_pair.py (JSON + .f3d)
core/diagnostics.py                logs/latest.log
ui/reference/                      player panel;  ui/tool/  tool window
tools/                             helper scripts (test model, packaging, transcription)
```

## Branches

| Branch | What it holds |
|---|---|
| [`main`](https://github.com/Scaffolder666/exCADmpleFusion) | Project overview (this research goal, no code) |
| [`fusion-him`](https://github.com/Scaffolder666/exCADmpleFusion/tree/fusion-him) | **Fusion add-in, version A** (History in Motion style, same viewport). Stable version used for demos. |
| [`authoring-tool`](https://github.com/Scaffolder666/exCADmpleFusion/tree/authoring-tool) | `fusion-him` + the authoring tool: record while modeling, group features into reasoning steps, save the tutorial inside the `.f3d` |
| [`geometry-why`](https://github.com/Scaffolder666/exCADmpleFusion/tree/geometry-why) | `fusion-him` + "Ask why": click the reference model to see the steps behind it |
| [`fusion`](https://github.com/Scaffolder666/exCADmpleFusion/tree/fusion) | Fusion add-in, version B (tutorial overlaid on the Fusion canvas), with the earlier command-line authoring workflow |
| [`authoring-plan`](https://github.com/Scaffolder666/exCADmpleFusion/tree/authoring-plan) | Earlier design notes for authoring (superseded by `authoring-tool`) |

*History in Motion*: Veuskens et al., SCF 2023 ([DOI](https://doi.org/10.1145/3623263.3623358)).

</details>
