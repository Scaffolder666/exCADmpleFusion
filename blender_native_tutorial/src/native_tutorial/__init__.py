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
            beat=attention.presented_beat(pos['step'],pos['stage'],scripted)
            cue=(pos['index'],pos['stage'])
            if S.get('attention_key')!=cue:
                S['attention_key']=cue;S['attention_visible_since']=None;S['attention_quiet_since']=None
                S['callout_button']=None
            S['teaching_beat']=beat
            S['intro_pending']=False
            # First make the relevant object visible. Narration begins only
            # after the view arrives, while the same referent remains highlighted.
            focus=beat['target'] if beat else 'none'
            TEACHER.update(pos,S['window_id'],S['area_id'],focus_override=focus)
            S['teacher_seek']=False
            if S['playing']:
                _request_teacher_focus(pos,decision,beat)
                # The demonstration gesture starts once the view has arrived.
                if TEACHER.focus_pending():TEACHER.gesture_since=time.monotonic()
                if (beat and S.get('attention_visible_since') is None) or TEACHER.focus_pending() or (pos['stage'] in ('TOOL','SELECT') and TEACHER.gesture_progress()<1.):
                    S['last_tick']=time.monotonic()
                    _redraw();return .035
                TEACHER.narrate(pos,float(bpy.context.window_manager.excadmple_speed),
                                S['lesson'],text_override=beat.get('speech','') if beat else '')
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


def _hud_target(context):
    try:
        return bool(S['hud_open'] and context.area and context.window and
                    context.area.type=='VIEW_3D' and
                    context.area.as_pointer()==S['area_id'] and
                    context.window.as_pointer()==S['window_id'])
    except (ReferenceError,AttributeError):return False


def _measure(value,size):
    blf.size(0,size)
    return blf.dimensions(0,str(value))[0]


def _draw_hud():
    ctx=bpy.context
    if not _hud_target(ctx) or not ctx.region or ctx.region.type!='WINDOW':return
    hud=S['hud']
    if hud is None:return
    gpu.state.blend_set('ALPHA')
    try:
        hud.draw(ctx.region.width,ctx.region.height,_hud_state(),_rect,_font,_measure)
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
        col=(.10,.46,.82,1);dark=(.04,.04,.05,1)
        if stage=='OPERATE' and (pos-start).length>2:
            _segments([tuple(start),tuple(pos)],col)
        if click:
            rr=20+4*math.sin(time.monotonic()*7)
            for k in (0.,1.5,3.):
                _segments([(x+(rr+k)*math.cos(i*math.tau/32),y+(rr+k)*math.sin(i*math.tau/32)) for i in range(33)],col)
        _cursor(x,y,2.0,dark,(1,1,1,1))
        kw=_keycap_width(key) if key else 0
        lw=min(region.width-20,_measure(label,18)+22+(kw+8 if key else 0))
        lx=max(8,min(region.width-lw-8,x+38));ly=max(8,min(region.height-34,y-62))
        _rect(lx-2,ly-2,lw+4,36,dark)
        _rect(lx,ly,lw,32,(1,1,1,1))
        if key:_keycap(lx+6,ly+3,key,click)
        _font(lx+11+(kw+8 if key else 0),ly+9,label,18,dark)
    finally:gpu.state.blend_set('NONE')


def _keycap_width(label):
    return max(30,_measure(label,16)+18)


def _keycap(x,y,label,pressed=False):
    """A keyboard key, as in Blender screencast key overlays."""
    w=_keycap_width(label);h=26;dy=-2 if pressed else 0
    dark=(.04,.04,.05,1)
    if not pressed:_rect(x,y-3,w,h,dark)
    _rect(x-1.5,y+dy-1.5,w+3,h+3,dark)
    _rect(x,y+dy,w,h,(.10,.46,.82,1) if pressed else (1,1,1,1))
    _font(x+(w-_measure(label,16))/2,y+dy+7,label,16,(1,1,1,1) if pressed else dark)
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


def _redo_rows(p):
    if S.get('overview_active') or p['stage'] not in ('PARAMETER','WHY'):return []
    return blender_look.redo_rows(p['step'])


def _redo_rect(ctx,p):
    rows=_redo_rows(p)
    if not rows:return None
    left,bottom,_,_=_usable_window(ctx)
    return (left,bottom,280,40+len(rows)*28)


def _draw_teacher_blender_ui():
    """Blender-looking teacher headers: mode, select mode, modal header text
    and 'Adjust Last Operation'. Drawn only; the learner's own Blender UI,
    mode and tool are untouched."""
    if not S['lesson'] or not getattr(TEACHER,'frame',None) or TEACHER.scene is None:return
    ctx=bpy.context;region=ctx.region;theme=blender_look.THEME
    p=None if S.get('overview_active') else engine.position(S['lesson'],S['elapsed'])
    mode,sel_mode=_shown_modes(p)
    dark=(.04,.04,.05,1)
    gpu.state.blend_set('ALPHA')
    try:
        # 1. Teacher mode header above the reference model.
        if not hasattr(TEACHER,'lesson_bounds'):return
        lo,hi=TEACHER.lesson_bounds
        top=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,hi[2]]
        q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point(top)))
        if q is not None:
            label='Edit Mode' if mode=='EDIT' else 'Object Mode'
            tw=_measure('Teacher',15)+16;mw=_measure(label,15)+34
            total=tw+mw+(3*30+6 if mode=='EDIT' else 0)
            x=max(8,min(region.width-total-8,q.x-total/2));y=max(8,min(region.height-40,q.y+36))
            _rect(x-2,y-2,tw+4,30,dark);_rect(x,y,tw,26,(1,1,1,1))
            _font(x+8,y+7,'Teacher',15,dark)
            bx=x+tw+4
            _rect(bx,y,mw,26,theme['header'])
            _rect(bx+8,y+8,10,10,theme['select'] if mode=='EDIT' else theme['label'])
            _font(bx+24,y+7,label+'  ▾',15,theme['header_text'])
            if mode=='EDIT':
                sx=bx+mw+6
                for i,m in enumerate(blender_look.SELECT_MODES):
                    cx=sx+i*30
                    _rect(cx,y,29,26,theme['button_active'] if m==sel_mode else theme['button'])
                    ink=(1,1,1,1)
                    if m=='VERT':_rect(cx+11,y+9,7,7,ink)
                    elif m=='EDGE':_segments([(cx+8,y+7),(cx+21,y+19)],ink);_segments([(cx+8,y+8),(cx+21,y+20)],ink)
                    else:_rect(cx+8,y+7,13,12,ink)
        if p is None:return
        # 2. Modal header text while the operator runs (Blender shows it in the header).
        if p['stage']=='OPERATE' and mode=='EDIT':
            t=max(0.,min(1.,(p['fraction']-.32)/(.79-.32)))
            text=blender_look.OPERATOR_TITLES.get(p['step']['operator'],'')+'    '+blender_look.header_text(p['step'],t)
            left,_,right,top_y=_usable_window(ctx)
            w=min(right-left,_measure(text,16)+_measure('Teacher',14)+44)
            y=top_y-74
            _rect(left,y,w,30,theme['header'])
            _rect(left+6,y+5,_measure('Teacher',14)+12,20,(1,1,1,1))
            _font(left+12,y+9,'Teacher',14,dark)
            _font(left+_measure('Teacher',14)+30,y+8,text,16,theme['header_text'])
        # 3. Adjust Last Operation panel after confirming.
        rect=_redo_rect(ctx,p)
        if rect and mode=='EDIT':
            x,y,w,h=rect;rows=_redo_rows(p)
            _rect(x,y,w,h,theme['panel'])
            _rect(x,y+h-30,w,30,theme['header'])
            _font(x+10,y+h-21,'▾  '+blender_look.OPERATOR_TITLES.get(p['step']['operator'],'Operation'),15,theme['header_text'])
            tag=_measure('Teacher',13)+12
            _rect(x+w-tag-6,y+h-25,tag,20,(1,1,1,1));_font(x+w-tag,y+h-20,'Teacher',13,dark)
            for i,(name,value) in enumerate(rows):
                ry=y+h-30-(i+1)*28+4
                _font(x+w*.42-_measure(name,14)-8,ry+6,name,14,theme['label'])
                _rect(x+w*.42,ry,w*.55,22,theme['field'])
                _font(x+w*.42+(w*.55-_measure(value,14))/2,ry+6,value,14,theme['header_text'])
    finally:
        gpu.state.blend_set('NONE')


def _draw_viewport_pixels():
    if _hud_target(bpy.context):S['callout_button']=None;S['attention_overlay']=None
    _draw_2d()
    if _hud_target(bpy.context) and not S.get('studio_mode') and S.get('studio_player'):
        _draw_teacher_blender_ui()
        _draw_teacher_gesture()
    _draw_hud()
    if _hud_target(bpy.context) and bpy.context.region.type=='WINDOW':
        overlay=S.get('attention_overlay')
        if overlay:overlay()


def _hud_action(context,area,region,action,value):
    """UI dispatch runs only inside Blender's main-thread modal operator."""
    try:
        if action=='GUIDE_NEXT' and TOUR.waiting:
            S['callout_button']=None
            key=TOUR.acknowledge()
            if key and S.get('guide_save'):
                try:S['guide_save'](key)
                except Exception as exc:S['status']='Guidance progress could not be saved: '+str(exc)
            S['playing']=True;S['last_tick']=time.monotonic()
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
        theme=blender_look.THEME
        gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL');gpu.state.depth_mask_set(True)
        try:
            _draw_shaded(mesh,theme['solid'])
            gpu.state.depth_mask_set(False)
            if selecting:_batch('TRIS',mesh['selected'],theme['face_select'])
            if edit:
                _batch('LINES',mesh['edges'],theme['wire'])
                verts=frame['vertices']
                if selecting:
                    _batch('LINES',[v for a,b in frame.get('selected_edges',[]) if a<len(verts) and b<len(verts) for v in (verts[a],verts[b])],theme['select'])
                if sel_mode=='VERT':
                    gpu.state.point_size_set(5)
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
        _MESH_CACHE.update(key=key,tris=tris,normals=normals,selected=selected,edges=edges)
    return _MESH_CACHE


def _draw_shaded(mesh,base):
    """Solid-mode style shading: grey, lit from the viewer like Blender's studio light."""
    import numpy as np
    if not len(mesh['tris']):return
    rv3d=bpy.context.space_data.region_3d
    eye=rv3d.view_rotation@Vector((0,0,1))
    light=np.array((eye+Vector((0,0,.6))).normalized(),dtype=np.float32)
    shade=.34+.66*np.abs(mesh['normals']@light)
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
    blf.size(0,size)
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
        for item in cls.tools_from_context(ctx,mode='EDIT_MESH'):
            if item is None:entries.append(None)
            elif type(item) is tuple:entries.append(tuple(getattr(i,'idname','') for i in item if i is not None))
            else:entries.append((getattr(item,'idname',''),))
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
    """The teacher points, speaks and waits at the same visible referent."""
    ctx=bpy.context
    beat=S.get('teaching_beat')
    if S.get('attention_key')!=(p['index'],stage):return
    if not beat or TEACHER.scene is None:return
    if not (S['playing'] or TOUR.waiting or TEACHER.voice_active()):return
    target=beat.get('target','none')
    if target=='none':
        if S.get('attention_visible_since') is None:S['attention_visible_since']=time.monotonic()
        return
    region=ctx.region;W,H=region.width,region.height
    accent=(.10,.46,.82,1);ink=(.04,.04,.05,1)
    shade=(.015,.02,.035,.46 if TOUR.waiting else .27)
    pulse=.5+.5*math.sin(time.monotonic()*4)
    def spotlight(x,y,bw,bh):
        x=max(0,min(W,x));y=max(0,min(H,y))
        r=max(x,min(W,x+bw));t=max(y,min(H,y+bh))
        for xx,yy,ww,hh in [(0,0,W,y),(0,t,W,H-t),(0,y,x,t-y),(r,y,W-r,t-y)]:
            if ww>0 and hh>0:_rect(xx,yy,ww,hh,shade)
        border=3+2*pulse
        for xx,yy,ww,hh in [(x,y,r-x,border),(x,t-border,r-x,border),(x,y,border,t-y),(r-border,y,border,t-y)]:
            if ww>0 and hh>0:_rect(xx,yy,ww,hh,accent)
    def pointer(ax,ay,bx,by):
        d=Vector((bx-ax,by-ay))
        if d.length<3:return
        d.normalize();n=Vector((-d.y,d.x))
        pts=[(ax+d.x*4+n.x*3,ay+d.y*4+n.y*3),(ax+d.x*4-n.x*3,ay+d.y*4-n.y*3),
             (bx+n.x*3,by+n.y*3),(bx-n.x*3,by-n.y*3)]
        base=Vector((ax,ay))+d*19
        verts=[pts[0],pts[1],pts[2],pts[1],pts[3],pts[2],(ax,ay),
               tuple(base+n*9),tuple(base-n*9)]
        shader=_shader()
        batch=batch_for_shader(shader,'TRIS',{'pos':verts})
        shader.bind();shader.uniform_float('color',accent);batch.draw(shader)
    gpu.state.blend_set('ALPHA')
    try:
        frame=getattr(TEACHER,'frame',None) or step['frames'][0]
        verts=frame['vertices']
        ids=set()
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
        tool_target=target=='tool'
        compact=bool(beat.get('compact'))
        chip=None;native=False;offscreen=False
        # Respect native overlay regions when laying out clickable content.
        left,bottom,right,top=12,12,W-12,H-12
        for nr in ctx.area.regions:
            if nr.width<=1 or nr.height<=1:continue
            if nr.type=='TOOLS':left=max(left,nr.x+nr.width-region.x+10)
            elif nr.type=='UI':right=min(right,nr.x-region.x-10)
            elif nr.type in ('HEADER','TOOL_HEADER'):
                ny=nr.y-region.y
                if ny>H/2:top=min(top,ny-8)
                elif ny+nr.height>0:bottom=max(bottom,ny+nr.height+8)
        if right-left<120:left,right=12,W-12
        if top-bottom<100:bottom,top=12,H-12
        if tool_target:
            target_point,native,extent,slot=_teacher_tool_anchor(ctx,step)
            # Anchor the exact teacher tool tile, not an invented native hitbox.
            tx=max(left,min(right-150,target_point.x+8));ty=max(bottom+30,min(top-30,target_point.y))
            chipw=min(250,max(115,right-tx));ch0=62
            chip=(tx,ty-ch0/2,chipw,ch0)
            if slot:
                # Pulsing frame around the (estimated) tool button. The native
                # button is drawn over its interior by the toolbar region.
                sx,sy,sw,sh=slot;b=3+2*pulse
                for xx,yy,ww,hh in [(sx-b,sy-b,sw+2*b,b),(sx-b,sy+sh,sw+2*b,b),(sx-b,sy,b,sh),(sx+sw,sy,b,sh)]:
                    _rect(xx,yy,ww,hh,accent)
            elif native:
                lo,hi=extent
                _rect(target_point.x-3,lo,4,hi-lo,accent)
                _rect(target_point.x-3,lo,15,4,accent)
                _rect(target_point.x-3,hi-4,15,4,accent)
            ax,ay=tx+chipw,ty
        else:
            if projected:
                lx=min(q.x for q in projected)-20;ly=min(q.y for q in projected)-20
                rx=max(q.x for q in projected)+20;ry=max(q.y for q in projected)+20
                ax=(lx+rx)/2;ay=(ly+ry)/2
            elif anchor:
                ax,ay=anchor.x,anchor.y;lx,ly,rx,ry=ax-42,ay-42,ax+42,ay+42
            else:
                ax,ay=left+20,top-20;lx=ly=rx=ry=0;offscreen=True
            offscreen=offscreen or not (left<=ax<=right and bottom<=ay<=top)
            if not offscreen and target in ('geometry','result'):spotlight(lx,ly,rx-lx,ry-ly)
            ax=max(left,min(right,ax));ay=max(bottom,min(top,ay))
        cw=min(320 if compact else 475,max(100,right-left));title=beat.get('title') or step.get('title','')
        caption=beat.get('caption','') or beat.get('speech','')
        if tool_target:
            shortcut=step.get('shortcut','')
            where='Edit Mode toolbar' if native else 'Edit Mode · toolbar or F3 search'
            caption=where+(' · '+shortcut if shortcut else '')+('. '+caption if caption else '.')
            hint=blender_look.learner_mode_hint(ctx.mode)
            if hint:caption+=' '+hint
        elif offscreen:
            caption='Target is outside the visible area. Orbit or pan to inspect it. '+caption
        lines=_wrap(caption,max(12,int((cw-26)/(8.5 if compact else 9.5))),4 if compact else 8)
        button=bool(TOUR.waiting)
        ch=(48+len(lines)*21 if compact else 64+len(lines)*25)+(53 if button else 0)
        panel=None
        if _hud_target(ctx) and S['hud']:panel,_,_=S['hud'].layout(W,H,_hud_state())
        obstacles=[r for r in (panel,chip,_redo_rect(ctx,p)) if r]
        cx,cy,cw,ch=attention.best_bubble((ax,ay),(cw,ch),(left,bottom,right,top),obstacles)
        bx=max(cx,min(cx+cw,ax));by=max(cy,min(cy+ch,ay))
        # Callout is drawn after the HUD so the local Next cannot be hidden
        # under it in small viewports. The spotlight stays behind the HUD.
        def overlay():
            gpu.state.blend_set('ALPHA')
            try:
                if chip:
                    tx,ty,tw,th=chip
                    _rect(tx-2.5,ty-2.5,tw+5,th+5,ink)
                    _rect(tx,ty,tw,th,(1,1,1,1))
                    _rect(tx,ty,5,th,accent)
                    _font(tx+11,ty+th-21,'Teacher tool',15,accent)
                    _font(tx+11,ty+12,step.get('tool','Native operation')[:25],19,ink)
                if not offscreen and not compact:pointer(ax,ay,bx,by)
                _rect(cx+4,cy-4,cw,ch,(0,0,0,.22))
                _rect(cx-2.5,cy-2.5,cw+5,ch+5,ink)
                _rect(cx,cy,cw,ch,(1,1,1,1))
                _rect(cx,cy+ch-5,cw,5,accent)
                _font(cx+13,cy+ch-(25 if compact else 32),title[:42],18 if compact else 22,ink)
                line_h=21 if compact else 25
                max_lines=max(0,int((ch-(100 if button else 48))/line_h))
                for i,line in enumerate(lines[:max_lines]):
                    _font(cx+13,cy+ch-(44 if compact else 58)-i*line_h,line,16 if compact else 19,ink)
                if button:
                    rect=(cx+cw-126,cy+10,114,38)
                    _rect(*rect,accent)
                    _font(rect[0]+25,rect[1]+11,'Next  ›',20,(1,1,1,1))
                    S['callout_button']=rect
                if S.get('attention_visible_since') is None:S['attention_visible_since']=time.monotonic()
            finally:
                gpu.state.blend_set('NONE')
        S['attention_overlay']=overlay
    finally:
        gpu.state.blend_set('NONE')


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
            if event.value=='PRESS' and TOUR.waiting and button and viewport_hud.contains(button,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'GUIDE_NEXT',None)
                return {'RUNNING_MODAL'}
        previous_hover=self.hud.hover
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
