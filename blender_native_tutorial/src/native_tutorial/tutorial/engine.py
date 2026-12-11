"""Stable tutorial-engine API re-exporting schema and timeline modules."""
from __future__ import annotations
from pathlib import Path

if __package__:
    from . import schema as _schema
    from . import timeline as _timeline
else:  # Preserve direct runpy and spec-based imports during migration.
    import runpy
    _base = Path(__file__).resolve().parent
    _schema = runpy.run_path(str(_base / 'schema.py'))
    _timeline = runpy.run_path(str(_base / 'timeline.py'))


def _members(module):
    return module.items() if isinstance(module, dict) else vars(module).items()


for _module in (_schema, _timeline):
    globals().update({name: value for name, value in _members(_module)
                      if not name.startswith('__')})


def __getattr__(name):
    for _module in (_schema, _timeline):
        try:
            return _module[name] if isinstance(_module, dict) else getattr(_module, name)
        except (KeyError, AttributeError):
            pass
    raise AttributeError(name)


def __dir__():
    return sorted(set(globals()) | {name for module in (_schema, _timeline)
                                   for name, _ in _members(module)})
