/* How each part can be made, for the AI to choose from (user decision 2026-12-26). Blender measured the places when it
   read the file (lesson.places); the AI picks one per part (/api/ways); the service checks the choice and falls back to
   its own rule (place_parts.place). */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.Ways=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const MOST=8,FAR=.7;   // the nearest free places are enough to choose from; the service refuses a longer push
  const round=x=>Math.round(x*10)/10;
  function side(v){const k=[0,1,2].reduce((a,b)=>Math.abs(v[b])>Math.abs(v[a])-1e-6?b:a),w=[['left','right'],['front','back'],['bottom','top']][k][v[k]>0?1:0];
    return Math.abs(v[k])>.99?w:'slanted '+w}

  // {size, parts} for the AI, or null when no part has a choice. A way's id is its number in the lesson.
  function summary(lesson,outline){
    const places=lesson?.places;if(!places?.parts)return null;
    const name={},info={},copy={},cuts={},cutters=new Set(places.cuts||[]);
    for(const s of lesson.steps)name[s.object]??=s.part;
    for(const s of lesson.steps){
      if(s.operator==='object.duplicate'&&name[s.args.source])copy[s.object]=name[s.args.source];
      for(const v of Object.values(s.args?.settings||{}))if(v&&cutters.has(v.part))cuts[v.part]=s.part}
    const whole=Math.hypot(...places.box[1].map((x,i)=>x-places.box[0][i])),chapter={},order=[];
    for(const a of outline.assemblies)for(const p of a.parts){chapter[p]=a.title;order.push(p)}
    const ids=Object.keys(name).sort((a,b)=>(order.indexOf(name[a])+1||1e9)-(order.indexOf(name[b])+1||1e9));
    // Could the part be drawn there when its turn comes? Not through a part that stands already, not where such parts hide
    // it from every side, not on a part of a later chapter.
    const free=(s,before,mine)=>!(s.through||[]).some(t=>before.has(t))&&s.seen.some(([hides])=>!hides.some(t=>before.has(t)))&&(!s.on||before.has(s.on)||chapter[name[s.on]]===mine);
    let choices=0;const before=new Set();
    const parts=ids.map(id=>{const out={name:name[id],chapter:chapter[name[id]]||null},p=places.parts[id];
      if(copy[id])out.copy_of=copy[id];
      if(cuts[id])out.cuts_a_hole_in=cuts[id];
      if(!p){before.add(id);return out}
      Object.assign(out,{shape:p.kind==='cube'?'box':'cylinder',size:p.size.map(round),middle:p.mid.map(round)});
      const ways=p.spots.map((s,i)=>({s,i})).filter(({s})=>s.far<=FAR*whole&&free(s,before,out.chapter)).sort((a,b)=>a.s.far-b.s.far).slice(0,MOST);
      if(ways.length){choices++;out.ways=ways.map(({s,i})=>({id:i,draw_on:s.on?side(s.axes[2])+' face of '+name[s.on]:'the floor, where it stays',push:Math.round(s.far)}))}
      before.add(id);return out});
    return choices?{size:Math.round(whole),parts}:null}
  return {summary};
});
