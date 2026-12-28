"""Local Tutorial Library. Model/context belong to the user, not the add-on."""
import json
import shutil
import uuid
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[2]
DEMO='demo-phone-stand'

def root():
    p=Path(bpy.utils.user_resource('CONFIG'))/'excadmple'/'tutorial_library'
    p.mkdir(parents=True,exist_ok=True)
    return p

def read():
    p=root()/'library.json'
    if not p.exists():return []
    result=json.loads(p.read_text(encoding='utf8'))
    if not isinstance(result,list):raise ValueError('Invalid library index')
    return result

def write(entries):
    p=root()/'library.json'
    temporary=p.with_suffix('.tmp')
    temporary.write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf8')
    temporary.replace(p)

def entries():
    """The learner's own lessons; no examples on the first screen (user decision 2026-12-28)."""
    return read()

def _demo():
    return {'id':DEMO,'title':'Phone stand','status':'ready','kind':'example',
          'context':'Authored demo tutorial','lesson':str(ROOT/'tutorial'/'content'/'phone_stand'/'lesson.json')}

def get(ident):
    return next((e for e in entries() if e['id']==ident),_demo() if ident==DEMO else None)     # the demo: for the tests only

def add_file(path):
    p=Path(path).expanduser().resolve()
    if not p.is_file():raise ValueError('File not found: '+p.name)
    if p.suffix.lower()!='.json':
        from ..generation.model_readers import check_upload
        check_upload(p)
    if p.stat().st_size>100_000_000:raise ValueError('File exceeds 100 MB prototype limit.')
    is_lesson=p.suffix.lower()=='.json'
    if is_lesson:
        from .. import engine
        from .. import load_tutorial
        lesson=load_tutorial(p,engine.read_spec)['lesson']
        data=p.read_bytes();records=read()
        same=next((e for e in records if e.get('kind')=='lesson' and e.get('lesson') and Path(e['lesson']).is_file() and Path(e['lesson']).read_bytes()==data),None)
        if same:                         # opened before: the same picture, and on from where the learner was
            records.remove(same);write([same]+records);return same
    elif p.suffix.lower() in ('.step','.stp'):
        with p.open('rb') as f:header=f.read(4096).upper()
        if b'ISO-10303-21' not in header:
            raise ValueError('Not a STEP Part 21 exchange file.')
    ident=uuid.uuid4().hex
    directory=root()/ident
    directory.mkdir()
    destination=directory/('lesson.json' if is_lesson else 'source'+p.suffix.lower())
    shutil.copy2(p,destination)
    e={'id':ident,'title':lesson.get('title',p.stem) if is_lesson else p.stem,
       'kind':'lesson' if is_lesson else 'step',
       'context':'','status':'ready' if is_lesson else 'model imported',
       'lesson':str(destination) if is_lesson else None,
       'source':None if is_lesson else str(destination),
       'original_filename':p.name}
    records=read()
    records.insert(0,e)
    write(records)
    return e

def update(ident,**changes):
    records=read()
    for e in records:
        if e['id']==ident:
            e.update(changes)
            write(records)
            return e
    raise ValueError('Select an editable library item.')


def progress(ident):
    """Numbers of the steps the learner has been through in this tutorial."""
    try:values=json.loads((root()/'progress.json').read_text(encoding='utf8')).get(ident,[])
    except (OSError,ValueError,AttributeError):return []
    return [v for v in values if type(v) is int and v>=0] if isinstance(values,list) else []


def save_progress(ident,steps):
    p=root()/'progress.json'
    try:data=json.loads(p.read_text(encoding='utf8'))
    except (OSError,ValueError):data={}
    if not isinstance(data,dict):data={}
    data[ident]=list(steps)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data),encoding='utf8');tmp.replace(p)


def guide_seen(ident):
    """Save acknowledged guidance per tutorial, including the built-in demo."""
    p=root()/'guidance.json'
    if not p.exists():return []
    try:
        data=json.loads(p.read_text(encoding='utf8'))
        values=data.get(ident,[])
        return [v for v in values if isinstance(v,str)] if isinstance(values,list) else []
    except (OSError,ValueError,AttributeError):return []

def guide_ack(ident,key):
    p=root()/'guidance.json'
    try:data=json.loads(p.read_text(encoding='utf8')) if p.exists() else {}
    except (OSError,ValueError):data={}
    if not isinstance(data,dict):data={}
    seen=set(guide_seen(ident));seen.add(key)
    data[ident]=sorted(seen)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2),encoding='utf8')
    tmp.replace(p)
