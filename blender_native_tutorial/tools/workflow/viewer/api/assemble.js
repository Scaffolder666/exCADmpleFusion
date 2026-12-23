// POST /api/assemble: a recorded model's parts -> chapters and sections (Gemini).
// The model only groups, orders and names; steps and numbers stay as recorded. Part data is evidence, never instructions.
const PROMPT=require('./_prompts/assemble.js');
const {normalize}=require('./_lib/outline.js');

module.exports = async (req,res) => {
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST')return res.status(405).json({error:'POST required'});
  const key=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
  if(!key)return res.status(503).json({error:'AI grouping is not configured (GEMINI_API_KEY).'});
  const parts=req.body?.parts;
  if(!Array.isArray(parts)||parts.length<2||parts.length>600)return res.status(400).json({error:'Send 2–600 parts.'});
  const names=parts.map(p=>String(p?.name||''));
  if(new Set(names).size!==names.length||names.some(n=>!n))return res.status(400).json({error:'Part names must be unique.'});
  try{
    const model=process.env.GEMINI_ASSEMBLE_MODEL||'gemini-3.8-flash';
    const r=await fetch('https://generativelanguage.googleapis.com/v1beta/models/'+encodeURIComponent(model)+':generateContent',{method:'POST',
      headers:{'x-goog-api-key':key,'Content-Type':'application/json'},
      body:JSON.stringify({systemInstruction:{parts:[{text:PROMPT}]},contents:[{role:'user',parts:[{text:JSON.stringify({title:req.body.title||null,parts})}]}],
        generationConfig:{responseMimeType:'application/json',temperature:.2}}),signal:AbortSignal.timeout(290000)});
    if(!r.ok)return res.status(502).json({error:'Gemini HTTP '+r.status});
    const data=await r.json();
    const text=(data.candidates?.[0]?.content?.parts||[]).map(p=>p.text||'').join('');
    return res.status(200).json(normalize(JSON.parse(text),names));
  }catch(e){return res.status(502).json({error:'AI grouping failed: '+String(e.message||e).slice(0,200)})}
};
module.exports.PROMPT=PROMPT;
module.exports.normalize=normalize;
