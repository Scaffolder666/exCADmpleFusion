"""External-process entry point for tutorial generation.

The worker is kept outside Blender's UI process. Its implementation lives in
the tutorial package so one package owns tutorial generation and playback.
"""
import sys
from pathlib import Path


def _add_package_root():
    here = Path(__file__).resolve()
    candidates = (here.parent, here.parent / 'src', here.parents[2] / 'src')
    for candidate in candidates:
        if (candidate / 'native_tutorial' / '__init__.py').is_file():
            value = str(candidate)
            if value not in sys.path:
                sys.path.insert(0, value)
            return
    raise ImportError('Cannot locate the EXCAMPLE native_tutorial package')


_add_package_root()
from native_tutorial.tutorial.generation.worker import *  # noqa: E402,F401,F403

if __name__ == '__main__':
    from native_tutorial import tutorial
    tutorial.run_generation_worker()
