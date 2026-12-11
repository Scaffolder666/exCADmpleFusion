"""EXCAMPLE Blender add-on package; runtime loads only when requested."""
from importlib import import_module

bl_info = {
    'name': 'EXCAMPLE: Native Blender Interactive Tutorial',
    'author': 'EXCAMPLE research prototype',
    'version': (1, 2, 0),
    'blender': (4, 2, 0),
    'location': '3D View > Sidebar > EXCAMPLE > Open Floating Player',
    'description': 'Interactive tutorial for Blender modeling and design reasoning',
    'category': '3D View',
}

_PACKAGE_MODULES = {'engine', 'turn_check', 'op_actions', 'tutorial'}
_ADAPTER = '.tutorial.runtime.blender_adapter'


def __getattr__(name):
    if name in _PACKAGE_MODULES:
        return import_module('.' + name, __name__)
    return getattr(import_module(_ADAPTER, __name__), name)


def register(*args, **kwargs):
    return import_module(_ADAPTER, __name__).register(*args, **kwargs)


def unregister(*args, **kwargs):
    return import_module(_ADAPTER, __name__).unregister(*args, **kwargs)
