const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const src=html.slice(html.indexOf('function sectionStepGraph('),html.indexOf('function layoutChapterTree('));
const graph=new Function('objName','USES',src+';return sectionStepGraph')(o=>o.args.object,/^(Object|Mirror Object|Offset Object)$/);
const op=(object,changed=[])=>({args:{object,changed}});
test('independent parts branch and a boolean joins the latest states',()=>{
  const g=graph([op('Body'),op('Cutter'),op('Body'),op('Body',[['Object','Cutter']])],0,3);
  assert.deepEqual(g.parents,[[],[],[0],[2,1]]);
  assert.deepEqual(g.depth,[0,0,1,2]);
});
test('section does not invent dependencies on earlier sections',()=>{
  const g=graph([op('Body'),op('Cutter'),op('Body',[['Object','Cutter']])],2,2);
  assert.deepEqual(g.parents,[[]]);
});
test('unrelated properties do not imply dependencies',()=>{
  assert.deepEqual(graph([op('A'),op('B',[['Name','A']])],0,1).parents,[[],[]]);
});

test('recorded duplicate branches from its explicit source, then joins the target',()=>{
  const duplicate={args:{object:'Cutter',recorded:{op:'object.duplicate_move',source:'Body'}}};
  const g=graph([op('Body'),duplicate,op('Body'),op('Cutter'),op('Body',[['Object','Cutter']])],0,4);
  assert.deepEqual(g.parents,[[],[0],[0],[1],[2,3]]);
  assert.deepEqual(g.depth,[0,1,1,2,3]);
});
test('a duplicate with no recorded source does not fabricate a dependency',()=>{
  const g=graph([op('Body'),{args:{object:'Copy',recorded:{op:'object.duplicate_move'}}}],0,1);
  assert.deepEqual(g.parents,[[],[]]);
});

test('branch cards share a depth and long dependency edges bypass the card rows',()=>{
  const code=html.slice(html.indexOf('function layoutChapterTree('),html.indexOf('function layoutGraph('));
  const ops=[op('Body'),{args:{object:'Copy',recorded:{op:'object.duplicate_move',source:'Body'}}},op('Body'),op('Copy'),op('Body',[['Object','Copy']])];
  const range={ch:0,start:0,end:4};
  const layout=new Function('d',`const {M,sections,sectionStepGraph,objName}=d;${code};return layoutChapterTree`)({
    M:{operations:ops,content:{}},sections:()=>[range],sectionStepGraph:graph,objName:o=>o.args.object});
  const steps=ops.map((_,i)=>({stepIndex:i,kids:[]}));
  const result=layout({kids:[{kids:[{kids:steps,gs:[0]}],needs:[]}]});
  assert.equal(steps[1].y,steps[2].y);
  assert.notEqual(steps[1].x,steps[2].x);
  const links=result.edges.filter(e=>e[3]==='dependency');
  const merge=links.filter(e=>e[1]===steps[4]);
  assert.equal(merge.length,2);
  assert.notEqual(merge[0][2].match(/H([\d.]+)V[\d.]+$/)[1],merge[1][2].match(/H([\d.]+)V[\d.]+$/)[1]);
  const long=links.find(e=>e[0]===steps[2]&&e[1]===steps[4]);
  const outside=Number(long[2].match(/H([\d.]+)/)[1]);
  assert.ok(outside>Math.max(...steps.map(n=>n.x+n.w/2)));
});

test('vertical seeking preserves horizontal alignment and puts the merge below its predecessors',()=>{
  const code=html.slice(html.indexOf('function keepGraphNodeVisible('),html.indexOf('function renderGraph('));
  const keep=new Function(code+';return keepGraphNodeVisible')();
  const view={x:-80,y:12,k:.85};
  const node={x:315,y:1708,w:168,h:156};
  keep(view,node,405,680);
  assert.equal(view.x,-80);
  const visibleY=node.y*view.k+view.y;
  assert.ok(visibleY>400&&visibleY+node.h*view.k<680);
});
