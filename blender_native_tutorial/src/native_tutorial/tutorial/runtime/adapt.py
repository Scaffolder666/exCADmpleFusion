"""Adaptive turn size for Practice mode (user-approved 2026-12-06). Pure.

The learner never chooses how much the teacher shows before their turn; the
player adapts it from how the previous turns went, silently (no UI text):

* Start at one UI action per turn (user decision 2026-12-08: learners do not
  know Blender): the teacher shows one action (Tab, the tool, the select mode,
  the selection, the operation), then waits for the learner to do it.
* Clean turns in a row (matched, no Replay, no Skip, no struggle) -> one level
  larger: action -> pair of actions (mode + tool, select mode + selection) ->
  step -> feature -> whole decision. Finer levels need longer clean streaks.
* Asking for more (Replay or How) -> one level smaller, at once.
* A struggling turn (Skip, two or more Replays, over 60 s without a match,
  or a wrong shape for over 20 s) -> one level smaller, at once.
* At most one level per turn.
"""

LEVELS=('ACTION','PAIR','STEP','FEATURE','CHAPTER')
FINE_LEVELS=('ACTION','PAIR')     # holds inside a step's demonstration
START_LEVEL='ACTION'
CLEAN_STREAK=2
STREAK_TO_GROW={'ACTION':4,'PAIR':3}   # clean turns needed to leave a fine level
MAX_REPLAYS=1            # two or more Replays is a struggle
SLOW_SECONDS=60.
WRONG_SHAPE_SECONDS=20.
WRONG_SHAPES=('shape','bigger','smaller')   # turn states meaning "done, but not like the teacher"


def struggled(outcome):
    return (outcome.get('result')=='skip' or outcome.get('replays',0)>MAX_REPLAYS
            or outcome.get('seconds',0.)>SLOW_SECONDS or outcome.get('wrong_seconds',0.)>WRONG_SHAPE_SECONDS)


def clean(outcome):
    return outcome.get('result')=='pass' and not outcome.get('replays',0) and not struggled(outcome)


def next_level(level,streak,outcome):
    """(level, streak) for the next turn after `outcome` =
    {'result': 'pass'|'skip', 'replays': int, 'seconds': float, 'wrong_seconds': float}."""
    i=LEVELS.index(level) if level in LEVELS else LEVELS.index(START_LEVEL)
    if struggled(outcome):return LEVELS[max(0,i-1)],0
    if not clean(outcome):return LEVELS[i],0
    streak+=1
    if streak>=STREAK_TO_GROW.get(LEVELS[i],CLEAN_STREAK) and i<len(LEVELS)-1:return LEVELS[i+1],0
    return LEVELS[i],streak


def finer(level):
    """One level smaller: the learner asked for more (Replay, How)."""
    i=LEVELS.index(level) if level in LEVELS else LEVELS.index(START_LEVEL)
    return LEVELS[max(0,i-1)]


def turn_level(level):
    """The level engine.turn_bounds understands: fine levels end at one step."""
    return 'STEP' if level in FINE_LEVELS else level


def holds_at(level,point,groups=(),late_tool=False):
    """The actions the learner does at this hold point of a step's
    demonstration ('mode', 'tool', 'selectmode', 'select', or one of the
    operation's own actions, op_actions), by turn size.
    ACTION: each alone; PAIR: mode + tool after the tool, select mode +
    selection after the selection, and the operation's actions in `groups`
    (its menu action alone, its typed values together) after the group's last;
    coarser levels: none (one turn at the end)."""
    if level=='ACTION':return (point,)
    if level=='PAIR':
        for g in groups:
            if point in g:return tuple(g) if point==g[-1] else ()
        if late_tool:return {'select':('mode','selectmode','select'),'tool':('tool',)}.get(point,())   # select first (2026-12-10)
        return {'tool':('mode','tool'),'select':('selectmode','select')}.get(point,())
    return ()


def demoted(old,new):
    return LEVELS.index(new)<LEVELS.index(old)


# --- Help that fades and comes back (user-approved 2026-12-06) ----------------
# Guidance thins out as turns grow (scaffold, then release), and the one help
# that fits where the learner is stuck comes back on its own:
#   can't find where   -> the yellow selection guide (after a level's delay)
#   don't know how     -> the Replay button is highlighted ("watch again")
#   shape not like the teacher's -> "Why?" (the teacher's value and reason)
# Draw-only: nothing in the learner's scene changes.

SELECT_GUIDE_DELAY={'ACTION':0.,'PAIR':0.,'STEP':0.,'FEATURE':15.,'CHAPTER':30.}  # yellow edges/faces
CHECKLIST_DELAY={'ACTION':0.,'PAIR':0.,'STEP':0.,'FEATURE':0.,'CHAPTER':30.}       # UI-action checklist
REPLAY_HINT_SECONDS=40.     # blue part still missing this long -> suggest Replay
WHY_HINT_SECONDS=10.        # wrong shape this long -> offer Why?


def help_shown(level, seconds, state, wrong_seconds):
    """Which helps the learner sees now. seconds: time on this turn so far
    (replays included); state: the turn check's verdict; wrong_seconds: time
    spent with a shape unlike the teacher's. Returns
    {'select': bool, 'checklist': bool, 'replay': bool, 'why': bool}."""
    lv=level if level in LEVELS else START_LEVEL
    wrong=wrong_seconds>=WHY_HINT_SECONDS
    return {'select':seconds>=SELECT_GUIDE_DELAY[lv] or wrong,
            'checklist':seconds>=CHECKLIST_DELAY[lv] or wrong,
            'replay':state=='missing' and seconds>=REPLAY_HINT_SECONDS,
            'why':wrong}


# --- A new kind of action is always held (user decision 2026-12-19) ----------
# However large turns have grown, a step that asks for something the learner
# has not yet done by hand (the first Edit Mode, the first Loop Cut, the first
# Mirror modifier ...) is its own turn, taught one UI action at a time. The
# larger turn stops just before it and goes on after it.

def step_kinds(step):
    """What a step asks the learner to do, as kinds: its tool (Move, Scale and
    Rotate alike in Object and Edit Mode), the modifier it adds, and Edit Mode."""
    op=step.get('operator') or '';args=step.get('args') or {}
    if op=='object.transform':op='transform.'+{'translate':'translate','resize':'resize','rotate':'rotate'}.get(args.get('transform'),str(args.get('transform')))
    elif op=='object.modifier_add':op+=':'+str(args.get('type'))
    kinds={op} if op else set()
    mode=step.get('mode')
    if mode and mode!='OBJECT':kinds.add('mode:'+mode)
    return kinds


def new_kind_steps(steps,first,last,known,given=lambda s:False):
    """Indexes in first..last whose kinds are not all in `known` (given parts skipped)."""
    return [i for i in range(first,last+1) if not given(steps[i]) and step_kinds(steps[i])-set(known)]


def split_at_new(first,last,new,index):
    """The part of turn first..last that holds `index`, when each step in
    `new` is a turn of its own: (first, last)."""
    a=first
    for k in sorted(new):
        if k<first or k>last:continue
        if index<k:return a,k-1
        if index==k:return k,k
        a=k+1
    return a,last
