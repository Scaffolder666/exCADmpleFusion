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
test('the first sentence waits for voices that come late, and is not lost',async()=>{
  const spoken=[];let voices=[];globalThis.SpeechSynthesisUtterance=function(t){this.text=t};
  globalThis.speechSynthesis={getVoices:()=>voices,speak:u=>spoken.push(u.text),cancel(){}};
  V.say('late','One.');assert.deepEqual(spoken,[]);assert.equal(V.busy(),true);
  voices=[v('Ava')];await new Promise(r=>setTimeout(r,150));assert.deepEqual(spoken,['One.']);
  V.stop();voices=[];V.say('gone','Two.');V.stop();voices=[v('Ava')];await new Promise(r=>setTimeout(r,150));assert.deepEqual(spoken,['One.']);
  delete globalThis.speechSynthesis;delete globalThis.SpeechSynthesisUtterance;
});
test('switching the voice on again says the step that is playing',()=>{
  const spoken=[];globalThis.SpeechSynthesisUtterance=function(t){this.text=t};
  globalThis.speechSynthesis={getVoices:()=>[v('Ava')],speak:u=>spoken.push(u.text),cancel(){}};
  V.toggle();V.say('s','One.');V.toggle();V.say('s','One.');assert.deepEqual(spoken,['One.']);V.stop();
  delete globalThis.speechSynthesis;delete globalThis.SpeechSynthesisUtterance;
});
test('a voice that makes no sound does not hold the video, and the next sentence gets another voice',async()=>{
  const used=[];let mute=true;globalThis.SpeechSynthesisUtterance=function(t){this.text=t};
  globalThis.speechSynthesis={getVoices:()=>[v('Ava'),v('Samantha')],speak:u=>{used.push(u.voice.name);if(!mute)u.onstart()},cancel(){},resume(){}};
  V.stop();V.say('h1','One.');assert.equal(V.busy(),true);await new Promise(r=>setTimeout(r,1700));assert.equal(V.busy(),false);
  mute=false;V.say('h2','Two.');assert.deepEqual(used,['Ava','Samantha']);await new Promise(r=>setTimeout(r,1700));assert.equal(V.busy(),true);V.stop();
  delete globalThis.speechSynthesis;delete globalThis.SpeechSynthesisUtterance;
});
