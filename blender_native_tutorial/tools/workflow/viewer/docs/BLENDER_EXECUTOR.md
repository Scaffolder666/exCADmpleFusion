# Local Blender execution

The Studio creates a source-grounded tutorial plan. Vercel cannot run the Blender desktop application, so executing and rendering Blender operations happens in a local Blender installation. The executor accepts only a small allowlist of native operations; it never executes generated Python and never imports the Fusion final mesh as a substitute for a modeling workflow.

## Run an exported plan

1. In the Studio, load a Fusion authoring draft, select **Generate Blender draft**, then **Export Blender plan**.
2. Install Blender 4.3 or later from blender.org if it is not already available.
3. In a terminal, run:

```sh
blender --background --factory-startup \
  --python blender_native_tutorial/tools/workflow/viewer/tools/blender_executor.py \
  -- excample-blender-plan.json excample-blender-output
```

4. The output folder contains `tutorial.blend`, `screenshots/blender-NNNN.png`, `tutorial-player.json`, and `validation-report.json`.
5. Return to the Studio and use **Open draft** to load `tutorial-player.json`. The existing player then presents the captured steps, intermediate geometry, hierarchy, and Notes.

## Trust and validation

The Gemini endpoint may only propose `create_box`, `create_cylinder`, `move`, `duplicate`, or `bevel`. Each numeric length must resolve from an exact, literal Fusion parameter expression (mm, cm, m, inches, or feet) and the plan records the source feature and parameter name. Unsupported formulas, missing inputs, unknown units, unsupported operation types, or non-finite/out-of-range values remain unresolved. This is a deliberately small executable subset, not a claim that all Fusion features translate.

The executor validates syntax and actually runs each supported Blender operation, saves a `.blend`, captures a PNG and mesh state after each step, and reports failures/unresolved mappings. This confirms execution and intermediate states for the generated Blender workflow; it does not by itself prove geometric equivalence with the source CAD model. Compare the final Blender geometry to an extracted Fusion geometry checkpoint before calling it a validated reconstruction.
