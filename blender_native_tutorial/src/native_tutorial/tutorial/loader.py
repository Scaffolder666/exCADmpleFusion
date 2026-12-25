"""Resolve and load one validated tutorial without importing Blender APIs."""
import importlib
import json
from pathlib import Path

from . import registry

ALLOWED_MODULES = frozenset({
    'orientation', 'design_goal', 'target_selection',
    'modeling_action', 'verification_recovery',
})


def _manifest(path):
    data = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(data, dict) or not isinstance(data.get('id'), str):
        raise ValueError('Invalid tutorial manifest')
    modules = data.get('modules')
    if not isinstance(modules, list) or any(not isinstance(name, str) or name not in ALLOWED_MODULES for name in modules):
        raise ValueError('Tutorial manifest contains unknown teaching modules')
    if len(set(modules)) != len(modules):
        raise ValueError('Tutorial manifest repeats a teaching module')
    lesson = Path(data.get('lesson', ''))
    if not data.get('lesson') or lesson.is_absolute() or '..' in lesson.parts:
        raise ValueError('Tutorial manifest needs a local lesson file')
    return data


def resolve(source):
    """Return (tutorial_id, lesson_path, manifest); `source` may be an ID or JSON path."""
    candidate = Path(source).expanduser() if isinstance(source, (str, Path)) else None
    if candidate is not None and candidate.is_file():
        path = candidate.resolve()
        return path.stem, path, None
    ident = str(source or registry.DEFAULT_TUTORIAL)
    manifest_path = registry.manifest_path(ident)
    manifest = _manifest(manifest_path)
    lesson_path = (manifest_path.parent / manifest['lesson']).resolve()
    if not lesson_path.is_file():
        raise FileNotFoundError('Tutorial lesson file is missing: ' + str(lesson_path))
    return ident, lesson_path, manifest


def is_lesson_file(path):
    """A tutorial exported by the Studio (*.lesson.json), as opposed to a JSON file with design notes."""
    path = Path(path)
    if path.suffix.lower() != '.json' or path.stat().st_size > 100_000_000:
        return False
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, OSError):
        return False
    return isinstance(data, dict) and isinstance(data.get('steps'), list) and 'format' in data


def load(source=None, validate=None):
    """Load one tutorial's manifest, validated lesson data, and declared modules.

    `validate` is supplied by the host so schema rules stay in the existing
    engine during migration. The loader itself stays independent of Blender.
    """
    ident, path, manifest = resolve(source)
    if validate is None:
        from ..engine import read_spec
        validate=read_spec
    lesson = validate(path) if validate else json.loads(path.read_text(encoding='utf8'))
    declared = manifest.get('modules', sorted(ALLOWED_MODULES)) if manifest else sorted(ALLOWED_MODULES)
    modules = {name: importlib.import_module(__package__ + '.modules.' + name)
               for name in declared}
    return {'id': ident, 'path': path, 'manifest': manifest,
            'lesson': lesson, 'modules': modules}
