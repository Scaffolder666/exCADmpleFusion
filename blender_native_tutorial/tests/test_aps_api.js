const test = require('node:test');
const assert = require('node:assert/strict');
const aps = require('../tools/workflow/viewer/api/_aps');
const handler = require('../tools/workflow/viewer/api/f3d');

test('F3D upload validation rejects bad suffixes, empty files, and oversized files', () => {
  assert.throws(() => aps.validateUpload('engine.step', 12), { status: 400 });
  assert.throws(() => aps.validateUpload('engine.f3d', 0), { status: 413 });
  assert.throws(() => aps.validateUpload('engine.f3d', aps.MAX_UPLOAD_BYTES + 1), { status: 413 });
  assert.doesNotThrow(() => aps.validateUpload('engine.f3d', 12));
});

test('cloud upload reports missing credentials as a setup blocker', async () => {
  const originalId = process.env.APS_CLIENT_ID, originalSecret = process.env.APS_CLIENT_SECRET;
  delete process.env.APS_CLIENT_ID;
  delete process.env.APS_CLIENT_SECRET;
  try {
    await assert.rejects(aps.beginUpload('engine.f3d', 12), { status: 503 });
  } finally {
    if (originalId === undefined) delete process.env.APS_CLIENT_ID; else process.env.APS_CLIENT_ID = originalId;
    if (originalSecret === undefined) delete process.env.APS_CLIENT_SECRET; else process.env.APS_CLIENT_SECRET = originalSecret;
  }
});

test('API refuses cross-origin requests before invoking APS', async () => {
  const response = makeResponse();
  await handler({ method: 'POST', headers: { origin: 'https://attacker.example', host: 'studio.example' }, body: { action: 'begin' } }, response);
  assert.equal(response.statusCode, 403);
  assert.match(response.body.error, /Cross-origin/);
});

test('API gives an actionable response when APS credentials are not configured', async () => {
  const originalId = process.env.APS_CLIENT_ID, originalSecret = process.env.APS_CLIENT_SECRET;
  delete process.env.APS_CLIENT_ID;
  delete process.env.APS_CLIENT_SECRET;
  try {
    const response = makeResponse();
    await handler({ method: 'POST', headers: { host: 'studio.example' }, body: { action: 'begin', filename: 'engine.f3d', bytes: 12 } }, response);
    assert.equal(response.statusCode, 503);
    assert.match(response.body.error, /Add the APS credentials in Vercel/);
  } finally {
    if (originalId === undefined) delete process.env.APS_CLIENT_ID; else process.env.APS_CLIENT_ID = originalId;
    if (originalSecret === undefined) delete process.env.APS_CLIENT_SECRET; else process.env.APS_CLIENT_SECRET = originalSecret;
  }
});

function makeResponse() {
  return {
    statusCode: 200, headers: {}, body: null,
    setHeader(name, value) { this.headers[name] = value; return this; },
    status(code) { this.statusCode = code; return this; },
    json(body) { this.body = body; return this; },
    end() { return this; },
  };
}
