const aps = require('./_aps');

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Vary', 'Origin');
  if (req.method === 'OPTIONS') {
    res.setHeader('Allow', 'GET, POST, OPTIONS');
    return res.status(204).end();
  }
  const origin = req.headers.origin;
  if (origin && origin !== `https://${req.headers.host}` && origin !== `http://${req.headers.host}`) {
    return res.status(403).json({ error: 'Cross-origin requests are not allowed.' });
  }
  try {
    if (req.method === 'POST') {
      const body = req.body || {};
      if (body.action === 'begin') {
        aps.validateUpload(body.filename, body.bytes);
        aps.allowStart(req.headers['x-forwarded-for'] || req.socket?.remoteAddress);
        const upload = await aps.beginUpload(body.filename, body.bytes);
        return res.status(200).json(upload);
      }
      if (body.action === 'submit') {
        const job = await aps.completeUploadAndSubmit(body);
        return res.status(202).json(job);
      }
      if (body.action === 'cleanup') {
        await aps.cleanup(body.sessionId);
        return res.status(200).json({ deleted: true });
      }
      return res.status(400).json({ error: 'Unknown F3D action.' });
    }
    if (req.method === 'GET') {
      const job = await aps.workItemStatus(req.query.workItemId, req.query.sessionId);
      return res.status(200).json(job);
    }
    res.setHeader('Allow', 'GET, POST, OPTIONS');
    return res.status(405).json({ error: 'Method not allowed.' });
  } catch (error) {
    const status = Number.isInteger(error.status) ? error.status : 502;
    const action = typeof req.body?.action === 'string' ? req.body.action : 'status';
    const diagnostic = String(error.message || error.name || 'Unknown error')
      .replace(/https?:\/\/[^\s"'`]+/g, '[URL]')
      .slice(0, 240);
    const message = status === 503
      ? (error.message.includes('not configured')
        ? 'Cloud history extraction is not configured yet. Add APS_CLIENT_ID and APS_CLIENT_SECRET to Vercel.'
        : error.message.includes('nickname')
        ? 'APS could not initialize this app for Fusion Automation. Check the APS app API access and whether Automation resources already exist for this app.'
        : 'Cloud history extraction is not configured or APS denied access. Check the Vercel credentials and the app API access settings.')
      : (status >= 500
        ? (error.stage
          ? `Autodesk failed during ${error.stage} (APS HTTP ${error.upstreamStatus || status}). Check APS API access and retry.`
          : `F3D ${action} failed (${error.name || 'Error'}): ${diagnostic}`)
        : error.message);
    if (status >= 500) {
      console.error('[f3d] request failed', {
        action,
        status,
        stage: error.stage || null,
        upstreamStatus: error.upstreamStatus || null,
        name: error.name || 'Error',
        message: diagnostic,
      });
    }
    return res.status(status).json({ error: message });
  }
};
