"""Foreground lifecycle for the isolated native-Blender lesson compiler."""
import hashlib
from pathlib import Path
import subprocess

from . import plain_steps


def cache_path(spec, blender):
    """Fingerprint lesson data, Blender version and compiler implementation."""
    source = Path(spec).read_bytes()
    compiler = Path(__file__).resolve().parents[1] / 'compiler' / 'native_compiler.py'
    fingerprint = hashlib.sha256(
        source + str(blender.app.version).encode() + compiler.read_bytes()
    ).hexdigest()[:20]
    parent = Path(blender.utils.user_resource('CONFIG')) / 'excadmple' / 'native_tutorial'
    parent.mkdir(parents=True, exist_ok=True)
    return parent / ('native_' + fingerprint + '.json')


def ready(lesson, engine):
    """The lesson as the player uses it: plain words where it has none, its chapters checked once."""
    plain_steps.fill(lesson)
    try:
        engine.validate_decisions(lesson)
        lesson['_checked'] = True
    except (ValueError, KeyError):
        pass
    return lesson


def begin(state, spec_path, blender, engine, tutorial, on_ready):
    """Load a cached lesson or launch Blender's isolated compiler process."""
    if state['worker'] is not None:
        return
    spec = Path(spec_path).resolve()
    loaded = state.get('loaded_tutorial')
    if not loaded or Path(loaded['path']).resolve() != spec:
        state['loaded_tutorial'] = tutorial.load_tutorial(spec, engine.read_spec)
    compiled = cache_path(spec, blender)
    state['compiled_path'] = compiled
    if compiled.exists():
        try:
            state['lesson'] = ready(engine.read_compiled(compiled), engine)
            state['status'] = 'Native Blender operators loaded'
            if state['autoplay']:
                on_ready()
            return
        except Exception:
            compiled.unlink(missing_ok=True)
    binary = Path(blender.app.binary_path)
    if not binary.is_file():
        raise RuntimeError('Cannot locate Blender executable to compile isolated native modeling operations')
    compiler = Path(__file__).resolve().parents[1] / 'compiler' / 'compiler_cli.py'
    log_path = compiled.with_suffix('.log')
    log = open(log_path, 'w', encoding='utf8')
    try:
        command = [str(binary), '--background', '--factory-startup', '--python',
                   str(compiler), '--', '--spec', str(spec), '--output', str(compiled)]
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=subprocess.STDOUT,
                                 close_fds=True)
    except Exception:
        log.close()
        raise
    state['worker'] = child
    state['log_handle'] = log
    state['log_path'] = log_path
    state['status'] = 'Building with real Blender operations…'
    state['error'] = None


def poll(state, engine, on_ready):
    """Collect the worker result without blocking Blender's foreground UI."""
    proc = state['worker']
    if proc is None:
        return
    code = proc.poll()
    if code is None:
        return
    state['worker'] = None
    if state['log_handle']:
        state['log_handle'].close()
        state['log_handle'] = None
    if code == 0 and state['compiled_path'].exists():
        try:
            state['lesson'] = ready(engine.read_compiled(state['compiled_path']), engine)
            state['status'] = 'Ready — live Blender demonstration'
            state['error'] = None
            if state['autoplay']:
                on_ready()
            return
        except Exception as exc:
            state['error'] = 'Native lesson data invalid: ' + str(exc)
    else:
        try:
            log = state['log_path'].read_text(encoding='utf8', errors='replace')
            message = ' | '.join(log.splitlines()[-5:])[-380:]
        except Exception:
            message = 'No compiler log available'
        state['error'] = f'Native Blender compiler failed (exit {code}): {message}'
    state['status'] = 'Could not load the native tutorial. Inspect error in playback panel.'
    state['autoplay'] = False
