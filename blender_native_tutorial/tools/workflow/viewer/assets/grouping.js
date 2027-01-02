/* Chapters without the AI: while its grouping is on the way, or when it cannot be reached. A shape that only cuts
   belongs to the part it cuts; parts built one after the other share a chapter. Never more than a handful.
   A set of parts that is built again and again is finished before its section ends. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Grouping=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const CHAPTERS=7,SECTIONS=4;
  const SET={shortest:2,longest:8,times:3};   // parts in a repeated set, and how often it is built in a row
  // Neighbours joined into at most `max` runs of about the same number of steps.
  function pack(list,max){
    const total=list.reduce((s,x)=>s+x.steps,0),out=[];let before=0;
    for(const x of list){
      const slot=list.length<=max?out.length:Math.min(max-1,Math.floor((before+x.steps/2)/total*max));
      if(!out.length||out.at(-1).slot!==slot)out.push({slot,items:[]});
      out.at(-1).items.push(x);before+=x.steps}
    return out.map(x=>x.items)}
  const titled=say=>cs=>cs.length===1?say(cs[0].name):cs.length===2?say(cs[0].name)+' and '+say(cs[1].name).toLowerCase()
    :say([...cs].sort((a,b)=>b.steps-a.steps)[0].name)+' and more';
  // parts: [{name, steps, operations, uses}] in the order they are built; say: a part's name in words
  function plain(parts,say=n=>n){
    const at=new Map(parts.map(p=>[p.name,p])),owner=new Map(),top=n=>{while(owner.has(n))n=owner.get(n);return n};
    for(const p of parts)if((p.operations||[]).includes('Boolean'))
      for(const u of p.uses||[])if(at.has(u)&&!owner.has(u)&&top(p.name)!==u)owner.set(u,p.name);
    const main=new Map();
    for(const p of parts){const t=top(p.name),c=main.get(t)||main.set(t,{name:t,steps:0,parts:[]}).get(t);c.steps+=p.steps;c.parts.push(p.name)}
    const title=titled(say);
    return {assemblies:pack([...main.values()],CHAPTERS).map(cs=>({title:title(cs),why:'',parts:cs.flatMap(c=>c.parts),
      sections:pack(cs,SECTIONS).map(x=>({title:title(x),parts:x.flatMap(c=>c.parts)}))}))}}
  // Sets of neighbouring parts built at least three times in a row: the same tools, sizes and places within the set,
  // only the whole set stands elsewhere. Names say nothing. → [{startPartIndex, unitLength, repeats}]
  function findRepeatedUnits(parts){
    const used=new Set(parts.flatMap(p=>p.uses||[])),three=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite),whole=v=>v.map(x=>Math.round(x*100));
    const like=parts.map(p=>p.operations?.length&&Array.isArray(p.uses)&&!p.uses.length&&!used.has(p.name)&&three(p.size)&&three(p.centre)?JSON.stringify([p.operations,whole(p.size)]):null);
    const at=parts.map((p,i)=>like[i]&&whole(p.centre)),from=(i,j)=>at[i].map((x,k)=>x-at[j][k]).join();
    const found=[];
    for(let s=0;s<parts.length;s++)for(let n=SET.shortest;n<=SET.longest&&s+n*SET.times<=parts.length;n++){
      const set=like.slice(s,s+n);if(set.includes(null))break;
      if(new Set(set).size<2)continue;
      const places=new Set([at[s].join()]);let times=1;
      for(let t=s+n;t+n<=parts.length&&!places.has(at[t]?.join())&&set.every((x,j)=>like[t+j]===x&&from(t+j,t)===from(s+j,s));t+=n){places.add(at[t].join());times++}
      if(times>=SET.times)found.push({startPartIndex:s,unitLength:n,repeats:times})}
    const size=f=>f.unitLength*f.repeats,end=f=>f.startPartIndex+size(f),kept=[];
    for(const f of found.sort((a,b)=>size(b)-size(a)||a.unitLength-b.unitLength||a.startPartIndex-b.startPartIndex))
      if(kept.every(k=>end(f)<=k.startPartIndex||end(k)<=f.startPartIndex))kept.push(f);
    return kept.sort((a,b)=>a.startPartIndex-b.startPartIndex)}
  // The plain sections, moved so that none ends inside a repeated set. Anything in doubt keeps the plain ones.
  function byRule(parts,say=n=>n){
    const old=plain(parts,say),order=old.assemblies.flatMap(a=>a.sections.flatMap(s=>s.parts));
    if(new Set(order).size!==parts.length||parts.some((p,i)=>p.name!==order[i]||p.uses?.length))return old;
    const sets=findRepeatedUnits(parts).flatMap(f=>Array.from({length:f.repeats},(_,k)=>[f.startPartIndex+k*f.unitLength,f.startPartIndex+(k+1)*f.unitLength]));
    if(!sets.length)return old;
    const ends=spans=>{let n=0;return spans.map(s=>n+=s.parts.length)},inside=e=>sets.find(([a,b])=>a<e&&e<b);
    const steps=[0];parts.forEach(p=>steps.push(steps.at(-1)+p.steps));
    const chapters=ends(old.assemblies).map(e=>{const s=inside(e);return !s?e:steps[e]-steps[s[0]]<=steps[s[1]]-steps[e]?s[0]:s[1]});
    if(chapters.some((e,i)=>e<=(chapters[i-1]||0)))return old;
    const cuts=[...new Set([...chapters,...ends(old.assemblies.flatMap(a=>a.sections)).filter(e=>!inside(e)),...sets.flat()])].filter(e=>e).sort((a,b)=>a-b);
    const title=titled(say),span=(a,b)=>({title:title(parts.slice(a,b)),parts:parts.slice(a,b).map(p=>p.name)});
    const assemblies=chapters.map((e,i)=>{const from=chapters[i-1]||0,mine=cuts.filter(c=>c>from&&c<=e),{title,parts}=span(from,e);
      return {title,why:'',parts,sections:mine.map((c,j)=>span(mine[j-1]||from,c))}});
    return assemblies.some(a=>a.sections.length>SECTIONS)?old:{assemblies}}
  // Each part is made from start to end before the next one: the names of the steps' parts, in order.
  function inOneGo(names){const runs=names.filter((n,i)=>n!==names[i-1]);return names.every(Boolean)&&new Set(runs).size===runs.length}
  return {byRule,plain,findRepeatedUnits,inOneGo}
});
