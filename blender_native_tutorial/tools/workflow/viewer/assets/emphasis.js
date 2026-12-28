/* What a recorded step is called on the editing screen, and what is emphasized in it for the learner.
   Three things can be emphasized in a step: its tool, the view it is seen from, and the mode it happens in.
   The first round comes from the AI (or, without it, from firstRound below); the author adds or removes. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Emphasis=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const KINDS=['tool','view','mode'];
  const opOf=o=>o?.args?.recorded?.op||'';
  // [operator, tool name, key, plain sentence when the lesson has none]
  const TOOLS=[
    [/^transform\.resize/,'Scale','S','Make it the right size.'],
    [/^transform\.rotate/,'Rotate','R','Turn it to face the right way.'],
    [/^transform\.translate/,'Move','G','Move it into place.'],
    [/^transform\.shrink_fatten/,'Fatten','Alt S','Make it thicker or thinner.'],
    [/^object\.transform_apply/,'Apply','Ctrl A','Save this size, so later changes stay even.'],
    [/^mesh\.inset/,'Inset','I','Draw a smaller outline inside the face.'],
    [/^mesh\.extrude/,'Extrude','E','Pull the face out.'],
    [/^mesh\.bevel/,'Bevel','Ctrl B','Trim the sharp edges.'],
    [/^mesh\.loopcut/,'Loop Cut','Ctrl R','Add a line around the shape.'],
    [/^mesh\.(merge|remove_doubles)/,'Merge','M','Bring the chosen points together.'],
    [/^mesh\.delete/,'Delete','X','Remove what you do not need.'],
    [/^(mesh|object)\.duplicate/,'Duplicate','Shift D','Make a copy.'],
    [/^object\.join/,'Join','Ctrl J','Join the pieces into one.'],
    [/^mesh\.subdivide/,'Subdivide','','Split the faces into smaller ones.'],
    [/^mesh\.bridge/,'Bridge','','Close the gap between the two rings.'],
    [/^mesh\.spin/,'Spin','','Sweep the outline around in a circle.'],
    [/^object\.shade/,'Shade Smooth','','Make the surface look smooth.'],
    [/^object\.convert/,'Convert','','Turn it into a mesh you can edit.'],
    [/^curve\.primitive/,'Curve','Shift A','Draw a path.'],
    [/^curve\.extrude/,'Extrude','E','Make the path longer.'],
    [/^(curve|modifier)\.settings/,'Settings','','Fine-tune the shape.'],
    [/^start$/,'Start shape','','Start from this shape.']];
  const MODIFIERS={Boolean:'Use one shape to cut or join another.',Array:'Copy it in a row.',Mirror:'Copy it to the other side.',
    Bevel:'Trim the sharp edges.',Solidify:'Give it some thickness.',Subsurf:'Make it rounder.'};
  // What a tool is for, said once in its own clip.
  const EXPLAIN={'Add Cube':'Add Cube draws a box where you drag. Drag the base, then move up for the height.',
    'Add Cylinder':'Add Cylinder draws a round part where you drag. Drag the base, then move up for the height.',Scale:'Scale makes a part bigger or smaller. Pull away to grow it.',Rotate:'Rotate turns a part. Use it when the part faces the wrong way.',
    Move:'Move slides a part to where it belongs.',Inset:'Inset draws a smaller outline inside a face. You can then pull just that part.',
    Extrude:'Extrude pulls a face out and builds new walls behind it.',Bevel:'Bevel cuts off a sharp edge, so it is smooth to touch.',
    Boolean:'Boolean lets one shape cut a hole in another.',Array:'Array makes copies in a row. Change one and they all change.',
    Mirror:'Mirror builds the other side for you.',Apply:'Apply saves the size, so later changes stay even.','Loop Cut':'Loop Cut adds a line around the shape, so you can bend or pull there.'};
  function clipText(kind,o){
    if(kind==='tool'){const t=tool(o);return EXPLAIN[t.name]||(/primitive/.test(opOf(o))?'Start with a simple '+t.name.toLowerCase()+'. You shape it into the part next.':t.name+'. '+t.say)}
    if(kind==='view')return 'Let us look from this side first.';
    return mode(o)==='Edit Mode'?'Switch to Edit Mode first. Now you can change just one face.':'Go back to Object Mode. Now you work on the whole part again.'}
  const clipSeconds=say=>Math.max(4,Math.round(say.split(/\s+/).length/2.4+1.5));   // time to hear it at a calm pace
  const capital=s=>s.replace(/^./,c=>c.toUpperCase());
  // {name, key, modifier, say}
  function tool(o){
    if(o?.args?.modifier){const name=String(o.operator||'').replace(/^Blender /,'').replace(/ \(.*\)$/,'');
      return {name,key:'',modifier:true,say:MODIFIERS[name]||'Change the shape. You can undo this later.'}}
    const op=opOf(o),add=/^mesh\.primitive_(?:uv_|ico_)?([a-z]+)_add/.exec(op);
    if(op==='object.primitive_draw')return {name:o.operator,key:'',say:{push:'Draw it on this face. You push it in next.',beside:'Draw it on the floor beside the model. You move it in next.'}[o.args.recorded.place]||'Draw it right where it goes.'};
    if(add)return {name:capital(add[1]),key:'Shift A',say:'Add a '+add[1]+' to start from.'};
    const t=TOOLS.find(([re])=>re.test(op));
    if(t)return {name:t[1],key:t[2],say:t[3]};
    return {name:capital((op.split('.')[1]||String(o?.operator||'Step')).replace(/_/g,' ')),key:'',say:''}}
  const mode=o=>!o?.args?.modifier&&o?.args?.recorded?.mode==='EDIT'?'Edit Mode':'Object Mode';
  const quiet=o=>/^object\.transform_apply/.test(opOf(o));   // housekeeping: no tile of its own

  // The tools of one part, as rows of one mode; the same tool twice in a row is one tile.
  function rows(ops,indexes){
    const out=[];
    for(const i of indexes){const o=ops[i];
      if(quiet(o)){out.at(-1)?.tiles.at(-1)?.steps.push(i);continue}
      const t=tool(o),m=mode(o);
      if(out.at(-1)?.mode!==m)out.push({mode:m,tiles:[]});
      const last=out.at(-1).tiles.at(-1);
      if(last&&last.name===t.name&&!!last.modifier===!!t.modifier)last.steps.push(i);
      else out.at(-1).tiles.push({...t,steps:[i]})}
    return out}

  // Without the AI: each tool where it is first used, and each mode where the lesson first enters it.
  function firstRound(ops){
    const seen=new Set(),modes=new Set(),out=new Map();let was=null;
    ops.forEach((o,i)=>{
      if(quiet(o)||opOf(o)==='start')return;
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
    if(kind==='mode')return 'first time in '+mode(ops[i]);
    const t=tool(ops[i]),later=ops.slice(i+1).filter(o=>{const x=tool(o);return x.name===t.name&&!!x.modifier===!!t.modifier}).length;
    return 'first use of '+t.name+(later?', and it comes back '+(later===1?'once':later+' times'):'')}
  // One row each time the work moves on to another part, as in the Blender player: [part, its steps, back again?]
  function runs(ops,from,to,nameOf){const out=[],seen=new Set();
    for(let i=from;i<=to;i++){const n=nameOf(ops[i]);
      if(!out.length||out.at(-1).name!==n)out.push({name:n,steps:[],again:seen.has(n)});
      seen.add(n);out.at(-1).steps.push(i)}
    return out}
  function runTitle(ops,run){const t=partTitle(run.name);if(!run.again)return t;
    return (run.steps.every(i=>ops[i].args?.modifier&&tool(ops[i]).name==='Boolean')?'Cut the ':'Finish the ')+t.toLowerCase()}
  // Sizes, keys and menus are worth a closer look; words that only repeat the sentence above are not.
  const exact=how=>/\d|\u25b8|\b(?:press|shift|ctrl|alt|tab|enter)\b/i.test(how||'');
  // "Engine Frame" -> "Engine frame", like every other heading
  const sentence=s=>String(s||'').replace(/ ([A-Z])(?=[a-z]+\b)/g,x=>x.toLowerCase());
  // The author's choice wins, one kind at a time; `star` is the older draft's mark for a whole step.
  function merge(first,edit){
    const mine=edit?.emphasis||{},out={};
    for(const k of KINDS){const v=mine[k]??(k==='tool'?edit?.star:undefined)??first?.[k];if(v)out[k]=v===true?true:v}
    return out}

  const SHORT={cyl:'cylinder',ctr:'centre',cbore:'counterbore'};
  const partTitle=n=>capital(String(n||'').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/([A-Za-z])(\d)/g,'$1 $2').replace(/[._]+/g,' ').trim().toLowerCase().replace(/[a-z]+/g,w=>SHORT[w]||w))||'Part';
  return {KINDS,clipText,clipSeconds,tool,mode,rows,runs,runTitle,firstRound,reason,exact,sentence,merge,partTitle}
});
