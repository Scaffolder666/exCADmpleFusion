/* The steps a learner will get, for the editing screen (user decision 2026-12-26). The service rewrites the recording
   once the parts are grouped: a part is drawn on the face where it sits, drawn in front and pushed in, or made beside
   the model and moved in (author_lesson, draft). Here the recorded operations and shapes follow that lesson. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Placed=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const nameOf=o=>o?.args?.object||o?.source_name||'';
  const opOf=o=>o?.args?.recorded?.op||'';
  const BUILD=/^(mesh\.primitive_|transform\.(translate|resize|rotate)$|object\.transform_apply$)/;
  const near=(a,b,tol)=>a.every((x,i)=>Math.abs(x-b[i])<=tol);
  function box(v){const lo=[1/0,1/0,1/0],hi=[-1/0,-1/0,-1/0];
    for(let i=0;i<v.length;i++){lo[i%3]=Math.min(lo[i%3],v[i]);hi[i%3]=Math.max(hi[i%3],v[i])}
    return {mid:lo.map((x,i)=>(x+hi[i])/2),size:lo.map((x,i)=>hi[i]-x)}}
  const shift=(v,d)=>v.map((x,i)=>x+d[i%3]);
  function turn(v,axis,angle,c){const a='XYZ'.indexOf(axis),u=(a+1)%3,w=(a+2)%3,cs=Math.cos(angle),sn=Math.sin(angle),out=v.slice();
    for(let k=0;k<v.length;k+=3){const x=v[k+u]-c[u],y=v[k+w]-c[w];out[k+u]=c[u]+cs*x-sn*y;out[k+w]=c[w]+sn*x+cs*y}
    return out}

  // a cylinder with few sides (a nut) is narrower than its radius says
  const fits=(got,want,tol,kind)=>kind==='cube'?near(got,want,tol):Math.abs(got[2]-want[2])<=tol&&Math.max(got[0],got[1])<=want[0]+tol&&Math.min(got[0],got[1])>=want[0]*.45;

  // The part's shape after each of its first steps, found backwards from where it ends up; null when they do not fit.
  function shapes(end,draw,moves){
    const p=draw.args.params,size=draw.args.kind==='cube'?[p.x,p.y,p.z]:[2*p.radius,2*p.radius,p.depth],tol=.02*Math.max(...size),flat=near(draw.args.rotation,[0,0,0],1e-6);
    for(const sign of [1,-1]){
      const out=[end];
      for(let i=moves.length-1;i>=0;i--){const a=moves[i].args;let v=out[0];
        if(a.transform==='translate')v=shift(v,a.value.map(x=>-x));
        else if(a.transform==='rotate')for(const r of (a.moves||[a]).slice().reverse())v=turn(v,r.orient_axis,-sign*r.value,box(v).mid);
        else return null;
        out.unshift(v)}
      const b=box(out[0]);
      if(near(b.mid,draw.args.location,tol)&&(!flat||fits(b.size,size,tol,draw.args.kind)))return out}
    return null}

  // Standing on the floor (the first part, usually) there is no face to mark; a first part in the air has only its shape.
  function where(st,first){const {location:l,params:p,rotation:r}=st.args,h=p.z??p.depth;
    if(near(r,[0,0,0],1e-6)&&Math.abs(l[2]-h/2)<=.01*h)return 'on the floor, right where it goes.';
    return first?'right on the coloured shape.':'on the marked face, right where it goes.'}
  function words(st,place,kind,name,first){
    if(st.operator==='object.primitive_draw')return {title:'Draw the '+name,how:'Pick the Add '+kind+' tool. '+({
      push:'Draw the '+name+' on the marked face. It is pushed in next.',
      beside:'Draw the '+name+' on the floor beside the model, where nothing hides it. It is moved in next.'}[place]||'Draw the '+name+' '+where(st,first))};
    if(st.args.transform==='rotate')return {title:'Turn the '+name,how:'Rotate the '+name+' until it fits the coloured shape.'};
    return place==='push'?{title:'Push the '+name+' in',how:'Push the '+name+' straight in, onto the coloured shape.'}
      :{title:'Move the '+name+' in',how:'Move the '+name+' onto the coloured shape.'}}

  const LABEL={BOOLEAN:'Boolean',ARRAY:'Array',MIRROR:'Mirror',BEVEL:'Bevel',SOLIDIFY:'Solidify',SCREW:'Screw',SUBSURF:'Subsurf'};
  const CUT={DIFFERENCE:'Cut',UNION:'Join',INTERSECT:'Intersect'};
  // A modifier that was made fast later ("Make the cuts stay") is not in the file any more, only "Add Modifier" was recorded.
  // The lesson knows what it was: the card says the same as for a modifier that is still there.
  function saved(o,lesson,text){
    const seq=o.args?.recorded?.seq,mine=lesson.steps.filter(s=>s.rec===seq&&/^object\.modifier_(add|set)$/.test(s.operator)),type=LABEL[mine[0]?.args.type];
    if(opOf(o)!=='object.modifier_add'||o.args.modifier||!type)return o;
    const set=Object.assign({},...mine.map(s=>s.args.settings)),cutter=lesson.steps.find(s=>s.object===set.object?.part)?.part,how=CUT[set.operation||'DIFFERENCE'];
    text[o.id]={...text[o.id],tool:'Blender '+type,title:type==='Boolean'&&cutter?how+' with a Boolean · '+cutter:type,
      ...(cutter?{how:'Select '+nameOf(o)+'. In Properties ▸ Modifiers (wrench), Add Modifier ▸ Generate ▸ '+type+'. Set Object '+cutter+'.'+(mine.some(s=>s.put_away)?' Then click '+cutter+' and press H to hide it.':'')}:{})};
    return {...o,operator:'Blender '+type,args:{...o.args,modifier:mine[0].args.name,changed:cutter?[['Object',cutter]]:[]}}}

  // A set of parts that comes again is copied in one go: its copies are one shape of one step.
  function sets(lesson,own,frames,text){
    const gone=new Set();
    for(const s of lesson.steps)if(s.args?.with?.length){
      const lead=own.get(s.part)?.at(-1),more=s.args.with.map(w=>own.get(w.part)?.at(-1)),all=[lead,...more].map(o=>frames[o?.id]);
      if(!all.every(f=>f?.v?.length))continue;
      let n=0;const t=[];for(const f of all){for(const i of f.t)t.push(i+n);n+=f.v.length/3}
      frames[lead.id]={...frames[lead.id],v:all.flatMap(f=>[...f.v]),t,s:[]};
      text[lead.id]={...text[lead.id],title:'Copy the whole set',do:s.do,how:'Click one part of the set, then hold Shift and click the others. Press Shift+D, right-click, and move the copies onto the coloured shape.'};
      for(const w of s.args.with)gone.add(w.part)}
    return gone}

  // The model with the lesson's steps in the lesson's order; null when a part does not fit (the recording is shown then).
  function apply(m,lesson){
    const raw=m.blender_lesson.steps,frames={...m.frames},text={...m.content.steps},own=new Map(),at=new Map(),mods=new Map(),out=[],units=[],gone=new Set();
    // pieces that are joined later have the finished object's name here, but are parts of their own in the lesson
    const pieces=new Map(raw.filter(s=>s.rec!=null).map(s=>[String(s.rec),s.part])),partOf=o=>pieces.get(String(o.args?.recorded?.seq))||nameOf(o);
    m.operations.forEach(o=>{const n=partOf(o);if(!own.has(n))own.set(n,[]);own.get(n).push(o)});
    const inSet=sets(lesson,own,frames,text);
    for(const s of lesson.steps){const o=s.operator==='object.duplicate'&&own.get(s.part)?.[0],f=frames[o?.id];          // a copy comes from the part it is made of
      if(f?.v?.length&&s.args.orient==='GLOBAL'&&s.args.value.some(x=>x))frames[o.id]={...f,from:shift([...f.v],s.args.value.map(x=>-x))}}
    lesson.steps.forEach((s,i)=>{if(s.rec!=null&&!at.has(String(s.rec)))at.set(String(s.rec),i);
      if(s.args?.name&&/^object\.modifier/.test(s.operator))mods.set(s.part+'|'+s.args.name,i)});
    for(const [name,ops] of own){
      if(inSet.has(name)){ops.forEach(o=>gone.add(o.id));continue}
      const now=lesson.steps.filter(s=>s.part===name),was=raw.filter(s=>s.part===name);let rest=ops,made=[];
      if(now[0]?.operator==='object.primitive_draw'){
        const n=was.findIndex(s=>!/^object\.(primitive_add|transform|transform_apply)$/.test(s.operator)),stop=n<0?1/0:+was[n].rec;
        let k=0;while(k<ops.length&&BUILD.test(opOf(ops[k]))&&ops[k].args.recorded.mode!=='EDIT'&&ops[k].args.recorded.seq<stop)k++;
        const first=new Set(was.slice(0,n<0?undefined:n).map(s=>s.id)),moves=now.slice(1).filter(s=>s.operator==='object.transform'&&first.has(s.id.replace(/:move$/,'')));
        const end=k&&m.frames[ops[k-1].id],found=end?.v?.length&&shapes(end.v,now[0],moves);
        if(!found)return null;
        const kind=now[0].args.kind==='cube'?'Cube':'Cylinder',place=now[0].args.place;
        made=[now[0],...moves].map((s,i)=>{const id=ops[0].id+'~'+i,draw=!i,op=draw?'object.primitive_draw':'transform.'+s.args.transform;
          frames[id]={...end,v:found[i],s:[]};
          text[id]={...words(s,place,kind,name,s===lesson.steps[0]),tool:draw?'Add '+kind:s.args.transform==='rotate'?'Rotate (R)':'Move (G)'};
          return {...ops[0],id,operator:text[id].tool,args:{object:nameOf(ops[0]),recorded:{op,props:draw?{kind:kind.toLowerCase()}:s.args.transform==='rotate'?{orient_axis:s.args.orient_axis,value:s.args.value}:{},
            mode:'OBJECT',seq:s.rec,place},settings:{},changed:[]}}});
        units.push({id:'make-'+ops[0].id,title:'Make the '+name,step_ids:made.map(o=>o.id)});ops.slice(0,k).forEach(o=>gone.add(o.id));
        rest=ops.slice(k)}
      let last=-1;
      for(const o of [...made,...rest]){
        const key=o.args?.recorded?.seq,saved_at=key==null?mods.get(name+'|'+o.args?.modifier):undefined,i=key!=null?at.get(String(key)):saved_at;
        if(opOf(o)==='modifier.settings'&&rest.some(x=>x.args?.recorded?.seq==null&&mods.get(name+'|'+x.args?.modifier)===i)){gone.add(o.id);continue}      // the saved modifier itself shows it
        if(saved_at==null)last=Math.max(last,i??last);
        out.push({o:saved(o,lesson,text),i:saved_at??last,k:out.length})}}
    if(!lesson.modules)for(const u of m.content.follow_units||[]){const left=u.step_ids.filter(id=>!gone.has(id));if(left.length)units.push({...u,step_ids:left})}
    // the sentence Blender will show; for a saved modifier the one that says what it is for
    const lines=new Map();lesson.steps.forEach(s=>{const key=s.rec!=null&&!/^object\.modifier/.test(s.operator)?String(s.rec):s.args?.name?s.part+'|'+s.args.name:'';
      if(key&&s.do&&(!lines.has(key)||s.args?.settings?.object))lines.set(key,s.do)});
    for(const {o} of out){const seq=o.args?.recorded?.seq,line=lines.get(o.args?.modifier?nameOf(o)+'|'+o.args.modifier:String(seq));if(line&&!text[o.id]?.do)text[o.id]={...text[o.id],do:line}}
    out.sort((a,b)=>a.i-b.i||a.k-b.k);
    // a lesson that comes with modules (service, modules.py): these are its sections
    if(lesson.modules){const id=new Map(lesson.steps.map((s,i)=>[s.id,i])),of=[];units.length=0;
      lesson.modules.forEach((x,n)=>x.step_ids.forEach(s=>of[id.get(s)]=n));
      for(const {o,i} of out){const n=of[Math.max(0,i)],x=lesson.modules[n];if(units.at(-1)?.module!==n)units.push({id:'mod-'+x.id,module:n,kind:x.kind,title:x.title,step_ids:[]});units.at(-1).step_ids.push(o.id)}}
    return {...m,id:m.id+'~placed',operations:out.map(x=>{const skill=lesson.steps[x.i]?.skill;return skill?{...x.o,skill}:x.o}),frames,content:{...m.content,steps:text,follow_units:units},blender_lesson:lesson,placed:true,_marked:false}}

  return {apply,shapes}
});
