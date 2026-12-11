"""STEP-to-tutorial pipeline. Every heavy operation runs outside the Blender UI."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
import bpy
from . import studio_store as store
from . import native_tutorial as backend

ROOT=Path(__file__).resolve().parent
jobs={}
callbacks={}
KEY_PATH=Path.home()/'.config'/'exCAMple'/'gemini_api_key'
IMAGE_MODEL_PATH=Path.home()/'.config'/'exCAMple'/'gemini_image_model'

def gemini_key():
    return (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY') or
            (KEY_PATH.read_text(encoding='utf8').strip() if KEY_PATH.is_file() else '')).strip()


def _launch(args,folder,phase,env=None,resources=None):
    log=(folder/(phase+'.log')).open('w',encoding='utf8')
    try:
        proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env)
    except Exception:
        log.close()
        if resources:resources.cleanup()
        raise
    return {'proc':proc,'log':log,'folder':folder,'phase':phase,
            'started':time.monotonic(),'resources':resources}

def start(entry,generate=True,on_ready=None):
    ident=entry['id']
    if ident in jobs:raise RuntimeError('This model is already being processed.')
    source=entry.get('source')
    if not source:raise ValueError('Select a model first.')
    folder=Path(source).parent
    python=os.environ.get('EXCAM_STEP_PYTHON') or next((str(p) for p in (Path.home()/'.excam-step/bin/python',Path('/Library/Frameworks/Python.framework/Versions/3.13/bin/python3')) if p.is_file()),None) or shutil.which('python3')
    if not python:raise RuntimeError('No Python environment for STEP analysis.')
    (folder/'context.txt').write_text(entry.get('context',''),encoding='utf8')
    for name in ('result.json','candidate.json','draft.json'):
        (folder/name).unlink(missing_ok=True)
    args=[python,str(ROOT/'step_worker.py'),'--source',source,'--directory',str(folder)]
    if generate:args.append('--generate')
    store.update(ident,status='generating',message='Reading the model and planning native modeling steps…',lesson=None)
    env=dict(os.environ)
    env['GEMINI_API_KEY']=gemini_key()
    env['EXCAM_BLENDER']=bpy.app.binary_path   # reads .blend uploads in a background Blender
    if not env.get('EXCAM_GEMINI_IMAGE_MODEL') and IMAGE_MODEL_PATH.is_file():
        env['EXCAM_GEMINI_IMAGE_MODEL']=IMAGE_MODEL_PATH.read_text(encoding='utf8').strip()
    if on_ready:callbacks[ident]=on_ready
    try:jobs[ident]=_launch(args,folder,'worker',env=env)
    except Exception as exc:
        callbacks.pop(ident,None)
        store.update(ident,status='error',message=str(exc))
        raise
    if not bpy.app.timers.is_registered(poll):bpy.app.timers.register(poll,first_interval=.4)

def _start_compile(ident,folder):
    spec=folder/'candidate.json'
    backend.tutorial.load_tutorial(spec,backend.engine.read_spec)
    output=backend._cache_path(spec)
    # Isolate from installed extensions and preferences, including old Puree.
    resources=tempfile.TemporaryDirectory(prefix='excam-compile-')
    env=dict(os.environ,BLENDER_USER_RESOURCES=resources.name)
    compiler=ROOT/'native_tutorial'/'tutorial'/'compiler'/'compiler_cli.py'
    args=[bpy.app.binary_path,'--background','--factory-startup','--python-exit-code','1','--python',str(compiler),'--','--spec',str(spec),'--output',str(output)]
    job=_launch(args,folder,'compile',env,resources)
    job['output']=output
    jobs[ident]=job
    store.update(ident,status='compiling',message='Executing the AI plan with actual Blender tools…')

def _dimension_check(compiled,folder):
    # Bounding-box comparison is a coarse sanity check, not shape equivalence.
    target=json.loads((folder/'geometry.json').read_text(encoding='utf8'))
    size=target['bounds_mm']['size']
    span=max(size)
    if span<=0:raise ValueError('Invalid target bounds')
    expected=[4*x/span for x in size]
    verts=compiled['steps'][-1]['frames'][-1]['vertices']
    observed=[max(v[i] for v in verts)-min(v[i] for v in verts) for i in range(3)]
    max_error=max(abs(a-b) for a,b in zip(expected,observed))/4
    if max_error>.15:
        return 'Native operations executed; target dimensions differ (max axis error '+str(round(max_error*100))+'% of target span).'
    return 'Native operations executed; dimensions approximately match. Shape equivalence is not verified.'

def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type=='VIEW_3D':area.tag_redraw()

def poll():
    for ident,job in list(jobs.items()):
        proc=job['proc']
        folder=job['folder']
        if proc.poll() is None:
            if time.monotonic()-job['started']<300:continue
            proc.kill()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:continue
        job['log'].close()
        del jobs[ident]
        if job.get('resources'):job['resources'].cleanup()
        try:
            if proc.returncode!=0:raise RuntimeError(job['phase']+' failed; see '+str(folder/(job['phase']+'.log')))
            if job['phase']=='compile':
                compiled=backend.engine.read_compiled(job['output'])
                message=_dimension_check(compiled,folder)
                store.update(ident,status='ready',lesson=str(folder/'candidate.json'),message=message)
                callback=callbacks.pop(ident,None)
                if callback:
                    try:callback(ident)
                    except Exception as exc:print('exCAMple: tutorial saved; automatic player open failed:',exc)
            else:
                result=json.loads((folder/'result.json').read_text(encoding='utf8'))
                for name,key in (('geometry.json','geometry'),('reference.json','reference'),('preview.svg','thumbnail_path'),('draft.json','draft')):
                    if (folder/name).exists():result[key]=str(folder/name)
                if 'No module named' in result.get('message','') and 'cadquery' in result.get('message',''):
                    result['message']='STEP reader missing: install CadQuery in ~/.excam-step or configure EXCAM_STEP_PYTHON.'
                store.update(ident,**result)
                if result.get('status')=='draft' and (folder/'candidate.json').exists():_start_compile(ident,folder)
        except Exception as exc:
            store.update(ident,status='error',message=str(exc),lesson=None)
        if ident not in jobs:callbacks.pop(ident,None)
        _redraw()
    return .4 if jobs else None

def shutdown():
    for ident,job in list(jobs.items()):
        proc=job['proc']
        if proc.poll() is None:
            proc.kill()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:pass
        job['log'].close()
        if job.get('resources'):job['resources'].cleanup()
        try:store.update(ident,status='interrupted',message='Generation interrupted. Generate again.')
        except Exception:pass
    jobs.clear()
    callbacks.clear()
    if bpy.app.timers.is_registered(poll):bpy.app.timers.unregister(poll)
