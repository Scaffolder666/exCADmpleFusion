"""Operation sub-actions (user request 2026-12-08). Pure: no bpy.

Learners are Blender novices. Beyond Tab, the tool, the select mode and the
selection, the operation itself is split into the single UI actions a person
does, so the teacher shows one, explains it, and then the learner does it:

  Add Cylinder   ->  Shift+A ▸ Mesh ▸ Cylinder  |  Radius, Depth  |  Rotation  |  Location
  Boolean        ->  Face ▸ Intersect (Boolean)  |  Operation in the Adjust panel
  Scale (typed)  ->  S X <factor> Enter, one axis at a time
  Move (typed)   ->  G X <distance> Enter, one axis at a time
  Duplicate      ->  Shift+D, right-click (copy stays in place)  |  G X ...

Values are given in Blender's own units (what the learner's Adjust panel and
header show), with the printed size in mm where the lesson's scale is known.
Each sub-action carries a check spec the player evaluates read-only on the
learner's mesh (see __init__._sub_done).
"""
import math

ADD_KINDS={'mesh.primitive_cube_add':'Cube','mesh.primitive_cylinder_add':'Cylinder',
           'mesh.primitive_cone_add':'Cone','mesh.primitive_uv_sphere_add':'UV Sphere'}
PANEL_ACTIONS=('size','turn','place','operation')     # done in the Adjust Last Operation panel
REDO_ANCHOR='redo'
TOL_REL=.02          # sizes and factors: 2 % (typed numbers, 4 significant digits)
TOL_SPAN=.005        # positions: 0.5 % of the model's size (a cutter 2 mm off can miss the wall)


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


def _box(frame):
    vs=frame['vertices']
    return [min(p[k] for p in vs) for k in range(3)],[max(p[k] for p in vs) for k in range(3)]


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
        return [('Size',_num(a.get('size',2)))],_mm(a.get('size',2),mm)
    if op=='mesh.primitive_cylinder_add':
        f=[('Vertices',str(int(a.get('vertices',32))))] if int(a.get('vertices',32))!=32 else []
        return f+[('Radius',_num(a.get('radius',1))),('Depth',_num(a.get('depth',2)))],(
            ('radius '+_mm(a.get('radius',1),mm)+', depth '+_mm(a.get('depth',2),mm)) if mm else '')
    if op=='mesh.primitive_cone_add':
        return [('Radius 1',_num(a.get('radius1',1))),('Radius 2',_num(a.get('radius2',0))),('Depth',_num(a.get('depth',2)))],''
    if op=='mesh.primitive_uv_sphere_add':
        return [('Radius',_num(a.get('radius',1)))],_mm(a.get('radius',1),mm)
    return [],''


def _fields_text(fields):
    return '  ·  '.join(n+' '+v for n,v in fields)


def _rotation_fields(base,dims):
    """The one quarter turn that lays Blender's upright cylinder/cone along the
    teacher's axis (sizes from the bounding box), or []."""
    long=min(range(3),key=lambda i:abs(dims[i]-base[2]))     # the axis the depth now lies along
    return {0:[('Rotation Y','90°')],1:[('Rotation X','90°')]}.get(long,[])


def sub_actions(step,mm=None):
    """The operation's single UI actions in order, or [] when the operation is
    one action already (a drag: extrude, inset, bevel, loop cut, ...).
    Each: {'key', 'keycap', 'label', 'say', 'again', 'you', 'anchor', 'check'}."""
    op=step.get('operator');a=step.get('args') or {};frames=step.get('frames') or []
    if not frames:return []
    first,last=frames[0],frames[-1]
    out=[]
    if op in ADD_KINDS:
        kind=ADD_KINDS[op];sel=_sel_box(last)
        if sel is None:return []
        dims=_dims(sel);centre=_centre(sel)
        out.append({'key':'add','keycap':'Shift+A','label':'Shift+A  ▸  Mesh  ▸  '+kind,'anchor':'add',
                    'say':f'I add a {kind.lower()}: with the pointer over the view, Shift+A opens the Add menu, then Mesh, then {kind}. It appears at the 3D cursor, already selected.',
                    'again':f'Shift+A, Mesh, {kind}.',
                    'you':f'Your turn: Shift+A, then Mesh, then {kind}.',
                    'check':{'type':'count_up'}})
        fields,printed=_size_fields(op,a,mm)
        if fields:
            out.append({'key':'size','keycap':'F9','fields':fields,'label':'Adjust panel  ▸  '+_fields_text(fields),'anchor':REDO_ANCHOR,
                        'say':('Its size comes next. The small panel at the bottom left of the view, named after the operation, holds its settings; '
                               f'I open it and type {_fields_text(fields).replace("  ·  ",", ")}'+(f', which is {printed} on the print.' if printed else '.')),
                        'again':'In the panel: '+_fields_text(fields).replace('  ·  ',', ')+'.',
                        'you':'Your turn: open the panel at the bottom left (or press F9) and type '+_fields_text(fields).replace('  ·  ',', ')+'.',
                        'check':{'type':'sel_dims_sorted','dims':dims}})
        base=_default_dims(op,a)
        if base and any(abs(b-d)>.02*max(dims) for b,d in zip(base,dims)):     # lies another way than Blender adds it
            rot=_rotation_fields(base,dims)
            out.append({'key':'turn','keycap':'F9','fields':rot,'label':'Adjust panel  ▸  '+(_fields_text(rot) or 'Rotation'),'anchor':REDO_ANCHOR,
                        'say':'It has to lie the other way, so in the same panel I type the rotation: '+(_fields_text(rot).replace('  ·  ',', ') or 'a quarter turn')+'.',
                        'again':'Rotation: '+(_fields_text(rot).replace('  ·  ',', ') or 'a quarter turn')+'.',
                        'you':'Your turn: in the panel, type '+(_fields_text(rot).replace('  ·  ',', ') or 'the rotation')+'.',
                        'check':{'type':'sel_dims','dims':dims}})
        loc=a.get('location') or centre
        lf=[('Location X',_num(loc[0])),('Y',_num(loc[1])),('Z',_num(loc[2]))]
        out.append({'key':'place','keycap':'F9','fields':lf,'label':'Adjust panel  ▸  '+_fields_text(lf),'anchor':REDO_ANCHOR,
                    'say':'Then where it goes: in the same panel I type its Location, '+_fields_text(lf).replace('  ·  ',', ')+'. Typed numbers put it exactly where the feature is.',
                    'again':'Location: '+_fields_text(lf).replace('  ·  ',', ')+'.',
                    'you':'Your turn: in the panel, type '+_fields_text(lf).replace('  ·  ',', ')+'.',
                    'check':{'type':'sel_centre','centre':centre}})
        return out
    if op=='mesh.intersect_boolean' and 'cutter_size' in a:
        # The authored Phone Stand keeps the same native Boolean compiler path,
        # while novice practice exposes each action hidden inside that shorthand.
        center=[float(v) for v in a.get('cutter_center',(0,0,0))]
        size=[float(v) for v in a['cutter_size']]
        out.append({'key':'add','keycap':'Shift+A','label':'Shift+A  ▸  Mesh  ▸  Cube','anchor':'add',
                    'say':'In Edit Mode I add a cube with Shift+A, Mesh, Cube. It becomes a separate part of this mesh and can cut the cable path.',
                    'again':'Shift+A, Mesh, Cube.',
                    'you':'Your turn: Shift+A, Mesh, Cube.',
                    'check':{'type':'count_up'}})
        for i,(axis,letter) in enumerate(zip('XYZ','XYZ')):
            factor=size[i]/2
            f=_num(factor)
            colour={'X':'red','Y':'green','Z':'blue'}[axis]
            purpose={'X':'sets the notch width across the stand',
                     'Y':'sets how far the notch reaches into the stand',
                     'Z':'sets how far it passes through the base and lip'}[axis]
            out.append({'key':'scale_'+axis.lower(),'keycap':'S',
                        'label':f'S   {axis}   {f}   Enter','anchor':None,
                        'say':f'I scale only {axis}, the {colour} axis: S, {axis}, {f}, Enter. This {purpose}.',
                        'again':f'S, {axis}, {f}, Enter.',
                        'you':f'Your turn: S, {axis}, {f}, Enter.',
                        'check':{'type':'sel_axis_dim','axis':i,'value':size[i]}})
        for i,axis in enumerate('XYZ'):
            if abs(center[i])<1e-6:continue
            d=_num(center[i])
            direction='toward the front' if axis=='Y' and center[i]<0 else ('up' if axis=='Z' and center[i]>0 else axis)
            out.append({'key':'move_'+axis.lower(),'keycap':'G',
                        'label':f'G   {axis}   {d}   Enter','anchor':None,
                        'say':f'I move the selected cutter along {axis}: G, {axis}, {d}, Enter. This places it {direction} through the lip and base.',
                        'again':f'G, {axis}, {d}, Enter.',
                        'you':f'Your turn: G, {axis}, {d}, Enter.',
                        'check':{'type':'sel_axis_centre','axis':i,'value':center[i]}})
        out.append({'key':'boolean','keycap':'','label':'Face  ▸  Intersect (Boolean)','anchor':'Face',
                    'say':'With only the cutter selected, I choose Face, then Intersect (Boolean). Difference removes the cutter from the stand.',
                    'again':'Face menu, Intersect (Boolean).',
                    'you':'Your turn: Face menu, Intersect (Boolean).',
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
                    'you':'Your turn: Face menu at the top, then Intersect (Boolean).',
                    'check':{'type':'changed'}})
        if operation!='Difference':        # Blender's default; anything else is set in the panel
            out.append({'key':'operation','keycap':'F9','fields':[('Operation',operation)],'label':'Adjust panel  ▸  Boolean: '+operation,'anchor':REDO_ANCHOR,
                        'say':f'Blender cuts by default, but here we want {operation}, which {meaning}: I switch it in the panel at the bottom left.',
                        'again':f'In the panel: {operation}.',
                        'you':f'Your turn: in the panel at the bottom left, choose {operation}.',
                        'check':{'type':'match'}})
        return out
    if op=='mesh.duplicate_move':
        out.append({'key':'duplicate','keycap':'Shift+D','label':'Shift+D  ▸  right-click','anchor':None,
                    'say':'I copy the selected part with Shift+D. The copy follows the mouse; a right-click leaves it exactly on top of the original, ready to move by numbers.',
                    'again':'Shift+D, then right-click.',
                    'you':'Your turn: Shift+D, then right-click.',
                    'check':{'type':'count_up'}})
        out+=_axis_moves(a.get('value') or [0,0,0],mm,'copy')
        return out
    if op=='transform.translate' and a.get('value'):
        return _axis_moves(a['value'],mm,'selection')
    if op=='transform.resize' and a.get('value'):
        v=[float(x) for x in a['value']]
        if max(v)-min(v)<1e-6:
            f=_num(v[0])
            return [{'key':'scale','keycap':'S','label':f'S   {f}   Enter','anchor':None,
                     'say':f'I press S to scale, type {f} and press Enter: the same factor on every side, so the proportions stay.',
                     'again':f'S, {f}, Enter.','you':f'Your turn: S, then {f}, then Enter.',
                     'check':{'type':'axis_factor','axis':0,'value':v[0]}}]
        for i,(n,x) in enumerate(zip('XYZ',v)):
            if abs(x-1)<1e-6:continue
            f=_num(x)
            out.append({'key':'scale_'+n.lower(),'keycap':'S','label':f'S   {n}   {f}   Enter','anchor':None,
                        'say':(f'I scale one direction at a time: S to scale, {n} to lock it to the {n} axis, type {f}, Enter. '
                               f'{n} is the {"red" if n=="X" else "green" if n=="Y" else "blue"} axis.'),
                        'again':f'S, {n}, {f}, Enter.','you':f'Your turn: S, {n}, {f}, Enter.',
                        'check':{'type':'axis_factor','axis':i,'value':x}})
        return out
    return []


def _axis_moves(value,mm,what):
    out=[]
    for i,(n,x) in enumerate(zip('XYZ',[float(v) for v in value])):
        if abs(x)<1e-6:continue
        d=_num(x);printed=_mm(x,mm)
        out.append({'key':'move_'+n.lower(),'keycap':'G','label':f'G   {n}   {d}   Enter','anchor':None,
                    'say':(f'I move the {what} along {n}: G to grab, {n} to lock the axis, type {d}, Enter'+
                           (f'; that is {printed} on the print.' if printed else '.')),
                    'again':f'G, {n}, {d}, Enter.','you':f'Your turn: G, {n}, {d}, Enter.',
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
    first=[k for k in keys if k in ('add','duplicate','boolean')]
    rest=[k for k in keys if k not in first]
    return [tuple(g) for g in (first,rest) if g]


def check(spec,ref,now,teacher_span):
    """Evaluate a check spec. ref/now: {'count', 'sig', 'lo', 'hi', 'sel_lo',
    'sel_hi'} of the learner's mesh when the operation began and now (object
    space times scale); teacher_span: size of the teacher's model then, for
    tolerances. Values are compared as typed (Blender units), since the
    learner is told the teacher's numbers.
    'match' and 'changed' need extra data and are handled by the caller."""
    t=spec['type']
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
        return abs(dims[i]-target)<=TOL_REL*max(target,1e-9)+.002*teacher_span
    if t=='sel_axis_centre':
        i=spec['axis'];centre=(_centre((now['sel_lo'],now['sel_hi']))[i])*k
        return abs(centre-float(spec['value']))<=TOL_SPAN*teacher_span
    if t=='sel_centre':
        # the learner's origin-relative position, in the teacher's units
        c=[(l+h)/2*k for l,h in zip(now['sel_lo'],now['sel_hi'])]
        return all(abs(a-b)<=TOL_SPAN*teacher_span for a,b in zip(c,spec['centre']))
    if ref.get('sel_lo') is None:return False
    i=spec['axis']
    if t=='axis_factor':
        before=ref['sel_hi'][i]-ref['sel_lo'][i]
        if before<=1e-9:return False
        return abs((now['sel_hi'][i]-now['sel_lo'][i])/before-spec['value'])<=TOL_REL*abs(spec['value'])
    if t=='axis_move':
        moved=((now['sel_lo'][i]+now['sel_hi'][i])-(ref['sel_lo'][i]+ref['sel_hi'][i]))/2*k
        return abs(moved-spec['value'])<=TOL_SPAN*teacher_span
    return False
