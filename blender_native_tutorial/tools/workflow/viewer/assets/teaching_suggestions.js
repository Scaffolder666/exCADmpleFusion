// Where a teaching note belongs, and the fields the export carries.
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.TeachingSuggestions=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const moduleKinds={designGoal:['reason','Goal & reason'],selectionMode:['selection','Selection & mode'],operations:['action','Essential operations'],checkRecovery:['check','Check & recovery']};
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
  // Place generated explanations next to the recorded action they support.
  // The operation list already communicates the section's actions.
  function placement(note,start,end){
    if(note.authored||(!note.origin&&note.origin!=='recording'))return 'section';
    if(note.origin==='recording')return null;
    if(note.origin!=='ai')return 'section';
    if(note.module==='operations')return null;
    if(note.module==='designGoal')return 'section';
    const indices=(note.evidence||[]).map(k=>/^step:(\d+)$/.exec(k)).filter(Boolean)
      .map(m=>+m[1]).filter(i=>i>=start&&i<=end);
    return indices.length?Math.max(...indices):'section'
  }
  return {syncModules,placement};
});
