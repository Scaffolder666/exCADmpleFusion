const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const step=html.slice(html.indexOf('const recordedStudio='),html.indexOf('function stepVisual('));
const strip=html.slice(html.indexOf('function sectionStrip('),html.indexOf('function section(s,printable)'));
function fixture(){
  const M={blender_lesson:true,provenance:{history_limit:true},
    operations:Array.from({length:20},(_,i)=>({id:String(i),args:{recorded:{}}})),
    frames:Object.fromEntries(Array.from({length:20},(_,i)=>[i,{v:[0]}]))};
  let visuals=0,thumbs=0;
  const deps={M,cur:4,editing:false,verbose:false,img:true,detail:false,
    text:()=>({_e:{},title:'Scale'}),taskDo:()=>'',sameTaskLabel:()=>false,
    esc:String,stepKeys:()=>[],cmdOf:()=>({}),stepVisual:()=>{visuals++;return 'visual'},
    beforeThumb:()=>{thumbs++;return 'before'},stepThumb:()=>{thumbs++;return 'after'}};
  const make=new Function('d',`const {M,cur,editing,verbose,img,detail,text,taskDo,sameTaskLabel,esc,stepKeys,cmdOf,stepVisual,beforeThumb,stepThumb}=d;${step}\n${strip}\nreturn {stepBlock,sectionStrip}`);
  return {ui:make(deps),counts:()=>({visuals,thumbs})};
}
test('recorded step visuals are inline on the active step',()=>{
  const f=fixture(),s={start:0,end:19};
  assert.match(f.ui.stepBlock(4,s,false),/data-step-visual="4"/);
  assert.match(f.ui.stepBlock(5,s,false),/data-step-visual="5" hidden/);
  assert.equal(f.counts().visuals,1);
  assert.match(f.ui.stepBlock(4,s,true),/visual/);
  assert.equal(f.counts().visuals,2);
});
test('recorded steps retain before and after previews when collapsed',()=>{
  const f=fixture(),s={start:0,end:19};
  const row=f.ui.stepBlock(5,s,false);
  assert.match(row,/class="compact-preview" data-seek="5"/);
  assert.match(row,/data-step-thumb="5" data-side="before">Before/);
  assert.match(row,/data-step-thumb="5" data-side="after">After/);
  assert.equal(f.counts().visuals,0);
  assert.doesNotMatch(f.ui.stepBlock(5,s,true),/compact-preview/);
});
test('recorded active step uses only before and after geometry images',()=>{
  const visual=html.slice(html.indexOf('function stepVisual('),html.indexOf('// A section of several recorded steps'));
  assert.match(visual,/compactStudio\(\)\?elemTile\(o\)\+cmdTile\(i\):detailTiles\(i\)/);
});
test('long sections use a bounded set of overview images',()=>{
  const f=fixture(),out=f.ui.sectionStrip({start:0,end:19});
  assert.match(out,/compact-strip/);
  assert.equal(f.counts().thumbs,4);
  assert.match(out,/data-go="4"/);
  assert.match(out,/data-go="19"/);
});
