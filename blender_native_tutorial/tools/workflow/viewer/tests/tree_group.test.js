const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const source=html.slice(html.indexOf('function treeRemap('),html.indexOf('function treeBarUpdate('));
function fixture(){
  const state={chapters:[{start:0,title:'A'},{start:8,title:'B'}],
    units:[{start:0,title:'One'},{start:3,title:'Two'},{start:6,title:'Three'}]};
  const notes={'section:0:0':[{body:'first'}],'section:0:3':[{body:'second'}],'section:1:6':[{body:'next'}],'chapter:1':[{body:'chapter'}]};
  const chapters=()=>state.chapters.map((c,i)=>({...c,end:(state.chapters[i+1]?.start??12)-1}));
  const sections=()=>chapters().flatMap((c,ch)=>state.units.flatMap((u,i)=>{
    const start=Math.max(c.start,u.start),end=Math.min(c.end,(state.units[i+1]?.start??12)-1);
    return start<=end?[{...u,ustart:u.start,start,end,ch}]:[];
  }));
  const targetSection=s=>'section:'+s.ch+':'+s.ustart;
  const noop=()=>{};
  const make=new Function('deps',`const {st,chapters,sections,targetSection,authorSide,treeSnapshot,persist,treePicked,treeExpanded,renderHier,renderNotes}=deps;let secSel;${source};return treeGroup;`);
  const set=make({st:()=>state,chapters,sections,targetSection,authorSide:()=>({notes}),
    treeSnapshot:noop,persist:noop,treePicked:new Set(),treeExpanded:new Set(),renderHier:noop,renderNotes:noop});
  return {state,notes,sections,set};
}
test('Tree section grouping preserves annotations and chapter boundaries',()=>{
  const f=fixture();
  assert.equal(f.set('section',1,5,'Group'),true);
  assert.deepEqual(f.sections().map(s=>[s.start,s.end]),[[0,0],[1,5],[6,7],[8,11]]);
  assert.equal(f.notes['section:0:0'][0].body,'first');
  assert.equal(f.notes['section:0:1'][0].body,'second');
  assert.equal(f.notes['chapter:1'][0].body,'chapter');
});
test('Tree grouping rejects cross-chapter ranges',()=>assert.equal(fixture().set('section',5,9,'Invalid'),false));
test('Tree chapter grouping retains chapter annotations',()=>{
  const f=fixture();assert.equal(f.set('chapter',3,7,'New'),true);
  assert.deepEqual(f.state.chapters.map(c=>c.start),[0,3,8]);
  assert.equal(f.notes['chapter:2'][0].body,'chapter');
});
