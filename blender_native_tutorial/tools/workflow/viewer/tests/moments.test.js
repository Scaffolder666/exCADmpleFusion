const test=require('node:test'),assert=require('node:assert/strict');
const {split,say}=require('../assets/moments.js');
const rec=(object,op,mode='OBJECT')=>({operator:op,args:{object,recorded:{op,mode}}});
const mod=(object,type,changed)=>({operator:'Blender '+type,args:{object,modifier:type,changed}});
const ops=[rec('MountHoles','mesh.primitive_cylinder_add'),rec('MountHoles','transform.resize'),rec('MountHoles','object.transform_apply'),rec('MountHoles','transform.translate'),
  mod('MountHoles','Array',[]),mod('MountHoles','Array',[]),rec('Base','mesh.primitive_cube_add'),rec('Base','transform.resize'),
  mod('Base','Boolean',[['Object','MountHoles'],['Operation','Difference']]),mod('Base','Boolean',[['Object','Screw2']]),mod('Base','Boolean',[['Object','Foot'],['Operation','Union']]),
  rec('Base','mesh.inset','EDIT'),rec('Base','mesh.extrude_region_move','EDIT')];
test('block, size and place are one moment; cuts in a row are one; every operation is in exactly one',()=>{
  const m=split(ops,0,ops.length-1);
  assert.deepEqual(m.map(x=>[x.start,x.end,x.kind]),[[0,3,'make'],[4,5,'copy'],[6,7,'make'],[8,9,'cut'],[10,10,'join'],[11,12,'pull']]);
  assert.deepEqual(m.flatMap(x=>Array.from({length:x.end-x.start+1},(_,j)=>x.start+j)),ops.map((_,i)=>i));
});
test('sentences say what happens: no axis, no tool name',()=>{
  const t=split(ops,0,ops.length-1).map(m=>say(m,ops));
  assert.equal(t[0],'Make the mount holes: add a cylinder, size it and move it into place.');
  assert.equal(t[3],'Cut the mount holes and the screw 2 out of the base.');
  assert.equal(t[5],'Draw a smaller outline on the base and pull it out.');
  t.forEach(x=>{assert.doesNotMatch(x,/\b[XYZ]\b|scale|array|boolean|extrude|inset|bevel/i)});
});
test('a quiet line is shorter',()=>assert.equal(say(split(ops,0,3)[0],ops,true),'Make the mount holes'));
test('a moment never crosses a section',()=>assert.equal(split(ops,2,3)[0].kind,'place'));
test('a cutting shape is not called a hole before it has cut',()=>assert.equal(say({...split(ops,0,3)[0],cutter:true},ops,true),'Make the shape for the mount holes'));
test('many cuts in a row are counted, not listed',()=>{const o=['A','B','C','D'].map(n=>mod('Case','Boolean',[['Object',n]]));assert.equal(say(split(o,0,3)[0],o),'Cut 4 shapes out of the case.')});
test('sizing a whole part in Edit Mode still belongs to making it; one side is its own moment',()=>{
  const e=(op,all,value)=>({operator:op,args:{object:'Block',recorded:{op,mode:'EDIT',before:{all},props:{value}}}});
  const o=[rec('Block','start'),e('transform.resize',true,[2,1,1]),e('mesh.loopcut_slide',true),e('transform.resize',false,[.5,1,1]),e('mesh.spin',true),{operator:'Blender Solidify',args:{object:'Block',modifier:'Solidify'}}];
  assert.deepEqual(split(o,0,5).map(m=>say(m,o)),['Make the block: add a simple shape and size it.','Add lines around the block, to shape it there.','Choose one side of the block and make it smaller.','Sweep the shape around to form the block.','Give the block some thickness.'].flatMap(x=>[x]));
});
