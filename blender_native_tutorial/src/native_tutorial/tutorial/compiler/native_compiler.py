"""Compile authored interactive tutorials with *actual built-in bpy.ops*.

This runs ONLY inside a separate --background --factory-startup Blender
process. The active learner's Blender window, Undo, Edit Mode and native
operators are untouched. No source Feature History or recording is required.

Each operation samples an ORIGINAL Blender operator on a disposable copy of
the reference mesh, rather than reproducing geometry with handwritten math.
For example `mesh.extrude_region_move` is called at every sample distance.
"""
import json
import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Vector
from ..engine import read_spec, COMPILED_FORMAT, is_legacy_step, catalog_tools
from ..content.phone_stand.starter import practice_mesh, REAR_Y

SAMPLES=15
# Every frame stores the whole mesh, so a long lesson on a dense part (a
# Fusion replay: 126 steps of ~1000 vertices) outgrows the player's 50 MB
# limit. A step keeps all 15 frames up to this many vertices in total and
# fewer, never under 3, beyond it; small meshes are unchanged.
SAMPLE_VERTEX_BUDGET=2500


def sample_count(vertices):
    return max(3,min(SAMPLES,SAMPLE_VERTEX_BUDGET//max(1,int(vertices))))


def _enter_edit(obj):
    if obj.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for selected in tuple(bpy.context.selected_objects):
        selected.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.mode_set(mode='EDIT')


def _exit_edit(obj):
    if obj.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')


def _select(obj, selector):
    """Choose source CAD geometry for a Blender native Edit Mode operation."""
    _enter_edit(obj)
    if selector=='linked':
        # Select Linked (Ctrl+L): the whole piece the current selection touches.
        bpy.ops.mesh.select_linked(delimit=set())
        selector='keep'
    if selector=='loose_parts':
        return _select_loose_parts(obj)
    if selector=='copies':
        return _select_copies(obj)
    if selector=='keep':
        # Keep what the previous step left selected (e.g. a just-added cutter).
        bm=bmesh.from_edit_mesh(obj.data)
        points=[tuple(v.co) for v in bm.verts if v.select] or [tuple(v.co) for v in bm.verts]
        return [sum(p[i] for p in points)/len(points) for i in range(3)]
    if isinstance(selector,dict) and 'indices' in selector:
        return _select_indices(obj,selector)
    if isinstance(selector,dict):
        return _select_edges_on(obj,selector['edges_on'])
    tool=bpy.context.tool_settings
    edge_mode=selector in ('highest_edges','all_edges')
    tool.mesh_select_mode=(False, True, False) if edge_mode else (False,False,True)
    bm=bmesh.from_edit_mesh(obj.data)
    bm.select_mode={'EDGE'} if edge_mode else {'FACE'}
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    for v in bm.verts:v.select_set(False)
    for e in bm.edges:e.select_set(False)
    for f in bm.faces:f.select_set(False)
    selected=[]
    if selector=='highest_edges':
        top=max(v.co.z for v in bm.verts)
        # Only edges along the top of the back support, not every edge.
        selected=[e for e in bm.edges if all(abs(v.co.z-top)<.025 for v in e.verts)]
        if not selected:raise ValueError('No upper edges available for native Bevel')
        for e in selected:e.select_set(True)
        points=[tuple(v.co) for edge in selected for v in edge.verts]
    elif selector in ('rear_top_face','front_top_face'):
        candidates=[]
        for f in bm.faces:
            c=f.calc_center_median()
            if f.normal.z<.65:continue
            if selector=='rear_top_face' and c.y>=REAR_Y-.002:
                candidates.append(f)
            if selector=='front_top_face' and c.y<REAR_Y-.03:
                candidates.append(f)
        if not candidates:raise ValueError('Face not found: '+selector)
        # Selecting one face matches how the learner uses Blender; avoid
        # selecting surrounding walls or unrelated faces.
        chosen=max(candidates,key=lambda f:f.calc_area())
        chosen.select_set(True)
        selected=[chosen]
        points=[tuple(v.co) for v in chosen.verts]
    elif selector=='all_edges':
        for e in bm.edges:e.select_set(True)
        points=[tuple(v.co) for v in bm.verts]
    elif selector in ('top_face','bottom_face','front_face','back_face','left_face','right_face'):
        axis,sign={'top_face':(2,1),'bottom_face':(2,-1),'front_face':(1,-1),
                   'back_face':(1,1),'left_face':(0,-1),'right_face':(0,1)}[selector]
        candidates=[f for f in bm.faces if f.normal[axis]*sign>.6]
        if not candidates:raise ValueError('No face matching '+selector)
        extreme=max(f.calc_center_median()[axis]*sign for f in candidates)
        chosen=max((f for f in candidates if f.calc_center_median()[axis]*sign>=extreme-.001),key=lambda f:f.calc_area())
        chosen.select_set(True)
        points=[tuple(v.co) for v in chosen.verts]
    elif selector=='all_faces':
        selected=list(bm.faces)
        for f in selected:f.select_set(True)
        points=[tuple(v.co) for f in selected for v in f.verts]
    elif selector=='all_verts':
        tool.mesh_select_mode=(True,False,False)
        bm.select_mode={'VERT'}
        for v in bm.verts:v.select_set(True)
        points=[tuple(v.co) for v in bm.verts]
    else:
        raise ValueError('Unknown selector '+selector)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
    center=[sum(v[i] for v in points)/len(points) for i in range(3)]
    return center


def _select_indices(obj,selector):
    """Exactly the vertices, edges or faces a recorded author selected: the
    lesson re-runs the same tools on the same mesh, so the numbering is the same."""
    mode=selector['mode']
    tool=bpy.context.tool_settings
    tool.mesh_select_mode=(mode=='VERT',mode=='EDGE',mode=='FACE')
    bm=bmesh.from_edit_mesh(obj.data)
    bm.select_mode={mode}
    items={'VERT':bm.verts,'EDGE':bm.edges,'FACE':bm.faces}[mode]
    items.ensure_lookup_table()
    for group in (bm.verts,bm.edges,bm.faces):
        for x in group:x.select_set(False)
    if any(i>=len(items) for i in selector['indices']):
        raise ValueError('Recorded selection does not fit this mesh')
    picked=[items[i] for i in selector['indices']]
    if 'center' in selector and len(picked)==1:
        # one element: if this numbering moved it (Blender numbers new loops its own way), take the
        # element that sits where the author's did
        mw=obj.matrix_world
        def where(x):
            return mw@(x.calc_center_median() if mode=='FACE' else (x.verts[0].co+x.verts[1].co)/2 if mode=='EDGE' else x.co)
        want=Vector(selector['center'])
        if (where(picked[0])-want).length>1e-3:
            picked=[min(items,key=lambda x:(where(x)-want).length)]
    for x in picked:x.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
    points=[tuple(v.co) for x in picked for v in (x.verts if mode!='VERT' else [x])]
    return [sum(p[i] for p in points)/len(points) for i in range(3)]


EDGE_TOLERANCE=2e-3


def _loose_pieces(bm):
    seen=set();parts=[]
    for v in bm.verts:
        if v in seen:continue
        seen.add(v);stack=[v];piece=[]
        while stack:
            x=stack.pop();piece.append(x)
            for e in x.link_edges:
                y=e.other_vert(x)
                if y not in seen:seen.add(y);stack.append(y)
        parts.append(piece)
    return parts


def _select_copies(obj):
    """Select the selected loose piece and every loose piece shaped like it
    (same vertex count and size): a tool and its Shift+D copies, picked with
    L over each. Unlike loose_parts, other loose pieces of the part stay out,
    and the select mode is left as it is."""
    bm=bmesh.from_edit_mesh(obj.data)
    parts=_loose_pieces(bm)
    def sign(piece):
        return (len(piece),tuple(round(max(v.co[i] for v in piece)-min(v.co[i] for v in piece),4) for i in range(3)))
    ref=[p for p in parts if any(v.select for v in p)]
    if len(ref)!=1:raise ValueError('copies: select exactly one piece first')
    key=sign(ref[0])
    chosen=[p for p in parts if sign(p)==key]
    if len(chosen)<2:raise ValueError('copies: no copies of the selected piece')
    for f in bm.faces:f.select_set(False)
    for e in bm.edges:e.select_set(False)
    for v in bm.verts:v.select_set(False)
    verts=[v for p in chosen for v in p]
    for v in verts:v.select_set(True)
    bm.select_flush(True)
    bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
    return [sum(v.co[i] for v in verts)/len(verts) for i in range(3)]


def _select_loose_parts(obj):
    """Select every loose piece except the part itself (the piece with the
    biggest bounding box): the learner's cutters, picked with L / Shift+L."""
    bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    bm=bmesh.from_edit_mesh(obj.data);bm.select_mode={'FACE'}
    seen=set();parts=[]
    for v in bm.verts:
        if v in seen:continue
        seen.add(v);stack=[v];piece=[]
        while stack:
            x=stack.pop();piece.append(x)
            for e in x.link_edges:
                y=e.other_vert(x)
                if y not in seen:seen.add(y);stack.append(y)
        parts.append(piece)
    if len(parts)<2:raise ValueError('No loose cutter pieces to select')
    def box(piece):
        return math.prod(max(v.co[i] for v in piece)-min(v.co[i] for v in piece)+1e-9 for i in range(3))
    parts.sort(key=box)
    for v in bm.verts:v.select_set(False)
    for e in bm.edges:e.select_set(False)
    for f in bm.faces:f.select_set(False)
    chosen=[v for piece in parts[:-1] for v in piece]
    for v in chosen:v.select_set(True)
    bm.select_flush(True)
    bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
    return [sum(v.co[i] for v in chosen)/len(chosen) for i in range(3)]


def _on_segment(co,a,b):
    ab=[b[i]-a[i] for i in range(3)];L2=sum(x*x for x in ab) or 1e-12
    t=sum((co[i]-a[i])*ab[i] for i in range(3))/L2
    if t<-1e-4 or t>1+1e-4:return False
    return sum((co[i]-a[i]-t*ab[i])**2 for i in range(3))<=EDGE_TOLERANCE**2


def _select_edges_on(obj,segments):
    """Select mesh edges whose two vertices lie on the given exact segments."""
    bpy.context.tool_settings.mesh_select_mode=(False,True,False)
    bm=bmesh.from_edit_mesh(obj.data);bm.select_mode={'EDGE'}
    for v in bm.verts:v.select_set(False)
    for e in bm.edges:e.select_set(False)
    for f in bm.faces:f.select_set(False)
    chosen=[e for e in bm.edges if any(all(_on_segment(v.co,a,b) for v in e.verts) for a,b in segments)]
    if not chosen:raise ValueError('No mesh edges on the requested segments')
    for e in chosen:e.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
    points=[tuple(v.co) for e in chosen for v in e.verts]
    return [sum(p[i] for p in points)/len(points) for i in range(3)]


# Boolean is demonstrated in two native halves: first the cutter cube is
# added (Shift+A > Cube, growing to its size), then Intersect (Boolean) cuts.
BOOLEAN_CUTTER_SPLIT=.5


def _prepare_boolean(args,grow=1.):
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    g=max(.05,min(1.,grow))
    result=bpy.ops.mesh.primitive_cube_add(size=2,location=tuple(args['cutter_center']),
                                          scale=tuple(float(n)/2*g for n in args['cutter_size']))
    if 'FINISHED' not in result:raise RuntimeError('Could not create Boolean operand')

def _execute_boolean(args):
    result=bpy.ops.mesh.intersect_boolean(operation=args['operation'],use_self=False,solver='EXACT')
    if 'FINISHED' not in result:raise RuntimeError('Boolean operation failed')
    return result

FIXED_VECTORS={'location','rotation','center','axis','plane_co','plane_no','cutter_center'}


def _interpolate(op,key,spec,value,fraction):
    """Sample size-like values gradually (0 -> value); positions stay put."""
    if spec['type']!='float' or key in FIXED_VECTORS:return value,False
    if spec.get('length'):
        if op=='transform.resize':return [1+(v-1)*fraction for v in value],True
        return [v*fraction for v in value],True
    lo=spec.get('min',-1e6)
    return max(lo,value*fraction),True


def _apply_catalog(op,args,fraction):
    """Any headless-verified Blender tool from the catalog, with its own params."""
    tool=catalog_tools()[op]
    kwargs={};gradual=False
    for key,value in args.items():
        kwargs[key],scaled=_interpolate(op,key,tool['params'][key],value,fraction)
        gradual=gradual or scaled
    if not gradual and fraction<.5:return   # instantaneous tools: before, then after
    module,name=op.split('.')
    result=getattr(getattr(bpy.ops,module),name)(**kwargs)
    if 'FINISHED' not in result:raise RuntimeError(op+' returned '+str(result))


def _apply_builtin(op,args,fraction):
    """The calls below ARE Blender's real modeling operators, not replicas."""
    if fraction<=0:return
    if not is_legacy_step({'operator':op,'args':args}):
        return _apply_catalog(op,args,fraction)
    if op=='mesh.extrude_region_move':
        distance=float(args['distance'])*fraction
        d=args.get('direction',(0.0,0.0,1.0))       # along the face's normal (recorded lessons)
        result=bpy.ops.mesh.extrude_region_move(
            MESH_OT_extrude_region={},
            TRANSFORM_OT_translate={'value':tuple(float(c)*distance for c in d),
                                    'orient_type':'GLOBAL'})
    elif op=='mesh.bevel':
        offset=float(args['offset'])*fraction
        result=bpy.ops.mesh.bevel(offset=max(.00001,offset),
                                  segments=int(args.get('segments',3)),
                                  affect='EDGES')
    elif op=='mesh.inset':
        result=bpy.ops.mesh.inset(thickness=max(.00001,float(args['thickness'])*fraction),
                                 depth=float(args.get('depth',0.0))*fraction,
                                 use_individual=False)
    elif op=='transform.translate':
        value=tuple(float(n)*fraction for n in args['value'])
        result=bpy.ops.transform.translate(value=value,orient_type='GLOBAL')
    elif op=='mesh.duplicate_move':
        # Shift+D: the copy appears on top of the selection, then slides over.
        value=tuple(float(n)*fraction for n in args['value'])
        result=bpy.ops.mesh.duplicate_move(TRANSFORM_OT_translate={'value':value,'orient_type':'GLOBAL'})
    elif op=='transform.rotate':
        result=bpy.ops.transform.rotate(value=float(args['angle'])*fraction,
                                        orient_axis=str(args.get('orient_axis','Z')),
                                        orient_type='GLOBAL')
    elif op=='transform.resize':
        value=tuple(1+(float(n)-1)*fraction for n in args['value'])
        result=bpy.ops.transform.resize(value=value,orient_type='GLOBAL')
    elif op=='mesh.intersect_boolean':
        # The selected closed cube is the operand, unselected mesh the target.
        if fraction<BOOLEAN_CUTTER_SPLIT:
            # First half: the real cutter cube appears (selected) at its place.
            _prepare_boolean(args,fraction/BOOLEAN_CUTTER_SPLIT)
            result={'FINISHED'}
        else:
            _prepare_boolean(args)
            result=_execute_boolean(args)
    elif op=='mesh.subdivide':
        result=bpy.ops.mesh.subdivide(number_cuts=int(args.get('number_cuts',1)))
    elif op=='mesh.loopcut_slide':
        result=_loop_cut(args,fraction)
    else:
        raise ValueError('Unsupported Blender operator '+op)
    if 'FINISHED' not in result:
        raise RuntimeError('Blender native operator returned '+str(result))


def _loop_cut(args,fraction):
    """Loop Cut and Slide on the selected edge ring with native operators: Subdivide
    cuts the ring (the cut Ctrl+R makes), then Move slides the new loop along the
    ring by `factor` of its half length (Blender's edge-slide factor)."""
    obj=bpy.context.edit_object
    bm=bmesh.from_edit_mesh(obj.data)
    if 'edge_index' in args:return _loop_cut_at(obj,bm,args,fraction)
    ring=[e for e in bm.edges if e.select]
    if not ring:raise ValueError('Loop Cut needs the edge ring to cut')
    axis='XYZ'.index(args['axis'])
    half=max(abs(e.verts[0].co[axis]-e.verts[1].co[axis]) for e in ring)/2
    old=len(bm.verts)
    result=bpy.ops.mesh.subdivide(number_cuts=int(args.get('number_cuts',1)))
    if 'FINISHED' not in result:return result
    bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table()
    for f in bm.faces:f.select_set(False)
    for e in bm.edges:e.select_set(False)
    for v in bm.verts:v.select_set(v.index>=old)       # the new loop, selected as after Ctrl+R
    bm.select_flush(True);bmesh.update_edit_mesh(obj.data)   # its edges too (Edge mode would drop bare points)
    value=[0.,0.,0.];value[axis]=float(args['factor'])*half*fraction
    return bpy.ops.transform.translate(value=tuple(value),orient_type='GLOBAL')


def edge_ring(bm,start):
    """The edges Ctrl+R cuts when pointing at `start`: across each four-sided
    face to the opposite edge, both ways, until a face is not four-sided."""
    ring=[start];seen={start}
    for face in list(start.link_faces)[:2]:
        edge,f=start,face
        while f is not None and len(f.edges)==4:
            loop=next(l for l in f.loops if l.edge==edge)
            edge=loop.link_loop_next.link_loop_next.edge
            if edge in seen:break
            seen.add(edge);ring.append(edge)
            f=next((g for g in edge.link_faces if g!=f),None)
    return ring


def _loop_cut_at(obj,bm,args,fraction):
    """Recorded Ctrl+R: the ring of the edge the author pointed at, cut by native
    Subdivide; one cut then slides by the author's factor with Edge Slide."""
    bm.edges.ensure_lookup_table()
    if args['edge_index']>=len(bm.edges):raise ValueError('Recorded loop cut does not fit this mesh')
    edge=bm.edges[args['edge_index']]
    if 'edge_center' in args:       # Blender's start cube numbers its edges unlike a new cube: find it by place
        mw=obj.matrix_world;want=Vector(args['edge_center'])
        mid=lambda e:mw@((e.verts[0].co+e.verts[1].co)/2)
        if (mid(edge)-want).length>1e-3:edge=min(bm.edges,key=lambda e:(mid(e)-want).length)
    ring=edge_ring(bm,edge)
    for group in (bm.verts,bm.edges,bm.faces):
        for x in group:x.select_set(False)
    for e in ring:e.select_set(True)
    bm.select_mode={'EDGE'};bpy.context.tool_settings.mesh_select_mode=(False,True,False)
    bm.select_flush_mode();bmesh.update_edit_mesh(obj.data)
    old=len(bm.verts)
    result=bpy.ops.mesh.subdivide(number_cuts=int(args.get('number_cuts',1)))
    if 'FINISHED' not in result:return result
    bm=bmesh.from_edit_mesh(obj.data);bm.verts.ensure_lookup_table()
    for f in bm.faces:f.select_set(False)
    for e in bm.edges:e.select_set(False)
    for v in bm.verts:v.select_set(v.index>=old)       # the new loop, selected as after Ctrl+R
    bm.select_flush(True);bmesh.update_edit_mesh(obj.data)   # its edges too (Edge mode would drop bare points)
    factor=float(args['factor'])*fraction
    if abs(factor)<1e-6 or int(args.get('number_cuts',1))!=1:return {'FINISHED'}
    return bpy.ops.transform.edge_slide(value=factor)


def _evaluated_mesh(obj):
    """(mesh, done): a curve as Blender draws it (its bevel tube), or the mesh itself."""
    if obj.type!='CURVE':return obj.data,lambda:None
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev.to_mesh(),ev.to_mesh_clear


def _box_centre(vertices,fallback):
    """The middle of a part's box in scene coordinates: where the teacher's hand
    points for a whole-part action (2026-12-21: the object's location was
    transformed a second time, sending the hand off the part)."""
    if not vertices:return Vector(fallback)
    return Vector([(min(v[i] for v in vertices)+max(v[i] for v in vertices))/2 for i in range(3)])


def _capture(obj, target):
    """target: a point in the object's own coordinates, or None for the
    middle of the part as it now stands in the scene."""
    _exit_edit(obj)
    if obj.type=='CURVE':return _capture_curve(obj,target)
    me=obj.data
    me.calc_loop_triangles()
    # Scene coordinates: in a project lesson parts sit at their assembly
    # places; for a single part at the origin this is the mesh as before.
    m=obj.matrix_world
    world=m!=m.__class__.Identity(4)
    if world and target is not None:target=m@Vector(target)
    vertices=[[round(float(c),5) for c in (m@v.co if world else v.co)] for v in me.vertices]
    if target is None:target=_box_centre(vertices,m.translation)
    frame={
        'vertices':vertices,
        'faces':[list(poly.vertices) for poly in me.polygons],
        'triangles':[list(t.vertices) for t in me.loop_triangles],
        'triangle_faces':[int(t.polygon_index) for t in me.loop_triangles],
        'selected_faces':[p.index for p in me.polygons if p.select],
        'selected_edges':[list(e.vertices) for e in me.edges if e.select],
        'target':[round(float(c),4) for c in target],
    }
    # Edges no face uses (an outline being drawn point by point): the turn
    # check needs them, since a wire has no surface. Only written when present,
    # so lessons of solids are unchanged.
    used={k for poly in me.polygons for k in poly.edge_keys}
    wire=[list(e.vertices) for e in me.edges if tuple(sorted(e.vertices)) not in used]
    if wire:frame['wire_edges']=wire
    if len(frame['vertices'])>60000 or len(frame['faces'])>60000:
        raise ValueError('Native operation produced too many GPU vertices')
    shown=_shown(obj)
    if shown:frame['shown']=shown
    return frame


def _capture_curve(obj,target):
    """A curve part (2026-12-19): its drawn shape (the line, or the tube once
    it has a Bevel depth) in scene coordinates, and its control points."""
    bpy.context.view_layer.update()
    me,done=_evaluated_mesh(obj)
    try:
        me.calc_loop_triangles();m=obj.matrix_world
        vertices=[[round(float(c),5) for c in m@v.co] for v in me.vertices]
        if target is None:target=_box_centre(vertices,m.translation)
        elif m!=m.__class__.Identity(4):target=m@Vector(target)
        frame={'vertices':vertices,
               'faces':[list(poly.vertices) for poly in me.polygons],
               'triangles':[list(t.vertices) for t in me.loop_triangles],
               'triangle_faces':[int(t.polygon_index) for t in me.loop_triangles],
               'selected_faces':[],'selected_edges':[],
               'target':[round(float(c),4) for c in target]}
        used={k for poly in me.polygons for k in poly.edge_keys}
        wire=[list(e.vertices) for e in me.edges if tuple(sorted(e.vertices)) not in used]
        if wire:frame['wire_edges']=wire
    finally:
        done()
    frame['curve_points']=_curve_points(obj)
    return frame


def _curve_points(obj):
    """The curve's control points in scene coordinates, spline by spline."""
    m=obj.matrix_world;out=[]
    for sp in obj.data.splines:
        pts=sp.bezier_points if sp.type=='BEZIER' else sp.points
        out.append([[round(float(c),5) for c in m@Vector(tuple(p.co)[:3])] for p in pts])
    return out


def _select_curve_points(obj,points):
    """Edit Mode on the curve with only these control points selected (a
    click on a Bezier point takes its two handles with it)."""
    _enter_edit(obj);bpy.ops.curve.select_all(action='DESELECT')
    for s,i in points:
        sp=obj.data.splines[s]
        if sp.type=='BEZIER':
            p=sp.bezier_points[i];p.select_control_point=p.select_left_handle=p.select_right_handle=True
        else:sp.points[i].select=True


def _curve_step(objects,step):
    """Curves (2026-12-19): Add a Bezier curve or a Path, move or extrude its
    control points in Edit Mode, give it a round Bevel depth, convert it to a
    mesh; all with Blender's own operators."""
    op=step['operator'];a=step['args']
    if op=='object.curve_add':
        if bpy.context.object is not None and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        add=bpy.ops.curve.primitive_bezier_curve_add if a['kind']=='bezier' else bpy.ops.curve.primitive_nurbs_path_add
        if 'FINISHED' not in add(location=tuple(a['location'])):raise RuntimeError('Could not add the curve')
        obj=bpy.context.active_object;objects[step['object']]=obj
        return obj,_held(obj,step)
    obj=objects[step['object']]
    if obj.type!='CURVE' and op!='object.convert':raise RuntimeError('Not a curve: '+step['object'])
    if op=='curve.point_move':
        frames=[];pts=a['points']
        for i in range(OBJECT_SAMPLES):
            if i==0:
                frames.append(_aim(_capture(obj,None),pts));continue
            _select_curve_points(obj,pts)
            if i==1 and a['extrude']:
                if 'FINISHED' not in bpy.ops.curve.extrude_move(TRANSFORM_OT_translate={'value':(0.,0.,0.)}):
                    raise RuntimeError('Curve extrude failed')
                pts=_extruded(obj,a['points'])
                _select_curve_points(obj,pts)
            share=1./(OBJECT_SAMPLES-1)
            r=bpy.ops.transform.translate(value=tuple(float(v)*share for v in a['value']))
            if 'FINISHED' not in r:raise RuntimeError('Curve move failed')
            frames.append(_aim(_capture(obj,None),pts))
        return obj,_held(obj,step,frames)
    if op=='object.curve_settings':
        _object_only(obj);before=_capture(obj,None)
        obj.data.bevel_depth=float(a['bevel_depth']);obj.data.bevel_resolution=int(a['bevel_resolution'])
        after=_capture(obj,None)
        return obj,_held(obj,step,[before,after,after])
    if op=='object.convert':
        _object_only(obj);before=_capture(obj,None)
        if 'FINISHED' not in bpy.ops.object.convert(target='MESH'):raise RuntimeError('Convert failed')
        obj=bpy.context.active_object;objects[step['object']]=obj
        after=_capture(obj,None)
        return obj,_held(obj,step,[before,after,after])
    raise ValueError('Unsupported curve operation '+op)


def _aim(frame,points):
    """The teacher's hand goes to the point being moved."""
    at=[frame['curve_points'][s][i] for s,i in points]
    frame['target']=[round(sum(p[k] for p in at)/len(at),4) for k in range(3)]
    return frame


def _extruded(obj,points):
    """After Extrude at an end point the new end point is the selected one."""
    out=[]
    for s,i in points:
        sp=obj.data.splines[s];pts=sp.bezier_points if sp.type=='BEZIER' else sp.points
        out.append([s,len(pts)-1 if i>0 else 0])
    return out


def _shown(obj):
    """The part as it looks with its live modifiers (Array copies, Mirror half,
    Bevel), in scene coordinates; only written when it has modifiers, so the
    frame itself stays the mesh being edited."""
    if not any(m.show_viewport for m in getattr(obj,'modifiers',())):return None
    depsgraph=bpy.context.evaluated_depsgraph_get()
    ev=obj.evaluated_get(depsgraph);me=ev.to_mesh()
    try:
        me.calc_loop_triangles();m=obj.matrix_world
        out={'vertices':[[round(float(c),5) for c in m@v.co] for v in me.vertices],
             'faces':[list(poly.vertices) for poly in me.polygons],
             'triangles':[list(t.vertices) for t in me.loop_triangles],
             'triangle_faces':[int(t.polygon_index) for t in me.loop_triangles]}
    finally:
        ev.to_mesh_clear()
    if len(out['vertices'])>60000 or len(out['faces'])>60000:
        raise ValueError('Modifiers produced too many GPU vertices')
    return out


def _modifier_value(objects,key,value):
    if isinstance(value,dict):return objects[value['part']]       # another part: Mirror Object, Array Object Offset, Boolean
    return tuple(value) if isinstance(value,list) else value


def _modifier_step(objects,step):
    """Properties ▸ Modifiers: Add Modifier, type its settings, or Apply it,
    with Blender's own operators; the frames show the part before and after."""
    obj=objects[step['object']];a=step['args'];_object_only(obj)
    before=_capture(obj,None);before['selected_faces']=[];before['selected_edges']=[]
    op=step['operator']
    if op=='object.modifier_add':
        names={m.name for m in obj.modifiers}
        if 'FINISHED' not in bpy.ops.object.modifier_add(type=a['type']):raise RuntimeError('Add Modifier failed')
        mod=next(m for m in obj.modifiers if m.name not in names);mod.name=a['name']
    elif op=='object.modifier_apply':
        if 'FINISHED' not in bpy.ops.object.modifier_apply(modifier=a['name']):raise RuntimeError('Apply modifier failed')
        mod=None
    else:
        mod=obj.modifiers[a['name']]
    for key,value in (a.get('settings') or {}).items():
        setattr(mod,key,_modifier_value(objects,key,value))
    bpy.context.view_layer.update()
    after=_capture(obj,None);after['selected_faces']=[];after['selected_edges']=[]
    return obj,_held(obj,step,[before,after,after])


def _make_base(base=None):
    base=base or {'kind':'phone_stand'}
    if base['kind']=='empty':return None     # a recorded lesson adds every part itself
    if base['kind'] in ('cube','plane'):
        if base['kind']=='cube':bpy.ops.mesh.primitive_cube_add(size=2)
        else:bpy.ops.mesh.primitive_plane_add(size=2)
        return bpy.context.active_object
    if base['kind']=='mesh':vertices,faces=base['vertices'],base['faces']
    else:vertices,faces=practice_mesh()
    mesh=bpy.data.meshes.new('exCADmple native author source')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new('Native operator source',mesh)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    return obj


def _draw_outline(obj,step):
    """An outline from corner to corner, with Blender's own tools: Merge, Move, Extrude for each side, Fill. A frame after each
    of them: the player shows the line growing between two of them (outline_drawing.frame)."""
    a=step['args'];points=[Vector(p) for p in a['points']];_exit_edit(obj)
    frames=[];keep=lambda at:frames.append(_capture(obj,obj.matrix_world.inverted()@at))
    def run(select,at,call):
        _select(obj,select)
        if 'FINISHED' not in call():raise RuntimeError('Drawing an outline failed')
        keep(at)
    _select(obj,step['select']);keep(points[0])
    if a['start']:
        run('all_verts',points[0],lambda:bpy.ops.mesh.merge(type='CENTER'))
        here=obj.matrix_world@obj.data.vertices[0].co
        run('keep',points[0],lambda:bpy.ops.transform.translate(value=tuple(points[0]-here),orient_type='GLOBAL'))
    for p,q in zip(points,points[1:]):
        run('keep',q,lambda:bpy.ops.mesh.extrude_region_move(MESH_OT_extrude_region={},TRANSFORM_OT_translate={'value':tuple(q-p),'orient_type':'GLOBAL'}))
    if a['close']:run('all_verts',points[-1],bpy.ops.mesh.edge_face_add)
    out={key:value for key,value in step.items() if key!='frames'}
    out['frames']=frames;out['provenance']='native-bpy.ops'
    return out


def _native_step(obj, step, frames_count=None):
    """Compile all frames by applying the specified builtin to the same
    pre-operation mesh, then apply it once at full strength to advance the
    author's source state. Each sample is a real bpy.ops execution.
    """
    _exit_edit(obj)
    previous=obj.data.copy()
    if frames_count is None:frames_count=sample_count(len(previous.vertices))
    result=[]
    for sample in range(frames_count):
        _exit_edit(obj)
        old=obj.data
        obj.data=previous.copy()
        if old.users==0:bpy.data.meshes.remove(old)
        target=_select(obj,step['select'])
        _apply_builtin(step['operator'],step['args'],sample/(frames_count-1))
        result.append(_capture(obj,target))
    _exit_edit(obj)
    old=obj.data
    obj.data=previous.copy()
    if old.users==0:bpy.data.meshes.remove(old)
    _select(obj,step['select'])
    _apply_builtin(step['operator'],step['args'],1.0)
    _exit_edit(obj)
    if previous.users==0:bpy.data.meshes.remove(previous)
    out={key:value for key,value in step.items() if key!='frames'}
    out['frames']=result
    out['provenance']='native-bpy.ops'
    return out


OBJECT_SAMPLES=6


def _object_only(obj):
    if bpy.context.object is not None and bpy.context.object.mode!='OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in tuple(bpy.context.selected_objects):o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj


def _placements(objects,parts,given=()):
    """Every part placed so far: its vertex count and box in the scene.
    Given parts are marked: the learner never builds them."""
    out=[]
    for ident,obj in objects.items():
        me,done=_evaluated_mesh(obj);m=obj.matrix_world;pts=[m@v.co for v in me.vertices];count=len(pts);done()
        pts=pts or [m.translation]     # a Boolean can leave nothing: the count says so
        out.append({'id':ident,'part':parts.get(ident,''),'count':count,**({'given':True} if ident in given else {}),
                    'lo':[round(min(p[i] for p in pts),5) for i in range(3)],
                    'hi':[round(max(p[i] for p in pts),5) for i in range(3)]})
    return out


CURVE_OPS=('object.curve_add','curve.point_move','object.curve_settings','object.convert')


def _object_step(objects,step):
    """A whole-part operation in Object Mode with Blender's own operators:
    Add (Shift+A) at the part's place, a typed rotation, or Duplicate Linked
    (Alt+D) moved to its place. Frames show the part moving into place."""
    op=step['operator'];a=step['args']
    if op=='object.part_given':
        # Given detail (2026-12-17): the part as the CAD file has it, shown by
        # the teacher only; frames hold it still at its place.
        mesh=bpy.data.meshes.new('exCADmple given part')
        mesh.from_pydata([tuple(v) for v in a['vertices']],[],[list(f) for f in a['faces']])
        mesh.update()
        obj=bpy.data.objects.new('Given part',mesh)
        bpy.context.collection.objects.link(obj)
        obj.location=Vector(a['location']);bpy.context.view_layer.update()
        objects[step['object']]=obj
        frame=_capture(obj,None)
        frame['selected_faces']=[];frame['selected_edges']=[]
        out={key:value for key,value in step.items() if key not in ('frames','args')}
        out['args']={'location':a['location']}       # the mesh is the frame
        out['frames']=[frame,frame,frame]           # held still (3 = the fewest a step has)
        out['provenance']='given-cad-mesh'
        return obj,out
    if op=='object.part_add':
        if bpy.context.object is not None and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        add=bpy.ops.mesh.primitive_plane_add if a['kind']=='plane' else bpy.ops.mesh.primitive_cube_add
        if 'FINISHED' not in add(size=float(a['size']),location=tuple(a['location'])):raise RuntimeError('Could not add the part')
        obj=bpy.context.active_object;objects[step['object']]=obj
        start=(obj.matrix_world.to_translation(),obj.matrix_world.to_quaternion())
    elif op in ('object.primitive_add','object.primitive_draw'):
        # Recorded lessons: Add ▸ Mesh ▸ <kind> (Shift+A) with the author's panel settings, or drawn on a face at its full size.
        if bpy.context.object is not None and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        add=getattr(bpy.ops.mesh,'primitive_'+a['kind']+'_add')
        params=a['params']
        if op=='object.primitive_draw' and a['kind']=='cube':params={'size':1.,'scale':tuple(params[k] for k in 'xyz')}
        if 'FINISHED' not in add(**params,location=tuple(a['location']),rotation=tuple(a['rotation'])):
            raise RuntimeError('Could not add the shape')
        obj=bpy.context.active_object;objects[step['object']]=obj
        return obj,_held(obj,step)
    elif op.startswith('object.modifier_'):
        return _modifier_step(objects,step)
    elif op in CURVE_OPS:
        return _curve_step(objects,step)
    elif op=='object.duplicate':
        return _duplicate(objects,step)
    elif op=='object.join':
        return _join(objects,step)
    elif op=='object.apply_all':
        return _apply_all(objects,step)
    elif op in ('object.transform','object.transform_apply'):
        return _object_transform(objects[step['object']],step)
    elif op=='object.place':
        obj=objects[step['object']];_object_only(obj)
        start=(obj.location.copy(),obj.rotation_euler.to_quaternion())
    elif op=='object.duplicate_linked':
        src=objects[a['source']];_object_only(src)
        r=bpy.ops.object.duplicate_move_linked(OBJECT_OT_duplicate={'linked':True},TRANSFORM_OT_translate={'value':(0.,0.,0.)})
        if 'FINISHED' not in r:raise RuntimeError('Duplicate Linked failed')
        obj=bpy.context.active_object;objects[step['object']]=obj
        start=(src.location.copy(),src.rotation_euler.to_quaternion())
        source_rotation=[round(float(x),5) for x in src.rotation_euler]
    else:
        raise ValueError('Unsupported Object Mode operation '+op)
    goal=(Vector(a['location']),Euler(a.get('rotation',(0.,0.,0.)),'XYZ').to_quaternion())
    frames=[]
    for i in range(OBJECT_SAMPLES):
        f=i/(OBJECT_SAMPLES-1)
        obj.location=start[0].lerp(goal[0],f)
        obj.rotation_euler=start[1].slerp(goal[1],f).to_euler('XYZ')
        bpy.context.view_layer.update()
        frame=_capture(obj,None)
        frame['selected_faces']=[];frame['selected_edges']=[]
        frames.append(frame)
    obj.location=goal[0];obj.rotation_euler=Euler(a.get('rotation',(0.,0.,0.)),'XYZ')
    bpy.context.view_layer.update()
    out={key:value for key,value in step.items() if key!='frames'}
    out['frames']=frames
    out['provenance']='native-bpy.ops'
    if op=='object.duplicate_linked':out['source_rotation']=source_rotation    # what Alt+D copies along
    return obj,out


def _duplicate(objects,step):
    """Shift+D (or Alt+D, linked) on a whole part with Blender's operator, moved
    by the typed value; frames show the copy sliding out of the source."""
    a=step['args'];src=objects[a['source']];_object_only(src)
    if a.get('with'):return _duplicate_set(objects,step)
    if a['linked']:r=bpy.ops.object.duplicate_move_linked(TRANSFORM_OT_translate={'value':(0.,0.,0.)})
    else:r=bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={'value':(0.,0.,0.)})
    if 'FINISHED' not in r:raise RuntimeError('Duplicate failed')
    obj=bpy.context.active_object;objects[step['object']]=obj
    value=Vector(a['value'])
    if a['orient']=='LOCAL':value=src.matrix_world.to_3x3().normalized()@value
    start=obj.location.copy();frames=[]
    for i in range(OBJECT_SAMPLES):
        obj.location=start+value*(i/(OBJECT_SAMPLES-1));bpy.context.view_layer.update()
        frame=_capture(obj,None);frame['selected_faces']=[];frame['selected_edges']=[]
        frames.append(frame)
    return obj,_held(obj,step,frames)


def _duplicate_set(objects,step):
    """Shift+D on several parts at once; the picture shows them all, moving together."""
    a=step['args'];pairs=[(a['source'],step['object']),*((w['source'],w['object']) for w in a['with'])]
    for name,_ in pairs:objects[name].select_set(True);objects[name]['excam_source']=name      # a copy keeps it: which one it was made from
    if 'FINISHED' not in bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={'value':(0.,0.,0.)}):raise RuntimeError('Duplicate failed')
    new={o['excam_source']:o for o in bpy.context.selected_objects}
    for name,copy in pairs:
        objects[copy]=new[name]
        for o in (objects[name],new[name]):del o['excam_source']
    copies=[objects[copy] for _,copy in pairs];starts=[o.location.copy() for o in copies];value=Vector(a['value']);frames=[]
    for i in range(OBJECT_SAMPLES):
        for o,at in zip(copies,starts):o.location=at+value*(i/(OBJECT_SAMPLES-1))
        bpy.context.view_layer.update();frames.append(_all_of(copies))
    return copies[0],_held(copies[0],step,frames)


def _all_of(parts):
    """Several parts as one picture, the first one leading."""
    frame=_capture(parts[0],None);frame['selected_faces']=[];frame['selected_edges']=[]
    for part in parts[1:]:
        more=_capture(part,None);v,f=len(frame['vertices']),len(frame['faces'])
        frame['vertices']+=more['vertices'];frame['triangle_faces']+=[i+f for i in more['triangle_faces']]
        for key in ('faces','triangles'):frame[key]+=[[i+v for i in side] for side in more[key]]
    return frame


def _join(objects,step):
    """Ctrl+J: the listed parts become part of this one (Blender's Join)."""
    obj=objects[step['object']];_object_only(obj)
    for ident in step['args']['parts']:objects[ident].select_set(True)
    before=_capture(obj,None);before['selected_faces']=[];before['selected_edges']=[]
    if 'FINISHED' not in bpy.ops.object.join():raise RuntimeError('Join failed')
    for ident in step['args']['parts']:objects.pop(ident)
    after=_capture(obj,None);after['selected_faces']=[];after['selected_edges']=[]
    return obj,_held(obj,step,[before,after,after])


def _apply_all(objects,step):
    """Object ▸ Convert ▸ Mesh: this part and the listed ones keep what their modifiers made.
    The picture shows them all, so that the learner sees which to select."""
    obj=objects[step['object']];pieces=[objects[ident] for ident in step['args']['parts']];_object_only(obj)
    for piece in pieces:piece.select_set(True)
    if 'FINISHED' not in bpy.ops.object.convert(target='MESH'):raise RuntimeError('Convert failed')
    frame=_all_of([obj,*pieces])
    return obj,_held(obj,step,[frame,frame,frame])


def _held(obj,step,frames=None):
    """An Object Mode step's output with its frames (the part as it is now, held)."""
    if frames is None:
        frame=_capture(obj,None);frame['selected_faces']=[];frame['selected_edges']=[]
        frames=[frame]*3
    out={key:value for key,value in step.items() if key!='frames'}
    out['frames']=frames
    out['provenance']='native-bpy.ops'
    return out


def _object_transform(obj,step):
    """Move (G), Rotate (R) or Scale (S) the whole part by a typed value, or
    Apply its scale (Ctrl+A), with Blender's own operators; frames show the
    part moving, turning or growing."""
    a=step['args'];_object_only(obj)
    if step['operator']=='object.transform_apply':
        r=bpy.ops.object.transform_apply(location=a['location'],rotation=a['rotation'],scale=a['scale'])
        if 'FINISHED' not in r:raise RuntimeError('Apply failed')
        return obj,_held(obj,step)
    if 'moves' not in a and (moves:=_one_way_at_a_time(a)):step=dict(step,args=dict(a,moves=moves));a=step['args']
    if a.get('moves'):return _object_moves(obj,step)
    kind=a['transform'];start=obj.matrix_world.copy();frames=[];orient=a.get('orient','GLOBAL')
    for i in range(OBJECT_SAMPLES):
        f=i/(OBJECT_SAMPLES-1)
        obj.matrix_world=start
        bpy.context.view_layer.update()
        if f>0:
            if kind=='translate':r=bpy.ops.transform.translate(value=tuple(float(v)*f for v in a['value']),orient_type=orient)
            elif kind=='rotate':r=bpy.ops.transform.rotate(value=float(a['value'])*f,orient_axis=a['orient_axis'],orient_type=orient)
            else:r=bpy.ops.transform.resize(value=tuple(1+(float(v)-1)*f for v in a['value']),orient_type=orient)
            if 'FINISHED' not in r:raise RuntimeError('Object '+kind+' failed')
        frame=_capture(obj,None);frame['selected_faces']=[];frame['selected_edges']=[]
        frames.append(frame)
    return obj,_held(obj,step,frames)


def _one_way_at_a_time(a):
    """A move or a scale in several directions at once as one pull after another, up first: no single arrow or handle does it."""
    if a['transform'] not in ('translate','resize') or a.get('orient'):return None
    rest=0. if a['transform']=='translate' else 1.;v=[float(x) for x in a['value']]
    ways=[k for k in (2,0,1) if abs(v[k]-rest)>1e-6]
    if len(ways)<2 or a['transform']=='resize' and len({round(x,6) for x in v})==1:return None
    return [{'transform':a['transform'],'value':[v[i] if i==k else rest for i in range(3)],'orient_axis':a['orient_axis']} for k in ways]


def _object_moves(obj,step):
    """Several moves of one kind in a row, as one step (S X, S Y, S Z; user
    decision 2026-12-23): each runs with Blender's own operator in turn, its
    frames follow the last one's, and "stages" keeps where the part is after
    each, so the player ticks the learner's moves one by one."""
    frames,stages=[],[]
    for m in step['args']['moves']:
        one=dict(step,args={**step['args'],**m,'moves':None})
        _,held=_object_transform(obj,one)
        frames+=held.get('frames') or []
        me,done=_evaluated_mesh(obj);w=obj.matrix_world;pts=[w@v.co for v in me.vertices];done()
        stages.append({'id':step['object'],'part':step.get('part',''),'count':len(pts),
                       'lo':[round(min(p[i] for p in pts),5) for i in range(3)],
                       'hi':[round(max(p[i] for p in pts),5) for i in range(3)]})
    out=_held(obj,step,frames);out['stages']=stages
    return obj,out


IMAGE_MAX=640


def _prepare_illustrations(spec,spec_path):
    """Decode teaching illustrations HERE, in the isolated process, into raw
    RGBA (<image>.rgba.z) so the player never adds images to the learner's
    Blender data. Missing or unreadable images are dropped from the lesson."""
    import struct,zlib
    import numpy as np
    folder=Path(spec_path).resolve().parent
    for d in spec.get('decisions',[]):
        for beat in d.get('script',[]) or []:
            rel=beat.get('image')
            if not rel:continue
            source=(folder/rel).resolve()
            try:
                if folder not in source.parents:raise ValueError('outside tutorial folder')
                image=bpy.data.images.load(str(source))
                w,h=image.size
                if w<1 or h<1:raise ValueError('empty image')
                f=min(1.,IMAGE_MAX/max(w,h))
                if f<1.:image.scale(max(1,int(w*f)),max(1,int(h*f)));w,h=image.size
                pixels=np.empty(w*h*4,dtype=np.float32)
                image.pixels.foreach_get(pixels)
                raw=(np.clip(pixels,0,1)*255+.5).astype(np.uint8).tobytes()
                out=source.with_name(source.name+'.rgba.z')
                out.write_bytes(b'EXIMG1'+struct.pack('<II',w,h)+zlib.compress(raw,6))
                bpy.data.images.remove(image)
                print(f'[exCADmple] Prepared illustration {rel} ({w}x{h})',flush=True)
            except Exception as exc:
                print(f'[exCADmple] Dropped illustration {rel}: {exc}',flush=True)
                for key in ('image','image_source','image_caption','image_credit'):beat.pop(key,None)


def compile_lesson(spec_path,output_path):
    spec=read_spec(spec_path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obj=_make_base(spec.get('base'))
    compiled=[]
    objects={};parts={};given=set()   # a project lesson: every placed part, by instance id
    for i,step in enumerate(spec['steps']):
        print(f'[exCADmple] Executing native {i+1}/{len(spec["steps"])}: {step["operator"]}',flush=True)
        if step['operator']=='object.part_given':
            # Shown, not built: the next built part still starts from the base.
            _,out=_object_step(objects,step);given.add(step['object'])
            parts[step['object']]=step.get('part','')
            out['placements']=_placements(objects,parts,given)
            compiled.append(out)
            continue
        if step.get('object'):
            objects.setdefault(step['object'],obj);parts[step['object']]=step.get('part','')
        if step.get('mode') in ('OBJECT','EDIT_CURVE'):
            obj,out=_object_step(objects,step)
            parts[step['object']]=step.get('part','')
            parts.update({w['object']:w.get('part','') for w in step['args'].get('with') or ()})
            out['placements']=_placements(objects,parts,given)     # what the scene holds after it (the turn check)
            compiled.append(out)
            continue
        if step.get('object'):obj=objects[step['object']]
        compiled.append((_draw_outline if step['operator']=='mesh.draw_outline' else _native_step)(obj,step))
    result={
        'format':COMPILED_FORMAT,
        'title':spec.get('title','Native Blender Modeling Tutorial'),
        'unit':spec.get('unit','Blender units'),
        'blender_version':bpy.app.version_string,
        'source':str(Path(spec_path).resolve()),
        'description':spec.get('description',''),
        'base':spec.get('base',{'kind':'phone_stand'}),
        'method':'Actual Blender builtin bpy.ops executed in an isolated background process',
        'steps':compiled,
    }
    if 'decisions' in spec:
        _prepare_illustrations(spec,spec_path)
        result['decisions']=spec['decisions']
    if 'overview' in spec:result['overview']=spec['overview']
    if isinstance(spec.get('emphasis'),dict):result['emphasis']=spec['emphasis']      # the author's clips (runtime/clips.py)
    groups=spec.get('assemblies')
    if isinstance(groups,list) and all(isinstance(g,dict) and isinstance(g.get('parts'),list) for g in groups):
        # A recorded model taught group by group (2026-12-19): the cards name each group's parts.
        result['assemblies']=[{'title':str(g.get('title',''))[:40],'parts':[str(p) for p in g['parts']]} for g in groups]
    if isinstance(spec.get('modules'),list):result['modules']=[m for m in spec['modules'] if isinstance(m,dict) and m.get('step_ids') and m.get('parts')]      # the rows of the card
    if any(st.get('mode')=='OBJECT' for st in spec['steps']):
        result['project']={'objects':len(objects)}      # parts placed in one scene
    if spec.get('modular')=='recorded':result['modular']='recorded'      # a recording in Blender: its end is the very model (runtime/comparing.py)
    scale=spec.get('source_scale')
    if isinstance(scale,dict) and isinstance(scale.get('mm_per_unit'),(int,float)) and scale['mm_per_unit']>0:
        # Real millimetres for the learner's turn feedback.
        result['source_scale']={'mm_per_unit':float(scale['mm_per_unit'])}
    destination=Path(output_path).resolve()
    destination.parent.mkdir(parents=True,exist_ok=True)
    part=destination.with_name(destination.name+'.pending')
    part.write_text(json.dumps(result,separators=(',',':')),encoding='utf8')
    os.replace(part,destination)
    print(f'[exCADmple] Wrote {destination}: {len(compiled)} native operations',flush=True)
    return result
