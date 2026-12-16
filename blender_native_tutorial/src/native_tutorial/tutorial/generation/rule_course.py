"""Rule-based course content (P2 baseline, 2026-12-16): no AI.

Each part is taught with the P1 rules (rule_content.py, unchanged); the
course rules below only put the parts in a row. They use the same facts as
the AI version and are applied the same way to every course.
"""
from __future__ import annotations

try:
    from . import course as C, rule_content as RC
except ImportError:
    import course as C
    import rule_content as RC

VERSION = 'course-rules-v1'
RULES = [
    'C1 Part order: the order in which parts first appear in the STEP file.',
    'C2 Sections: one section per part, titled with the part name.',
    'C3 Every part is taught in full with the P1 rules (R1–R9); no part refers to another.',
    'C4 The first chapter opens with a fixed sentence: part k of n, its name and how many copies the assembly uses.',
    'C5 Placement: a part used more than once ends with a fixed sentence about linked copies (Alt+D); a part used once ends with a fixed sentence about moving it into place.',
]


def pretty(part):
    return part.split('_', 1)[1].replace('_', ' ') if '_' in part else part


def generate(course, workflows, title=None):
    order = list(course['build_order'])                                   # C1
    n = len(order)
    parts, sections = {}, []
    for k, p in enumerate(order):
        name = pretty(p)
        content = RC.generate(workflows[p], name)                         # C3
        copies = len(course['parts'][p]['instances'])
        first = content['chapters'][0]['script'][0]
        first['speech'] = (f'Part {k + 1} of {n}: {name}. The assembly uses {copies} of it. '
                           + first['speech'])                             # C4
        if copies > 1:                                                    # C5
            placement = {'treatment': 'demo',
                         'speech': f'This part is used {copies} times. Make the other copies with Duplicate Linked (Alt+D) and move each into place.'}
        else:
            placement = {'treatment': 'brief', 'speech': 'This part is used once. Move it into place in the assembly.'}
        parts[p] = {'treatment': 'full', 'refers_to': None, 'intro': '', 'placement': placement, 'content': content}
        sections.append({'id': f's{k + 1}', 'title': name, 'intro': '', 'parts': [p]})   # C2
    return {'format': C.CONTENT_FORMAT, 'generator': {'name': 'rules', 'version': VERSION, 'rules': RULES},
            'course_hash': C.course_hash(course),
            'title': title or f"{course['name']} engine",
            'overview': f"Rebuild {n} parts of the {course['name']} engine, one after the other.",
            'part_order': order, 'sections': sections, 'parts': parts}
