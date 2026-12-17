const test = require('node:test');
const assert = require('node:assert');
const plan = require('../api/plan.js');

test('the AI plan keeps only face ids, known kinds and allowed keys', () => {
  const out = plan.clean({ intent: 'a ring', features: [
    { name: 'Turn the ring', kind: 'revolve', op: 'add', axis_face: 3, half_plane_face: 1, radius: 12, evidence_faces: [3, 99] },
    { name: 'Hole', kind: 'cylinder', op: 'cut', face: 2, through: true, depth_mm: 5 },
    { name: 'Round', kind: 'fillet', op: 'add', faces: [4] }],
    not_covered: [{ faces: [0, 50], why: 'free-form' }] }, 5);
  assert.deepStrictEqual(Object.keys(out.features[0]).sort(), ['axis_face', 'evidence_faces', 'half_plane_face', 'kind', 'name', 'op', 'why']);
  assert.deepStrictEqual(out.features[0].evidence_faces, [3]);
  assert.strictEqual(out.features[1].through, true);
  assert.strictEqual(out.features[1].depth_mm, undefined);
  assert.strictEqual(out.features[2].op, undefined);
  assert.deepStrictEqual(out.not_covered[0].faces, [0]);
});

test('the AI plan is refused for unknown kinds, bad face ids or missing required faces', () => {
  assert.throws(() => plan.clean({ features: [{ kind: 'python', code: 'x' }] }, 5), /Unknown kind/);
  assert.throws(() => plan.clean({ features: [{ kind: 'cylinder', face: 7 }] }, 5), /Bad face id/);
  assert.throws(() => plan.clean({ features: [{ kind: 'extrude', op: 'add' }] }, 5), /needs direction_face/);
  // one bad feature among good ones is dropped and reported, not fatal
  const mixed = plan.clean({ features: [{ name: 'Body', kind: 'revolve', axis_face: 1 }, { name: 'Pad', kind: 'extrude', op: 'add' }] }, 5);
  assert.strictEqual(mixed.features.length, 1);
  assert.deepStrictEqual(mixed.rejected, [{ name: 'Pad', why: 'extrude needs direction_face' }]);
  assert.throws(() => plan.clean({ features: [] }, 5), /Empty plan/);
});

test('the planning prompt forbids numbers and asks for the Blender way', () => {
  assert.match(plan.PROMPT, /Never write a number/);
  assert.match(plan.PROMPT, /Do not copy\s+Fusion's steps/);
  assert.match(plan.PROMPT, /not_covered/);
  // detail fallback: only what cannot be made is given, at the end, and the learner is told
  assert.match(plan.PROMPT, /one given finished\s+detail/);
});
