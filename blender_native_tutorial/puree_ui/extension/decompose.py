"""Compatibility import and CLI for tutorial STEP decomposition."""
try:
    from ._tutorial_package import ensure_tutorial_path
except ImportError:
    from _tutorial_package import ensure_tutorial_path
ensure_tutorial_path()
from native_tutorial.tutorial.generation.decompose import *

if __name__ == '__main__':
    from native_tutorial.tutorial.generation.decompose import main
    main()
