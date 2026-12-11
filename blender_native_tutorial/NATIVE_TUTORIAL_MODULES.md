# EXCAMPLE tutorial package architecture

## Goal: one tutorial loading boundary

The goal is to keep tutorial-specific code behind one package API. The Blender add-on should be a thin host: register one entry point, and when the participant opens the tutorial experience, call `native_tutorial.tutorial.load_tutorial(...)`. Tutorial generation, loading, playback, teaching modules, and their visuals then live inside that package. A future Blender-independent viewer could call the same tutorial API with a different host adapter.

This does **not** mean every application concern belongs in a teaching step module. Blender registration, OS file pickers, credentials, and generic platform services stay in the host layer. Tutorial-specific code that currently sits in those files should move behind the tutorial package API.

## Target structure

```text
src/native_tutorial/
  __init__.py                    # Blender add-on metadata and lazy register/unregister facade
  tutorial/
    __init__.py                  # public boundary: load_tutorial, run_generation_worker
    registry.py                  # tutorial IDs and manifests
    loader.py                    # resolve one tutorial ID, load its content/modules, validate
    engine.py                    # stable compatibility API re-exporting schema and timeline
    schema.py                    # lesson formats, validation and content delegation
    timeline.py                  # operation stages, turn bounds and playback timing
    tool_catalog.py/json         # Blender-verified modeling tools used by lesson validation and generation
    schema.py                    # lesson, decision, step, selector and check contracts
    generation/
      worker.py                  # STEP/model analysis, prompts, AI drafting, illustration generation
      model_readers.py           # STEP/IGES/FreeCAD/Blender upload readers
      blend_reader.py           # isolated Blender subprocess script for .blend input
      key_geometry.py            # fabrication-relevant measurements tied to steps
      computed_lesson.py         # join computed geometry with teaching content
      decompose.py               # STEP geometry into ordered lesson operations
    storage/
      library.py                 # tutorial library files/index; Blender user-config adapter
    modules/
      orientation/{content,presenter,visuals}.py
      design_goal/{content,logic,presenter,visuals}.py
      target_selection/{content,logic,presenter,visuals}.py
      modeling_action/{content,actions,presenter,visuals}.py
      verification_recovery/{content,logic,presenter,visuals}.py
    visuals/
      cues.py                    # shared, Blender-independent semantic cue objects
    compiler/
      native_compiler.py         # compile authorized Blender operations in isolation
      compiler_cli.py            # subprocess entry point
    runtime/
      controller.py              # playback state, timeline and turn orchestration
      session.py                 # one loaded tutorial's state and lifecycle
      blender_adapter.py         # Blender API reads, timers, operators and event bridge
      teacher.py                 # reference model, voice and gesture state
      compilation.py             # isolated Blender compiler process and cache lifecycle
      camera.py                  # focus policy and animation
      blender_look.py            # Blender control vocabulary and locations
      viewport_hud.py            # shared tutorial player layout and hit testing
    content/
      phone_stand/
        manifest.json            # module list, lesson metadata and entry point
        lesson.json              # authored geometry operations and design decisions
        visuals/                 # diagrams used only by the Phone Stand tutorial
```

Each teaching module has the same responsibilities: `content.py` owns concise participant/teacher language; `logic.py` decides what is required or recognized; `presenter.py` builds a view model; `visuals.py` describes that module's visual cues. `actions.py` holds modeling-action decomposition where needed. `visuals/cues.py` owns reusable, Blender-independent cue data; the Blender coordinator still renders those cues.

## Target load flow

1. Importing the add-on package provides metadata without loading Blender player or generation code; Blender calls `register()` to install the runtime adapter.
2. Opening the tutorial experience calls `tutorial.load_tutorial('phone_stand')`.
3. The loader reads the selected manifest, validates the lesson, and returns its content and declared teaching modules as a loaded-tutorial record.
4. The runtime asks the modules for presenters' view models; the Blender adapter renders their shared and module-specific cues.
5. The external worker entry point calls `tutorial.run_generation_worker(...)`; its model readers, geometry decomposition, teaching prompts and merge logic live in `tutorial/generation/`. The generated lesson is then loaded through `tutorial.load_tutorial(...)`.

This gives the participant-facing plug-in one loading path. It also gives us a clean boundary for loading only the needed tutorial content, while the shared module implementations are reused.

Current status: the public API resolves and validates lessons, imports the module list from the manifest, and exposes the out-of-process generation worker. Lesson content, module logic/presenters/cues, geometry generation, readers, compiler, storage and playback helpers live under `tutorial/`. The root add-on package is a lazy registration facade. Playback now consumes the orientation, design-goal, target-selection and modeling-action presenters. Shared low-level GPU/font primitives live in `tutorial/visuals/blender_draw.py`; the event coordinator, high-level card layout and draw-handler lifecycle remain in `tutorial/runtime/blender_adapter.py` and are still the largest cleanup area.

## Mapping the current code to that structure

| Current code | Destination | Status |
|---|---|---|
| `src/native_tutorial/tutorial/__init__.py`, `loader.py`, `registry.py` | Public `tutorial.load_tutorial(...)` boundary | Implemented; resolves a built-in ID or external lesson path, validates it, and imports only the manifest's declared modules |
| `src/native_tutorial/tutorial/content/phone_stand/` | `tutorial/content/phone_stand/` | Implemented; manifest, lesson, starter mesh and Phone Stand diagrams live together |
| `src/native_tutorial/tutorial/tool_catalog.py`, `tool_catalog.json` | `tutorial/tool_catalog.*` | Implemented; verified tool discovery and its catalog now live inside the tutorial package; old script path forwards to it |
| `src/native_tutorial/tutorial/modules/orientation/` | `tutorial/modules/orientation/` | Opening content, presenter and model/part cue builders |
| `src/native_tutorial/tutorial/modules/design_goal/` | `tutorial/modules/design_goal/` | Chapter content, decision logic, presenter and feature cue builders |
| `src/native_tutorial/tutorial/modules/target_selection/` | `tutorial/modules/target_selection/` | Mode/target instructions, selection logic, presenter and selection cue builders |
| `src/native_tutorial/tutorial/modules/modeling_action/` | `tutorial/modules/modeling_action/` | Atomic action content, action decomposition, presenter and control cue builders |
| `src/native_tutorial/tutorial/modules/verification_recovery/` | `tutorial/modules/verification_recovery/` | Success/recovery content, geometry checks, presenter and result cues |
| `src/native_tutorial/tutorial/visuals/cues.py` | Shared cue vocabulary | Blender-independent objects consumed by module cue builders |
| `src/native_tutorial/tutorial/engine.py`, `schema.py`, `timeline.py` | Tutorial engine API | Implemented; schema and timeline are separate modules; `engine.py` keeps the combined API for current callers |
| `src/native_tutorial/__init__.py` | Add-on metadata and `register/unregister` forwarding | Lightweight facade; imports the Blender adapter only when registration is requested |
| root `engine.py`, `op_actions.py`, `turn_check.py` | Compatibility entry points | Root facades remain for existing imports and `runpy`; action/check facades defer loading |
| `teacher.py`, `camera.py`, `blender_look.py`, `viewport_hud.py`, `adapt.py`, `guidance.py`, `teaching.py`, `attention.py` | `tutorial/runtime/` | Moved; old root-level files are compatibility facades for existing imports and direct `runpy` tools |
| `src/native_tutorial/tutorial/runtime/blender_adapter.py` | Blender event coordination, high-level overlay layout, HUD input and playback integration | Moved under the tutorial package; uses loaded presenters and shared draw primitives; compile process/cache lifecycle now lives in `runtime/compilation.py`; event/controller/layout responsibilities remain to be split |
| `src/native_tutorial/tutorial/runtime/compilation.py` | Isolated Blender compiler lifecycle | Implemented; owns cache fingerprinting, background process startup and result polling |
| `src/native_tutorial/tutorial/visuals/blender_draw.py` | Shared Blender GPU/font primitives | Implemented; runtime drawing functions delegate here |
| `puree_ui/extension/step_worker.py` | `tutorial.run_generation_worker(...)` | Thin external-process compatibility entry point |
| `puree_ui/extension/computed_lesson.py`, `decompose.py`, `key_geometry.py`, `model_readers.py`, `blend_reader.py` | `tutorial/generation/` | Implementations moved; extension paths are compatibility wrappers |
| `src/native_tutorial/tutorial/compiler/` | Native compiler plus `compiler_cli.py` subprocess entry | Implementation and entry point now live inside the tutorial package |
| `src/native_tutorial/compiler_cli.py` | Compatibility entry point | Delegates to `tutorial.compiler.compiler_cli` |
| `src/native_tutorial/tutorial/storage/library.py` | Tutorial library persistence | Moved behind the tutorial package; Blender user-config path is isolated in this adapter |
| `puree_ui/extension/studio_store.py` | Compatibility facade | Existing Studio callers continue to use the package storage adapter |
| `puree_ui/extension/native_extension.py` | Host add-on entry point | Keep thin; it should call the tutorial API rather than own tutorial behavior |

So the architecture accounts for the tutorial-specific files and identifies which parts remain host adapters. Lesson loading and generation now have one package boundary. The add-on root is a small registration facade; remaining cleanup is splitting event routing and high-level overlay layout out of the large Blender coordinator, then removing compatibility facades when callers no longer need them.

## Teaching-module responsibilities

### Current file contract

| Folder | Files and responsibility |
|---|---|
| `tutorial/modules/orientation/` | `content.py`: explain Blender, EXCAMPLE and the model; `presenter.py`: opening view model; `visuals.py`: focus and part-label cues |
| `tutorial/modules/design_goal/` | `content.py`: chapter rationale and optional alternatives; `logic.py`: validate/group decisions; `presenter.py`: decision view model; `visuals.py`: feature emphasis |
| `tutorial/modules/target_selection/` | `content.py`: Edit/Face/Edge Select instructions; `logic.py`: identify targets and check selection; `presenter.py`: ordered mode/selection checklist; `visuals.py`: selection cues |
| `tutorial/modules/modeling_action/` | `content.py`: teacher/participant action lines; `actions.py`: split tools into atomic UI actions; `presenter.py`: action view model; `visuals.py`: control and parameter cues |
| `tutorial/modules/verification_recovery/` | `content.py`: success/recovery wording; `logic.py`: geometry checks and recovery state; `presenter.py`: concise status; `visuals.py`: result comparison |
| `tutorial/generation/` | `worker.py`: generation pipeline; `model_readers.py`/`blend_reader.py`: uploaded model reading; `decompose.py`: STEP operations; `key_geometry.py`: measurements; `computed_lesson.py`: merge teaching content with computed operations |
| `tutorial/runtime/` | `blender_adapter.py`: Blender events and GPU drawing; `teacher.py`, `camera.py`, `viewport_hud.py`, `blender_look.py`, `teaching.py`, `guidance.py`, `attention.py`, `adapt.py`: playback, view, cue and adaptation services |
| `tutorial/storage/` | `library.py`: saved tutorial list, imported files and user-config storage |
| `tutorial/content/phone_stand/` | `manifest.json`: selected module set; `lesson.json`: authored steps/decisions; `starter.py`: editable practice mesh; `visuals/`: tutorial-specific diagrams |
| `tutorial/tool_catalog.py` / `tool_catalog.json` | Blender-verified operation descriptions used by shared tutorial validation and generation |

Across the five teaching modules, one contract applies: content owns words and alternatives, logic owns decisions/checks, presenter creates display-ready data, and visuals chooses semantic cues. Shared cue vocabulary stays in `tutorial/visuals/cues.py`; Blender rendering stays in the runtime adapter.

| Module | Required questions | Examples of its own visual cues |
|---|---|---|
| `orientation` | What is Blender? What is EXCAMPLE? What object and named parts are on screen? | Zoom to the model; label base, rear support, front lip and cable notch |
| `design_goal` | What should this feature do? Why? Could another design choice also work? | Highlight the affected part; show rationale or valid alternatives next to it |
| `target_selection` | Which mode? Vertex, edge or face? Which exact target? How can a missed/wrong selection be fixed? | Frame Blender's real mode/select controls and pulse the intended geometry |
| `modeling_action` | Which tool/action? What does the participant click, drag, set or confirm? | Point to the real toolbar, handles and Adjust Last Operation fields |
| `verification_recovery` | What counts as progress or success? What can the participant try next? | Compare intended/result geometry; show concise progress and replay/recovery affordance |

Adaptive levels may shorten already-known low-level actions, but they must not suppress a required mode or target-selection prerequisite. Design alternatives should be represented as valid branches/criteria, not accepted only when they match the teacher's exact mesh. Transfer to an unfamiliar task requires its own task and assessment; the phone-stand walkthrough does not measure it.

## Immediate user-facing clarifications already made

- The tutorial opening says Blender is the 3D workspace and EXCAMPLE is the tutorial layer. The built-in phone-stand description names its base, rear support, front lip and cable notch.
- The overlay identifies itself as EXCAMPLE; the lesson list no longer repeats tool names as chips.
- The Boolean lesson says the cutter is a disconnected mesh part inside the same Blender object in Edit Mode. The selected cube is the cutter; the unselected stand is the target for Difference.
- Target-selection matching fits each axis independently to the reference bounds, reducing drift when the participant's model proportions differ.

The Blender adapter now reads the opening text/focus cue from the orientation presenter, the ordered mode/target checklist and its semantic cues from target selection, operation text/anchors from modeling action, and authored fallback rationale from design goal. The shared draw module contains only low-level drawing primitives; module-level zoom/part labels and design-goal callouts are not yet rendered as geometry-anchored overlays. The verification/recovery presenter also still needs to be connected to the participant-facing result card.

Blender desktop verification remains outstanding for the interaction failures reported in the pilot: face/edge-mode prompts and selection detection, the Bevel Adjust Last Operation (F9) hint, and the Boolean cutter/target flow. When that live check is run, save screenshots of the opening, one face-selection turn, the Bevel parameter panel, the Boolean setup/result, and the final model with the test notes so the visual evidence is reviewable alongside the code change.
