"""Course content and player lessons for a course folder (build_course.py).

  python make_course.py COURSE_DIR --generator rules
  python make_course.py COURSE_DIR --generator ai --write-prompt PROMPT.txt
  python make_course.py COURSE_DIR --generator ai [--reply REPLY.json] [--runner NAME]

With --generator ai and no --reply, the model is called (needs the
`anthropic` package and ANTHROPIC_API_KEY); the raw reply is kept as
ai_reply.json. Writes COURSE_DIR/content.<generator>.json and
COURSE_DIR/lessons/<generator>/NN_<part>.json (one player lesson per part).
Both versions use the same workflows, operation parameters and player.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial.generation import ai_course as AI, course as C, rule_course as RCo, workflow as W  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', type=Path)
    ap.add_argument('--generator', choices=('rules', 'ai'), required=True)
    ap.add_argument('--reply', type=Path)
    ap.add_argument('--write-prompt', type=Path)
    ap.add_argument('--runner', default='')
    a = ap.parse_args(argv)
    course = json.loads((a.folder / 'course.json').read_text())
    wfs = {p: W.load(a.folder / 'parts' / p / 'workflow.json') for p in course['build_order']}
    if a.generator == 'rules':
        content = RCo.generate(course, wfs)
    else:
        text = AI.prompt(course)
        if a.write_prompt:
            a.write_prompt.write_text(text, encoding='utf8')
            print(f'[course] prompt: {len(text)} characters -> {a.write_prompt}')
            return
        if a.reply:
            raw = a.reply.read_text(encoding='utf8')
            runner = a.runner or 'reply file'
        else:
            raw = AI.call(text)
            (a.folder / 'ai_reply.json').write_text(raw, encoding='utf8')
            runner = 'anthropic api ' + AI.MODEL
        content = AI.to_content(course, wfs, AI.parse(raw), {'runner': runner})
    C.check(course, wfs, content)
    C.save(content, a.folder / f'content.{a.generator}.json')
    out = a.folder / 'lessons' / a.generator
    out.mkdir(parents=True, exist_ok=True)
    for k, lesson in enumerate(C.assemble(course, wfs, content)):
        C.save(lesson, out / f"{k + 1:02d}_{lesson['course']['part']}.json")
    summary = [(p, content['parts'][p]['treatment'], len(content['parts'][p]['content']['chapters']),
                len(content['parts'][p]['content']['follow_units'])) for p in content['part_order']]
    print(f'[course] {a.generator}: ' + '; '.join(f'{p} {t} {c}ch {u}turns' for p, t, c, u in summary))


if __name__ == '__main__':
    main()
