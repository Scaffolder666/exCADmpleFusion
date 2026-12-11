"""Participant-facing language for Blender selection prerequisites."""


def mode_instruction():
    return 'Switch to Edit Mode before selecting mesh parts.'


def target_instruction(kind, count=1):
    noun = {'faces': 'face', 'edges': 'edge', 'vertices': 'vertex'}.get(kind, 'part')
    plural = noun if count == 1 else noun + 's'
    mode = {'faces': 'Face', 'edges': 'Edge', 'vertices': 'Vertex'}.get(kind)
    prefix = f'Switch to {mode} Select.' if mode else ''
    return (prefix + f' Select the highlighted {plural}.' if prefix
            else f'Select the highlighted {plural}.')
