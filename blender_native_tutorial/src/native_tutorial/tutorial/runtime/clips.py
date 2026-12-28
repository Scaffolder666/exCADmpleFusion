"""Clips: short teacher moments the author put in before a step in the Studio
(user decision 2026-12-25). An exported lesson carries them as

    lesson['emphasis'] = {recorded action: {'mode'|'tool': {'say', 'sec'}}}

The view is not one of them (user decision 2026-12-28): the player always goes to the best one
by itself, and a view in an older lesson is left out. Pure logic; no Blender API."""

DRAWS='This tool draws a shape right where you need it.'
ORDER=('mode','tool')


def _clip(kind,value):
    if not isinstance(value,dict):return None
    say=' '.join(str(value.get('say') or '').split())[:300]
    if not say:return None
    try:sec=max(2.,min(20.,float(value.get('sec') or 5)))
    except (TypeError,ValueError):sec=5.
    return {'kind':kind,'say':say,'sec':sec}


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
        if lesson['steps'][i].get('operator')=='object.primitive_draw':       # the Studio's words are for the Add menu
            clips=[dict(c,say=DRAWS) if c['kind']=='tool' and c['say'].startswith('Start with a simple') else c for c in clips]
        if clips:out[i]=clips
    return out


# Blender's own icon for a step's tool, as in the Studio: (start of the tool's name, file in visuals/icons)
ICONS=(('Scale','scale'),('Rotate','rotate'),('Move','move'),('Shrink/Fatten','fatten'),('Inset','inset'),('Extrude','extrude'),
       ('Bevel Depth','curve'),('Bevel','bevel'),('Loop Cut','loop_cut'),('Spin','spin'),('Duplicate','duplicate'),('Delete','delete'),
       ('Add Cube','cube'),('Add Cylinder','cylinder'),('Add Cone','cone'),('Add Circle','circle'),('Add UV Sphere','sphere'),
       ('Add Ico Sphere','sphere'),('Add Torus','torus'),('Add Plane','plane'),('Add Grid','grid'),('Add Path','curve'),('Add Bézier','curve'))
MODIFIERS=('boolean','array','mirror','bevel','solidify','subsurf')


def icon(lesson,index):
    """The icon's name, or None where Blender has none."""
    step=lesson['steps'][index]
    if str(step.get('operator')).startswith('object.modifier'):
        name=(step.get('args') or {}).get('name')
        kinds=[(s.get('args') or {}).get('type') for s in lesson['steps'][:index+1] if s.get('operator')=='object.modifier_add'
               and s.get('object')==step.get('object') and (s.get('args') or {}).get('name')==name]
        kind=str(kinds[-1] if kinds else '').lower()
        return (kind if kind in MODIFIERS else 'modifier')+'_modifier'
    return next((file for start,file in ICONS if str(step.get('tool') or '').startswith(start)),None)


def tool_progress(q):
    """How far the step's own motion is while its tool is explained: it waits, runs once, is taken back."""
    return 0. if q<.2 else (q-.2)/.35 if q<.55 else 1. if q<.8 else 0.
