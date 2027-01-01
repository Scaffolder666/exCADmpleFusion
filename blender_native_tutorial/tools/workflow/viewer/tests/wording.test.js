const test=require('node:test');
const assert=require('node:assert/strict');
const handler=require('../api/wording.js');
const {checkWording}=require('../api/_lib/wording.js');

test('prompt writes for a 14-year-old beginner, plainly, keeping every fact',()=>{
  for(const s of ['14-year-old who has never used Blender','Keep every number, unit, key and menu name','Keep part names exactly','No hedging','Never invent a purpose'])
    assert.ok(handler.prompt().includes(s),s);
  assert.doesNotMatch(handler.prompt(),/20\d\d-\d\d|user (decision|request)/i);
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
  for(const s of ['"why"','"goal"','only numbers that appear','Never invent a purpose'])assert.ok(handler.prompt().includes(s),s);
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

test('a name is not said twice in a row, and the prompt has no reason to copy',()=>{
  const out=checkWording({steps:[{key:'1',title:'Extrude the Top mounting plate plate',how:'Press E, then Z, type 5, Enter.'}]},
    [{key:'1',part:'Top mounting plate',how:'Press E, then Z, type 5, Enter.'}]);
  assert.equal(out[0].title,'Extrude the Top mounting plate');
  assert.ok(!handler.prompt().includes('nothing hides it'));
});

test('the same reason is given once in a lesson; what the author wrote stays',()=>{
  const html=require('node:fs').readFileSync(__dirname+'/../index.html','utf8');
  const src=html.slice(html.indexOf('function text(o)'),html.indexOf('// Plain wording from the AI'));
  const M={operations:['a','b','c'].map(id=>({id})),content:{steps:{}}},edits={c:{why:'Same.'}};
  const text=new Function('M','words','wordCount','wordOf','st',src+';return text')(M,{},0,()=>({why:'Same.'}),()=>({steps:edits}));
  assert.deepEqual(M.operations.map(o=>text(o).why),['Same.','','Same.']);
});

test('a step that turns something is never called Spin, the real Spin keeps its name',()=>{
  const one=(op,x,more={})=>checkWording({steps:[{key:'1',title:'Turn it',how:'Press R.',...x}]},[{key:'1',part:'',how:'Press R.',op,...more}])[0];
  assert.equal(one('transform.rotate',{do:'Spin the second foot around.'}).do,'Turn the second foot around.');
  assert.equal(one('transform.rotate',{title:'Keep spinning it',do:'It spins.'}).title,'Keep turning it');
  assert.equal(one('mesh.spin',{do:'Spin the outline all the way round.'}).do,'Spin the outline all the way round.');
  assert.equal(one('object.duplicate',{do:'Copy the Servo horns.001.'}).do,'Copy the Servo horns.');
});
test('a Boolean is not called Bevel, which is another tool',()=>{
  const how='Add Modifier ▸ Generate ▸ Boolean. Set Object Cone.',one=(x,h)=>checkWording({steps:[{key:'1',title:'Cut it',how:h,...x}]},[{key:'1',part:'',how:h}])[0];
  assert.equal(one({title:'Bevel the hole rim'},how).title,'Cut the hole rim');
  assert.equal(one({title:'Bevel the hole rim'},'Press B.').title,'Bevel the hole rim');
});
test('a Bevel of a few edges speaks of exactly those',()=>{
  const say=(edges,text)=>checkWording({steps:[{key:'1',title:'Round it',how:'Press B.',do:text}]},[{key:'1',part:'',how:'Press B.',op:'mesh.bevel',edges}])[0].do;
  assert.equal(say(4,'Smooth off all sharp borders.'),'Round these four edges.');
  assert.equal(say(4,'Smooth down the two selected outer edges.'),'Round these four edges.');
  assert.equal(say(4,'Bevel the edge into a smooth arc.'),'Round these four edges.');
  assert.equal(say(1,'Round the corners.'),'Round this edge.');
  assert.equal(say(24,'Round every edge.'),'Round these edges.');
  assert.equal(say(4,'Make the four corners round.'),'Make the four corners round.');
  assert.equal(say(0,'Smooth off all sharp borders.'),'Smooth off all sharp borders.');     // not one fixed number: nothing to check
});

test('the AI gets the cards of the skills in its steps, and what earlier chapters taught',()=>{
  const {SKILLS}=require('../api/_prompts/wording.js'),p=handler.prompt([{skill:'cut'},{skill:'move'},{skill:'cut'},{skill:'other'}].filter(s=>s.skill!=='other'),['pull','nonsense']);
  assert.deepEqual([...p.matchAll(/^- ([a-z ]+): it /gm)].map(m=>m[1]),['cut','move']);
  assert.match(p,/Earlier chapters taught: pull\./);
  assert.ok(!handler.prompt([{skill:'cut'}]).includes('Earlier chapters'));
  for(const c of Object.values(SKILLS))assert.ok(c.what&&c.see&&c.not&&c.like.split(' ').length<=10&&!/\d/.test(c.like));
  // the names the service writes on the steps (modules.py)
  assert.deepEqual(Object.keys(SKILLS).sort(),['apply','close','copy','cut','divide','given','inset','intersect','join','move','outline','pull','repeat','rotate','round','scale','sides','start','thicken','turn round']);
});
test('steps without a known skill get every card',()=>{
  const all=Object.keys(require('../api/_prompts/skills.js')).length,n=p=>[...p.matchAll(/^- [a-z ]+: it /gm)].length;
  assert.equal(n(handler.prompt([{skill:'cut'},{}])),all);assert.equal(n(handler.prompt()),all);
});
