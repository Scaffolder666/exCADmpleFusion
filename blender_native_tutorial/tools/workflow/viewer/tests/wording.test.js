const test=require('node:test');
const assert=require('node:assert/strict');
const handler=require('../api/wording.js');
const {checkWording}=require('../api/_lib/wording.js');

test('prompt writes for a 14-year-old beginner, plainly, keeping every fact',()=>{
  for(const s of ['14-year-old who has never used Blender','Keep every number, unit, key and menu name','Keep part names exactly','No hedging','Never invent a reason'])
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
