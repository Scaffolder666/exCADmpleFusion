# Prompt: propose a modeling plan for one CAD part

You are a CAD engineer. You are shown one solid part as
(1) four views with every face coloured and numbered, and
(2) a list of its faces: id, surface type (plane, cylinder, cone, sphere,
torus, bspline), axis or normal, radius, area, bounding box, adjacent faces.

Write how a designer would most plausibly have modeled this part, as an
ordered list of features. Use only these kinds:

- `extrude` (op `add` or `cut`): `direction_face` (a plane gives its normal, a
  cylinder its axis); `from_face`, `to_face` (planes across the direction, the
  start and end heights; leave one out to go through the whole part);
  the profile is either `profile_face` (a planar face of the part) or the
  part's cross-section at `section_at` (a plane face), half-way between the
  two planes `section_between`, or by default half-way between from and to,
  optionally limited to the boxes of `within_faces`. For a `cut`, the profile is
  the empty space inside `within_faces` at that section.
- `revolve` (op `add` or `cut`): `axis_face` (cylinder, cone or torus);
  either `profile_face` turned until it reaches the plane `to_face`, or the
  part's half-section (optionally between the planes `from_face` and
  `to_face`) turned once. `half_plane_faces` chooses where to cut the
  half-section (through those faces); several faces join their sections, for
  parts where a hole or cut-out breaks the wall in any one section.
- `cylinder` (op `add` or `cut`): `face` (a cylindrical face gives radius and
  axis); `from_face`/`to_face`, or `through: true`.
- `fillet`: `faces` (the rounded faces of the part: tori, small cylinders,
  spheres); the radius is read from the first one.

Rules:
- Never write a number. Every number is read from the faces you name.
- Name the faces each feature explains (`evidence_faces`).
- If some faces cannot be produced with these kinds, list them under
  `not_covered` with the reason (e.g. free-form blend, variable fillet).
- Prefer the order a designer uses: main body, then added bosses, then cuts
  (holes, pockets), then fillets.

Answer with JSON only:
{"part": "...", "intent": "one sentence: the design logic",
 "features": [{"name": "...", "kind": "...", "op": "add", ..., "evidence_faces": [...]}],
 "not_covered": [{"faces": [...], "why": "..."}]}
