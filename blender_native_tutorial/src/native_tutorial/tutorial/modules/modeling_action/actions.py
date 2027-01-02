"""Operation sub-actions (user request 2026-12-08). Pure: no bpy.

Learners are Blender novices. Beyond Tab, the tool, the select mode and the
selection, the operation itself is split into the single UI actions a person
does, so the teacher shows one, explains it, and then the learner does it:

  Add Cylinder   ->  Shift+A ▸ Mesh ▸ Cylinder  |  Radius, Depth  |  Rotation  |  Location
  Boolean        ->  Face ▸ Intersect (Boolean)  |  Operation in the Adjust panel
  Scale (dragged) ->  drag one colored axis handle at a time
  Move (dragged)  ->  drag one colored axis arrow at a time
  Duplicate      ->  Shift+D, right-click (copy stays in place)  |  G X ...
  Spin           ->  Mesh ▸ Extrude ▸ Spin  |  Center, Axis  |  Angle, Steps  |  Use Duplicates

Exact values remain in the authored reference and read-only checks;
participant prompts favor matching the visible teacher geometry.
Each sub-action carries a check spec the player evaluates read-only on the
learner's mesh (see __init__._sub_done).
"""
import re

ADD_KINDS={'mesh.primitive_cube_add':'Cube','mesh.primitive_cylinder_add':'Cylinder',
           'mesh.primitive_cone_add':'Cone','mesh.primitive_uv_sphere_add':'UV Sphere'}
PANEL_ACTIONS=('size','turn','place','operation','spin_where','spin_turn','spin_copies')     # done in the Adjust Last Operation panel
REDO_ANCHOR='redo'
TOL_REL=.02          # sizes and factors: 2 % (typed numbers, 4 significant digits)
TOL_SPAN=.005        # positions: 0.5 % of the model's size (a cutter 2 mm off can miss the wall)
# Dragged by hand, roughly (script review 2026-12-10): sizes within 15 %,
# positions within 4 % of the model's size.
TOL_DRAG=.15
TOL_DRAG_SPAN=.04
TOL_SEEN=.03         # a smaller change than this share of the part cannot be judged by eye
ROUND=12              # from this many sides on a circle looks round (runtime/new_shape.py)
TOL_SIZE=.25          # a whole part's size, by eye
HANDLE_REACH=3.       # growing more than this takes several pulls of the Scale tool's handle
TOL_THIN=.02          # the width of a long thin part: nobody sees less than this share of its length,
TOL_THINNEST=.4       # but never more than this share of the width itself
TOL_PLACE=.03         # a whole part's place, by eye: 3 % of the model so far,
TOL_SMALL=.5          # but never more than half of the part itself (a screw on an engine)
COLOUR={'X':'red','Y':'green','Z':'blue'}
EXTENT={'X':'wide','Y':'deep','Z':'tall'}


def _num(v):
    """A number as the learner types it (Blender units)."""
    v=float(v)
    if abs(v)<5e-5:return '0'
    return format(v,'.4g')


def _mm(v,mm):
    return (format(abs(float(v))*mm,'.3g')+' mm') if mm else ''


def _sel_box(frame):
    """(lo, hi) of the frame's selected part, from selected faces or edges."""
    vs=frame['vertices'];ids=set()
    for f in frame.get('selected_faces') or []:ids.update(frame['faces'][f])
    if not ids:
        for e in frame.get('selected_edges') or []:ids.update(e)
    if not ids:return None
    pts=[vs[i] for i in ids]
    return [min(p[k] for p in pts) for k in range(3)],[max(p[k] for p in pts) for k in range(3)]


def _dims(box):return [h-l for l,h in zip(*box)]
def _centre(box):return [(h+l)/2 for l,h in zip(*box)]


def _default_dims(op,a):
    """Unrotated size of a new primitive."""
    if op=='mesh.primitive_cube_add':s=float(a.get('size',2));return [s,s,s]
    if op=='mesh.primitive_cylinder_add':r=float(a.get('radius',1));return [2*r,2*r,float(a.get('depth',2))]
    if op=='mesh.primitive_cone_add':
        r=max(float(a.get('radius1',1)),float(a.get('radius2',0)));return [2*r,2*r,float(a.get('depth',2))]
    if op=='mesh.primitive_uv_sphere_add':r=float(a.get('radius',1));return [2*r]*3
    return None


def _size_fields(op,a,mm):
    """(typed fields, printed size) for the size sub-action."""
    if op=='mesh.primitive_cube_add':
        return [('Size',_len(a.get('size',2),mm))],''
    if op=='mesh.primitive_cylinder_add':
        f=[('Vertices',str(int(a.get('vertices',32))))] if int(a.get('vertices',32))!=32 else []
        return f+[('Radius',_len(a.get('radius',1),mm)),('Depth',_len(a.get('depth',2),mm))],''
    if op=='mesh.primitive_cone_add':
        return [('Radius 1',_len(a.get('radius1',1),mm)),('Radius 2',_len(a.get('radius2',0),mm)),('Depth',_len(a.get('depth',2),mm))],''
    if op=='mesh.primitive_uv_sphere_add':
        return [('Radius',_len(a.get('radius',1),mm))],''
    return [],''


def _fields_text(fields,mm=None):
    return '  ·  '.join(n+' '+v for n,v in fields)


def _len(v,mm):
    """A typed length. With the lesson's scale the scene shows mm (scene_units,
    user decision 2026-12-17), so the learner types mm; else Blender units."""
    return _num(float(v)*mm)+' mm' if mm else _num(v)


def _lenvec(v,mm):
    return (', '.join(_num(float(x)*mm) for x in v)+' mm') if mm else _vec(v)


def _rotation_fields(base,dims):
    """The one quarter turn that lays Blender's upright cylinder/cone along the
    teacher's axis (sizes from the bounding box), or []."""
    long=min(range(3),key=lambda i:abs(dims[i]-base[2]))     # the axis the depth now lies along
    return {0:[('Rotation Y','90°')],1:[('Rotation X','90°')]}.get(long,[])


PRIMITIVE_NAMES={'uv_sphere':'UV Sphere','ico_sphere':'Ico Sphere'}
# Blender's own numbers for a new shape, in the order of its panel; a recording has only the changed ones.
PRIMITIVE_SHAPES={'cube':{'size':2.},'cylinder':{'vertices':32,'radius':1.,'depth':2.},'cone':{'vertices':32,'radius1':1.,'radius2':0.,'depth':2.}}
PRIMITIVE_LENGTHS=('size','radius','depth','radius1','radius2','major_radius','minor_radius')
PRIMITIVE_LABELS={'radius1':'Radius 1','radius2':'Radius 2','ring_count':'Rings','major_radius':'Major Radius',
                  'minor_radius':'Minor Radius','major_segments':'Major Segments','minor_segments':'Minor Segments',
                  'x_subdivisions':'X Subdivisions','y_subdivisions':'Y Subdivisions','fill_type':'Fill Type',
                  'end_fill_type':'Cap Fill Type'}
FILL_NAMES={'NOTHING':'Nothing','NGON':'N-Gon','TRIFAN':'Triangle Fan'}


def _primitive_fields(a,mm):
    """The Adjust Last Operation fields the author changed, as Blender labels
    them, then where the shape goes (Location, Rotation) when not at the origin."""
    out=[]
    for k,v in (a.get('params') or {}).items():
        label=PRIMITIVE_LABELS.get(k,k.replace('_',' ').title())
        if k in PRIMITIVE_LENGTHS:out.append((label,_len(v,mm)))
        elif isinstance(v,str):out.append((label,FILL_NAMES.get(v,v)))
        else:out.append((label,_num(v)))
    if any(abs(float(x))>1e-6 for x in a.get('location') or ()):out.append(('Location',_lenvec(a['location'],mm)))
    if any(abs(float(x))>1e-6 for x in a.get('rotation') or ()):out.append(('Rotation',_deg(a['rotation'])))
    return out


def _typed_transform(a,mm):
    """What the learner types after G/R/S: one axis and its value when only one
    changes (as Blender's header shows it), else every axis."""
    import math
    v=a['value']
    if a['transform']=='rotate':return a['orient_axis']+' '+format(math.degrees(float(v)),'.4g')
    rest=0. if a['transform']=='translate' else 1.
    moved=[i for i in range(3) if abs(float(v[i])-rest)>1e-6]
    fmt=(lambda x:_len(x,mm)) if a['transform']=='translate' else _num
    if len(moved)==1:return 'XYZ'[moved[0]]+' '+fmt(v[moved[0]])
    if a['transform']=='resize' and len(set(round(float(x),6) for x in v))==1:return fmt(v[0])
    return ', '.join(fmt(x) for x in v)


def _vec(v):return ', '.join(_num(x) for x in v)


def _deg(v):
    import math
    return ', '.join(format(math.degrees(float(x)),'.4g')+'°' for x in v)


def size_tol(size,span):
    """How much a size made by eye may be off, for a part `span` long."""
    return max(TOL_SIZE*size,min(TOL_THIN*span,TOL_THINNEST*size))


def box_fits(lo,hi,want,start=None,model=0.,axis=None):
    """A part sized and placed by hand, by eye (user request 2026-12-24: close is right).
    Its size is within a quarter each way, and each side of its box is near where it goes: within
    15 % of the part's size that way, or 3 % of the model (at most half of a small part). `start` is the part's box
    before the step: a side that visibly has to move counts only past half way.
    `axis`: judge this direction only, whatever is still to do in the others."""
    sizes=[h-l for l,h in zip(want['lo'],want['hi'])];span=max(sizes) or 1.
    ways=range(3) if axis is None else (axis,)
    if any(abs((hi[i]-lo[i])-sizes[i])>size_tol(sizes[i],span)+1e-4*span for i in ways):return False
    for side,now in (('lo',lo),('hi',hi)):
        for i in ways:
            size=sizes[i];target=want[side][i];tol=max(TOL_DRAG*size,min(TOL_PLACE*model,TOL_SMALL*span))
            before=start[side][i] if start and abs(start[side][i]-target)>TOL_SEEN*span else None
            if not _near(now[i],target,tol,before):return False
    return True


def box_of(vertices):
    return {'lo':[min(v[i] for v in vertices) for i in range(3)],'hi':[max(v[i] for v in vertices) for i in range(3)]}


def start_box(step):
    """The part before a step that moves, turns or sizes it, or None."""
    frames=step.get('frames')
    return box_of(frames[0]['vertices']) if step.get('operator')=='object.transform' and frames else None


HAND={'translate':('Move tool','drag the {} arrow'),'rotate':('Rotate tool','turn the {} ring, holding Ctrl'),'resize':('Scale tool','drag the {} handle')}


MOVING=('object.transform','object.duplicate')       # a whole part is moved; a copy is pulled to its place by hand too


def hand_axis(a):
    """'X', 'Y' or 'Z' when the change follows one handle, else ''."""
    axis=a['orient_axis'] if a['transform']=='rotate' else _typed_transform(a,None)[:1]
    return axis if axis in COLOUR else ''


def _by_hand(a):
    """The same change with the mouse ('Scale tool  ▸  drag the red handle'), or '' when no single handle does it."""
    axis=a['orient_axis'] if a['transform']=='rotate' else _typed_transform(a,None)[:1]
    if axis not in COLOUR or a.get('orient')=='LOCAL':return ''
    if _grows_a_lot(a):return f'Point next to the part  ▸  press S, {axis}  ▸  pull away, click'
    tool,move=HAND[a['transform']]
    return tool+'  ▸  '+move.format(COLOUR[axis])


def _grows_a_lot(a):
    """Too much for the Scale tool's handle: one pull across the screen only makes a part about 1.8 times
    larger, while S from next to the part reaches 26 times (measured in Blender 5.3 with mouse events)."""
    return a['transform']=='resize' and max(abs(float(x)) for x in a['value'])>=HANDLE_REACH


def hand_lines(step,sub):
    """(teacher, learner) spoken lines for a step written as a task: how the hand does it, no numbers; keys only (S, axis) where the handle does not reach
    (user request 2026-12-24). None when the action has no such way."""
    a=step.get('args') or {}
    if sub['key']=='mod_set' and any(isinstance(v,dict) for v in a['settings'].values()):
        # Another part is picked from Blender's list. The list has the learner's own names, so the part is said in words.
        rows=list(zip(a['settings'].values(),sub['fields']))
        first=[f'{n} to {v}' for want,(n,v) in rows if not isinstance(want,dict)]
        pick=[f"click the {n} box and pick the {re.sub(r'(?<=[a-z0-9])(?=[A-Z])',' ',v).lower()} from the list" for want,(n,v) in rows if isinstance(want,dict)]
        how=(f"set {', '.join(first)}, then " if first else '')+' and '.join(pick)
        return f"In the modifier panel I {how}.",f"In the modifier panel, {how}"
    if sub['key'].startswith('obj_') and step.get('operator') in MOVING:
        if not sub.get('hand'):return step['do'],step['do']
        if sub.get('pull'):      # read from the action, not the step: one step can hold several pulls
            axis=sub['pull']
            return (f'It has to grow a lot. I point right next to it, press S and then {axis}, pull the mouse away until it matches the coloured shape, and click.',
                    f'Point right next to it, press S and then {axis}, pull the mouse away until it matches the coloured shape, and click')
        tool,move=(x.strip() for x in sub['hand'].split('▸'))
        if a.get('transform')=='rotate':
            ring=move.replace(', holding Ctrl','')
            return (f'I take the {tool} from the toolbar and {ring} the way the curved arrow shows. With Ctrl held down it turns in small even steps, so it stops exactly right.',
                    f'Take the {tool} from the toolbar on the left, hold Ctrl and {ring} the way the curved arrow shows, until it matches the coloured shape')
        return (f'I take the {tool} from the toolbar and {move} until it matches the coloured shape.',
                f'Take the {tool} from the toolbar on the left and {move} until it matches the coloured shape')
    if sub['key']=='apply':
        what=' and '.join(n for n,k in (('Location','location'),('Rotation','rotation'),('Scale','scale')) if a.get(k))
        return (f'In the Object menu I choose Apply, then {what}. The part looks the same; Blender just takes this as its normal {what.lower()}.',
                f'Open the Object menu at the top, then Apply, and choose {what}')
    return None


def object_actions(step,mm=None):
    """Whole-part actions in Object Mode (project lessons, 2026-12-16): add the
    next part where it goes, turn it into place, or copy a part with Alt+D and
    type where the copy goes. Checked read-only on the learner's objects."""
    op=step.get('operator');a=step.get('args') or {}
    places={p['id']:p for p in step.get('placements') or []}
    mine=places.get(step.get('object'))
    if mine is None:return []
    at={'type':'obj_at','place':mine};start=start_box(step)
    if start:
        at.update(start=start,shape=[step['frames'][0]['vertices'],step['frames'][-1]['vertices']])
        if (a.get('transform')=='rotate'):at['turned']=True      # its box alone does not say which way it was turned
    if op=='object.part_add':
        kind=a['kind'].title()
        fields=[('Size',_len(a['size'],mm)),('Location',_lenvec(a['location'],mm))]
        return [{'key':'add','keycap':'Shift+A','label':'Add  ▸  Mesh  ▸  '+kind,'anchor':'add',
                 'say':f'The next part starts as a {kind.lower()}. In Object Mode I open the Add menu, go to Mesh and pick {kind}.',
                 'again':f'Add menu, Mesh, {kind}.','you':f'Open the Add menu, then Mesh, then {kind}',
                 'check':{'type':'obj_added','count':4 if a['kind']=='plane' else 8,
                          'objects':sum(1 for p in places.values() if not p.get('given'))}},
                {'key':'part_place','keycap':'F9','fields':fields,'label':'Adjust panel  ▸  '+_fields_text(fields,mm),'anchor':REDO_ANCHOR,
                 'say':('In the panel at the bottom left I set its size and where it goes, so the part is built in its place in the engine: '
                        +_fields_text(fields,mm).replace('  ·  ',', ')+'.'),
                 'again':'In the panel: '+_fields_text(fields,mm).replace('  ·  ',', ')+'.',
                 'you':'Open the panel at the bottom left and set '+_fields_text(fields,mm).replace('  ·  ',', '),
                 'check':at}]
    if op=='object.primitive_add':
        # Recorded lessons: the author's own Shift+A shape and panel settings.
        kind=PRIMITIVE_NAMES.get(a['kind'],a['kind'].replace('_',' ').title())
        known={**PRIMITIVE_SHAPES,**({'plane':{'size':2.}} if any(a.get('location') or ()) else {})}       # a plane is measured where its place has to be typed
        shape={**known[a['kind']],**(a.get('params') or {})} if a['kind'] in known else None
        fields=_primitive_fields(a if a['kind']=='plane' else dict(a,params=shape or a.get('params')),mm)
        out=[{'key':'add','keycap':'Shift+A','label':'Add  ▸  Mesh  ▸  '+kind,'anchor':'add',
              'say':f'This part starts as a {kind}. In Object Mode I open the Add menu, go to Mesh and pick {kind}.',
              'again':f'Add menu, Mesh, {kind}.','you':f'Open the Add menu, then Mesh, then {kind}',
              'check':{'type':'obj_added','count':mine['count'],
                       'objects':sum(1 for p in places.values() if not p.get('given'))}}]
        if shape:out[0]['check'].update(kind=a['kind'],shape=shape,location=a.get('location') or [0,0,0])
        if fields:
            text=_fields_text(fields,mm)
            out.append({'key':'part_place','keycap':'F9','fields':fields,'label':'Adjust panel  ▸  '+text,'anchor':REDO_ANCHOR,
                        'say':'In the panel at the bottom left I set '+text.replace('  ·  ',', ')+'.',
                        'again':'In the panel: '+text.replace('  ·  ',', ')+'.',
                        'you':'Open the panel at the bottom left and set '+text.replace('  ·  ',', '),
                        'check':at})
        return out
    if op=='object.primitive_draw':
        # Blender's Add Cylinder or Add Cube tool: the base is dragged on the face, then the height pulled up (user decision 2026-12-26)
        kind=a['kind'].title();shape=dict(a['params']);sides=int(shape.get('vertices',ROUND))
        spec={'type':'obj_drawn','place':mine,'kind':a['kind'],'shape':shape,'location':a['location'],'rotation':a['rotation'],
              'objects':sum(1 for p in places.values() if not p.get('given'))}
        out=[{'key':'draw','keycap':'','label':f'Add {kind} tool  ▸  drag the base, then move up','anchor':None,'hand':f'Add {kind} tool  ▸  drag the base, then move up',
              'say':f'I take the Add {kind} tool. I drag from corner to corner of the yellow box, let go, move up to its top, and click.',
              'again':'I drag the base, let go, move up and click.',
              'you':f'Take the Add {kind} tool from the toolbar on the left. Drag from corner to corner of the yellow box, let go, move up to its top, and click','check':spec}]
        if sides<ROUND:
            out.append({'key':'part_place','keycap':'F9','fields':[('Vertices',str(sides))],'label':f'Adjust panel  ▸  Vertices {sides}','anchor':REDO_ANCHOR,
                        'say':f'Blender draws it round. In the small panel at the bottom left I set Vertices to {sides}, and it has {sides} sides.',
                        'again':f'In the panel: Vertices {sides}.','you':f'In the small panel at the bottom left, set Vertices to {sides}','check':spec})
        return out
    if op=='object.transform' and a.get('moves') and step.get('stages'):
        # S X, S Y, S Z as one step (user decision 2026-12-23): one action per move, ticked
        # once the part is where that move, or a later one, puts it
        st=step['stages'];out=[]
        for k,m in enumerate(a['moves']):
            one=object_actions(dict(step,args={**a,**m,'moves':None},stages=None),mm)
            if not one:return []
            x=dict(one[0],key=one[0]['key']+('' if k==0 else f':{k+1}'),check={'type':'obj_at','place':st[k],'places':st[k:],'start':st[k-1] if k else start_box(step)})
            ways=[i for i,v in enumerate(m['value']) if abs(v-(m['transform']=='resize'))>1e-9]
            if k<len(st)-1 and len(ways)==1:x['check']['axis']=ways[0]      # stays ticked while the next direction is not right yet
            if k:x['say']='Then '+x['say'][0].lower()+x['say'][1:]
            out.append(x)
        return out
    if op=='object.transform':
        key,name,verb={'translate':('G','Move','move'),'rotate':('R','Rotate','turn'),
                       'resize':('S','Scale','scale')}[a['transform']]
        typed=_typed_transform(a,mm)
        local=''
        if a.get('orient')=='LOCAL' and typed[:1] in 'XYZ':     # the axis twice: the part's own axis
            typed=typed[0]+' '+typed;local=f' Pressing {typed[0]} twice uses the part’s own {typed[0]} axis, not the world’s.'
        return [{'key':'obj_'+a['transform'],'keycap':key,'label':f'{name} ({key})  ▸  type {typed}  ▸  Enter','anchor':None,'hand':_by_hand(a),'axis':hand_axis(a),
                 'pull':typed[:1] if _by_hand(a) and _grows_a_lot(a) else '',
                 'say':f'With the part selected in Object Mode I press {key} to {verb} it, type {typed} and press Enter.{local}',
                 'again':f'{key}, {typed}, Enter.','you':f'Press {key}, type {typed}, then Enter',
                 'check':at}]
    if op=='object.transform_apply':
        what=' & '.join(n for n,k in (('Location','location'),('Rotation','rotation'),('Scale','scale')) if a.get(k))
        return [{'key':'apply','keycap':'Ctrl+A','label':'Object  ▸  Apply  ▸  '+what,'anchor':'Object',
                 'say':f'I press Ctrl+A and apply the {what.lower()}, '+('so the shape keeps its size and its numbers read 1 again.' if a.get('scale') else 'so a copy can be flipped straight.'),
                 'again':f'Ctrl+A, {what}.','you':f'Press Ctrl+A and choose {what}',
                 'check':dict(at,type='obj_applied',applied=[k for k in ('location','rotation','scale') if a.get(k)])}]     # the part looks the same before and after
    if op.startswith('object.modifier_'):
        return _modifier_actions(step,a,mine,places,mm)
    if op=='object.duplicate':
        src=places.get(a['source'])
        if src is None:return []
        if a['orient']=='GLOBAL' and any(a['value']) and step.get('do'):
            more=[(places[w['source']],places[w['object']]) for w in a.get('with') or ()]      # the same set again: copied together
            return _copy_by_hand(step,a,[*more,(src,mine)],mm)
        at['start']=src                 # a fresh copy still sits on its source: not moved yet
        key,name=('Alt+D','Duplicate Linked') if a['linked'] else ('Shift+D','Duplicate')
        typed=_typed_transform({'transform':'translate','value':a['value']},mm)
        local=a['orient']=='LOCAL'
        axes=typed.split(' ')[0] if typed[:1] in 'XYZ' else ''
        keys=(f'{axes} {axes} ' if local and axes else (f'{axes} ' if axes else ''))+typed[len(axes):].strip()
        why=('Alt+D makes a linked copy: it shares the same mesh, so a later change to one changes them all.'
             if a['linked'] else 'Shift+D makes a separate copy we can change on its own.')
        along=(f' Pressing {axes} twice moves it along the part\'s own {axes} axis, not the scene\'s.' if local and axes else '')
        return [{'key':'pick','keycap':'','label':'Click the part to copy','anchor':None,
                 'say':'I click the part to copy.','again':'Click the part to copy.','you':'Click the part to copy',
                 'check':{'type':'obj_pick','place':src}},
                {'key':'copy_move','keycap':key,'label':f'{name} ({key})  ▸  type {keys}  ▸  Enter','anchor':None,
                 'say':f'{why} I press {key}, then type {keys} and press Enter.{along}',
                 'again':f'{key}, {keys}, Enter.','you':f'Press {key}, type {keys}, then Enter',
                 'check':at}]
    if op=='object.join':
        return [{'key':'join','keycap':'Ctrl+J','label':'Shift-click the parts, this one last  ▸  Ctrl+J','anchor':None,
                 'say':('Now the pieces become one part. I click the pieces, Shift-click this part last so it is the active one, '
                        'and press Ctrl+J to join them.'),
                 'again':'Select the pieces, this part last, Ctrl+J.',
                 'you':'Select the pieces, Shift-click this part last, then press Ctrl+J',
                 'check':{'type':'obj_joined','place':mine}}]
    if op=='object.apply_all':
        pieces='Click the pieces, Shift-click this part last' if a['parts'] else 'Click this part'
        return [{'key':'apply_all','keycap':'','label':pieces+'  ▸  Object  ▸  Convert  ▸  Mesh','anchor':'Object',
                 'say':'All the cuts are made. Now I make them stay, all at once. '+pieces+'. Then Object, Convert, Mesh.',
                 'again':'Object menu, Convert, Mesh.',
                 'you':pieces+', then open the Object menu ▸ Convert ▸ Mesh',
                 'check':{'type':'obj_all_applied','place':mine,'pieces':[places[p] for p in a['parts'] if p in places]}}]
    if op in CURVE_OPS:
        return _curve_actions(step,op,a,mine,mm)
    if op=='object.place':
        fields=[('Rotation',_deg(a['rotation']))]
        return [{'key':'turn_part','keycap':'N','fields':fields,'label':'Sidebar (N)  ▸  Item  ▸  Rotation '+_deg(a['rotation']),'anchor':None,
                 'say':'The part was built upright. I open the sidebar with N and, in the Item tab, type its Rotation: '+_deg(a['rotation'])+'.',
                 'again':'Sidebar, Item, Rotation '+_deg(a['rotation'])+'.',
                 'you':'Press N for the sidebar and type Rotation '+_deg(a['rotation'])+' in the Item tab',
                 'check':at}]
    if op=='object.duplicate_linked':
        src=places.get(a['source'])
        if src is None:return []
        users=sum(1 for p in places.values() if p.get('part')==mine.get('part'))
        same_turn=[round(x,4) for x in a['rotation']]==[round(x,4) for x in (step.get('source_rotation') or a['rotation'])]
        fields=[('Location',_lenvec(a['location'],mm))]+([] if same_turn else [('Rotation',_deg(a['rotation']))])
        return [{'key':'pick','keycap':'','label':'Click the part to copy','anchor':None,
                 'say':'I click the part to copy.','again':'Click the part to copy.','you':'Click the part to copy',
                 'check':{'type':'obj_pick','place':src}},
                {'key':'linked','keycap':'Alt+D','label':'Object  ▸  Duplicate Linked  ▸  right-click','anchor':'Object',
                 'say':('Alt+D makes a linked copy: it shares the same mesh, so a later change to one changes them all. '
                        'A right-click leaves the copy where it is.'),
                 'again':'Alt+D, then right-click.','you':'Press Alt+D, then right-click so the copy stays put',
                 'check':{'type':'obj_linked','users':users,'place':src}},
                {'key':'move_copy','keycap':'N','fields':fields,'label':'Sidebar (N)  ▸  Item  ▸  '+_fields_text(fields,mm),'anchor':None,
                 'say':'In the sidebar I type where the copy goes: '+_fields_text(fields,mm).replace('  ·  ',', ')+'.',
                 'again':'Sidebar: '+_fields_text(fields,mm).replace('  ·  ',', ')+'.',
                 'you':'In the sidebar, Item tab, type '+_fields_text(fields,mm).replace('  ·  ',', '),
                 'check':at}]
    return []


CURVE_OPS=('object.curve_add','curve.point_move','object.curve_settings','object.convert')
CURVE_KINDS={'bezier':'Bézier','path':'Path'}


def _span(place):
    return max(h-l for l,h in zip(place['lo'],place['hi'])) or 1.


def _curve_actions(step,op,a,mine,mm):
    """Curves (2026-12-19): Add ▸ Curve, click a control point and move or
    extrude it, the Bevel depth that makes a round tube, Convert ▸ Mesh.
    Checked read-only on the learner's active curve."""
    frames=step.get('frames') or []
    if op=='object.curve_add':
        kind=CURVE_KINDS[a['kind']]
        why=('A Bézier curve is a smooth line steered by a few points, good for a wire or a cable.' if a['kind']=='bezier'
             else 'A Path is a smooth line through a row of points, good for a pipe or a hose.')
        return [{'key':'curve_add','keycap':'Shift+A','label':'Add  ▸  Curve  ▸  '+kind,'anchor':'add',
                 'say':f'{why} In Object Mode I open the Add menu, go to Curve and pick {kind}.',
                 'again':f'Add menu, Curve, {kind}.','you':f'Open the Add menu, then Curve, then {kind}',
                 'check':{'type':'curve_added','place':mine}}]
    if op=='curve.point_move':
        first=(frames[0].get('curve_points') if frames else None) or []
        last=(frames[-1].get('curve_points') if frames else None) or []
        at=[first[s][i] for s,i in a['points'] if s<len(first) and i<len(first[s])]
        typed=_typed_transform({'transform':'translate','value':a['value']},mm)
        n=len(a['points']);what='the end point' if n==1 else f'the {n} points'
        key,verb=('E','extrude') if a['extrude'] else ('G','move')
        out=[{'key':'curve_pick','keycap':'','label':'Click '+what,'anchor':'point','point':at[0] if at else None,
              'say':f'I click {what} of the curve; it turns orange.','again':f'Click {what}.',
              'you':'Click '+what+(' (the arrow points at it)' if at else ''),
              'check':{'type':'curve_pick','at':at,'span':_span(mine)}}]
        say=(f'I press E to extrude: the curve grows a new point out of the end, and I type {typed} and press Enter.'
             if a['extrude'] else f'I press G to move the point, type {typed} and press Enter; the line bends to follow it.')
        out.append({'key':'curve_move','keycap':key,'label':f'{"Extrude" if a["extrude"] else "Move"} ({key})  ▸  type {typed}  ▸  Enter',
                    'anchor':None,'say':say,'again':f'{key}, {typed}, Enter.','you':f'Press {key}, type {typed}, then Enter',
                    'check':{'type':'curve_points','points':last,'span':_span(mine)}})
        return out
    if op=='object.curve_settings':
        fields=[('Depth',_len(a['bevel_depth'],mm)),('Resolution',str(a['bevel_resolution']))]
        text=_fields_text(fields,mm)
        return [{'key':'curve_bevel','keycap':'','fields':fields,
                 'label':'Curve tab  ▸  Bevel  ▸  '+text,'anchor':None,
                 'say':('A curve is only a line until it gets a thickness. In the Properties editor, under the green curve tab, '
                        'Geometry, Bevel, I type the Depth: the radius of a round tube along the line. Resolution makes it rounder. '
                        +text.replace('  ·  ',', ')+'.'),
                 'again':'Curve tab, Geometry, Bevel: '+text.replace('  ·  ',', ')+'.',
                 'you':'In Properties open the green curve tab, then Geometry ▸ Bevel, and set '+text.replace('  ·  ',', '),
                 'check':{'type':'curve_bevel','depth':float(a['bevel_depth']),'resolution':int(a['bevel_resolution'])}}]
    if op=='object.convert':
        return [{'key':'convert','keycap':'','label':'Object  ▸  Convert  ▸  Mesh','anchor':'Object',
                 'say':'Now the tube becomes an ordinary mesh with points and faces, like the other parts. In the Object menu I choose Convert, then Mesh.',
                 'again':'Object menu, Convert, Mesh.','you':'Open the Object menu, then Convert, then Mesh',
                 'check':{'type':'obj_mesh','place':mine}}]
    return []


# Modifiers (2026-12-18): what each one is for, said the first time it is added.
MODIFIER_INFO={
    'MIRROR':('Mirror','Generate','Mirror makes the other side for you.'),
    # Since Blender 5.0 the menu's plain "Array" adds another tool, with other settings.
    'ARRAY':('Array (Legacy)','Generate','Array makes copies in a row.'),
    'BEVEL':('Bevel','Generate','Bevel cuts off the sharp edges.'),
    'SOLIDIFY':('Solidify','Generate','Solidify makes a thin surface thicker.'),
    'SUBSURF':('Subdivision Surface','Generate','Subdivision Surface makes the shape rounder.'),
    'BOOLEAN':('Boolean','Generate','Boolean cuts one shape out of another.'),
    'SCREW':('Screw','Generate','Screw spins an outline around a line.'),
    'WELD':('Weld','Generate','Weld joins points that sit on top of each other.'),
    'TRIANGULATE':('Triangulate','Generate','Triangulate splits every face into triangles.'),
}
SETTING_NAMES={'use_axis':'Axis','use_bisect_axis':'Bisect','use_bisect_flip_axis':'Flip','mirror_object':'Mirror Object',
               'use_clip':'Clipping','use_mirror_merge':'Merge','merge_threshold':'Merge Distance','count':'Count',
               'use_relative_offset':'Relative Offset','relative_offset_displace':'Relative Offset Factor',
               'use_constant_offset':'Constant Offset','constant_offset_displace':'Constant Offset Distance',
               'use_object_offset':'Object Offset','offset_object':'Offset Object','use_merge_vertices':'Merge',
               'fit_type':'Fit Type','fit_length':'Length','width':'Amount','segments':'Segments','limit_method':'Limit Method',
               'angle_limit':'Angle','affect':'Affect','profile':'Shape','offset_type':'Width Type','harden_normals':'Harden Normals',
               'thickness':'Thickness','offset':'Offset','use_even_offset':'Even Thickness','use_rim':'Fill Rim',
               'levels':'Levels Viewport','render_levels':'Render','subdivision_type':'Type','operation':'Operation',
               'object':'Object','solver':'Solver','angle':'Angle','screw_offset':'Screw','steps':'Steps Viewport',
               'render_steps':'Render','axis':'Axis','iterations':'Iterations'}
SETTING_LENGTHS={'merge_threshold','constant_offset_displace','fit_length','width','thickness','screw_offset'}
SETTING_ANGLES={'angle_limit','angle'}


def _setting_text(key,v,places,mm):
    import math
    if isinstance(v,dict):
        part=(places.get(v['part']) or {}).get('part') or 'the other part'
        return part
    if key in ('use_axis','use_bisect_axis','use_bisect_flip_axis') and isinstance(v,list):
        on=''.join(a for a,b in zip('XYZ',v) if b)
        return on or 'none'
    if isinstance(v,bool):return 'on' if v else 'off'
    if isinstance(v,str):return v.replace('_',' ').title()
    if key in SETTING_ANGLES:return format(math.degrees(float(v)),'.4g')+'°'
    if key in SETTING_LENGTHS:return _lenvec(v,mm) if isinstance(v,list) else _len(v,mm)
    if isinstance(v,list):return _vec(v)
    return str(int(v)) if float(v).is_integer() else _num(v)


def _modifier_fields(settings,places,mm):
    return [(SETTING_NAMES.get(k,k.replace('_',' ').title()),_setting_text(k,v,places,mm)) for k,v in settings.items()]


def _modifier_actions(step,a,mine,places,mm):
    """Properties ▸ Modifiers: add one, type its settings, or apply it.
    Checked read-only on the learner's active part."""
    op=step['operator'];settings=a.get('settings') or {}
    check={'type':'mod_on','place':mine,'name_hint':a['name'],'settings':settings,
           'parts':{k:v for k,v in places.items()}}
    fields=_modifier_fields(settings,places,mm);text=_fields_text(fields,mm)
    if op=='object.modifier_apply':
        return [{'key':'mod_apply','keycap':'Ctrl+A','label':'Modifier panel  ▸  ⌄  ▸  Apply','anchor':None,
                 'say':('Now I apply the modifier: its result becomes the real mesh, so I can edit the copies one by one. '
                        'In its panel I open the small arrow menu and choose Apply.'),
                 'again':'Modifier menu, Apply.','you':'In the modifier panel open the ⌄ menu and choose Apply',
                 'check':{'type':'mod_applied','place':mine,'name_hint':a['name']}}]
    out=[]
    if op=='object.modifier_add':
        name,group,why=MODIFIER_INFO.get(a['type'],(a['type'].title(),'Generate',''))
        out.append({'key':'mod_add','keycap':'','label':f'Properties  ▸  Modifiers (wrench)  ▸  Add Modifier  ▸  {group}  ▸  {name}',
                    'anchor':None,
                    'say':(why+' Modifiers live in the Properties editor on the right, under the blue wrench. '
                           f'I click Add Modifier, then {group}, then {name}.').strip(),
                    'again':f'Wrench tab, Add Modifier, {group}, {name}.',
                    'you':f'In Properties open the wrench tab, then Add Modifier ▸ {group} ▸ {name}',
                    'check':dict(check,type='mod_on',modifier=a['type'],settings={})})
        check['modifier']=a['type']
    if fields:
        out.append({'key':'mod_set','keycap':'','fields':fields,'label':'Modifier panel  ▸  '+text,'anchor':None,
                    'say':'In the modifier panel I set '+text.replace('  ·  ',', ')+'. The part updates as I type, and nothing is final yet.',
                    'again':'In the modifier panel: '+text.replace('  ·  ',', ')+'.',
                    'you':'In the modifier panel set '+text.replace('  ·  ',', '),
                    'check':check})
    return out


def sub_actions(step,mm=None):
    """The operation's single UI actions in order, or [] when the operation is
    one action already (a drag: extrude, inset, bevel, loop cut, ...).
    Each: {'key', 'keycap', 'label', 'say', 'again', 'you', 'anchor', 'check'}."""
    op=step.get('operator');a=step.get('args') or {};frames=step.get('frames') or []
    if step.get('mode') in ('OBJECT','EDIT_CURVE'):return object_actions(step,mm)
    if not frames:return []
    last=frames[-1]
    out=[]
    if op in ADD_KINDS:
        kind=ADD_KINDS[op];sel=_sel_box(last)
        if sel is None:return []
        dims=_dims(sel);centre=_centre(sel)
        out.append({'key':'add','keycap':'Shift+A','label':'Add  ▸  Mesh  ▸  '+kind,'anchor':'add',
                    'say':f'We need a new {kind.lower()}. I open the Add menu, go to Mesh and pick {kind}. It appears at the 3D cursor, already selected.',
                    'again':f'Add menu, Mesh, {kind}.',
                    'you':f'Open the Add menu, then Mesh, then {kind}.',
                    'check':{'type':'count_up'}})
        fields,printed=_size_fields(op,a,mm)
        if fields:
            out.append({'key':'size','keycap':'F9','fields':fields,'label':'Adjust panel  ▸  '+_fields_text(fields,mm),'anchor':REDO_ANCHOR,
                        'say':('Now its size. The small panel at the bottom left of the view holds the settings of what we just did; '
                               f'I set {_fields_text(fields,mm).replace("  ·  ",", ")}'+(f', which is {printed} on the print.' if printed else '.')),
                        'again':'In the panel: '+_fields_text(fields,mm).replace('  ·  ',', ')+'.',
                        'you':'Open the panel at the bottom left and set '+_fields_text(fields,mm).replace('  ·  ',', ')+'.',
                        'check':{'type':'sel_dims_sorted','dims':dims}})
        base=_default_dims(op,a)
        if base and any(abs(b-d)>.02*max(dims) for b,d in zip(base,dims)):     # lies another way than Blender adds it
            rot=_rotation_fields(base,dims)
            out.append({'key':'turn','keycap':'F9','fields':rot,'label':'Adjust panel  ▸  '+(_fields_text(rot) or 'Rotation'),'anchor':REDO_ANCHOR,
                        'say':'It has to lie the other way, so in the same panel I set the rotation: '+(_fields_text(rot).replace('  ·  ',', ') or 'a quarter turn')+'.',
                        'again':'Rotation: '+(_fields_text(rot).replace('  ·  ',', ') or 'a quarter turn')+'.',
                        'you':'In the panel, set '+(_fields_text(rot).replace('  ·  ',', ') or 'the rotation')+'.',
                        'check':{'type':'sel_dims','dims':dims}})
        loc=a.get('location') or centre
        lf=[('Location X',_len(loc[0],mm)),('Y',_len(loc[1],mm)),('Z',_len(loc[2],mm))]
        out.append({'key':'place','keycap':'F9','fields':lf,'label':'Adjust panel  ▸  '+_fields_text(lf,mm),'anchor':REDO_ANCHOR,
                    'say':'Then where it goes: in the same panel I set its Location, '+_fields_text(lf,mm).replace('  ·  ',', ')+', so it sits exactly where the feature is.',
                    'again':'Location: '+_fields_text(lf,mm).replace('  ·  ',', ')+'.',
                    'you':'In the panel, set '+_fields_text(lf,mm).replace('  ·  ',', ')+'.',
                    'check':{'type':'sel_centre','centre':centre}})
        return out
    if op=='mesh.intersect_boolean' and 'cutter_size' in a:
        # The authored Phone Stand keeps the same native Boolean compiler path,
        # while novice practice exposes each action hidden inside that shorthand.
        center=[float(v) for v in a.get('cutter_center',(0,0,0))]
        size=[float(v) for v in a['cutter_size']]
        out.append({'key':'add','keycap':'Shift+A','label':'Add  ▸  Mesh  ▸  Cube','anchor':'add',
                    'say':'To cut the cable path, I add a cube in Edit Mode. It is a separate, disconnected mesh part inside the same Blender object. Blender keeps the new cube selected and the stand unselected; that selection tells Intersect (Boolean) which part is the cutter.',
                    'again':'Add menu, Mesh, Cube.',
                    'you':'In Edit Mode, open Add, then Mesh, then Cube. Keep the new cube selected; it is a separate loose part inside the stand object.',
                    'check':{'type':'count_up'}})
        out.append({'key':'scale_tool','keycap':'','label':'Scale  ·  in the toolbar','anchor':'tool:transform.resize',
                    'say':'To stretch the box one direction at a time, I pick Scale in the toolbar. Each coloured handle pulls along one axis.',
                    'again':'Scale, in the toolbar.','you':'Click Scale in the toolbar on the left.',
                    'check':{'type':'tool','id':'builtin.scale'}})
        for i,(axis,letter) in enumerate(zip('XYZ','XYZ')):
            colour=COLOUR[axis]
            qualitative={'X':'cover the width of the cable opening',
                          'Y':'reach into the stand far enough to open the route',
                          'Z':'pass through the base and front lip'}[axis]
            label={'X':'Set the cutter width', 'Y':'Set the cutter depth', 'Z':'Make the cutter tall enough'}[axis]
            out.append({'key':'scale_'+axis.lower(),'keycap':'S',
                        'label':label+' · match the outline','anchor':None,
                        'say':f'I drag the {colour} handle until the box will {qualitative}.',
                        'again':f'The {colour} handle, until it matches the outline.',
                        'you':f'Drag the {colour} handle until the box will {qualitative}, matching the teacher’s outline.',
                        'check':{'type':'sel_axis_dim','axis':i,'value':size[i]}})
        if any(abs(c)>=1e-6 for c in center):
            out.append({'key':'move_tool','keycap':'','label':'Move  ·  in the toolbar','anchor':'tool:transform.translate',
                        'say':'Now I pick Move in the toolbar. Its arrows slide the box along one axis.',
                        'again':'Move, in the toolbar.','you':'Click Move in the toolbar on the left.',
                        'check':{'type':'tool','id':'builtin.move'}})
        for i,axis in enumerate('XYZ'):
            if abs(center[i])<1e-6:continue
            direction='toward the front' if axis=='Y' and center[i]<0 else ('up' if axis=='Z' and center[i]>0 else 'along '+axis)
            out.append({'key':'move_'+axis.lower(),'keycap':'G',
                        'label':f'Drag the {COLOUR[axis]} arrow {direction}','anchor':None,
                        'say':f'I drag the {COLOUR[axis]} arrow {direction} until the cutter crosses the opening through the base and lip.',
                        'again':f'The {COLOUR[axis]} arrow {direction}, until it matches the outline.',
                        'you':f'Drag the {COLOUR[axis]} arrow {direction} until the cutter crosses the opening, matching the teacher’s outline.',
                        'check':{'type':'sel_axis_centre','axis':i,'value':center[i]}})
        out.append({'key':'boolean','keycap':'','label':'Face  ▸  Intersect (Boolean)','anchor':'Face',
                    'say':'One object, two parts. Select only the box; leave the stand unselected. Face ▸ Intersect (Boolean): Difference subtracts the box from the stand.',
                    'again':'Face menu, Intersect (Boolean).',
                    'you':'Check that only the box cutter is selected, then open Face and choose Intersect (Boolean).',
                    # The cutter's size and place are checked axis by axis above; here the
                    # cube must be gone into the stand (as many loose parts as at the start, but changed).
                    # A whole-model match would never tick once an earlier step was only close.
                    'check':{'type':'joined'}})
        return out
    if op=='mesh.intersect_boolean' and 'cutter_size' not in a:
        operation=str(a.get('operation','DIFFERENCE')).title()
        meaning={'Difference':'cuts the selected shape out of the rest','Union':'joins the selected shape to the rest',
                 'Intersect':'keeps only where they overlap'}.get(operation,'combines them')
        out.append({'key':'boolean','keycap':'','label':'Face  ▸  Intersect (Boolean)','anchor':'Face',
                    'say':'With the new shape still selected, I open the Face menu at the top and choose Intersect (Boolean). It uses the selected shape as the tool on the rest of the mesh.',
                    'again':'Face menu, Intersect (Boolean).',
                    'you':'Open the Face menu at the top and choose Intersect (Boolean).',
                    'check':{'type':'changed'}})
        if operation!='Difference':        # Blender's default; anything else is set in the panel
            out.append({'key':'operation','keycap':'F9','fields':[('Operation',operation)],'label':'Adjust panel  ▸  Boolean: '+operation,'anchor':REDO_ANCHOR,
                        'say':f'Blender cuts by default, but here we want {operation}, which {meaning}: I switch it in the panel at the bottom left.',
                        'again':f'In the panel: {operation}.',
                        'you':f'In the panel at the bottom left, choose {operation}.',
                        'check':{'type':'match'}})
        return out
    if op=='mesh.spin':
        return _spin_actions(a,mm)
    if op=='mesh.draw_outline':
        return _outline_actions(a)
    # A 'linked' step works on the piece the selection touches, not the whole
    # mesh: the learner keeps the rest unselected, so a later Boolean still
    # knows its tool (2026-12-18, a recalculate on everything left a cutter's
    # Boolean with nothing to cut).
    piece=step.get('select')=='linked'
    pick_say='I pick the whole new piece with Select, Select Linked, Linked (Ctrl+L), then ' if piece else 'With everything selected, '
    pick_you='Pick the whole new piece: Select menu, Select Linked, Linked (Ctrl+L). Then open' if piece else 'With everything selected, open'
    if op=='mesh.merge' and a.get('type')=='CENTER':
        return [{'key':'merge','keycap':'M','label':'Mesh  ▸  Merge  ▸  At Center','anchor':'Mesh',
                 'say':'I need one point to draw from. I open the Mesh menu, go to Merge and pick At Center: the four corners become one point.',
                 'again':'Mesh menu, Merge, At Center.','you':'Open the Mesh menu, then Merge, then At Center.',
                 'check':{'type':'last_op','id':'MESH_OT_merge'}}]
    if op=='mesh.edge_face_add':
        return [{'key':'fill','keycap':'F','label':'Vertex  ▸  New Edge/Face from Vertices','anchor':'Vertex',
                 'say':'All corners are there. I open the Vertex menu and pick New Edge/Face from Vertices: Blender draws the last side and fills the outline.',
                 'again':'Vertex menu, New Edge/Face from Vertices.','you':'Open the Vertex menu, then New Edge/Face from Vertices.',
                 'check':{'type':'last_op','id':'MESH_OT_edge_face_add'}}]
    if op=='mesh.remove_doubles':
        return [{'key':'merge_near','keycap':'M','label':'Mesh  ▸  Merge  ▸  By Distance','anchor':'Mesh',
                 'say':('Some points now lie exactly on top of each other, for example where a whole turn comes back to where it started '
                        'or meets the axis. '+pick_say+'I open the Mesh menu, go to Merge and pick By Distance: '
                        'points that sit together become one, so the surface is closed.'),
                 'again':'Mesh menu, Merge, By Distance.',
                 'you':pick_you+' the Mesh menu, then Merge, then By Distance.',
                 'check':{'type':'last_op','id':'MESH_OT_remove_doubles'}}]
    if op=='mesh.normals_make_consistent':
        return [{'key':'recalc','keycap':'Shift+N','label':'Mesh  ▸  Normals  ▸  Recalculate Outside','anchor':'Mesh',
                 'say':('Every face has an outside. Faces we close by hand can end up facing inward, which makes the solid inside out. '
                        +pick_say+'I open the Mesh menu, go to Normals and pick Recalculate Outside: every face now points outward.'),
                 'again':'Mesh menu, Normals, Recalculate Outside.',
                 'you':pick_you+' the Mesh menu, then Normals, then Recalculate Outside.',
                 'check':{'type':'last_op','id':'MESH_OT_normals_make_consistent','inside':bool(a.get('inside',False))}}]
    if op=='mesh.duplicate_move':
        out.append({'key':'duplicate','keycap':'Shift+D','label':'Mesh  ▸  Duplicate  ▸  right-click','anchor':None,
                    'say':'I make a copy of the selected part. The copy follows the mouse; a right-click leaves it exactly on top of the original, ready to move.',
                    'again':'Copy it, then right-click.',
                    'you':'Duplicate it (Shift+D), then right-click.',
                    'check':{'type':'count_up'}})
        out+=_axis_moves(a.get('value') or [0,0,0],mm,'copy')
        return out
    if op=='transform.translate' and a.get('value'):
        return _axis_moves(a['value'],mm,'selection')
    if op in TOOL_USE:
        return _tool_use(op,a,step)
    if op=='transform.resize' and a.get('value'):
        v=[float(x) for x in a['value']]
        noun='base' if 'base' in str(step.get('title','')).lower() else 'shape'
        def qualitative(axis,value):
            return ({'X':'wider','Y':'deeper','Z':'taller'}[axis] if value>1 else
                    {'X':'narrower','Y':'shallower','Z':'flatter'}[axis])
        if max(v)-min(v)<1e-6:
            return [{'key':'scale','keycap':'','label':'Resize the shape to match the outline','anchor':None,
                     'say':f'I drag the white circle to resize the {noun} evenly while keeping its proportions.',
                     'again':'The white circle, until it matches the outline.','you':f'Drag the white circle until the {noun} matches the teacher’s outline.',
                     'check':{'type':'axis_factor','axis':0,'value':v[0]}}]
        for i,(n,x) in enumerate(zip('XYZ',v)):
            if abs(x-1)<1e-6:continue
            adjective=qualitative(n,x)
            out.append({'key':'scale_'+n.lower(),'keycap':'','label':f'Make the {noun} {adjective}','anchor':None,
                        'say':f'One direction at a time: I drag the {COLOUR[n]} handle to make the {noun} {adjective}, matching the teacher’s outline.',
                        'again':f'The {COLOUR[n]} handle, until the {noun} matches the outline.',
                        'you':f'Drag the {COLOUR[n]} handle to make the {noun} {adjective}, matching the teacher’s outline.',
                        'check':{'type':'axis_factor','axis':i,'value':x}})
        return out
    return []


def _outline_actions(a):
    """An outline is one line from corner to corner (user decision 2026-12-31). The numbers stand on the picture."""
    n=len(a['points']);check=lambda k:{'type':'outline','what':k}
    out=[]
    if a['start']:
        out+=[{'key':'merge','keycap':'M','label':'Mesh  ▸  Merge  ▸  At Center','anchor':'Mesh',
               'say':'I need one point to draw from. I open the Mesh menu, go to Merge and pick At Center: the four corners become one point.',
               'again':'First one point: Mesh menu, Merge, At Center.','you':'Open the Mesh menu, then Merge, then At Center.','check':check('merge')},
              {'key':'first','keycap':'G','label':'Press G  ▸  click on 1','anchor':None,
               'say':'I take the point to the first corner: I press G and click on number 1.',
               'again':'G, and a click on 1.','you':'Press G, then click on 1.','check':check('first')}]
    more='' if n==2 else ' Then press E again and click on 3'+(f', and so on up to {n}.' if n>3 else '.')
    out.append({'key':'line','keycap':'E','label':'Press E  ▸  click on the next number','anchor':None,'weight':max(1.,n/3),
                'say':'Now I draw. I press E and click on the next number. The point leaves a line behind. I do this from corner to corner.',
                'again':'E and a click, from number to number.','you':'Press E, then click on 2.'+more,'check':check('line')})
    if a['close']:
        out+=[{'key':'all','keycap':'A','label':'Select all (A)','anchor':None,
               'say':'All corners are there. I press A to select the whole line.','again':'A selects the whole line.','you':'Press A to select the whole line.','check':check('all')},
              {'key':'fill','keycap':'F','label':'Fill (F)','anchor':None,
               'say':'I press F. Blender draws the last side and fills the outline.','again':'F fills it.','you':'Press F to fill the outline.','check':check('fill')}]
    return out


def part_of(subs,t):
    """(which action, how far it is) at time t (0..1) of them all: a long line takes longer than one click."""
    ends=spans(subs)
    i=next((i for i,(_,b) in enumerate(ends) if t<b),len(ends)-1);a,b=ends[i]
    return i,min(1.,max(0.,(t-a)/(b-a)))


def spans(subs):
    """When each action begins and ends, from 0 to 1."""
    weights=[s.get('weight',1.) for s in subs];total=sum(weights);out=[];at=0.
    for w in weights:out.append((at/total,(at+w)/total));at+=w
    return out


SPIN_OP='MESH_OT_spin'


def _spin_actions(a,mm):
    """Spin for a learner who has never used it (user request 2026-12-15):
    run it from the menu, then type its settings in the Adjust panel one
    group at a time, each checked on the learner's own last Spin (read-only)."""
    import math
    angle=float(a.get('angle',2*math.pi));steps=int(a.get('steps',12));dupli=bool(a.get('dupli',False))
    c=[float(x) for x in a.get('center',(0,0,0))];ax=[float(x) for x in a.get('axis',(0,0,1))]
    deg=math.degrees(angle);shown=format(deg,'.4g')+'°'
    where=[('Center X',_len(c[0],mm)),('Y',_len(c[1],mm)),('Z',_len(c[2],mm)),('Axis X',_num(ax[0])),('Y',_num(ax[1])),('Z',_num(ax[2]))]
    turn=[('Angle',shown),('Steps',str(steps))]
    seen='anticlockwise' if deg<0 else 'clockwise'      # about +Z seen from above (measured: a positive angle turns clockwise)
    k=max(range(3),key=lambda i:abs(ax[i]))
    pin={2:'straight up, so Z is 1 and X and Y are 0',
         1:'pointing straight back, away from you in the front view, so Y is 1 and X and Z are 0',
         0:'pointing to the right, so X is 1 and Y and Z are 0'}[k] if ax[k]>0 and sum(abs(x) for x in ax)-abs(ax[k])<1e-9 else 'as shown'
    view='above'
    if k!=2 or ax[2]<0:
        # Seen from the tip of the axis a positive angle turns clockwise;
        # the front view looks at the tip of -Y, the right view at +X.
        if (ax[k]<0)!=(k==1):seen='clockwise' if seen=='anticlockwise' else 'anticlockwise'
        view={1:'the front',0:'the right',2:'above'}[k]
    off=math.sqrt(sum(c[i]*c[i] for i in range(3) if i!=k))
    out=[{'key':'spin','keycap':'Alt+E','label':'Mesh  ▸  Extrude  ▸  Spin','anchor':'Mesh',
          'say':('Spin turns the selected points or edges around a pin and keeps what they sweep, like a compass drawing an arc. '
                 'I open the Mesh menu, go to Extrude and pick Spin. Blender first does a whole turn; we set the real numbers next.'),
          'again':'Mesh menu, Extrude, Spin.',
          'you':'Open the Mesh menu at the top, then Extrude, then Spin.',
          'check':{'type':'last_op','id':SPIN_OP}},
         {'key':'spin_where','keycap':'F9','fields':where,'label':'Adjust panel  ▸  '+_fields_text(where,mm),'anchor':REDO_ANCHOR,
          'say':('First, where it turns. In the panel at the bottom left, Center is the point it turns around'
                 +(f', the middle of this arc, {_mm(off,mm)} from the centre of the part' if mm and off>1e-6 else '')
                 +'; Axis is the direction of the pin: '+pin+'.'),
          'again':'Center '+', '.join(v for _,v in where[:3])+'; Axis '+', '.join(v for _,v in where[3:])+'.',
          'you':'Open the panel at the bottom left and set '+_fields_text(where,mm).replace('  ·  ',', ')+'.',
          'check':{'type':'last_op','id':SPIN_OP,'center':c,'axis':ax}},
         {'key':'spin_turn','keycap':'F9','fields':turn,'label':'Adjust panel  ▸  '+_fields_text(turn),'anchor':REDO_ANCHOR,
          'say':(f'Then how far. Angle {shown} turns it {format(abs(deg),".3g")}°, {seen} seen from {view}'
                 +('; the minus sign is what makes it go anticlockwise. ' if deg<0 else '. ')
                 +f'Steps {steps} is how many pieces the turn is cut into: more steps, a smoother curve.'),
          'again':f'Angle {shown}, Steps {steps}.',
          'you':f'In the panel, set Angle {shown} and Steps {steps}.',
          'check':{'type':'last_op','id':SPIN_OP,'angle':angle,'steps':steps}}]
    if dupli:
        out.append({'key':'spin_copies','keycap':'F9','fields':[('Use Duplicates','on')],'label':'Adjust panel  ▸  Use Duplicates on','anchor':REDO_ANCHOR,
                    'say':('Last, Use Duplicates. Off, Spin joins everything into one swept band; on, it leaves separate copies '
                           f'of the selection, one at each of the {steps} steps round the circle. Here we want copies, so I tick it.'),
                    'again':'Tick Use Duplicates.',
                    'you':'In the panel, tick Use Duplicates.',
                    'check':{'type':'last_op','id':SPIN_OP,'dupli':True}})
    return out


def last_op_matches(spec,op,teacher_span):
    """The learner's last operation (Blender's own record of it, read-only:
    {'id', 'angle', 'steps', 'dupli', 'center', 'axis'}) has the spec's
    values: angles within 1°, positions within 0.5 % of the model, the axis
    within about 1°."""
    import math
    if not op or op.get('id')!=spec['id']:return False
    if 'angle' in spec and abs(float(op.get('angle',0))-float(spec['angle']))>math.radians(1):return False
    if 'steps' in spec and int(op.get('steps',-1))!=int(spec['steps']):return False
    if 'dupli' in spec and bool(op.get('dupli'))!=bool(spec['dupli']):return False
    if 'inside' in spec and bool(op.get('inside'))!=bool(spec['inside']):return False
    if 'center' in spec:
        got=list(op.get('center') or ())
        if len(got)!=3 or any(abs(float(x)-float(y))>TOL_SPAN*teacher_span+1e-6 for x,y in zip(got,spec['center'])):return False
    if 'axis' in spec:
        u=[float(x) for x in op.get('axis') or (0,0,0)];v=[float(x) for x in spec['axis']]
        nu=math.sqrt(sum(x*x for x in u));nv=math.sqrt(sum(x*x for x in v))
        if nu<1e-9 or nv<1e-9 or sum(x*y for x,y in zip(u,v))/(nu*nv)<.9998:return False
    return True


TOOL_USE=('mesh.extrude_region_move','mesh.bevel','mesh.inset','mesh.loopcut_slide')


def _share(f):
    """A fraction in words: 'about two thirds of the way'."""
    f=float(f)
    for v,w in ((1/4,'a quarter'),(1/3,'a third'),(1/2,'half'),(2/3,'two thirds'),(3/4,'three quarters')):
        if abs(f-v)<.06:return 'about '+w+' of the way'
    return f'about {round(f*100)} % of the way'


def _draws_side(step):
    frames=step.get('frames') or ()
    return bool(frames) and bool(frames[0].get('vertices')) and not frames[0].get('faces')


def _tool_use(op,a,step={}):
    """How to use the tool with the mouse, said while the teacher's hand does
    it, then the learner's turn (user feedback 2026-12-10: "how do I pull it
    up? the plus handle?"). The drag counts when the step's result matches."""
    if op=='mesh.extrude_region_move' and _draws_side(step):
        return [{'key':'use','keycap':'','label':'Drag the point to the next corner','anchor':None,
                 'say':'Now I use it. I drag the point to the next corner. It leaves a line behind: one side of the outline.',
                 'again':'I drag the point to the next corner.',
                 'you':'Press inside the white circle, drag to the next corner, then let go.','check':{'type':'match'}}]
    if op=='mesh.extrude_region_move' and 'direction' in a:
        # Recorded lessons: along the face's own normal, out of the part or into it.
        way='out of the part' if float(a['distance'])>=0 else 'into the part'
        return [{'key':'use','keycap':'','label':'Drag the yellow plus handle to match the outline','anchor':None,
                 'say':f'Now I use it. A yellow handle with a plus sign sits on the selected face. I drag the plus {way}: the face moves along its own direction and new sides grow behind it. I stop at the teacher’s outline.',
                 'again':f'I drag the yellow plus {way}, to the teacher’s outline.',
                 'you':f'Drag the yellow plus handle {way} until it matches the teacher’s outline, then let go.','check':{'type':'match'}}]
    if op=='mesh.extrude_region_move':
        return [{'key':'use','keycap':'','label':'Drag the yellow plus handle to match the outline','anchor':None,
                 'say':'Now I use it. A yellow handle with a plus sign sits on the selected face. I drag the plus up: the face rises and new sides grow behind it. I stop when it reaches the teacher’s outline.',
                 'again':'I drag the yellow plus up to the teacher’s outline.',
                 'you':'Drag the yellow plus handle upward until the new wall matches the teacher’s outline, then let go.','check':{'type':'match'}}]
    if op=='mesh.loopcut_slide':
        w=_share(a.get('factor',.5))
        return [{'key':'use','keycap':'','label':'Point at a side edge  ·  click  ·  slide','anchor':None,
                 'say':f'Now I use it. I point at a side edge, and a yellow line shows where the cut will go, all the way around. I click and hold, slide the line {w}, to the teacher’s line, and let go.',
                 'again':'I point at a side edge, click, and slide the line into place.',
                 'you':'Point at a side edge until a yellow line goes around, then click, hold and slide it to the teacher’s line.','check':{'type':'match'}}]
    if op=='mesh.bevel':
        n=int(a.get('segments',1))
        # Segments is set in the tool's own bar before the drag: there Blender keeps it, so it is asked for once. The panel
        # at the bottom left forgets it, and 25 rounded edges were 25 trips to it (usability, 2027-01-01).
        return [{'key':'segments','keycap':'','label':f'Segments {n}, in the bar at the top','anchor':'segments',
                 'say':(f'First, how round it gets. In the bar at the top I set Segments to {n}: more strips make a smoother curve.' if n>1 else
                        'This edge gets one flat strip, so in the bar at the top I set Segments to 1.'),
                 'again':f'Segments {n}, in the bar at the top.','you':f'In the bar at the top, set Segments to {n}.',
                 'check':{'type':'tool_setting','tool':'builtin.bevel','operator':op,'name':'segments','value':n}},
                {'key':'use','keycap':'','label':'Drag the yellow handle to round the edge','anchor':None,
                 'say':'Now I use it. I drag the yellow handle, and the sharp edge becomes a small rounded strip. I match it to the teacher’s edge.',
                 'again':'I drag the yellow handle to match the rounded edge.',
                 'you':'Drag the yellow handle until the edge matches the teacher’s rounded edge, then let go.','check':{'type':'match'}}]
    if op=='mesh.inset':
        return [{'key':'use','keycap':'','label':'Drag the yellow circle inward to set the border','anchor':None,
                 'say':'Now I use it. I drag the yellow circle toward the middle of the face: a smaller face appears inside, with an even border. I match the border to the teacher’s outline.',
                 'again':'I drag the yellow circle inward to match the outline.',
                 'you':'Drag the yellow circle inward until the border matches the teacher’s outline, then let go.','check':{'type':'match'}}]
    return []


def _axis_moves(value,mm,what):
    out=[]
    for i,(n,x) in enumerate(zip('XYZ',[float(v) for v in value])):
        if abs(x)<1e-6:continue
        way={'X':('right','left'),'Y':('back','toward the front'),'Z':('up','down')}[n][x<0]   # no minus signs in words
        out.append({'key':'move_'+n.lower(),'keycap':'','label':f'Drag the {COLOUR[n]} arrow {way}','anchor':None,
                    'say':f'I drag the {COLOUR[n]} arrow to move the {what} {way}, matching the teacher’s position.',
                    'again':f'The {COLOUR[n]} arrow {way}, until it matches the outline.',
                    'you':f'Drag the {COLOUR[n]} arrow {way} until the {what} matches the teacher’s outline.',
                    'check':{'type':'axis_move','axis':i,'value':x}})
    return out


def islands(n_verts,edges):
    """Number of loose parts of a mesh: vertices joined by edges (union-find)."""
    up=list(range(n_verts))
    def root(i):
        while up[i]!=i:up[i]=up[up[i]];i=up[i]
        return i
    for a,b in edges:
        ra,rb=root(a),root(b)
        if ra!=rb:up[ra]=rb
    return sum(1 for i in range(n_verts) if root(i)==i)


def pair_groups(subs):
    """Sub-actions merged at the PAIR level: the menu action alone, the panel
    or typed values together."""
    keys=[s['key'] for s in subs]
    # An expert can build the Boolean cutter in one setup turn, then apply it.
    # Beginners still get a stop for Add, each axis, each move and Difference.
    if 'boolean' in keys and 'scale_x' in keys:
        setup=[k for k in keys if k!='boolean']
        return [tuple(setup),('boolean',)]
    first=[k for k in keys if k in ('add','duplicate','boolean','spin','recalc','merge_near')]
    rest=[k for k in keys if k not in first]
    return [tuple(g) for g in (first,rest) if g]


def _near(value,target,tol,before):
    """A rough drag counts (within tol either way), but stopping short counts
    only past half way from where it started: not scaling at all never meets
    a 1.15 factor, overshooting by a hand's slip still does."""
    value,target=float(value),float(target)
    if before is not None and (target-float(before))*(target-value)>0:   # short of the target
        tol=min(tol,.5*abs(target-float(before)))
    return abs(value-target)<=tol


def check(spec,ref,now,teacher_span):
    """Evaluate a check spec. ref/now: {'count', 'sig', 'lo', 'hi', 'sel_lo',
    'sel_hi'} of the learner's mesh when the operation began and now (object
    space times scale); teacher_span: size of the teacher's model then, for
    tolerances. Values are compared as typed (Blender units), since the
    learner is told the teacher's numbers.
    'match' and 'changed' need extra data and are handled by the caller."""
    t=spec['type']
    if t=='tool':return now.get('tool')==spec['id']
    if t=='last_op':
        # The menu action alone (no settings to compare) must also have changed
        # the mesh, so a Spin left from the step before does not count.
        fresh=bool(set(spec)-{'type','id'}) or (bool(ref) and now.get('sig')!=ref.get('sig'))
        return fresh and last_op_matches(spec,now.get('last_op'),teacher_span)
    if t=='count_up':return now['count']>ref['count']
    if t=='changed':return now['sig']!=ref['sig']
    if t=='joined':return now['sig']!=ref['sig'] and now.get('islands') is not None and now.get('islands')==ref.get('islands')
    k=1.     # the learner types the teacher's numbers: compared as typed, in Blender units
    if now.get('sel_lo') is None:return False
    dims=[(h-l)*k for l,h in zip(now['sel_lo'],now['sel_hi'])]
    if t=='sel_dims_sorted':
        return all(abs(a-b)<=TOL_REL*max(b,1e-9)+.002*teacher_span for a,b in zip(sorted(dims),sorted(spec['dims'])))
    if t=='sel_dims':
        return all(abs(a-b)<=TOL_REL*max(b,1e-9)+.002*teacher_span for a,b in zip(dims,spec['dims']))
    if t=='sel_axis_dim':
        i=spec['axis'];target=float(spec['value'])
        before=(ref['sel_hi'][i]-ref['sel_lo'][i]) if ref.get('sel_lo') else None
        return _near(dims[i],target,TOL_DRAG*max(target,1e-9)+.002*teacher_span,before)
    if t=='sel_axis_centre':
        i=spec['axis'];centre=(_centre((now['sel_lo'],now['sel_hi']))[i])*k
        before=_centre((ref['sel_lo'],ref['sel_hi']))[i] if ref.get('sel_lo') else None
        return _near(centre,spec['value'],TOL_DRAG_SPAN*teacher_span,before)
    if t=='sel_centre':
        # the learner's origin-relative position, in the teacher's units
        c=[(l+h)/2*k for l,h in zip(now['sel_lo'],now['sel_hi'])]
        return all(abs(a-b)<=TOL_SPAN*teacher_span for a,b in zip(c,spec['centre']))
    if ref.get('sel_lo') is None:return False
    i=spec['axis']
    if t=='axis_factor':
        before=ref['sel_hi'][i]-ref['sel_lo'][i]
        if before<=1e-9:return False
        return _near((now['sel_hi'][i]-now['sel_lo'][i])/before,spec['value'],TOL_DRAG*abs(spec['value']),1.)
    if t=='axis_move':
        moved=((now['sel_lo'][i]+now['sel_hi'][i])-(ref['sel_lo'][i]+ref['sel_hi'][i]))/2*k
        return _near(moved,spec['value'],TOL_DRAG_SPAN*teacher_span,0.)
    return False


def _around(boxes):
    return {'lo':[min(b['lo'][i] for b in boxes) for i in range(3)],'hi':[max(b['hi'][i] for b in boxes) for i in range(3)]}


def _copy_by_hand(step,a,pairs,mm):
    """A copy in two plain moves: it is made where the first one is, then pulled to its place by the arrows, up first.
    pairs: [(part to copy, its copy)]; more than one when a whole set is copied together."""
    linked=a['linked'];key,name=('Alt+D','Duplicate Linked') if linked else ('Shift+D','Duplicate')
    ways=[i for i in (2,0,1) if abs(a['value'][i])>1e-6]
    def stages(src,mine):
        out=[];lo,hi=list(src['lo']),list(src['hi'])
        for i in ways:
            lo[i]+=a['value'][i];hi[i]+=a['value'][i];out.append({**mine,'lo':list(lo),'hi':list(hi)})
        return out
    each=[(src,stages(src,mine)) for src,mine in pairs];many=len(pairs)>1
    src,whole=(_around([p for p,_ in pairs]),[_around(at) for at in zip(*(s for _,s in each))]) if many else each[0]
    def spec(k,start,places):
        return {'type':'obj_at','place':places[k],'places':places[k:],'start':places[k-1] if k else start,**({'axis':ways[k]} if k<len(ways)-1 else {})}
    pulls=[]
    for k,i in enumerate(ways):
        move={'transform':'translate','value':[a['value'][j] if j==i else 0. for j in range(3)],'orient_axis':'Z'}
        way=object_actions({**step,'operator':'object.transform','frames':None,'args':move},mm)[0]
        pulls.append({**way,'key':'obj_translate'+(f':{k+1}' if k else ''),'check':{**spec(k,src,whole),**({'set':[spec(k,*it) for it in each]} if many else {})}})
    why='Alt+D makes a linked copy: a later change to one changes them all.' if linked else 'Shift+D makes a separate copy we can change on its own.'
    copied={'type':'obj_copied','place':src,'places':whole,'objects':sum(1 for p in step['placements'] if not p.get('given'))}
    if many:
        return [{'key':'pick','keycap':'','label':'Click a part  ▸  hold Shift, click the others','anchor':None,
                 'say':'I click one part of the set, hold Shift, and click the others.','again':'Click one, then Shift-click the others.',
                 'you':f'Click one part of the set, then hold Shift and click the others: {len(pairs)} parts',
                 'check':{'type':'obj_picked','place':pairs[-1][0],'pieces':[p for p,_ in pairs[:-1]]}},
                {'key':'copy_here','keycap':key,'label':f'{name} ({key})  ▸  right-click','anchor':None,
                 'say':f'{key} copies them all. A right-click leaves the copies right on top of the first ones.','again':f'{key}, then right-click.',
                 'you':f'Press {key}, then right-click. The copies are now right on top of the first ones',
                 'check':{**copied,'set':[{'place':s,'places':at} for s,at in each]}}]+pulls
    return [{'key':'pick','keycap':'','label':'Click the part to copy','anchor':None,
             'say':'I click the part to copy.','again':'Click the part to copy.','you':'Click the part to copy',
             'check':{'type':'obj_pick','place':src}},
            {'key':'copy_here','keycap':key,'label':f'{name} ({key})  ▸  right-click','anchor':None,
             'say':f'{why} A right-click leaves it right on top of the first one.','again':f'{key}, then right-click.',
             'you':f'Press {key}, then right-click. The copy is now right on top of the first one',
             'check':copied}]+pulls


def copy_frame(step,t):
    """The teacher's frame for a copy that is pulled to its place, one arrow after the other; None for any other step."""
    if step.get('operator')!='object.duplicate' or not step.get('frames'):return None
    subs=sub_actions(step);n=next((i for i,s in enumerate(subs) if s['key']=='obj_translate'),None)
    if n is None:return None
    i,own=part_of(subs,t);first=step['frames'][0];by=[0.,0.,0.]
    for k,s in enumerate(subs[n:i+1],n):
        if s.get('axis'):
            j='XYZ'.index(s['axis']);by[j]=(s['check']['place']['lo'][j]-s['check']['start']['lo'][j])*(own if k==i else 1.)
    return dict(first,vertices=[[v[j]+by[j] for j in range(3)] for v in first['vertices']])


def axis_frame(step,t,look):
    """The teacher's frame for a Scale/Move shown one axis at a time (script
    review 2026-12-10), synthesized from the step's first frame: the selected
    vertices scaled about their median / moved, axis after axis. None when
    the step is not such a Scale/Move. look: blender_look (axis_progress)."""
    op=step.get('operator');v=(step.get('args') or {}).get('value')
    if op not in ('transform.resize','transform.translate') or not v or not step.get('frames'):return None
    first=step['frames'][0]
    ident=1. if op=='transform.resize' else 0.
    pr,axes=look.axis_progress(v,ident,t)
    if len(axes)<2:return None
    ids={i for f in first.get('selected_faces',[]) for i in first['faces'][f]}|{i for e in first.get('selected_edges',[]) for i in e}
    if not ids:ids=set(range(len(first['vertices'])))
    vs=first['vertices'];m=[sum(vs[i][j] for i in ids)/len(ids) for j in range(3)]
    out=[list(p) for p in vs]
    for i in ids:
        for j in range(3):
            if op=='transform.resize':out[i][j]=m[j]+(vs[i][j]-m[j])*(1+(float(v[j])-1)*pr[j])
            else:out[i][j]=vs[i][j]+float(v[j])*pr[j]
    return dict(first,vertices=out)


_KEY=re.compile(r'\(((?:(?:Shift|Ctrl|Alt)\+)*[A-Z])\)$')
_BARE_KEY=re.compile(r'(?:(?:Shift|Ctrl|Alt)\+)+[A-Z]$|Enter$')


def cue_parts(label):
    """An action's label as the single things the hand does, in order, for the
    teacher's cursor (user request 2026-12-24: say only the current one):
    'Scale (S)  ▸  type X 3  ▸  Enter' -> 'Press S', 'Type X 3', 'Press Enter'."""
    out=[]
    text=str(label)
    if '▸' in text:text=text.replace('  ·  ','▸')      # the panel's values, one by one
    for part in (x.strip() for x in text.split('▸')):
        if not part:continue
        key=_KEY.search(part)
        if key:part='Press '+key.group(1)
        elif _BARE_KEY.match(part):part='Press '+part
        elif part=='⌄':part='Click ⌄'
        else:part=part[0].upper()+part[1:]
        out.append(part)
    return out


CUE_SECONDS=.9      # long enough for a beginner to read two or three words


def is_typing(label):
    """The label is about keys or numbers ('Type X 25.4', 'Scale (S)', 'Press Enter'), not a move of the mouse."""
    return bool(re.search(r'\d|\b[Tt]ype\b|\bEnter\b|\b[Pp]ress\b|\((?:Ctrl|Shift|Alt|[A-Z]\))',label))


def cue_now(label,seconds,progress=0.):
    """The part of the label to show `seconds` after the action began; the last
    one stays. `progress` (0..1) hurries it when no hold follows the action."""
    parts=cue_parts(label)
    if not parts:return ''
    return parts[min(len(parts)-1,max(int(seconds/CUE_SECONDS),int(max(0.,progress)*len(parts))))]
