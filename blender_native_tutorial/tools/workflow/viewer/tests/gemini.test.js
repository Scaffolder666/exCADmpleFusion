const test=require('node:test'),assert=require('node:assert');
const {geminiJson}=require('../api/_lib/gemini');
const reply=(status,obj)=>({ok:status<300,status,json:async()=>obj});
const ok={candidates:[{content:{parts:[{text:'thinking…',thought:true},{text:'{"a":1}'}]}}]};

test('asks for low thinking and reads only the answer',async()=>{
  const sent=[];global.fetch=async(u,o)=>{sent.push(JSON.parse(o.body));return reply(200,ok)};
  assert.deepStrictEqual(await geminiJson({key:'k',model:'m',system:'s',user:'u',temperature:.2,timeout:1000}),{a:1});
  assert.strictEqual(sent.length,1);assert.strictEqual(sent[0].generationConfig.thinkingConfig.thinkingLevel,'low');
});
test('a model that refuses the thinking setting is asked again without it',async()=>{
  const sent=[];global.fetch=async(u,o)=>{sent.push(JSON.parse(o.body));return sent.length===1?reply(400,{}):reply(200,ok)};
  assert.deepStrictEqual(await geminiJson({key:'k',model:'m',system:'s',user:'u',temperature:.2,timeout:1000}),{a:1});
  assert.strictEqual(sent.length,2);assert.strictEqual(sent[1].generationConfig.thinkingConfig,undefined);
});
test('other errors keep the HTTP status',async()=>{
  global.fetch=async()=>reply(402,{});
  await assert.rejects(geminiJson({key:'k',model:'m',system:'s',user:'u',temperature:.2,timeout:1000}),/Gemini HTTP 402/);
});
