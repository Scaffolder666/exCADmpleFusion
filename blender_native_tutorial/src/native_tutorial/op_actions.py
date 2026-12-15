"""Compatibility facade; implementation lives in tutorial.modules.modeling_action."""
_impl=None
if not __package__:  # Keep direct runpy tools and older scripts working.
    import runpy
    from pathlib import Path
    _impl = runpy.run_path(str(Path(__file__).with_name('tutorial') / 'modules' / 'modeling_action' / 'actions.py'))
    globals().update({key: value for key, value in _impl.items() if not key.startswith('__')})

__all__ = ['_num', '_mm', '_sel_box', '_dims', '_centre', '_default_dims', '_size_fields', '_fields_text', '_rotation_fields', 'sub_actions', '_share', '_tool_use', '_axis_moves', 'islands', 'pair_groups', '_near', 'check', 'axis_frame', 'ADD_KINDS', 'PANEL_ACTIONS', 'REDO_ANCHOR', 'TOL_REL', 'TOL_SPAN', 'TOL_DRAG', 'TOL_DRAG_SPAN', 'COLOUR', 'EXTENT', 'TOOL_USE', 'SPIN_OP', 'last_op_matches', '_spin_actions']

def __getattr__(name):
    global _impl
    if _impl is None:
        from .tutorial.modules.modeling_action import actions
        _impl=actions
    try:
        return _impl[name] if isinstance(_impl, dict) else getattr(_impl, name)
    except AttributeError:
        raise AttributeError(name) from None

def __dir__():
    return sorted(set(globals()) | set(__all__))
