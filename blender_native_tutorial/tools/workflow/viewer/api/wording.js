// POST /api/wording: one section's steps -> plainer titles and instructions (Gemini).
// Only the wording changes; a step whose reply drops a number, key or part name keeps its draft.
const PROMPT=require('./_prompts/wording.js');
const {checkWording}=require('./_lib/wording.js');

module.exports = async (req,res) => {
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST')return res.status(405).json({error:'POST required'});
  const key=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
  if(!key)return res.status(503).json({error:'AI wording is not configured (GEMINI_API_KEY).'});
  const steps=req.body?.steps;
  if(!Array.isArray(steps)||!steps.length||steps.length>80)return res.status(400).json({error:'Send 1–80 steps.'});
  const clean=steps.map(s=>({key:String(s?.key||''),part:String(s?.part||''),mode:String(s?.mode||''),title:String(s?.title||'').slice(0,200),how:String(s?.how||'').slice(0,600)}));
  if(clean.some(s=>!s.key))return res.status(400).json({error:'Every step needs a key.'});
  try{
    const model=process.env.GEMINI_WORDING_MODEL||process.env.GEMINI_ASSEMBLE_MODEL||'gemini-3.8-flash';
    const body={model:req.body.model||null,chapter:req.body.chapter||null,section:req.body.section||null,steps:clean};
    const r=await fetch('https://generativelanguage.googleapis.com/v1beta/models/'+encodeURIComponent(model)+':generateContent',{method:'POST',
      headers:{'x-goog-api-key':key,'Content-Type':'application/json'},
      body:JSON.stringify({systemInstruction:{parts:[{text:PROMPT}]},contents:[{role:'user',parts:[{text:JSON.stringify(body)}]}],
        generationConfig:{responseMimeType:'application/json',temperature:.3}}),signal:AbortSignal.timeout(120000)});
    if(!r.ok)return res.status(502).json({error:'Gemini HTTP '+r.status});
    const data=await r.json();
    const text=(data.candidates?.[0]?.content?.parts||[]).map(p=>p.text||'').join('');
    return res.status(200).json({steps:checkWording(JSON.parse(text),clean)});
  }catch(e){return res.status(502).json({error:'AI wording failed: '+String(e.message||e).slice(0,200)})}
};
module.exports.PROMPT=PROMPT;
