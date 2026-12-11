"""Compatibility facade; implementation lives in tutorial.runtime.blender_look."""
if __package__:
    from .tutorial.runtime import blender_look as _impl
else:  # Keep direct runpy access used by standalone authoring tools.
    import runpy
    from pathlib import Path
    _impl=runpy.run_path(str(Path(__file__).with_name('tutorial') / 'runtime' / 'blender_look.py'))
    globals().update({key:value for key,value in _impl.items() if not key.startswith('__')})


def __getattr__(name):
    try:
        return _impl[name] if isinstance(_impl,dict) else getattr(_impl,name)
    except AttributeError:
        raise AttributeError(name) from None


def __dir__():
    return sorted(set(globals()) | (set(_impl) if isinstance(_impl,dict) else set(dir(_impl))))
