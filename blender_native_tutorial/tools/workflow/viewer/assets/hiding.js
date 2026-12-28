/* A part in the way: the learner hides it before a step (H) and brings it back after it (Alt H) (user decision 2026-12-28).
   The first choice is made by rule: a part is pushed straight through one other part and ends behind it. The author changes it. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Hiding=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const nameOf=o=>o?.args?.object||o?.source_name||'';
  const rec=o=>o?.args?.recorded||{};
  // H hides a whole part in Object Mode only.
  const can=o=>!o?.args?.modifier&&rec(o).mode!=='EDIT'&&/^(transform\.(translate|rotate|resize)|object\.(duplicate|primitive_draw))/.test(rec(o).op||'');
  function box(v){const lo=[1/0,1/0,1/0],hi=[-1/0,-1/0,-1/0];
    for(let i=0;i<v.length;i++){lo[i%3]=Math.min(lo[i%3],v[i]);hi[i%3]=Math.max(hi[i%3],v[i])}
    return {lo,hi,mid:lo.map((x,i)=>(x+hi[i])/2)}}
  const sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  // Does the line from a to b go through this shape?
  function pierces(mesh,a,b){const d=sub(b,a),P=i=>mesh.v.slice(3*i,3*i+3);
    for(let k=0;k<mesh.t.length;k+=3){const p=P(mesh.t[k]),e=sub(P(mesh.t[k+1]),p),f=sub(P(mesh.t[k+2]),p),h=cross(d,f),det=dot(e,h);
      if(Math.abs(det)<1e-12)continue;
      const s=sub(a,p),u=dot(s,h)/det,q=cross(s,e),w=dot(d,q)/det,t=dot(f,q)/det;
      if(u>=0&&w>=0&&u+w<=1&&t>0&&t<1)return true}
    return false}
  // The parts that stand when step i begins, in their shape of that moment.
  function standing(m,i,unseen){const out=new Map();
    for(let j=0;j<i;j++){const n=nameOf(m.operations[j]),f=m.frames[m.operations[j].id];if(n&&!unseen.has(n)&&f?.t?.length)out.set(n,f)}
    out.delete(nameOf(m.operations[i]));return out}
  // Step -> the part its part is pushed through. unseen: shapes that only cut.
  function inTheWay(m,unseen){const out=new Map(),last=new Map();
    m.operations.forEach((o,i)=>{const n=nameOf(o),f=m.frames[o.id],was=last.get(n);if(f?.v?.length)last.set(n,f);
      if(rec(o).place!=='push'||!/^transform\.translate/.test(rec(o).op||'')||!can(o)||unseen.has(n)||!was||!f?.v?.length)return;
      const a=box(was.v),b=box(f.v),way=sub(b.mid,a.mid),far=Math.hypot(...way);
      if(!far||way.filter(x=>Math.abs(x)>.001*far).length>1)return;         // one straight move
      const hits=[...standing(m,i,unseen)].filter(([,g])=>{const x=box(g.v);
        return !b.lo.every((lo,k)=>Math.min(b.hi[k],x.hi[k])-Math.max(lo,x.lo[k])>1e-3*far)&&pierces(g,a.mid,b.mid)});
      if(hits.length===1)out.set(i,hits[0][0])});
    return out}
  // The part hidden during each step, or ''. edits(o): the author's choice, a name, '' for nothing, undefined for none.
  // sourceOf(o): the part a copy is made of; copies made right after the step are made before the part comes back.
  function plan(ops,first,edits,sourceOf){const out=[];
    ops.forEach((o,i)=>{if(!can(o))return out.push('');
      const before=ops[i-1],copy=before&&/^object\.duplicate/.test(rec(o).op)&&[nameOf(before),sourceOf(before)].includes(sourceOf(o));
      const auto=first.get(i)||(copy?out[i-1]:''),v=edits(o)??auto;out.push(v===nameOf(o)?'':v)});
    return out}
  // Writes the plan on the steps of the Blender lesson. keyOf(o): the recorded action an operation came from.
  function write(lesson,ops,hidden,keyOf){const id={};for(const s of lesson.steps)id[s.part]??=s.object;
    for(let i=0;i<ops.length;i++){const n=hidden[i];if(!n||hidden[i-1]===n)continue;
      let j=i;while(hidden[j+1]===n)j++;
      const keys=new Set(ops.slice(i,j+1).map(keyOf)),mine=lesson.steps.filter(s=>s.rec!=null&&keys.has(String(s.rec)));
      if(id[n]&&mine.length){mine[0].hide=[id[n]];mine.at(-1).show=[id[n]]}}
    return lesson}
  return {can,standing,inTheWay,plan,write,box};
});
