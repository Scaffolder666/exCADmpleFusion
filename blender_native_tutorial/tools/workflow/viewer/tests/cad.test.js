const test=require('node:test'),assert=require('node:assert');
const {allowed}=require('../api/cad.js'),handler=require('../api/cad.js');
const good={aud:'https://excadmplefusion.vercel.app/api/cad',email:'931604795288-compute@developer.gserviceaccount.com',email_verified:'true',iss:'https://accounts.google.com'};
const google=(t,ok=true)=>async()=>({ok,json:async()=>t});
test('only the Blender service may use the key',async()=>{
  assert.equal(await allowed('t',google(good)),true);
  assert.equal(await allowed('',google(good)),false);
  assert.equal(await allowed('t',google(good,false)),false);
  for(const wrong of [{aud:'https://else.example'},{email:'someone@example.com'},{email_verified:'false'},{iss:'https://else.example'}])
    assert.equal(await allowed('t',google({...good,...wrong})),false);
});
test('a stranger gets no answer from the AI',async()=>{
  const old=[global.fetch,process.env.GEMINI_API_KEY];const asked=[];process.env.GEMINI_API_KEY='k';
  global.fetch=async u=>{asked.push(u);return {ok:false}};
  let code;const res={setHeader(){},status(c){code=c;return this},json(){return this}};
  try{await handler({method:'POST',headers:{authorization:'Bearer x'},body:{contents:[{}]}},res)}
  finally{global.fetch=old[0];if(old[1]===undefined)delete process.env.GEMINI_API_KEY;else process.env.GEMINI_API_KEY=old[1]}
  assert.equal(code,403);assert.equal(asked.length,1);
});
