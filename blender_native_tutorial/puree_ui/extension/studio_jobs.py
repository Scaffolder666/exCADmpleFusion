"""Main-thread lifecycle for isolated local analysis and AI draft requests."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import bpy
from . import studio_store as store

ROOT=Path(__file__).resolve().parent
jobs={}

def start(entry,generate=False):
    ident=entry['id']
    if ident in jobs:raise RuntimeError('This model is already being processed.')
    source=entry.get('source')
    if not source:raise ValueError('Select a STEP model first.')
    folder=Path(source).parent
    python=os.environ.get('EXCAM_STEP_PYTHON') or next((str(p) for p in (Path.home()/'.excam-step/bin/python',Path('/Library/Frameworks/Python.framework/Versions/3.13/bin/python3')) if p.is_file()),None) or shutil.which('python3')
    if not python:raise RuntimeError('Configure EXCAM_STEP_PYTHON with a Python environment containing CadQuery.')
    (folder/'context.txt').write_text(entry.get('context',''),encoding='utf8')
    (folder/'result.json').unlink(missing_ok=True)
    if generate:(folder/'candidate.json').unlink(missing_ok=True)
    args=[python,str(ROOT/'step_worker.py'),'--source',source,'--directory',str(folder)]
    if generate:args.append('--generate')
    log=(folder/'worker.log').open('w',encoding='utf8')
    try:proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
    except Exception:
        log.close()
        raise
    jobs[ident]=(proc,log,folder)
    store.update(ident,status='generating' if generate else 'analyzing')
    if not bpy.app.timers.is_registered(poll):bpy.app.timers.register(poll,first_interval=.4)

def poll():
    for ident,(proc,log,folder) in list(jobs.items()):
        if proc.poll() is None:continue
        log.close()
        del jobs[ident]
        try:
            result=json.loads((folder/'result.json').read_text(encoding='utf8'))
        except Exception:
            result={'status':'error','message':'STEP worker did not finish. Check worker.log and EXCAM_STEP_PYTHON.'}
        if (folder/'geometry.json').exists():
            result['geometry']=str(folder/'geometry.json')
        if (folder/'preview.svg').exists():
            result['thumbnail_path']=str(folder/'preview.svg')
        if (folder/'reference.json').exists():
            result['reference']=str(folder/'reference.json')
        if (folder/'candidate.json').exists() and result.get('status')=='draft':
            try:
                from .native_tutorial.engine import read_spec
                read_spec(folder/'candidate.json')
                result['lesson']=str(folder/'candidate.json')
                result['status']='candidate'
                result['message']='Candidate passes schema validation; playback compiles native operations. Target geometry is not verified.'
            except Exception as exc:
                result['message']='Draft is not playable: '+str(exc)
        if (folder/'draft.json').exists():
            result['draft']=str(folder/'draft.json')
        if 'No module named' in result.get('message','') and 'cadquery' in result.get('message',''):
            result['message']='Optional STEP analysis needs CadQuery in EXCAM_STEP_PYTHON or ~/.excam-step/bin/python.'
        store.update(ident,**result)
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type=='VIEW_3D':area.tag_redraw()
    return .4 if jobs else None

def shutdown():
    for proc,log,folder in jobs.values():
        if proc.poll() is None:proc.terminate()
        log.close()
    jobs.clear()
    if bpy.app.timers.is_registered(poll):bpy.app.timers.unregister(poll)
