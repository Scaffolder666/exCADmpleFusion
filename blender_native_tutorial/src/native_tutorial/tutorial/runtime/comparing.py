"""Hold to compare: on their turn the learner lays the finished part over their own work, for as long as the button is down
(user decision 2027-01-02). Which shape that is, what it may be called and when it goes. Pure logic; no Blender API."""
from . import learner_lock

ORIGINAL, RECONSTRUCTION = 'Original', 'Reconstruction'


def finished(steps, index):
    """The step that leaves the finished part this step works on, or None. A piece that cuts, or that is joined to another
    part, is not in the finished model: it is the part it went into."""
    name, seen = steps[index].get('object'), set()
    while name is not None and name not in seen:
        seen.add(name)
        into = next((s.get('object') for s in steps if s.get('object') != name and name in uses(s)), None)
        if into is None:
            return next((i for i in range(len(steps) - 1, -1, -1) if steps[i].get('object') == name and steps[i].get('frames')), None)
        name = into
    return None


def uses(step):
    """The other parts that this step takes into its own."""
    args = step.get('args') or {}
    if step.get('operator') == 'object.join':
        return args.get('parts') or ()
    chosen = (args.get('settings') or {}).get('object') if step.get('operator') == 'object.modifier_set' else None
    return (chosen['part'],) if isinstance(chosen, dict) and chosen.get('part') else ()


def title(lesson):
    """A recording in Blender ends in the very model; anything else was rebuilt from shapes, or its lesson does not say."""
    return ORIGINAL if lesson.get('modular') == 'recorded' else RECONSTRUCTION


def possible(state):
    """Only on the learner's own turn, and only in a lesson made of parts: a single part is traced wherever the learner has
    put theirs, so a part out of place would look right."""
    turn, lesson = state.get('turn'), state.get('lesson')
    return bool(state.get('hud_open') and lesson and lesson.get('project') and turn and turn.get('phase') == 'you' and turn['first'] >= 0
                and not state.get('overview_active') and finished(lesson['steps'], turn['first']) is not None)


def begin(state):
    """What was the case when the button went down; held() compares with it."""
    return {'turn': state['turn'], 'lesson': state['lesson'], 'playing': state.get('playing'), 'at': state.get('elapsed')}


def held(state):
    """Still held down: another turn, a jump, a pause, another lesson or a closed player all end it by themselves."""
    was = state.get('compare')
    return bool(was and possible(state) and was['turn'] is state['turn'] and was['lesson'] is state['lesson']
                and was['playing'] == state.get('playing') and was['at'] == state.get('elapsed'))


def goes_on(kind, value, over_button):
    """Does this event leave the button held? Letting go, leaving it and another window in front end it."""
    return kind != 'WINDOW_DEACTIVATE' and not (kind == 'LEFTMOUSE' and value == 'RELEASE') and over_button


def keeps_back(kind, value):
    """While held one only looks: turning the view works, a key or a click does not reach the learner's model."""
    return learner_lock.keeps_back(kind, value, True)
