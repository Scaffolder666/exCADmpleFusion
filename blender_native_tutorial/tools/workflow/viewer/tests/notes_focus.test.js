const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const source=html.slice(html.indexOf('function renderNotes(){'),html.indexOf('function wireNotes(){'));
function render(target,edit=false){
  const els=Object.fromEntries(['outB','tabs','notes'].map(k=>[k,{
    innerHTML:'',querySelectorAll:()=>[],querySelector:()=>null
  }]));
  const secs=[{ch:0,start:0,end:2,title:'Bearing'},{ch:0,start:3,end:6,title:'Shaft'},{ch:1,start:7,end:8,title:'Cover'}],chs=[{start:0,title:'Core'},{start:7,title:'Cover'}];
  const make=new Function('deps',`
    const {$,M,edit,sections,chapters,secLabel,esc,chapterSummary,chapterOutline,section,
      wireNotes,clearInterval,gifTimer,graphTeachingTarget,st,objName,compactStudio,revealNoteStep}=deps;
    const detail=true,recorded=()=>false;
    let secSel=0,cur=0,inter=true,editing=edit,img=false,notesLocation=null;
    function wordSections(){}
    ${source}
    renderNotes();
  `);
  make({edit,$:k=>els[k],M:{blender_lesson:true,content:{assemblies:[{}]},operations:[{}]},
    sections:()=>secs,chapters:()=>chs,secLabel:()=> 'Section 1.1',esc:String,
    chapterSummary:()=>'<summary>Core overview</summary>',chapterOutline:()=>'<aside>Sections</aside>',
    compactStudio:()=>true,revealNoteStep:()=>{},section:(s,p,g)=>'<article>Section card '+g+': '+s.title+' steps</article>',wireNotes:()=>{},clearInterval:()=>{},
    gifTimer:null,graphTeachingTarget:target,st:()=>({chapters:[]}),objName:()=>""});
  return els.notes.innerHTML;
}
test('chapter navigation shows the current section; editing retains chapter overview',()=>{
  assert.match(render('chapter:0'),/Bearing steps/);
  assert.match(render('chapter:0',true),/Core overview.*Sections/);
  assert.doesNotMatch(render('chapter:0',true),/Bearing steps/);
});
test('section and step focus omit the repeated chapter overview',()=>{
  for(const target of ['section:0:0','step:1']){
    const out=render(target);
    assert.match(out,/Bearing steps/);
    assert.doesNotMatch(out,/Core overview/);
  }
});
test('recorded notes include each section of the current chapter',()=>{
  const out=render('section:0:0');
  assert.match(out,/Section card 0: Bearing steps/);
  assert.match(out,/Section card 1: Shaft steps/);
  assert.doesNotMatch(out,/Section card 2/);
});
