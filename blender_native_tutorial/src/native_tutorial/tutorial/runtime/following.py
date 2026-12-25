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
                f'Click the marked {one}.' if wanted == 1 else f'Click one, then hold Shift and click the others.')
        return {'key': 'select', 'title': f'First select the {marked}', 'text': text}
    said = (f'Only {got} of the {marked} {"was" if got == 1 else "were"} selected' if 0 < got < wanted else
            f'More than the {marked} was selected' if got else f'The {marked} {"was" if wanted == 1 else "were"} not selected')
    return {'key': 'undo', 'title': 'Go back a little', 'text': f'{said}, so the tool made another shape. {BACK.format(what="shape")}, then select the {marked}.'}


def part(name, moved=(), ready=False):
    """name: the part this step is about; moved: other parts that are no longer where they were;
    ready: the learner has clicked this part, and only it."""
    if moved:
        what = f'the {moved[0]}' if len(moved) == 1 else f'{len(moved)} other parts'
        return {'key': 'undo', 'title': 'Go back a little',
                'text': f'That changed {what}, not only the {name}. {BACK.format(what="part") if len(moved) == 1 else "Press Ctrl+Z until they are back"}, then click the {name}.'}
    return None if ready else {'key': 'part', 'title': f'First click the {name}', 'text': f'This step is about the {name}, so click it in the picture. It gets an orange outline.'}


def mode(name):
    return {'key': 'mode', 'title': f'First go back to {name}', 'text': f'Choose {name} in the menu at the top left. This step only works there.'}
