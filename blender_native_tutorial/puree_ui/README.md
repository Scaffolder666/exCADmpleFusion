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
