// One Gemini JSON call for the Studio's AI helpers. Thinking is kept low: grouping and rewording need no long
// reasoning, and thinking tokens are billed as output. A model that refuses the setting (HTTP 400) is asked again without it.
const THINK={thinkingConfig:{thinkingLevel:process.env.GEMINI_THINKING_LEVEL||'low'}};

async function geminiJson({key,model,system,user,temperature,timeout,usage}){
  const call=extra=>fetch('https://generativelanguage.googleapis.com/v1beta/models/'+encodeURIComponent(model)+':generateContent',{method:'POST',
    headers:{'x-goog-api-key':key,'Content-Type':'application/json'},
    body:JSON.stringify({systemInstruction:{parts:[{text:system}]},contents:[{role:'user',parts:[{text:user}]}],
      generationConfig:{responseMimeType:'application/json',temperature,...extra}}),signal:AbortSignal.timeout(timeout)});
  let r=await call(THINK);
  if(r.status===400)r=await call({});
  if(!r.ok){const e=new Error('Gemini HTTP '+r.status);e.gemini=true;throw e}
  const data=await r.json();
  if(usage&&data.usageMetadata)Object.assign(usage,data.usageMetadata);   // token counts, for measuring cost
  return JSON.parse((data.candidates?.[0]?.content?.parts||[]).filter(p=>!p.thought).map(p=>p.text||'').join(''));
}

module.exports={geminiJson,THINK};
