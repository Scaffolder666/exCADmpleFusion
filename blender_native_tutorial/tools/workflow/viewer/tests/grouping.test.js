const test=require('node:test');
const assert=require('node:assert/strict');
const {byRule}=require('../assets/grouping.js');
test('a shape that cuts stays with the part it cuts, also when it is mirrored about it',()=>{
  const g=byRule([{name:'Block',steps:5,operations:['Boolean'],uses:['Bores']},{name:'Bores',steps:3,operations:['Mirror'],uses:['Block']},{name:'Lid',steps:4,operations:[],uses:[]}]);
  assert.deepEqual(g.assemblies.map(a=>[a.title,a.parts]),[['Block',['Block','Bores']],['Lid',['Lid']]]);
});
test('many parts still give a handful of chapters, with every part once and in order',()=>{
  const parts=Array.from({length:100},(_,i)=>({name:'P'+i,steps:1+i%9,operations:[],uses:[]})),g=byRule(parts);
  assert.ok(g.assemblies.length<=7&&g.assemblies.every(a=>a.sections.length<=4));
  assert.deepEqual(g.assemblies.flatMap(a=>a.sections.flatMap(s=>s.parts)),parts.map(p=>p.name));
});
