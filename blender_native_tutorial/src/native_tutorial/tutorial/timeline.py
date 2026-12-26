"""Playback timing, step grouping and geometry-frame helpers."""
from __future__ import annotations

if __package__:
    from .schema import design_decisions
else:  # Preserve direct runpy use by authoring tools.
    import runpy
    from pathlib import Path
    design_decisions = runpy.run_path(str(Path(__file__).with_name('schema.py')))['design_decisions']


STAGES = (('TOOL',0.00,0.16),('SELECT',0.16,0.32),('OPERATE',0.32,0.79),
          ('PARAMETER',0.79,0.90),('WHY',0.90,1.00))


def turn_unit(lesson,index):
    """(first, last) step indices of the learner's current turn: the tutorial
    content's follow unit when it has one (2026-12-15: chosen by the content,
    not by how the decomposition grouped the operations), else one computed
    feature group (e.g. a boss: add cylinder + Boolean), else the single step."""
    steps=lesson['steps']
    key='follow_unit' if steps[index].get('follow_unit') is not None else 'group'
    group=steps[index].get(key)
    if group is None:return index,index
    first=last=index
    while first>0 and steps[first-1].get(key)==group:first-=1
    while last+1<len(steps) and steps[last+1].get(key)==group:last+=1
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


FEATURE_ANGLE=20.   # degrees: smooth runs such as a cylinder's sides draw no lines


NEW_PART_OPS=('object.primitive_add','object.primitive_draw','object.curve_add','object.part_add','object.duplicate','object.duplicate_linked','object.part_given','object.join')


def mark_part_switches(lesson):
    """In a project, a step on another part than the step before it gets
    step['part_switch'] = {'part', 'lo', 'hi'}: the part to click first and
    where it is (the box of its last shape), so the learner picks the right part
    (design stages put parts' steps side by side, 2026-12-18). Read only by
    the player; the lesson's operations are unchanged."""
    if not lesson.get('project'):return lesson
    last={};prev=None
    for st in lesson.get('steps') or []:
        ob=st.get('object')
        st.pop('part_switch',None)
        if prev is not None and ob!=prev and ob in last and st.get('operator') not in NEW_PART_OPS:
            vs=last[ob]
            st['part_switch']={'part':st.get('part') or ob,'lo':[min(v[i] for v in vs) for i in range(3)],
                               'hi':[max(v[i] for v in vs) for i in range(3)]}
        frames=st.get('frames') or []
        if ob is not None and frames and frames[-1].get('vertices'):last[ob]=frames[-1]['vertices']
        prev=ob
    return lesson


def dashed(points,dash,most=60):
    """Line pairs [a,b,a,b,...] cut into dashes of length `dash` with equal
    gaps (user request 2026-12-18: finished teacher parts as dashed lines).
    Each edge keeps a dash at both ends so corners still read; a long edge
    gets longer dashes rather than more than `most` of them."""
    import numpy as np
    pts=np.asarray(points,dtype=np.float32).reshape(-1,2,3)
    if not len(pts) or dash<=0:return pts.reshape(-1,3)
    a,b=pts[:,0],pts[:,1];d=b-a;length=np.linalg.norm(d,axis=1)
    n=np.clip(np.round((length/dash+1)/2),1,most).astype(np.int64)   # dashes per edge
    edge=np.repeat(np.arange(len(pts)),n)
    k=np.arange(len(edge))-np.repeat(np.cumsum(n)-n,n)                 # dash number on its edge
    step=1/(2*n[edge]-1)                                                # dash and gap share the edge
    t0=(2*k*step)[:,None];t1=((2*k+1)*step)[:,None]
    out=np.empty((len(edge),2,3),dtype=np.float32)
    out[:,0]=a[edge]+d[edge]*t0;out[:,1]=a[edge]+d[edge]*t1
    return out.reshape(-1,3)


def feature_edges(frame,angle=FEATURE_ANGLE):
    """The edges that shape a part: open edges and edges where the faces meet
    at more than `angle` degrees. The many edges along a smooth surface are
    left out so a finished part reads as its shape, not a mesh."""
    import math
    import numpy as np
    verts=np.array(frame['vertices'],dtype=np.float64)
    faces=frame['faces']
    normals=[]
    for face in faces:
        pts=verts[face]
        n=np.cross(pts-pts.mean(axis=0),np.roll(pts,-1,axis=0)-pts.mean(axis=0)).sum(axis=0)
        length=np.linalg.norm(n)
        normals.append(n/length if length>1e-12 else n)
    seen={}
    for f,face in enumerate(faces):
        for a,b in zip(face,face[1:]+face[:1]):
            if a!=b:seen.setdefault((min(a,b),max(a,b)),[]).append(f)
    limit=math.cos(math.radians(angle))
    out=[]
    for (a,b),fs in seen.items():
        if len(fs)!=2 or float(np.dot(normals[fs[0]],normals[fs[1]]))<limit:
            out.extend((frame['vertices'][a],frame['vertices'][b]))
    return out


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
