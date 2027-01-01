// POST /api/wording: one chapter's steps -> plainer titles and instructions, a reason per step, a goal per part (Gemini).
// Only the wording changes; a step whose reply drops a number, key or part name keeps its draft.
const {prompt}=require('./_prompts/wording.js');
const {checkWording,checkGoals,checkModules}=require('./_lib/wording.js');
const {geminiJson}=require('./_lib/gemini');

module.exports = async (req,res) => {
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST')return res.status(405).json({error:'POST required'});
  const key=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
  if(!key)return res.status(503).json({error:'AI wording is not configured (GEMINI_API_KEY).'});
  const steps=req.body?.steps;
  if(!Array.isArray(steps)||!steps.length||steps.length>150)return res.status(400).json({error:'Send 1–150 steps.'});
  const clean=steps.map(s=>({key:String(s?.key||''),section:String(s?.section||'').slice(0,120),part:String(s?.part||''),mode:String(s?.mode||''),title:String(s?.title||'').slice(0,200),how:String(s?.how||'').slice(0,600),...(s?.op?{op:String(s.op).slice(0,60)}:{}),...(s?.skill?{skill:String(s.skill).slice(0,20)}:{}),...(s?.edges>0?{edges:Math.floor(Number(s.edges))}:{}),...(s?.newTool?{newTool:true}:{}),...(s?.enters?{enters:String(s.enters).slice(0,20)}:{})}));
  const modules=(Array.isArray(req.body.modules)?req.body.modules:[]).slice(0,150).map(m=>({key:String(m?.key||''),kind:String(m?.kind||'').slice(0,20),name:String(m?.name||'').slice(0,120),steps:(Array.isArray(m?.steps)?m.steps:[]).slice(0,150).map(String)}));
  const taught=(Array.isArray(req.body.taught)?req.body.taught:[]).slice(0,40).map(String);
  if(clean.some(s=>!s.key))return res.status(400).json({error:'Every step needs a key.'});
  try{
    const model=process.env.GEMINI_WORDING_MODEL||process.env.GEMINI_ASSEMBLE_MODEL||'gemini-3.8-flash';
    const body={model:req.body.model||null,chapter:req.body.chapter||null,steps:clean,...(modules.length?{modules}:{})};
    const usage={};
    const out=await geminiJson({key,model,system:prompt(clean,taught),user:JSON.stringify(body),temperature:.3,usage,timeout:280000});
    return res.status(200).json({steps:checkWording(out,clean),parts:checkGoals(out,clean),modules:checkModules(out,modules),usage});
  }catch(e){return res.status(502).json({error:e.gemini?e.message:'AI wording failed: '+String(e.message||e).slice(0,200)})}
};
module.exports.prompt=prompt;
