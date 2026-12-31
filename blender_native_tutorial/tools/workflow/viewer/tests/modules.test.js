const test=require('node:test');
const assert=require('node:assert/strict');
const Placed=require('../assets/placed.js');
const {checkModules}=require('../api/_lib/wording.js');

const step=(id,rec,part,operator,args={})=>({id,rec,part,operator,args});
const steps=[step('a',0,'Body','mesh.extrude_region_move'),step('b',1,'Pin','mesh.extrude_region_move'),
  step('c',2,'Body','object.modifier_add',{name:'Pin'}),step('cs',2,'Body','object.modifier_set',{name:'Pin'}),step('d',3,'Body','mesh.bevel')];
const op=(id,object,seq,name)=>({id,operator:name,args:{object,recorded:{op:name,seq}}});
const model={id:'m',operations:[op('o0','Body',0,'x'),op('o1','Pin',1,'x'),op('o2','Body',2,'object.modifier_add'),op('o3','Body',3,'mesh.bevel')],
  frames:{},content:{steps:{},chapters:[],follow_units:[{id:'u',title:'Old',step_ids:['o0','o1','o2','o3']}]},blender_lesson:{steps}};

test("a lesson's modules are the sections, in the lesson's order",()=>{
  const modules=[{id:'m1',kind:'make',title:'Make the body',step_ids:['a']},{id:'m2',kind:'make',title:'Make the pin',step_ids:['b']},
    {id:'m3',kind:'cut',title:'Cut the pin',step_ids:['c','cs']},{id:'m4',kind:'round',title:'Round the body',step_ids:['d']}];
  const out=Placed.apply(model,{steps,modules,placed:true});
  assert.deepEqual(out.content.follow_units.map(u=>[u.kind,u.title,u.step_ids]),[['make','Make the body',['o0']],['make','Make the pin',['o1']],['cut','Cut the pin',['o2']],['round','Round the body',['o3']]]);
});
test('without modules the units stay',()=>{
  assert.deepEqual(Placed.apply(model,{steps,placed:true}).content.follow_units.map(u=>u.title),['Old']);
});
test('the AI only names modules: long, numbered or repeated names are not used',()=>{
  const reply={modules:[{key:'1',name:'Make the pin',goal:'It makes room for a bolt.'},{key:'2',name:'make the pin',goal:''},{key:'3',name:'Copy 200 pins',goal:'x'},{key:'9',name:'Unknown'}]};
  assert.deepEqual(checkModules(reply,[{key:'1'},{key:'2'},{key:'3'}]),{1:{name:'Make the pin',goal:'It makes room for a bolt.'}});
});
