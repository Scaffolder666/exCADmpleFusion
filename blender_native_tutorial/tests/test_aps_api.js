const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const aps = require('../tools/workflow/viewer/api/_aps');
const { script: fusionScript } = require('../tools/workflow/viewer/api/fusion-history-script');
const handler = require('../tools/workflow/viewer/api/f3d');

test('Fusion Automation script uses service API imports and typed mesh arrays', () => {
  assert.match(fusionScript, /@adsk\/fusion\/automation/);
  assert.match(fusionScript, /Array\.from\(mesh\.nodeCoordinatesAsDouble\) as number\[\]/);
  assert.match(fusionScript, /designProduct as adsk\.fusion\.Design/);
  assert.match(fusionScript, /TriangleMeshQualityOptions\.NormalQualityTriangleMesh/);
  // The final answer-key meshes are finer (0.02 mm) within a vertex budget.
  assert.match(fusionScript, /const fine = !solidsOnly && library\._fineBudget > 0;\n\s*if \(fine\) safe\(\(\) => \{ calculator\.surfaceTolerance = 0\.002;/);
  assert.match(fusionScript, /Math\.ceil\(timeline\.count \/ 8\)/);
  assert.match(fusionScript, /progress\("rolling marker to " \+ \(i \+ 1\)\);\n\s*timeline\.markerPosition = i \+ 1;/);
  assert.match(fusionScript, /geometry_checkpoint_count/);
  assert.match(fusionScript, /taskParameters\.mode === "history"/);
  assert.match(fusionScript, /capture_mode: historyOnly \? "history-only"/);
  assert.match(fusionScript, /historyOnly \? \{ meshes: \[\], errors: \[\] \} : safe\(\(\) => meshSnapshot/);
  // Rolling the marker back can hang Fusion: the full history is written before any rollback.
  assert.ok(fusionScript.indexOf('writeOutput(checkpoints.length ? checkpoints[0] : null)') < fusionScript.indexOf('timeline.markerPosition = i + 1'),
    'complete history is written before the first marker rollback');
  // Autodesk uploads nothing after its 900 s limit, so the script must stop itself first.
  assert.match(fusionScript, /HISTORY_BUDGET_MS = 720 \* 1000/);
  assert.match(fusionScript, /time_budget_reached/);
  assert.ok(fusionScript.indexOf('capturing final geometry') < fusionScript.indexOf('for (let i = 0; i < timeline.count; i++)'),
    'final geometry is captured before the timeline walk');
  // A hung Fusion call cannot be interrupted; a partial file is written as the walk goes.
  assert.match(fusionScript, /extraction_complete: pendingCheckpoint === null, history_complete: stopped === null/);
  assert.match(fusionScript, /writeOutput\(k \+ 1 < checkpoints\.length \? checkpoints\[k \+ 1\] : null\)/);
  assert.match(fusionScript, /const state = meshSnapshot\(design, library, true\)/);
  // Intermediate checkpoints (marker rollback) are opt-in because they hung Fusion.
  assert.match(fusionScript, /const captureCheckpoints = !historyOnly && taskParameters\.checkpoints === true/);
  assert.match(fusionScript, /if \(captureCheckpoints && \(i === 0/);
  assert.match(fusionScript, /extraction failed: /);
  // Direct-modeling designs have no timeline; report final geometry instead of failing.
  assert.match(fusionScript, /const parametric = safe\(\(\) => design\.timeline\.count >= 0, false\) === true/);
  assert.match(fusionScript, /solidsOnly && safe\(\(\) => body\.isSolid, true\) === false/);
  assert.match(fusionScript, /\(entity as any\)\.parentComponent/);
  assert.match(fusionScript, /writeFileSync\("history\.extract\.json", JSON\.stringify\(data\)\)/);
  assert.doesNotMatch(fusionScript, /Design\.cast/);  // Inputs consumed by later steps are re-read with the marker just before the
  // feature, only for features that lack them, after the history is saved.
  assert.match(fusionScript, /const repairInputs = parametric && taskParameters\.repair !== false/);
  assert.match(fusionScript, /item\.rollTo\(true\)/);
  assert.ok(fusionScript.indexOf('writeOutput(checkpoints.length ? checkpoints[0] : null);\n  progress("history written') < fusionScript.indexOf('item.rollTo(true)'),
    'complete history is written before any re-read');
  assert.ok(fusionScript.indexOf('item.rollTo(true)') < fusionScript.indexOf('timeline.markerPosition = i + 1'),
    're-reads run before the opt-in checkpoints');
  assert.match(fusionScript, /REPAIR_BUDGET_MS = 660 \* 1000/);
  assert.match(fusionScript, /\} finally \{\n\s*timeline\.markerPosition = timeline\.count;/);
  assert.match(fusionScript, /if \(emptyValue\(g\[key\]\) && !emptyValue\(fresh\[key\]\)\)/);
});

test('the script sent to Autodesk stays under the size that was accepted', () => {
  const { compactScript, SCRIPT_LIMIT } = require('../tools/workflow/viewer/api/fusion-history-script');
  const sent = compactScript(fusionScript);
  assert.ok(JSON.stringify(sent).length < SCRIPT_LIMIT, 'compacted script is ' + JSON.stringify(sent).length + ' characters');
  assert.doesNotMatch(sent, /^\s*\/\//m);
  assert.match(fs.readFileSync(require.resolve('../tools/workflow/viewer/api/_aps.js'), 'utf8'), /const taskScript = compactScript\(fullScript\);/);
});

// Fusion type-checks the script before running it and fails the job on a
// type error (seen: "main.ts (213,65): Type 'unknown' cannot be used as an
// index type"). Checked here with tsc in non-strict mode when tsc exists.
test('the sent script has no TypeScript errors besides the stubbed adsk namespace', (t) => {
  const { execFileSync } = require('node:child_process');
  const os = require('node:os'), path = require('node:path');
  try { execFileSync('tsc', ['--version'], { stdio: 'ignore' }); } catch { t.skip('tsc not installed'); return; }
  const { compactScript } = require('../tools/workflow/viewer/api/fusion-history-script');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fhs-'));
  fs.writeFileSync(path.join(dir, 'main.ts'), compactScript(fusionScript));
  fs.writeFileSync(path.join(dir, 'stubs.d.ts'), 'declare module "@adsk/fusion/automation" { export const adsk: any; }\ndeclare module "fs" { export function writeFileSync(p: string, d: string): void; }\n');
  let out = '';
  try { execFileSync('tsc', ['--noEmit', '--strict', 'false', '--target', 'es2022', '--module', 'es2022', '--moduleResolution', 'bundler', 'main.ts', 'stubs.d.ts'], { cwd: dir, encoding: 'utf8' }); }
  catch (error) { out = String(error.stdout || ''); }
  const errors = out.split('\n').filter(line => /error TS/.test(line) && !/TS2503: Cannot find namespace 'adsk'/.test(line));
  assert.deepEqual(errors, []);
});

test('viewer uses one F3D action and captures bounded geometry for the V8 benchmark', () => {
  const viewer = fs.readFileSync(require.resolve('../tools/workflow/viewer/index.html'), 'utf8');
  assert.match(viewer, /Generate Note from F3D/);
  assert.doesNotMatch(viewer, /Capture geometry \(optional\)/);
  assert.match(viewer, /f061e7936606e73b1824abbfcdfa65f8382b330a08ee87c170bf297c976a4e2b/);
  assert.match(viewer, /Verified · 567 timeline items/);
  assert.match(viewer, /latest 8-checkpoint run unverified/);
  assert.match(viewer, /marker counts are not used as timeline counts/);
  assert.match(viewer, /generateNote\(f,'full'\)/);
  assert.match(viewer, /async function generateNote\(file,mode='full'\)/);
  // v4: extracts now carry inputs re-read before each feature; older cached ones do not.
  assert.match(viewer, /return 'v4:'\+mode\+'/);
});

test('a failed Autodesk job with an uploaded partial file is returned as partial', () => {
  const api = fs.readFileSync(require.resolve('../tools/workflow/viewer/api/_aps.js'), 'utf8');
  assert.match(api, /status: 'partial', autodeskStatus: status, outputUrl: direct\.url/);
  const viewer = fs.readFileSync(require.resolve('../tools/workflow/viewer/index.html'), 'utf8');
  assert.match(viewer, /result\.status==='success'\|\|result\.status==='partial'/);
  assert.match(viewer, /intermediate geometry capture stopped at item/);
  assert.match(viewer, /extract\.source\?\.extraction_complete!==false\)await rememberDraft/);
});

test('identical final parts are grouped by shape and can be highlighted', () => {
  assert.match(fusionScript, /final_bodies: finalState\.bodies \|\| \[\]/);
  assert.match(fusionScript, /const row: any = \{ mesh: id, body: safe\(\(\) => body\.name, ""\)/);
  // final bodies list their B-rep faces (type, axis, radius, area, neighbours) for the AI planner
  assert.match(fusionScript, /row\.faces = bodyFaces\(body, library\)/);
  assert.match(fusionScript, /g\.id = i; g\.adjacent = Array\.from\(adjacent\[i\]\)/);
  const viewer = fs.readFileSync(require.resolve('../tools/workflow/viewer/index.html'), 'utf8');
  assert.match(viewer, /const parts=partGroups\(finalIds,pool,extract\.final_bodies\)/);
  assert.match(viewer, /<div class="scroll parts" id="parts" hidden><\/div>/);
  // The native video branch returns early; the parts list must be rendered there.
  assert.match(viewer, /start\+\.01,true\)\);renderParts\(\);return;\}/);
  // Run the grouping on two copies of one triangle-pair shape placed and rotated differently.
  const src = viewer.slice(viewer.indexOf('function eig3('), viewer.indexOf('let partSel=-1;'));
  const { partGroups } = new Function(src + '; return { partGroups };')();
  // A closed tetrahedron (Fusion bodies are closed), once as placed and once moved and rotated 90°.
  const quad = (o, rot) => ({ vertices: [[0,0,0],[2,0,0],[0,1,0],[0,0,1]].map(([x,y,z]) => rot ? [o[0]-y, o[1]+x, o[2]+z] : [o[0]+x, o[1]+y, o[2]+z]),
    triangles: [[0,2,1],[0,1,3],[1,2,3],[0,3,2]] });
  const lib = { a: quad([0,0,0], false), b: quad([10,5,3], true), c: { vertices: [[0,0,0],[1,0,0],[0,1,0]], triangles: [[0,1,2]] } };
  const r = partGroups(['a','b','c'], lib, [{ mesh: 'a', body: 'Bolt (1)' }, { mesh: 'b', body: 'Bolt (2)' }, { mesh: 'c', body: 'Plate' }]);
  assert.equal(r.bodies, 3);
  assert.equal(r.groups.length, 2);
  assert.equal(r.groups[0].members.length, 2);
  assert.equal(r.groups[0].label, 'Bolt');
  assert.deepEqual(r.groups[0].members.map(m => m.start), [0, 4]);
});

test('F3D hierarchy uses the NoteIt block tree with merged sections', () => {
  const viewer = fs.readFileSync(require.resolve('../tools/workflow/viewer/index.html'), 'utf8');
  assert.match(fusionScript, /record\.result_bodies = resultBodies\.map/);
  // The text-card branch is gone: F3D results draw the same SVG block tree.
  assert.doesNotMatch(viewer, /<details data-ch=/);
  assert.match(viewer, /data-nt="\$\{s\.start\},\$\{s\.end\},96,72"/);
  const src = viewer.slice(viewer.indexOf('function kindLabel('), viewer.indexOf('function meshForState('));
  const { nativeGroups } = new Function(src + '; return { nativeGroups };')();
  // Alternating one-item component runs merge; sketch + features form one section.
  const F = [];
  for (let n = 0; n < 6; n++) F.push({ kind: 'Sketch', component: n % 2 ? 'A' : 'B' }, { kind: 'ExtrudeFeature', component: n % 2 ? 'A' : 'B' });
  const g = nativeGroups(F);
  assert.equal(g.chapters.length, 1);
  assert.equal(g.chapters[0].title, 'B & A');
  assert.equal(g.units.length, 6);
  assert.equal(g.units[0].title, 'Sketch → Extrude');
  // More than 8 sections are split into parts of one chapter.
  const many = Array.from({ length: 20 }, () => [{ kind: 'Sketch', component: 'C' }, { kind: 'FilletFeature', component: 'C' }]).flat();
  const h = nativeGroups(many);
  assert.deepEqual(h.chapters.map(c => c.title), ['C · part 1 of 3', 'C · part 2 of 3', 'C · part 3 of 3']);
  assert.equal(h.units.length, 20);
});

test('F3D upload validation rejects bad suffixes, empty files, and oversized files', () => {
  assert.throws(() => aps.validateUpload('engine.step', 12), { status: 400 });
  assert.throws(() => aps.validateUpload('engine.f3d', 0), { status: 413 });
  assert.throws(() => aps.validateUpload('engine.f3d', aps.MAX_UPLOAD_BYTES + 1), { status: 413 });
  assert.doesNotThrow(() => aps.validateUpload('engine.f3d', 12));
});

test('upload session validation accepts opaque APS upload keys', () => {
  const sessionId = 'dbd3e4d8-0dd0-4ed4-8b48-c2369ab11fb3';
  assert.doesNotThrow(() => aps.validateUploadSession({
    sessionId,
    objectKey: `input-${sessionId}.f3d`,
    uploadKey: 'opaque.key+/with=padding',
  }));
  assert.throws(() => aps.validateUploadSession({
    sessionId,
    objectKey: `input-${sessionId}.f3d`,
    uploadKey: 'bad\nkey',
  }), { status: 400, message: 'Invalid APS upload key.' });
  assert.throws(() => aps.validateUploadSession({
    sessionId,
    objectKey: 'wrong-object-key.f3d',
    uploadKey: 'valid-key-123',
  }), { status: 400, message: 'Upload object key does not match the session.' });
});

test('APS report diagnostics redact signed URLs and credentials', async () => {
  const originalFetch = global.fetch;
  global.fetch = async () => new Response('Error: failed operation https://example.com/report?X-Amz-Signature=abc123&token=private', { status: 200 });
  try {
    const report = await aps.fetchAutomationReport('https://dasprod-store.s3.us-east-1.amazonaws.com/workItem/excample/name12345678/report?X-Amz-Signature=private');
    assert.match(report, /Error: failed operation/);
    assert.doesNotMatch(report, /example\.com|abc123|private/);
    assert.match(report, /URL redacted/);
  } finally {
    global.fetch = originalFetch;
  }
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

test('first upload assigns a unique APS nickname automatically', async () => {
  const originalFetch = global.fetch;
  const calls = [];
  global.fetch = async (url, init = {}) => {
    calls.push({ url: String(url), method: init.method || 'GET', body: init.body });
    if ((init.method || 'GET') === 'GET') return new Response(JSON.stringify('client-12345678'), { status: 200 });
    return new Response('', { status: 200 });
  };
  try {
    const nickname = await aps.ensureNickname('test-token', 'client-12345678');
    assert.match(nickname, /^exc12345678[a-f0-9]{8}$/);
    assert.ok(nickname.length <= 20, 'APS app nicknames must be at most 20 characters');
    assert.equal(calls[0].method, 'GET');
    assert.equal(calls[1].method, 'PATCH');
    assert.equal(JSON.parse(calls[1].body).nickname, nickname);
  } finally {
    global.fetch = originalFetch;
  }
});

test('existing APS nickname is reused without a write', async () => {
  const originalFetch = global.fetch;
  let calls = 0;
  global.fetch = async () => { calls++; return new Response(JSON.stringify('studio-nickname'), { status: 200 }); };
  try {
    assert.equal(await aps.ensureNickname('test-token', 'client-12345678'), 'studio-nickname');
    assert.equal(calls, 1);
  } finally {
    global.fetch = originalFetch;
  }
});

test('creates the Fusion extractor activity using qualified APS activity IDs', async () => {
  const originalFetch = global.fetch;
  const calls = [];
  global.fetch = async (url, init = {}) => {
    const method = init.method || 'GET';
    calls.push({ url: String(url), method, body: init.body });
    if (String(url).endsWith('/forgeapps/me')) return new Response(JSON.stringify('testnick'), { status: 200 });
    if (String(url).endsWith('/activities') && method === 'GET') return new Response(JSON.stringify({ data: [] }), { status: 200 });
    if (String(url).endsWith('/activities') && method === 'POST') return new Response(JSON.stringify({ id: 'testnick.ExcadmpleF3dExtractor+1', version: 1 }), { status: 200 });
    if (String(url).endsWith('/aliases/prod') && method === 'GET') return new Response('', { status: 404 });
    if (String(url).endsWith('/aliases') && method === 'POST') return new Response('', { status: 200 });
    throw new Error(`Unexpected APS request: ${method} ${url}`);
  };
  try {
    assert.equal(await aps.ensureActivity('test-token', 'client-12345678'), 'testnick.ExcadmpleF3dExtractor+prod');
    assert.ok(calls.some(call => call.method === 'GET' && call.url.endsWith('/activities')));
    assert.ok(calls.some(call => call.method === 'POST' && call.url.endsWith('/activities')));
    assert.ok(calls.some(call => call.method === 'POST' && call.url.endsWith('/activities/ExcadmpleF3dExtractor/aliases')));
  } finally {
    global.fetch = originalFetch;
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
    assert.match(response.body.error, /Add APS_CLIENT_ID and APS_CLIENT_SECRET to Vercel/);
  } finally {
    if (originalId === undefined) delete process.env.APS_CLIENT_ID; else process.env.APS_CLIENT_ID = originalId;
    if (originalSecret === undefined) delete process.env.APS_CLIENT_SECRET; else process.env.APS_CLIENT_SECRET = originalSecret;
  }
});

test('API reports the APS stage and upstream status for gateway errors', async () => {
  const originalBeginUpload = aps.beginUpload;
  aps.beginUpload = async () => {
    const error = new Error('upstream failure');
    error.status = 502;
    error.stage = 'Create temporary upload URL';
    error.upstreamStatus = 500;
    throw error;
  };
  try {
    const response = makeResponse();
    await handler({ method: 'POST', headers: { host: 'studio.example', 'x-forwarded-for': 'test-stage-diagnostic' }, body: { action: 'begin', filename: 'engine.f3d', bytes: 12 } }, response);
    assert.equal(response.statusCode, 502);
    assert.match(response.body.error, /Create temporary upload URL/);
    assert.match(response.body.error, /APS HTTP 500/);
  } finally {
    aps.beginUpload = originalBeginUpload;
  }
});

test('API exposes a sanitized diagnostic for unclassified gateway errors', async () => {
  const originalBeginUpload = aps.beginUpload;
  aps.beginUpload = async () => { throw new TypeError('fetch failed'); };
  try {
    const response = makeResponse();
    await handler({ method: 'POST', headers: { host: 'studio.example', 'x-forwarded-for': 'test-unclassified-diagnostic' }, body: { action: 'begin', filename: 'engine.f3d', bytes: 12 } }, response);
    assert.equal(response.statusCode, 502);
    assert.match(response.body.error, /F3D begin failed \(TypeError\): fetch failed/);
  } finally {
    aps.beginUpload = originalBeginUpload;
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


test('Fusion extraction distinguishes missing required references from marker rows and records actionable diagnostics', () => {
  assert.match(fusionScript, /function expectedReferenceFields\(kind\)/);
  assert.match(fusionScript, /missing_reference_fields: missing/);
  assert.match(fusionScript, /record\.extraction_error = String\(error\)/);
  assert.match(fusionScript, /TimelineGroup\|Snapshot\|Joint\|MotionLink\|Occurrence/);
  const viewer = fs.readFileSync(require.resolve('../tools/workflow/viewer/index.html'), 'utf8');
  assert.match(viewer, /extraction_diagnostics:/);
  assert.match(viewer, /reference_diagnostics:/);
  assert.match(viewer, /extraction_errors:/);
});
