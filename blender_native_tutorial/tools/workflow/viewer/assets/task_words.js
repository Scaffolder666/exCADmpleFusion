/* Short task sentences from recorded operations. Unknown operations stay blank.
   No dimensions, shortcuts or inferred design intent are added. */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.ExcamTaskWords=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
  const clean=s=>String(s||'').replace(/\s+/g,' ').trim();
  const sentence=s=>s? s.replace(/[.!?]+$/,'')+'.':'';
  function task(record,part){
    if(!record||typeof record!=='object')return '';
    const op=record.op||'', p=record.props||{}, name=clean(part||record.object);
    const target=record.mode==='EDIT'?'the selected geometry':name||'the object';
    const faces=record.mode==='EDIT'?'the selected faces':target;
    const axes=Array.isArray(p.constraint_axis)?'XYZ'.split('').filter((_,i)=>p.constraint_axis[i]):[];
    const axis=axes.length===1?' along '+axes[0]: '';
    if(op==='transform.resize'){
      const v=Array.isArray(p.value)?p.value:[];
      const changed=v.filter(x=>typeof x==='number'&&Math.abs(x-1)>1e-6);
      const verb=changed.length&&changed.every(x=>x>1)?'Enlarge':changed.length&&changed.every(x=>x>=0&&x<1)?'Shrink':'Resize';
      return sentence(verb+' '+target+(axes.length===1?' along '+axes[0]:''));
    }
    if(op==='transform.translate'){
      const i=axes.length===1?'XYZ'.indexOf(axes[0]):-1, v=Array.isArray(p.value)?p.value[i]:null;
      const direction=i>=0&&typeof v==='number'&&Math.abs(v)>1e-9?
        ' in the '+(v>0?'positive':'negative')+' '+axes[0]+' direction':axis;
      return sentence('Move '+target+direction);
    }
    if(op==='transform.rotate'){
      const a=/^[XYZ]$/.test(p.orient_axis||'')?p.orient_axis:axes.length===1?axes[0]:'';
      return sentence('Rotate '+target+(a?' around '+a:''));
    }
    if(op==='transform.shrink_fatten')return sentence('Move '+faces+' along their normals');
    if(op==='mesh.inset')return sentence('Inset '+faces);
    if(op==='mesh.bevel')return sentence('Bevel '+(p.affect==='VERTICES'?'the selected vertices':'the selected edges'));
    if(['mesh.extrude_region_move','mesh.extrude_context_move','mesh.extrude_region_shrink_fatten',
        'view3d.edit_mesh_extrude_move_normal'].includes(op))return sentence('Extrude '+target);
    if(['mesh.duplicate_move','object.duplicate_move','object.duplicate_move_linked'].includes(op))
      return sentence('Duplicate '+target);
    const primitive=/^mesh\.primitive_(.+)_add$/.exec(op);
    if(primitive){
      const shape=primitive[1].replace(/_/g,' ');
      return sentence(record.mode==='EDIT'?'Add a '+shape+' to the mesh':
        name?'Add '+name+' as a '+shape:'Add a '+shape);
    }
    const verbs={
      'mesh.dissolve_edges':'Dissolve the selected edges',
      'mesh.dissolve_faces':'Dissolve the selected faces',
      'mesh.dissolve_verts':'Dissolve the selected vertices',
      'mesh.delete':'Delete the selected geometry',
      'mesh.edge_face_add':'Create an edge or face from the selection',
      'mesh.bridge_edge_loops':'Bridge the selected edge loops',
      'mesh.subdivide':'Subdivide the selected geometry',
      'mesh.normals_make_consistent':'Recalculate the face normals',
      'mesh.flip_normals':'Flip the selected face normals',
      'mesh.loopcut_slide':'Cut a loop through the mesh',
      'mesh.merge':'Merge the selected vertices',
      'mesh.spin':'Spin the selected geometry'
    };
    return sentence(verbs[op]||'');
  }
  return {task};
});
