"""What the player's panel shows of a lesson made of parts: chapter -> section -> part -> tools
(user decision 2026-12-25: the same signs as in the Studio). Pure logic; no Blender API."""
import re

from . import clips

WORDS={'object.transform_apply':None,'object.modifier_apply':'Apply','object.apply_all':'Apply','object.modifier_add':'Modifier','object.modifier_set':'Modifier',
       'mesh.edge_face_add':'Fill','mesh.normals_make_consistent':'Outside','mesh.draw_outline':'Outline','object.apply_all':'Convert'}      # Blender's own names are long, and pushed the part's name out


SHORT={'cyl':'cylinder','ctr':'centre','cbore':'counterbore','cntr':'centre','cntrbore':'counterbore'}      # a modeler's short names
ORDER=('','','second','third','fourth','fifth','sixth','seventh','eighth','ninth')


def plain(name):
    """'MountHoles.001' -> 'Mount holes', 'CylHole2' -> 'Second cylinder hole'."""
    text=re.sub(r'\.\d{3}$','',str(name or '')).replace('_',' ')
    text=re.sub(r'(?<=[a-z])(?=[A-Z0-9])|(?<=[A-Z])(?=[A-Z][a-z])',' ',text).split()
    text=[SHORT.get(w.lower(),w) for w in text]
    if len(text)>1 and len(text[-1])==1 and text[-1] in '23456789' and text[-2].isalpha() and len(text[-2])>2:text=[ORDER[int(text[-1])]]+text[:-1]
    return ' '.join(w[0].upper()+w[1:] if i==0 else w if w.isupper() and len(w)>1 else w.lower() for i,w in enumerate(text))[:60]


def sentence(title):
    """'Pistons and Cylinders' -> 'Pistons and cylinders', like every other heading; 'V8 ECU' stays."""
    return re.sub(r' [A-Z](?=[a-z]+\b)',lambda m:m.group().lower(),str(title))


def tool_of(lesson,index):
    """(icon, word) of a step's tool; None for a step that only tidies up (Apply Scale)."""
    step=lesson['steps'][index];icon=clips.icon(lesson,index);operator=str(step.get('operator'))
    if operator in WORDS and WORDS[operator] is None:return None
    if icon and icon.endswith('_modifier'):return icon,('Modifier' if icon=='modifier_modifier' else icon[:-9].title())
    if operator in WORDS and not operator.startswith('object.modifier'):return icon,WORDS[operator]
    word=str(step.get('tool') or operator.split('.')[-1].replace('_',' ').title()).split(' (')[0]
    return icon,(word[4:] if word.startswith('Add ') else word).split(' ')[0] if icon else word


def _parts(lesson,first,last):
    """The parts made in steps first..last, one row each time the work moves on to another part."""
    rows=[];callouts=clips.callouts(lesson)
    for i in range(first,last+1):
        step=lesson['steps'][i];name=plain(step.get('part') or step.get('object')) or str(step.get('title') or 'Step')
        if not rows or rows[-1]['name']!=name:rows.append({'name':name,'object':step.get('object'),'first':i,'last':i,'tools':[]})
        row=rows[-1];row['last']=i;tool=tool_of(lesson,i)
        if row['tools'] and tool==(row['tools'][-1]['icon'],row['tools'][-1]['word']):row['tools'][-1]['last']=i
        elif tool:row['tools'].append({'icon':tool[0],'word':tool[1],'first':i,'last':i})
        else:
            for t in [t for t in row['tools'] if not t.get('callout')][-1:]:t['last']=i
        if i in callouts:row['tools'].append({'icon':'callout','word':'Callout','first':i,'last':i,'callout':True})     # it plays after its step
    for k,row in enumerate(rows):          # the same part again: its name alone would look like a repeat (as in the Studio)
        if any(r['object']==row['object'] for r in rows[:k]):
            row['name']=('Cut the ' if {t['word'] for t in row['tools'] if not t.get('callout')}=={'Boolean'} else 'Finish the ')+(row['name'] if row['name'][:2].isupper() else row['name'][0].lower()+row['name'][1:])
    return rows


def copy_now(part,now):
    """(which copy, of how many, its tools) while a part is copied again and again; the tools before the first copy go without a
    number. None for a part with fewer than two copies (user decision 2027-01-01: the panel shows one at a time)."""
    starts=part.get('copies') or ()
    if len(starts)<2:return None
    n=sum(s<=now for s in starts);first=starts[n-1] if n else part['first'];last=starts[n]-1 if n<len(starts) else part['last']
    return n,len(starts),[dict(t,first=max(first,t['first'])) for t in part['tools'] if t['first']<=last and t['last']>=first]


def _copies(lesson,first,last):
    return [i for i in range(first,last+1) if lesson['steps'][i].get('operator')=='object.duplicate']


def _modules(lesson,first,last,index):
    """A lesson that comes with modules: one row for each, by its own name (user decision 2026-12-31)."""
    rows=[]
    for m in lesson['modules']:
        a,b=index.get(m['step_ids'][0]),index.get(m['step_ids'][-1])
        if a is None or b is None or a<first or b>last:continue
        rows.append({'name':m['title'],'object':m['parts'][0],'first':a,'last':b,'tools':[t for p in _parts(lesson,a,b) for t in p['tools']]})
    return rows


def build(lesson,chapters,start,total):
    """The outline of a whole lesson. chapters: engine.design_decisions; start(i): when step i begins."""
    marked={**clips.by_step(lesson),**clips.callouts(lesson)};index={s.get('id'):i for i,s in enumerate(lesson['steps'])};out=[]
    for c in chapters:
        spans=[(str(x.get('title') or 'Section'),index[x['step_ids'][0]],index[x['step_ids'][-1]]) for x in c.get('sections') or ()
               if x.get('step_ids') and x['step_ids'][0] in index and x['step_ids'][-1] in index]
        rows=_modules(lesson,c['start'],c['end'],index) if lesson.get('modules') else []
        if rows:sections=[{'title':'','first':c['start'],'last':c['end'],'parts':rows}]
        else:sections=[{'title':t,'first':a,'last':b,'parts':_parts(lesson,a,b)} for t,a,b in spans or [('',c['start'],c['end'])]]
        for p in (p for s in sections for p in s['parts']):p['copies']=_copies(lesson,p['first'],p['last'])
        out.append({'title':sentence(c.get('title') or 'Chapter'),'first':c['start'],'last':c['end'],'sections':sections,
                    'from':start(c['start'])/total,'to':(start(c['end']+1) if c['end']+1<len(lesson['steps']) else total)/total})
    return {'chapters':out,'marks':sorted(start(i)/total for i in marked)}


def progress(outline,now,done,seconds):
    """Marks what is done ('state'), how much of each chapter ('progress'), and where to go on in it ('resume').
    done: the steps that were played or made."""
    def state(item):
        if item['first']<=now<=item['last']:return 'now'
        return 'done' if all(i in done for i in range(item['first'],item['last']+1)) else 'next'
    for c in outline['chapters']:
        steps=range(c['first'],c['last']+1);made=sum(i in done for i in steps)
        c.update(progress=made/len(steps),done=made==len(steps),minutes=(c['to']-c['from'])*seconds/60,resume=c['first'])
        for s in c['sections']:
            s['state']=state(s)
            for p in s['parts']:
                p['state']=state(p)
                for t in p['tools']:t['state']=state(t)
                p['copy']=copy_now(p,now) if p['state']=='now' else None
        if 0<made<len(steps):         # the first part that is not finished
            c['resume']=next(p['first'] for s in c['sections'] for p in s['parts'] if any(i not in done for i in range(p['first'],p['last']+1)))
    return outline
