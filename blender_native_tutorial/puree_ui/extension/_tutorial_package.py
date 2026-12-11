"""Make the source or packaged tutorial package importable for old entry points."""
import sys
from pathlib import Path


def ensure_tutorial_path():
    here = Path(__file__).resolve()
    candidates = (here.parent, here.parents[2] / 'src')
    for candidate in candidates:
        if (candidate / 'native_tutorial' / '__init__.py').is_file():
            value = str(candidate)
            if value not in sys.path:
                sys.path.insert(0, value)
            return
    raise ImportError('Cannot locate the EXCAMPLE native_tutorial package')
