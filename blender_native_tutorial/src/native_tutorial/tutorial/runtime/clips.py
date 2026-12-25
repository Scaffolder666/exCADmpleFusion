"""Clips: short teacher moments the author put in before a step in the Studio
(user decision 2026-12-25). An exported lesson carries them as

    lesson['emphasis'] = {recorded action: {'mode'|'view'|'tool': {'say', 'sec', ...}}}

A view clip also has the camera: d (direction from the part to the eye), k (distance)
and o (target), the last two in radii of the part. Pure logic; no Blender API."""
import math

ORDER=('mode','view','tool')
STUDIO_FOV=math.radians(35)      # the Studio's camera, top to bottom


def _numbers(v,n):
    return isinstance(v,(list,tuple)) and len(v)==n and all(isinstance(x,(int,float)) and math.isfinite(x) for x in v)


def _clip(kind,value):
    if not isinstance(value,dict):return None
    say=' '.join(str(value.get('say') or '').split())[:300]
    if not say:return None
    try:sec=max(2.,min(20.,float(value.get('sec') or 5)))
    except (TypeError,ValueError):sec=5.
    clip={'kind':kind,'say':say,'sec':sec}
    if kind=='view' and value.get('d') is not None:      # without a camera: only the words, at the usual framing
        if not (_numbers(value.get('d'),3) and _numbers(value.get('o'),3) and _numbers([value.get('k')],1)):return None
        if value['k']<=0 or math.hypot(*value['d'])<1e-6:return None
        clip.update(d=tuple(value['d']),o=tuple(value['o']),k=float(value['k']))
    return clip


def by_step(lesson):
    """{step index: [clip, ...]}. One recorded action can be several steps: its clips come before the first
    of them; a saved modifier ('mod:PART:NAME') is its last change, as for the author's texts."""
    marks=lesson.get('emphasis')
    if not isinstance(marks,dict):return {}
    first,modifier={},{}
    for i,step in enumerate(lesson['steps']):
        if step.get('rec') is not None:first.setdefault(str(step['rec']),i)
        if step.get('operator')=='object.modifier_set':
            modifier['mod:%s:%s'%(step.get('part'),(step.get('args') or {}).get('name'))]=i
    out={}
    for key,kinds in marks.items():
        i=first.get(str(key),modifier.get(str(key)))
        if i is None or not isinstance(kinds,dict):continue
        clips=[c for c in (_clip(kind,kinds.get(kind)) for kind in ORDER) if c]
        if clips:out[i]=clips
    return out


def tool_progress(q):
    """How far the step's own motion is while its tool is explained: it waits, runs once, is taken back."""
    return 0. if q<.2 else (q-.2)/.35 if q<.55 else 1. if q<.8 else 0.


def view(clip,step,lens,width,height):
    """(target, view distance, direction to the eye) of a view clip, showing the part as large as in the Studio."""
    vs=[v for f in (step['frames'][0],step['frames'][-1]) for v in f['vertices']]
    lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)]
    r=math.dist(lo,hi)/2 or 1.
    target=tuple((lo[i]+hi[i])/2+clip['o'][i]*r for i in range(3))
    # Blender's viewport shows 36/lens of the distance on each side of its longer edge.
    half=36./max(1.,lens)*height/max(width,height,1)
    n=math.hypot(*clip['d'])
    return target,clip['k']*r*math.tan(STUDIO_FOV/2)/max(half,1e-6),tuple(x/n for x in clip['d'])
