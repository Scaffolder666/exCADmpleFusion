"""AI-assisted course content (P2, 2026-12-16).

The AI decides how to TEACH a validated multi-part course: the order of the
parts, sections, chapters inside each part, the learner's turns, which steps
are key, what is said, and which repeated work is shown in full, referred to
an earlier part, or left to the learner. It never changes an operation: the
operation text (tool, shortcut, how-to with exact mm) comes from the same
rules as the baseline, and every number the AI says must appear in the facts
it was given.

  prompt(course)                     -> the text sent to the model
  call(prompt_text)                  -> the model's reply (needs ANTHROPIC_API_KEY)
  to_content(course, wfs, reply)     -> course content, checked; ValueError lists every problem

Pure Python apart from the optional `anthropic` package.
"""
from __future__ import annotations

import copy
import json
import re

try:
    from . import computed_lesson as CL, course as C, rule_course as RCo, tutorial_content as TC, workflow as W
except ImportError:
    import computed_lesson as CL
    import course as C
    import rule_course as RCo
    import tutorial_content as TC
    import workflow as W

VERSION = 'course-ai-v2'      # v2: one tutorial for the whole project, parts built in place (2026-12-16)
MODEL = 'claude-opus-5-5'
MAX_SPEECH = 260

# Shared with the single-part generation prompt (worker.py); test_course.py
# checks that both state them.
TEACHING_RULES = """TEACHING RULES (the same as the player's)
- The learners are novices who do not know Blender. Use plain words; TALK LIKE A PERSON. Avoid lecture-like definitions.
- Never invent intent: do not guess why the original designer made the part this way, what it is for or how it is fabricated.
- Use only the numbers given in the facts below. Never round a measure into a new one and do not invent a rough ratio or magnitude.
- The "how" line of each step is shown verbatim by the player; do not repeat it in speech. Say what the step achieves for the learner.
- PROGRESSIVE DISCLOSURE: name a tool when it is first used; do not preview or name a tool introduced later.
- never say 'Your turn', never number steps as 'Step 2 of 8', never list keys in speech, do not greet or repeat the title.
- HUMAN MODELING LOGIC (user request 2026-12-19): write the way a person who models explains it, in the order a person thinks: start a part from a simple shape, size it, put it in place, shape its details, then copy, mirror or cut it. Every step that starts a part names the part and what it starts from ('Add the Runner (a cylinder)', 'Start the Piston from a cylinder'), never a nameless 'Add a cube'; every chapter, section or turn title says which part it works on, so the tree of sections and the notes read the same. Each step makes three things clear, so give its fields exactly: what is selected (vertex, edge, face or the whole object, and the mode), the command (its key or menu path and the value typed, with the same value and unit as the step's own text: spoken = shown), and the view that shows the change best (across a move or scale, along a rotation axis, straight at an inset face, from below for a face that points down). The player shows these as small pictures beside the step's big picture, so speech still never lists keys.
"""

TASK = """You are designing a procedural tutorial for a multi-part CAD model in Blender.
The modeling operations of every part are fixed and validated; you only decide how to teach them.
Focus on procedural learning: what the learner should do, notice and remember, and how the
skills carry over from part to part. Organise it like a hierarchical video tutorial
(course -> sections -> parts -> chapters -> learner turns -> steps).
It is ONE tutorial that reproduces the whole project in one Blender scene: each part is built
where the assembly has it (the player adds it in Object Mode at its place and turns it into place),
repeated parts are linked copies (Alt+D) typed into place, and each part is one chapter of the
tutorial that the learner can skip to. Your part_order is the order the parts are built in.

Decide:
1. part_order and sections across parts: group parts so that each section teaches one method,
   simple before complex, and a repeated method right after the part that introduced it.
2. treatment of each part:
   - "full": demonstrate every step (the first part that uses a method);
   - "guided": the same method as an earlier part; speak only what differs and refer to it;
   - "practice": the same operations as an earlier part with other numbers; the learner builds it
     in one turn, the demonstration is only a fallback.
   Every "guided" or "practice" part must set refers_to to a part taught EARLIER.
3. chapters inside each part: meaningful modeling stages (what the learner achieves), not one per operation.
4. turns: how much the learner does before checking; a turn ends where the shape can be checked.
5. key_steps: the few steps worth slowing down for (first use of a tool, a step that changes the shape a lot).
6. placement of each part in the assembly: "demo" (show linked copies once), "brief" (one sentence),
   or "practice" (the learner places the remaining copies).

Return ONLY one JSON object:
{"title": str, "overview": str,
 "sections": [{"title": str, "intro": str, "parts": [part, ...]}],
 "parts": {part: {
    "treatment": "full"|"guided"|"practice", "refers_to": part|null,
    "title": str, "intro": str,
    "chapters": [{"title": str, "first_step": step_id, "speech": str,
                  "beats": [{"step": step_id, "speech": str}]}],
    "turns": [{"title": str, "first_step": step_id}],
    "key_steps": [step_id, ...],
    "tips": {step_id: str},
    "placement": {"treatment": "demo"|"brief"|"practice", "speech": str}}}}
The first chapter and the first turn of a part start at its first step; first_step values increase.
"intro" is spoken when the part starts; chapter "speech" when the chapter starts; a beat after its step.
Keep every spoken text under 260 characters.
"""


def facts_for_prompt(course):
    f = course['facts']
    parts = {}
    for p in course['build_order']:
        x = f['parts'][p]
        parts[p] = {'name': RCo.pretty(p),
                    'method': x['method'], 'size_mm': x['size_mm'], 'operations': x['operations'],
                    'copies_in_assembly': x['instances'], 'sub_assemblies': x['assemblies'],
                    'stages': x['stages'],
                    'steps': [{'id': s['id'], 'stage': s['stage'], 'tool': s['tool'], 'how': s['how'],
                               'shape_after': s['after']} for s in x['states']]}
    return {'model': course['name'], 'parts_step_order': course['build_order'], 'parts': parts,
            'same_operations_other_numbers': f['same_operations'],
            'same_stages': f['same_stages'], 'relations': f['relations'],
            'unresolved_instances': f['unresolved_count']}


def prompt(course):
    return TASK + '\n' + TEACHING_RULES + '\nFACTS (JSON):\n' + json.dumps(facts_for_prompt(course), ensure_ascii=False)


def call(prompt_text, model=MODEL, max_tokens=16000):
    import anthropic                                   # optional dependency
    client = anthropic.Anthropic()
    msg = client.messages.create(model=model, max_tokens=max_tokens,
                                 messages=[{'role': 'user', 'content': prompt_text}])
    return ''.join(b.text for b in msg.content if getattr(b, 'type', '') == 'text')


def parse(reply):
    text = reply.strip()
    m = re.search(r'\{.*\}', text, re.S)
    if not m:
        raise ValueError('no JSON object in the reply')
    return json.loads(m.group(0))


# --------------------------------------------------------------- checking

NUM = re.compile(r'(?<![\w.])\d+(?:\.\d+)?')
WORDS = re.compile(r"Your turn|Step \d+ of \d+", re.I)


def allowed_numbers(course, part=None):
    text = json.dumps(facts_for_prompt(course))
    nums = {float(x) for x in NUM.findall(text)}
    nums |= {float(k) for k in range(0, 11)}
    return nums


def _spoken(pc):
    out = [('intro', pc.get('intro', ''))]
    for c in pc.get('chapters', []):
        out.append(('chapter ' + c.get('title', ''), c.get('speech', '')))
        out += [('beat ' + str(b.get('step')), b.get('speech', '')) for b in c.get('beats', [])]
    out += [('tip ' + k, v) for k, v in (pc.get('tips') or {}).items()]
    out.append(('placement', (pc.get('placement') or {}).get('speech', '')))
    return out


def problems(course, reply):
    """Every rule the reply breaks (an empty list means usable)."""
    bad = []
    nums = allowed_numbers(course)
    spoken = [('course overview', reply.get('overview', ''))] + [('section ' + s.get('title', ''), s.get('intro', ''))
                                                                  for s in reply.get('sections', [])]
    for p, pc in (reply.get('parts') or {}).items():
        spoken += [(f'{p} {k}', v) for k, v in _spoken(pc)]
    for where, s in spoken:
        if len(s) > MAX_SPEECH:
            bad.append(f'{where}: longer than {MAX_SPEECH} characters')
        if WORDS.search(s or ''):
            bad.append(f'{where}: uses a forbidden phrase')
        for x in NUM.findall(s or ''):
            if float(x) not in nums:
                bad.append(f'{where}: number {x} is not in the facts')
    return bad


def _ranges(ids, starts, what):
    if not starts or starts[0] != ids[0]:
        raise ValueError(f'{what}: must start at the first step {ids[0]}')
    pos = [ids.index(s) if s in ids else -1 for s in starts]
    if -1 in pos or pos != sorted(set(pos)):
        raise ValueError(f'{what}: first_step values must be known steps, increasing')
    return [ids[a:b] for a, b in zip(pos, pos[1:] + [len(ids)])]


def part_content(wf, pc, title):
    """Content v1 for one part from the AI's decisions; operation text from the rules."""
    scale = wf.get('source_scale', {}).get('mm_per_unit', 1.)
    ids = [op['id'] for op in wf['operations']]
    keys = set(pc.get('key_steps') or [])
    unknown = keys - set(ids) | set(pc.get('tips') or {}) - set(ids)
    if unknown:
        raise ValueError(f'unknown step ids {sorted(unknown)[:3]}')
    practice = pc.get('treatment') == 'practice'
    steps = {}
    for op in wf['operations']:
        tool, key, how = CL.mechanics(op, scale)
        k = op['id'] in keys and not practice
        steps[op['id']] = {'title': op.get('label') or tool, 'tool': tool, 'shortcut': key, 'how': how[:200],
                           'emphasis': 'key' if k else 'routine', 'duration': 6 if k else 3}
        tip = (pc.get('tips') or {}).get(op['id'])
        if tip:
            steps[op['id']]['tip'] = tip
    chapters = []
    starts = [c['first_step'] for c in pc['chapters']]
    for n, (c, members) in enumerate(zip(pc['chapters'], _ranges(ids, starts, 'chapters'))):
        script = []
        speech = c.get('speech', '')
        if n == 0 and pc.get('intro'):
            speech = (pc['intro'] + ' ' + speech).strip()
        if speech:
            script.append({'step_id': members[0], 'phase': 'TOOL', 'target': 'overview', 'title': c['title'],
                           'caption': '', 'speech': speech, 'confirm': False})
        for b in c.get('beats', []):
            if b.get('step') not in members:
                raise ValueError(f"beat on {b.get('step')} is outside chapter {c['title']!r}")
            script.append({'step_id': b['step'], 'phase': 'WHY', 'target': 'result', 'title': steps[b['step']]['tool'],
                           'caption': '', 'speech': b['speech'], 'confirm': False})
        chapters.append({'id': f'c{n + 1}', 'title': c['title'], 'source': 'ai-inferred', 'step_ids': members,
                         'reasoning': c.get('speech') or (pc.get('intro') if n == 0 else '') or c['title'],
                         'script': script})
    turns = [{'id': f'u{n + 1}', 'title': t['title'], 'step_ids': m}
             for n, (t, m) in enumerate(zip(pc['turns'], _ranges(ids, [t['first_step'] for t in pc['turns']], 'turns')))]
    return {'format': TC.FORMAT, 'generator': {'name': 'ai', 'version': VERSION},
            'workflow_operations_hash': W.operations_hash(wf), 'title': title,
            'overview': pc.get('intro', ''), 'chapters': chapters, 'follow_units': turns, 'steps': steps}


def to_content(course, workflows, reply, generator=None):
    """Course content from a parsed reply; raises ValueError with all problems."""
    bad = problems(course, reply)
    order = [p for s in reply.get('sections', []) for p in s.get('parts', [])]
    parts = {}
    opening = {s['parts'][0]: s.get('intro', '') for s in reply.get('sections', []) if s.get('parts')}
    for p in order:
        pc = copy.deepcopy((reply.get('parts') or {}).get(p))
        if pc and opening.get(p):                      # a section's intro opens its first part
            pc['intro'] = (opening[p] + ' ' + pc.get('intro', '')).strip()
        if not pc:
            bad.append(f'{p}: no decisions')
            continue
        try:
            content = part_content(workflows[p], pc, pc.get('title') or RCo.pretty(p))
        except (ValueError, KeyError) as e:
            bad.append(f'{p}: {e}')
            continue
        parts[p] = {'treatment': pc.get('treatment'), 'refers_to': pc.get('refers_to'),
                    'intro': pc.get('intro', ''), 'placement': copy.deepcopy(pc.get('placement') or {}),
                    'content': content}
    out = {'format': C.CONTENT_FORMAT,
           'generator': dict(generator or {}, name='ai', version=VERSION),
           'course_hash': C.course_hash(course),
           'title': reply.get('title') or f"{course['name']} engine", 'overview': reply.get('overview', ''),
           'part_order': order,
           'sections': [{'id': f's{k + 1}', 'title': s.get('title', ''), 'intro': s.get('intro', ''),
                         'parts': list(s.get('parts', []))} for k, s in enumerate(reply.get('sections', []))],
           'parts': parts}
    if not bad:
        try:
            C.check(course, workflows, out)
        except ValueError as e:
            bad.append(str(e))
    if bad:
        raise ValueError('; '.join(bad))
    return out
