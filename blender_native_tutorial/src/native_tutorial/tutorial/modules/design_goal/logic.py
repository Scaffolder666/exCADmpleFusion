"""Design-goal grouping and rationale selection; pure lesson logic."""
from pathlib import Path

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
        if d.get('source') not in ('ai-inferred','authored-example','author-written','context-supported','rule-generated'):
            raise ValueError('Design decision needs provenance')
        if 'script' in d:
            # The semantic script validator lives alongside this pure engine.
            _script_validator()(d)
    if flattened!=[step['id'] for step in data['steps']]:
        raise ValueError('Design decisions must partition all native operations in execution order')

def design_decisions(lesson):
    """Public teaching chapters; native operation timeline remains internal."""
    steps=lesson.get('steps',[])
    if not steps:return []
    raw=lesson.get('decisions')
    if raw and not lesson.get('_checked'):        # the player checks a lesson once, when it opens it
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

def _script_validator():
    try:
        from ...runtime.teaching import validate_script
        return validate_script
    except (ImportError, ValueError):
        import runpy
        return runpy.run_path(str(Path(__file__).resolve().parents[2] / 'runtime' / 'teaching.py'))['validate_script']
