// Clean the model's reply: every part once, in groups and sections that keep the recorded order.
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

// Each part once, in sections that follow one another; a part left out joins the section of the part before it.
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

// Only recorded uses can establish a recorded edge. Model suggestions never become
// execution constraints. Keep inferred links separate and reject cycles.
function dependencies(reply,parts){
  const names=new Set(parts.map(p=>p.name)),edges=[],seen=new Set(),next=new Map();
  function reaches(a,b,visited=new Set()){
    if(a===b)return true;if(visited.has(a))return false;visited.add(a);
    return (next.get(a)||[]).some(n=>reaches(n,b,visited));
  }
  function add(from,to,basis,why){
    const key=JSON.stringify([from,to]);
    if(!names.has(from)||!names.has(to)||from===to||seen.has(key)||(basis==='inferred'&&reaches(to,from)))return;
    seen.add(key);if(!next.has(from))next.set(from,[]);next.get(from).push(to);
    edges.push({from,to,basis,why:String(why||'').trim().slice(0,200)});
  }
  for(const p of parts)for(const ref of Array.isArray(p.uses)?p.uses:[])
    add(ref,p.name,'recorded','Referenced by a recorded operation');
  for(const d of Array.isArray(reply?.dependencies)?reply.dependencies:[])
    if(d?.basis==='inferred'&&typeof d.why==='string'&&d.why.trim())
      add(d.from,d.to,'inferred',d.why);
  return edges;
}
// Chapters that are fixed (a STEP file of several parts): only their names, reasons and sections come from the reply.
function named(reply,groups){
  return groups.map(g=>{const a=reply.find(x=>g.parts.some(p=>x.parts.includes(p)))||{},same=a.parts&&a.parts.every(p=>g.parts.includes(p));
    return {...g,...(same?{title:a.title,why:a.why||g.why}:{}),...(same&&a.sections&&a.parts.length===g.parts.length?{sections:a.sections,parts:a.parts}:{})}});
}
module.exports={normalize,named,normalizeSections,dependencies};
