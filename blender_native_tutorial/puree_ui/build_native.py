"""Build/install the Blender-only extension, replacing the experimental Puree extension."""
import argparse
import sys
import os
import getpass
import shutil
import subprocess
import tempfile
import zipfile
import hashlib
import ast
from pathlib import Path
HERE=Path(__file__).resolve().parent
VERSION='1.19.4'

def run(*args):
    print('+',' '.join(map(str,args)),flush=True)
    subprocess.run(list(map(str,args)),check=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--install',action='store_true')
    p.add_argument('--blender')
    p.add_argument('--configure-gemini',action='store_true',help='Save Gemini API key locally, outside the repository')
    p.add_argument('--gemini-image-model',metavar='MODEL',help='Save the Gemini image model used for tutorial illustrations (e.g. gemini-2.5-flash-image)')
    p.add_argument('--with-step',action='store_true',help='Install isolated STEP reader in ~/.excam-step using binary packages only')
    args=p.parse_args()
    blender=Path(args.blender or shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender').expanduser()
    if not blender.is_file():raise SystemExit('Cannot find Blender; use --blender.')
    if args.configure_gemini:
        key=getpass.getpass('Gemini API key (hidden input): ').strip()
        if not key:raise SystemExit('No key entered.')
        path=Path.home()/'.config'/'EXCAMPLE'/'gemini_api_key'
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd,temp=tempfile.mkstemp(prefix='.gemini-',dir=path.parent)
        with os.fdopen(fd,'w',encoding='utf8') as stream:stream.write(key+'\n')
        os.chmod(temp,0o600)
        os.replace(temp,path)
        print('Gemini API key saved locally.')
    if args.gemini_image_model:
        import re
        model=args.gemini_image_model.strip()
        if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model):raise SystemExit('Invalid Gemini model identifier.')
        path=Path.home()/'.config'/'EXCAMPLE'/'gemini_image_model'
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        path.write_text(model+'\n',encoding='utf8')
        print('Gemini image model saved locally:',model)
    if args.with_step:
        venv=Path.home()/'.excam-step'
        python=venv/'bin'/'python'
        if not python.is_file():run(sys.executable,'-m','venv',venv)
        run(python,'-m','pip','install','--only-binary=:all:','cadquery')
        run(python,'-c','import cadquery; print("STEP reader ready")')
    # Fail before installing if the local checkout mixes incompatible revisions.
    backend=HERE.parent/'src'/'native_tutorial'
    adapter=backend/'tutorial'/'runtime'/'blender_adapter.py'
    tree=ast.parse(adapter.read_text(encoding='utf8'))
    if not (backend/'tutorial'/'runtime'/'teacher.py').is_file() or not any(isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='TEACHER' for t in node.targets) for node in tree.body):
        raise SystemExit('Incomplete checkout: teacher backend missing. Switch to blender-puree-ui and pull latest code.')
    run(sys.executable,HERE/'test_playback_clock.py')
    run(sys.executable,HERE/'test_guidance.py')
    run(sys.executable,HERE/'test_teaching.py')
    run(sys.executable,HERE/'test_player_hud.py')
    run(sys.executable,HERE/'test_learner_isolation.py')
    run(sys.executable,HERE/'test_teacher_presentation.py')
    run(sys.executable,HERE/'test_model_readers.py')
    run(sys.executable,HERE/'test_tool_catalog.py')
    run(sys.executable,HERE/'test_computed_lesson.py')
    dist=HERE/'dist'
    dist.mkdir(exist_ok=True)
    dest=dist/f'excam_native_{VERSION}.zip'
    with tempfile.TemporaryDirectory(prefix='excam-native-') as tmp:
        stage=Path(tmp)
        shutil.copy2(HERE/'native_extension.py',stage/'__init__.py')
        for filename in ('studio_store.py','studio_jobs.py','step_worker.py','_tutorial_package.py','model_readers.py','blend_reader.py','decompose.py','computed_lesson.py','key_geometry.py'):
            shutil.copy2(HERE/'extension'/filename,stage/filename)
        shutil.copytree(HERE.parent/'src'/'native_tutorial',stage/'native_tutorial',
                        ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.log','*.rgba.z'))
        (stage/'blender_manifest.toml').write_text('''schema_version = "1.0.0"
id = "excam_puree"
version = "1.19.4"
name = "EXCAMPLE Native"
tagline = "Interactive design reasoning in Blender"
maintainer = "EXCAMPLE research prototype"
type = "add-on"
blender_version_min = "4.2.0"
license = ["SPDX:GPL-3.0-or-later"]
''',encoding='utf8')
        # Parse every packaged Python file before installing any code.
        for source in stage.rglob('*.py'):
            compile(source.read_bytes(),str(source),'exec')
        dest.unlink(missing_ok=True)
        run(blender,'--background','--command','extension','build','--source-dir',stage,'--output-filepath',dest)
    if not dest.is_file():raise SystemExit('Extension zip missing.')
    with zipfile.ZipFile(dest) as z:
        names=z.namelist()
        for member in ('native_tutorial/__init__.py','native_tutorial/tutorial/runtime/blender_adapter.py','native_tutorial/tutorial/runtime/teacher.py','native_tutorial/tutorial/visuals/icons/cube.icon','__init__.py'):
            actual=next((n for n in names if n==member or n.endswith('/'+member)),None)
            if not actual:raise SystemExit('Incomplete archive: '+member)
            if member=='native_tutorial/tutorial/runtime/blender_adapter.py' and b'TEACHER=teacher.Teacher()' not in z.read(actual):raise SystemExit('Archive contains stale backend')
    print('Native-only extension:',dest)
    if args.install:
        run(blender,'--background','--command','extension','install-file','--repo','user_default','--enable',dest)
        # Verify the installed files in a NEW interpreter rather than relying on
        # modules retained by the extension installation process.
        check="""import bpy, importlib
m=importlib.import_module('bl_ext.user_default.excam_puree.native_tutorial')
assert hasattr(m,'TEACHER'), 'Installed backend has no TEACHER: '+str(m.__file__)
assert hasattr(m.TEACHER,'update'), 'Invalid teacher backend'
print('EXCAMPLE backend verified:',m.__file__,flush=True)
"""
        run(blender,'--background','--python-exit-code','1','--python-expr',check)
        print('Installed EXCAMPLE Native '+VERSION+'. Open Blender > N > EXCAMPLE.')

if __name__=='__main__':main()
