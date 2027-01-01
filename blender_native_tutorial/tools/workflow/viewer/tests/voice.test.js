const test=require('node:test');const assert=require('node:assert/strict');
const V=require('../assets/voice.js');
const nap=ms=>new Promise(r=>setTimeout(r,ms));
let asked,played,audio,answer,allowed,clicks;
function browser(){asked=[];played=[];clicks=[];audio=null;answer={ok:true};allowed=true;
  globalThis.fetch=async u=>{asked.push(decodeURIComponent(u.split('text=')[1]));return{...answer,blob:async()=>asked.at(-1)}};
  globalThis.URL.createObjectURL=b=>b;
  globalThis.document={addEventListener:(_,f)=>clicks.push(f)};
  globalThis.Audio=function(){audio=this;this.pause=()=>{};this.play=async()=>{if(!allowed)throw Object.assign(new Error(),{name:'NotAllowedError'});played.push(this.src)}};
  V.from('http://service')}
test('a sentence is said once, and the next one waits for it',async()=>{
  browser();assert.equal(V.say('a','One.'),true);assert.equal(V.say('a','One.'),true);await nap(5);
  assert.deepEqual(played,['One.']);assert.equal(V.busy(),true);assert.equal(V.say('b','Two.'),false);
  audio.onended();assert.equal(V.say('b','Two.'),true);await nap(5);assert.deepEqual(played,['One.','Two.']);
  V.stop();assert.equal(V.busy(),false);
});
test('a sentence fetched early is not asked for twice',async()=>{
  browser();V.ready(['Three.','']);await nap(5);V.say('c','Three.');await nap(5);assert.deepEqual(asked,['Three.']);assert.deepEqual(played,['Three.']);V.stop();
});
test('a busy service is asked again, and the sentence is still said',async()=>{
  browser();V.again.splice(0,2,1,1);answer={ok:false,status:503};V.say('r','Nine.');await nap(0);answer={ok:true};await nap(15);
  assert.equal(asked.length,2);assert.deepEqual(played,['Nine.']);V.stop();
});
test('without the service the video goes on, and the next try asks again',async()=>{
  browser();answer={ok:false,status:503};V.say('d','Four.');await nap(30);assert.equal(asked.length,3);assert.equal(V.busy(),false);assert.deepEqual(played,[]);
  answer={ok:true};V.stop();V.say('d','Four.');await nap(5);assert.deepEqual(played,['Four.']);V.stop();
});
test('a sentence that the browser blocked is said after the first click',async()=>{
  browser();allowed=false;V.say('e','Five.');await nap(5);assert.equal(V.busy(),false);assert.equal(clicks.length,1);
  allowed=true;V.say('e','Five.');await nap(5);assert.deepEqual(played,[]);clicks[0]();V.say('e','Five.');await nap(5);assert.deepEqual(played,['Five.']);V.stop();
});
test('a sentence that arrives after stop is not said; the voice can be switched off',async()=>{
  browser();V.say('f','Six.');V.stop();await nap(5);assert.deepEqual(played,[]);
  V.toggle();V.say('g','Seven.');V.ready(['Eight.']);await nap(5);assert.deepEqual(asked,['Six.']);V.toggle();V.say('g','Seven.');await nap(5);assert.deepEqual(played,['Seven.']);V.stop();
});
