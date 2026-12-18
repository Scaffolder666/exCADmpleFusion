# Blender file → tutorial

In Studio, choose **Upload Blender file (.blend)**. The exCAMple Blender service opens the file with automatic scripts turned off, reads it, and sends back the tutorial; the file is deleted right after and never saved or changed. Files up to 30 MB.

## Best: record while you model

A `.blend` file does not keep how a shape was modeled. Install [excample_recorder.py](../tools/excample_recorder.py) in Blender (Edit ▸ Preferences ▸ Add-ons ▸ Install from Disk), open the 3D View sidebar (N ▸ exCAMple) and press **Start recording**. Model as usual: each finished tool (Extrude, Inset, Loop Cut, Bevel, Move, Add Cube, Apply modifier…) is stored with its settings, the selection it acted on and the shape after it. Undo removes the undone step; adjusting a tool in its Adjust Last Operation panel updates that step. The recording is saved inside the `.blend` as the text `excample_recording.json` when you save the file; **Clear recording** removes it. The recorder only reads: it never changes the model, the selection or Undo.

Upload the saved file. Each recorded step becomes a tutorial step ("Keep the selection from the last step. Press I, type 200 mm and press Enter."), shown with the shape recorded after it; the modifiers still on the object follow as steps of their own. Objects modeled before recording started show their starting shape.

## Without uploading

The same result can be made on your own computer with the command below (for larger files, or to keep the file local). The Fusion upload path is unchanged.

## Make a tutorial package on your computer

1. Download [blend_to_player.py](../tools/blend_to_player.py) and save it on your computer.
2. Open Terminal and run the command below, replacing the three paths. The Blender file is opened read-only with automatic scripts disabled.

```sh
blender --background --factory-startup --disable-autoexec \
  "/path/to/model.blend" \
  --python "/path/to/blend_to_player.py" -- \
  "/path/to/tutorial-player.json"
```

On macOS, if `blender` is not on your PATH, use:

```sh
"/Applications/Blender.app/Contents/MacOS/Blender" --background --factory-startup --disable-autoexec \
  "/path/to/model.blend" \
  --python "/path/to/blend_to_player.py" -- \
  "/path/to/tutorial-player.json"
```

3. In exCAMple Studio, choose **Open draft** and select `tutorial-player.json`.

## What the package shows

- Each mesh object as its own chapter, in scene order. An object another one uses (a hidden Boolean cutter, an Array offset object) comes just before the object that uses it.
- For each object: its recorded modeling steps, or else its starting mesh (size in mm), then one step per modifier in stack order.
- Copies with the same mesh and modifier settings are taught once, with Duplicate Linked (Alt+D). More than ten objects with no shape modifier are shown together as one "Other parts" step. Simulation modifiers (Particle System, Dynamic Paint, …) are named but not taught; Advanced-panel settings get their own sentence.
- Each modifier step says where to click (Properties ▸ Modifiers ▸ Add Modifier ▸ Generate ▸ Bevel …) and which settings differ from a freshly added modifier, as the panel shows them: lengths in mm from the scene's unit scale, angles in degrees.
- Evaluated geometry after each modifier, and the saved final geometry as a reference.

Without a recording, each step is labeled as an observed modifier state. The `.blend` file does not normally retain the chronological sequence of manual mesh edits or modifiers that were applied before saving, so those steps cannot be reconstructed. Objects with no modifier stack are shown as existing geometry with that limitation stated. Geometry Nodes are identified by node-group name and node count; their internal graph is not translated into editable instructions. The exporter does not run Python stored in the file, modify the source file, or claim to have replayed the original modeling actions.

The generated JSON stays on your computer until you choose it in the Studio. Its meshes are loaded in the browser and are not sent to APS.
