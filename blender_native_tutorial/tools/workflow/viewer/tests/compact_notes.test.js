const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const step=html.slice(html.indexOf('const recordedStudio='),html.indexOf('function stepVisual('));
const strip=html.slice(html.indexOf('function sectionStrip('),html.indexOf('function section(s,printable,'));
function fixture(detail=false){
  const M={blender_lesson:true,provenance:{history_limit:true},
    operations:Array.from({length:20},(_,i)=>({id:String(i),args:{recorded:{}}})),
    frames:Object.fromEntries(Array.from({length:20},(_,i)=>[i,{v:[0]}]))};
  let visuals=0,thumbs=0;
  const deps={stepLabel:(s,i)=>'1.1.'+(i-s.start+1),M,cur:4,editing:false,verbose:false,img:true,detail,
    text:()=>({_e:{},title:'Scale'}),taskDo:()=>'',sameTaskLabel:()=>false,
    esc:String,stepKeys:()=>[],cmdOf:()=>({}),stepVisual:()=>{visuals++;return 'visual'},
    beforeThumb:()=>{thumbs++;return 'before'},stepThumb:()=>{thumbs++;return 'after'}};
  const make=new Function('d',`const {M,cur,editing,verbose,img,detail,text,taskDo,sameTaskLabel,esc,stepKeys,cmdOf,stepVisual,beforeThumb,stepThumb,stepLabel}=d;${step}\n${strip}\nreturn {stepBlock,sectionStrip}`);
  return {ui:make(deps),counts:()=>({visuals,thumbs})};
}
test('concise Notes keeps every step in the same card format',()=>{
  const f=fixture(),s={start:0,end:19};
  for(const i of [4,5]){
    const row=f.ui.stepBlock(i,s,false);
    assert.match(row,new RegExp('data-step-visual="'+i+'" hidden'));
    assert.match(row,new RegExp('data-step-thumb="'+i+'" data-side="after"'));
    assert.match(row,new RegExp('Result of step 1\\.1\\.'+(i+1)));
  }
  assert.equal(f.counts().visuals,0);
  assert.match(f.ui.stepBlock(4,s,true),/visual/);
  assert.equal(f.counts().visuals,1);
});
test('Detailed view retains before and after on the selected step without removing its result preview',()=>{
  const f=fixture(true),s={start:0,end:19};
  const active=f.ui.stepBlock(4,s,false),other=f.ui.stepBlock(5,s,false);
  assert.match(active,/data-step-visual="4">visual/);
  assert.match(active,/class="compact-preview" data-seek="4"/);
  assert.match(other,/data-step-visual="5" hidden/);
  assert.equal(f.counts().visuals,1);
});
test('recorded active step retains command guidance alongside visuals',()=>{
  const visual=html.slice(html.indexOf('function stepVisual('),html.indexOf('// Each section shows its own recorded operations'));
  assert.match(visual,/compactStudio\(\)\?elemTile\(o\)\+cmdTile\(i\):detailTiles\(i\)/);
});
test('sections retain every recorded step in order without eager rendering',()=>{
  const f=fixture(),out=f.ui.sectionStrip({start:0,end:19});
  assert.match(out,/compact-strip/);
  assert.equal(f.counts().thumbs,0);
  assert.equal((out.match(/data-sequence-side="after"/g)||[]).length,20);
  assert.match(out,/data-go="4"/);
  assert.match(out,/data-go="19"/);
});

test('recorded intermediate meshes appear in order only when present',()=>{
  const M={operations:[{id:'a'}],anim:{a:[{v:[1]},{v:[2]}]}};
  const visuals=new Function('d',`const {M,esc,beforeThumb,stepThumb,wholeThumb}=d;${strip};return recordedStepVisuals`)({
    M,esc:String,beforeThumb:()=> 'before',stepThumb:()=> 'after',wholeThumb:()=> 'middle'});
  const out=visuals(0,{start:0});
  assert.ok(out.indexOf('Before')<out.indexOf('Intermediate 1'));
  assert.ok(out.indexOf('Intermediate 2')<out.indexOf('After'));
  delete M.anim;
  assert.doesNotMatch(visuals(0,{start:0}),/Intermediate/);
});
