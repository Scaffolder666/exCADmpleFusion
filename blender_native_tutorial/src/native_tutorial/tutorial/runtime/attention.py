"""Read-only attention presentation policy.

No Blender API, persistence, mesh, or playback ownership. Durations are real
seconds, independent of nominal modeling time and speed.
"""
import re
try:
    from .blender_look import TOOL_TIERS as TIERS, TOOL_TIPS as TIPS, MENU_PATHS
except ImportError:  # loaded standalone (tests)
    import runpy as _runpy
    from pathlib import Path as _Path
    _look=_runpy.run_path(str(_Path(__file__).with_name('blender_look.py')))
    TIERS,TIPS,MENU_PATHS=_look['TOOL_TIERS'],_look['TOOL_TIPS'],_look['MENU_PATHS']

TOOL_COPY={        # the simplest words (user decision 2026-12-28), the same as in the Studio
    'mesh.extrude_region_move':'Extrude pulls a face out.',
    'mesh.bevel':'Bevel cuts off a sharp edge.',
    'mesh.inset':'Inset draws a smaller outline inside a face.',
    'transform.translate':'Move slides a part.',
    'transform.rotate':'Rotate turns a part.',
    'transform.resize':'Scale makes a part bigger or smaller.',
    'mesh.subdivide':'Subdivide splits a face into smaller ones.',
    'mesh.intersect_boolean':'Boolean cuts one shape out of another.',
    'mesh.duplicate_move':'Duplicate makes a copy.',
    'mesh.loopcut_slide':'Loop Cut adds a line around the shape.',
    'object.primitive_add':'Start from a simple shape.',
    'object.primitive_draw':'Draw the shape near its place.',
    'object.transform':'Move, turn or resize the whole part.',
    'object.transform_apply':'Apply saves the size or the angle.',
    'object.modifier_add':'A modifier changes the part. You can always take it off.',
    'object.modifier_set':'Change the settings until the part fits.',
    'object.modifier_apply':'Apply makes the change stay.',
    'object.apply_all':'Convert to Mesh makes all the changes stay.',
    'object.duplicate':'Make a second one of this part.',
    'object.join':'Make several parts one part.',
}

# One operator, several tools: the words go by the tool's name.
TOOL_WORDS={'Move':'Move slides a part.','Rotate':'Rotate turns a part.','Scale':'Scale makes a part bigger or smaller.',
    'Add Cube':'Add Cube makes a box.','Add Cylinder':'Add Cylinder makes a round part.'}


def without_name(text,name):
    """The sentence under a heading that already says the name: 'Scale' / 'Makes a part bigger or smaller.'"""
    m=re.match(re.escape(name)+r'(?:\.? +)(?=\S)',text,re.I) if name else None
    return text[m.end()].upper()+text[m.end()+1:] if m else text


def presented_beat(step,stage,scripted,first_use=True):
    """Preserve authored cues; add a tool cue only where it teaches something.

    Learners are Blender novices (user decision 2026-12-08): every tool gets
    a card the first time it appears. Basic transforms get a compact card
    (name and what it does) and no card afterwards; CAD-specific tools explain
    WHY this tool suits the design, with details (tip, how-to, location)
    disclosed only on request."""
    if scripted:return dict(scripted,compact=False)
    if stage!='TOOL':return None
    op=step.get('operator')
    tier=TIERS.get(op,'core')
    if tier=='basic' and (not first_use or str(op).startswith('mesh.primitive_')):return None   # Add is taught by the start turn
    name=step.get('tool') or 'Native operation'
    why=step.get('tool_why') or str(op).startswith('object.') and TOOL_WORDS.get(name) or TOOL_COPY.get(op,'Use this tool on the marked part.')
    # No key-list 'how' text (user 2026-12-10: no shortcuts); the menu path says where it is.
    details=[t for t in (step.get('tip') or TIPS.get(op,''),
                         (MENU_PATHS[op]+'.') if op in MENU_PATHS else '') if t] if first_use else []
    teach=tier=='advanced' and first_use
    # The action hold already says what the tool is for (tool_intro); the card is not spoken twice.
    said=bool(str(step.get('tool_intro') or '').strip())
    # A tip is offered only together with Next: the learner chooses Tip or
    # Next, so a card with a tip always waits (first visit only).
    beat={'step_id':step.get('id',''),'phase':'TOOL','target':'tool','title':name,'caption':why,
          'speech':why if teach and not said else '','details':details,
          'confirm':teach or bool(details),'compact':not teach,'generated_tool_cue':True}
    return beat

def turn_text(beat,will_wait):
    """The spoken + shown invitation at a first-visit stop, else nothing."""
    if not beat or not will_wait:return ''
    return beat.get('turn') or 'Take a look, then press Next.'


def speech_text(beat,concise=False):
    """The beat's spoken explanation in one of two lengths (user-approved
    2026-12-06): "speech" is the detailed version, "speech_short" the concise
    one. Tutorials made before then have only "speech", used for both."""
    if not beat:return ''
    text=((beat.get('speech_short') or '') if concise else '').strip() or beat.get('speech','').strip()
    return re.sub(r'^Group \d+ of \d+: ','',text)      # lessons made before 2026-12-28 count the chapters aloud


def narration(beat,will_wait,concise=False):
    """Exactly what is spoken; the card shows the same words (F15).

    Silent beats (no speech) show their caption and say nothing."""
    if not beat:return ''
    speech=speech_text(beat,concise)
    if not speech:return ''
    return ' '.join(t for t in (speech,turn_text(beat,will_wait)) if t)


def display_text(beat,concise=False):
    """Card body: the spoken sentence when there is one, otherwise the caption."""
    if not beat:return ''
    return speech_text(beat,concise) or beat.get('caption','')


def tip_text(beat):
    """Optional deeper layer: spoken and shown only when the learner asks."""
    return ' '.join((beat or {}).get('details',[]))


# Real seconds (independent of playback speed): enough to read, react and click.
DWELL_COMPACT=2.5
DWELL_FULL=4.0
AFTER_SPEECH_COMPACT=1.0
AFTER_SPEECH_FULL=1.5


def minimum_dwell(beat):
    if not beat:return 0.
    return DWELL_COMPACT if beat.get('compact') else DWELL_FULL

def after_speech_dwell(beat):
    if not beat:return 0.
    return AFTER_SPEECH_COMPACT if beat.get('compact') else AFTER_SPEECH_FULL

def ready_to_advance(beat,visible_seconds,audio_pending,quiet_seconds,focus_pending=False,gesture_pending=False):
    if audio_pending or focus_pending or gesture_pending:return False
    return visible_seconds>=minimum_dwell(beat) and quiet_seconds>=after_speech_dwell(beat)

def best_bubble(anchor,size,usable,obstacles=()):
    """Fit a local bubble without covering its referent or the main HUD."""
    ax,ay=anchor;cw,ch=size;left,bottom,right,top=usable
    cw=max(1.,min(cw,right-left));ch=max(1.,min(ch,top-bottom))
    def clamp(x,lo,hi):return max(lo,min(hi,x))
    candidates=[(ax+44,ay-ch/2),(ax-cw-44,ay-ch/2),
                (ax-cw/2,ay+44),(ax-cw/2,ay-ch-44),
                (left,bottom),(left,top-ch),(right-cw,bottom),(right-cw,top-ch)]
    # Also try sitting directly beside each obstacle (model, HUD, panels).
    for ox,oy,ow,oh in obstacles:
        candidates+=[(ox-cw-16,ay-ch/2),(ox+ow+16,ay-ch/2),(ax-cw/2,oy-ch-16),(ax-cw/2,oy+oh+16),
                     (ox-cw-16,bottom),(ox+ow+16,bottom),(left,oy-ch-16),(left,oy+oh+16)]
    def overlap(x,y,r):
        px,py,pw,ph=r
        return max(0,min(x+cw,px+pw)-max(x,px))*max(0,min(y+ch,py+ph)-max(y,py))
    def score(x,y):
        return sum(overlap(x,y,r) for r in obstacles)*100+overlap(x,y,(ax-24,ay-24,48,48))*200+abs(x+cw/2-ax)+abs(y+ch/2-ay)
    candidates=[(clamp(x,left,right-cw),clamp(y,bottom,top-ch)) for x,y in candidates]
    x,y=min(candidates,key=lambda q:score(*q))
    return x,y,cw,ch
