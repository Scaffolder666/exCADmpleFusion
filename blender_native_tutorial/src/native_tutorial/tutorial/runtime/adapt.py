"""Turn size and help in Practice mode. Pure.

Always one step, one card (user decision 2026-12-26): the teacher shows one UI action (Tab, the tool, the
select mode, the selection, the operation), then waits for the learner to do it. Turns no longer grow into
several actions or steps when the learner does well.
"""

LEVELS=('ACTION','PAIR','STEP','FEATURE','CHAPTER')
FINE_LEVELS=('ACTION','PAIR')     # holds inside a step's demonstration
START_LEVEL='ACTION'
MAX_REPLAYS=1            # two or more Replays is a struggle
SLOW_SECONDS=60.
WRONG_SHAPE_SECONDS=20.
WRONG_SHAPES=('shape','bigger','smaller')   # turn states meaning "done, but not like the teacher"


def struggled(outcome):
    return (outcome.get('result')=='skip' or outcome.get('replays',0)>MAX_REPLAYS
            or outcome.get('seconds',0.)>SLOW_SECONDS or outcome.get('wrong_seconds',0.)>WRONG_SHAPE_SECONDS)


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


# --- Shown once, then done (2026-12-31, user decision 2027-01-02) ---------------
# An action is demonstrated the first time. Once the learner did it right by themselves, the same tool, menu or setting is
# left to them at once, on whatever part: the step is named, nothing is shown. Doing it wrong, slowly or asking to see it
# again brings the full demonstration back.

KNOWN_AFTER=1
SLOW_ACTION=30.          # seconds of the learner's own turn
STUCK=10.                # seconds without a click or key before an action they know is shown after all
AFTER_A_SLIP=3.          # the same, after a mistake they have put right


def practised(known,habits,result,seconds,trouble):
    """How often the learner did each action right in a row (known: {action: times}), after one more turn."""
    if result=='skip' and not trouble:return known       # left out: it says nothing
    again=result=='skip' or trouble or seconds>SLOW_ACTION
    return {**known,**{h:0 if again else known.get(h,0)+1 for h in habits if h}}


# --- Help that fades and comes back (user-approved 2026-12-06) ----------------
# At one action per turn every guide shows at once; the one help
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
