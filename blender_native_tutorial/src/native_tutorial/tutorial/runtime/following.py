"""What to say when the learner is not where the lesson thinks they are (user request 2026-12-25): each
step builds on the one before, so a tool used on one face of four gives another shape. Pure wording;
blender_adapter reads the learner's state, and nothing here or there changes it."""

BACK = 'Press Ctrl+Z until the {what} is back'


def _marked(n, kind):
    return f'marked {kind[:-1]}' if n == 1 else f'{n} marked {kind}'


def selection(picked, changed):
    """picked: (right ones, wanted, others, 'faces' or 'edges'), as the tool was used if `changed`, else now.
    {'key', 'title', 'text'}, or None when it is right."""
    got, wanted, extra, kind = picked[:4]
    if got == wanted and not extra:
        return None
    marked, one = _marked(wanted, kind), kind[:-1]
    if not changed:
        text = (f'You have {got} of {wanted}. Hold Shift and click the others.' if 0 < got < wanted else
                f'Something else is selected too. Click the marked {one} again' + (', then the others with Shift.' if wanted > 1 else '.') if got else
                f'Click the marked {one}.' if wanted == 1 else 'Click one, then hold Shift and click the others.')
        return {'key': 'select', 'title': f'First select the {marked}', 'text': text, 'slip': bool(extra)}
    said = (f'Only {got} of the {marked} {"was" if got == 1 else "were"} selected' if 0 < got < wanted else
            f'More than the {marked} was selected' if got else f'The {marked} {"was" if wanted == 1 else "were"} not selected')
    return {'key': 'undo', 'title': 'Try again', 'text': f'{said}, so the tool made another shape. {BACK.format(what="shape")}, then select the {marked}.'}


def verdict(phase, ok, fix):
    """The one word on the learner's card, so that nobody has to guess (user request 2026-12-28): 'watch' while the
    teacher shows, 'yours', 'wrong' once something was done that has to be done again or further, 'right'."""
    if ok:
        return 'right'
    if fix and (fix['key'] in ('undo', 'more') or fix.get('slip')):
        return 'wrong'
    return 'watch' if phase == 'show' else 'yours'


def part(name, moved=(), ready=False, listed=''):
    """name: the part this step is about; moved: other parts that are no longer where they were;
    ready: the learner has clicked this part, and only it; listed: its name in their own list, when others cover it."""
    if moved:
        what = f'the {moved[0]}' if len(moved) == 1 else f'{len(moved)} other parts'
        return {'key': 'undo', 'title': 'Try again',
                'text': f'That changed {what}, not only the {name}. {BACK.format(what="part") if len(moved) == 1 else "Press Ctrl+Z until they are back"}, then click the {name}.'}
    it, gets = ('them', 'They get') if name.endswith('s') and not name.endswith('ss') else ('it', 'It gets')
    if listed and not ready:
        return {'key': 'part', 'title': f'First click {listed}',
                'text': f'The {name} {"are" if it == "them" else "is"} hidden behind another part. In the list at the top right, scroll to the name {listed} and click it.'}
    return None if ready else {'key': 'part', 'title': f'First click the {name}', 'text': f'This step is about the {name}, so click {it} in the picture. {gets} an orange outline.'}


def several(got, wanted, other, dropped):
    """Selecting a set of parts. got: how many of the wanted are selected; other: something else is, too; dropped: the last click let go of the others."""
    if got == wanted and not other:
        return None
    if other:
        return {'key': 'part', 'title': 'Select only these parts', 'text': 'Something else is selected too. Click one of these parts again, then the others with Shift.', 'slip': True}
    if dropped:
        return {'key': 'part', 'title': 'Hold Shift as you click', 'text': f'You have {got} of {wanted}. Without Shift, the others are let go. Hold Shift and click them again.', 'slip': True}
    return None


def some_copied():
    return {'key': 'undo', 'title': 'Try again', 'text': 'Only some of the parts were copied. Press Ctrl+Z, then select them all and copy again.'}


def other_way(axis, before, now, goal, tol):
    """Whether another coloured handle was used than the one for `axis` (0, 1, 2): the part got further from
    its goal along another axis, and no nearer along this one. Middles or sizes, as three numbers."""
    off = [(abs(b - g), abs(n - g)) for b, n, g in zip(before, now, goal)]
    return off[axis][1] > .75 * off[axis][0] and any(n > b + t for i, ((b, n), t) in enumerate(zip(off, tol)) if i != axis)


def handle(did, hand):
    """did: 'moved', 'turned' or 'resized'; hand: what the step asks for ('Drag the red arrow')."""
    hand = hand.split('▸')[-1].strip().replace(' • ', ', ')
    return {'key': 'undo', 'title': 'Try again', 'text': f'That {did} it another way. Press Ctrl+Z, then {hand[:1].lower()}{hand[1:]}.'}


def finished(title, whole, unsaved):
    """(title, line) after the last step. whole: every part of the lesson is in the learner's own scene."""
    return ((f'You built it: {title}' if whole else f'The whole model: {title}'),
            'Hold the mouse wheel and drag to look at it from every side.' + (' To keep it, press Ctrl+S.' if unsaved else ''))


QUIET = 6.      # seconds without a click or key: the learner may be looking for what to do


def unfinished(fix):
    """Right so far, only not far enough: no mistake. The card says so, but the light and the hand wait for a pause."""
    return bool(fix) and fix['key'] == 'more' and fix['title'] == 'A little further'


def working(asked, touched, now, busy=False):
    """Is the learner at work on what was asked at `asked`? Then nothing points or darkens: the picture is theirs.
    touched: their last click or key (the end of the click before does not count); busy: a tool is in its drag."""
    return asked is not None and touched is not None and touched >= asked + .3 and (busy or now - touched < QUIET)


def shift(box, want, most):
    """How far the learner's part (lo, hi) is from where the lesson has it, when it is that part, put near its place by eye.
    None when it is not: another size, or farther than `most`."""
    (lo, hi), size = box, [h - l for l, h in zip(want['lo'], want['hi'])]
    span = max(size) or 1.
    if any(abs((h - l) - s) > .3 * s + .02 * span for l, h, s in zip(lo, hi, size)):
        return None
    by = [((l + h) - (a + b)) / 2 for l, h, a, b in zip(lo, hi, want['lo'], want['hi'])]
    return by if max(map(abs, by)) <= max(most, .6 * span) else None


def not_there(kind, hand, over, keys=''):
    """A whole part moved, turned or sized the right way, but not to its goal: go on from where it is, without Ctrl+Z.
    hand: what the step asks for ('Drag the red arrow'); over: past the goal, or too big; keys: pulled with S, then this."""
    colour = next((c for c in ('red', 'green', 'blue') if c in hand), '')
    grip = f'the {colour} ' + {'obj_translate': 'arrow', 'obj_rotate': 'ring', 'obj_resize': 'box'}[kind]
    if keys:
        do = f'Press S, then {keys}, and move the mouse {"nearer to it" if over else "farther away"}'
    elif kind == 'obj_rotate':
        do = f'Turn {grip} {"back a little" if over else "a little more"}'
    else:
        back = 'a little toward the middle' if kind == 'obj_resize' else 'back a little'      # also when it was to be made smaller
        do = f'Drag {grip} {back if over else "a little more"}'
    was = {'obj_translate': 'That went too far', 'obj_rotate': 'It turned too far', 'obj_resize': 'It is too big'}[kind]
    fits = 'is at' if kind == 'obj_translate' else 'fits'
    return {'key': 'more', 'title': 'A little back' if over else 'A little further',
            'text': (was + '. ' if over else '') + f'{do}, until it {fits} the coloured shape.'}


def other_setting(setting, wanted):
    """A Boolean's piece or operation is not the one of the lesson. The hand stays at it."""
    if setting == 'operation':
        return {'key': 'more', 'title': f'Choose {wanted}', 'say': f'Not that one. This one: {wanted}.', 'text': f'In the modifier panel, click {wanted}. The other buttons do not make this shape.'}
    return {'key': 'more', 'title': 'That is another part', 'say': f'That is another part. Click here again, and choose {wanted}.', 'text': f'Click the Object box again and choose {wanted}.'}


def other_modifier(got, wanted):
    return {'key': 'undo', 'title': 'That is another tool', 'text': f'You added “{got}”. Press Ctrl+Z, then choose {wanted}.'}


DRAWN = {'away': ('That is another place', 'draw it again in the yellow box'),
         'small': ('A little too small', 'draw it again, from corner to corner of the yellow box'),
         'big': ('A little too big', 'draw it again, from corner to corner of the yellow box'),
         'flat': ('A little too flat', 'draw it again. After you let go, move up to the top of the yellow box, then click'),
         'tall': ('A little too tall', 'draw it again. After you let go, move up only to the top of the yellow box, then click')}


def drawn(what):
    """A shape drawn on a face, but not close enough (new_shape.drawn)."""
    title, do = DRAWN[what]
    return {'key': 'undo', 'title': title, 'text': f'Press Ctrl+Z, then {do}.'}


def add_again(kind):
    return {'key': 'undo', 'title': 'Try again', 'text': f'The {kind} does not have the right size yet. Press Ctrl+Z and add it again: its numbers are in the small panel at the bottom left.'}


def near(share, operator='', same=False):
    """Pulled about as far as the teacher did: by eye is good enough. A bevel is a thin strip, so its width may
    differ more. `same`: what is left cannot be seen on the learner's screen."""
    low, high = (.5, 2) if operator == 'mesh.bevel' else (.8, 1.25)
    return low <= share <= high or same and .3 <= share <= 2.5


def pulled(share, operator):
    """share: how much of the way a face was pulled out, its border drawn inward or its edges cut off; 1 when it is there."""
    if operator == 'mesh.bevel':
        return {'key': 'undo', 'title': 'Try again', 'text': f'That edge is too {"wide" if share > 1 else "thin"}. Press Ctrl+Z, then drag a little {"less" if share > 1 else "more"}.'}
    if share > 1:
        return {'key': 'undo', 'title': 'Try again', 'text': 'That went too far. Press Ctrl+Z, then drag a little less.'}
    return {'key': 'more', 'title': 'A little further', 'text': 'Drag the yellow circle inward again, until the border meets the coloured line.' if operator == 'mesh.inset' else
            'Drag the yellow plus again, until it reaches the coloured shape.'}


def missing():
    return {'key': 'missing', 'title': 'Some parts are missing', 'text': 'This step needs parts that are not in your scene yet. Click an earlier card in the list to make them first.'}


def welcome_back(name):
    """The tutorial is opened again, but the parts made last time are not in the scene."""
    return (f'Last time you got to the {name}. To go on from there, open your own file first: File, then Open Recent. '
            'Then open this tutorial again. No file? Start again from the start.')


def mode(name):
    return {'key': 'mode', 'title': f'First go back to {name}', 'text': f'Choose {name} in the menu at the top left. This step only works there.'}


def modifier_added(steps, index, now, before):
    """Has this step's modifier been added? A part often gets several of one kind (four Booleans), so an earlier one does
    not count: there are as many as the lesson has by now, or more than when the step began (an earlier one was skipped)."""
    step = steps[index]
    kind, part = step['args'].get('type'), step.get('object')
    wanted, names = 0, set()
    for s in steps[:index + 1]:
        if s.get('object') != part:continue
        a = s.get('args') or {}
        if s.get('operator') == 'object.modifier_add' and a.get('type') == kind:
            wanted += 1;names.add(a.get('name'))
        elif s.get('operator') == 'object.modifier_apply' and a.get('name') in names:
            wanted -= 1;names.discard(a.get('name'))
    return now >= max(1, wanted) or before is not None and now > before


def copied_from(steps, name, known):
    """What is `known` of this part, or of the one that it, or the part it was copied from, is a copy of; None when nothing is."""
    first = {}
    for s in steps:
        if s.get('operator') == 'object.duplicate':
            first[s['object']] = s['args']['source']
            first.update((w['object'], w['source']) for w in s['args'].get('with') or ())
    seen = set()
    while name not in known and name in first and name not in seen:
        seen.add(name)
        name = first[name]
    return known.get(name)
