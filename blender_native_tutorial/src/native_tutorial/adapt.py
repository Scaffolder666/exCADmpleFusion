"""Adaptive turn size for Practice mode (user-approved 2026-12-06). Pure.

The learner never chooses how much the teacher shows before their turn; the
player adapts it from how the previous turns went, silently (no UI text):

* Start at one feature per turn.
* Two clean turns in a row (matched, no Replay, no Skip, no struggle) ->
  one level larger (step -> feature -> whole decision).
* A struggling turn (Skip, two or more Replays, over 60 s without a match,
  or a wrong shape for over 20 s) -> one level smaller, at once.
* At most one level per turn.
"""

LEVELS=('STEP','FEATURE','CHAPTER')
START_LEVEL='FEATURE'
CLEAN_STREAK=2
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
    if streak>=CLEAN_STREAK and i<len(LEVELS)-1:return LEVELS[i+1],0
    return LEVELS[i],streak


def demoted(old,new):
    return LEVELS.index(new)<LEVELS.index(old)


# --- Help that fades and comes back (user-approved 2026-12-06) ----------------
# Guidance thins out as turns grow (scaffold, then release), and the one help
# that fits where the learner is stuck comes back on its own:
#   can't find where   -> the yellow selection guide (after a level's delay)
#   don't know how     -> the Replay button is highlighted ("watch again")
#   shape not like the teacher's -> "Why?" (the teacher's value and reason)
# Draw-only: nothing in the learner's scene changes.

SELECT_GUIDE_DELAY={'STEP':0.,'FEATURE':15.,'CHAPTER':30.}  # yellow edges/faces
CHECKLIST_DELAY={'STEP':0.,'FEATURE':0.,'CHAPTER':30.}       # UI-action checklist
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
