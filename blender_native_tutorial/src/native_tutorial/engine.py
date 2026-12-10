"""Pure data/schema + timeline core. No Blender APIs and no CAD algorithms.

Geometry frames are built by native Blender operators in a SEPARATE background
Blender process. Playback only reads these snapshots, without editing the
learner's Scene, Timeline, active native tool or Undo stack.
"""
from __future__ import annotations
import json
import math
from pathlib import Path

FORMAT = 'excadmple.native-ops.v1'
COMPILED_FORMAT = 'excadmple.native-compiled.v1'
ALLOWED = {
    'mesh.extrude_region_move': {'distance'},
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
    'mesh.loopcut_slide': {'number_cuts','axis','factor'},
}
SELECTORS = {'keep', 'linked', 'loose_parts', 'rear_top_face', 'front_top_face', 'highest_edges', 'all_faces', 'all_verts', 'all_edges', 'top_face', 'bottom_face', 'front_face', 'back_face', 'left_face', 'right_face'}
STAGES = (('TOOL',0.00,0.16),('SELECT',0.16,0.32),('OPERATE',0.32,0.79),
          ('PARAMETER',0.79,0.90),('WHY',0.90,1.00))
MAX_STEPS=80
MAX_FRAMES=28


def valid_selector(select):
    """A named selector, or {'edges_on': [[p0, p1], ...]}: the mesh edges lying
    on these exact segments (computed from the source B-rep)."""
    if isinstance(select,str):return select in SELECTORS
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
    if not isinstance(base,dict) or base.get('kind') not in ('phone_stand','cube','plane','mesh'):
        raise ValueError('Unsupported lesson starting geometry')
    if base['kind']=='mesh':
        vs,fs=base.get('vertices'),base.get('faces')
        if not isinstance(vs,list) or not 3<=len(vs)<=12000 or not isinstance(fs,list) or not 1<=len(fs)<=12000:
            raise ValueError('Starting mesh needs 3–12000 vertices and 1–12000 faces')
        if any(not isinstance(v,list) or len(v)!=3 or any(not _finite(n) or abs(n)>10000 for n in v) for v in vs):
            raise ValueError('Invalid starting mesh vertices')
        if any(not isinstance(f,list) or not 3<=len(f)<=2000 or len(set(f))!=len(f) or any(type(i)!=int or not 0<=i<len(vs) for i in f) for f in fs):
            raise ValueError('Invalid starting mesh faces')
    steps=data.get('steps')
    if not isinstance(steps,list) or not 1<=len(steps)<=MAX_STEPS:
        raise ValueError('Lesson requires 1–80 authored native operations')
    identifiers=set()
    for i,step in enumerate(steps):
        if not isinstance(step,dict): raise ValueError('Step must be an object')
        ident=step.get('id')
        if not isinstance(ident,str) or not ident or ident in identifiers:
            raise ValueError('Nonempty unique step IDs required')
        identifiers.add(ident)
        operator=step.get('operator')
        if not valid_selector(step.get('select')):
            raise ValueError(f'Invalid geometric selection in step {ident}')
        if step.get('mode')!='EDIT_MESH':
            raise ValueError('MVP supports genuine native mesh-edit operators only')
        args=step.get('args')
        if not isinstance(args,dict):raise ValueError('Unsupported native Blender operator arguments')
        if is_legacy_step(step):_validate_legacy_args(operator,args,ident)
        else:validate_catalog_args(operator,args,ident)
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


LEGACY_REQUIRED={'mesh.extrude_region_move':{'distance'},'mesh.bevel':{'offset'},'mesh.inset':{'thickness'},
                 'transform.translate':{'value'},'transform.rotate':{'angle'},'transform.resize':{'value'},'mesh.duplicate_move':{'value'},
                 'mesh.subdivide':set(),'mesh.intersect_boolean':{'cutter_center','cutter_size','operation'},
                 'mesh.loopcut_slide':{'axis','factor'}}


def is_legacy_step(step):
    """The original eight hand-wired operations (older lessons, Phone Stand)."""
    op=step.get('operator');args=step.get('args')
    return (op in ALLOWED and isinstance(args,dict) and not set(args)-ALLOWED[op]
            and LEGACY_REQUIRED[op].issubset(args))


def _validate_legacy_args(operator,args,ident):
    for key,v in args.items():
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
              'mesh.loopcut_slide':{'axis','factor'}}[operator]
    if not required.issubset(args):raise ValueError('Missing required parameters in '+ident)
    for key,v in args.items():
        if key in ('value','cutter_center','cutter_size') and (not isinstance(v,(list,tuple)) or len(v)!=3):
            raise ValueError('Expected a 3D vector')
        if key not in ('value','cutter_center','cutter_size','orient_axis','axis','operation') and not _finite(v):
            raise ValueError('Expected a numeric parameter: '+key)
    if operator=='mesh.intersect_boolean' and (any(n<=0 or n>100 for n in args['cutter_size']) or any(abs(n)>100 for n in args['cutter_center'])):
        raise ValueError('Boolean cutter must have positive bounded dimensions')
    if 'segments' in args and (type(args['segments']) is not int or not 1<=args['segments']<=16):
        raise ValueError('Bevel segments must be 1–16')
    if 'number_cuts' in args and (type(args['number_cuts']) is not int or not 1<=args['number_cuts']<=4):
        raise ValueError('Subdivide cuts must be 1–4')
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
    decisions=data.get('decisions')
    if not isinstance(decisions,list) or not 1<=len(decisions)<=len(data['steps']):
        raise ValueError('Expected ordered design decisions')
    flattened=[];seen=set()
    for d in decisions:
        if not isinstance(d,dict):raise ValueError('Invalid design decision')
        ident=d.get('id')
        if not isinstance(ident,str) or not ident or ident in seen:raise ValueError('Unique design decision IDs required')
        seen.add(ident)
        for key,limit in [('title',120),('reasoning',1800)]:
            if not isinstance(d.get(key),str) or not d[key].strip() or len(d[key])>limit:
                raise ValueError('Invalid decision '+key)
        ids=d.get('step_ids')
        if not isinstance(ids,list) or not ids or any(not isinstance(i,str) for i in ids):
            raise ValueError('Each decision needs an ordered operation list')
        flattened.extend(ids)
        if d.get('source') not in ('ai-inferred','authored-example','author-written','context-supported'):
            raise ValueError('Design decision needs provenance')
        if 'script' in d:
            # The semantic script validator lives alongside this pure engine.
            try:
                from .teaching import validate_script
            except ImportError:
                import runpy
                validate_script=runpy.run_path(str(Path(__file__).with_name('teaching.py')))['validate_script']
            validate_script(d)
    if flattened!=[step['id'] for step in data['steps']]:
        raise ValueError('Design decisions must partition all native operations in execution order')


def design_decisions(lesson):
    """Public teaching chapters; native operation timeline remains internal."""
    steps=lesson.get('steps',[])
    if not steps:return []
    raw=lesson.get('decisions')
    if raw:
        try:validate_decisions(lesson)
        except ValueError:raw=None
    if not raw:
        # Older saved lessons remain playable without pretending to recover intent.
        raw=[{'id':step['id'],'title':step.get('title','Design decision'),
              'reasoning':step.get('why') or 'No design rationale supplied in this earlier tutorial.',
              'source':step.get('why_source','ai-inferred'),'step_ids':[step['id']]}
             for step in steps]
    index={step['id']:i for i,step in enumerate(steps)}
    return [dict(d,start=index[d['step_ids'][0]],end=index[d['step_ids'][-1]]) for d in raw]


def decision_index(lesson,operation_index):
    return next((i for i,d in enumerate(design_decisions(lesson)) if d['start']<=operation_index<=d['end']),0)


def decision_narration(lesson,p):
    """Introduce design reasoning before the first operation of a chapter."""
    decisions=design_decisions(lesson)
    if not decisions or p['stage']!='TOOL':return ''
    d=decisions[decision_index(lesson,p['index'])]
    return d['reasoning'] if p['index']==d['start'] else ''


def validate_compiled(data):
    if not isinstance(data,dict) or data.get('format')!=COMPILED_FORMAT:
        raise ValueError('Not a native Blender compiled walkthrough')
    steps=data.get('steps',[])
    if not isinstance(steps,list) or not 1<=len(steps)<=MAX_STEPS:
        raise ValueError('Missing compiled operations')
    for step in steps:
        frames=step.get('frames',[])
        if not isinstance(frames,list) or not 3<=len(frames)<=MAX_FRAMES:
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


def turn_unit(lesson,index):
    """(first, last) step indices of the learner's current turn: one computed
    feature group (e.g. a boss: add cylinder + Boolean), else the single step."""
    steps=lesson['steps']
    group=steps[index].get('group')
    if group is None:return index,index
    first=last=index
    while first>0 and steps[first-1].get('group')==group:first-=1
    while last+1<len(steps) and steps[last+1].get('group')==group:last+=1
    return first,last


FOLLOW_LEVELS=('STEP','FEATURE','CHAPTER')


def turn_bounds(lesson,index,level='FEATURE'):
    """(first, last) steps the teacher demonstrates before the learner's turn.
    STEP: one operation (a run of Shift+D copies: the first alone, the rest
    together). FEATURE: one feature group. CHAPTER: one design decision."""
    steps=lesson['steps']
    if level=='CHAPTER':
        for d in design_decisions(lesson):
            if d['start']<=index<=d['end']:return d['start'],d['end']
    if level=='STEP':
        dup=lambda i:0<=i<len(steps) and steps[i].get('operator')=='mesh.duplicate_move'
        if dup(index) and dup(index-1):
            first=last=index
            while dup(first-1) and dup(first-2):first-=1
            while dup(last+1):last+=1
            return first,last
        return index,index
    return turn_unit(lesson,index)


def turn_end(lesson,last):
    """Timeline time at which the turn ending with step `last` is demonstrated."""
    return step_start(lesson,last)+float(lesson['steps'][last].get('duration',10))


def total_seconds(lesson):
    return sum(float(s.get('duration',10)) for s in lesson['steps'])


def position(lesson, seconds):
    """Find a step and visual stage from a timeline time, including reverse seek."""
    steps=lesson['steps']
    total=total_seconds(lesson)
    seconds=max(0.0,min(float(seconds),total))
    at=0.0
    for i,step in enumerate(steps):
        d=float(step.get('duration',10))
        if seconds<at+d or i==len(steps)-1:
            f=max(0.0,min(1.0,(seconds-at)/d))
            stage=next((name for name,lo,hi in STAGES if lo<=f<hi),'WHY')
            op_fraction=max(0,min(1,(f-.32)/(.79-.32)))
            frames=step['frames']
            sample=round(op_fraction*(len(frames)-1)) if f>=.32 else 0
            if f>=.79:sample=len(frames)-1
            return {'index':i,'step':step,'fraction':f,'stage':stage,'sample':sample,
                    'frame':frames[sample], 'local_seconds':seconds-at,
                    'step_start':at,'elapsed':seconds, 'total':total}
        at+=d
    raise AssertionError('no steps')


def step_start(lesson,index):
    return sum(float(s.get('duration',10)) for s in lesson['steps'][:index])


def selected_centroid(frame):
    vertices=frame['vertices']
    selected=frame.get('selected_faces',[])
    coords=[vertices[i] for face_id in selected
            if isinstance(face_id,int) and 0<=face_id<len(frame['faces'])
            for i in frame['faces'][face_id]]
    if not coords and frame.get('target'):
        return list(frame['target'])
    if not coords:coords=vertices
    return [sum(v[i] for v in coords)/len(coords) for i in range(3)]


def triangles(frame):
    """Triangulate a native mesh snapshot for GPU, preserving selected faces."""
    vertices=frame['vertices']; regular=[]; highlighted=[]; edges=set()
    selected=set(frame.get('selected_faces',[]))
    # Native Blender's loop triangulation handles bevel ngons correctly;
    # fan triangulation is only a compatibility fallback.
    native_tris=frame.get('triangles')
    if native_tris is not None and len(frame.get('triangle_faces',[]))==len(native_tris):
        for tri,face_id in zip(native_tris,frame['triangle_faces']):
            dest=highlighted if face_id in selected else regular
            dest.extend(vertices[i] for i in tri)
    else:
        for face_id,face in enumerate(frame['faces']):
            dest=highlighted if face_id in selected else regular
            for j in range(1,len(face)-1):
                dest.extend([vertices[face[0]], vertices[face[j]], vertices[face[j+1]]])
    for face in frame['faces']:
        for a,b in zip(face,face[1:]+face[:1]):
            if a!=b:edges.add(tuple(sorted((a,b))))
    return regular,highlighted,[point for a,b in sorted(edges) for point in (vertices[a],vertices[b])]


def read_spec(path):
    path=Path(path)
    if path.stat().st_size>2_000_000:raise ValueError('Spec too large')
    return validate_spec(json.loads(path.read_text(encoding='utf8')))


def read_compiled(path):
    path=Path(path)
    if path.stat().st_size>50_000_000:raise ValueError('Compiled native lesson too large')
    return validate_compiled(json.loads(path.read_text(encoding='utf8')))

def narration(step,stage):
    """Single source of truth for teacher speech and the persistent transcript."""
    tool=step.get('tool') or 'Native Blender operation'
    selection=step.get('select','geometry').replace('_',' ')
    args=', '.join(f"{k.replace('_',' ')}: {v}" for k,v in step.get('args',{}).items())
    routine=step.get('teaching',{}).get('emphasis')=='routine'
    if routine and stage in ('TOOL','SELECT','PARAMETER'):
        # Routine actions do not need a repetitive spoken explanation.
        return ''
    return {
        'TOOL':tool+'. '+(step.get('tool_why') or 'Choose this Blender tool.'),
        'SELECT':step.get('selection_why') or ('Select the '+selection+'.'),
        'OPERATE':step.get('how') or ('Execute '+tool+'.'),
        'PARAMETER':('Parameters: '+args+'.') if args else '',
        'WHY':step.get('why') or '',
    }.get(stage,'')


def advance_with_voice(lesson,elapsed,delta,voice_pending=False):
    """Nominal timeline advances only as far as the current phase boundary.

    A live speech process owns the gate; no word-count prediction or blocking
    sleep. The next phase starts on the next timer tick after both tracks end.
    """
    p=position(lesson,elapsed)
    duration=float(p['step'].get('duration',10))
    hi=next(hi for name,lo,hi in STAGES if name==p['stage'])
    boundary=min(p['total'],p['step_start']+duration*hi)
    proposed=elapsed+max(0,delta)
    if proposed<boundary:return proposed
    if voice_pending:return max(elapsed,boundary-min(.0001,duration*.00001))
    return min(p['total'],boundary+min(.0001,duration*.00001))


def greeting(lesson):
    """A spoken welcome before the overview (user feedback 2026-12-10: the
    start was too sudden; open like a person: "Hi everyone! Today, let's
    design a phone stand.")."""
    name=str(lesson.get('title') or 'model').strip().lower()
    return 'Hi everyone! Today, let’s design '+('an ' if name[:1] in 'aeiou' else 'a ')+name+'.'


def overview_text(lesson):
    if lesson.get('overview'):return greeting(lesson)+' '+lesson['overview']
    description=lesson.get('description') or ('This is '+lesson.get('title','the reconstructed model')+'.')
    goals=[d['title'].rstrip('.') for d in design_decisions(lesson)]
    return greeting(lesson)+' '+description+(' We will explore these design goals: '+'; '.join(goals)+'.' if goals else '')
