const test=require('node:test');
const assert=require('node:assert/strict');
const handler=require('../api/wording.js');
const {checkWording}=require('../api/_lib/wording.js');

test('prompt writes for a 14-year-old beginner, plainly, keeping every fact',()=>{
  for(const s of ['14-year-old who has never used Blender','Keep every number, unit, key and menu name','Keep part names exactly','No hedging','Never invent a purpose'])
    assert.ok(handler.PROMPT.includes(s),s);
  assert.doesNotMatch(handler.PROMPT,/20\d\d-\d\d|user (decision|request)/i);
});

test('a reply that drops or changes a number keeps the draft; a faithful one is used',()=>{
  const steps=[{key:'10',part:'Crankshaft',how:'Press S, type 0.15, Enter. Then S, then Z, type 15, Enter.'},
               {key:'11',part:'Crankshaft',how:'Press R, then X, type 90, Enter.'},
               {key:'12',part:'Rod',how:'Press Ctrl+A ▸ Scale.'}];
  const out=checkWording({steps:[
    {key:'10',title:'Make the Crankshaft long',how:'Press S, type 0.15 and Enter to shrink the Crankshaft. Then S, Z, type 15, Enter to stretch it.'},
    {key:'11',title:'Turn the Crankshaft',how:'Press R, then X, type 45, Enter.'},
    {key:'12',title:'Lock the size',how:'Press Ctrl+A and pick Scale.'}]},steps);
  assert.equal(out[0].title,'Make the Crankshaft long');
  assert.equal(out[1].kept,true);          // 90 became 45
  assert.equal(out[2].kept,true);          // the part name Rod is missing
});

test('a reason or goal with a number the drafts do not have is dropped',()=>{
  const {checkGoals}=require('../api/_lib/wording.js');
  const steps=[{key:'1',part:'MountHoles',how:'Press S, then Z, type 7.303, Enter.'},{key:'2',part:'MountHoles',how:'Set Count to 2.'}];
  const out=checkWording({steps:[{key:'1',title:'Make MountHoles tall',how:'Press S, then Z, type 7.303, Enter.',why:'It is taller than the Base, so it cuts through.'},
                                 {key:'2',title:'Copy the MountHoles',how:'Set Count to 2.',why:'4 holes for 4 bolts'}]},steps);
  assert.equal(out[0].why,'It is taller than the Base, so it cuts through.');
  assert.equal(out[1].why,undefined);
  assert.deepEqual(checkGoals({parts:[{name:'MountHoles',goal:'one cylinder copied 2 times each way'},{name:'Other',goal:'x'}]},steps),{MountHoles:'one cylinder copied 2 times each way'});
  assert.deepEqual(checkGoals({parts:[{name:'MountHoles',goal:'6 holes'}]},steps),{});
});
test('prompt asks for a reason per step and a goal per part, from evidence only',()=>{
  for(const s of ['"why"','"goal"','only numbers that appear','Never invent a purpose'])assert.ok(handler.PROMPT.includes(s),s);
});

test('rejects changed axes, units, signs, added numbers and command order',()=>{
  const step={key:'1',part:'Base',how:'Press S, then Z, type -15 mm, Enter.'};
  for(const how of [
    'Press S, then X, type -15 mm, Enter.',
    'Press S, then Z, type -15 cm, Enter.',
    'Press S, then Z, type 15 mm, Enter.',
    'Press S, then Z, type -15 mm, Enter. Add 90.',
    'Press Z, then S, type -15 mm, Enter.'
  ]){
    const [out]=checkWording({steps:[{key:'1',title:'Scale Base',how}]},[step]);
    assert.equal(out.kept,true,how);
  }
  assert.equal(checkWording({steps:[{key:'1',title:'Scale Base',how:'Press S, then Z, type -15 mm, Enter to scale the Base.'}]},[step])[0].kept,undefined);
});

test('preserves menu paths',()=>{
  const step={key:'1',part:'Base',how:'Choose Mesh ▸ Cube.'};
  assert.equal(checkWording({steps:[{key:'1',title:'Add Base',how:'Choose Mesh ▸ Sphere.'}]},[step])[0].kept,true);
});
