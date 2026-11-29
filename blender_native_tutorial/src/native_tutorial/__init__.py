"""exCADmple — Blender-native interactive software tutorial.

The virtual expert's results come from ACTUAL built-in Blender bpy.ops
executed in an isolated background Blender process. All pedagogical cues
and frames are drawn in one genuine Blender 3D viewport with POST_VIEW and
POST_PIXEL. Learner edits use genuine native tools and their own Undo.

The N sidebar launches the native draggable viewport HUD; it contains no lesson content.
The source operation history is authored JSON; no recorder is required.
"""
bl_info={
    'name':'exCADmple: Native Blender Interactive Tutorial',
    'author':'exCADmple research prototype',
    'version':(1,2,0),
    'blender':(4,2,0),
    'location':'3D View > Sidebar > exCADmple > Open Floating Player',
    'description':'Native Blender operation walkthrough in the SAME viewport while you keep modeling',
    'category':'3D View',
}
import bpy
import blf
import gpu
import math
import sys
import time
import subprocess
import hashlib
from pathlib import Path
from bpy.app.handlers import persistent
from bpy.props import EnumProperty, FloatProperty
from gpu_extras.batch import batch_for_shader
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from . import engine, viewport_hud, follow_session, teacher, guidance, teaching, attention, camera, blender_look
TOUR=guidance.Tour()
TEACHER=teacher.Teacher()
import bmesh
from .starter import practice_mesh

REF_OFFSET=(5.2,0.0,0.0)
S={
    'lesson':None,'playing':False,'visible':False,'explore':False,
    'elapsed':0.0,'last_tick':0.0,'area_id':None,'window_id':None,
    'draw3d':None,'draw2d':None,'worker':None,'log_handle':None,
    'log_path':None,'compiled_path':None,'spec':None,'autoplay':False,
    'status':'Press Play to prepare the native operation walkthrough',
    'error':None,'changing_seek':False,
    'included':None, 'spec_meta':None, 'pending_jump':None,
    'hud':None, 'hud_token':0, 'hud_open':False, 'hud_index':0, 'hud_stage':'TOOL',
}
FOLLOW=follow_session.FollowSession()
PREVIEW=None
OVERLAY=False
LAST_OBSERVE=0.0
SHADER=None
COLOR_FACES=(.17,.74,.81,.25)
COLOR_SELECTED=(1.0,.62,.13,.72)
COLOR_LINES=(.30,.87,.95,.78)
COLOR_EDGES=(1.0,.77,.22,1.0)


def _spec_path():
    return S['spec'] or Path(__file__).resolve().parent/'lesson.json'


def _cache_path(spec):
    source=Path(spec).read_bytes()
    fingerprint=hashlib.sha256(source+str(bpy.app.version).encode()+Path(__file__).with_name('native_compiler.py').read_bytes()).hexdigest()[:20]
    parent=Path(bpy.utils.user_resource('CONFIG'))/'excadmple'/'native_tutorial'
    parent.mkdir(parents=True,exist_ok=True)
    return parent/('native_'+fingerprint+'.json')


def _begin_compile():
    if S['worker'] is not None:return
    spec=Path(_spec_path()).resolve()
    engine.read_spec(spec)
    compiled=_cache_path(spec)
    S['compiled_path']=compiled
    if compiled.exists():
        try:
            S['lesson']=engine.read_compiled(compiled)
            _init_follow_selection()
            _apply_pending_jump()
            S['status']='Native Blender operators loaded'
            if S['autoplay']:_play()
            return
        except Exception:
            compiled.unlink(missing_ok=True)
    binary=Path(bpy.app.binary_path)
    if not binary.is_file():
        raise RuntimeError('Cannot locate Blender executable to compile isolated native modeling operations')
    compiler=Path(__file__).resolve().parent/'compiler_cli.py'
    log_path=compiled.with_suffix('.log')
    log=open(log_path,'w',encoding='utf8')
    try:
        command=[str(binary),'--background','--factory-startup','--python',
                 str(compiler),'--','--spec',str(spec),'--output',str(compiled)]
        child=subprocess.Popen(command,stdin=subprocess.DEVNULL,
                               stdout=log,stderr=subprocess.STDOUT,
                               close_fds=True)
    except Exception:
        log.close()
        raise
    S['worker']=child
    S['log_handle']=log
    S['log_path']=log_path
    S['status']='Compiling actual Blender operations in an isolated Blender process…'
    S['error']=None


def _poll_compile():
    proc=S['worker']
    if proc is None:return
    code=proc.poll()
    if code is None:return
    S['worker']=None
    if S['log_handle']:
        S['log_handle'].close()
        S['log_handle']=None
    if code==0 and S['compiled_path'].exists():
        try:
            S['lesson']=engine.read_compiled(S['compiled_path'])
            _init_follow_selection()
            _apply_pending_jump()
            S['status']='Ready — live Blender demonstration'
            S['error']=None
            if S['autoplay']:_play()
            return
        except Exception as exc:
            S['error']='Native lesson data invalid: '+str(exc)
    else:
        try:
            log=S['log_path'].read_text(encoding='utf8',errors='replace')
            message=' | '.join(log.splitlines()[-5:])[-380:]
        except Exception:message='No compiler log available'
        S['error']=f'Native Blender compiler failed (exit {code}): {message}'
    S['status']='Could not load the native tutorial. Inspect error in playback panel.'
    S['autoplay']=False


def _play():
    _init_follow_selection()
    if S.get('studio_player'):FOLLOW.set_mode('WATCH')
    if S['included'] is not None and not any(S['included']):
        S['playing']=False
        S['status']='Select at least one Follow step before playing'
        return
    if not S['lesson']:
        S['autoplay']=True
        _begin_compile()
        return
    if S['elapsed']>=engine.total_seconds(S['lesson']):
        TOUR.repeat()
        S['elapsed']=0.0;TEACHER.step=None
        if S.get('studio_player'):S['overview_active']=True;S['overview_hold']=None
    current=engine.position(S['lesson'],S['elapsed'])['index']
    if not S.get('overview_active') and not S['included'][current]:
        nxt=_following_index(current-1,1)
        if nxt is None:nxt=_following_index(-1,1)
        if nxt is None:return
        _time_set(engine.step_start(S['lesson'],nxt))
    S['autoplay']=False
    S['playing']=True
    S['visible']=True
    S['explore']=False
    S['last_tick']=time.monotonic()
    _redraw()


def _time_set(t):
    global PREVIEW
    PREVIEW=None
    FOLLOW.waiting=False
    FOLLOW.index=-1
    if not S['lesson']:return
    TOUR.clear()
    S['overview_active']=False;S['overview_hold']=None;S['tool_stamp']=None
    S['intro_pending']=False
    S['teaching_beat']=None;S['callout_button']=None
    S['attention_key']=None;S['attention_visible_since']=None;S['attention_quiet_since']=None
    TEACHER.stop_voice()
    TEACHER.last_fraction=-1;TEACHER.step=None;TEACHER.focus_key=None;TEACHER.gesture_key=None
    TEACHER.focus_to=None;TEACHER.teacher_mode='OBJECT'
    S['followed']=None;S['follow_hint']='';S['tip_hold']=None
    S['teacher_seek']=True
    S['elapsed']=max(0.0,min(float(t),engine.total_seconds(S['lesson'])))
    S['playing']=False
    S['visible']=True
    S['last_tick']=time.monotonic()
    _slider_sync()
    _redraw()


def _slider_sync():
    if not S['lesson']:return
    try:
        wm=bpy.context.window_manager
        amount=S['elapsed']/max(.001,engine.total_seconds(S['lesson']))
        S['changing_seek']=True
        wm.excadmple_scrub=amount
    except Exception:pass
    finally:S['changing_seek']=False


def _on_scrub(self,context):
    if S['changing_seek'] or not S['lesson']:return
    _time_set(context.window_manager.excadmple_scrub*engine.total_seconds(S['lesson']))


def _learner_sample():
    """Read a bounded edit-mesh signature; never edit the learner's scene."""
    try:
        wm=bpy.context.window_manager
        win=next((w for w in wm.windows if w.as_pointer()==S['window_id']),None)
        if win is None:return 0,None,None
        obj=win.view_layer.objects.active
        ops=wm.operators
        op=ops[-1] if len(ops) else None
        token=(op.as_pointer(),op.bl_idname) if op else None
        if not obj or obj.type!='MESH' or obj.mode!='EDIT':return 0,None,token
        bm=bmesh.from_edit_mesh(obj.data)
        if not bm.is_valid:return 0,None,token
        # Coordinate checksum includes transforms; selection alone cannot pass.
        # Limit cost on large imported meshes.
        n=len(bm.verts)
        stride=max(1,n//2048)
        coords=tuple(tuple(round(float(c),5) for c in v.co)
                     for i,v in enumerate(bm.verts) if i%stride==0)
        signature=(n,len(bm.edges),len(bm.faces),hash(coords))
        return obj.as_pointer(),signature,token
    except (ReferenceError,RuntimeError,AttributeError):
        return 0,None,None


def _observe_follow(now):
    global LAST_OBSERVE
    if not (S.get('puree_open') or S['hud_open']) or not S['lesson'] or FOLLOW.mode!='FOLLOW':
        return
    if now-LAST_OBSERVE<.1:return
    LAST_OBSERVE=now
    p=engine.position(S['lesson'],S['elapsed'])
    oid,sig,op=_learner_sample()
    if FOLLOW.index!=p['index']:
        FOLLOW.enter(p['index'],oid,sig,op,now)
    if FOLLOW.observe(oid,sig,op,p['step']['operator'],now):
        if FOLLOW.waiting:
            FOLLOW.waiting=False
            S['playing']=True
            S['last_tick']=now
        _redraw()


def _tick():
    was_compiling=S['worker'] is not None
    _poll_compile()
    if was_compiling and S['worker'] is None:_redraw()
    if S.get('studio_mode'):
        return .1
    if S.get('studio_player') and S['hud_open']:
        try:TEACHER.step_focus()
        except Exception:TEACHER.focus_to=None
    if S.get('studio_player') and S['hud_open'] and S['lesson'] and S.get('overview_active'):
        try:
            p=TEACHER.overview(S['lesson'],S['window_id'],S['area_id'])
            if S['playing'] and not TEACHER.focus_pending():
                speed=float(bpy.context.window_manager.excadmple_speed)
                TEACHER.narrate(p,speed,S['lesson'],text_override=engine.overview_text(S['lesson']))
                if TEACHER.audio_error:S['status']=TEACHER.audio_error
                if not TEACHER.voice_pending():
                    if not S.get('overview_hold'):S['overview_hold']=time.monotonic()
                    if time.monotonic()-S['overview_hold']>=1.0:
                        S['overview_active']=False;S['overview_hold']=None
                        TEACHER.stop_voice();TEACHER.step=None;TEACHER.focus_key=None
                        S['elapsed']=0.;S['tool_stamp']=None;S['last_tick']=time.monotonic()
            elif not S['playing']:TEACHER.voice_pending()
            _redraw();return .035
        except Exception as exc:
            TEACHER.stop_voice();S['playing']=False;S['overview_active']=False
            S['error']='Overview: '+str(exc);_redraw();return .1
    if S.get('studio_player') and S['hud_open'] and S['lesson'] and (S['playing'] or S.get('teacher_seek')):
        try:
            pos=engine.position(S['lesson'],S['elapsed'])
            chapters=engine.design_decisions(S['lesson'])
            decision=chapters[engine.decision_index(S['lesson'],pos['index'])]
            scripted=teaching.beat_at(decision,pos)
            op=pos['step'].get('operator')
            first_use=next(i for i,st in enumerate(S['lesson']['steps']) if st.get('operator')==op)==pos['index']
            beat=attention.presented_beat(pos['step'],pos['stage'],scripted,first_use)
            cue=(pos['index'],pos['stage'])
            if S.get('attention_key')!=cue:
                S['attention_key']=cue;S['attention_visible_since']=None;S['attention_quiet_since']=None
                S['callout_button']=None
            S['teaching_beat']=beat
            # Decide once per cue whether this is a first-visit stop, so the
            # spoken words and the card text stay identical.
            will_wait=bool(beat and beat.get('confirm') and TOUR.would_wait(teaching.cue_key(decision,beat),decision['id']))
            S['beat_turn']=attention.turn_text(beat,will_wait) if beat and beat.get('speech','').strip() else ''
            S['intro_pending']=False
            # First make the relevant object visible. Narration begins only
            # after the view arrives, while the same referent remains highlighted.
            focus=beat['target'] if beat else 'none'
            TEACHER.update(pos,S['window_id'],S['area_id'],focus_override=focus)
            S['teacher_seek']=False
            if S['playing'] and S.get('tip_hold')==cue and beat:
                # The learner chose the optional tip: speak it, show it, wait for Next.
                TEACHER.narrate({'index':('tip',pos['index']),'stage':pos['stage']},
                                float(bpy.context.window_manager.excadmple_speed),S['lesson'],
                                text_override=attention.tip_text(beat))
                S['last_tick']=time.monotonic();_redraw();return .035
            if S['playing']:
                _request_teacher_focus(pos,decision,beat)
                _follow_teacher_modes(pos)
                # The demonstration gesture starts once the view has arrived.
                if TEACHER.focus_pending():TEACHER.gesture_since=time.monotonic()
                if (beat and S.get('attention_visible_since') is None) or TEACHER.focus_pending() or (pos['stage'] in ('TOOL','SELECT') and TEACHER.gesture_progress()<1.):
                    S['last_tick']=time.monotonic()
                    _redraw();return .035
                TEACHER.narrate(pos,float(bpy.context.window_manager.excadmple_speed),
                                S['lesson'],text_override=attention.narration(beat,bool(S.get('beat_turn'))))
                if TEACHER.audio_error:S['status']=TEACHER.audio_error
                if TEACHER.voice_pending():
                    S['attention_quiet_since']=None;S['last_tick']=time.monotonic()
                    _redraw();return .035
                if S.get('attention_quiet_since') is None:S['attention_quiet_since']=time.monotonic()
        except Exception as exc:
            TEACHER.stop_voice()
            S['teacher_seek']=False
            S['playing']=False;S['error']='Live teacher: '+str(exc)
            _redraw();return .1
    if not S['playing']:
        if S.get('finish_sentence') and TEACHER.voice_pending():pass
        else:
            S['finish_sentence']=False;TEACHER.stop_voice()
    if not S.get('studio_player'):_observe_follow(time.monotonic())
    if S['playing'] and S['lesson']:
        now=time.monotonic()
        delta=max(0.0,min(.12,now-S['last_tick']))
        S['last_tick']=now
        try:speed=float(bpy.context.window_manager.excadmple_speed)
        except Exception:speed=1
        old=engine.position(S['lesson'],S['elapsed'])
        if S.get('studio_player') and S['hud_open']:
            chapters=engine.design_decisions(S['lesson'])
            decision=chapters[engine.decision_index(S['lesson'],old['index'])]
            beat=S.get('teaching_beat')
            visible=now-(S.get('attention_visible_since') or now)
            quiet=now-(S.get('attention_quiet_since') or now)
            if not attention.ready_to_advance(beat,visible,TEACHER.voice_pending(),quiet,TEACHER.focus_pending()):
                _redraw();return .035
            key=teaching.cue_key(decision,beat) if beat and beat.get('confirm') else None
            gate=TOUR.check_key(key,decision['id'])
            if gate and beat.get('target')=='tool' and TEACHER.tool_id and _learner_tool_id()==TEACHER.tool_id:
                # The learner followed: they picked the same tool themselves.
                _acknowledge_guide();gate=None
            if gate:
                _redraw();return .035
            waiting=teaching.hold_for_beat(TEACHER.focus_pending(),TEACHER.voice_pending(),bool(TOUR.waiting))
            S['elapsed']=engine.advance_with_voice(S['lesson'],S['elapsed'],delta*speed,waiting)
        else:S['elapsed']=min(engine.total_seconds(S['lesson']),S['elapsed']+delta*speed)
        current=engine.position(S['lesson'],S['elapsed'])
        boundary=current['index']!=old['index'] or S['elapsed']>=engine.total_seconds(S['lesson'])
        if boundary and not S.get('studio_player') and FOLLOW.mode=='FOLLOW':
            if FOLLOW.index==old['index'] and FOLLOW.gate():
                S['elapsed']=max(0.,engine.step_start(S['lesson'],old['index'])+
                                 float(old['step'].get('duration',10))-.001)
                S['playing']=False
                _slider_sync()
                _redraw()
                return .035
        if current['index']!=old['index']:
            _init_follow_selection()
            if not S['included'][current['index']]:
                nxt=_following_index(current['index']-1,1)
                if nxt is None:
                    S['playing']=False
                    S['elapsed']=min(engine.total_seconds(S['lesson']),
                                     engine.step_start(S['lesson'],old['index'])+
                                     float(old['step'].get('duration',10))-.001)
                else:
                    S['elapsed']=engine.step_start(S['lesson'],nxt)
        if S['elapsed']>=engine.total_seconds(S['lesson']):S['playing']=False
        _slider_sync()
        _redraw()
    return .035


def _request_teacher_focus(pos,decision,beat):
    """F14: frame a chapter at its start, or a referent at a first-visit Next stop.

    Never more than once per key, never while the learner is navigating or
    modeling (see camera.may_refocus and Teacher.step_focus)."""
    if TEACHER.scene is None:return
    lesson=S['lesson']
    if pos['index']==decision['start'] and pos['stage'] in ('TOOL','SELECT'):
        key=('chapter',decision['id']);kind='chapter'
    elif (beat and beat.get('confirm') and beat.get('target') in ('geometry','result')
          and TOUR.would_wait(teaching.cue_key(decision,beat),decision['id'])):
        key=('cue',teaching.cue_key(decision,beat));kind='detail'
    else:return
    if key==TEACHER.focus_key:return
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found:return
    if kind=='chapter':
        first=lesson['steps'][decision['start']]['frames'][0]
        last=lesson['steps'][decision['end']]['frames'][-1]
        model=first['vertices']+last['vertices'];frame=first
    else:
        frame=pos['step']['frames'][-1 if beat.get('target')=='result' else 0]
        model=frame['vertices']
    target=camera.focus_target(model,camera.selection_points(frame),kind,tuple(TEACHER.offset))
    if target:TEACHER.request_focus(key,target[0],target[1],camera.selection_normal(frame),found[1])


def _teacher_view(area):
    """Learner-requested: smoothly return to the teacher's current framing."""
    if not S['lesson'] or TEACHER.scene is None:return
    goal=getattr(TEACHER,'view_goal',None)
    if goal is None:
        lesson=S['lesson'];chapters=engine.design_decisions(lesson)
        p=engine.position(lesson,S['elapsed'])
        d=chapters[engine.decision_index(lesson,p['index'])]
        first=lesson['steps'][d['start']]['frames'][0];last=lesson['steps'][d['end']]['frames'][-1]
        target=camera.focus_target(first['vertices']+last['vertices'],camera.selection_points(first),'chapter',tuple(TEACHER.offset))
        if not target:return
        TEACHER.request_focus(('manual',time.monotonic()),target[0],target[1],camera.selection_normal(first),area,force=True)
    else:
        TEACHER.go_to(goal,area)


def _gesture_phase(p):
    """Sub-phase of the teacher's demonstration: MODE/TOOL or SELECTMODE/SELECT."""
    stage=p['stage'];key=(p['index'],stage)
    if TEACHER.gesture_key!=key:return stage,0.
    elapsed=TEACHER.gesture_progress()*TEACHER.gesture_duration()
    if stage=='TOOL':
        if key==TEACHER.mode_switch_key:
            if elapsed<.9:return 'MODE',elapsed/.9
            elapsed-=.9
        return 'TOOL',min(1.,elapsed/1.4)
    if stage=='SELECT':
        if key==TEACHER.select_switch_key:
            if elapsed<.7:return 'SELECTMODE',elapsed/.7
            elapsed-=.7
        return 'SELECT',min(1.,elapsed/.85)
    return stage,1.


def _shown_modes(p):
    """Teacher mode and select mode as currently demonstrated."""
    phase,t=_gesture_phase(p) if p else ('',1.)
    edit=not S.get('overview_active') and TEACHER.teacher_mode=='EDIT' and not (phase=='MODE' and t<.6)
    sel=getattr(TEACHER,'prev_select_mode','VERT') if phase=='SELECTMODE' and t<.6 else TEACHER.select_mode
    return ('EDIT' if edit else 'OBJECT'),sel


def _redraw():
    try:
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type=='VIEW_3D':area.tag_redraw()
    except Exception:pass


def _view_is_target():
    if S.get('studio_mode') or not S['visible'] or not S['lesson']:return False
    try:
        c=bpy.context
        return bool(c.area and c.area.type=='VIEW_3D' and
                    c.area.as_pointer()==S['area_id'] and
                    c.window.as_pointer()==S['window_id'] and
                    c.region and c.region.type=='WINDOW')
    except Exception:return False


def _init_follow_selection():
    steps = (S['lesson'] or S.get('spec_meta') or {}).get('steps', [])
    if S['included'] is None or len(S['included']) != len(steps):
        S['included'] = [True] * len(steps)


def _apply_pending_jump():
    pending = S.get('pending_jump')
    if pending is not None and S['lesson']:
        S['pending_jump'] = None
        _jump_to_step(*pending)


def _jump_to_step(index, stage='TOOL'):
    if not isinstance(index, int) or isinstance(index, bool):
        return
    if stage not in {name for name, _, _ in engine.STAGES}:
        return
    steps = (S['lesson'] or S.get('spec_meta') or {}).get('steps', [])
    if not 0 <= index < len(steps):
        return
    S['hud_index'],S['hud_stage']=index,stage
    if not S['lesson']:
        S['pending_jump'] = (index, stage)
        S['autoplay']=False
        if S['worker'] is None:
            _begin_compile()
        return
    d = float(S['lesson']['steps'][index].get('duration', 10))
    frac = next(lo for name, lo, hi in engine.STAGES if name == stage)
    _time_set(engine.step_start(S['lesson'], index) + d * (frac + 1e-7))


def _following_index(start, direction):
    _init_follow_selection()
    i = start + direction
    while 0 <= i < len(S['included']):
        if S['included'][i]:
            return i
        i += direction
    return None


def _frame_workspace():
    # HUD commands are processed on Blender's main thread.
    for win in bpy.context.window_manager.windows:
        if S['window_id'] is not None and win.as_pointer() != S['window_id']:
            continue
        for area in win.screen.areas:
            if area.type == 'VIEW_3D' and area.as_pointer() == S['area_id']:
                view = area.spaces.active.region_3d
                view.view_location = (REF_OFFSET[0] / 2, 0, 1.25)
                view.view_distance = 14.8
                area.tag_redraw()
                return


def _apply_floating_action(msg):
    action = msg.get('action')
    global PREVIEW,OVERLAY
    if action=='OVERLAY':
        OVERLAY=not OVERLAY
        _redraw();return
    if action=='CONCEPT':
        if S['lesson']:
            p=engine.position(S['lesson'],S['elapsed'])
            FOLLOW.callouts=True
            S['explore']=False
            _jump_to_step(p['index'],'WHY')
        _redraw();return
    if action=='MODE':
        if S.get('studio_player'):return
        mode=msg.get('value')
        if mode!='WATCH':TEACHER.leave()
        S['playing']=False;S['autoplay']=False
        FOLLOW.set_mode(mode)
        FOLLOW.index=-1
        PREVIEW=None
        S['explore']=mode=='FREEFORM'
        if mode=='FREEFORM':S['playing']=False;S['autoplay']=False
        _redraw();return
    if action=='CONTINUE':
        if FOLLOW.waiting:
            FOLLOW.bypass()
            S['playing']=True;S['last_tick']=time.monotonic()
        _redraw();return
    if action=='PREVIEW':
        mode=msg.get('value')
        if mode not in ('CURRENT','STEP','FINAL',None):return
        PREVIEW=None if mode==PREVIEW else mode
        S['playing']=False;S['autoplay']=False;FOLLOW.waiting=False
        S['visible']=True
        _redraw();return
    if action=='OPACITY':
        FOLLOW.opacity=max(0.,min(1.,float(msg.get('value',1.))))
        _redraw();return
    if action=='CALLOUTS':
        FOLLOW.callouts=not FOLLOW.callouts
        _redraw();return
    if action == 'FRAME':
        _frame_workspace()
        return
    if action == 'SPEED':
        try:
            speed = float(msg.get('value'))
            if math.isfinite(speed) and .25 <= speed <= 3:
                bpy.context.window_manager.excadmple_speed = speed
        except (ValueError, TypeError):
            pass
        return
    if action == 'SEEK':
        try:
            value = float(msg.get('value'))
            if S['lesson'] and math.isfinite(value):
                _time_set(value * engine.total_seconds(S['lesson']))
        except (TypeError, ValueError):
            pass
        return
    if action in ('STEP', 'PHASE'):
        _jump_to_step(msg.get('index'),
                      msg.get('stage','TOOL') if action == 'PHASE' else 'TOOL')
        return
    if action in ('ALL', 'NONE', 'INCLUDE'):
        _init_follow_selection()
        if action in ('ALL','NONE'):
            S['included']=[action == 'ALL'] * len(S['included'])
        else:
            i=msg.get('index')
            if type(i) is int and 0 <= i < len(S['included']) and type(msg.get('value')) is bool:
                S['included'][i]=msg['value']
        return
    if action == 'PLAY':
        S['finish_sentence']=False
        if FOLLOW.mode=='FREEFORM':FOLLOW.set_mode('WATCH')
        if FOLLOW.waiting:FOLLOW.bypass()
        PREVIEW=None
        _play()
    elif action == 'PAUSE':
        S['finish_sentence']=True
        FOLLOW.waiting=False
        S['playing']=False;S['autoplay']=False
    elif action in ('NEXT','PREVIOUS') and S['lesson']:
        p=engine.position(S['lesson'],S['elapsed'])
        was_running=S['playing'] or FOLLOW.waiting
        if action == 'NEXT':
            i=_following_index(p['index'],1)
            if (S.get('puree_open') or S['hud_open']) and FOLLOW.waiting:
                FOLLOW.bypass()
                if i is None:
                    _time_set(engine.total_seconds(S['lesson']))
                    return
        else:
            i=_following_index(p['index'],-1) if S.get('puree_open') or S['hud_open'] or p['local_seconds']<.5 else p['index']
            if i is None and (S.get('puree_open') or S['hud_open']):i=p['index']
        if i is not None:
            _jump_to_step(i)
            if (S.get('puree_open') or S['hud_open']) and was_running:_play()
    elif action == 'REPEAT' and S['lesson']:
        p=engine.position(S['lesson'],S['elapsed'])
        _jump_to_step(p['index'])
        _play()
    elif action == 'RESTART':
        FOLLOW.reset()
        if S['lesson']:
            _time_set(0)
    elif action == 'EXPLORE' and S['lesson']:
        S['playing']=False;S['autoplay']=False
        S['explore']=not S['explore']
        if S.get('puree_open'):
            FOLLOW.set_mode('FREEFORM' if S['explore'] else 'WATCH')
            FOLLOW.index=-1
    elif action == 'HIDE':
        FOLLOW.waiting=False;PREVIEW=None
        S['playing']=False;S['autoplay']=False
        S['visible']=False
    _redraw()


def _hud_state():
    if S.get('studio_mode') and S.get('studio_state'):return S['studio_state']()
    spec=S['lesson'] or S.get('spec_meta') or {'steps':[]}
    _init_follow_selection()
    p=engine.position(S['lesson'],S['elapsed']) if S['lesson'] else None
    chapters=engine.design_decisions(spec)
    ops=spec.get('steps',[])
    for d in chapters:
        # Timeline card chips: the native operations realizing this decision.
        members=ops[d['start']:d['end']+1]
        d['tools']=[m.get('tool') or m.get('operator','') for m in members]
        d['operator']=next((m.get('operator','') for m in members if m.get('teaching',{}).get('emphasis','key')=='key'),
                           members[0].get('operator','') if members else '')
    op_index=p['index'] if p else S['hud_index']
    overview=bool(S.get('overview_active'))
    return {'ready':bool(S['lesson']), 'playing':S['playing'],
            'autoplay':S['autoplay'] and S['worker'] is not None,
            'explore':S['explore'], 'elapsed':S['elapsed'],
            'total':engine.total_seconds(spec),
            'index':-1 if overview else engine.decision_index(spec,op_index),'operation_index':op_index,
            'overview':overview,'overview_text':engine.overview_text(spec),
            'stage':p['stage'] if p else S['hud_stage'],
            'speed':float(bpy.context.window_manager.excadmple_speed),
            'title':str(spec.get('title','Design steps')),
            'steps':chapters, 'included':S['included'],
            'speaking':TEACHER.voice_active(), 'guide_waiting':bool(TOUR.waiting),
            'intro_pending':bool(S.get('intro_pending')),
            'guide_tool':p['step'].get('tool','Tool') if p and TEACHER.tool_active and p['stage']=='TOOL' else '',
            'guide_geometry':bool(p and p['stage']=='SELECT'),
            'status':S['status'], 'error':S['error'],
            'mode':FOLLOW.mode,'waiting':FOLLOW.waiting,'completed':sorted(FOLLOW.completed),
            'skipped':sorted(FOLLOW.skipped),'feedback':FOLLOW.feedback,
            'observed_seconds':FOLLOW.observed_seconds,'preview':PREVIEW,
            'opacity':FOLLOW.opacity,'callouts':FOLLOW.callouts,'overlay':OVERLAY}


def _hud_icon(x,y,size,operator):
    """Chapter card icon: Blender's real icon of the decision's key tool."""
    _toolbar_entries(bpy.context)
    tool_id=teacher.TOOL_IDS.get(operator)
    letter={'mesh.subdivide':'S','mesh.intersect_boolean':'B'}.get(operator,'•')
    _tool_icon(x,y,size,tool_id,size/64,letter)


def _hud_target(context):
    try:
        return bool(S['hud_open'] and context.area and context.window and
                    context.area.type=='VIEW_3D' and
                    context.area.as_pointer()==S['area_id'] and
                    context.window.as_pointer()==S['window_id'])
    except (ReferenceError,AttributeError):return False


def _measure(value,size):
    blf.size(0,max(6,size))
    return blf.dimensions(0,str(value))[0]


def _draw_hud():
    ctx=bpy.context
    if not _hud_target(ctx) or not ctx.region or ctx.region.type!='WINDOW':return
    hud=S['hud']
    if hud is None:return
    gpu.state.blend_set('ALPHA')
    try:
        hud.dpi=_dpi()
        hud.draw(ctx.region.width,ctx.region.height,_hud_state(),_rect,_font,_measure,_rrect,_hud_icon)
    finally:
        gpu.state.blend_set('NONE')


def _draw_teacher_gesture():
    """Illustrative teacher cursor, grounded in native selected geometry.

    No OS cursor movement, clicks, or keyboard events are sent. The learner
    can work independently while the reference shows select/drag/confirm.
    """
    if not S['playing'] or not S['lesson'] or S.get('overview_active') or not getattr(TEACHER,'frame',None):return
    ctx=bpy.context;region=ctx.region
    p=engine.position(S['lesson'],S['elapsed']);step=p['step'];stage=p['stage']
    if stage not in ('TOOL','SELECT','OPERATE','PARAMETER'):return
    def project(point):
        return location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point(point)))
    def center(frame):
        return project(engine.selected_centroid(frame))
    first=step['frames'][0];last=step['frames'][-1]
    start=center(first);end=center(last)
    if start is None:return
    # Selection samples are actual face centers, edge midpoints or vertices.
    targets=[]
    for fid in first.get('selected_faces',[])[:4]:
        face=first['faces'][fid]
        q=project([sum(first['vertices'][i][k] for i in face)/len(face) for k in range(3)])
        if q is not None:targets.append(q)
    if not targets:
        for edge in first.get('selected_edges',[])[:4]:
            q=project([(first['vertices'][edge[0]][k]+first['vertices'][edge[1]][k])/2 for k in range(3)])
            if q is not None:targets.append(q)
    if not targets:targets=[start]
    frac=p['fraction'];label='';click=False;key=None
    phase,pt=_gesture_phase(p)
    rest=start+Vector((34,-30))
    if phase=='MODE':
        # Blender's own first move: Object Mode -> Tab -> Edit Mode.
        pos=rest;click=pt>.45;key='Tab';label='Edit Mode'
    elif phase=='TOOL':
        tool_anchor,native,_,slot=_teacher_tool_anchor(ctx,step)
        shortcut=step.get('shortcut','')
        if slot:
            # Move to the tool button and click it, as a teacher would.
            pos=rest.lerp(tool_anchor+Vector((-slot[2]*.45,0)),camera.ease(pt*1.35))
            click=pt>.78;label=step.get('tool','Tool')
        else:
            pos=rest;click=pt>.45;key=shortcut or 'F3';label=step.get('tool','Tool')
    elif phase=='SELECTMODE':
        mode=TEACHER.select_mode
        pos=rest;click=pt>.45;key=blender_look.SELECT_KEYS[mode];label=blender_look.SELECT_LABELS[mode]+' select'
    elif stage=='SELECT':
        t=min(.9999,pt)
        index=min(len(targets)-1,int(t*len(targets)))
        segment=t*len(targets)-index
        origin=targets[index-1] if index else rest
        pos=origin.lerp(targets[index],min(1.,segment*1.8))
        click=segment>=.55
        label='Select '+('edge' if first.get('selected_edges') and not first.get('selected_faces') else 'face / region')
    elif stage=='OPERATE':
        t=max(0.,min(1.,(frac-.32)/(.79-.32)))
        op=step['operator'];args=step.get('args',{})
        pos=start.lerp(end if end is not None else start,t)
        if op=='mesh.extrude_region_move':
            z=project([engine.selected_centroid(first)[0],engine.selected_centroid(first)[1],engine.selected_centroid(first)[2]+float(args['distance'])])
            if z is not None:pos=start.lerp(z,t)
            label='Drag / extrude  '+format(float(args['distance']),'.3g')
        elif op=='mesh.bevel':
            pos=targets[0]+Vector((t*35,-t*25));label='Drag / bevel  '+str(args.get('offset',''))
        elif op=='mesh.inset':
            pos=targets[0].lerp(start,t) if (targets[0]-start).length>3 else start+Vector((t*26,t*17))
            label='Drag / inset  '+str(args.get('thickness',''))
        elif op.startswith('transform.'):
            if end is None or (end-start).length<3:pos=start+Vector((t*40,-t*25))
            label={'transform.translate':'Drag / move','transform.rotate':'Drag / rotate','transform.resize':'Drag / scale'}[op]
        else:label='Execute '+step.get('tool','operation');click=True
        click=True
    else:
        pos=end if end is not None else start;label='Confirm';click=True
    x,y=pos
    if not (12<x<region.width-12 and 12<y<region.height-12):return
    gpu.state.blend_set('ALPHA')
    try:
        col=ACCENT;dark=INK;k=_k()
        if stage=='OPERATE' and (pos-start).length>2:
            _arrow(start.x,start.y,x,y,k*.6,(col[0],col[1],col[2],.75))
        if click:
            rr=(24+5*math.sin(time.monotonic()*7))*k
            for j in range(4):
                _segments([(x+(rr+j*k)*math.cos(i*math.tau/40),y+(rr+j*k)*math.sin(i*math.tau/40)) for i in range(41)],col)
        _cursor(x,y,2.2*k,dark,(1,1,1,1))
        size=round(20*k);kw=_keycap_width(key,k) if key else 0
        lw=min(region.width-20,_measure(label,size)+28*k+(kw+10*k if key else 0));lh=44*k
        lx=max(8,min(region.width-lw-8,x+44*k));ly=max(8,min(region.height-lh-8,y-90*k))
        _card(lx,ly,lw,lh,k,radius=10,line=2)
        if key:_keycap(lx+8*k,ly+6*k,key,click,k)
        _font(lx+14*k+(kw+10*k if key else 0),ly+(lh-size)/2+3*k,label,size,dark)
    finally:gpu.state.blend_set('NONE')


def _keycap_width(label,k=None):
    k=k or _k()
    return max(34*k,_measure(label,round(18*k))+22*k)


def _keycap(x,y,label,pressed=False,k=None):
    """A keyboard key, as in Blender screencast key overlays."""
    k=k or _k();size=round(18*k)
    w=_keycap_width(label,k);h=32*k;dy=-3*k if pressed else 0
    if not pressed:_rrect(x,y-4*k,w,h,6*k,INK)
    _rrect(x-2*k,y+dy-2*k,w+4*k,h+4*k,7*k,INK)
    _rrect(x,y+dy,w,h,6*k,ACCENT if pressed else (1,1,1,1))
    _font(x+(w-_measure(label,size))/2,y+dy+(h-size)/2+2*k,label,size,(1,1,1,1) if pressed else INK)
    return w


def _usable_window(ctx):
    region=ctx.region;W,H=region.width,region.height
    left,bottom,right,top=12,12,W-12,H-12
    for nr in ctx.area.regions:
        if nr.width<=1 or nr.height<=1:continue
        if nr.type=='TOOLS':left=max(left,nr.x+nr.width-region.x+10)
        elif nr.type=='UI':right=min(right,nr.x-region.x-10)
        elif nr.type in ('HEADER','TOOL_HEADER'):
            ny=nr.y-region.y
            if ny>H/2:top=min(top,ny-8)
            elif ny+nr.height>0:bottom=max(bottom,ny+nr.height+8)
    return left,bottom,right,top


def _teacher_screen_rect(ctx):
    """On-screen bounds of the teacher model and its header, kept uncovered."""
    if not hasattr(TEACHER,'lesson_bounds'):return None
    lo,hi=TEACHER.lesson_bounds;pts=[]
    for x in (lo[0],hi[0]):
        for y in (lo[1],hi[1]):
            for z in (lo[2],hi[2]):
                q=location_3d_to_region_2d(ctx.region,ctx.space_data.region_3d,Vector(_reference_point([x,y,z])))
                if q is not None:pts.append(q)
    if not pts:return None
    k=_k();x0=min(q.x for q in pts)-20*k;y0=min(q.y for q in pts)-20*k
    return (x0,y0,max(q.x for q in pts)+20*k-x0,max(q.y for q in pts)+90*k-y0)


def _redo_rows(p):
    if S.get('overview_active') or p['stage'] not in ('PARAMETER','WHY'):return []
    return blender_look.redo_rows(p['step'])


def _redo_rect(ctx,p):
    rows=_redo_rows(p)
    if not rows:return None
    left,bottom,_,_=_usable_window(ctx);k=_k()
    return (left,bottom,330*k,(46+len(rows)*34)*k)  # plus a 32k Teacher tag above


def _draw_teacher_blender_ui():
    """Blender-looking teacher headers: mode, select mode, modal header text
    and 'Adjust Last Operation'. Drawn only; the learner's own Blender UI is
    untouched (the user-approved follow-along mode switch is separate)."""
    if not S['lesson'] or not getattr(TEACHER,'frame',None) or TEACHER.scene is None:return
    ctx=bpy.context;region=ctx.region;theme=blender_look.THEME;k=_k()
    p=None if S.get('overview_active') else engine.position(S['lesson'],S['elapsed'])
    mode,sel_mode=_shown_modes(p)
    gpu.state.blend_set('ALPHA')
    try:
        # 1. Teacher mode header above the reference model.
        if hasattr(TEACHER,'lesson_bounds'):
            lo,hi=TEACHER.lesson_bounds
            q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point([(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,hi[2]])))
        else:q=None
        if q is not None:
            fs=round(18*k);bh=36*k
            label='Edit Mode' if mode=='EDIT' else 'Object Mode'
            tw=_measure('Teacher',fs)+24*k;mw=_measure(label+'  ▾',fs)+46*k;bw=38*k
            total=tw+8*k+mw+(3*bw+10*k if mode=='EDIT' else 0)
            x=max(8,min(region.width-total-8,q.x-total/2));y=max(8,min(region.height-bh-8,q.y+44*k))
            _card(x,y,tw,bh,k,radius=8,shadow=False)
            _font(x+12*k,y+(bh-fs)/2+2*k,'Teacher',fs,INK)
            bx=x+tw+8*k
            _rrect(bx,y,mw,bh,6*k,theme['header'])
            _rrect(bx+11*k,y+12*k,13*k,13*k,2*k,theme['select'] if mode=='EDIT' else theme['label'])
            _font(bx+32*k,y+(bh-fs)/2+2*k,label+'  ▾',fs,theme['header_text'])
            if mode=='EDIT':
                sx=bx+mw+10*k
                _rrect(sx,y,3*bw,bh,6*k,theme['button'])
                for i,m in enumerate(blender_look.SELECT_MODES):
                    cx=sx+i*bw
                    if m==sel_mode:_rrect(cx,y,bw,bh,6*k,theme['button_active'])
                    c=(1,1,1,1);mx=cx+bw/2;my=y+bh/2
                    if m=='VERT':_rrect(mx-5*k,my-5*k,10*k,10*k,2*k,c)
                    elif m=='EDGE':
                        for d in (-1,0,1):_segments([(mx-9*k+d,my-8*k),(mx+9*k+d,my+8*k)],c)
                    else:_rrect(mx-9*k,my-8*k,18*k,16*k,2*k,c)
        if p is None:return
        # 2. Modal header text while the operator runs (Blender shows it in the header).
        if p['stage']=='OPERATE' and mode=='EDIT':
            t=max(0.,min(1.,(p['fraction']-.32)/(.79-.32)))
            text=blender_look.OPERATOR_TITLES.get(p['step']['operator'],'')+'     '+blender_look.header_text(p['step'],t)
            left,_,right,top_y=_usable_window(ctx)
            fs=round(19*k);tag=_measure('Teacher',round(16*k))+20*k
            w=min(right-left,_measure(text,fs)+tag+44*k);h=44*k
            y=top_y-h-60*k
            _rrect(left,y,w,h,8*k,theme['header'])
            _card(left+8*k,y+8*k,tag,h-16*k,k,radius=6,shadow=False,line=0)
            _font(left+18*k,y+(h-16*k)/2+2*k,'Teacher',round(16*k),INK)
            _font(left+tag+24*k,y+(h-fs)/2+2*k,text,fs,theme['header_text'])
        # 3. Adjust Last Operation panel after confirming.
        rect=_redo_rect(ctx,p)
        if rect and mode=='EDIT':
            x,y,w,h=rect;rows=_redo_rows(p);fs=round(17*k);hh=40*k
            _rrect(x,y,w,h,8*k,theme['panel'])
            _rrect(x,y+h-hh,w,hh,8*k,theme['header'])
            _font(x+14*k,y+h-hh+(hh-fs)/2+2*k,'▾  '+blender_look.OPERATOR_TITLES.get(p['step']['operator'],'Operation'),fs,theme['header_text'])
            tag=_measure('Teacher',round(15*k))+16*k;th=26*k
            _card(x,y+h+6*k,tag,th,k,radius=6,shadow=False,line=1)
            _font(x+8*k,y+h+6*k+(th-15*k)/2+2*k,'Teacher',round(15*k),INK)
            for i,(name,value) in enumerate(rows):
                ry=y+h-hh-(i+1)*34*k+4*k
                _font(x+w*.42-_measure(name,fs)-10*k,ry+7*k,name,fs,theme['label'])
                _rrect(x+w*.42,ry,w*.54,28*k,5*k,theme['field'])
                _font(x+w*.42+(w*.54-_measure(value,fs))/2,ry+7*k,value,fs,theme['header_text'])
    finally:
        gpu.state.blend_set('NONE')


def _draw_viewport_pixels():
    if _hud_target(bpy.context):S['callout_button']=None;S['callout_more']=None;S['attention_overlay']=None
    _draw_2d()
    if _hud_target(bpy.context) and not S.get('studio_mode') and S.get('studio_player'):
        _draw_teacher_blender_ui()
        _draw_teacher_gesture()
    _draw_hud()
    if _hud_target(bpy.context) and bpy.context.region.type=='WINDOW':
        overlay=S.get('attention_overlay')
        if overlay:overlay()


def _toggle_tip():
    """Learner asked for (or dismissed) the optional tip on the current card."""
    cue=S.get('card_more_cue')
    if not S.get('card_more'):
        S['card_more']=True;S['tip_hold']=cue
        TEACHER.stop_voice()
        S['playing']=True;S['last_tick']=time.monotonic()
    else:
        _finish_tip();S['card_more']=False


def _finish_tip():
    cue=S.get('tip_hold')
    S['tip_hold']=None
    if cue:
        # The beat itself was already spoken; do not repeat it.
        TEACHER.stop_voice();TEACHER.spoken=cue
    S['playing']=True;S['last_tick']=time.monotonic()


def _acknowledge_guide():
    S['callout_button']=None
    if S.get('tip_hold'):_finish_tip()
    key=TOUR.acknowledge()
    if key and S.get('guide_save'):
        try:S['guide_save'](key)
        except Exception as exc:S['status']='Guidance progress could not be saved: '+str(exc)
    S['playing']=True;S['last_tick']=time.monotonic()


def _learner_window():
    found=TEACHER.target(S['window_id'],S['area_id']) if S['window_id'] else None
    return found or (None,None,None)


def _learner_tool_id():
    """Read-only: the learner's active Edit Mode tool, if they are in Edit Mode."""
    try:
        win,_,_=_learner_window()
        obj=win.view_layer.objects.active if win else None
        if not obj or obj.mode!='EDIT':return None
        tool=win.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
        return tool.idname if tool else None
    except (AttributeError,ReferenceError,RuntimeError):return None


def _learner_busy(win):
    """True while the learner is mid-operation or has just used Blender."""
    if not camera.may_refocus(time.monotonic(),TEACHER.learner_input_at):return True
    try:ops=list(getattr(win,'modal_operators',()))
    except Exception:ops=[]
    ours=('EXCAD','EXCAM')
    return any(not any(t in getattr(op,'bl_idname','').upper() for t in ours) for op in ops)


def _follow_mode(select_mode):
    """User-approved follow-along (F17 exception): when the teacher presses Tab,
    put the learner's OWN active mesh into Edit Mode with the teacher's select
    mode, exactly as if they pressed Tab and 1/2/3. Never touches geometry,
    selection, other objects, the scene or the active tool; skipped while the
    learner is busy. Blender records its usual 'Toggle Edit Mode' undo step."""
    win,area,region=_learner_window()
    if not win:return
    obj=win.view_layer.objects.active
    if obj is None or obj.type!='MESH' or obj.library is not None:
        S['follow_hint']='To follow along, select your own mesh object.';return
    if obj.mode not in ('OBJECT','EDIT'):
        S['follow_hint']='To follow along, switch your mesh to Edit Mode (Tab).';return
    if _learner_busy(win):
        if obj.mode!='EDIT':S['follow_hint']='Press Tab to enter Edit Mode and follow along.'
        return
    try:
        if obj.mode=='OBJECT':
            with bpy.context.temp_override(window=win,area=area,region=region):
                bpy.ops.object.mode_set(mode='EDIT')
        _follow_select_mode(select_mode,win)
        S['follow_hint']=''
    except Exception:
        S['follow_hint']='Press Tab to enter Edit Mode and follow along.'


def _follow_select_mode(select_mode,win=None):
    win=win or _learner_window()[0]
    if not win:return
    obj=win.view_layer.objects.active
    if not obj or obj.type!='MESH' or obj.mode!='EDIT' or _learner_busy(win):return
    win.scene.tool_settings.mesh_select_mode=tuple(m==select_mode for m in blender_look.SELECT_MODES)


def _follow_teacher_modes(pos):
    """Mirror the teacher's demonstrated Tab / 1-2-3 key press once, at the click."""
    phase,t=_gesture_phase(pos)
    if t<.45 or phase not in ('MODE','SELECTMODE'):
        if phase=='TOOL' and S.get('follow_hint') and _learner_tool_id() is not None:S['follow_hint']=''
        return
    key=(phase,TEACHER.gesture_key)
    if S.get('followed')==key:return
    S['followed']=key
    try:
        if phase=='MODE':_follow_mode(TEACHER.select_mode)
        else:_follow_select_mode(TEACHER.select_mode)
    except Exception as exc:
        S['follow_hint']='';S['status']='Follow-along: '+str(exc)


def _hud_action(context,area,region,action,value):
    """UI dispatch runs only inside Blender's main-thread modal operator."""
    try:
        if action=='GUIDE_NEXT' and TOUR.waiting:
            _acknowledge_guide()
        elif action=='GUIDE_NEXT' and S.get('tip_hold'):
            _finish_tip()
        elif action=='TIP':
            _toggle_tip()
        elif action=='LIBRARY' and S.get('studio_player'):
            S['overview_active']=False;S['overview_hold']=None
            TOUR.clear()
            TEACHER.leave()
            S['playing']=False;S['autoplay']=False;S['visible']=False;FOLLOW.waiting=False
            S['studio_mode']=True;S['hud'].scroll=0;S['hud'].last_active=None
        elif S.get('studio_mode') and action!='CLOSE':
            if S.get('studio_action'):S['studio_action'](context,area,region,action,value)
        elif action=='CLOSE':
            S['overview_active']=False;S['overview_hold']=None
            TOUR.clear()
            TEACHER.leave()
            S['studio_mode']=False
            S['hud_open']=False
            _apply_floating_action({'action':'HIDE'})
            if S.get('studio_player'):
                area.spaces.active.show_region_ui=True
                S['studio_player']=False
        elif action=='APPLY_STEP':
            with context.temp_override(area=area,region=region):
                bpy.ops.view3d.excad_apply_step('INVOKE_DEFAULT')
        elif action=='IMPORT_FILE':
            with context.temp_override(area=area,region=region):
                bpy.ops.view3d.excad_native_import('INVOKE_DEFAULT')
        elif action=='TEACHER_VIEW':
            _teacher_view(area)
        elif action=='SPEED_SET':
            speeds=viewport_hud.SPEEDS
            _apply_floating_action({'action':'SPEED','value':speeds[round(float(value)*(len(speeds)-1))]})
        elif action=='SPEED':
            current=float(context.window_manager.excadmple_speed)
            speeds=viewport_hud.SPEEDS
            nxt=next((s for s in speeds if s>current+.001),speeds[0])
            _apply_floating_action({'action':'SPEED','value':nxt})
        elif action=='PHASE':
            _apply_floating_action({'action':'PHASE','index':value[0],'stage':value[1]})
        elif action=='OVERVIEW':
            TOUR.clear();TEACHER.stop_voice();TEACHER.step=None;TEACHER.focus_key=None
            S['overview_active']=True;S['overview_hold']=None;S['teaching_beat']=None;S['callout_button']=None
            S['elapsed']=0.;S['hud'].reason_scroll=0;_play()
        elif action=='STEP':
            S['hud'].reason_scroll=0
            chapters=engine.design_decisions(S['lesson'] or S.get('spec_meta') or {})
            if 0<=value<len(chapters):
                S['overview_active']=False;S['overview_hold']=None
                _jump_to_step(chapters[value]['start']);_play()
        elif action in ('NEXT','PREVIOUS','REPEAT') and S['lesson']:
            p=engine.position(S['lesson'],S['elapsed'])
            chapters=engine.design_decisions(S['lesson'])
            index=-1 if S.get('overview_active') else engine.decision_index(S['lesson'],p['index'])
            if action=='PREVIOUS' and index<=0:
                _hud_action(context,area,region,'OVERVIEW',None);return
            shift={'NEXT':1,'PREVIOUS':-1,'REPEAT':0}[action]
            target=max(0,min(len(chapters)-1,index+shift))
            running=S['playing']
            if action=='REPEAT':TOUR.repeat(chapters[target]['id'])
            _jump_to_step(chapters[target]['start'])
            _play()
        elif action=='INCLUDE':
            _init_follow_selection()
            _apply_floating_action({'action':'INCLUDE','index':value,'value':not S['included'][value]})
        else:
            _apply_floating_action({'action':action,'value':value})
    except Exception as exc:
        S['error']='HUD: '+str(exc)
    finally:
        _redraw()


def _frame_data():
    if not S['lesson']:return None
    p=engine.position(S['lesson'],S['elapsed'])
    if PREVIEW=='STEP':
        step=p['step'];p=dict(p,frame=step['frames'][-1])
    elif PREVIEW=='FINAL':
        p=dict(p,frame=S['lesson']['steps'][-1]['frames'][-1])
    return p,engine.triangles(p['frame'])


def _shader():
    global SHADER
    if SHADER is None:SHADER=gpu.shader.from_builtin('UNIFORM_COLOR')
    return SHADER


def _reference_point(p):
    if S.get('studio_player') and TEACHER.scene is not None:
        return tuple(Vector(p)+TEACHER.offset)
    if S.get('puree_open') and OVERLAY:
        obj=bpy.context.active_object
        if obj and obj.type=='MESH':return tuple(obj.matrix_world @ Vector(p))
        return tuple(p)
    return tuple(p[i]+REF_OFFSET[i] for i in range(3))


def _batch(kind,positions,color):
    if not positions:return
    vertices=[_reference_point(p) for p in positions]
    shader=_shader()
    if kind=='POINTS':
        # Point size is only honoured by the point shader on some GPU backends.
        try:shader=gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
        except Exception:pass
    batch=batch_for_shader(shader,kind,{'pos':vertices})
    shader.bind()
    opacity=FOLLOW.opacity if S.get('puree_open') else 1.
    shader.uniform_float('color',(*color[:3],color[3]*opacity))
    batch.draw(shader)


def _draw_3d():
    if not _view_is_target():return
    if S.get('studio_player'):
        frame=getattr(TEACHER,'frame',None)
        if frame is None:return
        p=engine.position(S['lesson'],S['elapsed'])
        # All vertices are native Blender operation results; no model data
        # or Undo entries are inserted in the learner scene. Only the look
        # imitates Blender's own Object/Edit Mode display.
        mode,sel_mode=_shown_modes(p)
        edit=mode=='EDIT'
        phase,t=_gesture_phase(p)
        selecting=edit and p['stage']!='TOOL' and (p['stage']!='SELECT' or (phase=='SELECT' and t>.55))
        mesh=_teacher_mesh(frame)
        theme=_blender_theme()
        gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL');gpu.state.depth_mask_set(True)
        try:
            _draw_shaded(mesh,theme['solid'],theme['light'])
            gpu.state.depth_mask_set(False)
            if edit:_batch('TRIS',mesh['all'],theme['face'])
            if selecting:_batch('TRIS',mesh['selected'],theme['face_select'])
            if edit:
                _batch('LINES',mesh['edges'],theme['wire'])
                verts=frame['vertices']
                if selecting:
                    _batch('LINES',[v for a,b in frame.get('selected_edges',[]) if a<len(verts) and b<len(verts) for v in (verts[a],verts[b])],theme['select'])
                if sel_mode=='VERT':
                    gpu.state.point_size_set(theme['vertex_size'])
                    _batch('POINTS',verts[:20000],theme['vertex'])
                    if selecting:
                        chosen={i for a,b in frame.get('selected_edges',[]) for i in (a,b)}
                        _batch('POINTS',[verts[i] for i in chosen if i<len(verts)],theme['select'])
                    gpu.state.point_size_set(1)
                axis=blender_look.constraint_axis(p['step'])
                if p['stage']=='OPERATE' and axis:
                    c=engine.selected_centroid(p['step']['frames'][0])
                    span=max(1.,max(TEACHER.lesson_bounds[1][i]-TEACHER.lesson_bounds[0][i] for i in range(3))) if hasattr(TEACHER,'lesson_bounds') else 4.
                    d=[0.,0.,0.];d['XYZ'.index(axis)]=span*3
                    _batch('LINES',[[c[i]-d[i] for i in range(3)],[c[i]+d[i] for i in range(3)]],blender_look.AXIS_COLORS[axis])
        finally:
            gpu.state.depth_mask_set(True);gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')
        return
    info=_frame_data()
    if not info:return
    p,(solid,selected,edges)=info
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.depth_mask_set(False)
    try:
        _batch('TRIS',solid,COLOR_FACES)
        _batch('TRIS',selected,COLOR_SELECTED)
        _batch('LINES',edges,COLOR_LINES)
        s=p['frame']
        colored=[]
        for a,b in s.get('selected_edges',[]):
            vs=s['vertices']
            if a<len(vs) and b<len(vs):colored.extend((vs[a],vs[b]))
        _batch('LINES',colored,COLOR_EDGES)
        if p['stage']=='OPERATE' and p['step']['operator']=='mesh.extrude_region_move':
            tgt=engine.selected_centroid(p['frame'])
            end=(tgt[0],tgt[1],tgt[2]+.25)
            _batch('LINES',[tgt,end],(1,.76,.20,1))
    finally:
        gpu.state.depth_mask_set(True)
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')


_MESH_CACHE={}


def _teacher_mesh(frame):
    """Triangles and per-triangle normals of a native snapshot, cached per frame."""
    key=(id(S['lesson']),id(frame),len(frame['vertices']))
    if _MESH_CACHE.get('key')!=key:
        import numpy as np
        solid,selected,edges=engine.triangles(frame)
        tris=np.array(solid+selected,dtype=np.float32).reshape(-1,3)
        tri=tris.reshape(-1,3,3)
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
        _MESH_CACHE.clear()
        _MESH_CACHE.update(key=key,tris=tris,normals=normals,selected=selected,edges=edges,all=solid+selected)
    return _MESH_CACHE


def _blender_theme():
    """The learner's own Blender theme and viewport shading, so the teacher
    looks like Blender itself; falls back to default-theme values."""
    t=dict(blender_look.THEME);t['light']='STUDIO';t['vertex_size']=3*_dpi();t['face']=(0,0,0,.04)
    try:
        v3d=bpy.context.preferences.themes[0].view_3d
        def rgba(name,alpha=None):
            c=tuple(getattr(v3d,name))
            return (c[0],c[1],c[2],c[3] if len(c)>3 and alpha is None else (alpha if alpha is not None else 1.))
        t['wire']=rgba('wire_edit',1.);t['select']=rgba('edge_select',1.)
        t['face_select']=rgba('face_select');t['face']=rgba('face')
        t['vertex']=rgba('vertex',1.);t['vertex_size']=float(v3d.vertex_size)*_dpi()
    except Exception:pass
    try:
        shading=bpy.context.space_data.shading
        t['light']=shading.light
        if shading.color_type=='SINGLE':t['solid']=tuple(shading.single_color)[:3]
        else:t['solid']=(.8,.8,.8)  # Blender's default material viewport colour
    except Exception:pass
    return t


def _draw_shaded(mesh,base,light_mode='STUDIO'):
    """Solid-mode shading approximating Blender's studio light (key light from
    the upper left of the view plus a camera fill); FLAT is unlit."""
    import numpy as np
    if not len(mesh['tris']):return
    rv3d=bpy.context.space_data.region_3d
    eye=np.array(tuple(rv3d.view_rotation@Vector((0,0,1))),dtype=np.float32)
    key=np.array(tuple((rv3d.view_rotation@Vector((-.45,.6,.66))).normalized()),dtype=np.float32)
    if light_mode=='FLAT':shade=np.ones(len(mesh['normals']),dtype=np.float32)
    else:
        n=mesh['normals']
        shade=.28+.52*np.abs(n@key)+.22*np.abs(n@eye)
        shade=np.minimum(shade,1.)
    rgb=np.repeat(shade[:,None]*np.array(base,dtype=np.float32),3,axis=0)
    colors=np.concatenate([rgb,np.ones((len(rgb),1),dtype=np.float32)],axis=1)
    pos=mesh['tris']+np.array(tuple(TEACHER.offset),dtype=np.float32)
    shader=gpu.shader.from_builtin('SMOOTH_COLOR')
    batch=batch_for_shader(shader,'TRIS',{'pos':pos,'color':colors})
    shader.bind();batch.draw(shader)


def _rect(x,y,w,h,color):
    shader=_shader()
    verts=[(x,y),(x+w,y),(x+w,y+h),(x,y),
           (x+w,y+h),(x,y+h)]
    batch=batch_for_shader(shader,'TRIS',{'pos':verts})
    shader.bind()
    shader.uniform_float('color',color)
    batch.draw(shader)


def _line(points,color):
    shader=_shader()
    batch=batch_for_shader(shader,'LINES',{'pos':points})
    shader.bind();shader.uniform_float('color',color);batch.draw(shader)


INK=(.04,.04,.05,1)
ACCENT=(.10,.46,.82,1)
UI_BOOST=0.87


def _dpi():
    """Blender's display scale (includes Retina pixel doubling)."""
    try:return max(.5,float(bpy.context.preferences.system.ui_scale))
    except Exception:return 1.


def _k():
    """Size of one tutorial UI unit in region pixels: deliberately large."""
    return _dpi()*UI_BOOST


def _rrect(x,y,w,h,r,color):
    r=max(0.,min(r,w/2,h/2))
    if r<1:return _rect(x,y,w,h,color)
    verts=[]
    def quad(a,b,c,d):verts.extend((a,b,c,a,c,d))
    quad((x+r,y),(x+w-r,y),(x+w-r,y+h),(x+r,y+h))
    quad((x,y+r),(x+r,y+r),(x+r,y+h-r),(x,y+h-r))
    quad((x+w-r,y+r),(x+w,y+r),(x+w,y+h-r),(x+w-r,y+h-r))
    for cx,cy,a0 in ((x+w-r,y+h-r,0),(x+r,y+h-r,90),(x+r,y+r,180),(x+w-r,y+r,270)):
        for i in range(6):
            t0=math.radians(a0+i*15);t1=math.radians(a0+(i+1)*15)
            verts.extend(((cx,cy),(cx+r*math.cos(t0),cy+r*math.sin(t0)),(cx+r*math.cos(t1),cy+r*math.sin(t1))))
    shader=_shader()
    batch=batch_for_shader(shader,'TRIS',{'pos':verts})
    shader.bind();shader.uniform_float('color',color);batch.draw(shader)


def _card(x,y,w,h,k,fill=(1,1,1,1),border=INK,radius=12,shadow=True,line=2):
    """The tutorial's own surface: white, rounded, black frame."""
    if shadow:_rrect(x+4*k,y-5*k,w,h,radius*k,(0,0,0,.20))
    t=line*k
    _rrect(x-t,y-t,w+2*t,h+2*t,radius*k+t,border)
    _rrect(x,y,w,h,radius*k,fill)


def _wrap_px(text,width,size,max_lines):
    words=str(text).split();lines=['']
    for word in words:
        candidate=(lines[-1]+' '+word).strip()
        if lines[-1] and _measure(candidate,size)>width:lines.append(word)
        else:lines[-1]=candidate
    if len(lines)>max_lines:
        lines=lines[:max_lines];lines[-1]=lines[-1].rstrip('.,;')+'…'
    return [l for l in lines if l]


def _arrow(ax,ay,bx,by,k,color):
    """Thick arrow from (ax,ay) whose head touches (bx,by)."""
    d=Vector((bx-ax,by-ay))
    if d.length<8*k:return
    d.normalize();n=Vector((-d.y,d.x));w=3.2*k;head=22*k
    tip=Vector((bx,by));base=tip-d*head;a=Vector((ax,ay))
    verts=[tuple(a+n*w),tuple(a-n*w),tuple(base+n*w),tuple(a-n*w),tuple(base-n*w),tuple(base+n*w),
           tuple(tip),tuple(base+n*13*k),tuple(base-n*13*k)]
    shader=_shader();batch=batch_for_shader(shader,'TRIS',{'pos':verts})
    shader.bind();shader.uniform_float('color',color);batch.draw(shader)


_TEX_CACHE={}
IMAGE_LABELS={'ai-generated':'AI-generated illustration','web':'Web image','author-supplied':'Author image'}


def _illustration(rel):
    """GPU texture for a teaching illustration prepared by the isolated compiler.

    Reads <image>.rgba.z only; never loads images into the learner's bpy.data."""
    lesson=S.get('lesson') or {}
    source=lesson.get('source')
    if not rel or not source:return None
    path=Path(source).parent/(rel+'.rgba.z')
    key=str(path)
    if key in _TEX_CACHE:return _TEX_CACHE[key]
    result=None
    try:
        import struct,zlib
        import numpy as np
        data=path.read_bytes()
        if data[:6]==b'EXIMG1':
            w,h=struct.unpack('<II',data[6:14]);raw=zlib.decompress(data[14:])
            if 0<w<=4096 and 0<h<=4096 and len(raw)==w*h*4:
                pixels=np.frombuffer(raw,dtype=np.uint8).astype(np.float32)/255.
                buffer=gpu.types.Buffer('FLOAT',w*h*4,pixels)
                # Keep the source buffer alive with the texture: GPU backends
                # may upload it after this call returns.
                result=(gpu.types.GPUTexture((w,h),format='RGBA8',data=buffer),w,h,buffer)
    except Exception:result=None
    _TEX_CACHE[key]=result
    return result


def _draw_texture(texture,x,y,w,h):
    shader=gpu.shader.from_builtin('IMAGE')
    batch=batch_for_shader(shader,'TRI_FAN',{'pos':((x,y),(x+w,y),(x+w,y+h),(x,y+h)),
                                             'texCoord':((0,0),(1,0),(1,1),(0,1))})
    shader.bind();shader.uniform_sampler('image',texture);batch.draw(shader)


_ICON_CACHE={}


def _icon_triangles(name):
    """Blender's own tool icon geometry (datafiles/icons/<name>.dat).

    Format: b'VCO', version 0, size x/y, offset x/y, then per-triangle
    vertex coordinates (2 bytes each, 0-255) followed by RGBA colours."""
    if name in _ICON_CACHE:return _ICON_CACHE[name]
    result=None
    try:
        folder=bpy.utils.system_resource('DATAFILES',path='icons')
        data=(Path(folder)/(name+'.dat')).read_bytes()
        if data[:3]==b'VCO' and data[3]==0:
            body=data[8:];count=len(body)//18
            coords=body[:count*6];colors=body[count*6:count*18]
            pos=[(coords[2*i]/255.,coords[2*i+1]/255.) for i in range(count*3)]
            col=[tuple(colors[4*i+j]/255. for j in range(4)) for i in range(count*3)]
            if pos:result=(pos,col)
    except Exception:result=None
    _ICON_CACHE[name]=result
    return result


def _tool_icon(x,y,size,tool_id,k,fallback=''):
    """A replica of the toolbar button: dark tile with Blender's real icon."""
    _rrect(x,y,size,size,8*k,(.24,.24,.24,1))
    name=(S.get('toolbar_icons') or {}).get(tool_id)
    geom=_icon_triangles(name) if name else None
    if geom and len(geom[0])>=3:
        pos,col=geom;pad=size*.14;inner=size-2*pad
        shader=gpu.shader.from_builtin('SMOOTH_COLOR')
        batch=batch_for_shader(shader,'TRIS',{'pos':[(x+pad+u*inner,y+pad+v*inner,0.) for u,v in pos],'color':col})
        shader.bind();batch.draw(shader)
    elif fallback:
        fs=size*.42
        _font(x+(size-_measure(fallback,round(fs)))/2,y+size*.32,fallback,round(fs),(1,1,1,1))


def _segments(points,color):
    """Connected polyline; LINES primitives need explicit vertex pairs."""
    if len(points)<2:return
    pairs=[q for a,b in zip(points,points[1:]) for q in (a,b)]
    _line(pairs,color)


# Classic pointer silhouette, tip at origin, y pointing down (pixel units at scale 1).
CURSOR_SHAPE=((0,0),(0,-21),(5,-16),(9,-25),(12.5,-23.5),(8.5,-15),(15,-15))


def _cursor(x,y,scale,outline,fill):
    """Large filled teacher pointer; drawn only, never moves the OS cursor."""
    def tris(points):
        # Fan around the shaft/hand split keeps this concave outline correct.
        a,b,c,d,e,f,g=points
        return [a,b,c, a,c,f, a,f,g, c,d,f, d,e,f]
    shader=_shader()
    for grow,color in ((1.9,outline),(0.,fill)):
        cx,cy=5.5,-15.
        pts=[]
        for px,py in CURSOR_SHAPE:
            dx,dy=px-cx,py-cy;length=max(1e-6,math.hypot(dx,dy))
            pts.append((x+(px+dx/length*grow)*scale,y+(py+dy/length*grow)*scale))
        batch=batch_for_shader(shader,'TRIS',{'pos':tris(pts)})
        shader.bind();shader.uniform_float('color',color);batch.draw(shader)


def _font(x,y,value,size=12,color=(.93,.97,.99,1)):
    blf.size(0,max(6,size))
    blf.color(0,*color)
    blf.position(0,x,y,0)
    blf.draw(0,str(value))


def _wrap(value,width=47,lines=3):
    words=str(value).split()
    output=['']
    for word in words:
        candidate=(output[-1]+' '+word).strip()
        if len(candidate)>width and output[-1]:output.append(word)
        else:output[-1]=candidate
    return output[:lines]


def _draw_2d():
    if not _view_is_target() or S['explore'] or S.get('overview_active'):return
    if not S.get('studio_player') and (S.get('puree_open') or S['hud_open']) and (not FOLLOW.callouts or PREVIEW is not None):return
    p=engine.position(S['lesson'],S['elapsed'])
    step=p['step'];frame=p['frame'];stage=p['stage']
    if S.get('studio_player') and getattr(TEACHER,'frame',None):
        frame=TEACHER.frame
    ctx=bpy.context;region=ctx.region
    if not region:return
    center=engine.selected_centroid(frame)
    point=Vector(_reference_point(center))
    try:anchor=location_3d_to_region_2d(region,ctx.space_data.region_3d,point)
    except Exception:anchor=None
    x0,y0=(anchor.x,anchor.y) if anchor else (region.width*.60,region.height*.40)
    # Keep the lightweight tutorial content near its source geometry,
    # rather than presenting a second large control panel.
    minimal=bool(S.get('puree_open') or S['hud_open'])
    boxw=min(360,max(180,region.width-32)) if minimal else min(408,max(235,region.width*.48))
    boxh=138 if minimal else (167 if stage=='WHY' else 145)
    left=max(12,min(region.width-boxw-12,x0+33))
    bottom=max(65,min(region.height-boxh-22,y0+40))
    # Keep contextual reasoning out from underneath the movable player
    # whenever there is sufficient free viewport space.
    panel=S.get('puree_bounds') if S.get('puree_open') else None
    if _hud_target(ctx) and S['hud']:
        panel,_,_=S['hud'].layout(region.width,region.height,_hud_state())
    if panel:
        hx,hy,hw,hh=panel
        if left<hx+hw and left+boxw>hx and bottom<hy+hh and bottom+boxh>hy:
            if hx-boxw-12>=12:left=hx-boxw-12
            elif hx+hw+boxw+12<=region.width:left=hx+hw+12
            elif hy-boxh-12>=12:bottom=hy-boxh-12
            elif hy+hh+boxh+12<=region.height:bottom=hy+hh+12
    if minimal:
        _draw_compact_hint(p,stage,step,anchor,left,bottom,boxw,boxh)
        return
    gpu.state.blend_set('ALPHA')
    try:
        # Strong spatial anchor on the actual selected geometry, not a side tutorial.
        _line([(x0,y0),(left,bottom+boxh-55)],(.96,.73,.30,.87))
        _rect(left-3,bottom-3,boxw+6,boxh+6,(.015,.035,.055,.58))
        _rect(left,bottom,boxw,boxh,(.06,.10,.14,.94))
        _rect(left,bottom+boxh-5,boxw,5,(.95,.65,.23,1))
        _font(left+13,bottom+boxh-26,f'EXCADMPLE · {p["index"]+1}/{len(S["lesson"]["steps"])} · {stage}',10,(1,.75,.31,1))
        _font(left+13,bottom+boxh-49,step.get('title','Blender Operation')[:52],15)
        if stage=='TOOL':
            _rect(left+13,bottom+27,66,37,(.94,.63,.19,1))
            _font(left+23,bottom+38,step.get('shortcut','')[:8],17,(.06,.10,.13,1))
            _font(left+92,bottom+50,step.get('tool','Blender operator')[:35],13,(1,.88,.61,1))
            _font(left+92,bottom+32,step.get('operator','')[:36],11)
            _font(left+13,bottom+12,'BLENDER BUILT-IN TOOL · THIS IS NOT A NEW CAD OPERATOR',9,(.62,.78,.81,1))
        elif stage=='SELECT':
            _font(left+13,bottom+69,'Select the highlighted original mesh geometry',12,(1,.79,.42,1))
            _font(left+13,bottom+45,step.get('select','').replace('_',' ').upper(),11)
            _font(left+13,bottom+23,'Use Blender Face/Edge Select, then activate the tool',11)
        elif stage=='OPERATE':
            _font(left+13,bottom+63,'Source geometry computed by Blender native bpy.ops',11,(.74,.92,.93,1))
            amount=', '.join(f'{k} = {v}' for k,v in step.get('args',{}).items())
            _font(left+13,bottom+43,amount[:61],11,(1,.8,.46,1))
            frac=p['fraction'];progress=min(1,max(0,(frac-.32)/(.79-.32)))
            _rect(left+13,bottom+22,(boxw-26)*progress,6,(.93,.71,.28,1))
        elif stage=='PARAMETER':
            amount=', '.join(f'{k} = {v}' for k,v in step.get('args',{}).items())
            _rect(left+13,bottom+25,boxw-26,35,(.13,.19,.25,1))
            _font(left+22,bottom+38,amount[:57],14,(1,.82,.46,1))
            _font(left+13,bottom+12,'Blender native input → Enter to confirm',10)
        else:
            _font(left+13,bottom+83,'DESIGN REASONING · '+step.get('why_source','')[:30],11,(1,.74,.35,1))
            for i,line in enumerate(_wrap(step.get('why','No authored reasoning for this operation'),49,3)):
                _font(left+13,bottom+63-i*17,line,11)
            _font(left+13,bottom+10,'Reason comes from tutorial author, not inferred from the model',9,(.66,.78,.83,1))
        # The learner sees the intended click target. This guidance cursor
        # is drawn in the viewport and never injects a mouse event or
        # pretends to be a recording of the original designer's clicks.
        phase_fraction=p['fraction']
        sx,sy=(left+47,bottom+44)
        if stage=='TOOL':
            px,py=(sx,sy)
        elif stage=='SELECT':
            t=max(0,min(1,(phase_fraction-.16)/.16))
            px=sx+(x0-sx)*t
            py=sy+(y0-sy)*t
        else:
            px,py=(x0,y0)
        _line([(px,py),(px+11,py-15),(px+13,py-8),
               (px+21,py-8),(px,py)],(.97,.86,.52,1))
        _font(px+16,py-25,'GUIDE',9,(.98,.82,.38,1))
        if stage in ('SELECT','OPERATE'):
            _line([(x0-10,y0),(x0+10,y0),(x0,y0-10),(x0,y0+10)],
                  (.99,.74,.27,.86))
        _rect(12,region.height-51,222,35,(.06,.15,.19,.81))
        _font(22,region.height-34,'VIRTUAL EXPERT · REFERENCE',11,(.4,.94,.95,1))
        _font(22,region.height-47,'Your real Blender model stays editable',9)
    finally:
        gpu.state.blend_set('NONE')


def _toolbar_entries(ctx):
    """Edit Mode toolbar order from Blender's own tool definitions (read-only)."""
    cached=S.get('toolbar_entries')
    if cached is not None:return cached
    entries=[]
    try:
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
        cls=ToolSelectPanelHelper._tool_class_from_space_type('VIEW_3D')
        icons={}
        for item in cls.tools_from_context(ctx,mode='EDIT_MESH'):
            if item is None:entries.append(None);continue
            group=[i for i in (item if type(item) is tuple else (item,)) if i is not None and hasattr(i,'idname')]
            entries.append(tuple(i.idname for i in group))
            for i in group:
                if isinstance(getattr(i,'icon',None),str):icons[i.idname]=i.icon
        S['toolbar_icons']=icons
    except Exception:entries=[]
    S['toolbar_entries']=entries
    return entries


def _teacher_tool_anchor(ctx,step):
    """Read-only toolbar anchor; never activates a native tool.

    Returns (point, native, (lo, hi), slot). slot is the ESTIMATED rectangle of
    this tool's button (blender_look.toolbar_slot) or None, in which case the
    whole toolbar region is indicated."""
    region=ctx.region
    tools=next((r for r in ctx.area.regions if r.type=='TOOLS' and r.width>1),None)
    # Mesh tools are not present in the Object Mode toolbar. In that case
    # show an explicitly separate teacher cue instead of pointing at a wrong icon.
    if tools and ctx.mode=='EDIT_MESH' and TEACHER.tool_id:
        x=max(6,min(region.width-20,tools.x+tools.width-region.x+6))
        lo=max(12,tools.y-region.y)
        hi=min(region.height-12,tools.y+tools.height-region.y)
        slot=None
        found=blender_look.toolbar_slot(_toolbar_entries(ctx),TEACHER.tool_id,
                                        ctx.preferences.system.ui_scale,tools.width)
        if found:
            offset,height=found
            try:
                top=tools.view2d.view_to_region(0,-offset,clip=False)[1]
                bottom=tools.view2d.view_to_region(0,-offset-height,clip=False)[1]
            except Exception:
                top=tools.height-offset;bottom=top-height
            dy=tools.y-region.y
            top+=dy;bottom+=dy
            if lo<=bottom and top<=hi:
                slot=(tools.x-region.x,bottom,tools.width,top-bottom)
                return Vector((slot[0]+slot[2],(bottom+top)/2)),True,(lo,hi),slot
        if hi>lo:
            return Vector((x,(lo+hi)/2)),True,(lo,hi),None
    return Vector((24,max(44,region.height-100))),False,None,None


def _draw_compact_hint(p,stage,step,anchor,left,bottom,w,h):
    """The teacher points, speaks and waits at the same visible referent.

    One large white card per cue, with an arrow to its referent. A tool cue
    shows Blender's real tool icon, the toolbar slot, the shortcut and, on a
    first visit, "Your turn" with a local Next (auto-continues when the
    learner picks the same tool)."""
    ctx=bpy.context
    beat=S.get('teaching_beat')
    if S.get('attention_key')!=(p['index'],stage):return
    if not beat or TEACHER.scene is None:return
    if not (S['playing'] or TOUR.waiting or TEACHER.voice_active()):return
    target=beat.get('target','none')
    if beat.get('details') and target=='none':target='tool'
    if target=='none' and beat.get('image'):target='overview'
    if target=='none':
        if S.get('attention_visible_since') is None:S['attention_visible_since']=time.monotonic()
        return
    region=ctx.region;W,H=region.width,region.height;k=_k()
    waiting=bool(TOUR.waiting)
    pulse=.5+.5*math.sin(time.monotonic()*4)
    left,bottom,right,top=_usable_window(ctx)
    if right-left<200*k:left,right=12,W-12
    if top-bottom<160*k:bottom,top=12,H-12
    tool_target=target=='tool'
    compact=bool(beat.get('compact')) and not waiting
    slot=None;native=False;offscreen=False;spot=None
    if tool_target:
        _toolbar_entries(ctx)
        point,native,extent,slot=_teacher_tool_anchor(ctx,step)
        ax,ay=point.x+(4*k if slot else 0),point.y
    else:
        frame=getattr(TEACHER,'frame',None) or step['frames'][0]
        verts=frame['vertices'];ids=set()
        if target=='overview':ids=set(range(len(verts)))
        else:
            for f in frame.get('selected_faces',[]):
                if 0<=f<len(frame['faces']):ids.update(frame['faces'][f])
            for e in frame.get('selected_edges',[]):ids.update(e)
        projected=[]
        for i in list(ids)[:4000]:
            if 0<=i<len(verts):
                q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point(verts[i])))
                if q:projected.append(q)
        m=26*k
        if projected:
            lx=min(q.x for q in projected)-m;ly=min(q.y for q in projected)-m
            rx=max(q.x for q in projected)+m;ry=max(q.y for q in projected)+m
            ax=(lx+rx)/2;ay=(ly+ry)/2
        elif anchor:
            ax,ay=anchor.x,anchor.y;lx,ly,rx,ry=ax-50*k,ay-50*k,ax+50*k,ay+50*k
        else:
            ax,ay=left+20,top-20;lx=ly=rx=ry=0;offscreen=True
        offscreen=offscreen or not (left<=ax<=right and bottom<=ay<=top)
        if not offscreen and target in ('geometry','result'):spot=(lx,ly,rx-lx,ry-ly)
        ax=max(left,min(right,ax));ay=max(bottom,min(top,ay))
    # ---- content, measured in tutorial units
    pad=20*k;head=(22 if compact else 28)*k;body=(18 if compact else 21)*k;line_h=body*1.4
    cw=min((430 if compact else 600)*k,right-left)
    caption=attention.display_text(beat)
    shortcut=step.get('shortcut','')
    icon=(52 if compact else 64)*k if tool_target else 0
    if tool_target:
        title=step.get('tool') or beat.get('title') or 'Tool'
        where=blender_look.tool_location(step.get('operator'),bool(TEACHER.tool_id),native)
        if offscreen:pass
    else:
        title=beat.get('title') or step.get('title','')
        if offscreen:caption='Outside the view: orbit or pan to see it. '+caption
    text_w=cw-2*pad
    lines=_wrap_px(caption,text_w,round(body),3 if compact else 6)
    hint=(S.get('follow_hint') or blender_look.learner_mode_hint(ctx.mode)) if tool_target else ''
    # Progressive disclosure: tip / how-to / menu location only on request.
    cue=(p['index'],stage)
    if S.get('card_more_cue')!=cue:S['card_more']=False;S['card_more_cue']=cue
    details=list(beat.get('details',[]))
    more=bool(details) and bool(S.get('card_more'))
    detail_lines=[l for d in details for l in _wrap_px('• '+d,text_w,round(body*.85),8)] if more else []
    more_button=bool(details)
    # Same words as the narration; silent beats fall back to a short prompt.
    turn=S.get('beat_turn','') or (attention.turn_text(beat,True) if waiting else '')
    turn_lines=_wrap_px(turn,text_w-8*k,round(body),2) if turn else []
    hint_lines=_wrap_px(hint,text_w,round(body*.9),2) if hint else []
    header_h=max(icon,head*1.3)
    picture=_illustration(beat.get('image')) if beat.get('image') else None
    pic_h=0;pic_lines=[]
    if picture:
        _,pw,ph=picture[:3]
        pic_h=min(text_w*ph/max(1,pw),(240 if compact else 300)*k)
        label=IMAGE_LABELS.get(beat.get('image_source'),'Illustration')
        if beat.get('image_source')=='web' and beat.get('image_credit'):label+=' · '+beat['image_credit']
        pic_lines=_wrap_px(' · '.join(t for t in (beat.get('image_caption',''),label) if t),text_w,round(body*.75),2)
    ch=pad+header_h+(14*k)+len(lines)*line_h+(len(turn_lines)*line_h+18*k if turn_lines else 0)
    ch+=(pic_h+14*k+len(pic_lines)*body*.95) if picture else 0
    ch+=len(hint_lines)*body*1.3+(8*k if hint_lines else 0)
    ch+=len(detail_lines)*body*1.2+(10*k if detail_lines else 0)
    holding=S.get('tip_hold')==cue
    button=(150*k,56*k) if (waiting or holding) else None
    ch+=(max(button[1] if button else 0,40*k)+14*k) if (button or more_button) else 0
    ch+=pad
    panel=None
    if _hud_target(ctx) and S['hud']:panel,_,_=S['hud'].layout(W,H,_hud_state())
    obstacles=[r for r in (panel,_redo_rect(ctx,p),spot,_teacher_screen_rect(ctx)) if r]
    cx,cy,cw,ch=attention.best_bubble((ax,ay),(cw,ch),(left,bottom,right,top),obstacles)
    bx=max(cx,min(cx+cw,ax));by=max(cy,min(cy+ch,ay))
    gpu.state.blend_set('ALPHA')
    try:
        if spot and not offscreen:
            # Dim the viewport around the referent; spotlight stays behind the HUD.
            shade=(.015,.02,.035,.40 if waiting else .22)
            x,y,bw,bh=spot;x=max(0,min(W,x));y=max(0,min(H,y))
            r=max(x,min(W,x+bw));t=max(y,min(H,y+bh))
            for xx,yy,ww,hh in [(0,0,W,y),(0,t,W,H-t),(0,y,x,t-y),(r,y,W-r,t-y)]:
                if ww>0 and hh>0:_rect(xx,yy,ww,hh,shade)
            b=(3+2*pulse)*k
            for xx,yy,ww,hh in [(x,y,r-x,b),(x,t-b,r-x,b),(x,y,b,t-y),(r-b,y,b,t-y)]:
                if ww>0 and hh>0:_rect(xx,yy,ww,hh,ACCENT)
    finally:
        gpu.state.blend_set('NONE')
    def overlay():
        gpu.state.blend_set('ALPHA')
        try:
            if slot:
                # Pulsing frame on the toolbar button (estimated slot); the native
                # button itself is drawn by the toolbar region on top.
                sx,sy,sw,sh=slot;b=(3+3*pulse)*k
                for xx,yy,ww,hh in [(sx-b,sy-b,sw+2*b,b),(sx-b,sy+sh,sw+2*b,b),(sx-b,sy,b,sh),(sx+sw,sy,b,sh)]:
                    _rect(xx,yy,ww,hh,ACCENT)
            elif tool_target and native:
                lo,hi=extent;x0=ax-4*k
                _rect(x0,lo,5*k,hi-lo,ACCENT)
            if not offscreen and not compact and (native or not tool_target):
                # Arrow from the card edge to the referent.
                ex=cx+cw/2;ey=cy+ch/2
                sx=cx if ax<cx else cx+cw if ax>cx+cw else ex
                sy=cy if ay<cy else cy+ch if ay>cy+ch else ey
                _arrow(sx,sy,ax,ay,k,ACCENT)
            _card(cx,cy,cw,ch,k)
            _rrect(cx,cy+ch-7*k,cw,7*k,3*k,ACCENT)
            y=cy+ch-pad
            if tool_target:
                _tool_icon(cx+pad,y-icon,icon,TEACHER.tool_id,k,title[:1].upper())
                tx=cx+pad+icon+16*k;ty=y-icon/2-head*.4
                _font(tx,ty,title[:34],round(head),INK)
                if shortcut:_keycap(tx+_measure(title[:34],round(head))+14*k,ty-6*k,shortcut,False,k)
                y-=header_h
            else:
                _font(cx+pad,y-head*1.05,title[:48],round(head),INK)
                y-=header_h
            y-=14*k
            if picture:
                tex,pw,ph=picture[:3];pw_draw=pic_h*pw/max(1,ph)
                px=cx+pad+(text_w-pw_draw)/2
                _rrect(px-1.5*k,y-pic_h-1.5*k,pw_draw+3*k,pic_h+3*k,4*k,(.78,.80,.83,1))
                _draw_texture(tex,px,y-pic_h,pw_draw,pic_h)
                y-=pic_h+6*k
                for line in pic_lines:
                    y-=body*.95;_font(cx+pad,y+body*.2,line,round(body*.75),(.42,.46,.52,1))
                y-=8*k
            for line in lines:
                y-=line_h;_font(cx+pad,y+line_h*.25,line,round(body),INK)
            if turn_lines:
                y-=10*k;box_h=len(turn_lines)*line_h+12*k
                _rrect(cx+pad-8*k,y-box_h+4*k,cw-2*pad+16*k,box_h,8*k,(.88,.94,1,1))
                for line in turn_lines:
                    y-=line_h;_font(cx+pad,y+line_h*.25,line,round(body),ACCENT)
                y-=8*k
            for line in hint_lines:
                y-=body*1.3;_font(cx+pad,y+body*.3,line,round(body*.9),(.55,.25,.05,1))
            if detail_lines:
                y-=10*k
                for line in detail_lines:
                    y-=body*1.2;_font(cx+pad,y+body*.3,line,round(body*.85),(.30,.34,.40,1))
            S['callout_more']=None
            if more_button:
                label=('Hide tip' if more else 'Tip  ›');size=round(17*k)
                mw=_measure(label,size)+28*k;mh=40*k
                rect=(cx+pad,cy+pad+((56*k-mh)/2 if button else 0),mw,mh)
                _rrect(rect[0]-1.5*k,rect[1]-1.5*k,mw+3*k,mh+3*k,mh/2+1.5*k,(.30,.39,.47,1))
                _rrect(*rect,mh/2,(1,1,1,1))
                _font(rect[0]+14*k,rect[1]+(mh-size)/2+3*k,label,size,(.30,.39,.47,1))
                S['callout_more']=rect
            if button:
                bw,bh=button;rect=(cx+cw-pad-bw,cy+pad,bw,bh)
                _rrect(*rect,10*k,ACCENT)
                label='Next  ›';size=round(22*k)
                _font(rect[0]+(bw-_measure(label,size))/2,rect[1]+(bh-size)/2+3*k,label,size,(1,1,1,1))
                S['callout_button']=rect
            if S.get('attention_visible_since') is None:S['attention_visible_since']=time.monotonic()
        finally:
            gpu.state.blend_set('NONE')
    S['attention_overlay']=overlay


def _start_in_context(context):
    if context.area is None or context.area.type!='VIEW_3D':
        raise RuntimeError('Run from a Blender 3D View')
    S['area_id']=context.area.as_pointer()
    S['window_id']=context.window.as_pointer()
    S['visible']=True


class EXCAD_OT_transport(bpy.types.Operator):
    bl_idname='view3d.excad_native_transport'
    bl_label='exCADmple Playback'
    bl_options={'INTERNAL'}
    action:EnumProperty(items=[(v,v.title(),'') for v in (
        'PLAY','PAUSE','PREVIOUS','NEXT','REPEAT','RESTART','EXPLORE','HIDE')])
    def execute(self,context):
        try:
            if self.action!='HIDE':_start_in_context(context)
            if self.action=='PLAY':_play()
            elif self.action=='PAUSE':S['playing']=False
            elif self.action=='PREVIOUS' and S['lesson']:
                p=engine.position(S['lesson'],S['elapsed'])
                i=max(0,p['index']-(1 if p['local_seconds']<.5 else 0))
                _time_set(engine.step_start(S['lesson'],i))
            elif self.action=='NEXT' and S['lesson']:
                i=engine.position(S['lesson'],S['elapsed'])['index']
                _time_set(engine.step_start(S['lesson'],min(i+1,len(S['lesson']['steps'])-1)))
            elif self.action=='REPEAT' and S['lesson']:
                i=engine.position(S['lesson'],S['elapsed'])['index']
                _time_set(engine.step_start(S['lesson'],i));_play()
            elif self.action=='RESTART':_time_set(0)
            elif self.action=='EXPLORE' and S['lesson']:
                S['playing']=False
                S['explore']=not S['explore']
                if S['explore']:S['elapsed']=engine.total_seconds(S['lesson'])
                _slider_sync()
            elif self.action=='HIDE':
                S['playing']=False;S['visible']=False
            _redraw()
            return {'FINISHED'}
        except Exception as error:
            S['status']='Error preparing Blender native tutorial'
            S['error']=str(error)
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}


class EXCAD_OT_apply_step(bpy.types.Operator):
    bl_idname='view3d.excad_apply_step'
    bl_label='Apply reference operation to your selection?'
    bl_description='Execute the current native operation with the author parameters on the learner selected mesh geometry'
    bl_options={'REGISTER','UNDO'}

    @classmethod
    def poll(cls,context):
        return bool(S['lesson'] and context.mode=='EDIT_MESH' and
                    context.active_object and context.active_object.type=='MESH')

    def invoke(self,context,event):
        return context.window_manager.invoke_confirm(self,event)

    def execute(self,context):
        p=engine.position(S['lesson'],S['elapsed'])
        try:
            if FOLLOW.index==p['index'] and FOLLOW.evidence:
                raise ValueError('This operation has already been observed; undo or navigate first')
            if len(context.objects_in_mode_unique_data)!=1:
                raise ValueError('Select geometry on a single editable mesh')
            bm=bmesh.from_edit_mesh(context.active_object.data)
            if not any(v.select for v in bm.verts):
                raise ValueError('Select the intended geometry first')
            selector=p['step']['select']
            if selector=='highest_edges' and not any(e.select for e in bm.edges):
                raise ValueError('Select the intended edges first')
            if selector.endswith('_face') and not any(f.select for f in bm.faces):
                raise ValueError('Select the intended face first')
            # Uses original built-in operators, not copied reference geometry.
            from .native_compiler import _apply_builtin
            _apply_builtin(p['step']['operator'],p['step']['args'],1.)
            FOLLOW.index=p['index']
            FOLLOW.evidence=True
            FOLLOW.completed.add(p['index'])
            FOLLOW.feedback='Applied author parameters to your selection'
            if FOLLOW.waiting:
                FOLLOW.waiting=False;S['playing']=True;S['last_tick']=time.monotonic()
            _redraw()
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}


class EXCAD_OT_practice(bpy.types.Operator):
    bl_idname='view3d.excad_native_practice'
    bl_label='exCADmple: Create Editable Practice Base'
    bl_description='Explicitly create your OWN mesh (normal Blender Undo action)'
    bl_options={'REGISTER','UNDO'}
    @classmethod
    def poll(cls,context):return context.mode=='OBJECT' and context.scene is not None
    def execute(self,context):
        try:
            spec=S['lesson'] or S['spec_meta'] or engine.read_spec(_spec_path())
            base=spec.get('base',{'kind':'phone_stand'})
            if base['kind'] in ('cube','plane'):
                if base['kind']=='cube':bpy.ops.mesh.primitive_cube_add(size=2)
                else:bpy.ops.mesh.primitive_plane_add(size=2)
                obj=context.active_object
            else:
                verts,faces=(base['vertices'],base['faces']) if base['kind']=='mesh' else practice_mesh()
                mesh=bpy.data.meshes.new('Tutorial learner mesh')
                mesh.from_pydata(verts,[],faces);mesh.update()
                obj=bpy.data.objects.new('My practice | Editable',mesh)
                context.collection.objects.link(obj)
                for selected in context.selected_objects:selected.select_set(False)
                obj.select_set(True)
                context.view_layer.objects.active=obj
            obj.name='My practice | Editable'
            self.report({'INFO'},'Your practice geometry is ready. Tab to Edit Mode.')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}



class EXCAD_OT_frame(bpy.types.Operator):
    bl_idname='view3d.excad_native_frame'
    bl_label='exCADmple: Frame Learner and Expert'
    bl_description='Frame both parts only if you explicitly choose this action'
    bl_options={'INTERNAL'}
    def execute(self,context):
        if context.area is None or context.area.type!='VIEW_3D':return {'CANCELLED'}
        view=context.area.spaces.active.region_3d
        view.view_location=(REF_OFFSET[0]/2,0,1.25)
        view.view_distance=14.8
        context.area.tag_redraw()
        return {'FINISHED'}


class EXCAD_OT_import(bpy.types.Operator):
    bl_idname='view3d.excad_native_import'
    bl_label='Import Native Blender Tutorial'
    bl_description='Import a safe authored JSON sequence of existing Blender operators'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
    def invoke(self,context,event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            engine.read_spec(self.filepath)
            if S['worker'] is not None:
                raise RuntimeError('Finish or cancel current native lesson compilation first')
            FOLLOW.reset()
            S['playing']=False;S['lesson']=None;S['elapsed']=0
            S['overview_active']=False;S['overview_hold']=None;S['tool_stamp']=None
            S['hud_index']=0;S['hud_stage']='TOOL'
            if S['hud']:S['hud'].scroll=0;S['hud'].last_active=None
            S['spec_meta']=engine.read_spec(self.filepath)
            S['included']=None;S['pending_jump']=None
            S['spec']=Path(self.filepath).resolve()
            S['autoplay']=False
            S['status']='Authored native operation lesson selected — Play to compile'
            S['error']=None;S['explore']=False
            _redraw()
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'},str(e));return {'CANCELLED'}


_PASSIVE_EVENTS={'MOUSEMOVE','INBETWEEN_MOUSEMOVE','TIMER','TIMER0','TIMER1','TIMER2',
                 'TIMER_JOBS','TIMER_AUTOSAVE','TIMER_REPORT','TIMERREGION','NONE',
                 'WINDOW_DEACTIVATE','ACTIONZONE_AREA','ACTIONZONE_REGION'}


def _note_learner_event(event):
    """The learner is navigating or modeling: the teacher must not move the view."""
    if event.type not in _PASSIVE_EVENTS and event.value!='NOTHING':
        TEACHER.note_learner_input()


class EXCAD_OT_open_floating(bpy.types.Operator):
    bl_idname='view3d.excad_native_floating_player'
    bl_label='exCADmple: Open Floating Player'
    bl_description='Open the draggable tutorial player directly inside the 3D Viewport'
    bl_options={'INTERNAL'}

    @classmethod
    def poll(cls,context):
        return context.area is not None and context.area.type=='VIEW_3D'

    def execute(self,context):
        try:
            if S.get('puree_open'):
                self.report({'WARNING'},'Close the Puree Player before opening the fallback HUD')
                return {'CANCELLED'}
            if _hud_target(context):
                S['hud'].collapsed=False
                S['visible']=True
                _redraw()
                return {'FINISHED'}
            _start_in_context(context)
            if not S.get('studio_mode'):
                if S['spec_meta'] is None:S['spec_meta']=engine.read_spec(_spec_path())
                _init_follow_selection()
            if S['hud'] is None:
                S['hud']=viewport_hud.PlayerHUD()
                region=next((r for r in context.area.regions if r.type=='WINDOW'),None)
                sidebar=next((r for r in context.area.regions if r.type=='UI'),None)
                if region and sidebar and sidebar.width>1:
                    overlap=max(0,min(region.x+region.width,sidebar.x+sidebar.width)-
                                max(region.x,sidebar.x))
                    S['hud'].x=max(8,region.width-S['hud'].w-overlap-18)
            self.hud=S['hud']
            self.hud.reset_input()
            self.hud.collapsed=False
            S['hud_token']+=1
            self.token=S['hud_token']
            S['hud_open']=True
            context.window_manager.modal_handler_add(self)
            if not S.get('studio_mode') and S['lesson'] is None and S['worker'] is None:
                S['autoplay']=False
                try:_begin_compile()
                except Exception as exc:S['error']=str(exc)
            _redraw()
            return {'RUNNING_MODAL'}
        except Exception as error:
            S['hud_open']=False
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}

    def modal(self,context,event):
        if self.token!=S['hud_token']:
            return {'CANCELLED','PASS_THROUGH'}
        if not S['hud_open']:
            # Eat only the release corresponding to the close button.
            if self.hud.capture and event.type=='LEFTMOUSE' and event.value=='RELEASE':
                self.hud.reset_input()
                return {'FINISHED'}
            if self.hud.capture and event.type=='MOUSEMOVE':
                return {'RUNNING_MODAL'}
            self.hud.reset_input()
            return {'FINISHED','PASS_THROUGH'}
        win=context.window
        if not win or win.as_pointer()!=S['window_id']:
            return {'PASS_THROUGH'}
        area=next((a for a in win.screen.areas if a.as_pointer()==S['area_id']
                   and a.type=='VIEW_3D'),None)
        if area is None:
            S['hud_open']=False;S['playing']=False;S['autoplay']=False;S['visible']=False
            self.hud.reset_input()
            return {'CANCELLED','PASS_THROUGH'}
        region=next((r for r in area.regions if r.type=='WINDOW'),None)
        if region is None:return {'PASS_THROUGH'}
        x,y=event.mouse_x-region.x,event.mouse_y-region.y
        if event.type=='LEFTMOUSE' and event.value=='RELEASE' and S.pop('callout_capture',False):
            return {'RUNNING_MODAL'}
        # Never capture shortcuts, native modeling, or another editor.
        # When dragging a HUD control, retain ownership until mouse release.
        if not self.hud.capture:
            if not (0<=x<region.width and 0<=y<region.height):
                if self.hud.hover is not None:
                    self.hud.hover=None;area.tag_redraw()
                return {'PASS_THROUGH'}
            # Overlapping N-sidebar/toolbar should keep their native input.
            if any(r.type in ('UI','TOOLS','HEADER','TOOL_HEADER') and r.width>1 and r.height>1
                   and r.x<=event.mouse_x<r.x+r.width and r.y<=event.mouse_y<r.y+r.height
                   for r in area.regions):
                _note_learner_event(event)
                return {'PASS_THROUGH'}
        # The contextual Next is owned by its local callout, not the player HUD.
        if event.type=='LEFTMOUSE':
            button=S.get('callout_button')
            more=S.get('callout_more')
            if event.value=='PRESS' and more and viewport_hud.contains(more,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'TIP',None)
                return {'RUNNING_MODAL'}
            if event.value=='PRESS' and (TOUR.waiting or S.get('tip_hold')) and button and viewport_hud.contains(button,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'GUIDE_NEXT',None)
                return {'RUNNING_MODAL'}
        previous_hover=self.hud.hover
        self.hud.dpi=_dpi()
        try:
            consumed=self.hud.handle(event,x,y,region.width,region.height,_hud_state(),
                                      lambda action,value:_hud_action(context,area,region,action,value))
        except Exception as exc:
            S['error']='HUD input: '+str(exc)
            self.hud.reset_input()
            area.tag_redraw()
            return {'PASS_THROUGH'}
        # Modeling events are the learner's own input. The reference has no
        # object, mode, selection or tool state to reset, so playback can continue.
        if consumed or previous_hover!=self.hud.hover:area.tag_redraw()
        if not consumed:_note_learner_event(event)
        return {'RUNNING_MODAL'} if consumed else {'PASS_THROUGH'}

    def cancel(self,context):
        if getattr(self,'token',None)==S['hud_token']:
            S['hud_open']=False;S['playing']=False;S['autoplay']=False;S['visible']=False
            if S['hud']:S['hud'].reset_input()
            _redraw()


class EXCAD_PT_player(bpy.types.Panel):
    bl_label='exCADmple · Playback'
    bl_idname='EXCAD_PT_native_player'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCADmple'
    def draw(self,context):
        l=self.layout
        l.operator(EXCAD_OT_open_floating.bl_idname,
                   text='Open Floating Player',icon='WINDOW')
        l.label(text='Drag, resize and collapse in the viewport')
        if S['worker'] is not None:
            l.label(text='Compiling native Blender lesson...',icon='TIME')
        elif S['error']:
            l.label(text='Player error; inspect viewport HUD',icon='ERROR')


CLASSES=(EXCAD_OT_transport,EXCAD_OT_apply_step,EXCAD_OT_practice,EXCAD_OT_frame,EXCAD_OT_import,
         EXCAD_OT_open_floating,EXCAD_PT_player)


@persistent
def _file_loaded(_dummy):
    global PREVIEW,OVERLAY
    TEACHER.stop_voice();TEACHER.__init__()
    TOUR.clear()
    S['studio_mode']=False
    PREVIEW=None;OVERLAY=False;FOLLOW.reset()
    S['hud_open']=False;S['hud_token']+=1;S['hud']=None
    S['hud_index']=0;S['hud_stage']='TOOL';S['autoplay']=False
    worker=S.get('worker')
    if worker and worker.poll() is None:worker.terminate()
    S['worker']=None
    if S['log_handle']:S['log_handle'].close();S['log_handle']=None
    S['playing']=False;S['visible']=False;S['area_id']=None;S['window_id']=None
    S['elapsed']=0.0
    S['lesson']=None;S['spec']=None;S['spec_meta']=None
    S['included']=None;S['pending_jump']=None


_registered_classes=[]

def register(include_panel=True):
    for cls in CLASSES:
        if not include_panel and cls is EXCAD_PT_player:continue
        bpy.utils.register_class(cls)
        _registered_classes.append(cls)
    bpy.types.WindowManager.excadmple_scrub=FloatProperty(
        name='Timeline',min=0,max=1,default=0,update=_on_scrub)
    bpy.types.WindowManager.excadmple_speed=FloatProperty(
        name='Speed',min=.25,max=3,default=1)
    if not bpy.app.background:
        S['draw3d']=bpy.types.SpaceView3D.draw_handler_add(_draw_3d,(),'WINDOW','POST_VIEW')
        S['draw2d']=bpy.types.SpaceView3D.draw_handler_add(_draw_viewport_pixels,(),'WINDOW','POST_PIXEL')
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick,first_interval=.05,persistent=True)
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_file_loaded)


def unregister():
    TEACHER.leave()
    S['playing']=False;S['visible']=False
    S['hud_open']=False;S['hud_token']+=1
    if S['hud']:S['hud'].reset_input()
    S['hud']=None
    worker=S.get('worker')
    if worker and worker.poll() is None:
        worker.terminate()
    S['worker']=None
    if S['log_handle']:
        S['log_handle'].close();S['log_handle']=None
    for name in ('draw3d','draw2d'):
        if S[name] is not None:
            bpy.types.SpaceView3D.draw_handler_remove(S[name],'WINDOW');S[name]=None
    if bpy.app.timers.is_registered(_tick):bpy.app.timers.unregister(_tick)
    if _file_loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(_file_loaded)
    for prop in ('excadmple_scrub','excadmple_speed'):
        if hasattr(bpy.types.WindowManager,prop):delattr(bpy.types.WindowManager,prop)
    for cls in reversed(_registered_classes):bpy.utils.unregister_class(cls)
    _registered_classes.clear()
