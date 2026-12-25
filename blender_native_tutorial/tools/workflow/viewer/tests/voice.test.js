const test=require('node:test');const assert=require('node:assert/strict');
const V=require('../assets/voice.js');
const v=(name,lang='en-US',x={})=>({name,lang,localService:true,...x});
test('the most natural English voice is chosen, Ava first, as in the Blender player',()=>{
  assert.equal(V.pick([v('Samantha'),v('Zoe (Premium)'),v('Ava (Premium)'),v('Ava (Enhanced)')]).name,'Ava (Premium)');
  assert.equal(V.pick([v('Tingting','zh-CN',{default:true}),v('Google US English','en-US',{localService:false}),v('Samantha')]).name,'Samantha');
  assert.equal(V.pick([v('Tingting','zh-CN')]),null);
});
test('a sentence is said once, and the next one waits for it',()=>{
  const spoken=[];let last;globalThis.SpeechSynthesisUtterance=function(t){this.text=t};
  globalThis.speechSynthesis={getVoices:()=>[v('Ava')],speak:u=>{spoken.push(u.text);last=u},cancel(){}};
  assert.equal(V.say('a','One.'),true);assert.equal(V.say('a','One.'),true);assert.equal(V.busy(),true);
  assert.equal(V.say('b','Two.'),false);last.onend();assert.equal(V.say('b','Two.'),true);
  assert.deepEqual(spoken,['One.','Two.']);V.stop();assert.equal(V.busy(),false);
  V.toggle();V.say('c','Three.');assert.equal(spoken.length,2);V.toggle();
  delete globalThis.speechSynthesis;delete globalThis.SpeechSynthesisUtterance;
});
