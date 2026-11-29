# exCAMple — from shared STEP models to interactive Blender tutorials

## Research intent

Two interfaces, with a clean separation:

1. Tutorial Studio: browse a persistent library of models, drop a STEP/STP file
   (or browse), optionally add design context, generate a tutorial, optionally
   review/edit selected teaching notes, and launch an available tutorial.
2. Tutorial Player: existing HiM-inspired feature history, play/pause/previous/
   next/repeat, Watch/Follow, native 3D viewport with demonstrated geometry,
   tool cues, selection and concise explanations. No authoring controls here.

## Generation contract

A neutral STEP model supplies final geometry, not necessarily original
construction history. The system proposes a reproducible Blender-native
modeling strategy. It must not label inferred rationale as the original
designer's intent. Optional user context can improve the strategy.
A useful tutorial may use more than one native operation per meaningful
design step. Only important tool or design decisions require explanations.

A generation pipeline must:
- parse actual STEP B-rep geometry (OpenCASCADE/CadQuery), preserve source and units;
- infer primitives, curves, surfaces, features and relationships; choose a native
  Blender workflow suitable for novices;
- compile a restricted, typed operation sequence on a clean reference scene
  with actual bpy.ops, including initial primitives and geometry selection;
- validate resulting geometry against the source (dimensions, topology/shape
  similarity, task-specific tolerance); iterate on failures or mark unsupported;
- compile timeline events and spatial instructions, including optional tool
  highlighting, operation parameters, checkpoints and short teaching notes;
- allow optional teacher review before publishing, without requiring it for
  already-validated tutorials.

## Current branch status (source implementation, not desktop-tested)

The first interface is now implemented in Puree:
- persistent local library and built-in playable Phone stand example;
- native Blender FileHandler for STEP/STP drops when Studio is open, plus file
  picker for STEP or existing validated native lesson JSON;
- optional context saved with the model;
- actual CadQuery B-rep analysis and tessellated SVG preview in a separate
  process; no cloud call on drop;
- configurable OpenAI-compatible chat-completions endpoint for an optional
  AI tutorial *draft*, when Generate is explicitly clicked;
- optional teacher edit of one draft step's title and teaching note;
- Play opens the existing native Player for known lesson JSON; closing a
  Player opened from Studio returns to the library.

Important: the existing native compiler still assumes the phone-stand
starter mesh and a limited operator/selector vocabulary. A generated draft is
not accepted as a playable lesson. It is marked draft and remains in the
library. General native reconstruction, geometric validation, author approval/
publishing, actual toolbar widget highlighting and broad STEP/assembly
coverage are not implemented. No arbitrary generated Python is executed.
A ready imported JSON is schema-checked, but its native compilation can still
fail at playback. STEP analysis is not a claim of accurate reconstruction.

## Local setup

Build the Puree extension as described in README.md. The Studio opens via
Blender's N-panel > exCADmple > Open Tutorial Studio.

For actual STEP analysis, install CadQuery in an external Python environment
that supports your platform (not Blender's bundled interpreter). Example:

    python3 -m venv ~/.excam-step
    ~/.excam-step/bin/python -m pip install cadquery

Launch Blender with EXCAM_STEP_PYTHON pointing to that environment's python.
For AI generation, also configure EXCAM_AI_ENDPOINT (full HTTPS
chat-completions URL or a loopback HTTP server), EXCAM_AI_MODEL, and if needed
EXCAM_AI_API_KEY in the Blender process environment. No keys are written to
the repository. The Generate action sends the derived geometry summary and
optional context to the configured service; source STEP bytes remain local.
No provider is selected or configured automatically.

Data is saved in Blender user CONFIG/excadmple/tutorial_library. The original
source is copied there, not altered. Geometry/preview/draft results are
retained alongside each model. Thumbnail asset caching and native drag/drop,
Puree layout and model endpoint compatibility require live testing.
