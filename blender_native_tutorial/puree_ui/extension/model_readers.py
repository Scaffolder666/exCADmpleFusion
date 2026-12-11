"""Compatibility import for tutorial upload/model readers."""
try:
    from ._tutorial_package import ensure_tutorial_path
except ImportError:
    from _tutorial_package import ensure_tutorial_path
ensure_tutorial_path()
from native_tutorial.tutorial.generation.model_readers import *
