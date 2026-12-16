const test=require('node:test');
const assert=require('node:assert/strict');
const handler=require('../api/translate.js');

function response(){return {code:200,body:null,headers:{},setHeader(k,v){this.headers[k]=v},status(n){this.code=n;return this},json(v){this.body=v;return this}}}
async function call(features, plan){
  const previous=global.fetch, previousKey=process.env.GEMINI_API_KEY;
  process.env.GEMINI_API_KEY='test-only';
  global.fetch=async()=>({ok:true,json:async()=>({candidates:[{content:{parts:[{text:JSON.stringify(plan)}]}}]})});
  const res=response();
  try{await handler({method:'POST',body:{features}},res);return res}
  finally{global.fetch=previous;if(previousKey===undefined)delete process.env.GEMINI_API_KEY;else process.env.GEMINI_API_KEY=previousKey}
}

test('converts only exact source length expressions into executable Blender parameters',async()=>{
  const features=[{index:3,parameters:[{name:'Width',expression:'4 cm',value:4,unit:'cm'},{name:'Depth',expression:'1.5 in',value:3.81,unit:'cm'},{name:'Height',expression:'8 mm',value:0.8,unit:'cm'}]}];
  const plan={tasks:[{title:'Build block',source_indices:[3],unresolved:[],steps:[{title:'Block',instruction:'Create the block.',tool:'Mesh',blender_operation:{kind:'create_box',parameter_sources:{width_mm:{source_index:3,parameter_name:'Width'},depth_mm:{source_index:3,parameter_name:'Depth'},height_mm:{source_index:3,parameter_name:'Height'}}}}]}]};
  const res=await call(features,plan);assert.equal(res.code,200);
  const op=res.body.tasks[0].steps[0].blender_operation;
  assert.equal(op.execution_status,'ready');assert.deepEqual(op.parameters,{width_mm:40,depth_mm:38.1,height_mm:8});
  assert.equal(op.parameter_sources.width_mm.expression,'4 cm');
});

test('keeps nonliteral and unreferenced parameters unresolved',async()=>{
  const features=[{index:9,parameters:[{name:'Width',expression:'engine_width / 2',value:4,unit:'cm'}]}];
  const plan={tasks:[{title:'Build',source_indices:[9],unresolved:[],steps:[{instruction:'Make a box.',tool:'Mesh',blender_operation:{kind:'create_box',parameter_sources:{width_mm:{source_index:9,parameter_name:'Width'},depth_mm:{source_index:9,parameter_name:'NoDepth'},height_mm:{source_index:9,parameter_name:'Width'}}}}]}]};
  const res=await call(features,plan);assert.equal(res.code,200);
  assert.equal(res.body.tasks[0].steps[0].blender_operation.execution_status,'unresolved');
  assert.match(res.body.tasks[0].steps[0].unresolved,/missing or is not a literal/);
});

test('does not let a step cite a parameter from a different source step',async()=>{
  const features=[{index:4,parameters:[{name:'Width',expression:'4 mm'}]},{index:5,parameters:[{name:'Depth',expression:'3 mm'}]}];
  const plan={tasks:[{title:'Build',source_indices:[4,5],unresolved:[],steps:[{source_indices:[4],instruction:'Make the block.',tool:'Mesh',blender_operation:{kind:'create_box',parameter_sources:{width_mm:{source_index:4,parameter_name:'Width'},depth_mm:{source_index:5,parameter_name:'Depth'},height_mm:{source_index:4,parameter_name:'Width'}}}}]}]};
  const res=await call(features,plan);assert.equal(res.code,200);
  assert.equal(res.body.tasks[0].steps[0].blender_operation.execution_status,'unresolved');
  assert.match(res.body.tasks[0].steps[0].unresolved,/not attached to this tutorial step/);
});

test('rejects incomplete coverage and duplicate feature indices',async()=>{
  const features=[{index:1,parameters:[]},{index:2,parameters:[]}];
  const noCoverage={tasks:[{title:'Only first',source_indices:[1],unresolved:[],steps:[{instruction:'x',tool:'y'}]}]};
  assert.equal((await call(features,noCoverage)).code,502);
  const duplicate=await call([{index:1},{index:1}],{tasks:[]});assert.equal(duplicate.code,400);
});

test('returns an explicit missing-key status without calling Gemini',async()=>{
  const previous=process.env.GEMINI_API_KEY,oldFetch=global.fetch;delete process.env.GEMINI_API_KEY;delete process.env.GOOGLE_API_KEY;
  global.fetch=()=>{throw Error('must not call')};const res=response();
  try{await handler({method:'POST',body:{features:[{index:0}]}},res);assert.equal(res.code,503);assert.match(res.body.error,/GEMINI_API_KEY/)}
  finally{global.fetch=oldFetch;if(previous!==undefined)process.env.GEMINI_API_KEY=previous}
});
