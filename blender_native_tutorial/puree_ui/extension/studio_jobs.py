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
    python=os.environ.get('EXCAM_STEP_PYTHON') or shutil.which('python3')
    if not python:raise RuntimeError('Configure EXCAM_STEP_PYTHON with a Python environment containing CadQuery.')
    (folder/'context.txt').write_text(entry.get('context',''),encoding='utf8')
    (folder/'result.json').unlink(missing_ok=True)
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
        preview=folder/'preview.svg'
        if preview.exists():
            # Puree assets are loaded by name. Use a unique local asset.
            try:
                assets=ROOT/'assets'/'generated'
                assets.mkdir(parents=True,exist_ok=True)
                dst=assets/(ident+'.svg')
                shutil.copy2(preview,dst)
                from puree.img_op import image_manager
                image_manager._load_images()
                result['thumbnail']='generated/'+dst.name
            except Exception as exc:
                print('exCAMple thumbnail:',exc)
        if (folder/'draft.json').exists():
            result['draft']=str(folder/'draft.json')
        store.update(ident,**result)
    return .4 if jobs else None

def shutdown():
    for proc,log,folder in jobs.values():
        if proc.poll() is None:proc.terminate()
        log.close()
    jobs.clear()
    if bpy.app.timers.is_registered(poll):bpy.app.timers.unregister(poll)
