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
const viewer=new Function(`const objName=o=>o?.args?.object||o?.source_name||'';${src};return {partsSummary,applyAssemblies}`)();

test('prompt asks for subassemblies a person builds, every part once, little explanation',()=>{
  for(const s of ['subassembly by subassembly','4 to 8 subassemblies','main body or frame first','Every part appears exactly once','never invent a function','Little explanation','never a file name'])
    assert.ok(handler.PROMPT.includes(s),s);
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

test('the summary tells the AI which parts touch (boxes meet or overlap), not parts far apart',()=>{
  const box=(lo,hi)=>({v:[lo[0],lo[1],lo[2],hi[0],hi[1],hi[2]]});
  const op=(id,object)=>({id,operator:'Op',args:{object,changed:[]}});
  const m={operations:[op('1','Block'),op('2','Bolt'),op('3','Fan')],
    frames:{'1':box([0,0,0],[10,10,10]),'2':box([10,4,4],[12,6,6]),'3':box([40,0,0],[50,10,10])}};
  const s=Object.fromEntries(viewer.partsSummary(m).map(p=>[p.name,p.touches]));
  assert.deepEqual(s,{Block:['Bolt'],Bolt:['Block'],Fan:[]});
  assert.match(handler.PROMPT,/which parts\s+it touches/);
});
