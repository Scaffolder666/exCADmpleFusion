const test=require('node:test');
const assert=require('node:assert/strict');
const {apply}=require('../assets/placed.js');
const box=(c,h)=>[-1,1].flatMap(x=>[-1,1].flatMap(y=>[-1,1].flatMap(z=>[c[0]+x*h[0],c[1]+y*h[1],c[2]+z*h[2]])));
const op=(id,object,name,seq)=>({id,operator:name,source_name:object,args:{object,recorded:{op:name,props:{},mode:'OBJECT',seq}}});
const step=(id,part,operator,rec,args={})=>({id,part,operator,rec,args});
// a plate, and a pin that is pushed into it; the plate's Bevel comes last
const model=()=>({id:'m',title:'M',operations:[op('a','Plate','mesh.primitive_cube_add',0),op('b','Plate','transform.resize',1),
    {id:'c',operator:'Blender Bevel',source_name:'Plate',args:{object:'Plate',modifier:'Bevel'}},op('d','Pin','mesh.primitive_cube_add',3),op('e','Pin','transform.resize',4),op('f','Pin','transform.translate',5)],
  frames:Object.fromEntries([['a',[0,0,0],[1,1,1]],['b',[0,0,0],[9,9,1]],['c',[0,0,0],[9,9,1]],['d',[0,0,0],[1,1,1]],['e',[0,0,0],[1,1,4]],['f',[3,0,2],[1,1,4]]].map(([k,c,h])=>[k,{v:box(c,h),t:[0,1,2],s:[]}])),
  content:{steps:{},follow_units:[{id:'u1',title:'Size it',step_ids:['a','b']},{id:'u2',title:'Round it',step_ids:['c']}]},blender_lesson:{places:{},steps:[step('p1:add','Plate','object.primitive_add',0),step('p1:2','Plate','object.transform',1),step('p1:3','Plate','object.modifier_add',2,{name:'Bevel'}),
    step('p2:add','Pin','object.primitive_add',3),step('p2:2','Pin','object.transform',4),step('p2:3','Pin','object.transform',5)]}});
const draw=(id,part,rec,size,location,place)=>step(id,part,'object.primitive_draw',rec,{kind:'cube',params:{x:size[0],y:size[1],z:size[2]},location,rotation:[0,0,0],place});
const lesson=()=>({placed:true,steps:[draw('p1:add','Plate',0,[18,18,2],[0,0,0],'face'),draw('p2:add','Pin',3,[2,2,8],[3,0,5],'push'),
  step('p2:3','Pin','object.transform',5,{transform:'translate',value:[0,0,-3]}),step('p1:3','Plate','object.modifier_add',2,{name:'Bevel'})]});

test('the site shows the lesson: its steps, its order, the same shapes at the end',()=>{
  const m=model(),r=apply(m,lesson());
  assert.deepEqual(r.operations.map(o=>[o.source_name,o.operator]),[['Plate','Add Cube'],['Pin','Add Cube'],['Pin','Move (G)'],['Plate','Blender Bevel']]);
  const v=r.operations.map(o=>r.frames[o.id].v);
  assert.deepEqual(v[1],box([3,0,5],[1,1,4]));   // drawn in front
  assert.deepEqual(v[2],m.frames.f.v);           // and pushed to where it was modeled
  assert.equal(r.content.steps[r.operations[2].id].title,'Push the Pin in');
  assert.deepEqual(r.content.follow_units.map(u=>[u.title,u.step_ids.length]),[['Make the Plate',1],['Make the Pin',2],['Round it',1]]);
  assert.equal(m.operations.length,6);           // the recording itself is untouched
});
test('a lesson that does not fit the recorded shapes is not shown',()=>{
  const L=lesson();L.steps[1].args.location=[40,0,5];
  assert.equal(apply(model(),L),null);
});
test('a part turned beside the model lies there as it was drawn',()=>{
  const m=model();m.frames.f.v=box([3,0,2],[4,1,1]);const L=lesson();
  L.steps.splice(1,2,draw('p2:add','Pin',3,[2,2,8],[30,0,4],'beside'),step('p2:2','Pin','object.transform',4,{transform:'rotate',orient_axis:'Y',value:Math.PI/2}),
    step('p2:3','Pin','object.transform',5,{transform:'translate',value:[-27,0,-2]}));
  const r=apply(m,L),v=r.frames[r.operations[1].id].v,at=j=>v.filter((_,i)=>i%3===j);
  assert.ok(Math.abs(Math.max(...at(2))-8)<1e-9&&Math.abs(Math.min(...at(2)))<1e-9&&Math.abs(Math.max(...at(0))-31)<1e-9);
});
test('a part that stands on the floor is drawn on the floor; only a part on another one has a marked face',()=>{
  const how=z=>{const m=model();for(const k of ['a','b','c'])m.frames[k].v=box([0,0,z],[9,9,1]);const L=lesson();L.steps[0].args.location=[0,0,z];const r=apply(m,L);return r.content.steps[r.operations[0].id].how};
  assert.match(how(1),/on the floor, right where it goes/);assert.match(how(5),/on the coloured shape/);
});
test('a piece that is joined later is a part of its own in the lesson, also where the recording gives it the finished name',()=>{
  const m=model();for(const o of m.operations.slice(3)){o.args.object='Plate';o.source_name='Plate'}
  m.operations.push(m.operations.splice(2,1)[0]);          // the Bevel after the pin
  const r=apply(m,lesson());assert.equal(r.operations.length,4);
  assert.deepEqual(r.operations.map(o=>r.content.steps[o.id]?.title).slice(0,3),['Draw the Plate','Draw the Pin','Push the Pin in']);
});
test('a cut that was made fast later still says what it cuts with',()=>{
  const m=model();m.operations[2]=op('c','Plate','object.modifier_add',2);m.content.steps.c={title:'Add Modifier'};const L=lesson();
  L.steps[3].args={name:'Hole',type:'BOOLEAN',settings:{}};L.steps.push(step('p1:3s','Plate','object.modifier_set',2,{name:'Hole',settings:{object:{part:'p2'}}}));L.steps.filter(s=>s.part==='Pin').forEach(s=>{s.object='p2'});
  const r=apply(m,L),o=r.operations.at(-1);
  assert.equal(r.content.steps.c.title,'Cut with a Boolean · Pin');
  assert.deepEqual([o.operator,o.args.modifier,o.args.changed,o.args.recorded.seq],['Blender Boolean','Hole',[['Object','Pin']],2]);
});

test('a saved modifier stands where the lesson has it, once',()=>{
  const m=model();m.operations=[...m.operations.slice(0,2),op('s','Plate','modifier.settings',7),{...m.operations[2]},{id:'r',operator:'Blender Array',source_name:'Plate',args:{object:'Plate',modifier:'Array'}}];
  for(const o of m.operations)m.frames[o.id]=m.frames[o.id]||m.frames.b;
  m.blender_lesson.steps=m.blender_lesson.steps.filter(s=>s.part==='Plate');
  const L=lesson();L.steps=[...L.steps.filter(s=>s.part==='Plate'),step('p1:7','Plate','object.modifier_add',6,{name:'Array'}),step('p1:8','Plate','object.modifier_set',7,{name:'Array'})];
  assert.deepEqual(apply(m,L).operations.slice(-2).map(o=>o.args.modifier),['Bevel','Array']);
});
test('the card says the sentence Blender will show',()=>{
  const L=lesson();L.steps.find(s=>s.args?.name==='Bevel').do='Give the plate a Bevel: the tool that rounds sharp edges.';
  const r=apply(model(),L);assert.equal(r.content.steps.c.do,'Give the plate a Bevel: the tool that rounds sharp edges.');
});

test('a set of parts that comes again is one step, with all its copies in the picture',()=>{
  const m=model();m.operations.push(op('g','Plate.001','object.duplicate_move',6),op('h','Pin.001','object.duplicate_move',7));
  m.frames.g={v:box([40,0,0],[9,9,1]),t:[0,1,2],s:[]};m.frames.h={v:box([43,0,2],[1,1,4]),t:[0,1,2],s:[]};
  const L=lesson();L.steps.push({...step('p4:1','Pin.001','object.duplicate',7,{source:'p2',orient:'GLOBAL',value:[40,0,0],with:[{source:'p1',object:'p3',part:'Plate.001',rec:6}]}),do:'We need the same 2 parts once more.'});
  const r=apply(m,L),o=r.operations.at(-1);
  assert.equal(r.operations.length,5);assert.equal(o.id,'h');
  assert.deepEqual(r.frames.h.v,[...m.frames.h.v,...m.frames.g.v]);assert.deepEqual(r.frames.h.t,[0,1,2,8,9,10]);
  assert.deepEqual(r.frames.h.from,[...m.frames.f.v,...box([0,0,0],[9,9,1])]);          // it slides out of the first set
  assert.equal(r.content.steps.h.title,'Copy the whole set');assert.equal(r.content.steps.h.do,'We need the same 2 parts once more.');
  assert.equal(m.frames.h.v.length,24);                    // the recording itself is untouched
});
