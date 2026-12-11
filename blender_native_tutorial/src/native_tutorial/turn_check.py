"""Compatibility facade for target selection and result verification."""
_selection=_verification=None
if not __package__:  # Preserve direct runpy use by the existing authoring tools.
    import runpy
    from pathlib import Path
    _selection = runpy.run_path(str(Path(__file__).with_name('tutorial') / 'modules' / 'target_selection' / 'logic.py'))
    _verification = runpy.run_path(str(Path(__file__).with_name('tutorial') / 'modules' / 'verification_recovery' / 'logic.py'))
    globals().update({key: value for source in (_selection, _verification) for key, value in source.items()
                      if not key.startswith('__')})

__all__ = ['NEAR', 'LOCAL_SHARE', 'MEAN_MAX', 'P90_MAX', 'SIZE_RANGE', 'judge', 'SURFACE_WEIGHTS', 'surface_samples', '_proportions', 'still_before', 'fill_target', 'SELECT_KIND', 'selection_target', 'fit', 'selection_matches', 'next_pick', 'pick_text', 'selection_progress', 'selection_text', 'SELECT_KEYS', 'checklist', 'current_item', 'size_verdict', 'state', 'start_state', 'has_cut', 'score', '_fmt', 'teacher_value', 'differs_feedback', 'feedback']

def __getattr__(name):
    global _selection, _verification
    if _selection is None:
        from .tutorial.modules.target_selection import logic as _selection_module
        from .tutorial.modules.verification_recovery import logic as _verification_module
        _selection,_verification=_selection_module,_verification_module
    for module in (_selection, _verification):
        if isinstance(module, dict):
            if name in module:return module[name]
        elif hasattr(module, name):
            return getattr(module, name)
    raise AttributeError(name)

def __dir__():
    return sorted(set(globals()) | set(__all__))
