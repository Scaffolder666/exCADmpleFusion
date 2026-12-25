/* Chapters without the AI: while its grouping is on the way, or when it cannot be reached. A shape that only cuts
   belongs to the part it cuts; parts built one after the other share a chapter. Never more than a handful. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Grouping=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const CHAPTERS=7,SECTIONS=4;
  // Neighbours joined into at most `max` runs of about the same number of steps.
  function pack(list,max){
    const total=list.reduce((s,x)=>s+x.steps,0),out=[];let before=0;
    for(const x of list){
      const slot=list.length<=max?out.length:Math.min(max-1,Math.floor((before+x.steps/2)/total*max));
      if(!out.length||out.at(-1).slot!==slot)out.push({slot,items:[]});
      out.at(-1).items.push(x);before+=x.steps}
    return out.map(x=>x.items)}
  // parts: [{name, steps, operations, uses}] in the order they are built; say: a part's name in words
  function byRule(parts,say=n=>n){
    const at=new Map(parts.map(p=>[p.name,p])),owner=new Map(),top=n=>{while(owner.has(n))n=owner.get(n);return n};
    for(const p of parts)if((p.operations||[]).includes('Boolean'))
      for(const u of p.uses||[])if(at.has(u)&&!owner.has(u)&&top(p.name)!==u)owner.set(u,p.name);
    const main=new Map();
    for(const p of parts){const t=top(p.name),c=main.get(t)||main.set(t,{name:t,steps:0,parts:[]}).get(t);c.steps+=p.steps;c.parts.push(p.name)}
    const biggest=cs=>say([...cs].sort((a,b)=>b.steps-a.steps)[0].name),
      title=cs=>cs.length===1?say(cs[0].name):cs.length===2?say(cs[0].name)+' and '+say(cs[1].name).toLowerCase():biggest(cs)+' and more';
    return {assemblies:pack([...main.values()],CHAPTERS).map(cs=>({title:title(cs),why:'',parts:cs.flatMap(c=>c.parts),
      sections:pack(cs,SECTIONS).map(x=>({title:title(x),parts:x.flatMap(c=>c.parts)}))}))}}
  return {byRule}
});
