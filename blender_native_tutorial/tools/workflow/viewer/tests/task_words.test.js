const test=require('node:test');
const assert=require('node:assert/strict');
const {task}=require('../assets/task_words.js');

test('bevel describes the operation without claiming a rounded edge',()=>{
  assert.equal(task({op:'mesh.bevel',mode:'EDIT',props:{}},'Screw'),'Bevel the selected edges.');
  assert.equal(task({op:'mesh.bevel',mode:'EDIT',props:{affect:'VERTICES'}}),'Bevel the selected vertices.');
});
test('scale direction follows the actual factors',()=>{
  const r={op:'transform.resize',mode:'EDIT',props:{value:[.5,1,1],constraint_axis:[true,false,false]}};
  assert.equal(task(r,'Bearing'),'Shrink the selected geometry along X.');
  r.props.value=[2,1,1];assert.equal(task(r,'Bearing'),'Enlarge the selected geometry along X.');
  r.props.value=[2,.5,1];assert.equal(task(r,'Bearing'),'Resize the selected geometry along X.');
});
test('names, axes and unsupported operations remain grounded',()=>{
  assert.equal(task({op:'transform.translate',mode:'OBJECT',props:{constraint_axis:[false,true,false],value:[0,-2,0]}},'Rod'),'Move Rod in the negative Y direction.');
  assert.equal(task({op:'transform.rotate',mode:'OBJECT',props:{orient_axis:'Z'}},'Rod'),'Rotate Rod around Z.');
  assert.equal(task({op:'mesh.primitive_circle_add',mode:'EDIT'},'Screw'),'Add a circle to the mesh.');
  assert.equal(task({op:'unknown'},'Rod'),'');
  assert.equal(task(null,'Rod'),'');
});
test('Studio exports generated and author-edited task sentences',()=>{
  const fs=require('node:fs');
  const html=fs.readFileSync(__dirname+'/../index.html','utf8');
  for(const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g))assert.doesNotThrow(()=>new Function(m[1]));
  const taskSrc=html.slice(html.indexOf('function taskDo('),html.indexOf('function stepBlock('));
  const exportSrc=html.slice(html.indexOf('function authorTexts('),html.indexOf('function stepKey('));
  const M={operations:[{id:'a',args:{recorded:{seq:1,op:'mesh.bevel',mode:'EDIT'}}},
                       {id:'b',args:{recorded:{seq:2,op:'transform.translate',mode:'OBJECT'}}}]};
  const build=new Function('M','window','st','wordOf','objName','stepKey',taskSrc+exportSrc+';return authorTexts');
  const exported=build(M,{ExcamTaskWords:{task}},()=>({steps:{b:{do:'Move the rod into place.'}}}),
    ()=>null,()=> 'Rod',o=>String(o.args.recorded.seq))();
  assert.equal(exported['1'].do,'Bevel the selected edges.');
  assert.equal(exported['2'].do,'Move the rod into place.');
  assert.match(html,/data-f="do"/);
});
