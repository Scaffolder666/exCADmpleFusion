"""What a step leaves that one does not see: it worked, but the picture looks as before (the "gulf of evaluation").
The teacher's hand goes back to the model and shows it (user decision 2027-01-01). Pure logic; no Blender API."""
from . import cutting
from .performing import beat


def kind(steps, index, need, last=True, ahead=False):
    """Which result is easily missed after this action: 'cut', 'copy', 'sides', 'start', or ''. need: the action just done;
    last: it ends the step; ahead: the learner went on to the end of the step by themselves."""
    step = steps[index]
    if need == 'copy_here' and not ahead:
        return 'copy'
    if not last:
        return ''
    if cutting.result(steps, index):
        return 'cut'
    if step.get('operator') == 'mesh.normals_make_consistent':
        return 'sides'
    later = steps[index + 1] if index + 1 < len(steps) else {}
    if step.get('operator') == 'object.primitive_add' and later.get('operator') == 'mesh.draw_outline' and later.get('object') == step.get('object'):
        return 'start'                  # a tiny square in the middle of everything
    return ''


def beats(steps, index, found, line=False, names=True):
    """The sentences and gestures. line: there is an edge of the cut to draw along; names: the list of all parts is open."""
    if found == 'cut':
        done, piece = cutting.result(steps, index).split('. ', 1)
        return [beat(done + '.', 'rim', 'trace') if line else beat(done + '.', 'part', 'circle'), beat(piece, 'part' if steps[index].get('put_away') else 'piece', 'circle')]
    if found == 'copy':
        many = (steps[index].get('args') or {}).get('with')
        return [beat('The copies are in the same place.' if many else 'The copy is in the same place.', 'pick', 'circle')] + (
            [beat(f"The list of parts has {'them all' if many else 'both'}.", 'outliner', 'rest')] if names else [])
    if found == 'sides':
        return [beat('It looks the same. Now every side faces outward.', 'part', 'circle')]
    return [beat('Here it is: a small square to start from.', 'part', 'circle')] if found == 'start' else []


def words(beats):
    """All of it, for the card."""
    return ' '.join(b['say'] for b in beats)
