"""Semantic teaching beats, not a separate animation track.

A beat binds a sentence to its visible referent, then optionally asks for
acknowledgement. Native operation execution remains the source of geometry.
"""
import re

PHASES=('TOOL','SELECT','OPERATE','PARAMETER','WHY')
COMPAT={'TOOL':{'overview','tool','none'},'SELECT':{'geometry','overview','none'},
        'OPERATE':{'geometry','none'},'PARAMETER':{'result','none'},'WHY':{'result','overview','none'}}

def validate_script(decision):
    script=decision.get('script')
    if script is None:return
    if not isinstance(script,list) or not 1<=len(script)<=len(decision['step_ids'])*5:
        raise ValueError('Invalid teaching script length')
    seen=set();last=(-1,-1)
    for beat in script:
        if not isinstance(beat,dict):raise ValueError('Invalid teaching beat')
        op=beat.get('step_id');phase=beat.get('phase');target=beat.get('target')
        if op not in decision['step_ids'] or phase not in PHASES or target not in COMPAT[phase]:
            raise ValueError('Teaching beat target does not match a native operation phase')
        key=(decision['step_ids'].index(op),PHASES.index(phase))
        if key<=last or key in seen:raise ValueError('Teaching beats must be unique and ordered')
        last=key;seen.add(key)
        for field,limit in [('title',100),('caption',250),('speech',1000),('speech_short',300)]:
            if not isinstance(beat.get(field,''),str) or len(beat.get(field,''))>limit:
                raise ValueError('Invalid teaching '+field)
        if type(beat.get('confirm',False)) is not bool:raise ValueError('Invalid teaching confirmation')
        validate_image(beat)
        if beat.get('confirm') and (target=='none' or not beat.get('caption')):
            raise ValueError('Confirmation requires a visible referent and explanation')
    if sum(bool(b.get('confirm')) for b in script)>2:
        raise ValueError('Use at most two meaningful confirmations per design decision')
    if not any(b.get('speech','').strip() for b in script):
        raise ValueError('A design decision needs a spoken explanation')

IMAGE_SOURCES=('ai-generated','web','author-supplied')


def validate_image(beat):
    """Optional illustration prepared at generation time (never at playback).

    The path is relative to the tutorial folder and confined to visuals/."""
    if 'image' not in beat:return
    import re
    image=beat['image']
    if not isinstance(image,str) or not re.fullmatch(r'visuals/[A-Za-z0-9_-]{1,80}\.(png|jpg|jpeg|webp)',image):
        raise ValueError('Invalid teaching illustration path')
    if beat.get('image_source') not in IMAGE_SOURCES:
        raise ValueError('Teaching illustration needs provenance')
    if not isinstance(beat.get('image_caption',''),str) or len(beat.get('image_caption',''))>200:
        raise ValueError('Invalid teaching illustration caption')
    if beat.get('image_source')=='web' and not isinstance(beat.get('image_credit'),str):
        raise ValueError('Web illustrations need a credit/source URL')


def says_no_more(decision,beat):
    """A chapter of one part, without AI or author, opens with 'Add the plate.' The step has just said that ('Draw the plate.')."""
    return (decision.get('source')=='rule-generated' and beat['phase']=='TOOL' and not beat.get('confirm')
            and bool(re.fullmatch(r'(Start with|Add|Make) the [^.]+\.',beat.get('speech','').strip())))


def beat_at(decision,position):
    """Return a single authored cue, with a conservative fallback for old lessons."""
    step=position['step'];phase=position['stage']
    if 'script' in decision:
        beat=next((dict(b) for b in decision['script'] if b['step_id']==step['id'] and b['phase']==phase),None)
        return None if beat and says_no_more(decision,beat) else beat
    if position['index']==decision['start'] and phase=='SELECT':
        return {'step_id':step['id'],'phase':phase,'target':'geometry',
                'title':decision['title'],'caption':decision['reasoning'][:230],
                'speech':decision['reasoning'],'confirm':True}
    return None

def cue_key(decision,beat):
    return decision['id']+':'+beat['step_id']+':'+beat['phase']

def hold_for_beat(focus_pending,audio_pending,confirm_pending):
    return bool(focus_pending or audio_pending or confirm_pending)
