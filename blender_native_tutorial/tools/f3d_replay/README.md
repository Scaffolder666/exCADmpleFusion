# F3D → Blender replay

`replay.py` executes a Fusion design's real timeline as Blender operations and
checks the result against the final geometry Fusion exported.

```bash
blender -b --factory-startup --python replay.py -- extract.json out_dir [checkpoint_extract.json]
```

- `extract.json` is the website's F3D extract (Export draft on
  https://excadmplefusion.vercel.app/, produced by
  `tools/workflow/viewer/api/fusion-history-script.js` on branch
  `history-based-studio`, commit `cbc1340` or later, which records profile
  loops, sketch frames, extents, axes, planes and transforms).
- Output: `replay.json` (per step: status, what Blender did, body volumes;
  final per-body comparison), `replay_states.json` (each step's body meshes as
  Blender produced them, for step images and playback) and `replay.blend`.

Fusion's meshes are used only for comparison. Nothing is copied from them into
the replay.

## Translations

| Fusion | Blender |
|---|---|
| Sketch profile (outer loop + holes) | 2D curve, fill, convert to mesh |
| Extrude (one side, two sides, symmetric, offset start, to a parallel plane, through all) | extrude face region along the sketch normal |
| Revolve | `bmesh.ops.spin` |
| Join / Cut / Intersect, Combine | Boolean modifier (Exact) |
| Move (bodies) | mesh transform |
| Mirror (bodies), Copy/Paste body | mirrored / duplicated mesh |

A join applies to every body the tool touches and merges them into one, as
Fusion does.

## Inferred steps

The extract is read with the timeline marker at the end, because rolling the
marker back hung Autodesk's hosted Fusion engine. At the end, Fusion no longer
exposes bodies that a later step consumed, so a Move or Combine can arrive
without its input bodies. The replay then infers them from its own state
(the most recently changed body; for a Combine, the temporary bodies that touch
the target) and marks the step `inferred`. The final comparison checks the
result, but an inferred intermediate step can be wrong even when the final
body matches.

## Not supported yet

Offset faces, fillet, chamfer, shell, patterns, sweep/loft/pipe, split, face
moves (direct edits), tapered extrudes, extents to non-parallel faces, and
mirrors/patterns of features. Face and axis geometry is recorded at the end of
the timeline, so an axis on a body that a later step moved is rejected.

## Results (2026-12-17)

Four small models, extracted on the website and replayed in Blender 5.3
(headless). "Match" = volume within 1 % and every sampled Fusion surface point
within 5 % of the body's size from the replay (in practice ≤ 0.23 mm).

| Model | Steps | Done | Inferred | Unsupported | Final bodies matched |
|---|---|---|---|---|---|
| Bearing | 6 | 6 | 0 | 0 | 1 / 1 (volume error 0.04 %) |
| Motor coupling | 7 | 7 | 0 | 0 | 1 / 1 (0.06 %) |
| Leveler | 2 | 2 | 0 | 0 | 1 / 1 (0.11 %) |
| fusion.f3d (small engine) | 60 | 35 | 22 | 3 | 9 / 11 |

fusion.f3d: `Body2` differs by 3.5 % in volume because two Offset Faces steps
are not translated; `Body17` is missing because its revolve axis is a face of
a body that was moved later. The models themselves are not committed (the SDRAC
files have no license).

Four more models read with the current script (rule replay, local Blender
5.3, 2026-12-17): none of their bodies matches. Sheet-metal flanges, mesh
features (face groups, mesh convert), gear teeth and fillets whose edges the
earlier steps never produced are outside the rules; these are the cases the
AI planner below is for.

| Model | Steps done / total | Final body |
|---|---|---|
| ramie (sheet metal) | 5 / 14 | missing (flanges) |
| przegub2 (sheet metal) | 9 / 16 | volume 80% off |
| bevel gear | 6 / 9 | volume 48% off |
| flexspline (mesh features) | 9 / 24 | missing |

## Replay service (for the authoring website)

`server.py` wraps `replay.py` in a small HTTP service; `Dockerfile` builds it
with Blender 5.3 on Ubuntu 24.04. The website posts the extract to
`POST /replay` and receives `{report, states}`; it then shows each step's
Blender result in the hierarchy, the step notes and the 3D view. Nothing is
stored on the service.

Local test (fusion.f3d, 60 steps: about 6 s, 380 KB gzip reply):

```bash
BLENDER=/path/to/blender PORT=8765 ALLOWED_ORIGINS=http://localhost:8000 python3 server.py
# open the viewer with ?replay=http://localhost:8765
```

Deploy (Google Cloud Run). `deploy.sh` copies the tutorial package next to the
Dockerfile (`prepare_image.sh`; the service writes and proves Blender lessons for
recorded .blend files with it) and deploys with the service's settings. From Cloud
Shell, one line:

```bash
cd ~/exCADmpleFusion && git pull origin blender-puree-ui && blender_native_tutorial/tools/f3d_replay/deploy.sh
```

Optional, deploy on every push: in the Google Cloud console, Cloud Build >
Triggers > Create trigger; connect the GitHub repository; event "Push to a branch",
branch `^blender-puree-ui$`; configuration "Cloud Build configuration file",
location `blender_native_tutorial/tools/f3d_replay/cloudbuild.yaml`. The trigger's
service account needs the roles Cloud Run Admin, Service Account User, Cloud Build
Editor, Storage Admin and Artifact Registry Writer (IAM). A push then runs the same
`deploy.sh` (about 10 minutes).

The AI for hard STEP parts (`../csg_first/ai_program.py`) needs no key here. The service asks the website
(`api/cad.js` on `history-based-studio`), which uses its own `GEMINI_API_KEY`. The website answers only this service:
it checks a token that Google signs for the service's account (`CAD_CALLER` there, if the account is another one).
Limits: `CAD_MONEY` dollars for a part (0.30), `CAD_MONEY_DAY` for a day on one server (3).

Then set `window.EXCAMPLE_REPLAY_URL` in the viewer to the service URL.

## AI planner (Blender way) — `plan_exec.py`

For a body the rule replay does not match, the website asks Gemini
(`api/plan.js` on `history-based-studio`) for a Blender-style plan. The plan
names faces of the final Fusion body (the extract lists them per final body)
and never gives a number. `POST /plan` builds it here with Blender operations
(cross-section outline + extrude, half-section + spin, cylinder, Boolean,
bevel) and returns, per feature, whether it was built and the remaining
missing/extra volume, plus the faces near the largest differences. The page
sends that back for up to three attempts and keeps the best one (least volume
left over). Detail fallback (user decision, 2026-12-17): what the best plan
still cannot make becomes one last "given detail" step, the exact Boolean
difference to Fusion's body (`given.remove_mesh` / `given.add_mesh`); the
taught steps before it stay. Only when no step can be built is the whole body
given.

    blender -b --factory-startup --python plan_exec.py -- extract.json plan.json out.json

First check (bevel gear, hand-written plan): turning the half-section plus two
holes leaves 0.3% missing and 18.8% extra; the extra is the gaps between the
free-form gear teeth, which no plan kind can make. With the detail fallback the
learner is taught the turned blank and the holes, and the tooth gaps (19% of
the volume) are given as one finished step.

Live run (2026-12-17, gemini-3.8-flash through the website's api/plan, Blender
5.3 locally, up to three attempts; "given" = volume of the given detail):

| Body | Rule replay | Best AI attempt |
|---|---|---|
| fusion.f3d Body17 | missing (axis) | 1 revolve, matches (attempt 1) |
| bevel gear | 48% off | 9 steps taught, 5.5% given |
| flexspline | missing | 2 steps taught, 18% given (teeth) |
| fusion.f3d Body2 | 3.5% off | 14 steps, 76% given — worse than the rules |

gemini-2.5-flash never chose revolve on the gear (63% given). Retries did not
always improve the plan.

The website needs `GEMINI_API_KEY` in its Vercel environment
(optional `GEMINI_PLAN_MODEL`, default gemini-3.8-flash), and the service must
be redeployed with the command above so it includes `plan_exec.py`.

## Plan B: the replay as a Blender player lesson (2026-12-17)

User decision: the website's Blender replay is handed to the Blender player
as a lesson file, so what the site shows is what Blender plays.
`to_lesson.py` replays the timeline (the `Replay` class, unchanged) and keeps
each body's recipe: its sketch outlines and how each was used (extrude
vector, spin axis, add or cut), carried through Fusion's moves, copies,
mirrors, patterns and combines. Every final body the replay matched becomes
one object of a project lesson (`excadmple.native-ops.v1`) built only with
Edit Mode operations the player already teaches: one vertex, Extrude + Move
along each edge, Spin round each arc, Add Circle for round holes, Make Face,
Extrude + Move or Spin, Select Linked + Boolean Union/Difference.

    blender -b --factory-startup --python to_lesson.py -- extract.json out_dir [mm_per_unit]

`POST /replay` now also returns `lesson` and `lesson_report`; the website's
**Download Blender lesson** button saves it, and EXCAMPLE > Library > add
file opens it.

fusion.f3d (local, compiled with the player's own compiler, compared with
the Fusion meshes): 125 steps, 9 of 11 bodies, all within 0.11 mm; compiled
lesson 7.5 MB. Steps are whole tool uses: a plate is Scale + Bevel Vertices,
a round hole is Add Circle, a body that equals one already built is an
Alt+D copy (Body7, Body8 = Body6). Not written: Body2 (its replay differs:
Offset Faces is not translated) and Body17 (revolve axis). Joined or cut
pieces reach 0.02 mm past their end faces, because the EXACT Boolean is
unreliable on coplanar faces.

Teaching text is rule-made (`content_generator` f3d-rules-v1, rules F1–F6
in the lesson): tool, shortcut and exact how-to from
`computed_lesson.mechanics`; one chapter per part (copies join the chapter
of their original) with a spoken opening and WHY beats for the first
Union, Difference and Bevel. Design reasons are not yet written (planned:
an AI step under the STEP prompt's teaching rules).

Deploy: the image needs the rule module, so copy it in first (it is
gitignored here):

    cp ../../src/native_tutorial/tutorial/generation/computed_lesson.py .

## Body names and component placement (2026-12-17)

Fusion names bodies per component, so a design such as the V8 has 31
"Body1". `qualify_bodies` (run once when a `Replay` starts) renames every
name used in more than one component to "component/name" throughout the
extract; unique names are unchanged (fusion.f3d keeps Body2, Body6, ...).
Before this, same-named bodies replaced each other and a wrong body could
be reported as the match.

Features are recorded in their component's own coordinates. `compare_final`
now places a replayed body by its occurrence transform (cm → mm) before
comparing it with Fusion's final mesh. Only checked roughly: V8's cam cover
lies within 1.06 mm of Fusion after a 19 mm move; no sub-component body of
the test files is built correctly enough to confirm it fully.

V8 after the fix: 12 of 127 bodies are built (2 match, 10 differ). The rest
are blocked by the extract (40 extrudes without a profile reference, 30
copies without their source, 20 patterns without a direction, 16
fillets/chamfers without their faces) and by untranslated features (37 Offset
Faces, Shell, Pipe, Scale, Split). Its "31 Body1 with fillets" were never
built; the name clash had hidden that.

## Blender file → tutorial (`POST /blend`)

`blend_to_player.py` is a copy of
`tools/workflow/viewer/tools/blend_to_player.py` on branch
`history-based-studio` (keep the two the same). The service runs it on an
uploaded `.blend` with `--factory-startup --disable-autoexec`, in a temporary
folder that is deleted afterwards, and returns the Studio viewer package:
each mesh object's starting mesh, then one step per modifier with where to
click and the settings that differ from a new modifier. Hand modeling done
before the file was saved is not stored in a `.blend` and is not recovered.
Checked 2026-12-18 on two CC0 files from OpenGameArt (Chandelier: Decimate,
Triangulate, Array, Edge Split; CRT TV: Array along a Curve, Shade Auto
Smooth) and on files with no modifiers (one "starting mesh" step each).
