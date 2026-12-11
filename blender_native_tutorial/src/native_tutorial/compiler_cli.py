"""Compatibility entry point for the tutorial's background Blender compiler."""
import sys
from pathlib import Path


if __name__ == '__main__':
    source_root = Path(__file__).resolve().parent.parent
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))
    from native_tutorial.tutorial.compiler.compiler_cli import main
    main()
