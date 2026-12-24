const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../api/teaching.js'),'utf8');
const mod={exports:{}};
vm.runInNewContext(source,{module:mod,require:()=>({geminiJson:async()=>({sections:[]})}),process:{env:{}},Set,Map});
const normalize=mod.exports.normalize;
const input=[{key:'section:0:0',steps:[{key:'1'},{key:'2'}]}];
const clean=x=>JSON.parse(JSON.stringify(x));
test('empty suggestions are valid',()=>assert.deepEqual(clean(normalize({sections:[{key:'section:0:0',notes:[]}]},input)),[{key:'section:0:0',notes:[]}]));
test('reject unknown sections, unsupported kinds and ungrounded notes',()=>{
 const out=normalize({sections:[{key:'other',notes:[]},{key:'section:0:0',notes:[
 {kind:'reason',body:'Invented',evidence:['1']},{kind:'warning',body:'Unsupported',evidence:['99']},
 {kind:'selection',body:'Select the face.',evidence:['1'],level:'high'}]}]},input);
 assert.equal(out.length,1);assert.equal(out[0].notes.length,1);assert.equal(out[0].notes[0].origin,'ai');assert.equal(out[0].notes[0].level,'high');
});
test('cap notes and deduplicate kinds',()=>{
 const notes=['selection','selection','tool','check'].map(kind=>({kind,body:'Specific',evidence:['1']}));
 assert.equal(normalize({sections:[{key:'section:0:0',notes}]},input)[0].notes.length,2);
});
test('missing credentials fail cleanly',async()=>{
 let status,body;const res={setHeader(){},status(n){status=n;return this},json(x){body=x}};
 await mod.exports({method:'POST',body:{sections:input}},res);assert.equal(status,503);assert(body.error);
});