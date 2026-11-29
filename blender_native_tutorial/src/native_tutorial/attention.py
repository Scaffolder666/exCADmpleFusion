"""Read-only attention presentation policy.

No Blender API, persistence, mesh, or playback ownership. Durations are real
seconds, independent of nominal modeling time and speed.
"""
TOOL_COPY={
    'mesh.extrude_region_move':'Extend the selected region along the extrusion direction.',
    'mesh.bevel':'Soften the selected edges by removing a controlled amount of material.',
    'mesh.inset':'Create a smaller face inside the selected face.',
    'transform.translate':'Move the selected geometry to the intended position.',
    'transform.rotate':'Rotate the selected geometry about the specified axis.',
    'transform.resize':'Resize the selected geometry to the intended proportions.',
    'mesh.subdivide':'Divide the selected geometry into smaller elements.',
    'mesh.intersect_boolean':'Combine or cut geometry using the specified Boolean operation.',
}

def presented_beat(step,stage,scripted):
    """Preserve authored cues; add a short tool demonstration, not another chapter."""
    if scripted:return dict(scripted,compact=False)
    if stage!='TOOL':return None
    name=step.get('tool') or 'Native operation'
    action=TOOL_COPY.get(step.get('operator'),'Apply this operation to the selected geometry.')
    routine=step.get('teaching',{}).get('emphasis')=='routine'
    # Key operations become a first-visit walkthrough stop: the learner is
    # invited to pick the same tool (auto-continues) or press the local Next.
    shortcut=step.get('shortcut','')
    turn='Your turn: pick it in the toolbar'+(' or press '+shortcut if shortcut else '')+'.'
    return {'step_id':step.get('id',''),'phase':'TOOL','target':'tool','title':name,'caption':action,
            'speech':'' if routine else 'This is '+name+'. '+action,
            'turn':'' if routine else turn,
            'confirm':not routine,'compact':routine,'generated_tool_cue':True}

def turn_text(beat,will_wait):
    """The spoken + shown invitation at a first-visit stop, else nothing."""
    if not beat or not will_wait:return ''
    return beat.get('turn') or 'Take a look, then press Next.'


def narration(beat,will_wait):
    """Exactly what is spoken; the card shows the same words (F15).

    Silent beats (no speech) show their caption and say nothing."""
    if not beat:return ''
    speech=beat.get('speech','').strip()
    if not speech:return ''
    return ' '.join(t for t in (speech,turn_text(beat,will_wait)) if t)


def display_text(beat):
    """Card body: the spoken sentence when there is one, otherwise the caption."""
    if not beat:return ''
    return beat.get('speech','').strip() or beat.get('caption','')


def minimum_dwell(beat):
    if not beat:return 0.
    return 1.15 if beat.get('compact') else 2.5

def after_speech_dwell(beat):
    return .8 if beat and not beat.get('compact') else 0.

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
