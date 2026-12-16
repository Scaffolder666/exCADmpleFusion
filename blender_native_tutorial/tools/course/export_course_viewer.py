"""Pack a course folder (both contents) into one JSON file for the course viewer.

  python export_course_viewer.py COURSE_DIR OUT.json

Geometry: the validated compile's own frame after each operation, and the
placement matrices of every instance. Pure Python.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))


def mesh(fr, nd=3):
    tris = [[f[0], f[i], f[i + 1]] for f in fr['faces'] for i in range(1, len(f) - 1)]
    edges = []
    if not tris:                            # a drawn outline: points and edges only
        edges = [i for e in fr.get('wire_edges', []) for i in e]
    return {'v': [round(x, nd) for p in fr['vertices'] for x in p], 't': [i for t in tris for i in t], 'e': edges}


def main(folder, out):
    folder = Path(folder)
    course = json.loads((folder / 'course.json').read_text())
    parts = {}
    for p in course['build_order']:
        comp = json.loads((folder / 'parts' / p / 'compiled.json').read_text())
        parts[p] = {'frames': {s['id']: mesh(s['frames'][-1]) for s in comp['steps']},
                    'instances': [{'id': i['id'], 'm': [round(x, 5) for r in i['matrix'][:3] for x in r]}
                                  for i in course['parts'][p]['instances']]}
    variants = {}
    for gen in ('rules', 'ai'):
        path = folder / f'content.{gen}.json'
        if path.exists():
            variants[gen] = json.loads(path.read_text())
    data = {'format': 'excample.course-viewer.v1', 'name': course['name'], 'facts': course['facts'],
            'unresolved': len(course['unresolved']), 'parts': parts, 'variants': variants}
    Path(out).write_text(json.dumps(data, separators=(',', ':'), ensure_ascii=False))
    print('wrote', out, Path(out).stat().st_size, 'bytes')


if __name__ == '__main__':
    main(*sys.argv[1:3])
