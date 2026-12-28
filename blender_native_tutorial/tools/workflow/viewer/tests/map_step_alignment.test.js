const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const teaching=require('../assets/teaching_suggestions');
test('step labels include chapter, section and step',()=>{
  const src=html.slice(html.indexOf('function stepLabel('),html.indexOf('function renderChain('));
  const label=new Function(src+';return stepLabel')();
  assert.equal(label({ch:0,j:1,start:7},9),'1.1.3');
  assert.equal(label({ch:1,j:2,start:20},20),'2.2.1');
});
test('map squares use the same step placement as Notes',()=>{
  const src=html.slice(html.indexOf('function showTeaching('),html.indexOf('function teachingPreview('))+
    html.slice(html.indexOf('function mapTeachingEntries('),html.indexOf('function wireTeachingGraph('));
  const sec={ch:0,j:1,start:0,end:4,ustart:0};
  const notes={'section:0:0':[
    {origin:'ai',kind:'tip',evidence:['step:2']},
    {origin:'ai',module:'operations'},
    {origin:'ai',module:'designGoal'},
    {origin:'ai',module:'checkRecovery',evidence:['step:3']}
  ],'step:2':[{authored:true,kind:'tool'}]};
  const entries=new Function('d',`
    const {TeachingSuggestions,sections,targetSection,targetStep,teachingItems,graphTarget}=d;
    const editing=false,detail=false;
    ${src};return mapTeachingEntries
  `)({TeachingSuggestions:teaching,sections:()=>[sec],targetSection:()=> 'section:0:0',
    targetStep:i=>'step:'+i,teachingItems:k=>notes[k]||[],
    graphTarget:d=>d.stepIndex!=null?'step:'+d.stepIndex:'section:0:0'});
  assert.deepEqual(entries({gs:[0]}).map(x=>x.j),[2]);
  assert.deepEqual(entries({gs:[0],stepIndex:2}).map(x=>[x.key,x.j]),[['step:2',0],['section:0:0',0]]);
  assert.deepEqual(entries({gs:[0],stepIndex:3}),[]);
});
