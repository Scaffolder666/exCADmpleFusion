// Shared helpers for optional, source-grounded teaching suggestions.
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.TeachingSuggestions=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const moduleKinds={designGoal:['reason','Goal & reason'],selectionMode:['selection','Selection & mode'],operations:['action','Essential operations'],checkRecovery:['check','Check & recovery']};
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
      if(!evidence||!Array.isArray(section.notes))continue;
      const needsNotes=!store.suggested[section.key],needsModules=!store.modulesReady?.[section.key];
      if(!needsNotes&&!needsModules)continue;
      // Keep changes made by the author while the request was in flight.
      if(JSON.stringify(store.notes[section.key]||[])!==baseline[section.key])continue;
      // Replace only our temporary recording notes after a successful response.
      // Authored notes remain untouched.
      if(needsNotes||needsModules){
        const old=store.notes[section.key]||[],kept=old.filter(n=>n.origin!=='recording');
        if(kept.length!==old.length){store.notes[section.key]=kept;changed=true}
      }
      const result=[],seen=new Set();
      for(const n of needsNotes?section.notes:[]){
        if(result.length===2)break;
        if(!kinds.has(n?.kind)||seen.has(n.kind)||typeof n.body!=='string')continue;
        const body=n.body.trim().slice(0,400),refs=Array.isArray(n.evidence)?[...new Set(n.evidence.filter(k=>evidence.has(k)))]:[];
        if(!body||!refs.length)continue;
        seen.add(n.kind);
        result.push({kind:n.kind,label:({selection:'Selection',tool:'Tool',check:'Result',tip:'Tip',warning:'Warning'})[n.kind],
          body,level:n.level==='high'?'high':'normal',evidence:refs,origin:'ai'});
      }
      if(needsModules&&Array.isArray(section.modules)){
        const seenModules=new Set();
        for(const m of section.modules){
          const def=Object.prototype.hasOwnProperty.call(moduleKinds,m?.kind)?moduleKinds[m.kind]:null;
          if(!def||seenModules.has(m.kind)||typeof m.body!=='string')continue;
          const body=m.body.trim().slice(0,600),refs=Array.isArray(m.evidence)?[...new Set(m.evidence.filter(k=>evidence.has(k)))]:[];
          if(!body||!refs.length)continue;
          seenModules.add(m.kind);
          if(!(store.notes[section.key]||[]).some(n=>n.module===m.kind))
            result.push({kind:def[0],label:def[1],body,level:m.level==='high'?'high':'normal',evidence:refs,origin:'ai',module:m.kind});
        }
        (store.modulesReady||={})[section.key]=true;
      }
      if(result.length)store.notes[section.key]=[...(store.notes[section.key]||[]),...result];
      store.suggested[section.key]=true;
      changed=true;
    }
    if(changed)syncModules(store);
    return changed;
  }
  function syncModules(store){
    if(!store?.notes)return;
    const modules={};
    for(const [key,notes] of Object.entries(store.notes)){
      if(!Array.isArray(notes))continue;
      const fields={};
      for(const n of notes){
        if(!Object.prototype.hasOwnProperty.call(moduleKinds,n.module))continue;
        fields[n.module]={text:n.body,level:n.level||'normal',evidence:n.evidence||[]};
      }
      if(Object.keys(fields).length)modules[key]=fields;
    }
    if(Object.keys(modules).length||store.modules)store.modules=modules;
  }
  // Use only the recording when the optional suggestion service is unavailable.
  // Do not infer design intent or overwrite an author's existing annotations.
  function recordedFallback(batch,store,baseline){
    let changed=false;
    for(const section of batch){
      const key=section.key;
      if(store.suggested?.[key]||(store.notes[key]||[]).length||
        JSON.stringify(store.notes[key]||[])!==baseline[key])continue;
      const steps=section.steps.filter(s=>s.title||s.how), notes=[];
      const mode=steps.find(s=>s.mode);
      if(mode)notes.push({kind:'selection',module:'selectionMode',label:'Selection & mode',
        body:'Recorded mode: '+mode.mode+'.',evidence:[mode.key]});
      const action=steps.find(s=>s.how)||steps[0];
      if(action)notes.push({kind:'action',module:'operations',label:'Essential operations',
        body:action.how||action.title,evidence:[action.key]});
      const last=steps.at(-1);
      if(last)notes.push({kind:'check',module:'checkRecovery',label:'Check & recovery',
        body:'Compare the result with the After image for '+last.title+'.',evidence:[last.key]});
      if(notes.length){store.notes[key]=notes.map(n=>({...n,level:'normal',origin:'recording'}));changed=true}
    }
    if(changed)syncModules(store);
    return changed
  }
  function snapshot(batch,store){
    return Object.fromEntries(batch.map(s=>[s.key,JSON.stringify(store.notes[s.key]||[])]));
  }
  return {requests,apply,snapshot,syncModules,recordedFallback};
});
