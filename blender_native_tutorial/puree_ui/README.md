# exCAMple — Fabrication-aware interactive CAD tutorials

**Current implementation: Blender-native v1.16.1** · branch `blender-puree-ui`
(historical name only; Puree is no longer a runtime dependency).

exCAMple generates interactive tutorials from STEP models and optional context,
showing how fabrication considerations influence design decisions and how those
decisions can be realized using native Blender modeling operations. Learners
can model independently beside the tutorial.

## Protected features and development rules

**Read the [Feature Contract](../FEATURE_CONTRACT.md) before editing.**
It is the authoritative current specification: F01–F20, protected interaction
behavior, module ownership, regression checklist and known limitations.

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
**exCAMple → Open Tutorial Library**. The historical directory name does not imply that Puree is used.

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

# exCAMple — Puree UI research branch

This is a real Puree integration, not a hand-painted imitation. The previous
`blender-native-interactive-tutorial` branch stays unchanged. Here, the existing
native tutorial backend is packaged alongside an independent declarative UI.

## Tutorial Studio (new entry point)

Start with **N > exCADmple > Open Tutorial Studio**. Browse existing tutorials,
drop a STEP file, add optional context, or click a ready library entry and
Play. Closing a Player launched from the library returns to Studio.

[STEP-to-tutorial architecture, setup and implementation limits](STUDIO_DESIGN.md).
The Studio supports real STEP analysis/thumbnail generation and AI draft
generation with a configured endpoint; **generated drafts are not yet
playable** because general reconstruction and geometric validation are not
implemented. Existing authored tutorial JSON and the example remain playable.

## Install / update the Studio (v1.4.0)

**GitHub Desktop branch:** `blender-puree-ui`. Fetch and pull latest.
The previously installed legacy `native_tutorial` add-on is NOT the Studio
extension, even if its linked source is updated.

1. In Blender Preferences > Add-ons, disable any old exCADmple / Native
   Blender Interactive Tutorial add-on. Close Blender.
2. Open Terminal in the repository root. Run:

   ```bash
   python3 blender_native_tutorial/puree_ui/build.py --install
   ```

   Requires Blender 5.1+, native Python 3.11+, Git and Rust/Cargo for the first
   build. Subsequent builds reuse the pinned wheels for the detected
   architecture and Blender Python ABI. If the CLI installer fails, install
   the generated ZIP from `blender_native_tutorial/puree_ui/dist/` via
   Blender Preferences > Add-ons > Install from Disk.
3. Restart Blender. In the 3D viewport press N > exCADmple > **exCAMple ·
   Studio (1.4)** > **Open Tutorial Studio**. Alternatively use F3 and search
   "Open Tutorial Studio". If only "Playback" appears, check that the
   `exCAMple Puree` extension is enabled, rather than only the legacy add-on.
   If Studio is present but disabled, read its Puree initialization error.

The installed extension is a copy, not a live link to the GitHub checkout.
Repeat the same install command after a pull. The builder will not
automatically disable other add-ons or change their settings.

## Interaction design files

- `extension/static/index.yaml`: component tree and information architecture.
- `extension/static/style.scss`: layout, visual design, hover and UI tokens.
- `extension/static/components/step_row.yaml`: reusable operation row.
- `extension/static/script.py`: events, reactive view state, drag, resize, seek.
- `extension/bridge.py`: semantic commands to the tutorial backend; main-thread
  dispatch, lifecycle and shared state.
- `../src/native_tutorial`: original lesson format, native Blender compiler,
  geometry playback, contextual reasoning, and fallback HUD.

For UI iteration, after building/installing, edit the installed extension's
static files or copy changed static files into it. Puree upstream supports
hot reload; actual hot reload in this integration is not yet verified.
To change the structure in source and rebuild, repeat the build command.

## Compact HiM-inspired player

The floating panel is intentionally restricted to Previous / Play-Pause /
Next / Repeat, Watch / Follow, a clickable feature-card history, scrubber
and speed. Each card shows its operation type, authored step name and a
feature-specific accent color; the active card is highlighted. The number
changes to a completion mark when operation evidence is observed. Next skips
a waiting step; Play can manually resume. There is no Freeform switch:
pause or stop the tutorial and continue normal Blender modeling.

Import is available from the native N-panel (Open Tutorial). Reasoning,
tool, selection and parameter information appear automatically near the
reference geometry, not as Player buttons. Final overview, opacity,
overlay, explicit apply-step and other experimental commands remain in
the backend, but are not exposed in the compact player. The legacy HUD
is retained separately for fallback and debugging.

The visual organization is inspired by Figure 1 and Section 4.3 of
Veuskens et al., History in Motion (SCF 2023),
https://doi.org/10.1145/3623263.3623358. It is not a pixel-identical clone.

## Verification / caveats

Source API inspected at the pinned upstream revision. This branch has not
been built or exercised in real Blender; native wheel availability, Metal
rendering, dynamic components, drag capture, timeline, hot reload and
coexistence with Blender modal tools need live verification. The build script
checks wheel contents and fails rather than silently using an outdated release.
The upstream LICENSE is GPL-3.0-or-later; the locally built extension declares
that license for compatibility. No existing repository license was changed.
Review licensing before distributing the combined extension.

</details>
