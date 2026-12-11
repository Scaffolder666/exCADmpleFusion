"""Compatibility import for the tutorial generation package."""
try:
    from ._tutorial_package import ensure_tutorial_path
except ImportError:
    from _tutorial_package import ensure_tutorial_path
ensure_tutorial_path()
from native_tutorial.tutorial.generation.computed_lesson import *
