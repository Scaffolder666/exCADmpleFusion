const test=require('node:test');
const assert=require('node:assert/strict');
const {summary}=require('../assets/ways.js');
const {normalize,PROMPT}=require('../api/ways.js');

const spot=(on,far,axis,through)=>({on,far,axes:[[1,0,0],[0,1,0],axis],seen:[[[],axis]],...(through?{through}:{})});
const lesson={steps:[
  {object:'a',part:'Plate',operator:'object.primitive_add',args:{}},
  {object:'b',part:'Shaft',operator:'object.primitive_add',args:{}},
  {object:'c',part:'Hole',operator:'object.primitive_add',args:{}},
  {object:'a',part:'Plate',operator:'object.modifier_add',args:{settings:{object:{part:'c'}}}},
  {object:'d',part:'Plate2',operator:'object.duplicate',args:{source:'a'}},
  {object:'e',part:'Fan',operator:'object.primitive_add',args:{}}],
 places:{box:[[0,0,0],[30,40,0]],cuts:['c'],parts:{
  b:{kind:'cylinder',size:[4,4,20.04],mid:[0,0,5],spots:[spot('a',90,[0,0,1]),spot('a',20,[0,-1,0],['e']),spot('a',0,[-.7,0,.7]),spot('a',5,[0,0,1],['d']),{...spot('a',6,[0,0,1]),seen:[[['d'],[0,0,1]]]},spot('e',1,[0,0,1])]},
  c:{kind:'cylinder',size:[4,4,4],mid:[0,0,0],spots:[]}}}};
const outline={assemblies:[{title:'Frame',parts:['Plate','Hole','Plate2']},{title:'Crank',parts:['Shaft']},{title:'Fan',parts:['Fan']}]};

test('the AI sees the parts in order, with the places Blender measured, nearest first, and only those free when its turn comes',()=>{
  const s=summary(lesson,outline);
  assert.equal(s.size,50);
  assert.deepEqual(s.parts.map(p=>p.name),['Plate','Hole','Plate2','Shaft','Fan']);
  assert.equal(s.parts[1].cuts_a_hole_in,'Plate');
  assert.equal(s.parts[2].copy_of,'Plate');
  assert.equal(s.parts[1].ways,undefined);
  assert.deepEqual(s.parts[3].ways,[{id:2,draw_on:'slanted top face of Plate',push:0},{id:1,draw_on:'front face of Plate',push:20}]);
  assert.equal(summary({steps:[]},outline),null);
});

test('only a way that was offered is taken',()=>{
  const parts=summary(lesson,outline).parts;
  assert.deepEqual(normalize({ways:[{part:'Shaft',way:1},{part:'Hole',way:'beside'},{part:'Ghost',way:0}]},parts),{Shaft:1});
  assert.deepEqual(normalize({ways:[{part:'Shaft',way:0}]},parts),{});
  assert.deepEqual(normalize({ways:[{part:'Shaft',way:'beside'}]},parts),{Shaft:'beside'});
  assert.deepEqual(normalize(null,parts),{});
});

test('the prompt is plain English without notes to ourselves',()=>{
  assert.match(PROMPT,/^[\x00-\x7f]*$/);
  assert.doesNotMatch(PROMPT,/20\d\d-\d\d|user (decision|request)/i);
});
