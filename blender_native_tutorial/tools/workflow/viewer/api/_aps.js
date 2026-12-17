const API = 'https://developer.api.autodesk.com';
const DA = API + '/da/us-east/v3';
const MAX_UPLOAD_BYTES = 80 * 1024 * 1024;
const recentStarts = new Map();
const { randomBytes } = require('node:crypto');

function credentials() {
  const clientId = process.env.APS_CLIENT_ID;
  const clientSecret = process.env.APS_CLIENT_SECRET;
  if (!clientId || !clientSecret) {
    const error = new Error('Fusion Automation is not configured. Add APS_CLIENT_ID and APS_CLIENT_SECRET to Vercel.');
    error.status = 503;
    throw error;
  }
  return { clientId, clientSecret };
}

async function responseJson(response, label) {
  const body = await response.text();
  let parsed;
  try { parsed = body ? JSON.parse(body) : {}; } catch { parsed = { detail: body.slice(0, 1000) }; }
  if (!response.ok) {
    const error = new Error(`${label} failed (${response.status})`);
    error.status = response.status >= 500 ? 502 : response.status;
    error.stage = label;
    error.upstreamStatus = response.status;
    error.detail = parsed?.developerMessage || parsed?.message || parsed?.detail || parsed?.error || '';
    throw error;
  }
  return parsed;
}

async function token() {
  const { clientId, clientSecret } = credentials();
  const credentials64 = Buffer.from(`${clientId}:${clientSecret}`).toString('base64');
  const form = new URLSearchParams({
    grant_type: 'client_credentials',
    scope: 'code:all data:read data:write data:create bucket:create bucket:read bucket:update bucket:delete',
  });
  const response = await fetch(`${API}/authentication/v2/token`, {
    method: 'POST',
    headers: { Authorization: `Basic ${credentials64}`, 'Content-Type': 'application/x-www-form-urlencoded' },
    body: form,
  });
  const result = await responseJson(response, 'Autodesk OAuth');
  if (!result.access_token) throw new Error('Autodesk OAuth returned no access token');
  return { accessToken: result.access_token, clientId };
}

async function apsFetch(url, accessToken, init = {}, label = 'Autodesk API') {
  const response = await fetch(url, {
    ...init,
    headers: { Authorization: `Bearer ${accessToken}`, ...(init.headers || {}) },
  });
  return responseJson(response, label);
}

function bucketKey(clientId) {
  const suffix = clientId.toLowerCase().replace(/[^a-z0-9]/g, '').slice(-18);
  return `excamplef3d${suffix || 'studio'}`;
}

async function ensureBucket(accessToken, key) {
  const check = await fetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/details`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (check.ok) return;
  if (check.status !== 404) await responseJson(check, 'Check Autodesk temporary bucket');
  const created = await fetch(`${API}/oss/v2/buckets`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ bucketKey: key, policyKey: 'transient' }),
  });
  if (created.status === 409) return;
  await responseJson(created, 'Create Autodesk temporary bucket');
}

async function signedUrl(accessToken, key, objectKey, access, minutes = 10) {
  return apsFetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/objects/${encodeURIComponent(objectKey)}/signed?access=${access}`,
    accessToken,
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ minutesExpiration: minutes, singleUse: access !== 'read' }) },
    'Create temporary Autodesk file URL');
}

async function beginUpload(filename, bytes) {
  validateUpload(filename, bytes);
  const { accessToken, clientId } = await token();
  await ensureNickname(accessToken, clientId);
  const key = bucketKey(clientId);
  await ensureBucket(accessToken, key);
  const sessionId = crypto.randomUUID();
  const objectKey = `input-${sessionId}.f3d`;
  const upload = await apsFetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/objects/${encodeURIComponent(objectKey)}/signeds3upload?minutesExpiration=10&useAcceleration=false`,
    accessToken,
    { method: 'GET' },
    'Create temporary upload URL');
  if (!upload.urls?.[0] || !upload.uploadKey) throw new Error('Autodesk did not return an upload URL.');
  return { sessionId, objectKey, uploadUrl: upload.urls[0], uploadKey: upload.uploadKey, bucketKey: key };
}

async function ensureNickname(accessToken, clientId) {
  const endpoint = `${DA}/forgeapps/me`;
  const read = await fetch(endpoint, { headers: { Authorization: `Bearer ${accessToken}` } });
  const body = await read.text();
  if (!read.ok) {
    const error = new Error(`Read Autodesk app identity failed (${read.status}).`);
    error.status = read.status >= 500 ? 502 : 503;
    error.stage = 'Read Autodesk app identity';
    error.upstreamStatus = read.status;
    throw error;
  }
  let value;
  try { value = body ? JSON.parse(body) : {}; } catch { value = body.trim(); }
  const current = typeof value === 'string' ? value : (value.nickname || value.id || value.clientId || '');
  if (current && current !== clientId) return current;

  const suffix = clientId.toLowerCase().replace(/[^a-z0-9]/g, '').slice(-8) || 'studio';
  for (let attempt = 0; attempt < 4; attempt++) {
    // APS Automation app nicknames are limited to 20 characters. Keep a short
    // project prefix, the client-specific suffix, and enough random bits to
    // avoid collisions between apps.
    const nickname = `exc${suffix}${randomBytes(4).toString('hex')}`;
    const response = await fetch(endpoint, {
      method: 'PATCH',
      headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ nickname }),
    });
    const result = await response.text();
    if (response.ok) return nickname;
    if (response.status === 409) continue;
    const error = new Error(response.status === 400
      ? 'APS rejected the app nickname. Check the APS app API access and whether this app already has Automation resources.'
      : `Assign Autodesk app nickname failed (${response.status}).`);
    error.status = response.status >= 500 ? 502 : 503;
    error.stage = 'Assign Autodesk app nickname';
    error.upstreamStatus = response.status;
    error.detail = result.slice(0, 500);
    throw error;
  }
  const error = new Error('Could not reserve a unique APS app nickname. Try again.');
  error.status = 503;
  throw error;
}

function validateUpload(filename, bytes) {
  if (!Number.isSafeInteger(bytes) || bytes < 1 || bytes > MAX_UPLOAD_BYTES) {
    const error = new Error('F3D file must be between 1 byte and 80 MB.');
    error.status = 413;
    throw error;
  }
  if (typeof filename !== 'string' || !/\.f3d$/i.test(filename) || filename.length > 240) {
    const error = new Error('Choose a Fusion .f3d archive.');
    error.status = 400;
    throw error;
  }
}

function allowStart(ip) {
  const now = Date.now(), key = String(ip || 'unknown').slice(0, 100), windowMs = 15 * 60 * 1000;
  const recent = (recentStarts.get(key) || []).filter(time => now - time < windowMs);
  if (recent.length >= 4) {
    const error = new Error('Too many extraction requests from this connection. Try again in 15 minutes.');
    error.status = 429;
    throw error;
  }
  recent.push(now);
  recentStarts.set(key, recent);
  if (recentStarts.size > 2000) {
    for (const [candidate, times] of recentStarts) {
      if (!times.some(time => now - time < windowMs)) recentStarts.delete(candidate);
    }
  }
}

async function completeUploadAndSubmit({ sessionId, objectKey, uploadKey, bucketKey: suppliedBucket, sourceName, mode }) {
  validateUploadSession({ sessionId, objectKey, uploadKey });
  const { accessToken, clientId } = await token();
  const expectedBucket = bucketKey(clientId);
  if (suppliedBucket !== expectedBucket) {
    const error = new Error('Invalid upload bucket.');
    error.status = 400;
    throw error;
  }
  await apsFetch(`${API}/oss/v2/buckets/${encodeURIComponent(expectedBucket)}/objects/${encodeURIComponent(objectKey)}/signeds3upload`,
    accessToken,
    { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-ads-meta-Content-Type': 'application/octet-stream' }, body: JSON.stringify({ uploadKey }) },
    'Complete temporary F3D upload');
  const input = await signedUrl(accessToken, expectedBucket, objectKey, 'read', 60);
  const outputKey = `output-${sessionId}.json`;
  const output = await signedUrl(accessToken, expectedBucket, outputKey, 'write', 60);
  const activity = await ensureActivity(accessToken, clientId);
  const { script: fullScript, compactScript } = require('./fusion-history-script');
  const taskScript = compactScript(fullScript);
  const workItem = await apsFetch(`${DA}/workitems`, accessToken, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      activityId: activity,
      limitProcessingTimeSec: 900,
      arguments: {
        InputFile: { url: input.signedUrl, verb: 'get', localName: 'source.f3d' },
        OutputFile: { url: output.signedUrl, verb: 'put', localName: 'history.extract.json' },
        TaskScript: taskScript,
        TaskParameters: JSON.stringify({ sourceName: safeFilename(sourceName) || filenameSafeName(objectKey), outputName: 'history.extract.json', mode: mode === 'history' ? 'history' : 'full' }),
      },
    }),
  }, 'Submit Fusion history extraction');
  if (!workItem.id) throw new Error('Autodesk accepted no work item ID.');
  return { sessionId, workItemId: workItem.id, bucketKey: expectedBucket };
}

function filenameSafeName(key) { return key.slice(6); }

async function ensureActivity(accessToken, clientId) {
  const prefix = await ensureNickname(accessToken, clientId);
  const unqualified = 'ExcadmpleF3dExtractor';
  const route = `${DA}/activities/${encodeURIComponent(unqualified)}`;
  let activity = await findActivity(accessToken, prefix, unqualified);
  if (!activity) {
    try {
      activity = await apsFetch(`${DA}/activities`, accessToken, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: unqualified,
          description: 'Read-only extraction of real Fusion F3D timeline and intermediate geometry for exCAMple.',
          engine: 'Autodesk.Fusion+Latest',
          commandLine: [],
          parameters: {
            TaskScript: { verb: 'read', description: 'Fusion TypeScript extraction script', required: true },
            TaskParameters: { verb: 'read', description: 'Extraction metadata', required: true },
            InputFile: { verb: 'get', description: 'User-provided Fusion archive', required: true, localName: 'source.f3d' },
            OutputFile: { verb: 'put', description: 'Timeline and geometry extraction', required: true, localName: 'history.extract.json' },
          },
          appbundles: [],
          settings: {},
        }),
      }, 'Create Fusion extractor activity');
    } catch (error) {
      if (error.status !== 409) throw error;
      activity = await findActivity(accessToken, prefix, unqualified);
      if (!activity) throw new Error('Fusion extractor activity exists but could not be read.');
    }
  }
  const version = Number(activity.version) || 1;
  const alias = await fetch(`${route}/aliases/prod`, { headers: { Authorization: `Bearer ${accessToken}` } });
  if (alias.status === 404) {
    try {
      await apsFetch(`${route}/aliases`, accessToken, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: 'prod', version }),
      }, 'Publish Fusion extractor activity');
    } catch (error) {
      if (error.status !== 409) throw error;
    }
  } else if (alias.ok) await responseJson(alias, 'Read Fusion extractor alias');
  else await responseJson(alias, 'Read Fusion extractor alias');
  return `${prefix}.${unqualified}+prod`;
}

async function findActivity(accessToken, owner, name) {
  const listing = await apsFetch(`${DA}/activities`, accessToken, {}, 'List Fusion automation activities');
  const stem = `${owner}.${name}+`;
  const ids = (Array.isArray(listing.data) ? listing.data : [])
    .filter(id => typeof id === 'string' && id.startsWith(stem));
  if (!ids.length) return null;

  // Activity detail GETs require a qualified ID (owner.name+alias/version).
  const qualified = ids.find(id => id === `${stem}prod`) ||
    ids.find(id => /^\d+$/.test(id.slice(stem.length))) || ids[0];
  return apsFetch(`${DA}/activities/${encodeURIComponent(qualified)}`, accessToken, {}, 'Read Fusion extractor activity');
}

async function workItemStatus(workItemId, sessionId) {
  if (!isUuid(sessionId) || typeof workItemId !== 'string' || !/^[A-Za-z0-9:._-]{8,160}$/.test(workItemId)) {
    const error = new Error('Invalid Fusion work item reference.');
    error.status = 400;
    throw error;
  }
  const { accessToken, clientId } = await token();
  const result = await apsFetch(`${DA}/workitems/${encodeURIComponent(workItemId)}`, accessToken, {}, 'Check Fusion extraction status');
  const status = String(result.status || 'unknown').toLowerCase();
  if (status !== 'success') {
    const diagnostic = status.startsWith('failed') && typeof result.reportUrl === 'string'
      ? await fetchAutomationReport(result.reportUrl)
      : null;
    // The extractor writes a partial file as it goes. When Autodesk stops a
    // job (for example at its time limit) that file may still be uploaded;
    // return it as an explicitly partial result rather than nothing.
    if (status.startsWith('failed')) {
      const key = bucketKey(clientId), outputKey = `output-${sessionId}.json`;
      try {
        const direct = await apsFetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/objects/${encodeURIComponent(outputKey)}/signeds3download?minutesExpiration=10`, accessToken, {}, 'Get partial extraction result');
        if (direct.url) return { status: 'partial', autodeskStatus: status, outputUrl: direct.url, diagnostic };
      } catch {}
    }
    return { status, progress: result.progress || null, diagnostic };
  }
  const key = bucketKey(clientId), outputKey = `output-${sessionId}.json`;
  // Use the direct S3 result-download API rather than sending the browser
  // through the legacy OSS signed-resource redirect. Fall back to the latter
  // only if APS cannot issue a direct URL.
  let outputUrl;
  try {
    const direct = await apsFetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/objects/${encodeURIComponent(outputKey)}/signeds3download?minutesExpiration=10`, accessToken, {}, 'Get extraction result download URL');
    outputUrl = direct.url;
  } catch (error) {
    console.warn('[f3d] direct download URL unavailable', { status: error.status, stage: error.stage });
  }
  if (!outputUrl) {
    const output = await signedUrl(accessToken, key, outputKey, 'read', 10);
    outputUrl = output.signedUrl;
  }
  if (!outputUrl) throw new Error('Fusion completed but APS returned no result download URL.');
  return { status: 'success', outputUrl };
}

async function fetchAutomationReport(reportUrl) {
  try {
    const url = new URL(reportUrl);
    if (url.protocol !== 'https:' || !/^dasprod-store\.s3\.[a-z0-9-]+\.amazonaws\.com$/i.test(url.hostname) ||
        !/^\/workItem\/[A-Za-z0-9_-]{1,80}\/[A-Za-z0-9_-]{8,160}\/report$/.test(url.pathname)) return null;
    const response = await fetch(url, { signal: AbortSignal.timeout(8000) });
    if (!response.ok) return null;
    const body = await response.text();
    return body
      .replace(/https?:\/\/[^\s"'<>]+/g, '[URL redacted]')
      .replace(/(?:X-Amz-[A-Za-z-]+|AWSAccessKeyId|Signature|SecurityToken)=([^&\s"']+)/gi, '[credential redacted]')
      .slice(-8000);
  } catch {
    return null;
  }
}

async function cleanup(sessionId) {
  if (!isUuid(sessionId)) {
    const error = new Error('Invalid upload session.');
    error.status = 400;
    throw error;
  }
  const { accessToken, clientId } = await token();
  const key = bucketKey(clientId);
  const settled = await Promise.allSettled([
    `input-${sessionId}.f3d`, `output-${sessionId}.json`,
  ].map(objectKey => fetch(`${API}/oss/v2/buckets/${encodeURIComponent(key)}/objects/${encodeURIComponent(objectKey)}`, {
    method: 'DELETE', headers: { Authorization: `Bearer ${accessToken}` },
  }).then(async response => {
    if (response.status === 404) return;
    await responseJson(response, 'Delete temporary Autodesk object');
  })));
  const failed = settled.find(x => x.status === 'rejected');
  if (failed) throw failed.reason;
  return { deleted: true };
}

function isUuid(value) { return typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value); }
function validateUploadSession({ sessionId, objectKey, uploadKey }) {
  // APS returns an opaque uploadKey. It can be standard Base64 (including '+',
  // '/', and trailing '=' padding). Treat it as opaque printable ASCII rather
  // than guessing an alphabet; it is sent only inside a JSON request body.
  let message = '';
  if (!isUuid(sessionId)) message = 'Invalid upload session ID.';
  else if (objectKey !== `input-${sessionId}.f3d`) message = 'Upload object key does not match the session.';
  else if (typeof uploadKey !== 'string' || uploadKey.length < 1 || uploadKey.length > 2048 ||
      !/^[\x20-\x7e]+$/.test(uploadKey)) message = 'Invalid APS upload key.';
  if (message) {
    const error = new Error(message);
    error.status = 400;
    throw error;
  }
}
function safeFilename(value) { return typeof value === 'string' && value.length <= 240 && /^[\w .()+-]+\.f3d$/i.test(value) ? value : ''; }

module.exports = { beginUpload, completeUploadAndSubmit, workItemStatus, fetchAutomationReport, cleanup, allowStart, validateUpload, validateUploadSession, ensureNickname, ensureActivity, MAX_UPLOAD_BYTES };
