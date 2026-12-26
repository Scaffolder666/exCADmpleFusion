// POST /api/ways: how each part of a recorded model is made (Gemini), chosen from places that Blender measured
// (assets/ways.js). Every choice is checked again by the service, so an answer can only name a way that was offered.
const PROMPT=require('./_prompts/ways.js');
const {geminiJson}=require('./_lib/gemini');

function normalize(out,parts){
  const offered=new Map(parts.filter(p=>p.ways?.length).map(p=>[p.name,new Set([...p.ways.map(w=>w.id),'beside'])])),ways={};
  for(const w of Array.isArray(out?.ways)?out.ways:[])if(offered.get(w?.part)?.has(w.way))ways[w.part]=w.way;
  return ways}

module.exports=async(req,res)=>{
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST')return res.status(405).json({error:'POST required'});
  const key=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
  if(!key)return res.status(503).json({error:'AI planning is not configured (GEMINI_API_KEY).'});
  const parts=req.body?.parts;
  if(!Array.isArray(parts)||!parts.length||parts.length>600||parts.some(p=>!p?.name))return res.status(400).json({error:'Send 1–600 named parts.'});
  try{
    const usage={},out=await geminiJson({key,model:process.env.GEMINI_ASSEMBLE_MODEL||'gemini-3.8-flash',system:PROMPT,
      user:JSON.stringify({size:req.body.size,parts}),temperature:.2,usage,timeout:110000});
    return res.status(200).json({ways:normalize(out,parts),usage});
  }catch(e){return res.status(502).json({error:e.gemini?e.message:'AI planning failed: '+String(e.message||e).slice(0,200)})}
};
module.exports.PROMPT=PROMPT;
module.exports.normalize=normalize;
