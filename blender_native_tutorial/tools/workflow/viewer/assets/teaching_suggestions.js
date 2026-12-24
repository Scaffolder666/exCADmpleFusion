// Shared helpers for optional, source-grounded teaching suggestions.
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.TeachingSuggestions=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const kinds=new Set(['selection','tool','check','tip','warning']);
  function requests(sections,operations,describe){
    const entries=sections.map(s=>{
      const key='section:'+s.ch+':'+s.ustart, count=s.end-s.start+1;
      // Keep both ends and sample long sections across their full range.
      const n=Math.min(40,count), indices=Array.from({length:n},(_,j)=>s.start+(n===1?0:Math.round(j*(count-1)/(n-1))));
      return {key,title:s.title,steps:indices.map(i=>{
        const d=describe(operations[i],i);
        return {key:'step:'+i,title:d.title||'',how:d.how||'',mode:d.mode||''};
      })};
    });
    return Array.from({length:Math.ceil(entries.length/12)},(_,i)=>entries.slice(i*12,i*12+12));
  }
  function apply(response,batch,store,baseline){
    const allowed=new Map(batch.map(s=>[s.key,new Set(s.steps.map(t=>t.key))]));
    let changed=false;
    for(const section of response?.sections||[]){
      const evidence=allowed.get(section.key);
      if(!evidence||!Array.isArray(section.notes)||store.suggested[section.key])continue;
      // Keep changes made by the author while the request was in flight.
      if(JSON.stringify(store.notes[section.key]||[])!==baseline[section.key])continue;
      const result=[],seen=new Set();
      for(const n of section.notes){
        if(result.length===2)break;
        if(!kinds.has(n?.kind)||seen.has(n.kind)||typeof n.body!=='string')continue;
        const body=n.body.trim().slice(0,400),refs=Array.isArray(n.evidence)?[...new Set(n.evidence.filter(k=>evidence.has(k)))]:[];
        if(!body||!refs.length)continue;
        seen.add(n.kind);
        result.push({kind:n.kind,label:({selection:'Selection',tool:'Tool',check:'Result',tip:'Tip',warning:'Warning'})[n.kind],
          body,level:n.level==='high'?'high':'normal',evidence:refs,origin:'ai'});
      }
      if(result.length)store.notes[section.key]=[...(store.notes[section.key]||[]),...result];
      store.suggested[section.key]=true;
      changed=true;
    }
    return changed;
  }
  function snapshot(batch,store){
    return Object.fromEntries(batch.map(s=>[s.key,JSON.stringify(store.notes[s.key]||[])]));
  }
  return {requests,apply,snapshot};
});
