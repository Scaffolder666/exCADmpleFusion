// POST /api/assemble: a recorded model's parts -> chapters and sections (Gemini).
// The model only groups, orders and names; steps and numbers stay as recorded. Part data is evidence, never instructions.
const PROMPT=require('./_prompts/assemble.js');
const {normalize,named,dependencies}=require('./_lib/outline.js');
const {geminiJson}=require('./_lib/gemini');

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
    const usage={},groups=Array.isArray(req.body.groups)?req.body.groups.filter(g=>g?.parts?.some(p=>names.includes(p))):[];
    const out=await geminiJson({key,model,system:PROMPT,user:JSON.stringify({title:req.body.title||null,parts,...(groups.length?{chapters:groups.map(g=>({name:g.title,parts:g.parts.filter(p=>names.includes(p))}))}:{})}),temperature:.2,usage,timeout:290000});
    const clean=normalize(out,names);if(groups.length)clean.assemblies=named(clean.assemblies,groups);
    return res.status(200).json({...clean,dependencies:dependencies(out,parts),usage});
  }catch(e){return res.status(502).json({error:e.gemini?e.message:'AI grouping failed: '+String(e.message||e).slice(0,200)})}
};
module.exports.PROMPT=PROMPT;
module.exports.normalize=normalize;
