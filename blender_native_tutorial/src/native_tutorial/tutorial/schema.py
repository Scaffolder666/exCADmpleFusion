"""Lesson formats, validation, catalog rules and content delegation."""
from __future__ import annotations
import json
import math
from pathlib import Path


FORMAT = 'excadmple.native-ops.v1'


COMPILED_FORMAT = 'excadmple.native-compiled.v1'


ALLOWED = {
    # 'direction' (recorded lessons, 2026-12-18): extrude along the face's own
    # normal, as E does, instead of straight up.
    'mesh.extrude_region_move': {'distance', 'direction'},
    # One outline from corner to corner (recorded lessons, 2026-12-31): 'points' in scene coordinates; 'start':
    # the shape is made one point first; 'close': it is filled at the end.
    'mesh.draw_outline': {'points', 'start', 'close'},
    'mesh.bevel': {'offset', 'segments'},
    'mesh.inset': {'thickness', 'depth'},
    'transform.translate': {'value'},
    'transform.rotate': {'angle', 'orient_axis'},
    'transform.resize': {'value'},
    'mesh.duplicate_move': {'value'},
    'mesh.subdivide': {'number_cuts'},
    'mesh.intersect_boolean': {'cutter_center','cutter_size','operation'},
    # Loop Cut and Slide (Ctrl+R) on the selected edge ring (2026-12-08): Blender's
    # loopcut operators need a viewport region, so the compiler runs the same
    # cut as native Subdivide on the ring, then slides the new loop with Move.
    # Recorded lessons: 'edge_index' is the edge the author pointed at (the ring
    # is found from it, as Ctrl+R does) instead of an axis.
    'mesh.loopcut_slide': {'number_cuts','axis','factor','edge_index','edge_center'},
}


SELECTORS = {'keep', 'linked', 'loose_parts', 'copies', 'rear_top_face', 'front_top_face', 'highest_edges', 'all_faces', 'all_verts', 'all_edges', 'top_face', 'bottom_face', 'front_face', 'back_face', 'left_face', 'right_face'}


MAX_STEPS=None   # no upper limit (user decision 2026-12-15): a part takes as many operations as it needs


MAX_FRAMES=28


INDEX_MODES=('VERT','EDGE','FACE')


def valid_selector(select):
    """A named selector, or {'edges_on': [[p0, p1], ...]}: the mesh edges lying
    on these exact segments (computed from the source B-rep), or
    {'indices': [...], 'mode': 'FACE'}: exactly the elements a recorded
    author selected (recorded lessons, 2026-12-18), with the selection's
    scene-space centre when one element was picked."""
    if isinstance(select,str):return select in SELECTORS
    if isinstance(select,dict) and {'indices','mode'}<=set(select)<={'indices','mode','center'}:
        ids=select['indices'];c=select.get('center',[0,0,0])
        return (select['mode'] in INDEX_MODES and isinstance(ids,list) and 1<=len(ids)<=20000
                and all(type(i) is int and 0<=i<200000 for i in ids)
                and isinstance(c,list) and len(c)==3 and all(_finite(n) and abs(n)<=10000 for n in c))
    if not isinstance(select,dict) or set(select)!={'edges_on'}:return False
    segs=select['edges_on']
    return (isinstance(segs,list) and 1<=len(segs)<=200 and all(
        isinstance(seg,list) and len(seg)==2 and all(
            isinstance(p,list) and len(p)==3 and all(_finite(n) and abs(n)<=10000 for n in p) for p in seg)
        for seg in segs))


def _finite(x):
    return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)


def validate_spec(data):
    if not isinstance(data,dict) or data.get('format')!=FORMAT:
        raise ValueError('Expected excadmple.native-ops.v1 lesson')
    base=data.get('base',{'kind':'phone_stand'})
    if not isinstance(base,dict) or base.get('kind') not in ('phone_stand','cube','plane','mesh','empty'):
        raise ValueError('Unsupported lesson starting geometry')
    if base['kind']=='mesh':_validate_mesh(base,'the starting shape')
    steps=data.get('steps')
    if not isinstance(steps,list) or not steps:
        raise ValueError('Lesson requires at least one authored native operation')
    identifiers=set();identifiers_objects=set()
    for i,step in enumerate(steps):
        if not isinstance(step,dict): raise ValueError('Step must be an object')
        ident=step.get('id')
        if not isinstance(ident,str) or not ident or ident in identifiers:
            raise ValueError('Nonempty unique step IDs required')
        identifiers.add(ident)
        operator=step.get('operator')
        if step.get('mode') in ('OBJECT','EDIT_CURVE'):
            if (step.get('mode')=='EDIT_CURVE')!=(step.get('operator') in CURVE_EDIT_OPS):
                raise ValueError(f'Curve points are moved in Edit Mode only, step {ident}')
            _validate_object_step(step,ident)
            if step['operator']=='object.duplicate_linked' and step['args']['source'] not in identifiers_objects:
                raise ValueError(f'Copy of a part not built before step {ident}')
        elif not valid_selector(step.get('select')):
            raise ValueError(f'Invalid geometric selection in step {ident}')
        elif step.get('mode')!='EDIT_MESH':
            raise ValueError('MVP supports genuine native mesh-edit operators only')
        else:
            args=step.get('args')
            if not isinstance(args,dict):raise ValueError('Unsupported native Blender operator arguments')
            if is_legacy_step(step):_validate_legacy_args(operator,args,ident)
            else:validate_catalog_args(operator,args,ident)
        if isinstance(step.get('object'),str):identifiers_objects.add(step['object'])
        teaching=step.get('teaching',{})
        if not isinstance(teaching,dict) or set(teaching)-{'emphasis','focus'} or teaching.get('emphasis','key') not in ('key','routine') or teaching.get('focus','detail') not in ('detail','overview'):
            raise ValueError('Invalid teaching emphasis or focus')
        duration=step.get('duration',10)
        if not _finite(duration) or not 2<=duration<=120:
            raise ValueError('Step duration must be 2–120 seconds')
        for key in ('title','tool','shortcut','why','tool_why','selection_why','how','tip','intro','tool_intro','select_say'):
            if not isinstance(step.get(key,''),str) or len(step.get(key,''))>500:
                raise ValueError(f'Invalid {key} text')
        if step.get('why') and step.get('why_source') not in ('authored-example','author-recorded','author-written','ai-inferred'):
            raise ValueError('Reasoning requires explicit provenance')
    if 'overview' in data and (not isinstance(data['overview'],str) or not data['overview'].strip() or len(data['overview'])>1800):raise ValueError('Invalid tutorial overview')
    if 'decisions' in data:
        validate_decisions(data)
    return data


def _validate_mesh(data,ident):
    vs,fs=data.get('vertices'),data.get('faces')
    if not isinstance(vs,list) or not 3<=len(vs)<=12000 or not isinstance(fs,list) or not 1<=len(fs)<=12000:
        raise ValueError(f'Mesh of {ident} needs 3–12000 vertices and 1–12000 faces')
    if any(not isinstance(v,list) or len(v)!=3 or any(not _finite(n) or abs(n)>10000 for n in v) for v in vs):
        raise ValueError(f'Invalid mesh vertices in {ident}')
    if any(not isinstance(f,list) or not 3<=len(f)<=2000 or len(set(f))!=len(f) or any(type(i)!=int or not 0<=i<len(vs) for i in f) for f in fs):
        raise ValueError(f'Invalid mesh faces in {ident}')


def is_given(step):
    return (step or {}).get('operator')=='object.part_given'


# Whole-part operations in Object Mode (P2 project tutorial, user decision
# 2026-12-16: a tutorial reproduces the whole project, parts in place):
# add the next part, turn a part into place, and place a linked copy (Alt+D).
OBJECT_OPS={'object.part_add':{'kind','size','location'},
            'object.place':{'location','rotation'},
            'object.duplicate_linked':{'source','location','rotation'},
            # A part the lesson cannot build with taught operations (user
            # decision 2026-12-17, "given detail"): shown as teacher geometry
            # like a starting shape; never added to the learner's scene.
            'object.part_given':{'vertices','faces','location'},
            # Recorded lessons (2026-12-18): the author's own Object Mode steps.
            # Add a mesh shape (Shift+A) with its panel settings; Move, Rotate or
            # Scale the whole part with typed values; Apply its scale (Ctrl+A).
            'object.primitive_add':{'kind','params','location','rotation'},
            # A shape drawn with Blender's Add Cylinder or Add Cube tool near its place (user decision 2026-12-26). Its own
            # Z points away from the face it stands on. place: on the face where it sits, on a face in front of it (it is
            # pushed in next), or on the floor beside the model. eye: from where that face is seen.
            'object.primitive_draw':{'kind','params','location','rotation','place','eye'},
            'object.transform':{'transform','value','orient_axis','location','orient','moves'},
            'object.transform_apply':{'scale','rotation','location'},
            # Modifiers (2026-12-18): Properties ▸ Modifiers ▸ Add Modifier, its
            # settings typed in the panel, and Apply when the author applied it.
            # They stay live on the part unless the author applied them.
            'object.modifier_add':{'type','name','settings'},
            'object.modifier_set':{'name','settings'},
            'object.modifier_apply':{'name'},
            # Shift+D / Alt+D on a whole part, moved by a typed value (in the
            # source's own axes when orient is LOCAL); Ctrl+J joins parts into this one.
            # with: [{source, object, part}], more parts that are copied and moved in the same go (a set that comes again).
            'object.duplicate':{'source','linked','value','orient','with'},
            'object.join':{'parts'},
            'object.apply_all':{'parts'},      # Object ▸ Convert ▸ Mesh on this part and these: every modifier applied at once
            # Curves (2026-12-19): Add ▸ Curve ▸ Bezier or Path; in Edit Mode
            # click control points and move them (G) or extrude them (E) by a
            # typed value; Properties ▸ Object Data ▸ Geometry ▸ Bevel Depth and
            # Resolution make the line a round tube; Object ▸ Convert ▸ Mesh.
            'object.curve_add':{'kind','location'},
            'curve.point_move':{'points','extrude','value'},
            'object.curve_settings':{'bevel_depth','bevel_resolution'},
            'object.convert':{'target'}}
CURVE_EDIT_OPS=('curve.point_move',)

MODIFIER_SETTINGS={
    'MIRROR':{'use_axis','use_bisect_axis','use_bisect_flip_axis','mirror_object','use_clip','use_mirror_merge','merge_threshold'},
    'ARRAY':{'count','use_relative_offset','relative_offset_displace','use_constant_offset','constant_offset_displace',
             'use_object_offset','offset_object','use_merge_vertices','merge_threshold','fit_type','fit_length'},
    'BEVEL':{'width','segments','limit_method','angle_limit','affect','profile','offset_type','harden_normals'},
    'SOLIDIFY':{'thickness','offset','use_even_offset','use_rim'},
    'SUBSURF':{'levels','render_levels','subdivision_type'},
    'BOOLEAN':{'operation','object','solver'},
    'SCREW':{'angle','screw_offset','steps','render_steps','axis','use_merge_vertices','iterations'},
    'WELD':{'merge_threshold'},
    'TRIANGULATE':set(),
}
MODIFIER_OBJECTS={'mirror_object','offset_object','object'}   # settings that name another part: {'part': id}

PRIMITIVE_KINDS=('cube','cylinder','uv_sphere','ico_sphere','cone','torus','plane','circle','grid')
PRIMITIVE_PARAMS={'size','radius','depth','vertices','radius1','radius2','segments','ring_count','subdivisions',
                  'major_radius','minor_radius','major_segments','minor_segments','x_subdivisions','y_subdivisions',
                  'fill_type','end_fill_type'}


def _vector3(v):
    return isinstance(v,list) and len(v)==3 and all(_finite(n) and abs(n)<=10000 for n in v)


def _setting_value(v):
    if isinstance(v,bool) or isinstance(v,str) and len(v)<=40:return True
    if _finite(v):return abs(v)<=100000
    if isinstance(v,list) and 1<=len(v)<=3:return all(isinstance(x,bool) or _finite(x) and abs(x)<=100000 for x in v)
    return isinstance(v,dict) and set(v)=={'part'} and isinstance(v['part'],str) and 0<len(v['part'])<=200


def _validate_modifier(args,ident):
    if not isinstance(args['name'],str) or not 0<len(args['name'])<=64:
        raise ValueError(f'Modifier without its name in step {ident}')
    settings=args.get('settings',{})
    if 'type' in args and args['type'] not in MODIFIER_SETTINGS:
        raise ValueError(f'Unsupported modifier in step {ident}')
    allowed=set().union(*MODIFIER_SETTINGS.values()) if 'type' not in args else MODIFIER_SETTINGS[args['type']]
    if not isinstance(settings,dict) or set(settings)-allowed or not all(_setting_value(v) for v in settings.values()):
        raise ValueError(f'Invalid modifier settings in step {ident}')
    if any(isinstance(v,dict) for k,v in settings.items() if k not in MODIFIER_OBJECTS):
        raise ValueError(f'Invalid modifier settings in step {ident}')


def _validate_curve(op,args,ident):
    ok={'object.curve_add':lambda:args['kind'] in ('bezier','path') and _vector3(args['location']),
        'curve.point_move':lambda:(isinstance(args['points'],list) and 1<=len(args['points'])<=64
                                   and all(isinstance(p,list) and len(p)==2 and all(type(x) is int and 0<=x<=10000 for x in p)
                                           for p in args['points'])
                                   and type(args['extrude']) is bool and _vector3(args['value'])),
        'object.curve_settings':lambda:(_finite(args['bevel_depth']) and 0<=args['bevel_depth']<=1000
                                        and type(args['bevel_resolution']) is int and 0<=args['bevel_resolution']<=32),
        'object.convert':lambda:args['target']=='MESH'}[op]
    if not ok():raise ValueError(f'Invalid curve step {ident}')


OBJECT_OPTIONAL={'object.primitive_draw':{'place','eye'},'object.duplicate':{'with'},'object.transform':{'orient','moves'}}     # G Z Z: the part's own axis; S X, S Y, S Z in one step


def _validate_object_step(step,ident):
    op=step.get('operator');args=step.get('args')
    if (op not in OBJECT_OPS or not isinstance(args,dict)
            or not OBJECT_OPS[op]-OBJECT_OPTIONAL.get(op,set())<=set(args)<=OBJECT_OPS[op]):
        raise ValueError(f'Unsupported Object Mode operation in step {ident}')
    if step.get('select')!='none' or not isinstance(step.get('object'),str) or not step['object']:
        raise ValueError(f'Object Mode step {ident} needs its object and no mesh selection')
    if op.startswith('object.modifier_'):
        _validate_modifier(args,ident);return
    if op=='object.duplicate':
        if (not isinstance(args['source'],str) or not args['source'] or type(args['linked']) is not bool
                or not _vector3(args['value']) or args['orient'] not in ('GLOBAL','LOCAL')
                or not all(isinstance(w,dict) and isinstance(w.get('source'),str) and isinstance(w.get('object'),str) and w['object'] for w in args.get('with') or ())):
            raise ValueError(f'Invalid copy in step {ident}')
        return
    if op in ('object.curve_add','curve.point_move','object.curve_settings','object.convert'):
        _validate_curve(op,args,ident);return
    if op in ('object.join','object.apply_all'):
        if not isinstance(args['parts'],list) or not args['parts'] and op=='object.join' or not all(isinstance(x,str) and x for x in args['parts']):
            raise ValueError(f'Invalid join in step {ident}')
        return
    if op!='object.transform_apply' and (not _vector3(args['location']) or ('rotation' in args and not _vector3(args['rotation']))):
        raise ValueError(f'Invalid placement in step {ident}')
    if op=='object.part_add' and (args['kind'] not in ('plane','cube') or not _finite(args['size']) or not 0<args['size']<=10000):
        raise ValueError(f'Invalid new part in step {ident}')
    if op=='object.part_given':_validate_mesh(args,ident)
    if op=='object.primitive_draw':
        wanted={'cylinder':{'vertices','radius','depth'},'cube':{'x','y','z'}}.get(args['kind'])
        if not wanted or not isinstance(args['params'],dict) or set(args['params'])!=wanted or any(not _finite(v) or v<=0 for v in args['params'].values()) \
                or args.get('place','face') not in ('face','push','beside') or not _vector3(args.get('eye',[0,0,1])):
            raise ValueError(f'Invalid drawn shape in step {ident}')
    if op=='object.primitive_add':
        params=args['params']
        if args['kind'] not in PRIMITIVE_KINDS or not isinstance(params,dict) or set(params)-PRIMITIVE_PARAMS or any(
                not (_finite(v) and 0<=v<=10000) and not (isinstance(v,str) and v in ('NOTHING','NGON','TRIFAN'))
                for v in params.values()):
            raise ValueError(f'Invalid new shape in step {ident}')
    if op=='object.transform':
        if (args['transform'] not in ('translate','rotate','resize') or args['orient_axis'] not in ('X','Y','Z')
                or args.get('orient','GLOBAL') not in ('GLOBAL','LOCAL')):
            raise ValueError(f'Invalid transform in step {ident}')
        value=args['value']
        if not (_vector3(value) if args['transform']!='rotate' else _finite(value) and abs(value)<=100):
            raise ValueError(f'Invalid transform value in step {ident}')
        moves=args.get('moves')
        if moves is not None:       # several moves of this kind in a row (user decision 2026-12-23)
            if not isinstance(moves,list) or not 2<=len(moves)<=12:raise ValueError(f'Invalid moves in step {ident}')
            for m in moves:
                if not isinstance(m,dict) or set(m)-{'transform','value','orient_axis','orient'} or m.get('transform')!=args['transform']:
                    raise ValueError(f'Invalid moves in step {ident}')
                _validate_object_step({**step,'args':{**args,**m,'moves':None}},ident)
    if op=='object.transform_apply' and any(type(args[k]) is not bool for k in ('scale','rotation','location')):
        raise ValueError(f'Invalid apply in step {ident}')
    if op=='object.duplicate_linked' and (not isinstance(args['source'],str) or not args['source']):
        raise ValueError(f'Copy without its source in step {ident}')


LEGACY_REQUIRED={'mesh.draw_outline':{'points','start','close'},'mesh.extrude_region_move':{'distance'},'mesh.bevel':{'offset'},'mesh.inset':{'thickness'},
                 'transform.translate':{'value'},'transform.rotate':{'angle'},'transform.resize':{'value'},'mesh.duplicate_move':{'value'},
                 'mesh.subdivide':set(),'mesh.intersect_boolean':{'cutter_center','cutter_size','operation'},
                 'mesh.loopcut_slide':{'factor'}}


def is_legacy_step(step):
    """The original eight hand-wired operations (older lessons, Phone Stand)."""
    op=step.get('operator');args=step.get('args')
    return (op in ALLOWED and isinstance(args,dict) and not set(args)-ALLOWED[op]
            and LEGACY_REQUIRED[op].issubset(args))


def _validate_legacy_args(operator,args,ident):
    if operator=='mesh.draw_outline':
        points=args['points']
        if (not isinstance(points,list) or not 2<=len(points)<=2000 or any(type(args[k]) is not bool for k in ('start','close'))
                or any(not isinstance(p,(list,tuple)) or len(p)!=3 or any(not _finite(n) or abs(n)>10000 for n in p) for p in points)):
            raise ValueError('Invalid outline in '+ident)
        return
    for key,v in args.items():
        if key=='edge_index':continue        # checked below
        if isinstance(v,(list,tuple)):
            if len(v)!=3 or any(not _finite(n) or abs(n)>10000 for n in v):
                raise ValueError(f'Invalid vector for {key}')
        elif isinstance(v,str):
            if not ((key in ('orient_axis','axis') and v in ('X','Y','Z')) or (key=='operation' and v in ('DIFFERENCE','UNION','INTERSECT'))):
                raise ValueError(f'Invalid string parameter {key}')
        elif not _finite(v) or abs(v)>10000:
            raise ValueError(f'Nonfinite or unsupported parameter {key}')
    required={'mesh.extrude_region_move':{'distance'},'mesh.bevel':{'offset'},'mesh.inset':{'thickness'},
              'transform.translate':{'value'},'transform.rotate':{'angle'},'transform.resize':{'value'},'mesh.duplicate_move':{'value'},
              'mesh.subdivide':set(),'mesh.intersect_boolean':{'cutter_center','cutter_size','operation'},
              'mesh.loopcut_slide':{'factor'}}[operator]
    if not required.issubset(args):raise ValueError('Missing required parameters in '+ident)
    if operator=='mesh.loopcut_slide':
        if ('axis' in args)==('edge_index' in args):raise ValueError('Loop cut needs its axis or its edge in '+ident)
        if 'edge_index' in args and (type(args['edge_index']) is not int or not 0<=args['edge_index']<=200000):
            raise ValueError('Invalid loop cut edge in '+ident)
    for key,v in args.items():
        if key in ('value','cutter_center','cutter_size','direction','edge_center') and (not isinstance(v,(list,tuple)) or len(v)!=3):
            raise ValueError('Expected a 3D vector')
        if key not in ('value','cutter_center','cutter_size','direction','edge_center','orient_axis','axis','operation') and not _finite(v):
            raise ValueError('Expected a numeric parameter: '+key)
    if operator=='mesh.intersect_boolean' and (any(n<=0 or n>100 for n in args['cutter_size']) or any(abs(n)>100 for n in args['cutter_center'])):
        raise ValueError('Boolean cutter must have positive bounded dimensions')
    if 'segments' in args and (type(args['segments']) is not int or not 1<=args['segments']<=16):
        raise ValueError('Bevel segments must be 1–16')
    if 'number_cuts' in args and (type(args['number_cuts']) is not int or not 1<=args['number_cuts']<=(32 if 'edge_index' in args else 4)):
        raise ValueError('Too many cuts')
    if operator=='mesh.loopcut_slide' and not -1<=args['factor']<=1:
        raise ValueError('Loop cut slide factor must be -1..1')
    if operator in ('mesh.bevel','mesh.inset') and args[next(iter(required))]<=0:
        raise ValueError('Bevel/inset size must be positive')


_CATALOG=None


def catalog_tools():
    """Blender's own, headless-verified modeling tools (tool_catalog.json)."""
    global _CATALOG
    if _CATALOG is None:
        try:_CATALOG=json.loads(Path(__file__).with_name('tool_catalog.json').read_text(encoding='utf8'))['tools']
        except (OSError,ValueError,KeyError):_CATALOG={}
    return _CATALOG


def validate_catalog_args(operator,args,ident):
    """Check arguments against Blender's own parameter types and ranges."""
    tool=catalog_tools().get(operator)
    if tool is None:raise ValueError(f'Native operator not permitted: {operator}')
    params=tool['params']
    unknown=set(args)-set(params)
    if unknown:raise ValueError(f'Unknown parameter(s) for {operator}: '+', '.join(sorted(unknown)))
    for key,v in args.items():
        spec=params[key];kind=spec['type'];n=spec.get('length')
        values=v if n else [v]
        if n and (not isinstance(v,(list,tuple)) or len(v)!=n):raise ValueError(f'{key} needs {n} values')
        for x in values:
            if kind=='float' and not _finite(x):raise ValueError(f'{key} must be a number')
            if kind=='int' and type(x) is not int:raise ValueError(f'{key} must be an integer')
            if kind=='boolean' and type(x) is not bool:raise ValueError(f'{key} must be true/false')
            if kind in ('float','int') and not spec.get('min',-1e6)-1e-9<=x<=spec.get('max',1e6)+1e-9:
                raise ValueError(f'{key} out of range in {ident}')
            if kind in ('float','int') and abs(x)>10000:raise ValueError(f'{key} too large in {ident}')
        if kind=='enum':
            items=set(spec.get('items',[]))
            chosen=set(v) if spec.get('flag') and isinstance(v,(list,tuple)) else {v}
            if not chosen<=items:raise ValueError(f'{key} must be one of {sorted(items)}')


def validate_decisions(data):
    m=_design_goal_module()
    return m['validate_decisions'](data) if isinstance(m,dict) else m.validate_decisions(data)


def design_decisions(lesson):
    m=_design_goal_module()
    return m['design_decisions'](lesson) if isinstance(m,dict) else m.design_decisions(lesson)


def decision_index(lesson,operation_index):
    m=_design_goal_module()
    return m['decision_index'](lesson,operation_index) if isinstance(m,dict) else m.decision_index(lesson,operation_index)


def decision_narration(lesson,p):
    m=_design_goal_module()
    return m['decision_narration'](lesson,p) if isinstance(m,dict) else m.decision_narration(lesson,p)


def _design_goal_module():
    try:
        from .modules.design_goal import logic
        return logic
    except ImportError:
        import runpy
        return runpy.run_path(str(Path(__file__).with_name('modules') / 'design_goal' / 'logic.py'))


def _orientation_module():
    try:
        from .modules.orientation import content
        return content
    except ImportError:
        import runpy
        return runpy.run_path(str(Path(__file__).with_name('modules') / 'orientation' / 'content.py'))


def validate_compiled(data):
    if not isinstance(data,dict) or data.get('format')!=COMPILED_FORMAT:
        raise ValueError('Not a native Blender compiled walkthrough')
    steps=data.get('steps',[])
    if not isinstance(steps,list) or not steps:
        raise ValueError('Missing compiled operations')
    for step in steps:
        frames=step.get('frames',[])
        low,high=(2,len(step['args']['points'])+3) if step.get('operator')=='mesh.draw_outline' else (3,MAX_FRAMES)      # an outline: one for each corner
        if not isinstance(frames,list) or not low<=len(frames)<=high:
            raise ValueError('Missing native operator sampled geometry')
        for frame in frames:
            if not isinstance(frame,dict):raise ValueError('Invalid frame')
            vs,fs=frame.get('vertices'),frame.get('faces')
            if (not isinstance(vs,list) or not isinstance(fs,list) or len(vs)>60000
                    or len(fs)>60000 or not vs):
                raise ValueError('Invalid native mesh frame')
            if any(not isinstance(v,list) or len(v)!=3 or any(not _finite(n) for n in v) for v in vs):
                raise ValueError('Invalid native mesh positions')
            if any(not isinstance(face,list) or len(face)<3 or len(face)>2000 or
                   any(not isinstance(i,int) or i<0 or i>=len(vs) for i in face) for face in fs):
                raise ValueError('Invalid native mesh topology')
    if 'decisions' in data:validate_decisions(data)
    return data


def read_spec(path):
    path=Path(path)
    if path.stat().st_size>20_000_000:raise ValueError('Spec too large')
    return validate_spec(json.loads(path.read_text(encoding='utf8')))


MAX_COMPILED_BYTES=150_000_000   # a recorded 25-part robot compiles to about 85 MB


def read_compiled(path):
    path=Path(path)
    if path.stat().st_size>MAX_COMPILED_BYTES:raise ValueError('Compiled native lesson too large')
    lesson=validate_compiled(json.loads(path.read_text(encoding='utf8')))
    try:
        from . import timeline
        return timeline.mark_part_switches(lesson)
    except ImportError:       # loaded as a plain file (engine's fallback)
        import runpy
        return runpy.run_path(str(Path(__file__).with_name('timeline.py')))['mark_part_switches'](lesson)


def greeting(lesson):
    m=_orientation_module()
    return m['greeting'](lesson) if isinstance(m,dict) else m.greeting(lesson)


def overview_text(lesson):
    m=_orientation_module()
    f=m['overview_text'] if isinstance(m,dict) else m.overview_text
    return f(lesson, design_decisions)
