"""Compatibility CLI; the tutorial tool catalog now lives in tutorial/."""
import runpy
from pathlib import Path


if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).with_name('tutorial') / 'tool_catalog.py'),
                   run_name='__main__')
