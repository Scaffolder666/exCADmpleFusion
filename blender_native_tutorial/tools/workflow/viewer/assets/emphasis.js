/* What a recorded step is called on the editing screen, and what is emphasized in it for the learner.
   Three things can be added to a step: its tool explained, its mode explained, and a callout to a spot on the model
   (only by the author). The best view is chosen by itself.
   The first round comes from the AI (or, without it, from firstRound below); the author adds or removes. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Emphasis=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const KINDS=['tool','mode','callout'];
  const opOf=o=>o?.args?.recorded?.op||'';
  const given=o=>opOf(o)==='start'||!o?.args?.modifier&&/history unavailable/.test(o?.operator||'');   // a shape that was there already: no tool made it
  const drawsSide=o=>{const b=o?.args?.recorded?.before;return opOf(o)==='mesh.draw_outline'||/^mesh\.extrude/.test(opOf(o))&&b?.verts===1&&!b.edges};   // an outline, or one side of it
  // [operator, tool name, key, plain sentence when the lesson has none]
  const TOOLS=[
    [/^transform\.resize/,'Scale','S','Make it the right size.'],
    [/^transform\.rotate/,'Rotate','R','Turn it to face the right way.'],
    [/^transform\.translate/,'Move','G','Move it into place.'],
    [/^transform\.shrink_fatten/,'Fatten','Alt S','Make it thicker or thinner.'],
    [/^object\.transform_apply/,'Apply','Ctrl A','Save this size, so later changes stay even.'],
    [/^mesh\.inset/,'Inset','I','Draw a smaller outline inside the face.'],
    [/^mesh\.draw_outline/,'Outline','E','Draw the outline from corner to corner.'],
    [/^mesh\.extrude/,'Extrude','E','Pull the face out.'],
    [/^mesh\.bevel/,'Bevel','Ctrl B','Trim the sharp edges.'],
    [/^mesh\.loopcut/,'Loop Cut','Ctrl R','Add a line around the shape.'],
    [/^mesh\.(merge|remove_doubles)/,'Merge','M','Bring the chosen points together.'],
    [/^mesh\.edge_face_add/,'Fill','F','Fill the outline, so it becomes a face.'],
    [/^mesh\.normals_make_consistent/,'Recalculate Outside','Shift N','Turn every face outward, so the shape is solid.'],
    [/^mesh\.delete/,'Delete','X','Remove what you do not need.'],
    [/^(mesh|object)\.duplicate/,'Duplicate','Shift D','Make a copy.'],
    [/^object\.join/,'Join','Ctrl J','Join the pieces into one.'],
    [/^mesh\.subdivide/,'Subdivide','','Split the faces into smaller ones.'],
    [/^mesh\.bridge/,'Bridge','','Close the gap between the two rings.'],
    [/^mesh\.spin/,'Spin','','Sweep the outline around in a circle.'],
    [/^object\.shade/,'Shade Smooth','','Make the surface look smooth.'],
    [/^object\.convert/,'Convert','','Turn it into a plain mesh. It keeps its shape.'],
    [/^curve\.primitive/,'Curve','Shift A','Draw a path.'],
    [/^curve\.extrude/,'Extrude','E','Make the path longer.'],
    [/^(curve|modifier)\.settings/,'Settings','','Fine-tune the shape.'],
    [/^start$/,'Start shape','','Start from this shape.']];
  const MODIFIERS={Boolean:'Use one shape to cut or join another.',Array:'Copy it in a row.',Mirror:'Copy it to the other side.',
    Bevel:'Trim the sharp edges.',Solidify:'Give it some thickness.',Subsurf:'Make it rounder.',Screw:'Turn the outline all the way round its middle line.'};
  // What a tool is for, said once in its own clip.
  const EXPLAIN={'Add Cube':'Add Cube makes a box.','Add Cylinder':'Add Cylinder makes a round part.',Scale:'Scale makes a part bigger or smaller.',
    Rotate:'Rotate turns a part.',Move:'Move slides a part.',Inset:'Inset draws a smaller outline inside a face.',Extrude:'Extrude pulls a face out.',Outline:'Extrude pulls a point out. It leaves a line behind.',
    Bevel:'Bevel cuts off a sharp edge.',Boolean:'Boolean cuts one shape out of another.',Array:'Array makes copies in a row.',
    Mirror:'Mirror makes the other side for you.',Apply:'Apply saves the size or the angle.','Loop Cut':'Loop Cut adds a line around the shape.',
    Screw:'Screw turns an outline round, into something solid.',Merge:'Merge turns several points into one.',Fill:'Fill turns an outline into a face.'};
  const known=o=>!!EXPLAIN[tool(o).name];
  function clipText(kind,o){
    if(kind==='callout')return 'This is the '+partTitle(o?.args?.object).toLowerCase()+'.';
    if(kind==='tool'&&drawsSide(o))return 'Extrude pulls a point out. It leaves a line behind.';
    if(kind==='tool'){const t=tool(o);return EXPLAIN[t.name]||(/primitive/.test(opOf(o))?'Start with a simple '+t.name.toLowerCase()+'.':t.name+'. '+t.say)}
    if(opOf(o)==='mesh.merge')return 'Switch to Edit Mode to draw your own shape.';
    return mode(o)==='Edit Mode'?'Switch to Edit Mode to change just one face.':'Go back to Object Mode to use the whole part.'}
  const clipSeconds=say=>Math.max(4,Math.round(say.split(/\s+/).length/2.4+1.5));   // time to hear it at a calm pace
  const capital=s=>s.replace(/^./,c=>c.toUpperCase());
  // {name, key, modifier, say}
  function tool(o){
    if(o?.args?.modifier){const name=String(o.operator||'').replace(/^Blender /,'').replace(/ \(.*\)$/,'');
      return {name,key:'',modifier:true,say:MODIFIERS[name]||'Change the shape. You can undo this later.'}}
    if(given(o)&&opOf(o)!=='start')return {name:'Start shape',key:'',say:'This part is already made.'};
    const op=opOf(o),add=/^mesh\.primitive_(?:uv_|ico_)?([a-z]+)_add/.exec(op);
    if(op==='object.primitive_draw')return {name:o.operator,key:'',say:{push:'Draw it on this face. You push it in next.',beside:'Draw it on the floor beside the model. You move it in next.'}[o.args.recorded.place]||'Draw it right where it goes.'};
    if(add)return {name:capital(add[1]),key:'Shift A',say:'Add a '+add[1]+' to start from.'};
    const t=TOOLS.find(([re])=>re.test(op));
    if(t)return {name:t[1],key:t[2],say:op!=='mesh.draw_outline'&&drawsSide(o)?'Pull the point to the next corner.':t[3]};
    return {name:capital((op.split('.')[1]||String(o?.operator||'Step')).replace(/_/g,' ')),key:'',say:''}}
  const mode=o=>!o?.args?.modifier&&o?.args?.recorded?.mode==='EDIT'?'Edit Mode':'Object Mode';
  const quiet=o=>/^object\.transform_apply/.test(opOf(o));   // housekeeping: no tile of its own

  // The tools of one part, as rows of one mode; the same tool twice in a row is one tile. A step's callout is a tile after it.
  function rows(ops,indexes,hasCallout=()=>false){
    const out=[];
    const callout=i=>{if(hasCallout(i))out.at(-1)?.tiles.push({name:'Callout',callout:true,steps:[i]})};
    for(const i of indexes){const o=ops[i];
      if(quiet(o)){out.at(-1)?.tiles.findLast(t=>!t.callout)?.steps.push(i);callout(i);continue}
      const t=tool(o),m=mode(o);
      if(out.at(-1)?.mode!==m)out.push({mode:m,tiles:[]});
      const last=out.at(-1).tiles.at(-1);
      if(last&&last.name===t.name&&!!last.modifier===!!t.modifier)last.steps.push(i);
      else out.at(-1).tiles.push({...t,steps:[i]});
      callout(i)}
    return out}

  // Without the AI: each tool where it is first used, and each mode where the lesson first enters it.
  function firstRound(ops){
    const seen=new Set(),modes=new Set(),out=new Map();let was=null;
    ops.forEach((o,i)=>{
      if(quiet(o)||given(o))return;
      const t=tool(o),k=t.name+(t.modifier?'*':''),m=mode(o),e={};
      if(!seen.has(k)){seen.add(k);e.tool=true}
      if(was!==null&&m!==was&&!modes.has(m)){modes.add(m);e.mode=true}
      if(was===null)modes.add(m);
      was=m;
      if(e.tool||e.mode)out.set(i,e)});
    return out}
  // Why a step can be marked: only a tool's first use and the first time in a mode count, and the card says which.
  function reason(ops,i,kind,first){
    if(!first.get(i)?.[kind])return '';
    if(kind==='mode')return 'first time in this mode';
    const t=tool(ops[i]),all=ops.slice(i).filter(o=>{const x=tool(o);return x.name===t.name&&!!x.modifier===!!t.modifier}).length;
    return 'new tool'+(all>1?', used '+all+' times':'')}
  // One row each time the work moves on to another part, as in the Blender player: [part, its steps, back again?]
  function runs(ops,from,to,nameOf){const out=[],seen=new Set();
    for(let i=from;i<=to;i++){const n=nameOf(ops[i]);
      if(!out.length||out.at(-1).name!==n)out.push({name:n,steps:[],again:seen.has(n)});
      seen.add(n);out.at(-1).steps.push(i)}
    return out}
  function runTitle(ops,run){const t=partTitle(run.name);if(!run.again)return t;
    return (run.steps.every(i=>ops[i].args?.modifier&&tool(ops[i]).name==='Boolean')?'Cut the ':'Finish the ')+t.toLowerCase()}
  // "Engine Frame" -> "Engine frame", like every other heading
  const sentence=s=>String(s||'').replace(/ ([A-Z])(?=[a-z]+\b)/g,x=>x.toLowerCase());
  // The author's choice wins, one kind at a time; `star` is the older draft's mark for a whole step.
  function merge(first,edit){
    const mine=edit?.emphasis||{},out={};
    for(const k of KINDS){const v=mine[k]??(k==='tool'?edit?.star:undefined)??first?.[k];if(v)out[k]=v===true?true:v}
    return out}

  // A saved modifier has no recorded number of its own on the page, only names, and parts get new names in the export. So its
  // clips go by the number of the action that set it in the lesson. Without exactly one such modifier the key stays as it is.
  function exportKey(key,steps){if(!String(key).startsWith('mod:'))return key;
    const all=(steps||[]).filter(s=>s.operator==='object.modifier_set'&&key.endsWith(':'+s.args?.name)),own=all.filter(s=>'mod:'+s.part+':'+s.args.name===key);
    const sets=own.length?own:all;   // a piece that is joined later goes by the finished part's name on the page
    return sets.length&&sets.at(-1).rec!=null&&new Set(sets.map(s=>s.object)).size===1?String(sets.at(-1).rec):key}

  const SHORT={cyl:'cylinder',ctr:'centre',cbore:'counterbore'};
  let called=n=>n;   // the name a part goes by on the page
  // "Backrest slats" -> "Backrest slat": what one of several equal parts is called (same as modules.one_of)
  const MANY={lens:'lens',gas:'gas',series:'series',shelves:'shelf',halves:'half',leaves:'leaf',knives:'knife',axes:'axis'};
  const oneOf=name=>String(name).replace(/[A-Za-z]+$/,last=>{const w=last.toLowerCase();if(!MANY[w]&&(w.length<4||!/[^suiao]s$/.test(w)))return last;
    return last[0]+(MANY[w]||(w.endsWith('ies')?w.slice(0,-3)+'y':/(x|ch|sh|ss)es$/.test(w)?w.slice(0,-2):w.slice(0,-1))).slice(1)});
  const numbered=n=>String(n||'').replace(/\.(\d{3})$/,(_,k)=>' '+(+k+1));      // the first copy, "Slat.001", is the second slat
  const partTitle=n=>capital(numbered(called(n)).replace(/([a-z])([A-Z])/g,'$1 $2').replace(/([A-Za-z])(\d)/g,'$1 $2').replace(/[._]+/g,' ').trim().toLowerCase().replace(/[a-z]+/g,w=>SHORT[w]||w))||'Part';
  return {callParts:f=>{called=f},KINDS,exportKey,known,clipText,clipSeconds,tool,mode,rows,runs,runTitle,firstRound,reason,sentence,merge,partTitle,oneOf}
});
