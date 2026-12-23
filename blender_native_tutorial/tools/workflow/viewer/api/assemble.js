// Group the parts of a recorded multi-part model into subassemblies, the way
// a person builds a kit: one big group at a time (user request 2026-12-19,
// "像拼乐高一样，一个大部分一个大部分的拼"). The model only names groups and
// orders parts; the operations, their order inside a part and every number
// stay as recorded. Part data in the request is evidence, never instructions.
const PROMPT = `You organize a Blender modeling tutorial for a model made of many parts.
A person builds such a model like a kit: subassembly by subassembly, never one lone part per chapter.
You get the parts in recorded order: name, size and centre (Blender units, Z up), how many steps,
which operations, and which other parts each one uses (a Boolean cutter, a mirror centre).

Group the parts into 4 to 8 subassemblies by understanding (user decision 2026-12-23): a subassembly is
a set of parts that do one job together, a job a learner can name and understand (e.g. "Crank train":
crankshaft, crank webs, connecting rods, pistons turn the engine; "Cooling": fan, hoses, thermostat,
coolant tank). Decide by what each part is for, from its name; where a part sits only breaks ties.
A part mounted on another system's part still belongs to its own job (a spark plug sits in the head
but is part of the ignition; an engine computer near the exhaust is still electrics).
Order the subassemblies the way a person builds: the main body or frame first, then the systems mounted
on it, small add-ons last. Inside a group, the part the others attach to comes first.
A part that another part uses must come before that part (same group or an earlier one).
Every part appears exactly once.

Write in plain words for a Blender novice:
- "model": the whole model's name, at most 3 words (e.g. "V8 engine"), from the part names; never a file name.
- "title": a noun phrase of at most 4 words naming the subassembly (e.g. "Crank train", "Cooling system").
- "why": ONE short sentence, at most 16 words, on what this group is in the whole model. Use only what the
  names and positions show; never invent a function, material or fabrication detail.
Little explanation: the parts are taught by their own steps.

Then cut each subassembly into sections, like the chapters of a good YouTube modeling video
(user decision 2026-12-23):
- A section is one result a learner can see when it is done (e.g. "Hollow the battery cavity",
  "Drill the floor holes"). It holds parts that follow one another in the group; together they
  take about 10 to 20 steps. A part with more steps is a section on its own; never split a part.
- "title": a verb and the result, 2 to 5 words, that makes sense on its own. Never a generic
  label (Intro, Overview, Details, Part 2), never only a part name. Name what the learner will
  see in the model: parts that another part uses as Boolean cutters are named by what they cut
  (e.g. "Size the pocket cutters", then "Cut the side pockets"); a part that only adds a modifier
  is named by its effect ("Round the edges"). Titles in one group all differ.
- The sections keep the group's part order; every part of the group is in exactly one section.

Return JSON only: {"model":str,"assemblies":[{"title":str,"why":str,"parts":[part names],
"sections":[{"title":str,"parts":[part names]}]}]}`;

function normalize(reply, names){
  const known=new Set(names),seen=new Set(),out=[];
  for(const a of Array.isArray(reply?.assemblies)?reply.assemblies:[]){
    const parts=(Array.isArray(a?.parts)?a.parts:[]).filter(p=>known.has(p)&&!seen.has(p));
    parts.forEach(p=>seen.add(p));
    if(!parts.length)continue;
    out.push({title:String(a.title||'Parts').trim().slice(0,40),why:String(a.why||'').trim().slice(0,140),parts,sections:a.sections});
  }
  // A part the model left out joins the group of the part recorded just before it.
  names.forEach((p,i)=>{if(seen.has(p))return;const prev=names.slice(0,i).reverse().find(q=>seen.has(q));
    const g=prev?out.find(a=>a.parts.includes(prev)):out[0];if(g){g.parts.splice(g.parts.indexOf(prev)+1,0,p)}else out.push({title:'Parts',why:'',parts:[p]});seen.add(p)});
  out.forEach(a=>{const secs=normalizeSections(a.sections,a.parts);delete a.sections;
    if(secs.length){a.sections=secs;a.parts=secs.flatMap(x=>x.parts)}});
  const model=String(reply?.model||'').replace(/\s+/g,' ').trim().slice(0,40);
  return model?{model,assemblies:out}:{assemblies:out};
}

// A group's sections (user decision 2026-12-23: one visible result each, named like the chapters of a
// video): each part once, in sections that follow one another; a part left out joins the section of the
// part before it.
function normalizeSections(sections,parts){
  const seen=new Set(),out=[];
  for(const x of Array.isArray(sections)?sections:[]){
    if(!x||typeof x!=='object')continue;
    const ps=(Array.isArray(x.parts)?x.parts:[]).filter(p=>parts.includes(p)&&!seen.has(p));
    const title=String(x.title||'').replace(/\s+/g,' ').trim().slice(0,40);
    if(ps.length&&title){ps.forEach(p=>seen.add(p));out.push({title,parts:ps})}
  }
  if(!out.length)return out;
  parts.forEach((p,i)=>{if(seen.has(p))return;const prev=parts.slice(0,i).reverse().find(q=>seen.has(q));
    const sec=out.find(x=>x.parts.includes(prev))||out[0];sec.parts.splice(sec.parts.includes(prev)?sec.parts.indexOf(prev)+1:0,0,p);seen.add(p)});
  return out;
}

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
