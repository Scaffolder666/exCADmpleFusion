"""Compatibility facade for the built-in Phone Stand starting mesh."""
if __package__:
    from .tutorial.content.phone_stand.starter import *
else:
    import runpy
    from pathlib import Path
    _impl=runpy.run_path(str(Path(__file__).with_name('tutorial')/'content'/'phone_stand'/'starter.py'))
    globals().update({key:value for key,value in _impl.items() if not key.startswith('__')})
