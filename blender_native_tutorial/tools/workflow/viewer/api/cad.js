// POST /api/cad: one turn of the AI that works out how a hard STEP part is made (the Blender service's ai_program.py).
// The key stays on this site. Only that service may ask: it shows a token that Google signed for its own account,
// made for this address. The service counts the money and stops at its limits.
const CALLER=process.env.CAD_CALLER||'931604795288-compute@developer.gserviceaccount.com';
const AUDIENCE='https://excadmplefusion.vercel.app/api/cad';

async function allowed(token,ask=fetch){
  if(!token)return false;
  const r=await ask('https://oauth2.googleapis.com/tokeninfo?id_token='+encodeURIComponent(token),{signal:AbortSignal.timeout(10000)});
  if(!r.ok)return false;                              // Google checks the signature and the time
  const t=await r.json();
  return t.aud===AUDIENCE&&t.email===CALLER&&String(t.email_verified)==='true'&&/^(https:\/\/)?accounts\.google\.com$/.test(t.iss||'')}

module.exports=async(req,res)=>{
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST')return res.status(405).json({error:'POST required'});
  const key=process.env.GEMINI_API_KEY||process.env.GOOGLE_API_KEY;
  if(!key)return res.status(503).json({error:'AI planning is not configured (GEMINI_API_KEY).'});
  try{
    if(!await allowed((req.headers.authorization||'').replace(/^Bearer /,'')))return res.status(403).json({error:'Only the Blender service may ask.'});
    const {contents,systemInstruction,generationConfig}=req.body||{};
    if(!Array.isArray(contents)||!contents.length)return res.status(400).json({error:'Send contents.'});
    const r=await fetch('https://generativelanguage.googleapis.com/v1beta/models/'+encodeURIComponent(process.env.GEMINI_CAD_MODEL||'gemini-3.8-flash')+':generateContent',{method:'POST',
      headers:{'x-goog-api-key':key,'Content-Type':'application/json'},body:JSON.stringify({contents,systemInstruction,generationConfig}),signal:AbortSignal.timeout(280000)});
    if(!r.ok)return res.status(r.status).json({error:'Gemini HTTP '+r.status});
    return res.status(200).json(await r.json());
  }catch(e){return res.status(502).json({error:'AI planning failed: '+String(e.name||'')})}
};
module.exports.allowed=allowed;
