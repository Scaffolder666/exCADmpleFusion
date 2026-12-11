"""Compatibility facade for the tutorial library storage adapter."""
try:
    from ._tutorial_package import ensure_tutorial_path
except ImportError:
    from _tutorial_package import ensure_tutorial_path
ensure_tutorial_path()
from native_tutorial.tutorial.storage.library import *
