const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('fs');
const handler=require('../api/assemble.js');

function response(){return {code:200,body:null,headers:{},setHeader(k,v){this.headers[k]=v},status(n){this.code=n;return this},json(v){this.body=v;return this}}}
async function call(body,reply){
  const previous=global.fetch,previousKey=process.env.GEMINI_API_KEY;process.env.GEMINI_API_KEY='test-only';
  global.fetch=async()=>({ok:true,json:async()=>({candidates:[{content:{parts:[{text:JSON.stringify(reply)}]}}]})});
  const res=response();
  try{await handler({method:'POST',body},res);return res}
  finally{global.fetch=previous;if(previousKey===undefined)delete process.env.GEMINI_API_KEY;else process.env.GEMINI_API_KEY=previousKey}
}
// The viewer's grouping code, run as written in index.html.
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const src=html.slice(html.indexOf('const USES='),html.indexOf('\n\n',html.indexOf('function applyAssemblies')));
const viewer=new Function('Emphasis',`const objName=o=>o?.args?.object||o?.source_name||'';${src};return {partsSummary,applyAssemblies}`)(require('../assets/emphasis.js'));

test('prompt asks for 4 to 8 chapters, main body first, every part once, short names',()=>{
  for(const s of ['4 to 8 chapters','Main body first','Every part appears exactly once','Never invent a function','never a file name','at most 3 words','at most 4 words'])
    assert.ok(handler.PROMPT.includes(s),s);
});

test('prompt holds only instructions for the model: no dates, notes to ourselves or non-English text',()=>{
  assert.doesNotMatch(handler.PROMPT,/20\d\d-\d\d|user (decision|request)/i);
  assert.match(handler.PROMPT,/^[\x00-\x7f]*$/);
});

test('normalize drops unknown and repeated parts and keeps every recorded part',()=>{
  const names=['Block','Bores','Crankshaft','Piston','Fan'];
  const out=handler.normalize({assemblies:[{title:'Engine block',why:'The block.',parts:['Block','Bores','Ghost']},
    {title:'Crank train',why:'Moving parts.',parts:['Crankshaft','Block']},{title:'Empty',parts:['Nope']}]},names);
  assert.deepEqual(out.assemblies.map(a=>a.parts),[['Block','Bores'],['Crankshaft','Piston','Fan']]);
  assert.equal(out.assemblies.flatMap(a=>a.parts).length,names.length);
  assert.equal(handler.normalize({model:' V8  engine ',assemblies:[]},names).model,'V8 engine');   // the model's name, for the title
  assert.equal(handler.normalize({assemblies:[]},names).model,undefined);
});

test('handler rejects too few or repeated part names and returns normalized groups',async()=>{
  assert.equal((await call({parts:[{name:'A'}]},{})).code,400);
  assert.equal((await call({parts:[{name:'A'},{name:'A'}]},{})).code,400);
  const res=await call({title:'V8',parts:[{name:'A'},{name:'B'},{name:'C'}]},{assemblies:[{title:'Body',why:'x',parts:['B','A']}]});
  assert.equal(res.code,200);assert.deepEqual(res.body.assemblies[0].parts,['B','C','A']);   // a left-out part follows the part recorded before it
});

test('regrouping keeps each part\'s steps and waits for a Boolean cutter',()=>{
  const op=(id,object,changed=[])=>({id,operator:'Op',args:{object,changed}});
  // Block is started, its cutter Bores is made (mirrored around Block), then Block's Boolean; Fan comes last.
  const ops=[op('1','Block'),op('2','Fan'),op('3','Bores',[['Mirror Object','Block']]),op('4','Block',[['Object','Bores'],['Operation','Difference']]),op('5','Rod')];
  const m={id:'m',operations:ops,frames:{},content:{chapters:[],steps:{},follow_units:ops.map(o=>({id:'u'+o.id,title:'T'+o.id,step_ids:[o.id]}))}};
  const asm={assemblies:[{title:'Engine block',why:'Block and bores.',parts:['Block','Bores']},{title:'Crank train',why:'',parts:['Rod']},{title:'Cooling',why:'',parts:['Fan']}]};
  const r=viewer.applyAssemblies(m,asm);
  assert.deepEqual(r.operations.map(o=>o.id),['1','3','4','5','2']);
  assert.deepEqual(r.content.chapters.map(c=>[c.title,c.step_ids]),[['Engine block',['1','3','4']],['Crank train',['5']],['Cooling',['2']]]);
  assert.equal(r.content.chapters[0].script[0].speech,'Block and bores.');
  assert.equal(r.content.follow_units.length,5);assert.notEqual(r.id,m.id);
  assert.deepEqual(viewer.partsSummary(m).find(p=>p.name==='Block').uses,['Bores']);
});

test('sections are cut and named like video chapters, and become the Notes sections',()=>{
  for(const x of ['YouTube','10 to 20 steps','a verb and the result','never split a part','Never a generic'])assert.ok(handler.PROMPT.includes(x),x);
  const out=handler.normalize({assemblies:[{title:'Body',why:'',parts:['A','B','C','D'],
    sections:[{title:'Hollow the  cavity',parts:['C','A','Ghost']},{title:'',parts:['D']},{title:'Drill the holes',parts:['D','A']},'x']}]},['A','B','C','D']);
  assert.deepEqual(out.assemblies[0].sections,[{title:'Hollow the cavity',parts:['C','A','B']},{title:'Drill the holes',parts:['D']}]);
  assert.deepEqual(out.assemblies[0].parts,['C','A','B','D']);
  assert.equal(handler.normalize({assemblies:[{title:'Body',parts:['A']}]},['A']).assemblies[0].sections,undefined);
  const op=(id,object)=>({id,operator:'Op',args:{object,changed:[]}});
  const ops=[op('1','C'),op('2','A'),op('3','B'),op('4','D'),op('5','D')];
  const m={id:'m',operations:ops,frames:{},content:{chapters:[],steps:{},follow_units:ops.map(o=>({id:'u'+o.id,title:'T'+o.id,step_ids:[o.id]}))}};
  const r=viewer.applyAssemblies(m,out);
  assert.deepEqual(r.content.follow_units.map(u=>[u.title,u.step_ids]),[['Hollow the cavity',['1','2','3']],['Drill the holes',['4','5']]]);
});

test('a part that comes back after its section stays in the section before it',()=>{
  const op=(id,object,changed=[])=>({id,operator:'Op',args:{object,changed}});
  const ops=[op('1','Block'),op('2','Bores'),op('3','Block',[['Object','Bores']]),op('4','Pan')];
  const m={id:'m',operations:ops,frames:{},content:{chapters:[],steps:{},follow_units:ops.map(o=>({id:'u'+o.id,title:'T'+o.id,step_ids:[o.id]}))}};
  const asm={assemblies:[{title:'Engine block',why:'',parts:['Block','Bores','Pan'],sections:[{title:'Shape the block',parts:['Block']},{title:'Cut the bores',parts:['Bores']},{title:'Fit the pan',parts:['Pan']}]}]};
  const r=viewer.applyAssemblies(m,asm);
  assert.deepEqual(r.content.follow_units.map(u=>[u.title,u.step_ids]),[['Shape the block',['1']],['Cut the bores',['2','3']],['Fit the pan',['4']]]);
});

test('grouping is by understanding: what the parts do together, not where they touch',()=>{
  assert.match(handler.PROMPT,/by understanding/);assert.match(handler.PROMPT,/where a part sits only breaks ties/);
  assert.doesNotMatch(handler.PROMPT,/touches/);
});

test('dependencies preserve branches and recorded references and label suggestions',()=>{
  const {dependencies}=require('../api/_lib/outline.js');
  const parts=[{name:'A',uses:[]},{name:'B',uses:['A']},{name:'C',uses:[]},{name:'D',uses:['B','C']}];
  const links=dependencies({dependencies:[
    {from:'A',to:'C',basis:'inferred',why:'C is mounted on A'},
    {from:'D',to:'A',basis:'inferred',why:'cycle'},
    {from:'unknown',to:'D',basis:'inferred',why:'unknown'},
    {from:'C',to:'B',basis:'recorded',why:'unverified'}
  ]},parts);
  assert.deepEqual(links.filter(x=>x.basis==='recorded').map(x=>[x.from,x.to]),[['A','B'],['B','D'],['C','D']]);
  assert.deepEqual(links.filter(x=>x.basis==='inferred').map(x=>[x.from,x.to]),[['A','C']]);
  assert.match(handler.PROMPT,/Do not assume a final assembly/);
});

test('multi-level references retain independent shafts and both wall joins',()=>{
  const {dependencies}=require('../api/_lib/outline.js');
  const parts=[
    ...[1,2,3].map(i=>({name:'Gear '+i,uses:[]})),
    ...[1,2,3].map(i=>({name:'Shaft '+i,uses:['Gear '+i]})),
    {name:'Front wall',uses:['Shaft 1','Shaft 2','Shaft 3']},
    {name:'Rear wall',uses:['Shaft 1','Shaft 2','Shaft 3']},
    {name:'Bed',uses:['Front wall','Rear wall']},
    {name:'Lid',uses:[]}
  ];
  const links=dependencies({},parts);
  const incoming=n=>links.filter(e=>e.to===n).map(e=>e.from).sort();
  for(const i of [1,2,3])assert.deepEqual(incoming('Shaft '+i),['Gear '+i]);
  for(const wall of ['Front wall','Rear wall'])
    assert.deepEqual(incoming(wall),['Shaft 1','Shaft 2','Shaft 3']);
  assert.deepEqual(incoming('Bed'),['Front wall','Rear wall']);
  assert.deepEqual(incoming('Lid'),[]);
  assert.equal(links.length,11);
  assert.match(handler.PROMPT,/split or join at any depth/);
  assert.match(handler.PROMPT,/Do not assume a final assembly/);
});

test('fixed chapters keep their parts; only the names and reasons are new',async()=>{
  const groups=[{title:'Piede',why:'In blue.',parts:['Piede','Piede.001']},{title:'MG90 ldb v2',why:'',parts:['MG90 ldb v2','MG90 ldb v2 hole']}];
  const res=await call({parts:[{name:'Piede'},{name:'MG90 ldb v2'},{name:'MG90 ldb v2 hole'}],groups},{assemblies:[
    {title:'Foot',why:'It stands on the ground.',parts:['Piede']},{title:'Servo motor',why:'It moves the leg.',parts:['MG90 ldb v2','MG90 ldb v2 hole']}]});
  assert.deepEqual(res.body.assemblies.map(a=>[a.title,a.why,a.parts]),[['Foot','It stands on the ground.',['Piede','Piede.001']],['Servo motor','It moves the leg.',['MG90 ldb v2','MG90 ldb v2 hole']]]);
  const mixed=await call({parts:[{name:'Piede'},{name:'MG90 ldb v2'}],groups},{assemblies:[{title:'All',why:'x',parts:['Piede','MG90 ldb v2']}]});
  assert.deepEqual(mixed.body.assemblies.map(a=>a.title),['Piede','MG90 ldb v2']);      // a reply that mixes them is not used
});
