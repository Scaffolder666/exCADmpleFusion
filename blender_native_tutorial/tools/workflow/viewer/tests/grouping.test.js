const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('fs');
const Grouping=require('../assets/grouping.js');
const {byRule,plain,findRepeatedUnits,inOneGo}=Grouping;
const Emphasis=require('../assets/emphasis.js');
const TASK=__dirname+'/../../../../../docs/teaching-tasks/01-section-boundaries/',read=f=>JSON.parse(fs.readFileSync(TASK+f,'utf8'));
test('a shape that cuts stays with the part it cuts, also when it is mirrored about it',()=>{
  const g=byRule([{name:'Block',steps:5,operations:['Boolean'],uses:['Bores']},{name:'Bores',steps:3,operations:['Mirror'],uses:['Block']},{name:'Lid',steps:4,operations:[],uses:[]}]);
  assert.deepEqual(g.assemblies.map(a=>[a.title,a.parts]),[['Block',['Block','Bores']],['Lid',['Lid']]]);
});
test('many parts still give a handful of chapters, with every part once and in order',()=>{
  const parts=Array.from({length:100},(_,i)=>({name:'P'+i,steps:1+i%9,operations:[],uses:[]})),g=byRule(parts);
  assert.ok(g.assemblies.length<=7&&g.assemblies.every(a=>a.sections.length<=4));
  assert.deepEqual(g.assemblies.flatMap(a=>a.sections.flatMap(s=>s.parts)),parts.map(p=>p.name));
});

// Repeated sets of parts (docs/teaching-tasks/01-section-boundaries): one set is finished before a section ends.
const ends=(spans,parts)=>{const size=new Map(parts.map(p=>[p.name,p.steps]));let n=0;return spans.map(s=>n+=s.parts.reduce((k,x)=>k+size.get(x),0))};
const bounds=(g,parts)=>({chapterEnds:ends(g.assemblies,parts),sectionEnds:ends(g.assemblies.flatMap(a=>a.sections),parts)});
const names=g=>g.assemblies.flatMap(a=>a.sections.flatMap(s=>s.parts));
const thing=(name,size,y,more={})=>({name,steps:2,operations:['Add Cube'],uses:[],size:[size,1,1],centre:[size,y,0],...more});
const pairs=(n,make=(x)=>x)=>Array.from({length:n},(_,i)=>[make(thing('a'+i,2,i*5),i,0),make(thing('b'+i,1,i*5),i,1)]).flat();
test('a section ends after a whole repeated set, and chapters, parts and their order stay',()=>{
  const parts=read('parts.json'),before=JSON.stringify(parts),want=read('expected.json'),g=byRule(parts,Emphasis.partTitle);
  assert.deepEqual(bounds(plain(parts,Emphasis.partTitle),parts),want.baseline);
  assert.deepEqual(bounds(g,parts),{chapterEnds:want.expected.chapterEnds,sectionEnds:want.expected.sectionEnds});
  assert.deepEqual(findRepeatedUnits(parts),want.expected.families);
  assert.deepEqual(names(g),parts.map(p=>p.name));
  for(const a of g.assemblies)assert.deepEqual(a.sections.flatMap(s=>s.parts),a.parts);
  assert.equal(JSON.stringify(parts),before);
});
test('a repeated set is found by its shapes, whatever the parts are called',()=>{
  const want=read('expected.json').expected,parts=read('parts.json').map((p,i)=>({...p,name:((i*7919+13)%1000003).toString(36)+'q'}));
  assert.deepEqual(findRepeatedUnits(parts),want.families);
  assert.deepEqual(bounds(byRule(parts),parts).sectionEnds,want.sectionEnds);
});
for(const c of read('small-cases.json'))test('repeated set: '+c.case,()=>{
  assert.deepEqual(findRepeatedUnits(c.parts),c.expectedFamilies);
  if(c.mustEqualOriginalByRule)assert.deepEqual(byRule(c.parts),plain(c.parts));
});
test('a piece that only cuts, and the part it cuts, are never in a repeated set',()=>{
  const cut=pairs(3,(p,i,k)=>k?p:{...p,uses:['b'+i],operations:['Add Cube','Boolean']});
  assert.deepEqual(findRepeatedUnits(cut),[]);assert.deepEqual(byRule(cut),plain(cut));
});
test('one link between parts anywhere in the model keeps the old sections',()=>{
  const parts=[...pairs(4),{...thing('m',9,90),uses:['n']},thing('n',8,99)];
  assert.equal(findRepeatedUnits(parts).length,1);assert.deepEqual(byRule(parts),plain(parts));
});
test('more sections than a chapter may hold keeps the old ones',()=>{
  const parts=Array.from({length:60},(_,i)=>thing((i%2?'b':'a')+i,1+i%2,Math.floor(i/2)*5));
  assert.equal(findRepeatedUnits(parts)[0].repeats,30);assert.deepEqual(byRule(parts),plain(parts));
});
test('a part that is worked on twice, with others in between, keeps the old sections',()=>{
  const op=(n,object)=>({id:'o'+n,args:{object}}),html=fs.readFileSync(__dirname+'/../index.html','utf8');
  assert.ok(inOneGo(['a','a','b']));assert.ok(!inOneGo(['a','b','a']));assert.ok(!inOneGo(['a','','b']));
  const parts=pairs(8),line=html.match(/^function groupByRule.*$/m)[0],run=ops=>new Function('Grouping','Emphasis','partsSummary','objName','applyAssemblies','DATA',line+';return groupByRule')
    (Grouping,{partTitle:n=>n},()=>parts,o=>o.args.object,m=>({...m}),{models:{}})('k',{id:'m',operations:ops}).assemblies;
  const once=parts.map((p,i)=>op(i,p.name));
  assert.deepEqual(run(once),byRule(parts).assemblies);assert.deepEqual(run([...once,op(99,'a0')]),plain(parts).assemblies);
  assert.notDeepEqual(byRule(parts),plain(parts));
});
