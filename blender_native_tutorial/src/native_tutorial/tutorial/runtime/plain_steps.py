"""Plain words for the steps of a recorded lesson that was exported without the Studio's wording: one
sentence that says what to do with the shape, no keys and no numbers (user rules 2026-12-24), so its
steps get the same picture card as a worded lesson. The author's own texts always win. No Blender API."""
import re

from .outline import plain

THINGS = {'FACE': 'face', 'EDGE': 'edge', 'VERT': 'point'}
ADDED = {'ARRAY': 'Give the {name} an Array: the tool that makes copies in a row.',
         'MIRROR': 'Give the {name} a Mirror: the tool that makes the same shape on the other side.',
         'BOOLEAN': 'Give the {name} a Boolean: the tool that uses one part to change another.',
         'BEVEL': 'Give the {name} a Bevel: the tool that rounds sharp edges.',
         'SOLIDIFY': 'Give the {name} a Solidify: the tool that makes a thin sheet thick.',
         'SUBSURF': 'Give the {name} a Subdivision Surface: the tool that makes a shape smooth.'}
SET = {'ARRAY': 'Set how far apart the copies are, so they land on the coloured shape.',
       'MIRROR': 'Choose the direction, so the copy lands on the coloured shape.',
       'BEVEL': 'Set how wide the rounded edges are.', 'SOLIDIFY': 'Set how thick the sheet gets.',
       'SUBSURF': 'Set how smooth the shape gets.'}
MESH = {'mesh.extrude_region_move': 'Pull the marked {thing} until it reaches the coloured shape.',
        'mesh.extrude_region': 'Pull the marked {thing} until it reaches the coloured shape.',
        'mesh.inset': 'Make a smaller copy of the marked {thing} inside it.',
        'mesh.bevel': 'Round the edges of the marked {thing}.',
        'mesh.subdivide': 'Split the marked {thing} into smaller ones, to have more to shape.',
        'mesh.loopcut_slide': 'Cut a new line around the shape.',
        'mesh.spin': 'Sweep the marked {thing} around in a circle.',
        'mesh.duplicate_move': 'Copy the marked {thing} and put the copy on the coloured shape.',
        'mesh.delete': 'Delete the marked {thing}.',
        'mesh.draw_outline': 'Draw the outline from corner to corner.',
        'mesh.merge': 'Join the marked points into one.',
        'mesh.bridge_edge_loops': 'Fill the gap between the two marked outlines.',
        'transform.resize': 'Resize the marked {thing} until it matches the coloured shape.',
        'transform.translate': 'Move the marked {thing} onto the coloured shape.',
        'transform.rotate': 'Turn the marked {thing} until it matches the coloured shape.',
        'transform.shrink_fatten': 'Push the marked {thing} until it matches the coloured shape.',
        'curve.point_move': 'Move the marked point onto the coloured line.',
        'object.curve_settings': 'Make the line thick, like a wire.',
        'object.curve_add': 'Add a line. It will become the {name}.',
        'object.join': 'Join the selected parts into one.',
        'object.apply_all': 'Select the pieces and make their cuts stay. Nothing moves.',
        'object.convert': 'Turn the {name} into a normal shape that can be edited.'}


KEYS = r' ?\((?:[A-Z]|(?:Ctrl|Shift|Alt)\+[^)]*|[^()]*▸[^()]*)\)'      # the key or menu a recorded title ends with
TITLES = ((r'^Rotate the (.+) [-−]?[\d.]+° around [XYZ]$', r'Turn the \1'), (r'^Scale the (.+)$', r'Resize the \1'),
          (r'^Bevel$', 'Round the edges'), (r'^Spin$', 'Sweep the edge round'),
          (r'^Recalculate Outside$', 'Turn all faces outward'))


def task(title):
    """A recorder's title as a task: no angle, no axis, no key (user rule 2026-12-24); the card's tool line says those."""
    text = re.sub(KEYS, '', title).strip()
    for found, said in TITLES:
        text = re.sub(found, said, text)
    return text or title


def modifier_kind(steps, index):
    """The type of the modifier a step sets, from the step that added it."""
    step = steps[index]
    name = (step.get('args') or {}).get('name')
    return next((str(a.get('type')) for a in ((s.get('args') or {}) for s in reversed(steps[:index + 1])
                 if s.get('operator') == 'object.modifier_add' and s.get('object') == step.get('object')) if a.get('name') == name), '')


def sentence(steps, index):
    step = steps[index]
    args, operator = step.get('args') or {}, str(step.get('operator'))
    name = plain(step.get('part')).lower() or 'part'
    if operator == 'object.primitive_add':
        kind = str(args.get('kind') or 'shape').replace('_', ' ').replace('uv ', '').replace('ico ', '')
        return f'Add a {kind}. It will become the {name}.'
    if operator == 'object.primitive_draw':
        return {'push': f'Draw the {name} on this face. You push it in next.',
                'beside': f'Draw the {name} on the floor beside the model, where nothing hides it. You move it in next.'}.get(
                    args.get('place'), f'Draw the {name} right where it goes.')
    if operator == 'object.transform':
        if args.get('transform') == 'translate':
            before = steps[index - 1] if index else {}
            if before.get('object') == step.get('object') and (before.get('args') or {}).get('place') == 'push':
                return f'Push the {name} straight in, onto the coloured shape.'
            return f'Move the {name} onto the coloured shape.'
        if args.get('transform') == 'rotate':
            return f'Turn the {name} the way the curved arrow shows, until it fits the coloured shape.'
        values = [abs(float(v)) for v in args.get('value') or [1]]
        return f"{'Shrink' if max(values) <= 1 else 'Stretch'} the {name} to fill the coloured shape."
    if operator == 'object.duplicate':
        source = plain(next((s.get('part') for s in steps if s.get('object') == args.get('source') and s.get('part')), '')).lower()
        return f'Copy the {source or name} and put the copy on the coloured shape.'
    if operator == 'object.transform_apply':
        what = 'size' if args.get('scale') else 'angle' if args.get('rotation') else 'place'
        return f'Save this {what} as the normal one, so the next tools work evenly. Nothing moves.'
    if operator == 'object.modifier_add':
        return ADDED.get(args.get('type'), 'Add this modifier to the {name}.').format(name=name)
    if operator == 'object.modifier_set':
        kind = modifier_kind(steps, index)
        if kind == 'BOOLEAN':
            settings = args.get('settings') or {}
            pointed = settings.get('object')
            pointed = pointed.get('part') if isinstance(pointed, dict) else None
            other = plain(next((s.get('part') for s in steps if s.get('object') == pointed and s.get('part')), '')).lower()
            if other:
                return {'UNION': f'Pick the {other}, to join them to the {name}.',
                        'INTERSECT': f'Pick the {other}, to keep only what is inside both shapes.'}.get(
                            settings.get('operation'), f'Pick the {other}, to cut that shape out of the {name}.')
        return SET.get(kind, 'Set the modifier until it matches the coloured shape.')
    if operator == 'object.modifier_apply':
        return f'Make the change to the {name} permanent.'
    select = _selected(steps, index)
    mode = select.get('mode') if isinstance(select, dict) else {'all_edges': 'EDGE', 'all_verts': 'VERT'}.get(select, 'FACE')
    many = not isinstance(select, dict) or len(select.get('indices') or [0, 0]) > 1
    thing = THINGS.get(mode, 'part') + ('s' if many else '')
    text = 'Round the marked {thing}.' if operator == 'mesh.bevel' and mode == 'EDGE' else MESH.get(operator)
    if not text:
        return ''
    text = text.format(thing=thing, name=name)
    return text.replace('it reaches', 'they reach').replace('it matches', 'they match').replace('inside it', 'inside them') if many and '{thing}' in MESH[operator] else text


def _selected(steps, index):
    """The step's selection; one kept from the step before is that step's (so one face stays 'the marked face')."""
    part = steps[index].get('object')
    while steps[index].get('select') == 'keep':
        index = next((i for i in range(index - 1, -1, -1) if steps[i].get('object') == part), None)
        if index is None:
            return 'keep'
    return steps[index].get('select')


def fill(lesson):
    """Adds the sentence to every step that has none, and spells part names in titles as words. In memory only."""
    steps = lesson.get('steps') or []
    if not any(s.get('rec') is not None for s in steps):       # not a recording: it has its own texts
        return lesson
    names = sorted({str(s['part']) for s in steps if s.get('part')}, key=len, reverse=True)
    for index, step in enumerate(steps):
        said = str(step.get('do') or '').strip()
        if not said or step.get('operator') == 'object.modifier_set' and said.rstrip('.') == str(step.get('title') or '').strip().rstrip('.'):     # a title is no sentence
            text = sentence(steps, index)
            if text:
                step['do'] = text
                if said:       # the title named the modifier; the picked part says what the step is about
                    step['title'] = text.partition(',')[0].rstrip('.')
        if step.get('do'):          # "Servo horns.005" is a name for the computer
            for name in names:
                if re.search(r'\.\d{3}$', name):
                    step['do'] = step['do'].replace(name, plain(name).lower())
        title = task(str(step.get('title') or ''))
        for name in names:
            title = re.sub(r'(?<!\w)' + re.escape(name) + r'(?!\w)', plain(name).lower(), title)
        if title:
            step['title'] = title[0].upper() + title[1:]
    return lesson
