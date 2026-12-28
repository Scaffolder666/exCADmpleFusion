const test=require('node:test');
const assert=require('node:assert/strict');
const H=require('../assets/hiding.js');
const cube=(x,y,z,a,b,c)=>{const v=[];for(let i=0;i<8;i++)v.push(x+(i&4?a:-a),y+(i&2?b:-b),z+(i&1?c:-c));
  return {v,t:[0,1,3,0,3,2,4,6,7,4,7,5,0,4,5,0,5,1,2,3,7,2,7,6,0,2,6,0,6,4,1,5,7,1,7,3]}};
const op=(id,object,name,seq,mode='OBJECT')=>({id,args:{object,recorded:{op:name,mode,seq}}});
const ops=[op('a','Plate','object.primitive_draw',1),op('b','Pin','object.primitive_draw',2),op('c','Pin','transform.translate',3),
  op('d','Pin2','object.duplicate',4),op('e','Base','object.primitive_draw',5)];
ops[2].args.recorded.place='push';
const m={operations:ops,frames:{a:cube(0,0,0,5,1,5),b:cube(0,-9,0,1,2,1),c:cube(0,9,0,1,2,1),d:cube(0,14,0,1,2,1),e:cube(0,0,-9,9,9,1)}};
const src=o=>o.id==='d'?'Pin':'',plan=(e={})=>H.plan(ops,H.inTheWay(m,new Set()),o=>e[o.id],src);

test('a part pushed through another one: that one is hidden, also while copies are made',()=>{
  assert.deepEqual(plan(),['','','Plate','Plate','']);
});
test('a push that ends inside the part, or beside it, hides nothing',()=>{
  const inside={...m,frames:{...m.frames,c:cube(0,0,0,1,2,1)}},beside={...m,frames:{...m.frames,b:cube(8,-9,0,1,2,1),c:cube(8,9,0,1,2,1)}};
  assert.equal(H.inTheWay(inside,new Set()).size,0);assert.equal(H.inTheWay(beside,new Set()).size,0);
  assert.equal(H.inTheWay(m,new Set(['Plate'])).size,0);
});
test('a part that is only moved past others hides nothing',()=>{
  const moved=ops.map(o=>o.id==='c'?op('c','Pin','transform.translate',3):o);
  assert.equal(H.inTheWay({...m,operations:moved},new Set()).size,0);
});
test('the author takes it away or chooses another part',()=>{
  assert.deepEqual(plan({c:''}),['','','','','']);
  assert.deepEqual(plan({d:''}),['','','Plate','','']);
  assert.deepEqual(plan({e:'Plate'}),['','','Plate','Plate','Plate']);
  assert.equal(H.can(op('x','Pin','mesh.inset',9,'EDIT')),false);
});
test('the lesson says when to hide and when to bring back',()=>{
  const L={steps:ops.map((o,i)=>({part:o.args.object,object:'p'+i,rec:o.args.recorded.seq}))};
  H.write(L,ops,plan(),o=>String(o.args.recorded.seq));
  assert.deepEqual(L.steps.map(s=>[s.hide,s.show]),[[undefined,undefined],[undefined,undefined],[['p0'],undefined],[undefined,['p0']],[undefined,undefined]]);
});
