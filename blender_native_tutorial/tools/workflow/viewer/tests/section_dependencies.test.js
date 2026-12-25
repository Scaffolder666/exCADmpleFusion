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
