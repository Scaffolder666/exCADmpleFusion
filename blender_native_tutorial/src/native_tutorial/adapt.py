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
