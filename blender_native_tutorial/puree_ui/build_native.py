"""Build/install the Blender-only extension, replacing the experimental Puree extension."""
import argparse
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
VERSION='1.6.0'

def run(*args):
    print('+',' '.join(map(str,args)),flush=True)
    subprocess.run(list(map(str,args)),check=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--install',action='store_true')
    p.add_argument('--blender')
    args=p.parse_args()
    blender=Path(args.blender or shutil.which('blender') or '/Applications/Blender.app/Contents/MacOS/Blender').expanduser()
    if not blender.is_file():raise SystemExit('Cannot find Blender; use --blender.')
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
version = "1.6.0"
name = "exCAMple Native"
tagline = "Interactive design reasoning in Blender"
maintainer = "exCAMple research prototype"
type = "add-on"
blender_version_min = "4.2.0"
license = ["SPDX:GPL-3.0-or-later"]
''',encoding='utf8')
        dest.unlink(missing_ok=True)
        run(blender,'--background','--command','extension','build','--source-dir',stage,'--output-filepath',dest)
    if not dest.is_file():raise SystemExit('Extension zip missing.')
    print('Native-only extension:',dest)
    if args.install:
        run(blender,'--background','--command','extension','install-file','--repo','user_default','--enable',dest)
        print('Installed exCAMple Native '+VERSION+'. Open Blender > N > exCADmple.')

if __name__=='__main__':main()
