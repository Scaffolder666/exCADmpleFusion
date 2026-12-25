/* What the author reads: one line per thing that happens to a part. A part's first block, its size and its place
   are one moment, as a video teacher says them in one breath; so are cuts in a row, and an outline with its pull.
   The first moment of each kind is starred (shown large); the author can star or unstar any. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Moments=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const ORDER=['make','size','turn','move'];
  // One operation that is a moment of its own: [kind, sentence]. 'other' is never starred.
  const ALONE=[
    [/^mesh\.loopcut/,'other','Add lines around the PART, to shape it there.'],[/^mesh\.subdivide/,'other','Split the faces of the PART into smaller ones.'],
    [/^mesh\.(merge|remove_doubles)/,'other','Bring the chosen points of the PART together.'],[/^mesh\.delete/,'other','Remove what you do not need from the PART.'],
    [/^mesh\.bridge/,'other','Close the gap between the two rings of the PART.'],[/^mesh\.spin/,'spin','Sweep the shape around to form the PART.'],
    [/^mesh\.duplicate/,'other','Copy the chosen piece of the PART.'],[/^object\.duplicate/,'copy','Copy the PART and move the copy into place.'],
    [/^object\.join/,'join','Join the pieces of the PART into one.'],[/^object\.shade/,'other','Make the PART look smooth.'],
    [/^object\.convert/,'other','Turn the PART into a mesh you can edit.'],[/^modifier\.settings/,'other','Fine-tune the PART.'],
    [/^curve\.primitive/,'path','Draw a path for the PART.'],[/^curve\.extrude/,'other','Make the path of the PART longer.'],[/^curve\.settings/,'other','Give the path of the PART its thickness.']];
  const MODIFIER={Solidify:'Give the PART some thickness.',Subsurf:'Make the PART rounder.'};
  const modifierOf=o=>String(o.operator||'').replace(/^Blender /,'').replace(/ \(.*\)$/,'');
  const alone=o=>o.args?.modifier?null:ALONE.find(([re])=>re.test(o.args?.recorded?.op||''));
  function kindOf(o){
    const op=o.args?.recorded?.op||'',edit=o.args?.recorded?.mode==='EDIT'&&!o.args.recorded.before?.all;
    if(o.args?.modifier){
      const m=modifierOf(o);
      if(m==='Boolean')return changed(o,'Operation')==='Union'?'join':'cut';
      return {Array:'copy',Mirror:'copy',Bevel:'trim'}[m]||'other'}
    if(op==='start'||/^mesh\.primitive_/.test(op))return 'make';
    if(!edit&&/^transform\.(resize|translate|rotate)$|^object\.transform_apply$/.test(op))return 'place';
    if(/^mesh\.(inset|extrude)/.test(op))return 'pull';
    if(op==='mesh.bevel')return 'trim';
    if(/^transform\./.test(op))return 'shape';        // only the chosen faces or points
    return alone(o)?.[1]||'other'}
  const changed=(o,name)=>(o.args?.changed||[]).find(([k])=>k===name)?.[1];
  const partOf=o=>o.args?.object||o.source_name||'';
  // Moments of operations start..end, each {start,end,kind,part}.
  function split(ops,start,end){
    const out=[];
    for(let i=start;i<=end;i++){
      const k=kindOf(ops[i]),p=partOf(ops[i]),last=out.at(-1);
      const goesOn=last&&last.part===p&&(k==='place'&&(last.kind==='make'||last.kind==='place')||k===last.kind&&['cut','join','copy','pull','trim','shape'].includes(k));
      if(goesOn)last.end=i;else out.push({start:i,end:i,kind:k,part:p})}
    return out}
  const SHORT={cyl:'cylinder',ctr:'centre',cbore:'counterbore'};
  const words=n=>String(n||'').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/([A-Za-z])(\d)/g,'$1 $2').toLowerCase().replace(/[a-z]+/g,w=>SHORT[w]||w);
  const HOLLOW=/hole|bore|passage|port|notch|slot|pocket|groove|seat|recess|clear/;
  const list=a=>a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a.at(-1);
  // short: the line of a quiet moment
  function say(m,ops,short){
    const run=ops.slice(m.start,m.end+1),name=words(m.part)||'part',part=m.cutter&&m.kind!=='cut'&&HOLLOW.test(name)?'shape for the '+name:name,has=re=>run.some(o=>re.test(o.args?.recorded?.op||''));
    const many=new Set(run.map(o=>changed(o,'Object')).filter(Boolean)).size;
    const others=()=>many>3?many+' shapes':list([...new Set(run.map(o=>words(changed(o,'Object'))).filter(Boolean).map(n=>'the '+n))])||'the other part';
    if(m.kind==='make'||m.kind==='place'){
      const shape=/primitive_(?:uv_|ico_)?([a-z]+)_add/.exec(run.map(o=>o.args?.recorded?.op||'').join(' '))?.[1]||'simple shape';
      const does=[...(m.kind==='make'?['add a '+shape]:[]),...(has(/resize$/)?['size it']:[]),...(has(/rotate$/)?['turn it']:[]),...(has(/translate$/)?['move it into place']:[])];
      if(short)return (m.kind==='make'?'Make':'Adjust')+' the '+part;
      return m.kind==='make'?'Make the '+part+': '+(list(does))+'.':'Adjust the '+part+(does.length?': '+list(does):'')+'.'}
    if(m.kind==='shape'){
      const size=run.filter(o=>/resize$/.test(o.args.recorded.op)).flatMap(o=>o.args.recorded.props?.value||[]),fat=run.find(o=>/shrink_fatten$/.test(o.args.recorded.op));
      if(fat)return 'Make the '+part+(fat.args.recorded.props?.value<0?' thinner.':' thicker.');
      const does=[...(size.length?['make it '+(size.some(v=>v>1)?size.some(v=>v<1)?'the right size':'bigger':'smaller')]:[]),...(has(/rotate$/)?['tilt it']:[]),...(has(/translate$/)?['move it']:[])];
      return 'Choose one side of the '+part+' and '+list(does)+'.'}
    const one=alone(run[0])?.[2]||MODIFIER[modifierOf(run[0])];
    if(one)return one.replace('PART',part);
    if(m.kind==='cut')return 'Cut '+others()+' out of the '+part+'.';
    if(m.kind==='join')return 'Join '+others()+' to the '+part+'.';
    if(m.kind==='copy')return run.every(o=>/Mirror/.test(o.operator))?'Copy the '+part+' to the other side.':'Copy the '+part+' in a row.';
    if(m.kind==='trim')return 'Trim the sharp edges of the '+part+'.';
    if(m.kind==='pull')return has(/inset/)&&has(/extrude/)?'Draw a smaller outline on the '+part+' and pull it out.':has(/inset/)?'Draw a smaller outline on the '+part+'.':'Pull a face of the '+part+' out.';
    return ''}
  return {split,say,kindOf,words};
});
