"""Build/install the Blender-only extension, replacing the experimental Puree extension."""
import argparse
import sys
import os
import getpass
import shutil
import subprocess
import tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
VERSION='1.8.0'

def run(*args):
    print('+',' '.join(map(str,args)),flush=True)
    subprocess.run(list(map(str,args)),check=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--install',action='store_true')
    p.add_argument('--blender')
    p.add_argument('--configure-gemini',action='store_true',help='Save Gemini API key locally, outside the repository')
    p.add_argument('--with-step',action='store_true',help='Install isolated STEP reader in ~/.excam-step using binary packages only')
    args=p.parse_args()
    blender=Path(args.blender or shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender').expanduser()
    if not blender.is_file():raise SystemExit('Cannot find Blender; use --blender.')
    if args.configure_gemini:
        key=getpass.getpass('Gemini API key (hidden input): ').strip()
        if not key:raise SystemExit('No key entered.')
        path=Path.home()/'.config'/'exCAMple'/'gemini_api_key'
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd,temp=tempfile.mkstemp(prefix='.gemini-',dir=path.parent)
        with os.fdopen(fd,'w',encoding='utf8') as stream:stream.write(key+'\n')
        os.chmod(temp,0o600)
        os.replace(temp,path)
        print('Gemini API key saved locally.')
    if args.with_step:
        venv=Path.home()/'.excam-step'
        python=venv/'bin'/'python'
        if not python.is_file():run(sys.executable,'-m','venv',venv)
        run(python,'-m','pip','install','--only-binary=:all:','cadquery')
        run(python,'-c','import cadquery; print("STEP reader ready")')
    dist=HERE/'dist'
    dist.mkdir(exist_ok=True)
    dest=dist/f'excam_native_{VERSION}.zip'
    with tempfile.TemporaryDirectory(prefix='excam-native-') as tmp:
        stage=Path(tmp)
        shutil.copy2(HERE/'native_extension.py',stage/'__init__.py')
        for filename in ('studio_store.py','studio_jobs.py','step_worker.py'):
            shutil.copy2(HERE/'extension'/filename,stage/filename)
        shutil.copytree(HERE.parent/'src'/'native_tutorial',stage/'native_tutorial',
                        ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.log'))
        (stage/'blender_manifest.toml').write_text('''schema_version = "1.0.0"
id = "excam_puree"
version = "1.8.0"
name = "exCAMple Native"
tagline = "Interactive design reasoning in Blender"
maintainer = "exCAMple research prototype"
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
    print('Native-only extension:',dest)
    if args.install:
        run(blender,'--background','--command','extension','install-file','--repo','user_default','--enable',dest)
        print('Installed exCAMple Native '+VERSION+'. Open Blender > N > exCADmple.')

if __name__=='__main__':main()
