const test=require('node:test');
const assert=require('node:assert/strict');
const E=require('../assets/emphasis.js');
const rec=(op,mode='OBJECT',object='Plug')=>({operator:op,args:{object,recorded:{op,mode}}});
const mod=(name,object='Plug')=>({operator:'Blender '+name,args:{object,modifier:name}});
const plug=[rec('mesh.primitive_cylinder_add'),rec('transform.resize'),rec('transform.resize'),rec('object.transform_apply'),rec('transform.rotate'),
  rec('mesh.inset','EDIT'),rec('mesh.extrude_region_move','EDIT'),mod('Boolean'),rec('transform.resize')];

test('tools are named as Blender names them, with their key',()=>{
  assert.deepEqual(plug.map(o=>E.tool(o).name),['Cylinder','Scale','Scale','Apply','Rotate','Inset','Extrude','Boolean','Scale']);
  assert.equal(E.tool(plug[4]).key,'R');
  assert.equal(E.tool(rec('mesh.some_new_tool')).name,'Some new tool');
});
test('drawing an outline is said as drawing, not as pulling a face',()=>{
  const side=rec('mesh.extrude_region_move','EDIT');side.args.recorded.before={verts:1,edges:0,faces:0};
  assert.equal(E.tool(side).say,'Pull the point to the next corner.');
  assert.match(E.clipText('tool',side),/point/);
  assert.match(E.clipText('tool',plug[6]),/face/);
  assert.deepEqual([E.tool(rec('mesh.edge_face_add','EDIT')).name,E.tool(rec('mesh.edge_face_add','EDIT')).key],['Fill','F']);
});
test('one row per mode; repeats share a tile; applying the size has no tile of its own',()=>{
  const r=E.rows(plug,plug.map((_,i)=>i));
  assert.deepEqual(r.map(x=>[x.mode,x.tiles.map(t=>t.name)]),[
    ['Object Mode',['Cylinder','Scale','Rotate']],['Edit Mode',['Inset','Extrude']],['Object Mode',['Boolean','Scale']]]);
  assert.deepEqual(r[0].tiles[1].steps,[1,2,3]);
});
test('the first round marks a tool where it is first used and a mode where it is first entered',()=>{
  const f=E.firstRound(plug);
  assert.deepEqual([...f.keys()],[0,1,4,5,6,7]);
  assert.deepEqual(f.get(5),{tool:true,mode:true});
  assert.deepEqual(f.get(7),{tool:true});
});
test('the author adds and removes one kind at a time; an older star still counts',()=>{
  assert.deepEqual(E.merge({tool:true,mode:true},{emphasis:{tool:false,view:{d:[1,0,0]}}}),{mode:true});
  assert.deepEqual(E.merge(undefined,{star:true}),{tool:true});
  assert.deepEqual(E.merge({tool:true},{star:false}),{});
});
test('every mark has a reason: the first use of a tool, the first time in a mode',()=>{
  const f=E.firstRound(plug);
  assert.equal(E.reason(plug,1,'tool',f),'new tool, used 3 times');
  assert.equal(E.reason(plug,5,'mode',f),'first time in this mode');
  assert.equal(E.reason(plug,8,'tool',f),'');
  const {checkWording}=require('../api/_lib/wording.js');
  assert.deepEqual(checkWording({steps:[{key:'1',title:'Turn it',how:'Press R.',emphasize:['tool']}]},[{key:'1',how:'Press R.'}])[0].emphasize,[]);
});
test('a part that is worked on again gets its own row, where that work is done',()=>{
  const ops=[rec('object.primitive_draw','OBJECT','Foot'),rec('object.primitive_draw','OBJECT','FootHole'),mod('Bevel','Foot'),mod('Boolean','Foot'),rec('object.primitive_draw','OBJECT','Pin'),mod('Boolean','Foot')];
  const r=E.runs(ops,0,5,o=>o.args.object);
  assert.deepEqual(r.map(x=>[E.runTitle(ops,x),x.steps]),[['Foot',[0]],['Foot hole',[1]],['Finish the foot',[2,3]],['Pin',[4]],['Cut the foot',[5]]]);
});
test('chapter titles read like the other headings',()=>{
  assert.equal(E.sentence('Engine Frame'),'Engine frame');assert.equal(E.sentence('V8 ECU'),'V8 ECU');
});
test('part names read as words',()=>{
  assert.equal(E.partTitle('BackScrew2'),'Back screw 2');
  assert.equal(E.partTitle('Cylinder.002'),'Cylinder 3');        // the second copy is the third cylinder
});
test('one of several equal parts has a name for one',()=>{
  assert.deepEqual(['Backrest slats','Boxes','Chassis','Bodies','Glass','Shelves','Valves','Arm'].map(E.oneOf),['Backrest slat','Box','Chassis','Body','Glass','Shelf','Valve','Arm']);
  const {checkWording}=require('../api/_lib/wording.js');
  assert.equal(checkWording({steps:[{key:'1',title:'Copy the Slats.001',how:'Press Shift+D.'}]},[{key:'1',part:'Slats.001',how:'Press Shift+D.'}])[0].title,'Copy the Slats');
  assert.equal(checkWording({steps:[{key:'1',title:'Copy Slats into Slats.001',how:'Press Shift+D.'}]},[{key:'1',part:'Slats.001',how:'Press Shift+D.'}])[0].title,'Copy Slats');
});
test('the AI answer keeps a plain sentence, and marks only what applies',()=>{
  const {checkWording}=require('../api/_lib/wording.js');
  const steps=[{key:'1',part:'Plug',how:'Press R.',newTool:true},{key:'2',part:'Plug',how:'Press Tab.',enters:'Edit Mode'}];
  const out=checkWording({steps:[{key:'1',title:'Turn the Plug',how:'Press R.',do:'Turn it on its side.',emphasize:['tool','mode','tool','colour'],say:{tool:'Rotate turns a part.',mode:'Not here.'}},
    {key:'2',title:'Open the Plug',how:'Press Tab.',do:'Type 90 now.',emphasize:['mode'],say:{mode:'Type 90.'}}]},steps);
  assert.deepEqual(out[0].emphasize,['tool']);assert.equal(out[0].do,'Turn it on its side.');
  assert.deepEqual(out[0].say,{tool:'Rotate turns a part.'});assert.equal(out[1].say,undefined);   // not marked; has a number
  assert.deepEqual(out[1].emphasize,['mode']);assert.equal(out[1].do,undefined);
});
test('every clip has words and enough time to hear them',()=>{
  for(const o of plug)for(const k of E.KINDS){const say=E.clipText(k,o);assert.ok(say.length>10,k);assert.ok(E.clipSeconds(say)>=4&&E.clipSeconds(say)<=14)}
});
test('the tools on the screen carry Blender\'s own icons',()=>{
  const code=require('node:fs').readFileSync(require('node:path').join(__dirname,'../assets/blender_icons.js'),'utf8'),icons=new Function(code+';return BLENDER_ICONS')();
  for(const k of ['Scale','Rotate','Move','Inset','Extrude','Bevel','Loop Cut','Fill','Merge','Outline','Recalculate Outside','Convert','Cube','Cylinder','Boolean*','Bevel*','Mirror*','Array*','Screw*','Edit Mode','Object Mode'])assert.match(icons[k]?.svg||'',/<path/,k);
});
test('a callout is only ever the author\'s, and has words before any are written',()=>{
  assert.ok([...E.firstRound(plug).values()].every(e=>!e.callout));
  assert.deepEqual(E.merge(undefined,{emphasis:{callout:{at:[1,2,3]}}}),{callout:{at:[1,2,3]}});
  assert.equal(E.clipText('callout',rec('object.primitive_draw','OBJECT','CrankPin')),'This is the crank pin.');
});
test('a callout is a tile after the step it belongs to',()=>{
  const ops=[rec('object.primitive_draw','OBJECT'),rec('transform.translate','OBJECT'),rec('transform.translate','OBJECT')],names=at=>E.rows(ops,[0,1,2],i=>i===at).flatMap(r=>r.tiles.map(t=>[t.callout?'Callout':'tool',t.steps]));
  assert.deepEqual(names(-1),[['tool',[0]],['tool',[1,2]]]);
  assert.deepEqual(names(1),[['tool',[0]],['tool',[1]],['Callout',[1]],['tool',[2]]]);
  assert.deepEqual(names(2),[['tool',[0]],['tool',[1,2]],['Callout',[2]]]);
});
test('a part that was there already is no tool to explain',()=>{
  const o={operator:'Existing mesh · history unavailable',args:{object:'Lid'}};
  assert.equal(E.tool(o).name,'Start shape');
  assert.equal(E.firstRound([o,rec('transform.translate','OBJECT')]).has(0),false);
});
test('a whole outline is one step, and a tile of its own',()=>{
  const o={args:{recorded:{op:'mesh.draw_outline',mode:'EDIT',props:{points:[[0,0,0],[1,0,0]],start:true,close:true},before:{all:true}}}},t=E.tool(o);
  assert.equal(t.name,'Outline');assert.equal(t.say,'Draw the outline from corner to corner.');
  assert.equal(E.clipText('tool',o),'Extrude pulls a point out. It leaves a line behind.');
  const pull={args:{recorded:{op:'mesh.extrude_region_move',mode:'EDIT'}}};
  assert.deepEqual(E.rows([o,pull,pull],[0,1,2])[0].tiles.map(x=>[x.name,x.steps.length]),[['Outline',1],['Extrude',2]]);
  assert.ok(E.known(o)&&E.known(pull))});

test('clips of a saved modifier go by its recorded number, so renaming its part loses nothing',()=>{
  const set=(object,part,name,rec)=>({operator:'object.modifier_set',object,part,args:{name},rec}),steps=[set('p1','Body','Cut',7),set('p1','Body','Cut',9),set('p2','Lid','Cut',11)];
  assert.equal(E.exportKey('mod:Body:Cut',steps),'9');assert.equal(E.exportKey('mod:Lid:Cut',steps),'11');
  assert.equal(E.exportKey('12',steps),'12');assert.equal(E.exportKey(null,steps),null);
  assert.equal(E.exportKey('mod:Leg:Pin',[...steps,set('p4','Leg arm','Pin',15)]),'15');   // a piece of the leg, joined later
  assert.equal(E.exportKey('mod:Base:Cut',steps),'mod:Base:Cut');assert.equal(E.exportKey('mod:Body:Cut',[...steps,set('p3','Body','Cut',13)]),'mod:Body:Cut');   // not certain: not guessed
  assert.equal(E.exportKey('mod:Body:Cut',undefined),'mod:Body:Cut')});
