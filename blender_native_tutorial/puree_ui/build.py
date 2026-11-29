"""Build a local Blender extension using a pinned upstream Puree checkout.

Run from any directory: python3 path/to/build.py --blender /path/to/blender
Build by default; --install explicitly installs/enables the built extension.
Cached, platform-specific Puree wheels are reused on subsequent source updates.
"""
import argparse
import json
import platform
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
BUILD=HERE/'.build'
UPSTREAM='https://github.com/nicolaiprodromov/puree.git'
PIN='409cd2f57a14012be3be357ceef626d7fec4ea53'
VERSION='1.4.1'

def run(*args,cwd=None):
    print('+',' '.join(map(str,args)),flush=True)
    subprocess.run(list(map(str,args)),cwd=cwd,check=True)

def output(*args,cwd=None):
    return subprocess.check_output(list(map(str,args)),cwd=cwd,text=True)

def find_blender(explicit):
    if explicit:return Path(explicit).expanduser().resolve()
    found=shutil.which('blender')
    if found:return Path(found)
    mac=Path('/Applications/Blender.app/Contents/MacOS/Blender')
    if mac.is_file():return mac
    raise SystemExit('Blender not found. Use --blender /path/to/blender.')

def copy_tree(src,dst):
    shutil.copytree(src,dst,dirs_exist_ok=True,
        ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.log','logs'))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--blender')
    p.add_argument('--install',action='store_true',help='Install and enable the newly built extension in Blender user_default. Close Blender and disable older exCAMple add-ons first.')
    p.add_argument('--refresh-deps',action='store_true',help='Rebuild the pinned framework and dependency wheels.')
    args=p.parse_args()
    blender=find_blender(args.blender)
    if sys.version_info<(3,11):raise SystemExit('Python 3.11+ required for build script')
    system=platform.system()
    machine=platform.machine().lower()
    if system not in ('Darwin','Linux'):raise SystemExit('Builder currently targets macOS and Linux')
    arch='arm64' if machine in ('arm64','aarch64') else 'x64'
    platform_id=('macos' if system=='Darwin' else 'linux')+'-'+arch
    version_out=output(blender,'--background','--factory-startup','--python-expr',
        "import bpy,sys,platform; print('EXCAM_INFO:'+str(bpy.app.version[:2])+':'+str(sys.version_info[:2])+':'+platform.machine())")
    m=re.search(r'EXCAM_INFO:\((\d+), (\d+)\):\((\d+), (\d+)\):([^\s]+)',version_out)
    if not m:raise SystemExit('Could not determine Blender version and Python ABI')
    if tuple(map(int,m.groups()[:2]))<(5,1):raise SystemExit('Puree requires Blender 5.1+')
    blender_arch='arm64' if m[5].lower() in ('arm64','aarch64') else 'x64'
    if arch!=blender_arch:raise SystemExit('Run native Python matching Blender architecture (not Rosetta)')
    pyver=m[3]+'.'+m[4]
    BUILD.mkdir(exist_ok=True)
    cache=BUILD/('wheels-'+PIN[:12]+'-'+platform_id+'-py'+pyver)
    src=BUILD/'puree'
    if args.refresh_deps and cache.exists():shutil.rmtree(cache)
    if not (cache/'COMPLETE').exists():
        if not shutil.which('cargo'):
            raise SystemExit('First build requires Rust/Cargo. Install via https://rustup.rs/ and restart Terminal.')
        if cache.exists():shutil.rmtree(cache)
        cache.mkdir()
        if not src.exists():run('git','clone','--no-checkout',UPSTREAM,src)
        run('git','fetch','origin',PIN,cwd=src)
        run('git','checkout','--detach',PIN,cwd=src)
        if output('git','rev-parse','HEAD',cwd=src).strip()!=PIN:
            raise SystemExit('Puree revision mismatch')
        run('bash','build.sh',cwd=src/'puree/puree_core')
        run(sys.executable,'-m','pip','wheel','--no-deps','--wheel-dir',cache,src)
        wheel=next(cache.glob('puree_ui-*.whl'),None)
        if wheel is None:raise SystemExit('Pinned Puree wheel missing')
        with zipfile.ZipFile(wheel) as z:
            names=z.namelist()
            if 'puree/input_router.py' not in names or not any(
                n.startswith('puree/native_binaries/'+platform_id+'/') and n.endswith(('.so','.dylib','.pyd')) for n in names):
                raise SystemExit('Wheel missing GPU-native API or native library for '+platform_id)
        deps=tomllib.loads((src/'pyproject.toml').read_text())['project']['dependencies']
        run(sys.executable,'-m','pip','download','--only-binary=:all:','--python-version',pyver,'--dest',cache,*deps)
        shutil.copy2(src/'LICENSE',cache/'PUREE-LICENSE.txt')
        (cache/'COMPLETE').write_text(PIN)
    else:
        print('Reusing pinned Puree wheels:',cache,flush=True)
    stage=BUILD/'excam_puree'
    if stage.exists():shutil.rmtree(stage)
    copy_tree(HERE/'extension',stage)
    copy_tree(HERE.parent/'src/native_tutorial',stage/'native_tutorial')
    (stage/'fonts').mkdir(exist_ok=True)
    (stage/'assets').mkdir(exist_ok=True)
    wheels=stage/'wheels';wheels.mkdir()
    for wheel in cache.glob('*.whl'):shutil.copy2(wheel,wheels/wheel.name)
    paths=['./wheels/'+p.name for p in sorted(wheels.glob('*.whl'))]
    manifest=f'''schema_version = "1.0.0"
id = "excam_puree"
version = "{VERSION}"
name = "exCAMple Puree"
tagline = "Interactive design reasoning in Blender"
maintainer = "exCAMple research prototype"
type = "add-on"
blender_version_min = "5.1.0"
license = ["SPDX:GPL-3.0-or-later"]
platforms = ["{platform_id}"]
wheels = {json.dumps(paths)}
[build]
paths_exclude_pattern = ["__pycache__/", "*.pyc", "*.log", "logs/", ".puree_reload"]
'''
    (stage/'blender_manifest.toml').write_text(manifest)
    shutil.copy2(cache/'PUREE-LICENSE.txt',stage/'PUREE-LICENSE.txt')
    # The upstream framework remains separately packaged as a wheel.
    dist=HERE/'dist';dist.mkdir(exist_ok=True)
    dest=dist/f'excam_puree_{VERSION}_{platform_id}.zip'
    if dest.exists():dest.unlink()
    run(blender,'--background','--command','extension','build','--source-dir',stage,'--output-filepath',dest)
    if not dest.is_file():raise SystemExit('Blender extension build did not produce ZIP')
    print('Install from Disk:',dest)
    if args.install:
        run(blender,'--background','--command','extension','install-file','--repo','user_default','--enable',dest)
        print('Installed exCAMple Puree '+VERSION+'. Start Blender and press F3, then search Open Tutorial Studio.')

if __name__=='__main__':main()
