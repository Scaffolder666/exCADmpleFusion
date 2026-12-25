const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const S=require('../assets/teaching_suggestions.js');
const html=fs.readFileSync(path.join(__dirname,'../index.html'),'utf8');
test('opening or exporting a lesson never asks the AI for teaching hints',()=>assert.doesNotMatch(html,/api\/teaching/));
test('a step shows the author\'s or the AI\'s words and its reason, never a sentence made from the axis',()=>{
  assert.doesNotMatch(html,/ExcamTaskWords/);
  assert.match(html,/if\(t\.why\)h\+=/);
});
test('a grouping saved before the dependency format is used again',()=>assert.match(html,/asmCache\[cacheKey\]\|\|asmCache\[m\.id\]/));
test('the author\'s own notes are exported as edited',()=>{
  const store={notes:{s:[{module:'designGoal',body:'Make the opening.',level:'high',evidence:['step:0']},{body:'Free note'}]}};
  S.syncModules(store);
  assert.equal(store.modules.s.designGoal.text,'Make the opening.');
  store.notes.s[0].body='Edited goal';S.syncModules(store);
  assert.equal(store.modules.s.designGoal.text,'Edited goal');
});
test('an older generated note stays beside the step it is about',()=>{
  assert.equal(S.placement({origin:'ai',module:'operations'},0,8),null);
  assert.equal(S.placement({origin:'ai',kind:'tip',evidence:['step:4']},0,8),4);
  assert.equal(S.placement({origin:'ai',module:'operations',authored:true},0,8),'section');
});
