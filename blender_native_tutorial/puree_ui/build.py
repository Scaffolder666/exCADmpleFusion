"""Compatibility entry point. exCAMple now uses Blender-native UI only.

The experimental Puree builder remains available in Git history.
Use build.py --install or build_native.py --install for the same native build.
"""
from build_native import main

if __name__=='__main__':
    main()
