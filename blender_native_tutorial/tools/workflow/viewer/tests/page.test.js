const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('fs');
// One syntax error blanks the whole Studio: every inline script of index.html must parse.
test('every inline script in the Studio page parses',()=>{
  const html=fs.readFileSync(__dirname+'/../index.html','utf8');
  const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
  assert.ok(scripts.length>0);
  for(const s of scripts)assert.doesNotThrow(()=>new Function(s));
});

test('rerendering while wording is in flight does not duplicate chapter requests',async()=>{
  const fs=require('node:fs');
  const html=fs.readFileSync(__dirname+'/../index.html','utf8');
  const src=html.slice(html.indexOf('let words='),html.indexOf('function ruleChapter'));
  const make=new Function('deps',`
    const {M,sections,chapters,stepKey,objName,localStorage,fetch}=deps;
    let editing=false,secSel=0;
    function wordOf(o){return words[M.id+':'+stepKey(o)]}
    function renderNotes(){wordSections(0)}
    function stepNews(){return {}}
    const recorded=()=>true;function retimeAll(){}
    ${src}
    return {open:()=>wordSections(0),start:()=>wordSections(0,true),done:wordingDone};
  `);
  const sections=()=>Array.from({length:6},(_,i)=>({ch:i,start:i,end:i,title:'Section '+i}));
  const M={id:'test',title:'test',provenance:{history_limit:true},content:{steps:{}},
    operations:Array.from({length:6},(_,i)=>({id:String(i)}))};
  const calls=[];
  const app=make({M,sections,chapters:sections,stepKey:o=>o.id,objName:o=>o.id,
    localStorage:{getItem:()=>null,setItem:()=>{}},
    fetch:(_,opts)=>new Promise(resolve=>calls.push({body:JSON.parse(opts.body),resolve}))});
  app.open();app.open();
  assert.equal(calls.length,1);          // reading a chapter asks for that chapter only
  app.start();                           // the export asks for the rest
  const done=app.done();
  for(let i=0;i<6;i++){
    assert.ok(calls[i], 'expected request '+i);
    const q=calls[i];
    q.resolve({ok:true,json:async()=>({steps:q.body.steps.map(s=>({key:s.key,title:'Title',how:'How'})),parts:{}})});
    await new Promise(r=>setImmediate(r));
  }
  await done;
  assert.equal(calls.length,6);
});
