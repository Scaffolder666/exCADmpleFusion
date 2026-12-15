"""Turn edits made in the pipeline viewer into a new tutorial content.

  python apply_edits.py FOLDER EDITS.json [--name author]

Reads FOLDER/workflow.json and FOLDER/content.json (the rule-based content,
left unchanged) and an edits document as the viewer saves it. Writes
  content.<name>.json   the edited content, bound to the same workflow hash
  lesson.<name>.json    the lesson the existing player opens
The operations are copied from workflow.json unchanged and re-checked.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import tutorial_content as TC, workflow as W   # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', type=Path)
    ap.add_argument('edits', type=Path)
    ap.add_argument('--name', default='author')
    a = ap.parse_args(argv)
    wf = W.load(a.folder / 'workflow.json')
    content = TC.load(a.folder / 'content.json')
    edits = json.loads(a.edits.read_text(encoding='utf8'))
    edited = TC.apply_edits(wf, content, edits)
    TC.save(edited, a.folder / f'content.{a.name}.json')
    lesson = TC.assemble(wf, edited)
    (a.folder / f'lesson.{a.name}.json').write_text(json.dumps(lesson, indent=1, ensure_ascii=False), encoding='utf8')
    print(f"[edits] {len(edited['chapters'])} chapters, {len(edited['follow_units'])} learner turns, "
          f"{len(edits.get('steps') or {})} edited steps; operations unchanged "
          f"({W.operations_hash(wf)[:12]}) -> {a.folder / f'lesson.{a.name}.json'}")


if __name__ == '__main__':
    main()
