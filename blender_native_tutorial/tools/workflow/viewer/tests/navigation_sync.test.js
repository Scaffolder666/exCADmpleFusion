const test=require('node:test');
const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync(__dirname+'/../index.html','utf8');
const code=html.slice(html.indexOf('function revealNoteStep('),html.indexOf('let last=0;function loop'));
function run(location,editing=false){
  const calls=[],rows=[{top:200,bottom:230},{top:900,bottom:930}];
  const box={scrollTop:0,getBoundingClientRect:()=>({top:100,bottom:500}),
    querySelector:selector=>selector.includes("note-section-card")?null:({getBoundingClientRect:()=>rows[1]})};
  const deps={location,editing,calls,box};
  return new Function('d',`
    const {editing,calls,box}=d;
    let notesLocation=d.location,cur=3,secSel=d.location==='section:1'?1:0,graphTeachingTarget=null,time=0,T=Array.from({length:5},(_,i)=>({start:i,end:i+1})),TOTAL=5;
    const M={},$=k=>k==='notes'?box:{},recordedStudio=()=>true,recorded=()=>false,targetStep=i=>'step:'+i,
      secOf=i=>i<2?0:1,renderHier=()=>calls.push('tree'),
      renderNotes=()=>{notesLocation='section:'+secSel;calls.push('notes')},
      renderChainSel=()=>{},focused=()=>false,document={querySelector:()=>null,querySelectorAll:()=>[]};
    ${code}
    syncStep(true);return {calls,notesLocation,secSel,scroll:box.scrollTop};
  `)(deps)
}
test('seeking to a different section renders tree and matching notes at top',()=>{
  const r=run('section:0');assert.deepEqual(r.calls,['tree','notes']);assert.equal(r.secSel,1);assert.equal(r.scroll,0);
});
test('seeking out of chapter overview works while editing',()=>{
  const r=run('chapter:0',true);assert.equal(r.notesLocation,'section:1');assert.deepEqual(r.calls,['tree','notes']);
});
test('seeking within a section reveals the active step',()=>{
  const r=run('section:1');assert.ok(r.scroll>0);assert.deepEqual(r.calls,['tree']);
});
