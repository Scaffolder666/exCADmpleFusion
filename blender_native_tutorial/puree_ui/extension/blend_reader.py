"""Compatibility script path for background Blender model reading."""
try:
    from ._tutorial_package import ensure_tutorial_path
except ImportError:
    from _tutorial_package import ensure_tutorial_path
ensure_tutorial_path()
from native_tutorial.tutorial.generation.blend_reader import *
