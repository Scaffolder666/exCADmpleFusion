// What moves between two recorded shapes. The code of index.html, run as written there.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8'),at=html.indexOf('const TWEEN_N='),src=html.slice(at,html.indexOf('\n// What turns red',at));
const plan=(op,B,A)=>new Function('M','beforeMesh','bounds',src+';return tweenPlan(0)')({id:'m',operations:[{id:'a',args:{recorded:op?{op,props:{}}:{}}}],frames:{a:A}},()=>B,()=>({r:1}));
const v=[0,0,0,1,0,0,1,1,0,0,1,0],moved=v.map(x=>x+1),before={v,t:[0,1,2,0,2,3]},other={v:moved,t:[0,1,3,1,2,3]};

test('a cut that leaves as many vertices as before does not pull the part out of shape',()=>{
  assert.equal(plan('object.modifier_add',before,other),null);
  assert.equal(plan('',before,other),null);            // a saved modifier has no operator
});
test('a move still slides, also when Blender splits its faces another way',()=>{
  assert.equal(plan('transform.translate',before,other).kind,'slide');
  assert.equal(plan('object.modifier_add',before,{v:moved,t:before.t}).kind,'slide');
});
