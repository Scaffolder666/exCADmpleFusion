const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../api/teaching.js'),'utf8');
const mod={exports:{}};
vm.runInNewContext(source,{module:mod,require:()=>({geminiJson:async()=>({sections:[]})}),process:{env:{}},Set,Map});
const normalize=mod.exports.normalize;
const input=[{key:'section:0:0',steps:[{key:'1'},{key:'2'}]}];
const clean=x=>JSON.parse(JSON.stringify(x));
test('empty suggestions are valid',()=>assert.deepEqual(clean(normalize({sections:[{key:'section:0:0',notes:[]}]},input)),[{key:'section:0:0',notes:[]}]));
test('reject unknown sections, unsupported kinds and ungrounded notes',()=>{
 const out=normalize({sections:[{key:'other',notes:[]},{key:'section:0:0',notes:[
 {kind:'reason',body:'Invented',evidence:['1']},{kind:'warning',body:'Unsupported',evidence:['99']},
 {kind:'selection',body:'Select the face.',evidence:['1'],level:'high'}]}]},input);
 assert.equal(out.length,1);assert.equal(out[0].notes.length,1);assert.equal(out[0].notes[0].origin,'ai');assert.equal(out[0].notes[0].level,'high');
});
test('cap notes and deduplicate kinds',()=>{
 const notes=['selection','selection','tool','check'].map(kind=>({kind,body:'Specific',evidence:['1']}));
 assert.equal(normalize({sections:[{key:'section:0:0',notes}]},input)[0].notes.length,2);
});
test('missing credentials fail cleanly',async()=>{
 let status,body;const res={setHeader(){},status(n){status=n;return this},json(x){body=x}};
 await mod.exports({method:'POST',body:{sections:input}},res);assert.equal(status,503);assert(body.error);
});
const suggestions=require('../assets/teaching_suggestions');
test('requests are bounded and sample long sections across their range',()=>{
 const sections=Array.from({length:14},(_,ch)=>({ch,ustart:0,start:0,end:99,title:'Section'}));
 const batches=suggestions.requests(sections,Array.from({length:100},(_,i)=>i),i=>({title:String(i)}));
 assert.deepEqual(batches.map(b=>b.length),[12,2]);
 assert.equal(batches[0][0].steps.length,40);
 assert.equal(batches[0][0].steps.at(-1).key,'step:99');
});
test('suggestions preserve author edits and do not repeat after reopening',()=>{
 const batch=[{key:'section:0:0',steps:[{key:'step:0'}]}],store={notes:{},suggested:{}};
 const baseline=suggestions.snapshot(batch,store);
 const response={sections:[{key:'section:0:0',notes:[{kind:'check',body:'Check the rim.',level:'high',evidence:['step:0']}]}]};
 assert.equal(suggestions.apply(response,batch,store,baseline),true);
 assert.equal(store.notes['section:0:0'][0].level,'high');
 assert.equal(suggestions.apply(response,batch,store,baseline),false);
 const edited={notes:{},suggested:{}},before=suggestions.snapshot(batch,edited);
 edited.notes['section:0:0']=[{body:'My note'}];
 assert.equal(suggestions.apply(response,batch,edited,before),false);
 assert.equal(edited.notes['section:0:0'][0].body,'My note');
});
test('reject unsupported evidence and remember a valid empty response',()=>{
 const batch=[{key:'section:0:0',steps:[{key:'step:0'}]}],store={notes:{},suggested:{}};
 suggestions.apply({sections:[{key:'section:0:0',notes:[{kind:'warning',body:'Unsupported',evidence:['step:2']}]}]},batch,store,suggestions.snapshot(batch,store));
 assert.equal(store.notes['section:0:0'],undefined);
 assert.equal(store.suggested['section:0:0'],true);
});

test('procedural modules are grounded and synced after author edits',()=>{
 const batch=[{key:'section:0:0',steps:[{key:'step:0'}]}],store={notes:{},suggested:{}};
 const response={sections:[{key:'section:0:0',notes:[],modules:[
   {kind:'designGoal',body:'Make the opening.',evidence:['step:0'],level:'high'},
   {kind:'operations',body:'Invented operation.',evidence:['step:99']},
   {kind:'designGoal',body:'Duplicate',evidence:['step:0']}
 ]}]};
 assert.equal(suggestions.apply(response,batch,store,suggestions.snapshot(batch,store)),true);
 assert.equal(store.notes['section:0:0'].length,1);
 assert.equal(store.modules['section:0:0'].designGoal.text,'Make the opening.');
 store.notes['section:0:0'][0].body='Edited goal';
 suggestions.syncModules(store);
 assert.equal(store.modules['section:0:0'].designGoal.text,'Edited goal');
});
test('existing suggestions can receive modules without duplicating notes',()=>{
 const batch=[{key:'s',steps:[{key:'step:0'}]}],store={notes:{s:[{kind:'tip',body:'Mine'}]},suggested:{s:true}};
 const response={sections:[{key:'s',notes:[{kind:'tip',body:'Duplicate',evidence:['step:0']}],
   modules:[{kind:'selectionMode',body:'Select the face.',evidence:['step:0']}]}]};
 suggestions.apply(response,batch,store,suggestions.snapshot(batch,store));
 assert.equal(store.notes.s.length,2);
 assert.equal(store.modulesReady.s,true);
 assert.equal(store.modules.s.selectionMode.text,'Select the face.');
});
test('API accepts supported modules with valid evidence only',()=>{
 const result=clean(normalize({sections:[{key:'section:0:0',notes:[],modules:[
   {kind:'checkRecovery',body:'Check the rim.',evidence:['1','bad']},
   {kind:'invented',body:'No',evidence:['1']}
 ]}]},input));
 assert.equal(result[0].modules.length,1);
 assert.deepEqual(result[0].modules[0].evidence,['1']);
});

test('unavailable suggestions add no redundant recording notes and preserve author notes',()=>{
  const S=require('../assets/teaching_suggestions');
  const batch=[{key:'section:0:0',steps:[{key:'step:0',title:'Add cube',how:'Add a cube.',mode:'OBJECT'}]}];
  const store={notes:{'section:0:0':[{origin:'author',body:'My note'}]}};
  const before=JSON.stringify(store);
  assert.equal(S.recordedFallback(batch,store,S.snapshot(batch,store)),false);
  assert.equal(JSON.stringify(store),before);
  const empty={notes:{}};
  assert.equal(S.recordedFallback(batch,empty,S.snapshot(batch,empty)),false);
  assert.deepEqual(empty.notes,{});
});

test('generated section summaries are omitted and specific tips follow their evidence',()=>{
  const S=require('../assets/teaching_suggestions');
  assert.equal(S.placement({origin:'ai',module:'operations'},0,8),null);
  assert.equal(S.placement({origin:'ai',kind:'tip',evidence:['step:4']},0,8),4);
  assert.equal(S.placement({origin:'ai',module:'designGoal'},0,8),'section');
  assert.equal(S.placement({origin:'ai',module:'operations',authored:true},0,8),'section');
  assert.equal(S.placement({origin:'ai',evidence:['step:99']},0,8),'section');
});
