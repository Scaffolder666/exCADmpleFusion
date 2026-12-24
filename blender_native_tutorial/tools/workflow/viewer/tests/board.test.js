const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const source=html.slice(html.indexOf('function boardSetBoundary('),html.indexOf('function boardSelectionInfo('));
function fixture(){
  const state={chapters:[{start:0,title:'A'},{start:8,title:'B'}],
    units:[{start:0,title:'One'},{start:3,title:'Two'},{start:6,title:'Three'}]};
  const notes={'section:0:0':[{body:'first'}],'section:0:3':[{body:'second'}],'section:1:6':[{body:'next'}]};
  const chapters=()=>state.chapters.map((c,i)=>({...c,end:(state.chapters[i+1]?.start??12)-1}));
  const sections=()=>chapters().flatMap((c,ch)=>state.units.flatMap((u,i)=>{
    const start=Math.max(c.start,u.start),end=Math.min(c.end,(state.units[i+1]?.start??12)-1);
    return start<=end?[{...u,ustart:u.start,start,end,ch}]:[];
  }));
  const targetSection=s=>'section:'+s.ch+':'+s.ustart;
  let snapshots=0;
  const run=new Function('deps',`const {st,chapters,sections,targetSection,authorSide,boardSnapshot,persist}=deps;${source};return boardSetBoundary;`);
  const set=run({st:()=>state,chapters,sections,targetSection,authorSide:()=>({notes}),
    boardSnapshot:()=>snapshots++,persist:()=>{}});
  return {state,notes,sections,set,snapshots:()=>snapshots};
}
test('grouping preserves section notes and the next chapter',()=>{
  const f=fixture();
  assert.equal(f.set(1,5,'Group'),true);
  assert.deepEqual(f.sections().map(s=>[s.start,s.end]),[[0,0],[1,5],[6,7],[8,11]]);
  assert.equal(f.notes['section:0:0'][0].body,'first');
  assert.equal(f.notes['section:0:1'][0].body,'second');
  assert.equal(f.notes['section:1:8'][0].body,'next');
  assert.equal(f.snapshots(),1);
});
test('grouping cannot cross a chapter boundary',()=>{
  const f=fixture();
  assert.equal(f.set(5,9,'Invalid'),false);
  assert.equal(f.snapshots(),0);
});
