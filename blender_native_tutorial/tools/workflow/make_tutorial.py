"""Rule-based tutorial (no AI) for a validated workflow folder.

  python make_tutorial.py OUT_DIR

Reads OUT_DIR/workflow.json (from build_workflow.py), writes
  content.json   rule-based chapters, follow units and step text (rules R1–R8 inside)
  lesson.json    the lesson the existing player opens (Library > add file)
Plain Python is enough (no CadQuery, numpy, Blender or AI).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import rule_content, tutorial_content as TC, workflow as W   # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', type=Path)
    ap.add_argument('--title')
    a = ap.parse_args(argv)
    wf = W.load(a.folder / 'workflow.json')
    if not (wf.get('validation') or {}).get('status') == 'validated':
        print('[tutorial] warning: this workflow is not validated against the original part')
    content = rule_content.generate(wf, a.title)
    TC.save(content, a.folder / 'content.json')
    lesson = TC.assemble(wf, content)
    (a.folder / 'lesson.json').write_text(json.dumps(lesson, indent=1, ensure_ascii=False), encoding='utf8')
    print(f"[tutorial] {len(lesson['steps'])} operations, {len(content['chapters'])} chapters, "
          f"{len(content['follow_units'])} learner turns -> {a.folder / 'lesson.json'}")


if __name__ == '__main__':
    main()
