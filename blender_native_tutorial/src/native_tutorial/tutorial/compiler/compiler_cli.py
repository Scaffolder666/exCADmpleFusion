"""Isolated background-Blender entry point for compiling a tutorial."""
import argparse
import sys
from pathlib import Path

if __package__:
    from .native_compiler import compile_lesson
else:
    source_root = Path(__file__).resolve().parents[3]
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))
    from native_tutorial.tutorial.compiler.native_compiler import compile_lesson


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--spec', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    return compile_lesson(args.spec, args.output)


if __name__ == '__main__':
    main()
