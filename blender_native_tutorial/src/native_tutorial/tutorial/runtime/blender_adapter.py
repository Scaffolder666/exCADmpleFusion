"""EXCAMPLE Player — fabrication-aware design tutorial inside Blender.

The teacher's geometry comes from ACTUAL built-in Blender bpy.ops executed in
an isolated background Blender process (native_compiler). This module plays
it back in the learner's own 3D viewport with POST_VIEW / POST_PIXEL drawing,
a floating HUD, spoken teaching beats and local first-visit stops. It never
edits the learner's geometry, selection, objects, mode, active tool or Undo
(the follow-along switches were replaced by turn callouts with check marks,
user decision 2026-12-06; see _turn_checklist).

Layout of this module: compile & load · playback clock (_tick) · camera and
gesture helpers · HUD actions · 3D teacher drawing · 2D
drawing primitives · teacher UI / gesture / teaching card · operators.
"""
bl_info={
    'name':'EXCAMPLE: Native Blender Interactive Tutorial',
    'author':'EXCAMPLE research prototype',
    'version':(1,2,0),
    'blender':(4,2,0),
    'location':'3D View > Sidebar > EXCAMPLE > Open Floating Player',
    'description':'Native Blender operation walkthrough in the SAME viewport while you keep modeling',
    'category':'3D View',
}
import itertools
import bpy
import blf
import gpu
import math
import re
import time
from pathlib import Path
from bpy.app.handlers import persistent
from bpy.props import FloatProperty
from gpu_extras.batch import batch_for_shader
from bpy_extras.view3d_utils import location_3d_to_region_2d,region_2d_to_origin_3d,region_2d_to_vector_3d
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from .. import engine
from ... import turn_check, op_actions, tutorial
from types import SimpleNamespace
from . import viewport_hud, teacher, guidance, teaching, attention, camera, blender_look, adapt, compilation, scene_units, turning, clips, properties_guide, new_shape, outline, following, hiding, cutting, comparing, relating, outcome, performing, learner_lock, snapping, outline_drawing
from ..visuals import blender_draw, step_picture
TOUR=guidance.Tour()
TEACHER=teacher.Teacher()

S={
    'lesson':None,'playing':False,'visible':False,
    'elapsed':0.0,'last_tick':0.0,'area_id':None,'window_id':None,
    'draw3d':None,'draw2d':None,'worker':None,'log_handle':None,
    'log_path':None,'compiled_path':None,'spec':None,'autoplay':False,
    'status':'','error':None,
    'loaded_tutorial':None,
    'hud':None,'hud_token':0,'hud_open':False,
    'follow_level':'FEATURE','turn':None,'turn_passed':None,
    'practice':None,
}


def _spec_path():
    return S['spec'] or tutorial.resolve('phone_stand')[1]


def _cache_path(spec):
    return compilation.cache_path(spec,bpy)


def _begin_compile():
    return compilation.begin(S,_spec_path(),bpy,engine,tutorial,_play)


def _poll_compile():
    return compilation.poll(S,engine,_play)


def _play():
    if not S['lesson']:
        S['autoplay']=True
        _begin_compile()
        return
    if S['elapsed']>=engine.total_seconds(S['lesson']):
        TOUR.repeat()
        S['elapsed']=0.0;TEACHER.step=None;S['rested']=S['rest_told']=None
        S['overview_active']=True;S['overview_hold']=None
        S['orientation_index']=0;S['orientation_started']=None;S['orientation_hold']=None
    S['autoplay']=False
    S['playing']=True
    S['visible']=True
    S['last_tick']=time.monotonic()
    _redraw()


def _time_set(t):
    if not S['lesson']:return
    TOUR.clear()
    S['overview_active']=False;S['overview_hold']=None
    S['teaching_beat']=None;S['callout_button']=None
    S['attention_key']=None;S['attention_visible_since']=None;S['attention_quiet_since']=None
    TEACHER.stop_voice();TEACHER.said=set()      # after a seek or Replay the teacher may say it again
    TEACHER.step=None;TEACHER.focus_key=None;TEACHER.gesture_key=None
    TEACHER.focus_to=None;TEACHER.teacher_mode='OBJECT'
    S['tip_hold']=None;S['clip']=None;S['clips_done']=None;S['callout_done']=None;S['jumped_to']=None;S['work_seen']=None
    S['rested']=S['rest_told']=None
    S['turn']=None;S['turn_passed']=None;S['replay_detail']=False;S['held_points']=set();TEACHER.gesture_frozen=None;S['step_sigs']={};S['mods_before']={};S['parts_before']={};S['op_ref']={};S['replay_ref']={};S['intro_done']=None;S['intro_speaking']=False
    pr=S.get('practice')
    if pr and pr.get('done') is not None and S['lesson'] and float(t)<engine.turn_end(S['lesson'],pr['done'])-1e-6:pr['done']=None
    S['intro_done']=None;S['chapter_intro']=None;S['intro_since']=None;S['intro_quiet']=None
    S['orientation_index']=0;S['orientation_started']=None;S['orientation_hold']=None
    S['orientation_focus']=None;S['orientation_triangles']=[];S['orientation_edges']=[]
    S['teacher_seek']=True
    S['elapsed']=max(0.0,min(float(t),engine.total_seconds(S['lesson'])))
    S['playing']=False
    S['visible']=True
    S['last_tick']=time.monotonic()
    _redraw()


OVERVIEW_BEAT_PAUSE=.45  # a short visual beat between spoken design-orientation cues


def _sync_units():
    """Scene lengths in mm while a lesson with a mm scale is open (user decision
    2026-12-17, scene_units). Display only: geometry and Undo are untouched."""
    scene=bpy.context.scene
    if scene is None:return
    u=scene.unit_settings
    current=(u.system,float(u.scale_length),u.length_unit)
    lesson=S.get('lesson') if S.get('hud_open') else None
    want=scene_units.target(((lesson or {}).get('source_scale') or {}).get('mm_per_unit'))
    saved=S.get('units_saved')
    if saved and saved[0]!=scene.session_uid:saved=None       # another scene: never restore into it
    write,keep=scene_units.plan(current,want,saved[1] if saved else None,S.pop('undone',False))
    if write:
        u.system=write[0];u.scale_length=write[1]
        if write[0]!='NONE':u.length_unit=write[2]
    S['units_saved']=(scene.session_uid,keep) if keep else None
    _sync_view(want,scene_units.reach(_model_span()) if lesson and not S['worker'] else None)


def _sync_view(units,reach):
    """The tutorial's own 3D view, set and put back together with the mm units: its grid scale (user decision 2026-12-26),
    so that a part added from Blender's menu has the right size at once, and for a large model how far it sees
    (scene_units.reach). Nothing else in the view is written."""
    wanted={'grid_scale':units and units[1],**dict(zip(('clip_start','clip_end'),reach or ()))}
    wanted={k:v for k,v in wanted.items() if v}
    views={space.as_pointer():space for screen in bpy.data.screens for area in screen.areas for space in area.spaces if space.type=='VIEW_3D'}
    found=TEACHER.target(S['window_id'],S['area_id']) if wanted and S['window_id'] else None
    here=found[1].spaces.active.as_pointer() if found else None
    if wanted and here is None:return
    saved=S.get('view_saved')
    if saved and saved[0]!=here:                    # closed, or the tutorial is in another view now
        if saved[0] in snapping.OPENED:return       # cut open for an outline: first that is put back
        if saved[0] in views:_write_view(views[saved[0]],{},saved[1])
        saved=None
    S['view_saved']=(here,_write_view(views[here],wanted,saved[1] if saved else {})) if here in views else None


def _write_view(view,wanted,saved):
    kept={}
    for name in {**wanted,**saved}:
        at=view.overlay if name=='grid_scale' else view
        now=float(getattr(at,name));want=wanted.get(name);own=(saved.get(name) or (now,))[0]
        if want and at is view:want=max(own,want)          # a learner who sees further than that keeps it
        write,keep=scene_units.plan_grid(now,want,saved.get(name))
        if write:setattr(at,name,write)
        if keep:kept[name]=keep
    return kept


def _sync_snap():
    """Points to snap to at 1, 2 and 3 of the yellow box, or at the corners of an outline, only while the learner is asked to draw it (snapping)."""
    found=TEACHER.target(S['window_id'],S['area_id']) if S['window_id'] else None;turn=S.get('turn') or {};step=None
    if any(snapping.drawing(w) for w in bpy.context.window_manager.windows):return
    if found and S['hud_open'] and S['lesson'] and not S.get('studio_mode') and turn.get('phase')=='you' and not turn.get('ok_at') and turn.get('first')!=START:
        step=S['lesson']['steps'][turn['first']]
        asked=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None)
        if step['operator']==outline_drawing.OPERATOR and asked in ('first','line'):
            view=found[1].spaces.active;eye=view.region_3d.view_rotation@Vector((0,0,1));points=[Vector(p)+TEACHER.offset for p in outline_drawing.corners(step)]
            snapping.open_view(view,() if TEACHER.focus_to is not None else points)
            clear=view.shading.type=='SOLID' and view.shading.color_type in ('MATERIAL','OBJECT')      # else the panes would be seen
            snapping.show(found[0].scene,points[:1] if asked=='first' else points,Vector(_front_of_outline(turn['first'],eye) or eye).to_track_quat('Z','Y').to_euler(),
                          (.04 if asked=='first' else 4)*view.region_3d.view_distance if clear else 0.);return
        if step.get('operator')!='object.primitive_draw' or asked!='draw':step=None
    if step is None:snapping.remove();return
    win,area,region=found;ctx=SimpleNamespace(region=region,space_data=area.spaces.active,scene=win.scene,view_layer=win.view_layer)
    _,x,y=_draw_corners(ctx,step);x,y=(math.copysign(1,v) for v in (x,y));a=step['args'];half=Vector(new_shape.sizes(a['params']))/2
    turned=Euler(a['rotation'],'XYZ');at=lambda *c:Vector(a['location'])+TEACHER.offset+turned.to_matrix()@Vector([v*h for v,h in zip(c,half)])
    snapping.show(win.scene,(at(x,y,-1),at(-x,-y,-1),at(-x,-y,1)),turned)


@persistent
def _saving(*_):snapping.remove()          # never in the learner's file; back at the next tick


@persistent
def _undone(*_):S['undone']=True


def _tick():
    was_compiling=S['worker'] is not None
    _poll_compile()
    if S.get('lock_shown') and not _locked():       # their turn began and the mouse has not moved
        _show_lock(next((w for w in bpy.context.window_manager.windows if w.as_pointer()==S['window_id']),None),False)
    try:_sync_units()
    except Exception:pass
    try:_sync_snap()
    except Exception as exc:S['status']='Snap: '+str(exc)
    if was_compiling and S['worker'] is None or S.pop('draw_again',False):_redraw()
    if S.get('studio_mode'):
        return .1
    if S['hud_open']:
        if comparing.held(S):TEACHER.note_learner_input()       # the view stays while they compare
        try:TEACHER.step_focus()
        except Exception:TEACHER.focus_to=None
    if S['hud_open'] and S['lesson'] and S.get('overview_active'):
        try:
            TEACHER.world=bool(S['lesson'].get('project'))
            p=TEACHER.overview(S['lesson'],S['window_id'],S['area_id'])
            if S['playing']:
                speed=float(bpy.context.window_manager.excadmple_speed)
                index=max(0,int(S.get('orientation_index',0)))
                overview=_orientation_presentation(S['lesson'],index)
                if S.get('orientation_started')!=index:
                    S['orientation_started']=index
                    S['orientation_hold']=None
                    _set_orientation_focus(overview,p.get('step',{}).get('frames',[None])[0],index)
                narration_pos=dict(p,index=('orientation',index),stage='ORIENTATION')
                TEACHER.narrate(narration_pos,speed,S['lesson'],text_override=overview['text'])
                if TEACHER.audio_error:S['status']=TEACHER.audio_error
                if not TEACHER.voice_pending() and not TEACHER.focus_pending():
                    if S.get('orientation_hold') is None:S['orientation_hold']=time.monotonic()
                    if time.monotonic()-S['orientation_hold']>=OVERVIEW_BEAT_PAUSE:
                        if index+1<overview.get('count',1):
                            S['orientation_index']=index+1
                            S['orientation_started']=None
                            S['orientation_hold']=None
                        else:
                            S['orientation_index']=0;S['orientation_started']=None;S['orientation_hold']=None
                            S['orientation_focus']=None;S['orientation_triangles']=[];S['orientation_edges']=[]
                            S['overview_active']=False;S['overview_hold']=None
                            TEACHER.stop_voice();TEACHER.step=None;TEACHER.focus_key=None
                            S['elapsed']=0.;S['last_tick']=time.monotonic()
                            done=S.get('steps_done') or ();on=next((i for i in range(len(S['lesson']['steps'])) if i not in done),0)
                            if on:_jump_to_step(on);there=_parts_there(on)
                            if on and there:_play()      # opened again: on from where the learner was
                            else:
                                S['elapsed']=0.;_start_turn(time.monotonic())
                                if on:S['turn'].update(ask=True,explain=following.welcome_back(outline.plain(S['lesson']['steps'][on].get('part')).lower()))
            elif not S['playing']:TEACHER.voice_pending()
            _redraw();return .035
        except Exception as exc:
            TEACHER.stop_voice();S['playing']=False;S['overview_active']=False
            S['error']='Overview: '+str(exc);_redraw();return .1
    if S['hud_open'] and S['lesson'] and (S['playing'] or S.get('teacher_seek')):
        try:
            pos=engine.position(S['lesson'],S['elapsed'])
            chapters=engine.design_decisions(S['lesson'])
            decision=chapters[engine.decision_index(S['lesson'],pos['index'])]
            scripted=teaching.beat_at(decision,pos)
            op=pos['step'].get('operator')
            first_use=next(i for i,st in enumerate(S['lesson']['steps']) if st.get('operator')==op)==pos['index']
            beat=_stage_beat(pos,scripted,first_use)
            cue=(pos['index'],pos['stage'])
            if S.get('attention_key')!=cue:
                S['attention_key']=cue;S['attention_visible_since']=None;S['attention_quiet_since']=None
                S['callout_button']=None
            S['teaching_beat']=beat
            sigs=S.setdefault('step_sigs',{})
            if pos['index'] not in sigs:
                sigs[pos['index']]=_signatures(pos['index'])   # the learner's model as the step begins
                kept=(S.get('replay_ref') or {}).pop(pos['index'],None)
                S.setdefault('parts_before',{})[pos['index']]={it[0].name for it in _scene_parts()}
                S.setdefault('mods_before',{})[pos['index']]=_modifier_count(pos['index'])
                S.setdefault('op_ref',{})[pos['index']]=dict(kept,kept=True) if kept else _learner_parts()    # for the operation's own actions (op_actions)
            # Decide once per cue whether this is a first-visit stop, so the
            # spoken words and the card text stay identical.
            will_wait=bool(beat and beat.get('confirm') and TOUR.would_wait(teaching.cue_key(decision,beat),decision['id']))
            # Next is offered as soon as a stopping card appears (with Tip if any).
            S['beat_wait_key']=teaching.cue_key(decision,beat) if will_wait else None
            S['beat_turn']=attention.turn_text(beat,will_wait) if beat and beat.get('speech','').strip() else ''
            # The view arrives first; narration starts while the referent is shown.
            TEACHER.world=bool(S['lesson'].get('project'))     # traced in place
            TEACHER.update(dict(_shown_position(pos),asked=(S.get('turn') or {}).get('phase')=='you'),S['window_id'],S['area_id'])
            S['teacher_seek']=False
            if S['playing'] and S.get('tip_hold')==cue and beat and not S.get('turn'):
                # The learner chose the optional tip: speak it, show it, wait for Next.
                TEACHER.narrate({'index':('tip',pos['index']),'stage':pos['stage']},
                                float(bpy.context.window_manager.excadmple_speed),S['lesson'],
                                text_override=attention.tip_text(beat))
                S['last_tick']=time.monotonic();_redraw();return .035
            # During the learner's turn the teacher's card is hidden, so playback
            # must not wait for it to appear; the turn check below runs instead.
            if S['playing'] and S.get('turn'):_request_tool_view(S['turn'])
            if S['playing'] and (S.get('turn') or {}).get('phase')=='show':_request_work_focus(pos)      # not in time before the turn began
            elif S['playing'] and (S.get('turn') or {}).get('phase')=='you':_keep_work_in_picture(S['turn'])
            if S['playing'] and not S.get('turn'):
                _request_teacher_focus(pos,decision,beat)
                # The demonstration gesture starts once the view has arrived.
                if TEACHER.focus_pending():TEACHER.gesture_since=time.monotonic()
                if _step_intro(pos,time.monotonic()):
                    _redraw();return .035
                if _play_clips(pos,time.monotonic()):
                    _redraw();return .035
                if _straight_on(pos,time.monotonic(),scripted):
                    _redraw();return .035
                if (not _free() and _practice_level() in adapt.FINE_LEVELS and pos['stage']!='WHY'
                        and _learner_ahead(pos['index'],time.monotonic())):
                    _redraw();return .035
                if _maybe_action_hold(pos,time.monotonic()):
                    _redraw();return .035
                if (beat and S.get('attention_visible_since') is None) or TEACHER.focus_pending() or (pos['stage'] in ('TOOL','SELECT') and TEACHER.gesture_progress()<1.):
                    S['last_tick']=time.monotonic()
                    _redraw();return .035
                if _announce_aids(pos):
                    S['last_tick']=time.monotonic()
                    _redraw();return .035
                TEACHER.narrate(pos,float(bpy.context.window_manager.excadmple_speed),
                                S['lesson'],text_override=attention.narration(beat,bool(S.get('beat_turn')),_concise()))
                if TEACHER.audio_error:S['status']=TEACHER.audio_error
                if TEACHER.voice_pending():
                    S['attention_quiet_since']=None;S['last_tick']=time.monotonic()
                    _redraw();return .035
                if S.get('attention_quiet_since') is None:S['attention_quiet_since']=time.monotonic()
                if _maybe_action_hold(pos,time.monotonic(),late=True):
                    _redraw();return .035
        except Exception as exc:
            import traceback;traceback.print_exc()      # the console keeps where it failed
            TEACHER.stop_voice()
            S['teacher_seek']=False
            S['playing']=False;S['error']='Live teacher: '+str(exc)
            _redraw();return .1
    if not S['playing']:
        if S.get('finish_sentence') and TEACHER.voice_pending():pass
        else:
            S['finish_sentence']=False;TEACHER.stop_voice()
    if S['playing'] and S['lesson']:
        now=time.monotonic()
        delta=max(0.0,min(.12,now-S['last_tick']))
        S['last_tick']=now
        try:speed=float(bpy.context.window_manager.excadmple_speed)
        except Exception:speed=1
        if S['hud_open'] and S.get('turn'):
            _turn_tick(now)       # the learner's turn: the teacher waits
            _redraw();return .035
        old=engine.position(S['lesson'],S['elapsed'])
        if S['hud_open']:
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
            S['elapsed']=_stop_at_op_point(old,engine.advance_with_voice(S['lesson'],S['elapsed'],delta*speed,waiting))
            _maybe_start_turn(old['index'],now)
            if not S.get('turn'):_maybe_callout(old['index'],now)
        else:S['elapsed']=min(engine.total_seconds(S['lesson']),S['elapsed']+delta*speed)
        if S['elapsed']>=engine.total_seconds(S['lesson']):
            S['playing']=False;_start_ending(now)
        _redraw()
    if _ending():_ending_tick(time.monotonic())
    return .035


def _start_ending(now):
    """After the last step the learner sees all they built, once round (user decision 2026-12-26)."""
    lesson=S['lesson']
    if not lesson.get('project') or not S['hud_open'] or S.get('studio_mode'):return
    made={s.get('object') for s in lesson['steps'] if s.get('frames')};win,_,_=_learner_window()
    mine=[o for o in (win.view_layer if win else bpy.context.view_layer).objects if o.type in ('MESH','CURVE') and not snapping.is_point(o)]
    S['ending']={'lesson':id(lesson),'since':now,'stage':'far','whole':len(mine)>=len(made)}

def _ending():
    e=S.get('ending')
    return bool(e and S['lesson'] and e['lesson']==id(S['lesson']) and not S['playing'] and not S.get('overview_active') and S['elapsed']>=engine.total_seconds(S['lesson']))


def _ending_tick(now):
    """Back to the whole model, then once round it. View only; the first click or turn of the view ends it."""
    e=S['ending'];found=TEACHER.target(S['window_id'],S['area_id']);lesson=S['lesson']
    words=following.finished(lesson.get('title') or 'the model',e['whole'],False)
    TEACHER.narrate({'index':('ending',e['since']),'stage':'ENDING'},float(bpy.context.window_manager.excadmple_speed),lesson,text_override='. '.join(words))
    S['finish_sentence']=True
    if e['stage']!='rest' and (TEACHER.learner_input_at or 0.)>e['since']:e['stage']='rest'
    if found and e['stage']!='rest' and not TEACHER.focus_pending():
        if e['stage']=='far':
            centre,radius=_model_sphere(lesson)
            e['goal']=(Vector(centre)+TEACHER.offset,3.3*radius,teacher.looking_from(camera.DEFAULT_EYE));e['stage']='round'
            TEACHER.view_goal=e['goal'];TEACHER.go_to(e['goal'],found[1])       # Reset view comes back here
        else:e['stage']='rest';TEACHER.go_round(e['goal'],found[1])
    TEACHER.step_round();_redraw()


def _draw_ending():
    """One card, nothing marked and nothing dimmed but the panel: the model is what there is to see."""
    ctx=bpy.context;k=_k();left,bottom,right,_=_usable_window(ctx);right=min(right,_free_right(ctx))
    title,line=following.finished(S['lesson'].get('title') or 'the model',S['ending']['whole'],bpy.data.is_dirty)
    ts=round(20*k);fs=round(17*k);pad=16*k;w=min(right-left-20*k,560*k)
    title=_wrap_px(title,w-2*pad,ts,2);line=_wrap_px(line,w-2*pad,fs,3)
    h=2*pad+len(title)*ts*1.25+8*k+len(line)*fs*1.4;x=left+(right-left-w)/2;y=bottom+24*k
    gpu.state.blend_set('ALPHA')
    try:
        _card(x,y,w,h,k);ty=y+h-pad
        for row in title:ty-=ts*1.25;_font(x+pad,ty+3*k,row,ts,ACCENT)
        ty-=8*k
        for row in line:ty-=fs*1.4;_font(x+pad,ty+3*k,row,fs,INK)
    finally:gpu.state.blend_set('NONE')


def _stage_beat(pos,scripted,first_use):
    """The teaching beat for this stage: one voice, one card, in the order the
    tool is really used (user reports 2026-12-12).

    The generated first-use tool card was a second system next to the spoken
    action hold: it appeared silently (the hold speaks tool_intro), with other
    words than the voice, and in select-first steps before the selection. With
    action holds the tool hold is the only tool card, spoken, and the card's
    words (why, tip, menu path) are its "Tell me more" (_tool_card_more).
    Without holds the card stays, after the selection in select-first steps
    (once the teacher's hand moves to the tool)."""
    step=pos['step']
    beat=attention.presented_beat(step,pos['stage'],scripted,first_use)
    holds=_holds_active(pos['index']) and _action_applies(step,'tool')
    if beat and beat.get('generated_tool_cue') and (holds or teacher.tool_after_select(step)):return None
    if (beat is None and not holds and teacher.tool_after_select(step) and pos['stage']=='SELECT'
            and not scripted and _gesture_phase(pos)[0]=='TOOLPICK'):
        return attention.presented_beat(step,'TOOL',None,first_use)
    return beat


def _holds_active(index=None):
    return not _free() and _practice_level() in adapt.FINE_LEVELS


def _tool_card_more(step,index):
    """The tool card's words (why this tool, tip, menu path) for the tool
    hold's "Tell me more"; '' when no card would be shown (e.g. not first use)."""
    op=step.get('operator')
    first_use=next(i for i,st in enumerate(S['lesson']['steps']) if st.get('operator')==op)==index
    card=attention.presented_beat(step,'TOOL',None,first_use)
    if not card:return ''
    return ' '.join(t for t in [card.get('caption','')]+list(card.get('details') or []) if t)


def _request_teacher_focus(pos,decision,beat):
    """F14: frame a chapter at its start, or a referent at a first-visit Next stop.

    Never more than once per key, never while the learner is navigating or
    modeling (see camera.may_refocus and Teacher.step_focus)."""
    if TEACHER.scene is None:return
    lesson=S['lesson']
    if (pos['index']==decision['start'] or pos['index']==S.get('jumped_to') and not _step_do(pos['index'])) and pos['stage'] in ('TOOL','SELECT'):
        key=('chapter',decision['id']);kind='chapter'
    elif (beat and beat.get('confirm') and beat.get('target') in ('geometry','result')
          and TOUR.would_wait(teaching.cue_key(decision,beat),decision['id'])):
        key=('cue',teaching.cue_key(decision,beat));kind='detail'
    else:
        _request_curve_focus(pos);_request_work_focus(pos);return
    if key==TEACHER.focus_key:return
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found:return
    if kind=='chapter':
        first=lesson['steps'][pos['index']]['frames'][0]
        last=lesson['steps'][decision['end']]['frames'][-1]
        model=first['vertices']+last['vertices'];frame=first
        if lesson.get('project'):       # all the parts of the section, as they will be
            made={s.get('object'):s['frames'][-1]['vertices'] for s in lesson['steps'][decision['start']:decision['end']+1] if s.get('frames')}
            model=[v for vs in made.values() for v in vs]
    else:
        frame=pos['step']['frames'][-1 if beat.get('target')=='result' else 0]
        model=frame['vertices']
    target=camera.focus_target(model,camera.selection_points(frame),kind,tuple(TEACHER.offset))
    # The first time the place faces away the learner turns the view (the 'look' action); after that the teacher does.
    own=kind=='detail' and not _free() and _practice_level() in adapt.FINE_LEVELS and not _practice().get('looked')
    if target:TEACHER.request_focus(key,target[0],target[1],None if own else camera.selection_normal(frame),found[1])


def _request_work_focus(pos):
    """Lessons made of parts: when a step's work is too small to see, out of the picture or behind other parts, the
    view goes there before the learner's turn. A view that already shows it stays. View only."""
    lesson=S['lesson'];i=pos['index']
    if S.get('work_seen')==i or (S.get('turn') or {}).get('phase')=='you' or not _step_do(i) or camera.curve_target(lesson['steps'],i):return
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found or TEACHER.focus_to is not None or not camera.may_refocus(time.monotonic(),TEACHER.learner_input_at):return
    S['work_seen']=i
    target=camera.work_target(lesson['steps'],i,_model_sphere(lesson)[1])
    if not target:return
    centre,radius,distance=target;centre=tuple(c+o for c,o in zip(centre,TEACHER.offset))
    at=TEACHER.looking_at(found[1]);there=camera.fits(centre,radius,*at,distance,camera.smallest(lesson['steps'][i])) and not TEACHER.left_far(found[1],distance)
    view=found[1].spaces.active.region_3d
    front=_front_of_outline(i,view.view_rotation@Vector((0,0,1))) or camera.turned_shape(lesson['steps'],i) and camera.DEFAULT_EYE      # turned round: seen as a solid again
    if front:
        TEACHER.view_goal=(Vector(centre),distance,teacher.facing(front))
        TEACHER.focus_key=('work',i);TEACHER.go_to(TEACHER.view_goal,found[1]);return
    side=None if view.view_perspective=='ORTHO' else _free_side(i,tuple(view.view_rotation@Vector((0,0,1))),at[1] if there else distance)
    if side:
        TEACHER.view_goal=(Vector(centre),at[1] if there else distance,teacher.looking_from(side) or view.view_rotation.copy())
        TEACHER.focus_key=('work',i);TEACHER.go_to(TEACHER.view_goal,found[1])
    elif not there:TEACHER.request_focus(('work',i),centre,distance,None,found[1])


def _front_of_outline(i,eye):
    """An outline is drawn seen straight from the front, so that the mouse is where the corner goes. From the nearer side."""
    drawn=camera.outline_view(S['lesson']['steps'],i)
    return tuple(Vector(drawn[0])*(-1 if Vector(drawn[0]).dot(eye)<0 else 1)) if drawn else None


def _free_side(i,eye,distance):
    """From where the work of step i is not behind the parts made before it, or None when it is seen already."""
    if (S['lesson']['steps'][i].get('args') or {}).get('eye'):return None      # drawn on a face: the lesson says from where that face is seen (_request_tool_view)
    steps=S['lesson']['steps'];step=steps[i];made={};away={p for s in steps[:i] for p in s.get('put_away') or ()}|set(step.get('hide') or ())
    for s in steps[:i]:
        if s.get('object')!=step.get('object') and s.get('frames') and s.get('object') not in away:made[s.get('object')]=s['frames'][-1]
    picked=[made[p] for p in (step['args']['source'],*(w['source'] for w in step['args']['with'])) if p in made] if (step.get('args') or {}).get('with') else []
    points=camera.work_points(step)
    if not made or not points:return None
    trees=[BVHTree.FromPolygons([Vector(v) for v in f['vertices']],[q for q in f['faces'] if len(q)>2]) for f in made.values()]
    def behind(point,origin):
        way=Vector(point)-Vector(origin);far=way.length
        return far>0 and any(t.ray_cast(Vector(origin),way/far,far*.999)[0] is not None for t in trees)
    if picked:return camera.each_seen_eye(eye,[camera.faces_seen(f) for f in picked],distance,behind,camera.suits(step))      # each part of the set is clicked
    return camera.free_eye(eye,points,distance,behind,camera.suits(step))


def _drawing_from(i,centre,distance):
    """(from where to draw step i's shape on its face, how much of the drag is in sight from a direction): the lesson's own direction, unless the corner where the drag ends is
    hidden from there. Blender does not snap to what it does not show."""
    step=S['lesson']['steps'][i];eye=step['args'].get('eye');key=('drawing',id(S['lesson']),i)
    if not eye:return ()
    if key not in _PICTURES:
        m=Matrix.Translation(Vector(step['args']['location']))@Euler(step['args']['rotation'],'XYZ').to_matrix().to_4x4();n=m.col[2].xyz
        half=Vector(new_shape.sizes(step['args']['params']))/2;small=1e-3*_model_span()
        trees=[BVHTree.FromPolygons([Vector(v) for v in f['vertices']],[q for q in f['faces'] if len(q)>2]) for f in relating.built(S['lesson']['steps'],i).values()]
        corner=lambda x,y,z:m@Vector((x*half.x,y*half.y,z*half.z))+n*small
        def free(p,origin):
            about=(origin-p).orthogonal().normalized()*.03*distance;other=about.cross((origin-p).normalized())      # with a little room: not just past an edge
            return all(t.ray_cast(p,(o-p).normalized(),(o-p).length)[0] is None for o in (origin,origin+about,origin-about,origin+other,origin-other) for t in trees)
        def seen(v):
            origin=Vector(centre)+Vector(v)*distance
            return max(4+2*free(corner(-x,-y,-1),origin)+free(corner(-x,-y,1),origin) if free(corner(.94*x,.94*y,-1),origin) else 0 for x in (-1,1) for y in (-1,1))
        _PICTURES[key]=camera.corners_eye(tuple(n),eye,seen),seen
    return _PICTURES[key]


def _keep_work_in_picture(turn):
    """The view turns around a point beside the work (the panel takes a part of it), so turning it can carry the
    work out of the picture. Once the learner lets go it comes back beside the panel, at the angle and distance
    they chose. After a pan or a zoom to the mouse the view stays theirs. View only."""
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found or turn['first']==START or not S['lesson'].get('project') or not TEACHER.turned_round(found[1]):return
    if not camera.may_refocus(time.monotonic(),TEACHER.learner_input_at):return
    target=camera.work_target(S['lesson']['steps'],turn['first'],_model_sphere(S['lesson'])[1],_asked_keys(turn))
    if not target:return
    centre=tuple(c+o for c,o in zip(target[0],TEACHER.offset))
    view=found[1].spaces.active.region_3d
    if not camera.fits(centre,target[1],*TEACHER.looking_at(found[1])):TEACHER.go_to((Vector(centre),float(view.view_distance),view.view_rotation.copy()),found[1])


def _part_at(obj):
    return obj and (obj.name,*(round(v,4) for v in obj.matrix_world.translation))


def _held_together(obj):
    """The learner's part, or all the selected ones when the step copies a set. Read-only."""
    turn=S.get('turn') or {};i=turn.get('first');step=S['lesson']['steps'][i] if i not in (None,START) else {};win,_,_=_learner_window()
    if not (step.get('args') or {}).get('with') or not win:return [obj]
    return [o for o in win.view_layer.objects if o.type=='MESH' and o.select_get(view_layer=win.view_layer)] or [obj]


def _held_points(obj):
    import numpy as np
    found=[p for p in map(_world_points,_held_together(obj)) if p is not None]
    return np.concatenate(found) if found else None


def _held_middle(obj):
    """Where Blender shows the arrows: in the middle of the selected parts' own points."""
    parts=_held_together(obj);return sum((o.matrix_world.translation for o in parts),Vector())/len(parts)


def _part_hidden(turn,step):
    """The handle to drag, or the place where the part goes, is out of the picture or under a panel: come back to it.
    Once for each direction, and each place the learner puts the part. Reads only."""
    if step.get('operator') not in op_actions.MOVING or _dragging():return False
    win,area,region=_learner_window();obj=win.view_layer.objects.active if win else None
    if obj is None or region is None or obj.name not in turn.get('mine',()) or S.get('part_seen')==(_part_at(obj),_asked_keys(turn)):return False
    view=area.spaces.active.region_3d;move=_part_move(turn,step);axis=_part_axis(turn,step)
    at=_held_middle(obj);places=[at]
    if move:axis=move[0];middle=Vector(move[2][0])+TEACHER.offset;half=Vector(axis)*move[1]/2;places=[middle-half,middle+half]
    with bpy.context.temp_override(window=win,area=area,region=region):right=_free_right(bpy.context);top=_visible_top(bpy.context)
    small=next((r for r in area.regions if r.type=='HUD' and r.width>1 and r.height>1),None)      # Blender's own small panel at the bottom left
    for q in places:
        at=location_3d_to_region_2d(region,view,q);on=location_3d_to_region_2d(region,view,q+Vector(axis)*view.view_distance*.01) if axis else at
        if at is None or on is None:return True
        way=on-at
        spots=[at,at+way.normalized()*_handle_px() if way.length>1e-3 else at]
        if 'obj_rotate' in _asked_keys(turn):spots+=[at+Vector(v)*RING*_handle_px() for v in ((1,0),(0,1),(-1,0),(0,-1))]      # anywhere on the ring
        for x,y in spots:
            if not (40*_k()<x<right and 0<y<top-10*_k()):return True
            if small and 0<=x+region.x-small.x<=small.width and 0<=y+region.y-small.y<=small.height:return True
    return False


def _asked_keys(turn):
    """What is still to do of this turn, the next one first: a part moved in three directions is asked for one at a time."""
    items=turn.get('checklist') or ()
    return tuple(it['key'] for it in items if not it['done'])[:1] or tuple(turn.get('needs',()))


def _part_axis(turn,step):
    """The direction of the coloured box the learner is asked to drag, or None."""
    asked=_asked_keys(turn)
    size=next((x for x in _subs(step) if x['key'] in asked and x['key'].startswith('obj_resize') and x.get('hand') and not x.get('pull')),None)
    if not size:return None
    i=_axis_of(size)
    return tuple(float(j==i) for j in range(3)) if i>=0 else None


def _request_tool_view(turn):
    """Before a face is pulled out or inset: a view in which Blender's handle can do it. Extrude is not pulled toward
    the eye, the border of an inset is no wider than its yellow circle, and a very small pull is seen from nearer.
    Once per step, view only."""
    i=turn['first'];step=S['lesson']['steps'][i if i!=START else 0];op=step.get('operator')
    if TEACHER.cut_short:TEACHER.cut_short=False;S['tool_view']=S['part_seen']=None      # the view never got there: once more, when they pause
    asked=_asked_keys(turn)
    if i==START or not S['lesson'].get('project') or S.get('tool_view')==(i,asked) and not _part_hidden(turn,step):return
    along=camera.selection_normal(step['frames'][0]) if op in ('mesh.extrude_region_move','mesh.bevel') and 'use' in asked else None
    if op=='transform.resize':
        spec=next((x.get('check') or {} for x in _subs(step) if x['key'] in asked),{})
        if spec.get('type')=='axis_factor':along=tuple(float(j==int(spec['axis'])) for j in range(3))
    ring=None
    if op=='object.transform' and 'obj_rotate' in asked:
        found=turning.motion(step['frames'][0]['vertices'],step['frames'][-1]['vertices']);ring=found and tuple(float(x) for x in found[0])
    move=_part_move(turn,step) if op in op_actions.MOVING and ring is None else None
    if move:along=move[0]
    if op=='object.transform':       # a handle that points at the eye has no way to go on the screen
        along=_part_axis(turn,step) or along
    hidden=_part_hidden(turn,step)
    drawn=op=='object.primitive_draw' and 'draw' in asked and tuple(Euler(step['args']['rotation'],'XYZ').to_matrix()@Vector((0,0,1)))
    front=_front_of_outline(i,TEACHER.target(S['window_id'],S['area_id'])[1].spaces.active.region_3d.view_rotation@Vector((0,0,1))) if TEACHER.target(S['window_id'],S['area_id']) else None
    picked='select' in asked and step['frames'][0]
    edges=picked and bool(picked.get('selected_edges')) and not picked.get('selected_faces')
    if picked and picked.get('selected_faces') and not _target_in_sight(i):drawn=camera.selection_normal(picked)       # on the side that is not seen: the view goes there
    if along is None and ring is None and not (op=='mesh.inset' and 'use' in asked) and not hidden and not drawn and not edges and not front:return
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found or TEACHER.focus_to is not None or not camera.may_refocus(time.monotonic(),TEACHER.learner_input_at):return
    target=camera.work_target(S['lesson']['steps'],i,_model_sphere(S['lesson'])[1],asked)
    if not target:return
    S['tool_view']=(i,asked);view=found[1].spaces.active.region_3d;rotation=view.view_rotation.copy()
    if front:
        rotation=teacher.facing(front);centre=Vector(target[0])+TEACHER.offset
        at=TEACHER.looking_at(found[1])
        if (rotation@Vector((0,0,1))).dot(view.view_rotation@Vector((0,0,1)))<.9998 or not camera.fits(centre,target[1],*at,target[2]) or op==outline_drawing.OPERATOR and at[1]>1.3*target[2]:TEACHER.go_to((centre,target[2],rotation),found[1])
        return
    win,_,_=_learner_window();part=win.view_layer.objects.active if win and op in op_actions.MOVING else None
    at=part.matrix_world.translation if part else _learner_selection_world() or view.view_location      # seen from where the camera is: beside the middle, that is another angle
    flat=view.view_perspective=='ORTHO';seen=rotation@Vector((0,0,1)) if flat else view.view_location+rotation@Vector((0,0,view.view_distance))-at
    if drawn or edges:at=Vector(target[0])+TEACHER.offset;seen=rotation@Vector((0,0,1)) if view.view_perspective=='ORTHO' else view.view_location+rotation@Vector((0,0,view.view_distance))-at
    eye=camera.edges_eye(step['frames'][0],seen) if edges else camera.drawing_eye(drawn,seen,*(_drawing_from(i,target[0],target[2]) if op=='object.primitive_draw' else ())) if drawn else (camera.handle_eye if op in (*op_actions.MOVING,'transform.resize') else camera.pulling_eye)(along,seen) if along else camera.turning_eye(ring,seen) if ring else None
    if eye:rotation=teacher.looking_from(eye) or rotation
    if op=='mesh.extrude_region_move' and _pull_px(step,rotation)<camera.PULL_PX:target=camera.pulled_part(step) or target      # a few pixels long: come close to the face itself
    if move:
        zoom=camera.move_zoom(_pull_px(step,rotation,move),move[2],*TEACHER.looking_at(found[1]))
        target=move[2]      # where the part is now, not half-way of the whole step
    zoom=zoom if move else target[2]/view.view_distance if drawn else 1. if edges or op in (*op_actions.MOVING,'transform.resize') else camera.pull_zoom(_pull_px(step,rotation),_handle_px() if op=='mesh.inset' else None,target[1],view.view_distance)
    if part:S['part_seen']=(_part_at(part),asked)
    middle=at.copy() if hidden and not move else Vector(target[0])+TEACHER.offset
    if eye and not flat:rotation=teacher.looking_at_part(eye,at,(middle,view.view_distance*zoom),found[1]) or rotation
    if eye or hidden or zoom!=1:TEACHER.go_to((middle,view.view_distance*zoom,rotation),found[1])


def _request_whole_focus():
    """The whole model beside the panel, as the learner begins. View only."""
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found or not S['lesson'].get('project'):return
    centre,radius=_model_sphere(S['lesson'])
    TEACHER.request_focus(('whole',),tuple(c+o for c,o in zip(centre,TEACHER.offset)),4.2*radius,None,found[1])


def _model_sphere(lesson):
    """(middle, half the size) of the finished model."""
    if S.get('model_radius',(None,))[0]!=id(lesson):
        last={s.get('object'):s['frames'][-1]['vertices'] for s in lesson['steps'] if s.get('frames')}
        S['model_radius']=(id(lesson),camera.sphere([v for vs in last.values() for v in vs]) or ((0.,0.,0.),1.))
    return S['model_radius'][1]


def _request_curve_focus(pos):
    """Frame the curve being drawn, close up, once per curve (user request
    2026-12-19); view only, never while the learner is working."""
    found=camera.curve_target(S['lesson']['steps'],pos['index'])
    if found is None or found[0]==TEACHER.focus_key:return
    area=TEACHER.target(S['window_id'],S['area_id'])
    if not area:return
    key,center,distance=found
    TEACHER.request_focus(key,tuple(c+o for c,o in zip(center,TEACHER.offset)),distance,None,area[1])


def _view_away():
    """Shows Reset view in the panel; reads the view, changes nothing."""
    found=TEACHER.target(S['window_id'],S['area_id']) if S['lesson'] and TEACHER.scene is not None else None
    return bool(found) and TEACHER.view_away(found[1])


def _reset_view(area):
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
    late=teacher.tool_after_select(p['step'])
    held=TEACHER.gesture_frozen is not None and (S.get('turn') or {}).get('action') in ('mode','selectmode')
    if stage=='TOOL':
        if key==TEACHER.mode_switch_key:
            if elapsed<.9 or (held and elapsed<=.9):return 'MODE',min(1.,elapsed/.9)    # held at its end: the hand stays on the menu
            elapsed-=.9
        if late:return 'WAIT',1.       # the tool comes after the selection (2026-12-10)
        return 'TOOL',min(1.,elapsed/1.4)
    if stage=='SELECT':
        if key==TEACHER.select_switch_key:
            if elapsed<.7 or (held and elapsed<=.7):return 'SELECTMODE',min(1.,elapsed/.7)
            elapsed-=.7
        if late and elapsed>.85:return 'TOOLPICK',min(1.,(elapsed-.85)/1.4)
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
                if area.type=='VIEW_3D' or area.type=='PROPERTIES' and _hand_in_properties() or area.type=='OUTLINER' and _in_the_list(2.):area.tag_redraw()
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


def _jump_to_step(index, stage='TOOL'):
    if not isinstance(index, int) or isinstance(index, bool):
        return
    if stage not in {name for name, _, _ in engine.STAGES}:
        return
    if not S['lesson'] or not 0 <= index < len(S['lesson']['steps']):
        return
    d = float(S['lesson']['steps'][index].get('duration', 10))
    frac = next(lo for name, lo, hi in engine.STAGES if name == stage)
    _time_set(engine.step_start(S['lesson'], index) + d * (frac + 1e-7))
    S['jumped_to']=index      # into the middle of a chapter too, the view goes to the work


def _transport(action,value=None):
    """Play / Pause / seek / speed from the HUD (main thread)."""
    if action=='PLAY':
        S['finish_sentence']=False
        _play()
    elif action=='PAUSE':
        # Let the current sentence finish; the clock stops now.
        S['finish_sentence']=True
        S['playing']=False;S['autoplay']=False
    elif action=='SEEK' and S['lesson']:
        try:
            v=float(value)
            if math.isfinite(v):_time_set(v*engine.total_seconds(S['lesson']))
        except (TypeError,ValueError):pass
    elif action=='SPEED':
        try:
            speed=float(value)
            if math.isfinite(speed) and .25<=speed<=3:bpy.context.window_manager.excadmple_speed=speed
        except (TypeError,ValueError):pass
    elif action=='HIDE':
        S['playing']=False;S['autoplay']=False;S['visible']=False
    _redraw()


def _orientation_presentation(lesson,index=0):
    """Opening narration/focus view model supplied by the tutorial module."""
    module=_module('orientation')
    try:
        if module:return module.present(lesson,index)
    except Exception as exc:
        print('[EXCAMPLE] orientation presentation:',exc)
    return {'speaker':'EXCAMPLE','text':engine.overview_text(lesson),
            'focus':{'anchor':'model','label':'Tutorial orientation','kind':'focus'}}


def _orientation_part(frame,focus):
    """Select a visible geometric region for the opening camera/highlight cue."""
    focus={'leaning_back':'back'}.get(focus,focus)
    if not frame or focus not in ('back','base'):return [],[],[]
    vertices=frame.get('vertices',[]);faces=frame.get('faces',[])
    if not vertices or not faces:return [],[],[]
    zlo=min(v[2] for v in vertices);zhi=max(v[2] for v in vertices)
    span=max(.01,zhi-zlo)
    threshold=zlo+(span*.34 if focus=='back' else max(.32,span*.18))
    ids=[];triangles=[];edges=[];points=set()
    for face in faces:
        valid=[i for i in face if isinstance(i,int) and 0<=i<len(vertices)]
        if len(valid)<3:continue
        center=sum(vertices[i][2] for i in valid)/len(valid)
        chosen=center>=threshold if focus=='back' else center<=threshold
        if not chosen:continue
        ids.append(valid);points.update(valid)
        for j in range(1,len(valid)-1):triangles.extend((vertices[valid[0]],vertices[valid[j]],vertices[valid[j+1]]))
        # POST_VIEW LINES batches take a flat sequence of endpoints. Keeping
        # each edge as a nested pair makes Blender treat the pair itself as a
        # Vector and raises TypeError while drawing the opening highlight.
        for a,b in zip(valid,valid[1:]+valid[:1]):
            edges.extend((vertices[a],vertices[b]))
    return [vertices[i] for i in sorted(points)],triangles,edges


def _set_orientation_focus(view,frame,index):
    """Apply this unit's teacher action independently of its visual referent."""
    focus=str(view.get('visual_focus') or 'whole_model')
    action=str(view.get('teacher_action') or '')
    S['orientation_focus']=focus;S['orientation_visual_cue']=dict(view.get('visual_cue') or {})
    S['orientation_triangles']=[];S['orientation_edges']=[];S['orientation_point']=None
    if focus not in ('leaning_back','base') or not frame:return
    points,tris,edges=_orientation_part(frame,focus)
    S['orientation_triangles']=tris;S['orientation_edges']=edges
    if not points:return
    S['orientation_point']=tuple(sum(point[i] for point in points)/len(points) for i in range(3))
    if action!='move_camera_to_focus':return
    found=TEACHER.target(S['window_id'],S['area_id']) if S.get('window_id') else None
    if not found:return
    all_points=frame.get('vertices',[])
    goal=camera.focus_target(all_points,points,'detail',tuple(TEACHER.offset))
    if goal:
        TEACHER.request_focus(('orientation',index,focus),goal[0],goal[1],None,found[1])


def _hud_state():
    if S.get('studio_mode') and S.get('studio_state'):return S['studio_state']()
    spec=S['lesson'] or {'steps':[]}
    p=engine.position(S['lesson'],S['elapsed']) if S['lesson'] else None
    chapters=engine.design_decisions(spec)
    ops=spec.get('steps',[])
    for d in chapters:
        # Timeline card chips: the native operations realizing this decision.
        members=ops[d['start']:d['end']+1]
        d['tools']=[m.get('tool') or m.get('operator','') for m in members]
        d['operator']=next((m.get('operator','') for m in members if m.get('teaching',{}).get('emphasis','key')=='key'),
                           members[0].get('operator','') if members else '')
    op_index=p['index'] if p else 0
    seconds=engine.total_seconds(spec) if ops else 0.
    overview=bool(S.get('overview_active'))
    overview_view=_orientation_presentation(spec,S.get('orientation_index',0)) if spec['steps'] else {'text':''}
    return {'ready':bool(S['lesson']),'playing':S['playing'],'view_away':_view_away() and not TEACHER.round,
            'autoplay':S['autoplay'] and S['worker'] is not None,
            'elapsed':S['elapsed'],'total':engine.total_seconds(spec) if spec['steps'] else 0.,
            'index':-1 if overview else engine.decision_index(spec,op_index),
            'overview':overview,'overview_text':overview_view['text'],
            'stage':p['stage'] if p else 'TOOL',
            'speed':float(bpy.context.window_manager.excadmple_speed),
            'follow_level':S.get('follow_level','FEATURE'),'follow_labels':FOLLOW_LABELS,
            'final_index':len(spec['steps'])-1 if spec['steps'] else None,
            'title':str(spec.get('title','Design steps')),'steps':chapters,
            'outline':_outline(spec,op_index,seconds,overview),'step':op_index,'callout':(S.get('clip') or {'todo':[{}]})['todo'][0].get('kind')=='callout',
            'asked':(S.get('turn') or {}).get('phase')=='you',
            'status':S['status'],'error':S['error']}


_OUTLINE={}


def _outline(spec,now,seconds,overview):
    """The panel of a lesson made of parts or modules; None for any other, which keeps its list."""
    if not (spec.get('assemblies') or spec.get('modules')) or not spec.get('steps'):return None
    if _OUTLINE.get('of') is not spec:
        starts=list(itertools.accumulate((float(s.get('duration',10)) for s in spec['steps']),initial=0.))
        _OUTLINE.clear();_OUTLINE.update(of=spec,shown=outline.build(spec,engine.design_decisions(spec),starts.__getitem__,seconds))
    # A step counts as done once the lesson has gone on from it by itself: not when it is jumped over.
    done=S.setdefault('steps_done',set());at,since=S.get('outline_at') or (now,S['elapsed'])
    if not overview:
        passed={at} if now==at+1 and 0<S['elapsed']-since<2 else {now} if S['elapsed']>=seconds-.05 else set()
        if passed-done:
            done|=passed
            if S.get('progress_save'):
                try:S['progress_save'](sorted(done))
                except Exception as exc:S['status']='Progress could not be saved: '+str(exc)
    S['outline_at']=(now,S['elapsed'])
    return outline.progress(_OUTLINE['shown'],now,done,seconds)


_PLACES={}


def _place_picture(entry):
    """Where a chapter or a part is in the finished model, drawn once."""
    key=(id(S['lesson']),*entry['picture'])
    if key not in _PLACES:
        kind,first,last=entry['picture'];size=(320,240) if kind=='chapter' else (240,180)
        try:_PLACES[key]=step_picture.render_place(S['lesson']['steps'],first,last,*size,kind=='chapter')
        except Exception as exc:print('[EXCAMPLE] panel picture:',exc);_PLACES[key]=None
    return _PLACES[key]


def _hud_icon(x,y,size,operator):
    """Chapter card icon: Blender's real icon of the decision's key tool."""
    if operator=='icon:callout':       # a box, a line and the spot, as in the Studio
        _tool_icon(x,y,size,None,size/64);at=lambda u,v:(x+size*u/20,y+size*(1-v/20))
        gpu.state.line_width_set(max(1.5,size/14))
        _segments([at(2.5,3),at(11.5,3),at(11.5,9),at(2.5,9),at(2.5,3)],(1,1,1,1));_segments([at(11.5,6),at(15,6),at(15,13)],(1,1,1,1))
        gpu.state.line_width_set(1);_disc(*at(15,15),size*.11,CLIP_EDGE);return
    if operator.startswith('icon:'):
        picture=_picture_file(CLIP_ICONS/(operator[5:]+'.icon'))
        _tool_icon(x,y,size,None,size/64,'' if picture else operator[5:6])
        if picture:_draw_texture(picture[0],x+size*.12,y+size*.12,size*.76,size*.76)
        return
    _toolbar_entries(bpy.context)
    tool_id=teacher.TOOL_IDS.get(operator)
    letter={'mesh.subdivide':'S','mesh.intersect_boolean':'B'}.get(operator,'•')
    _tool_icon(x,y,size,tool_id,size/64,letter)


_THUMBS={}
THUMB_EYE=(0.55,-0.85,0.62)   # fixed 3/4 view from front-right, above


def _thumbnail_mesh(entry):
    """Final model of a Library entry: compiled teacher result if available,
    otherwise the uploaded STEP's normalized mesh. Read-only; cached."""
    lesson=entry.get('lesson')
    try:
        if lesson:
            compiled=_cache_path(lesson)
            if compiled.exists():
                steps=engine.read_compiled(compiled)['steps'];parts=list(step_picture.finished(steps).values())
                if len(parts)>1:return _joined(parts)
                frame=steps[-1]['frames'][-1]
                tris=frame.get('triangles') or [f[:3] for f in frame['faces']]
                return frame['vertices'],tris
            reference=Path(lesson).parent/'reference.json'
            if reference.exists():
                import json
                data=json.loads(reference.read_text(encoding='utf8'))
                return data['vertices'],data['faces']
    except Exception:pass
    return None


def _joined(parts):
    """All parts of a finished model as one mesh: (vertices, triangles)."""
    import numpy as np
    at=np.cumsum([0]+[len(v) for v,_,_ in parts[:-1]])
    return np.concatenate([v for v,_,_ in parts]),np.concatenate([t+k for (_,_,t),k in zip(parts,at)])


def _thumbnail_triangles(vertices,triangles):
    """Project to a unit square: flat grey shading, painter's order (far first)."""
    import numpy as np
    v=np.asarray(vertices,dtype=np.float32);t=np.asarray(triangles,dtype=np.int64)
    if len(t)>20000:t=t[::int(np.ceil(len(t)/20000))]
    eye=np.array(THUMB_EYE,dtype=np.float32);eye/=np.linalg.norm(eye)
    right=np.cross(-eye,np.array((0,0,1),dtype=np.float32));right/=np.linalg.norm(right)
    up=np.cross(right,-eye)
    tri=v[t]
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    light=eye+np.array((-.3,.2,.6),dtype=np.float32);light/=np.linalg.norm(light)
    shade=np.clip(.30+.55*np.abs(n@light)+.15*np.abs(n@eye),0,1)
    order=np.argsort((tri@eye).mean(axis=1))   # far triangles first
    tri=tri[order];shade=shade[order]
    uv=np.stack([tri@right,tri@up],axis=-1).reshape(-1,2)
    lo=uv.min(axis=0);span=float(max((uv.max(axis=0)-lo).max(),1e-6))
    uv=(uv-lo)/span
    uv+=(1-(uv.max(axis=0)))/2              # centre the shorter axis
    rgb=np.repeat(shade[:,None]*np.array((.80,.80,.80),dtype=np.float32),3,axis=0)
    colors=np.concatenate([rgb,np.ones((len(rgb),1),dtype=np.float32)],axis=1)
    return uv,colors


def _draw_thumbnail(x,y,w,h,entry):
    """Library tile picture: the tutorial's finished model, Blender-grey.
    Navigation panel: a step's offscreen render (prepared before the HUD pass)."""
    if 'picture' in entry:
        off=_PLACES.get((id(S['lesson']),*entry['picture']))
        if off is not None:
            k=min(w/off.width,h/off.height);gpu.state.blend_set('ALPHA')
            _draw_texture(off.texture_color,x+(w-off.width*k)/2,y+(h-off.height*k)/2,off.width*k,off.height*k)
        return
    if 'step_index' in entry:
        off=_STEP_THUMBS.get((id(S['lesson']),entry['step_index']))
        size=min(w,h)
        if off is not None:
            gpu.state.blend_set('ALPHA')       # transparent background over the light picture well
            _draw_texture(off.texture_color,x+(w-size)/2,y+(h-size)/2,size,size)
        return
    import numpy as np
    key=entry.get('lesson') or entry.get('id')
    cached=_THUMBS.get(key)
    if cached is None or (cached[0] is None and time.monotonic()-cached[1]>5):
        mesh=_thumbnail_mesh(entry)
        cached=(_thumbnail_triangles(*mesh) if mesh else None,time.monotonic())
        _THUMBS[key]=cached
    geom=cached[0];pad=min(w,h)*.05
    if geom is None:
        # Placeholder: a simple isometric cube outline.
        c=(.62,.66,.72,1);cx=x+w/2;cy=y+h/2;r=min(w,h)*.22
        pts=[(cx,cy+r),(cx+r*.87,cy+r*.5),(cx+r*.87,cy-r*.5),(cx,cy-r),(cx-r*.87,cy-r*.5),(cx-r*.87,cy+r*.5)]
        _segments(pts+[pts[0]],c);_segments([(cx,cy),pts[0]],c);_segments([(cx,cy),pts[2]],c);_segments([(cx,cy),pts[4]],c)
        return
    uv,colors=geom;size=min(w,h)-2*pad
    ox=x+(w-size)/2;oy=y+(h-size)/2
    pos=np.concatenate([uv*size+np.array((ox,oy),dtype=np.float32),np.zeros((len(uv),1),dtype=np.float32)],axis=1)
    shader=gpu.shader.from_builtin('SMOOTH_COLOR')
    batch=batch_for_shader(shader,'TRIS',{'pos':pos,'color':colors})
    shader.bind();batch.draw(shader)


def _hud_target(context):
    try:
        return bool(S['hud_open'] and context.area and context.window and
                    context.area.type=='VIEW_3D' and
                    context.area.as_pointer()==S['area_id'] and
                    context.window.as_pointer()==S['window_id'])
    except (ReferenceError,AttributeError):return False


def _hud_width(ctx):
    """Visible HUD width before Blender's right sidebar begins."""
    if not ctx.region:return 0
    width=ctx.region.width
    for region in ctx.area.regions:
        if region.type=='UI' and region.width>1 and region.height>1:
            width=min(width,max(1,region.x-ctx.region.x-10*_dpi()))
    return width


def _free_right(ctx):
    """Right edge (WINDOW pixels) of the 3D view part the EXCAMPLE panel leaves free."""
    width=_hud_width(ctx)
    hud=S.get('hud')
    if not (hud and S.get('hud_open')) or getattr(hud,'collapsed',False):return width
    try:panel=hud.panel(width,ctx.region.height)
    except Exception:return width
    return max(1,min(width,panel[0]-12*_dpi()))


def _free_view_shift(area):
    """Pixels from the 3D view's centre to the centre of its free part (negative:
    left). The teacher frames its referent there, so the panel does not cover it."""
    region=next((r for r in area.regions if r.type=='WINDOW' and r.width>1),None)
    if region is None:return 0.
    ctx=type('FreeViewContext',(),{'area':area,'region':region})()
    right=_free_right(ctx)
    if right>=region.width-1:return 0.
    left=max([0]+[r.x+r.width-region.x for r in area.regions if r.type=='TOOLS' and r.width>1])
    return (left+right)/2-region.width/2


teacher.VIEW_SHIFT=_free_view_shift


def _measure(value,size):
    return blender_draw.measure(value,size)



def _draw_hud():
    ctx=bpy.context
    if not _hud_target(ctx) or not ctx.region or ctx.region.type!='WINDOW':return
    hud=S['hud']
    if hud is None:return
    hud.under=(ctx.region.height-_visible_top(ctx))/hud._scale(_hud_width(ctx),ctx.region.height)
    state=_hud_state()
    gpu.state.blend_set('ALPHA')
    try:
        hud.dpi=_dpi()
        hud.draw(_hud_width(ctx),ctx.region.height,state,_rect,_font,_measure,_rrect,_hud_icon,_draw_thumbnail)
        if S.get('overview_active'):
            panel,_,_=hud.layout(_hud_width(ctx),ctx.region.height,state)
            if S.get('orientation_focus')=='excam_panel':
                _draw_focus_frame(panel,FOCUS_YELLOW)
            elif S.get('orientation_focus') in ('blender_view','blender_toolbar','blender_header',
                                                'blender_interface','blender_mode','blender_select_modes'):
                # Keep the panel readable while another Blender region is introduced.
                _dim_rect(panel, .12)
    finally:
        gpu.state.blend_set('NONE')


def _prepare_pictures():
    """The panel's pictures that are not there yet. Last in a drawing pass: what is drawn after an offscreen
    picture in the same pass is lost, so a panel drawn after it would be gone until something moves."""
    if S['hud'] is None or not S.get('lesson') or S.get('studio_mode'):return
    ctx=bpy.context;state=_hud_state();lesson=id(S['lesson'])
    if state.get('outline'):
        _,items,_=S['hud'].layout(_hud_width(ctx),ctx.region.height,state)
        missing=[i['entry'] for i in items if 'picture' in (i.get('entry') or {}) and (lesson,*i['entry']['picture']) not in _PLACES]
        for entry in missing[:2]:_place_picture(entry)      # a few at a time: the view never stalls
    else:
        missing=[k for k in [d.get('end') for d in state.get('steps') or []]+[state.get('final_index')] if k is not None and (lesson,k) not in _STEP_THUMBS]
        for k in missing:_step_thumb(k)
    S['draw_again']=bool(missing)       # asked for by the clock: a redraw asked for while drawing is forgotten


def _draw_focus_frame(rect,color):
    """Consistent yellow frame for the current visual focus."""
    if not rect:return
    x,y,w,h=rect;b=3*_dpi();c=tuple(color[:3])+(1.,)
    for xx,yy,ww,hh in ((x,y+h-b,w,b),(x,y,w,b),(x,y,b,h),(x+w-b,y,b,h)):
        _rect(xx,yy,ww,hh,c)


def _dim_rect(rect,amount=.12):
    """Apply a light local tint without obscuring the panel's text."""
    if not rect:return
    x,y,w,h=rect
    gpu.state.blend_set('ALPHA')
    try:_rect(x,y,w,h,(.02,.03,.05,max(0.,min(.18,float(amount)))))
    finally:gpu.state.blend_set('NONE')


def _draw_orientation_view_frame():
    if not (S.get('overview_active') and
            S.get('orientation_focus') in ('blender_interface','blender_view')):
        return
    ctx=bpy.context
    if not ctx.region or ctx.region.type!='WINDOW':return
    k=_dpi();_draw_focus_frame((5*k,5*k,ctx.region.width-10*k,ctx.region.height-10*k),FOCUS_YELLOW)


def _visible_top(ctx):
    """Top of the part of the 3D view that is not under the header strips.

    With region overlap the WINDOW region runs beneath the header and tool
    header, so an arrow drawn in its top rows is hidden behind them (verified
    2026-12-12: the Object Mode arrow never showed)."""
    region=ctx.region;top=region.height
    for r in ctx.area.regions:
        if r.type in ('HEADER','TOOL_HEADER') and r.width>1 and r.height>1:
            y=r.y-region.y
            if 0<y<top:top=y
    return top


def _visible_left(ctx):
    """Right edge of the toolbar, which overlaps the WINDOW region's left side."""
    region=ctx.region
    return max([0]+[r.x+r.width-region.x for r in ctx.area.regions
                    if r.type=='TOOLS' and r.width>1 and r.x+r.width-region.x<region.width/2])


def _draw_orientation_arrow():
    """Pulse an arrow from the current opening narration to its visual target."""
    if not S.get('overview_active'):return
    ctx=bpy.context
    if not ctx.region or ctx.region.type!='WINDOW':return
    focus=S.get('orientation_focus')
    k=_dpi();pulse=.78+.22*math.sin(time.monotonic()*4.0)
    color=(FOCUS_ARROW[0],FOCUS_ARROW[1],FOCUS_ARROW[2],pulse)
    if focus=='blender_header':
        # The header itself is outside WINDOW; point from inside the 3D view
        # straight up to the highlighted header strip.
        x=_hud_width(ctx)*.48;top=_visible_top(ctx)
        _arrow(x,top-54*k,x,top-4*k,k,color)
        return
    if focus=='blender_toolbar':
        # The toolbar is a separate Blender region to the left of WINDOW.
        y=ctx.region.height*.56;left=_visible_left(ctx)
        _arrow(left+56*k,y,left+4*k,y,k,color)
        return
    if focus in ('blender_mode','blender_select_modes'):
        # These controls live in the header; selection buttons appear in Edit Mode.
        anchor='mode' if focus=='blender_mode' else 'selectmode'
        x=_header_control_x(ctx,anchor)
        if x is None:x=_hud_width(ctx)*.55
        top=_visible_top(ctx)
        _arrow(x,top-54*k,x,top-4*k,k,color)
        return
    if focus=='excam_panel':
        try:
            panel=S['hud'].panel(_hud_width(ctx),ctx.region.height)
            x,y,w,h=panel
            cy=y+h*.5
            _arrow(x-74*k,cy,x-8*k,cy,k,color)
        except Exception:pass
        return
    if not (S.get('orientation_visual_cue',{}).get('arrow') and S.get('orientation_point')):return
    point=location_3d_to_region_2d(
        ctx.region,ctx.space_data.region_3d,Vector(_reference_point(S['orientation_point'])))
    if point is None:return
    x=float(point.x);y=float(point.y)
    dx=58*k if x<ctx.region.width*.55 else -58*k
    dy=48*k if y<ctx.region.height*.55 else -48*k
    _arrow(x+dx,y+dy,x,y,k,color)


def _opening_ui_region():
    """The Blender region currently introduced, independent of the model cue."""
    return {'blender_interface':'WINDOW','blender_view':'WINDOW', 'blender_toolbar':'TOOLS',
            'blender_header':'HEADER', 'blender_mode':'HEADER',
            'blender_select_modes':'HEADER', 'excam_panel':'WINDOW'}.get(
                S.get('orientation_focus')) if S.get('overview_active') else None


def _draw_opening_window_spotlight():
    """Dim the non-target 3D workspace before redrawing the EXCAMPLE panel."""
    focus=S.get('orientation_focus')
    if not (S.get('overview_active') and focus in
            ('blender_toolbar','blender_header','blender_mode','blender_select_modes','excam_panel')):
        return
    ctx=bpy.context
    if not ctx.region or ctx.region.type!='WINDOW':return
    hole=None
    if focus=='excam_panel':
        try:
            panel=S['hud'].panel(_hud_width(ctx),ctx.region.height)
            hole=panel
        except Exception:pass
    _dim_except(ctx.region.width,ctx.region.height,hole,OPENING_DIM)


def _ui_region(target):
    """The kind of Blender region a real control is in."""
    return 'TOOLS' if isinstance(target,tuple) else 'HUD' if target==op_actions.REDO_ANCHOR else 'TOOL_HEADER' if target in blender_look.TOOL_BAR else 'HEADER'


def _control_point(ctx,target,mode=None):
    """Centre of a real Blender control in this viewport's pixels, for the
    teacher's hand (script review 2026-12-10: the mouse goes to the control):
    ('tool', id) in the toolbar; 'mode', 'selectmode' (mode = VERT/EDGE/FACE
    picks its button), 'add' or 'Face' in the header. None when the layout
    cannot be trusted (then the hand stays in the view). Read-only."""
    view=ctx.region
    region=next((r for r in ctx.area.regions if r.type==_ui_region(target) and r.width>1 and r.height>1),None)
    if region is None:return None
    try:box,exact=_ui_place(ctx,region,target,edit=True if target in ('selectmode','Face','Mesh','Vertex') else None)
    except Exception:return None
    if not box or not exact:return None
    x,y,w,h=box
    if target=='selectmode' and mode in ('VERT','EDGE','FACE'):
        i=('VERT','EDGE','FACE').index(mode);x+=w*i/3;w/=3
    k=_k();px=region.x-view.x+x+w/2;py=region.y-view.y+y+h/2
    return Vector((max(14*k,min(view.width-14*k,px)),max(14*k,min(view.height-10*k,py))))


def _toward(origin,goal,t):
    """The hand travels to a control (eased) and clicks once it is there."""
    if goal is None:return origin,t>.45
    e=min(1.,t*1.6);e=e*e*(3-2*e)
    return origin.lerp(goal,e),t>.62


AXIS_RGBA={0:(.90,.27,.30,1),1:(.45,.75,.20,1),2:(.25,.50,.95,1)}   # Blender's X/Y/Z gizmo colours


PART_TOOLS={'obj_translate':'builtin.move','obj_rotate':'builtin.rotate','obj_resize':'builtin.scale'}


def _part_tool(step,sub):
    """The toolbar tool that does this whole-part action with the mouse, or None (typed, or S pulled by hand)."""
    if sub and sub['key']=='draw':return f"builtin.primitive_{step['args']['kind']}_add"
    if not sub or step.get('operator') not in op_actions.MOVING or not step.get('do') or not sub.get('hand') or sub.get('pull'):return None
    return PART_TOOLS.get(sub['key'].split(':')[0])


PUT_DOWN='Click the Select tool'


def _put_down(turn):
    """After a part is drawn Blender keeps the Add tool, and a click on a part would draw another one: whether the
    Select tool has to be picked first. Reads only."""
    if turn.get('phase')!='you' or bpy.context.mode!='OBJECT' or not (_learner_tool() or '').startswith('builtin.primitive_'):return False
    if turn.get('fix'):return turn['fix']['key']=='part'
    return next((it['key'] for it in turn.get('checklist') or () if not it['done']),None) in ('pick','pick_part','copy_move','copy_here','hide_part','put_away')


def _learner_tool():
    """The tool the learner has picked in the toolbar. Read-only."""
    try:return bpy.context.workspace.tools.from_space_view3d_mode(bpy.context.mode,create=False).idname
    except Exception:return None


RING=1.05       # Blender's turning rings are this much bigger than its arrows are long (measured)
BEVEL_DOT=1.3   # and the yellow dot of its Bevel tool this much farther out


def _handle_px():
    """How long Blender draws its coloured arrows, in pixels: its own setting, not the size of our cards."""
    prefs=bpy.context.preferences
    return prefs.view.gizmo_size*prefs.system.ui_scale


def _tool_drag(ctx,project,step,lt):
    """(hand, where it took hold) on the handle Blender draws for a face tool: the yellow plus of Extrude,
    the yellow circle of Inset, the yellow dot of Bevel. None for other tools."""
    op=step['operator']
    if op not in ('mesh.extrude_region_move','mesh.inset','mesh.bevel'):return None
    first,last=step['frames'][0],step['frames'][-1];now=_learner_selection_world() if (S.get('turn') or {}).get('phase')=='you' else None
    c=now-TEACHER.offset if now is not None else Vector(engine.selected_centroid(first));at=project(c)      # where the learner's own face is now
    beside=project(c+ctx.space_data.region_3d.view_rotation@Vector((1,0,0)))
    if at is None or beside is None or (beside-at).length<1e-6:return None
    if op=='mesh.inset':
        d=Vector((-1.,.35)).normalized()*_handle_px();a=at+d      # to the left: the caption stands on the right
        return a-d.normalized()*min((beside-at).length*float(step['args'].get('thickness',0)),d.length*.8)*lt,a
    if camera.draws_side(step):       # the point itself, to the next corner
        there=project(Vector(engine.selected_centroid(last)))
        return (at+(there-at)*lt,at) if there is not None else None
    n=camera.facing(first)
    if n is None:return None
    a=project(c+Vector(n)*_handle_px()*(BEVEL_DOT if op=='mesh.bevel' else 1.)/(beside-at).length)
    if op=='mesh.bevel':      # pulled away from the middle: that far is how wide the new strip gets
        if a is None or (a-at).length<1:return None
        return a+(a-at).normalized()*max(12.,(beside-at).length*float(step['args'].get('offset',0)))*lt,a
    way=project(Vector(engine.selected_centroid(last)))
    return (a+(way-at)*lt,a) if a is not None and way is not None else None


def _part_drag(ctx,project,step,sub,lt,still=False):
    """Moving, sizing or turning a whole part by its coloured handle (user decision 2026-12-25): (pos,
    handle_pos, colour). While the teacher shows it, the hand holds the part it moves; on the learner's
    turn it shows the pull over and over (still: just at lt), from where their own part is."""
    check=sub.get('check') or {};start,place=check.get('start'),check.get('place')
    if sub['key'].split(':')[0] not in PART_TOOLS or not step.get('do') or not sub.get('hand') or not start or not place:return None
    k=_k();handle=_handle_px();mine=(S.get('turn') or {}).get('phase')=='you';obj=ctx.active_object if mine else None
    if mine and not still:lt=min(1.,(time.monotonic()%2.8)/2.);lt=lt*lt*(3-2*lt)
    view=ctx.space_data.region_3d
    screen=(lambda q:location_3d_to_region_2d(ctx.region,view,Vector(q))) if obj else project
    vs=(getattr(TEACHER,'frame',None) or {}).get('vertices') or step['frames'][0]['vertices']
    c3=_held_middle(obj) if obj else Vector([(min(v[i] for v in vs)+max(v[i] for v in vs))/2 for i in range(3)])
    c=screen(c3)
    if c is None:return None
    unit=(screen(c3+view.view_rotation@Vector((1,0,0)))-c).length or 1.     # pixels per scene unit here
    points=_held_points(obj) if obj else None
    left=_part_left(S['turn'],step,sub,(obj,0,points.min(0),points.max(0))) if points is not None else None      # from where it is now, also after a pull too far
    if sub.get('pull'):
        out=Vector((.94,-.34));grab=c+out*(55 if not left or left[1]>0 else 160)*k
        return grab+out*((200 if not left or left[1]>0 else -90)*k*lt),grab,None
    if sub['key'].startswith('obj_rotate'):
        turn=turning.motion(step['frames'][0]['vertices'],step['frames'][-1]['vertices'])
        if not turn:return None
        axis=Vector(turn[0]).normalized()*(-1 if left and left[1]<0 else 1);towards=view.view_rotation@Vector((0,0,1));angle=min(abs(left[1]) if left else turn[1],math.radians(70))
        u=turning.ring_spot(axis,towards,angle);from_=0. if u is not None else -angle/2
        u=Vector(u) if u is not None else towards-axis*towards.dot(axis)
        if u.length<.2:u=(view.view_rotation@Vector((1,0,0)));u-=axis*u.dot(axis)
        u=u.normalized()*RING*handle/unit
        ring=[screen(c3+Matrix.Rotation(q*math.pi/90,3,axis)@u) for q in range(180)];first=screen(c3+u);way=1 if axis.dot(towards)>=0 else -1
        def at(q):       # Blender turns by the angle the mouse goes round on the screen: that place on the ring
            if first is None or None in ring or (first-c).length<1:return None
            want=(first-c).normalized();want.rotate(Matrix.Rotation(way*q,2));return max(ring,key=lambda p:(p-c).normalized().dot(want))
        i=max(range(3),key=lambda j:abs(axis[j]));grab,pos=at(from_),at(from_+angle*lt)
        return (pos,grab,AXIS_RGBA[i]) if grab is not None and pos is not None else None
    i=_axis_of(sub)
    if i<0:return None
    e=Vector((0,0,0));e[i]=1.
    tip=screen(c3+e*handle/unit);d=(tip-c) if tip is not None else Vector((0,0))
    long=min(d.length,handle*1.2) if d.length>handle*.3 else handle          # an arrow that points at the eye looks shorter
    d=d.normalized() if d.length>3 else Vector((.8,.6))
    grab=c+d*long*.95
    if sub['key'].startswith('obj_resize'):
        size=lambda b:max(1e-9,b['hi'][i]-b['lo'][i])
        by=1+left[1] if left else size(place)/size(start);by=max(by,1.25) if by>1.02 else min(by,.8) if by<.98 else by      # a pull that can be seen; close is right
        return grab.lerp(c+d*long*max(.3,min(2.6,by)),lt),grab,AXIS_RGBA[i]
    if not mine:return grab,grab,AXIS_RGBA[i]                # the part moves under the hand
    way=left[1] if left else _place_centre(place)[i]-_place_centre(start)[i];goal=screen(c3+e*way);off=(goal-c) if goal is not None else d*40*k
    if off.length<40*k:off=d*(40*k if way>=0 else -40*k)
    return grab+off*lt,grab,AXIS_RGBA[i]


def _draw_corners(ctx,step):
    """(screen, x, y) for a shape to draw on a face: screen(i, j, k) is a point of its box in the view, from -1 to 1 along
    each side; the drag goes from (x, y) to (-x, -y). It starts at a corner that no other part is in front of."""
    a=step['args'];sx,sy,d=new_shape.sizes(a['params'])
    m=Matrix.Translation(Vector(a['location'])+TEACHER.offset)@Euler(a['rotation'],'XYZ').to_matrix().to_4x4()
    view=ctx.space_data.region_3d;screen=lambda x,y,z:location_3d_to_region_2d(ctx.region,view,m@Vector((x*sx/2,y*sy/2,z*d/2)))
    ways=[(x,y) for y in (-.94,.94) for x in (-.94,.94)]        # the very edge of a face cannot be pointed at
    def free(way):
        q=screen(*way,-1)
        if q is None:return False
        hit=ctx.scene.ray_cast(ctx.view_layer.depsgraph,region_2d_to_origin_3d(ctx.region,view,q),region_2d_to_vector_3d(ctx.region,view,q))
        return hit[0] and hit[2].dot(m.col[2].xyz)>.95 and (hit[1]-m@Vector((way[0]*sx/2,way[1]*sy/2,-d/2))).length<.1*max(sx,sy)
    onfloor=a.get('place')=='beside' or abs(m.translation.z-d/2)<1e-3*d        # nothing there to point at: Blender takes the floor
    def across(way):       # the corner where the drag ends is not behind another part
        p=m@Vector((-math.copysign(sx/2,way[0]),-math.copysign(sy/2,way[1]),-d/2));q=location_3d_to_region_2d(ctx.region,view,p)
        if q is None:return False
        hit=ctx.scene.ray_cast(ctx.view_layer.depsgraph,region_2d_to_origin_3d(ctx.region,view,q),region_2d_to_vector_3d(ctx.region,view,q));eye=region_2d_to_origin_3d(ctx.region,view,q)
        return not hit[0] or (hit[1]-eye).length>(p-eye).length-1e-3*_model_span()
    def press(way,room):
        """Near enough to the corner to snap to it (Blender looks 12 pixels round the mouse). Where the face ends at the corner, off
        both of its edges too, so that a shaky hand does not catch the side."""
        cx,cy=(math.copysign(1,c) for c in way);q,qx,qy=screen(cx,cy,-1),screen(-cx,cy,-1),screen(cx,-cy,-1)
        if None in (q,qx,qy):return way
        u,v=qx-q,qy-q;wide=abs(u.x*v.y-u.y*v.x)
        if wide<=1:return way
        gap,most=(3,4) if room else (5,7.5);a,b=gap*_k()*v.length/wide,gap*_k()*u.length/wide
        less=min(1,most*_k()/(u*a+v*b).length);return cx*(1-2*min(.25,a*less)),cy*(1-2*min(.25,b*less))
    if onfloor:return (screen,*press(ways[0],True))
    def at(way):
        room=free((way[0]*1.5,way[1]*1.5));p=press(way,room)
        return (free(p),across(way),room),p if free(p) else way      # a part the learner put a little over this corner: another corner is better
    _,(x,y)=max((at(w) for w in ways if free(w)),key=lambda found:found[0],default=(None,press(ways[0],False)))
    return screen,x,y


def _draw_spots(ctx,step):
    """(screen, [1, 2, 3]): where to press, let go and click. Only 1 must lie on the face: 2 and 3 are the corners themselves."""
    screen,x,y=_draw_corners(ctx,step);fx,fy=math.copysign(1,-x),math.copysign(1,-y)
    return screen,[screen(x,y,-1),screen(fx,fy,-1),screen(fx,fy,1)]


def _draw_drag(ctx,step,lt):
    """Drawing a shape on a face: (pos, from, what to do now, the box around it all) of the hand. First from one corner of
    the base to the other, then up."""
    screen,(a0,a1,top)=_draw_spots(ctx,step)
    if None in (a0,a1,top):return None
    if (S.get('turn') or {}).get('phase')=='you':lt=min(1.,(time.monotonic()%4.2)/3.4)
    wide,high=min(1.,lt/.6),max(0.,(lt-.6)/.4);wide,high=(v*v*(3-2*v) for v in (wide,high))
    corners=[q for q in (screen(i,j,k) for i in (-1,1) for j in (-1,1) for k in (-1,1)) if q is not None]+[Vector(q) for q in S.get('draw_tags') or ()];pad=20*_k()
    x0,y0=min(q.x for q in corners)-pad,min(q.y for q in corners)-pad
    box=(x0,y0,max(q.x for q in corners)+pad-x0,max(q.y for q in corners)+pad-y0)
    return (a1.lerp(top,high),a1,'Let go, move up, click',box) if high>0 else (a0.lerp(a1,wide),a0,'Drag from corner to corner',box)


AHEAD=4      # so many numbers at a time: dozens at once say nothing


def _outline_asked():
    """(step, 'first' or 'line') while an outline is being drawn, by the learner or by the teacher; else None."""
    turn=S.get('turn') or {}
    if not S.get('lesson') or turn.get('first')==START or turn.get('ok_at'):return None
    if _performing():step=S['lesson']['steps'][turn['first']];key=turn['acts'][turn['act']]['need']
    elif turn:step=S['lesson']['steps'][turn['first']];key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None)
    else:p=engine.position(S['lesson'],S['elapsed']);step=p['step'];key=(_current_sub(p) or {}).get('key')
    return (step,key) if step.get('operator')==outline_drawing.OPERATOR and key in ('first','line') else None


def _outline_state():
    """The learner's lines as outline_drawing reads them, or None while a tool is at work. Reads only."""
    win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if obj is None or obj.type!='MESH' or _dragging():return None
    if obj.mode=='EDIT':
        import bmesh
        picked=[i for i,v in enumerate(bmesh.from_edit_mesh(obj.data).verts) if v.select]
    else:picked=[v.index for v in obj.data.vertices if v.select]
    verts,faces=_learner_points(obj)
    return {'verts':[tuple(v) for v in verts],'edges':_learner_edges(obj),'faces':len(faces),'picked':picked}


def _outline_next(step,key):
    """The corner the learner goes to now, counted from 0. While a tool is at work it stays the one from before."""
    points=outline_drawing.corners(step);state=_outline_state()
    if state:S['corners_at']=(step.get('id'),len(outline_drawing.reached(points,state['verts'],state['edges'])))
    at=S.get('corners_at') or (None,0)
    return max(0 if key=='first' else 1,min(len(points)-1,at[1] if at[0]==step.get('id') else 0))


def _outline_hand(project,step,key,lt):
    """(hand, from, what to do now): from the last corner to the next one, over and over while the learner draws."""
    points=outline_drawing.corners(step);n=len(points)
    if (S.get('turn') or {}).get('phase')=='you':k=_outline_next(step,key);t=min(1.,(time.monotonic()%2.6)/1.9)
    elif key=='first':k,t=0,lt
    else:k=min(n-1,1+int(lt*(n-1)));t=min(1.,(lt*(n-1)-(k-1))*1.25)
    S['outline_next']=k;a,b=project(points[max(0,k-1)]),project(points[k])
    if key=='first':a=project(step['frames'][1]['vertices'][0])
    return (a.lerp(b,min(1.,max(0.,(t-.25)/.75))),a,outline_drawing.says(key,k+1,t>.25)) if a is not None and b is not None else None


def _draw_outline_marks():
    """The outline to draw: a yellow line, and a number at each corner. The next one is filled. Draw-only."""
    asked=_outline_asked();ctx=bpy.context
    if not asked or ctx.region.type!='WINDOW':return
    step,key=asked;sub_key=_sub(step,key);a=step['args'];k=_k();fs=round(14*k);r=11*k
    spots=[location_3d_to_region_2d(ctx.region,ctx.region_data,Vector(p)+TEACHER.offset) for p in a['points']]
    if None in spots:return
    mine=(S.get('turn') or {}).get('phase')=='you';coming=_outline_next(step,key) if mine else 0 if key=='first' else max(1,S.get('outline_next') or 1);reached=coming if key=='line' else 0
    middle=sum(spots,Vector((0,0)))/len(spots);gpu.state.blend_set('ALPHA')
    try:
        line=[]
        for i,(p,q) in enumerate(zip(spots,spots[1:]+(spots[:1] if a['close'] else []))):
            if i+1<reached:continue          # drawn already: Blender's own line is there
            n=max(1,round((q-p).length/(9*k)));line+=[tuple(p.lerp(q,t/n)) for i in range(n) for t in (i,i+.55)]
        gpu.state.line_width_set(2*_dpi());_segments(line,FOCUS_YELLOW);gpu.state.line_width_set(1);taken=[];dots=[]
        # The next one always has room for its number. To take the point to the first corner, only that one counts, outside the outline.
        order=sorted(range(max(0,reached-1),len(spots)),key=lambda i:(i!=coming,i<reached,i)) if key=='line' else [0]
        for i in order:
            if any((spots[i]-o).length<12*k for o in dots):continue       # seen from far they would be one yellow lump
            p=spots[i];dots.append(p);_disc(p.x,p.y,5*k,INK);_disc(p.x,p.y,3.5*k,FOCUS_YELLOW)
        for i in order:
            p=spots[i]
            before,after=spots[i-1]-p,spots[(i+1)%len(spots)]-p;away=-(before.normalized()+after.normalized()) if key=='line' and min(before.length,after.length)>1 else p-middle
            away=away.normalized() if away.length>.05 else (Vector((-after.y,after.x)).normalized() if after.length else Vector((0,1)))
            c=p+away*(r+9*k)
            if i<reached or i>=coming+AHEAD or any((c-o).length<2*r for o in taken):continue
            taken.append(c);w=_measure(str(i+1),fs)
            _card(c.x-r,c.y-r,2*r,2*r,k,fill=FOCUS_YELLOW if i==coming else (1,1,1,1),radius=11,shadow=False,line=1.5);_font(c.x-w/2,c.y-fs*.36,str(i+1),fs,INK)
            if mine and i==coming:          # the key stays beside it: nobody has to remember it from corner to corner
                x=c.x+(r+4*k if away.x>=0 else -3*r-4*k);cap=sub_key['keycap'];_card(x,c.y-r,2*r,2*r,k,fill=(1,1,1,1),radius=4,shadow=False,line=1.5)
                _font(x+r-_measure(cap,fs)/2,c.y-fs*.36,cap,fs,INK);taken.append(Vector((x+r,c.y)))
    finally:gpu.state.line_width_set(1);gpu.state.blend_set('NONE')


def _draw_bar_value():
    """Under a setting in the tool's own bar: what to set it to, until it is set. Draw-only."""
    turn=S.get('turn') or {};ctx=bpy.context
    if turn.get('phase')!='you' or turn.get('ok_at') or turn.get('first')==START or ctx.region.type!='WINDOW':return
    key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None);sub=key and _sub(S['lesson']['steps'][turn['first']],key)
    if not sub or sub['check'].get('type')!='tool_setting':return
    bar=next((r for r in ctx.area.regions if r.type=='TOOL_HEADER' and r.width>1 and r.height>1),None)
    box,exact=_ui_place(ctx,bar,sub['anchor']) if bar else (None,False)
    if not exact:return
    k=_k();fs=round(14*k);text=f"Set to {sub['check']['value']}";w=_measure(text,fs)+16*k;h=24*k
    x=bar.x-ctx.region.x+box[0]+box[2]-w;y=bar.y-ctx.region.y-h-4*k;gpu.state.blend_set('ALPHA')
    try:_card(x,y,w,h,k,fill=FOCUS_YELLOW,radius=6,shadow=False,line=1.5);_font(x+8*k,y+h/2-fs*.36,text,fs,INK)
    finally:gpu.state.blend_set('NONE')


DRAW_MARKS=('1  Press here','2  Let go here','3  Click up here')


def _draw_drawing_marks():
    """The box Blender draws a shape in, with where to press, let go and click (user request 2026-12-28). A cylinder does
    not touch the corners of its box: dragged across the circle one sees, it comes out a third too small. Draw-only."""
    turn=S.get('turn') or {};ctx=bpy.context
    if not S.get('lesson') or ctx.region.type!='WINDOW' or turn.get('ok_at') or turn.get('first')==START:return
    if turn:index=turn['first'];asked=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None)
    else:
        p=engine.position(S['lesson'],S['elapsed']);index=p['index'];asked=(_current_sub(p) or {}).get('key') if p['stage']=='OPERATE' else None
    step=S['lesson']['steps'][index]
    if asked!='draw' or step.get('operator')!='object.primitive_draw' or isinstance(_focus_ui(),tuple):return      # first the tool
    screen,spots=_draw_spots(ctx,step);k=_k()
    box={c:screen(*c) for c in ((i,j,l) for i in (-1,1) for j in (-1,1) for l in (-1,1))}
    S['draw_tags']=[]
    if None in box.values() or None in spots:return
    base,rest=[],[]
    for a in box:
        for axis in range(3):
            if a[axis]>0:continue
            b=tuple(1 if n==axis else v for n,v in enumerate(a));p0,p1=box[a],box[b];n=max(1,round((p1-p0).length/(9*k)))
            line=rest if a[2]>0 or axis==2 else base
            line+=[tuple(p0.lerp(p1,t/n)) for i in range(n) for t in (i,i+.55)]
    middle=(spots[0]+spots[1])/2;fs=round(14*k);pad=7*k;taken=[];h=fs+2*pad
    left,bottom,right,top=_usable_window(ctx)
    gpu.state.blend_set('ALPHA')
    try:
        for lines,wide in ((rest,1.5),(base,3.)):
            if lines:gpu.state.line_width_set(wide*_dpi());_segments(lines,FOCUS_YELLOW)
        gpu.state.line_width_set(1)
        for spot in spots:_disc(spot.x,spot.y,7*k,INK);_disc(spot.x,spot.y,5*k,FOCUS_YELLOW)
        flat=(spots[2]-spots[1]).length<2.5*h;side=1 if spots[2].x>=spots[1].x else -1       # 2 and 3 are close together: one goes to each side
        for i,(spot,text) in enumerate(zip(spots,DRAW_MARKS)):
            w=_measure(text,fs)+2*pad;away=spot-middle;away=away.normalized() if away.length>1 else Vector((0,1))
            if flat and i:away=Vector((side if i==2 else -side,.6))
            x0=spot.x+away.x*16*k-(w if away.x<0 else 0);y0=spot.y+away.y*16*k-h/2
            x0=min(max(x0,left+8*k),right-w-8*k);y0=min(max(y0,bottom+8*k),top-h-8*k)
            while any(x0<a+c+4*k and a<x0+w+4*k and y0<b+h+4*k and b<y0+h+4*k for a,b,c in taken):y0+=h+5*k       # a flat shape: 3 stands above 2
            S['draw_tags']+=[(x0,y0),(x0+w,y0+h)];taken.append((x0,y0,w));_card(x0,y0,w,h,k,radius=7,shadow=False,line=1.5);_font(x0+pad,y0+pad+k,text,fs,INK)
    finally:gpu.state.line_width_set(1);gpu.state.blend_set('NONE')


def _axis_of(sub):
    """Which way the coloured handle of this action goes (0, 1, 2), or -1."""
    return 'XYZ'.index(sub['axis']) if sub.get('axis') else -1


def _face_scale_drag(ctx,step,sub):
    """On the learner's turn to scale a selected face: the hand on Blender's own coloured box, from where their face is
    now, over and over. Same answer as _handle_drag; None for anything else."""
    spec=sub.get('check') or {};middle=_learner_selection_world()
    if spec.get('type')!='axis_factor' or not S['lesson'].get('project') or (S.get('turn') or {}).get('phase')!='you' or middle is None:return None
    view=ctx.space_data.region_3d;screen=lambda q:location_3d_to_region_2d(ctx.region,view,q)
    i=int(spec['axis']);f=float(spec['value']);e=Vector((0,0,0));e[i]=1.
    c=screen(middle);side=screen(middle+view.view_rotation@Vector((1,0,0)))
    tip=screen(middle+e*_handle_px()/max(1e-6,(side-c).length)) if c is not None and side is not None else None
    if tip is None or (tip-c).length<3:return None
    lt=min(1.,(time.monotonic()%2.8)/2.);lt=lt*lt*(3-2*lt);colour=('red','green','blue')[i]
    return tip.lerp(c+(tip-c)*max(.3,min(2.6,f)),lt),tip,f'Drag the {colour} handle '+('toward the middle' if f<1 else 'outward'),AXIS_RGBA[i]


def _handle_drag(ctx,project,step,sub,lt):
    """The hand drags a Scale/Move gizmo handle along one axis (script review
    2026-12-10: drag roughly, not typed numbers): (pos, handle_pos, label,
    handle colour), or None when this action is not an axis drag."""
    spec=sub.get('check') or {}
    if spec.get('type') not in ('axis_factor','sel_axis_dim','axis_move','sel_axis_centre'):return None
    i=int(spec['axis']);frame=TEACHER.frame if (TEACHER.frame or {}).get('selected_faces') else step['frames'][0]
    if spec['type'] in ('sel_axis_dim','sel_axis_centre'):
        # The Boolean's cutter: added at the 3D cursor (origin), then moved axis by axis.
        c3=[0.,0.,0.]
        for s in _subs(step)[:_subs(step).index(sub)]:
            if s['check']['type']=='sel_axis_centre':c3[int(s['check']['axis'])]=float(s['check']['value'])
    else:c3=engine.selected_centroid(frame)
    lo,hi=getattr(TEACHER,'lesson_bounds',([0,0,0],[1,1,1]));span=max(h-l for l,h in zip(lo,hi)) or 1.
    e=[0.,0.,0.];e[i]=1.
    c=project(c3);a=project([c3[j]+e[j]*span*.3 for j in range(3)])
    if c is None or a is None:return None
    k=_k();d=a-c
    d=d.normalized() if d.length>3 else Vector((.8,.6))
    L=75*k;grab=c+d*L
    scale=spec['type'] in ('axis_factor','sel_axis_dim')
    if scale:
        f=float(spec['value']) if spec['type']=='axis_factor' else float(spec['value'])/2   # from Blender's 2 m cube
        goal=c+d*L*max(.25,min(3.,f))
        what=('reduce it along ' if f<1 else 'expand it along ')+"XYZ"[i]
    else:
        moved=float(spec['value'])-(c3[i] if spec['type']=='sel_axis_centre' else 0.)
        b=project([c3[j]+e[j]*moved for j in range(3)])
        off=(b-c) if b is not None else d*30*k
        if off.length<30*k:off=d*(30*k if moved>=0 else -30*k)
        goal=grab+off
        if spec.get('type')=='sel_axis_centre':
            what='toward the front' if i==1 and moved<0 else ('toward the back' if i==1 else 'up' if i==2 and moved>0 else 'into position')
        else:
            what={'X':'to the right','Y':'to the back','Z':'up'}["XYZ"[i]] if moved>=0 else {'X':'to the left','Y':'toward the front','Z':'down'}["XYZ"[i]]
    col=AXIS_RGBA[i];name='XYZ'[i]
    if lt<.25:pos=c+Vector((40*k,-40*k));pos=pos.lerp(grab,lt/.25)
    else:pos=grab.lerp(goal,min(1.,(lt-.25)/.6))
    return pos,grab,f'Drag the {"red" if i==0 else "green" if i==1 else "blue"} {"handle" if scale else "arrow"} ({name}) · {what}',col


def _disc(x,y,r,color):
    return blender_draw.disc(x,y,r,color)



def _loop_hover(ctx,project,step):
    """Screen ends of the side edge the teacher points at for Loop Cut: the
    highest of the edges the loop crosses, nearest the viewer. None if unknown."""
    sel=step.get('select')
    eo=sel.get('edges_on') if isinstance(sel,dict) else None
    if not eo:return None
    eye=ctx.space_data.region_3d.view_matrix.inverted().translation
    def rank(e):
        m=[(e[0][j]+e[1][j])/2 for j in range(3)]
        return (round(m[2],4),-(Vector(_reference_point(m))-eye).length)
    a,b=max(eo,key=rank)
    pa,pb=project(a),project(b)
    return (pa,pb) if pa is not None and pb is not None else None


# The teacher hand's label while a transform runs; any other transform shows its tool name.
GESTURE_LABELS={'transform.translate':'Drag / move','transform.rotate':'Drag / rotate','transform.resize':'Drag / scale',
                'transform.shrink_fatten':'Alt+S / push out','mesh.duplicate_move':'Shift+D / move copy'}
def _draw_teacher_gesture():
    """Illustrative teacher cursor, grounded in native selected geometry.

    No OS cursor movement, clicks, or keyboard events are sent. The learner
    can work independently while the reference shows select/drag/confirm.
    """
    _lesson_mm()
    if _starting():return
    if not S['playing'] or not S['lesson'] or S.get('overview_active') or S.get('chapter_intro') or not getattr(TEACHER,'frame',None):return
    if _hands_off():return
    if _performing():_draw_act();return
    if (S.get('turn') or {}).get('alone') and S['turn']['phase']=='show':return        # the view is still on its way to what is new
    try:
        if _drag_hint():return     # the learner's turn to drag: the looping arrow replaces the teacher's hand
    except Exception:pass
    ctx=bpy.context;region=ctx.region
    p=engine.position(S['lesson'],S['elapsed']);step=p['step'];stage=p['stage']
    if not S.get('turn') and stage in ('OPERATE','PARAMETER') and _subs(step) and all((p['index'],s['key']) in (S.get('held_points') or ()) for s in _subs(step)):return       # done: nothing more to point at
    fix=(S.get('turn') or {}).get('fix')
    if stage not in ('TOOL','SELECT','OPERATE','PARAMETER') or fix and not fix.get('place') and fix['key']!='more':return      # the card says what to put right first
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
    frac=p['fraction'];label='';click=False;key=None;handle=None;pick_hole=None;in_properties=aside=False;pull=whole=None
    phase,pt=_gesture_phase(p)
    rest=start+Vector((34,-30))
    drag_from=start
    # The hand goes to the real control and clicks it, no key caps (script
    # review 2026-12-10, replacing "no cursor trip to the toolbar").
    turn=S.get('turn') or {};looking=_looking()
    need=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None) if turn.get('phase')=='you' else None
    if looking:
        # The hand turns the view the way that brings the face to the front.
        eye=tuple(ctx.space_data.region_3d.view_rotation@Vector((0,0,1)))
        way=Vector(camera.turning_drag(camera.facing(first) or eye,eye))
        drag_from=start-way*60*_k();pos=drag_from+way*130*_k()*min(1.,(time.monotonic()*.6)%1.*1.3)
    elif need=='selectmode' and phase!='SELECTMODE':
        mode=blender_look.select_mode(step.get('select'))
        pos=_control_point(ctx,'selectmode',mode) or rest;click=True;label=blender_look.SELECT_LABELS[mode]+' select'
    elif need=='select' and phase in ('TOOL','TOOLPICK','WAIT'):       # not the tool before the face is picked
        pos=targets[-1];click=True;label=_action_text(step,'select')
    elif need=='mode' and phase!='MODE':
        pos=_control_point(ctx,'mode') or rest;click=True;label='Choose '+('Object Mode' if _object_step(step) else 'Edit Mode')
    elif phase=='MODE':
        pos,click=_toward(rest,_control_point(ctx,'mode'),pt);label='Object Mode' if _object_step(step) else 'Edit Mode'
    elif phase in ('TOOL','TOOLPICK'):
        tid=teacher.TOOL_IDS.get(step.get('operator'))
        goal=_control_point(ctx,('tool',tid)) if tid else None
        pos,click=_toward(targets[-1] if phase=='TOOLPICK' else rest,goal,pt);label=_tool_name(p['index']) or 'Tool'
        if (S.get('turn') or {}).get('phase')=='you':label=f'Click the {label} tool'
    elif phase=='WAIT':
        pos=rest;click=False;label=''
    elif phase=='SELECTMODE':
        mode=TEACHER.select_mode
        pos,click=_toward(rest,_control_point(ctx,'selectmode',mode),pt);label=blender_look.SELECT_LABELS[mode]+' select'
    elif stage=='SELECT':
        t=min(.9999,pt)
        index=min(len(targets)-1,int(t*len(targets)))
        segment=t*len(targets)-index
        origin=targets[index-1] if index else rest
        pos=origin.lerp(targets[index],min(1.,segment*1.8))
        click=segment>=.55
        label='Click the '+(outline.plain(step.get('part')).lower() or 'part') if _object_step(step) else 'Select '+('edge' if first.get('selected_edges') and not first.get('selected_faces') else 'face / region')
        if step['operator'] in blender_look.HOVER_OPERATORS:
            pos=rest.lerp(targets[0],min(1.,t*1.8));click=False;label='Hover a side edge'
    elif stage=='OPERATE':
        t=max(0.,min(1.,(frac-.32)/(.79-.32)))
        op=step['operator'];args=step.get('args',{})
        pos=start.lerp(end if end is not None else start,t)
        sub=_current_sub(p);use=None
        if sub and sub['key']=='use':
            # Using the tool (op_actions._tool_use): the drag below, on this action's own time.
            t=op_actions.part_of(_subs(step),t)[1];use=sub;sub=None
        if sub:
            # One UI action of the operation at a time (op_actions), with the mouse.
            lt=op_actions.part_of(_subs(step),t)[1]
            label=sub['label'];key=None
            # The teacher's Adjust panel is drawn in Edit Mode only (2026-12-21:
            # in Object Mode the hand went to an empty corner).
            panel=_redo_rect(ctx,p) if sub.get('fields') and _shown_modes(p)[0]=='EDIT' else None
            drag=_face_scale_drag(ctx,step,sub) or _handle_drag(ctx,project,step,sub,lt);part_drag=_part_drag(ctx,project,step,sub,lt)
            pick=(fix or {}).get('place') or _pick_place(step,sub['key'])
            if fix and fix['key']!='more':label=fix['title']
            if _put_down(S.get('turn') or {}):
                pos=_control_point(ctx,_focus_ui()) or rest;drag_from=pos;label=PUT_DOWN
            elif pick:
                # The part to click (2026-12-21: the hand stayed on the current part).
                q=project(_place_centre(pick))
                edge=_edge_point(region.width,region.height,q,48*_k()) if q is not None else None
                if edge and edge[1]:
                    # Off screen (2026-12-21, H-Quad step 469): the hand waits at
                    # the view's edge and an arrow points the way to the part.
                    pos,_=_toward(rest,edge[0],lt);drag_from=edge[0]-edge[2]*70*_k()
                    label=label+' · this way'
                else:
                    free=_part_spot(pick,_goal_box(step) if sub['key']=='hide_part' else None) if (S.get('turn') or {}).get('phase')=='you' and sub['key']!='show_parts' else None      # where no other part is in front of it
                    pos,_=_toward(rest,free[1] if free and free[1] is not None else q,lt);drag_from=pos
                    pick_hole=_screen_box(project,_place_corners(pick))
            elif sub['key'] in MODIFIER_KEYS:
                # The real button in the Properties editor; the hand crosses into it (_draw_properties).
                goal=_properties_goal(sub);pos=rest;in_properties=goal is not None
                if goal:
                    hand=_hand();now=time.monotonic();aside=turn.get('phase')!='you' or not _hand_helps(turn,now)      # not needed yet: it waits beside the card
                    if turn.get('phase')=='you':hand.aim(_hand_rest() if aside else goal,now)
                    pos=Vector(hand.at(now))-Vector((region.x,region.y))
                elif ctx.screen.show_fullscreen:label='Press Ctrl+Space to bring the side panels back'
                drag_from=pos
            elif sub['key']=='part_place' and ((S.get('turn') or {}).get('phase')=='you' or op=='object.primitive_draw') and _shape_spec(p['index']) and not _panel_ask(ctx):return      # its small panel opens in a moment: nothing to point at yet
            elif sub['key']=='part_place' and _panel_ask(ctx):
                # One box at a time in Blender's small panel. It covers this view, so the hand is drawn there too (_draw_real_ui).
                ask=_panel_ask(ctx);hud=ask['region'];bx,by,bw,bh=ask['box'];label=ask['text']
                pos=Vector((hud.x-region.x+bx+bw*.72,hud.y-region.y+by+bh*.4));drag_from=pos;whole=(hud.x-region.x,hud.y-region.y,hud.width,hud.height)
            elif sub.get('fields') and sub.get('keycap')=='N' and not panel:
                pos,_=_toward(rest,_sidebar_point(ctx),lt);drag_from=pos     # Sidebar (N) ▸ Item
            elif panel:pos=Vector((panel[0]+panel[2]*.75,panel[1]+panel[3]*.45));drag_from=pos
            elif sub['check']['type']=='tool':
                pos,_=_toward(rest,_control_point(ctx,('tool',sub['check']['id'])),lt);drag_from=pos     # a click: no drag arrow
            elif sub['key'] in ('add','boolean','spin') or sub['anchor']=='Object' or sub['anchor']=='Mesh' and sub['check']['type']=='outline':
                pos,_=_toward(rest,_control_point(ctx,sub['anchor'] if sub['anchor']=='Object' else {'add':'add','spin':'Mesh'}.get(sub['key'],'Face')),lt);drag_from=pos
            elif sub['check']['type']=='outline' and sub['key'] in ('first','line'):
                found=_outline_hand(project,step,sub['key'],lt)
                if not found:return
                pos,drag_from,label=found
            elif drag:pos,drag_from,label,handle=drag
            elif (S.get('turn') or {}).get('phase')=='you' and _part_tool(step,sub) and _focus_ui()==('tool',_part_tool(step,sub)):
                goal=_control_point(ctx,_focus_ui());pos=goal or rest;drag_from=pos     # one click at a time: first the tool
                label=f"Hold this button  ▸  {sub['hand'].split('▸')[0].strip()[:-5]}" if sub['key']=='draw' else 'Click the '+sub['hand'].split('▸')[0].strip()     # it is in the button's own list
            elif sub['key']=='draw':
                found=_draw_drag(ctx,step,lt)
                if not found:return
                pos,drag_from,label,whole=found
            elif part_drag:
                pos,drag_from,handle=part_drag;end_=_part_drag(ctx,project,step,sub,1.,True)[0];r=24*_k()
                pull=(min(drag_from.x,end_.x)-r,min(drag_from.y,end_.y)-r,abs(end_.x-drag_from.x)+2*r,abs(end_.y-drag_from.y)+2*r)
                around=[q for q in (location_3d_to_region_2d(region,ctx.space_data.region_3d,v) for v in _mine_now(S.get('turn') or {})) if q is not None]
                if around and sub['key'].startswith('obj_rotate'):          # the rings too
                    mid=sum(around,Vector((0,0)))/len(around);reach=1.3*_handle_px();around+=[mid-Vector((reach,reach)),mid+Vector((reach,reach))]
                if around:
                    x0,y0=min(pull[0],*(q.x for q in around)),min(pull[1],*(q.y for q in around))
                    whole=(x0,y0,max(pull[0]+pull[2],*(q.x for q in around))-x0,max(pull[1]+pull[3],*(q.y for q in around))-y0)
                if (S.get('turn') or {}).get('phase')=='you' and handle:label=sub['hand'].split('▸')[1].strip();label=label[:1].upper()+label[1:]
            elif sub['key']=='duplicate':pos=rest;drag_from=pos
            else:pos=start
        elif op=='mesh.extrude_region_move':
            pos,drag_from=_tool_drag(ctx,project,step,t) or (pos,drag_from)
            label='Drag / extrude  '+blender_look._len(args['distance'],'g')
        elif op=='mesh.bevel':
            pos,drag_from=_tool_drag(ctx,project,step,t) or (targets[0]+Vector((t*35,-t*25)),drag_from);label='Drag / bevel  '+blender_look._len(args.get('offset',0),'g')
        elif op=='mesh.inset':
            pos,drag_from=_tool_drag(ctx,project,step,t) or (pos,drag_from)
            label='Drag / inset  '+blender_look._len(args.get('thickness',0),'g')
        elif op.startswith('transform.') or op=='mesh.duplicate_move':
            if end is None or (end-start).length<3:pos=start+Vector((t*40,-t*25))
            label=GESTURE_LABELS.get(op,step.get('tool') or 'Drag')
        elif op=='mesh.loopcut_slide':
            # The hand points at a side edge (the yellow line appears), then
            # clicks and slides along that edge to the cut's place (2026-12-10).
            pos=start.lerp(end if end is not None else start,t)
            label='Slide / loop cut  '+format(float(args['factor'])*t,'.2f')
            ring=_loop_hover(ctx,project,step)
            if ring:
                pa,pb=ring;mid=pa.lerp(pb,.5);goal=pa.lerp(pb,float(args.get('factor',.5)))
                pos=rest.lerp(mid,min(1.,t/.35)) if t<.35 else mid.lerp(goal,min(1.,(t-.35)/.5))
                drag_from=mid
        elif op=='mesh.intersect_boolean':
            # First the cutter cube is added at its place, then the cut.
            cutter=project(engine.selected_centroid(TEACHER.frame)) if TEACHER.frame.get('selected_faces') else None
            if t<blender_look.BOOLEAN_CUTTER_SPLIT and 'cutter_size' in args:
                # Only the shorthand Boolean adds its own cutter cube here.
                pos=start.lerp(cutter or start,min(1.,t*3));key='Shift+A';label='Add Cube'
            else:
                pos=cutter or end or start;label='Face ▸ Intersect (Boolean)'
        else:label='Execute '+step.get('tool','operation')
        if use:label=use['label']
        # One thing at a time while the teacher does it (user request 2026-12-24);
        # on the learner's turn the whole line stays, so no key is lost.
        if (S.get('turn') or {}).get('phase')!='you':label=_cue(p['index'],label,lt if sub else t)
        click=True
    else:
        pos=end if end is not None else start;label='Confirm';click=True
    if phase=='MODE' and turn.get('phase')=='you' and not looking:label='Choose '+label
    if need=='selectmode' and not looking:label='Click '+label
    if looking:label,key,click='Turn the view  ▸  hold the mouse wheel and drag',None,False
    if turn.get('phase')=='you' and turn.get('acts') and not in_properties:
        now=time.monotonic();hand=_hand()
        if not _hand_helps(turn,now):
            hand.aim(_hand_rest(),now);pos=Vector(hand.at(now))-Vector((region.x,region.y));drag_from=pos;label='';click=False;turn.pop('came',None)
        else:       # its goal may move, so it goes along with it
            since,from_=turn.setdefault('came',(now,hand.at(now)));there=(pos.x+region.x,pos.y+region.y);takes=max(.01,performing.seconds(math.dist(from_,there)))
            if now-since<takes:pos=Vector(performing.along(from_,there,(now-since)/takes))-Vector((region.x,region.y));drag_from=pos;label='';click=False
    if in_properties and (aside or not _hand().there(time.monotonic())):label='';click=False      # it speaks once it is there
    x,y=pos
    if in_properties:
        S['properties_hand']=(x+region.x,y+region.y,time.monotonic())
        if x>region.width-12 or not 12<y<region.height-12:return      # over there, with its caption
    if not (12<x<region.width-12 and 12<y<region.height-12):return
    gpu.state.blend_set('ALPHA')
    try:
        col=TEACHER_HAND;k=_k()
        if pick_hole:
            # The part being clicked stands out: the rest of the view dims a
            # little and a ring frames it (user request 2026-12-21). Draw-only.
            if turn.get('phase')!='you':_dim_except(region.width,region.height,pick_hole,PICK_DIM)     # on the learner's turn all stays bright
            _ring(*pick_hole,_dpi())
            gpu.state.blend_set('ALPHA')
        if (stage=='OPERATE' or looking) and (pos-drag_from).length>2:
            _arrow(drag_from.x,drag_from.y,x,y,k*.6,(col[0],col[1],col[2],.75))
        if handle:_disc(drag_from.x,drag_from.y,7*k,handle)      # the gizmo handle being dragged
        if click:
            rr=(24+5*math.sin(time.monotonic()*7))*k
            for j in range(4):
                _segments([(x+(rr+j*k)*math.cos(i*math.tau/40),y+(rr+j*k)*math.sin(i*math.tau/40)) for i in range(41)],col)
        # The hand and what it says share the teacher's colour, apart from Blender's own white and grey.
        _cursor(x,y,2.2*k,(1,1,1,1),TEACHER_HAND)
        if not in_properties and not (turn.get('acts') and turn.get('phase')=='you' and not _hand_helps(turn,time.monotonic())):_hand().put((x+region.x,y+region.y))
        if not label:return
        size=round(20*k);kw=_keycap_width(key,k) if key else 0
        # Clear of the EXCAMPLE panel (H-Quad 2026-12-21: "Modifier panel ▸ …"
        # ran behind it); a caption too long for the free view is shortened.
        free=max(200*k,_free_right(ctx));extra=28*k+(kw+10*k if key else 0)
        # The task being completed leads; what the hand presses is the small line
        # under it (user request 2026-12-24).
        aside=_current_sub(p) or {}
        task=aside['title'] if aside.get('key') in hiding.KEYS and not fix else _task_name(p['index']) if stage=='OPERATE' or label.startswith('Click the ') else ''
        if task:S['hand_says']=(task,time.monotonic())
        head=_fit_text(task,size,free-20-28*k);small=round(15*k) if task else size
        if task and step['operator'] in op_actions.MOVING and _step_do(p['index']) and op_actions.is_typing(label):
            # Sized or placed by eye: how to do it with the mouse. Sizes and keys show once the card's bottom line is open;
            # settings that must be typed (a modifier's numbers) always show.
            label=(_current_sub(p) or {}).get('hand') or _step_label(p['index'])
        label=_fit_text(label,small,free-20-extra)
        lw=min(free-20,max(_measure(label,small)+extra,_measure(head,size)+28*k if task else 0));lh=(68 if task else 44)*k
        top=_visible_top(ctx)            # below Blender's bars, which are drawn over it
        lx=max(8,min(free-lw-8,x+44*k));ly=max(8,min(top-lh-8,y-90*k))
        if y<260*k:ly=min(top-lh-8,y+60*k)      # low on screen (the Adjust panel): above, clear of the turn card
        near=lambda box:box and _beside(box,lw,lh,free,top,S.get('turn_card_rect'),k)
        lx,ly=near(whole) or near(pull) or _clear_of(S.get('turn_card_rect'),lx,ly,lw,lh,region.width,top,10*k)
        _card(lx,ly,lw,lh,k,fill=TEACHER_HAND,border=(1,1,1,1),radius=16,line=2)
        if key:_keycap(lx+8*k,ly+6*k,key,click,k)
        _font(lx+14*k+(kw+10*k if key else 0),ly+13*k if task else ly+(lh-size)/2+3*k,label,small,(.90,.86,1.,1.) if task else (1,1,1,1))
        if task:_font(lx+14*k,ly+lh-size-11*k,head,size,(1,1,1,1))
    finally:gpu.state.blend_set('NONE')


def _task_name(index):
    """The small task this step belongs to ('Model the base plate'): its section
    in the outline, else the step's own name. A section that makes several parts names none of them,
    so there the step's own name leads, as on the card."""
    lesson=S['lesson'];step=lesson['steps'][index];decision=engine.design_decisions(lesson)[engine.decision_index(lesson,index)]
    section=next((x for x in decision.get('sections') or () if step.get('id') in (x.get('step_ids') or ())),None)
    ids=(section or {}).get('step_ids') or ();parts={s.get('part') for s in lesson['steps'] if s.get('id') in ids}
    return (str((section or {}).get('title') or '').strip() if len(parts)<2 else '') or _step_label(index)


def _cue(index,label,progress):
    """What the teacher's hand is doing right now, from the action's full label."""
    now=time.monotonic();cue=S.get('cue')
    if not cue or cue[0]!=(index,label):cue=S['cue']=((index,label),now)
    held=not _free() and _practice_level() in adapt.FINE_LEVELS     # a hold follows: there is time for every part
    return op_actions.cue_now(label,now-cue[1],0. if held else progress)


MODIFIER_KEYS=('mod_add','mod_set','mod_apply')


def _edge_point(w,h,q,margin):
    """(point, off_screen, unit direction): q itself when it lies inside the
    view, else where the line from the view's centre to q meets the view's
    inset edge."""
    c=Vector((w/2,h/2));d=Vector((q.x,q.y))-c
    hw,hh=max(1.,w/2-margin),max(1.,h/2-margin)
    if abs(d.x)<=hw and abs(d.y)<=hh:return Vector((q.x,q.y)),False,Vector((0.,0.))
    s=min(hw/abs(d.x) if d.x else math.inf,hh/abs(d.y) if d.y else math.inf)
    return c+d*s,True,d.normalized()


def _place_centre(place):
    """Middle of a part's box (scene coordinates) from a check's place."""
    return [(a+b)/2 for a,b in zip(place['lo'],place['hi'])]


PICK_DIM=(0.,0.,0.,.32)


def _screen_box(project,points,pad=None):
    """(x, y, w, h) around the projected points in region pixels, or None."""
    xy=[q for q in (project(c) for c in points) if q is not None]
    if not xy:return None
    pad=24*_k() if pad is None else pad
    x0=min(q.x for q in xy)-pad;y0=min(q.y for q in xy)-pad
    return (x0,y0,max(q.x for q in xy)+pad-x0,max(q.y for q in xy)+pad-y0)


def _place_corners(place):
    lo,hi=place['lo'],place['hi']
    return [[x,y,z] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]


def _goal_box(step):
    """Where the step's own part goes, as a place."""
    vs=step['frames'][-1]['vertices'];return {'lo':[min(v[i] for v in vs) for i in range(3)],'hi':[max(v[i] for v in vs) for i in range(3)]}


def _pick_place(step,key):
    """The place of the part a pick action clicks, or None."""
    sub=_sub(step,key) if key else None
    spec=(sub or {}).get('check') or {}
    if spec.get('type')=='obj_picked':return next((p for p in [*spec['pieces'],spec['place']] if not _selected_there(p)),spec['place'])       # one of a set: the next one
    return spec.get('place') if spec.get('type') in ('obj_pick','obj_hidden','obj_shown','obj_put_away') else None


def _selected_there(place):
    """Is the learner's part at this place selected? Read-only."""
    win,_,_=_learner_window()
    return bool(win) and any(it[0].select_get(view_layer=win.view_layer) for it in _there(place))


def _properties_area():
    """The Properties editor in the learner's window (where modifiers live), or None. Read-only."""
    win,_,_=_learner_window()
    return next((a for a in win.screen.areas if a.type=='PROPERTIES' and a.width>1 and a.height>1),None) if win else None


def _next_setting(modifiers,spec):
    """(index, name) of the first taught setting the learner's modifier does not have yet, or None."""
    want=spec.get('settings') or {}
    fits=[i for i,m in enumerate(modifiers) if (not spec.get('modifier') or m.type==spec['modifier']) and all(hasattr(m,k) for k in want)]
    if not fits or not want:return None
    want=cutting.settings(modifiers[fits[-1]].type,want)
    missing=[k for k in want if not _setting_matches(modifiers[fits[-1]],spec,k,want[k])]
    return fits[-1],(missing or list(spec['settings']))[0]


def _properties_place(sub):
    """(area, region, (x, y, w, h) in region pixels) of the button in the Properties editor for a
    modifier action: the wrench tab while another tab is open, then "Add Modifier" or the setting.
    The whole list of modifiers where the row is not known. Read-only: the tab stays the learner's."""
    area=_properties_area()
    if area is None:return None
    space=area.spaces.active;tabs=[]
    try:space.context=''                 # refused, and the refusal names the tabs shown now
    except TypeError as exc:tabs=properties_guide.tabs_from_error(exc)
    ui=bpy.context.preferences.system;unit=properties_guide.unit(ui.ui_scale,ui.pixel_size)
    kind='WINDOW' if space.context=='MODIFIER' else 'NAVIGATION_BAR'
    region=next((r for r in area.regions if r.type==kind and r.width>1 and r.height>1),None)
    if region is None:return None
    k=_dpi();found=across=None;whole=(3*k,3*k,region.width-6*k,region.height-6*k)
    if kind=='NAVIGATION_BAR':found=properties_guide.tab(tabs)
    elif sub['key']=='mod_add' or _missing_modifier(sub):found=properties_guide.ADD
    else:
        whole=(3*k,3*k,region.width-6*k,max(1.,region.height-properties_guide.STACK*unit))
        win,_,_=_learner_window();obj=win.view_layer.objects.active
        ask=_setting_ask(sub) if obj and sub['key']=='mod_set' else None
        if ask:
            found=properties_guide.setting([(m.type,m.show_expanded) for m in obj.modifiers],ask['index'],ask['row'],S.get('offsets_open',()),(ui.ui_scale,ui.pixel_size))
            if ask['at']:
                middle,half=(v*unit for v in properties_guide.ARROW) if ask['at']=='arrow' else (v*unit for v in properties_guide.HEAD) if ask['at']=='head' else (v*region.width for v in ask['at'])
                if ask['at'] in ('arrow','head'):half*=1.5
                across=(middle-half,2*half)
    if found:
        y=region.view2d.view_to_region(0,-(found[0]+found[1])*unit,clip=False)[1]
        if 0<=y and y+found[1]*unit<=region.height:
            x,w=across or (3*k,region.width-6*k);return area,region,(x,y,w,found[1]*unit)
        if kind=='WINDOW':               # scrolled away: the hand waits at the edge it is behind
            high=min(region.height*.3,5*unit);return area,region,(3*k,3*k if y<0 else region.height-high-3*k,region.width-6*k,high),'down' if y<0 else 'up'
    return area,region,whole             # not known


def _missing_modifier(sub):
    """'Add Modifier  ▸  Generate  ▸  Boolean' when a setting is asked for and the learner's part has no such modifier: they
    skipped the step that adds it. Else ''. Read-only."""
    win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if sub['key']!='mod_set' or obj is None or _next_setting(obj.modifiers,sub['check']):return ''
    steps=S['lesson']['steps'];turn=S.get('turn') or {};now=steps[turn['first']] if turn.get('first',START)!=START else {}
    kind=next((s['args'].get('type') for s in reversed(steps[:turn.get('first',0)]) if s['operator']=='object.modifier_add'
               and s.get('object')==now.get('object') and s['args'].get('name')==(now.get('args') or {}).get('name')),None)
    if kind not in op_actions.MODIFIER_INFO:return ''
    name,group=op_actions.MODIFIER_INFO[kind][:2];return f'Add Modifier  ▸  {group}  ▸  {name}'


def _properties_text(sub,place):
    """The one click to make now in the Properties editor."""
    if place[1].type=='NAVIGATION_BAR':return 'Open the wrench tab'
    if len(place)>3:return f'Scroll {place[3]} in this list'
    if sub['key']=='mod_add':return 'Click '+sub['label'].split('  ▸  ')[2]
    if _missing_modifier(sub):return _missing_modifier(sub)
    ask=_setting_ask(sub) if sub['key']=='mod_set' else None
    return ask['text'] if ask else sub['label'].split('  ▸  ',1)[-1]


def _setting_ask(sub):
    """The next click in the modifier's settings: {'index', 'row' (properties_guide), 'at' (middle and half width as
    shares of the editor's width, 'arrow', 'head', or None for the whole row), 'text'}, or None."""
    win,_,_=_learner_window();obj=win.view_layer.objects.active;row=_next_setting(obj.modifiers,sub['check']) if obj else None
    if row is None:return None
    index,key=row;taught=sub['check']['settings'];mod=obj.modifiers[index]
    if key not in taught:       # what the teacher left as Blender has it, and the learner changed
        return {'index':index,'row':key,'at':performing.OPERATION_AT.get(cutting.settings(mod.type,taught)[key]) if mod.show_expanded else 'head','text':'Choose '+cutting.settings(mod.type,taught)[key].title() if mod.show_expanded else 'Open the small arrow'}
    want=taught[key];name,value=sub['fields'][list(taught).index(key)]
    ask={'index':index,'row':key,'at':None,'text':f'Click the {name} box' if isinstance(want,dict) else f'{name}  ▸  {value}'}
    if not obj.modifiers[index].show_expanded:return dict(ask,at='head',text='Open the small arrow')
    if isinstance(want,bool):return dict(ask,text=('Tick ' if want else 'Untick ')+name)
    if key not in ('use_axis','constant_offset_displace'):return ask
    have=list(getattr(obj.modifiers[index],key));axis=next((i for i,(h,w) in enumerate(zip(have,want)) if abs(h-w)>1e-3*max(1.,abs(w))),0)
    if key=='use_axis':return dict(ask,at=properties_guide.LETTERS[axis],text=f"{name}  ▸  {'XYZ'[axis]}{'' if want[axis] else ' off'}")
    if index not in S.get('offsets_open',()):return dict(ask,row='use_constant_offset',at='arrow',text='Open the small arrow')
    number,_,unit=value.partition(' ') if ', ' not in value else (value.split(', ')[axis].split(' ')[0],'',value.rpartition(' ')[2] if value[-1].isalpha() else '')
    return dict(ask,row='constant_offset_'+'xyz'[axis],text=f"Distance {'XYZ'[axis]}  ▸  {number} {unit}".rstrip())


def _see_offsets_open(region,modifiers):
    """Which Arrays have their "Constant Offset" open: Blender tells no script, so the small arrow is read from the
    editor as just drawn. Nothing is changed."""
    ui=bpy.context.preferences.system;unit=properties_guide.unit(ui.ui_scale,ui.pixel_size);opened=set()
    stack=[(m.type,m.show_expanded) for m in modifiers];middle,half=(v*unit for v in properties_guide.ARROW)
    for i,(kind,shown) in enumerate(stack):
        place=properties_guide.setting(stack,i,'use_constant_offset',opened,(ui.ui_scale,ui.pixel_size)) if kind=='ARRAY' and shown else None
        if not place:continue
        y=region.view2d.view_to_region(0,-(place[0]+place[1]/2)*unit,clip=False)[1];n=round(2*half)
        x0,y0=round(middle-half),round(y-half)
        if y0<0 or y0+n>region.height:
            if i in S.get('offsets_open',()):opened.add(i)       # scrolled away: as last seen
            continue
        ox,oy=gpu.state.viewport_get()[:2]
        data=gpu.state.active_framebuffer_get().read_color(x0+ox,y0+oy,n,n,4,0,'FLOAT');data.dimensions=n*n*4
        if properties_guide.is_open([[sum(data[(r*n+c)*4+j] for j in range(3))/3 for c in range(n)] for r in range(n)]):opened.add(i)
    S['offsets_open']=opened


def _there(place):
    """The learner's part at this place of the lesson, and any other exactly as near: two holes side by side are both
    'about there', but only one of them is meant. Read-only."""
    off=lambda it:float(abs(it[2]-place['lo']).sum()+abs(it[3]-place['hi']).sum())
    near=[(off(it),it) for it in _scene_parts() if _same_place(it,place)];best=min((d for d,_ in near),default=0.)
    return [it for d,it in near if d<=best+1e-4*_model_span()]


def _own_name(sub,setting=None):
    """What the learner's own list calls the part that this modifier setting has to pick ("Cylinder.004"), found by where
    it is; None when nothing is to be picked now. The lesson's name for it is not in that list. Read-only."""
    check=sub['check'];want=(check.get('settings') or {}).get(setting)
    place=(check.get('parts') or {}).get(want['part']) if isinstance(want,dict) else None
    if place is None:return None
    now=time.monotonic();seen=S.get('own_name')
    if not seen or seen[0]!=(want['part'],setting) or now-seen[1]>1.:
        found=_there(place);seen=S['own_name']=((want['part'],setting),now,found[0][0].name if found else None)
    return seen[2]


def _pick_line(turn):
    """The card's line for what to choose from Blender's menu or list: once open, it hides the hand's caption."""
    if _put_down(turn):return PUT_DOWN+' first'
    sub=_properties_turn();win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    place=sub and _properties_place(sub)
    if place and len(place)>3:return f'Scroll {place[3]} in the list on the right'
    if sub and (place is None or place[1].type!='WINDOW'):return ''      # the hand is still on the way there
    if sub and sub['key']=='mod_add':return 'Then choose  '+'  ▸  '.join(sub['label'].split('  ▸  ')[3:])
    key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None) if turn.get('phase')=='you' else None
    menu=_sub(S['lesson']['steps'][turn['first']],key) if key and not sub else None
    if menu and menu['label'].split('  ▸  ')[0] in ('Add','Object') and '  ▸  ' in menu['label']:return 'Choose  '+'  ▸  '.join(menu['label'].split('  ▸  ')[1:])
    row=_next_setting(obj.modifiers,sub['check']) if obj and sub and sub['key']=='mod_set' else None
    name=row and _own_name(sub,row[1])
    ask=name and _setting_ask(sub)
    return f"Then choose  {name}{cutting.which(S['lesson']['steps'],turn['first'])}" if ask and ask['at'] is None else ''


def _click_line(turn):
    """What the voice says while a modifier is added or its piece is chosen: the click the hand is at and what to choose
    then, as on the card. '' for any other action."""
    sub=_properties_turn();place=sub and _properties_place(sub)
    if not place or turn.get('fix') or sub['key']!='mod_add' and not any(isinstance(v,dict) for v in sub['check'].get('settings',{}).values()):return ''
    words=lambda text:re.sub(r'\s+▸\s+',', then ',re.sub(r' +',' ',text))+'.';then=_pick_line(turn) if len(place)<4 else ''
    return words(_properties_text(sub,place))+(' '+words(then) if then else '')


def _properties_goal(sub):
    """Window point of that button, or None without a Properties editor."""
    place=_properties_place(sub)
    if place is None:return None
    _,region,(x,y,w,h)=place[:3]
    return Vector((region.x+x+w*.5,region.y+y+(h*.45 if h<region.height*.5 else h*.8)))


def _in_the_list(seconds=1.):
    """The learner is to click a name in Blender's list of parts (one more redraw clears its frame)."""
    return time.monotonic()-S.get('list_at',-9.)<seconds


def _draw_list():
    """A yellow frame around the learner's list of parts while a name there is to be clicked. Draw-only."""
    ctx=bpy.context
    if _performing() and S['turn']['phase']=='result' and ctx.area==_list_area():_draw_act()
    if not _in_the_list() or _hands_off() or not S.get('studio_player') or ctx.window is None or ctx.window.as_pointer()!=S['window_id']:return
    k=_dpi();gpu.state.blend_set('ALPHA')
    try:_draw_focus_frame((2*k,2*k,ctx.region.width-4*k,ctx.region.height-4*k),FOCUS_YELLOW)
    finally:gpu.state.blend_set('NONE')


def _hand():
    """The teacher's one hand (performing.Hand), in window pixels."""
    if not isinstance(S.get('hand'),performing.Hand):S['hand']=performing.Hand()
    if S['hand'].goal is None:S['hand'].put(_hand_rest())
    return S['hand']


def _hand_rest():
    """Beside the learner's card, out of the way."""
    _,_,region=_learner_window();k=_k();card=S.get('turn_card_rect')
    return (region.x+card[0]+card[2]+44*k,region.y+card[1]+card[3]*.75) if card else (region.x+region.width*.55,region.y+region.height*.3)


def _hand_helps(turn,now):
    """Something was done wrong, or the learner has waited: the hand comes and points. Before that it leaves them alone."""
    return bool(turn.get('fix')) or not turn.get('alone') and (not turn.get('acts') or now-(turn.get('you_since') or now)>performing.CALL)


def _performing():
    """The hand shows something: an action ('show'), or what came of it ('result'). Only the first keeps the learner waiting."""
    turn=S.get('turn') or {}
    return bool(turn.get('acts')) and turn.get('phase') in ('show','result') and not (turn.get('alone') and not turn.get('set_off'))


def _show_outcome(turn,now):
    """The action worked. Where that is hard to see, the hand goes back to the model and shows it (outcome), the first time.
    The learner may go on at any time."""
    index=turn['first'];steps=S['lesson']['steps'];need=turn['needs'][-1];subs=_subs(steps[index]) or [];ahead=bool(turn.get('ahead'))
    found=outcome.kind(steps,index,need,ahead or not subs or need==subs[-1]['key'],ahead)
    if not found:return
    win,area,region=_learner_window();seen=_practice().setdefault('outcomes',{});known=seen.get(found,0)>=adapt.KNOWN_AFTER and S.get('replay_full')!=index
    if region is None or known:return
    if found=='cut':S['act_piece']=cutting.piece(steps,index)[0]
    turn.update(acts=None,act=0,own=0.,opened=None,tab_drawn=False,shown=None)
    for name in ('act_since','took','mark','rim'):turn.pop(name,None)
    with bpy.context.temp_override(window=win,area=area,region=region):
        beats=outcome.beats(steps,index,found,bool(_act_line()),_list_area() is not None)
        turn['outcome']=outcome.words(beats)
        turn['acts']=beats=[dict(b,need=need) for b in beats]
        if any(_act_goal(b) is None for b in beats):turn['acts']=None;return         # out of the picture: the card says it
    seen[found]=seen.get(found,0)+1;turn['phase']='result'


def _list_area():
    """Blender's list of all parts (the Outliner) in the learner's window, or None. Read-only."""
    win,_,_=_learner_window()
    return next((a for a in win.screen.areas if a.type=='OUTLINER' and a.width>1 and a.height>1),None) if win else None


def _straight_on(pos,now,scripted):
    """Nothing else is to be shown before the hand's own gestures: playback goes straight to them, with no silence between."""
    i,step=pos['index'],pos['step'];held=S.get('held_points') or ()
    if _free() or _practice_level() not in adapt.FINE_LEVELS or scripted or S.get('turn') or pos['stage'] in ('PARAMETER','WHY'):return False
    if pos['stage']!='OPERATE' and any((i,a) not in held and _action_applies(step,a) and not _action_done(i,a) for a in ('mode','selectmode','select','tool')):return False
    subs=_subs(step) or [];todo=next((n for n,s in enumerate(subs) if (i,s['key']) not in held),None)
    if subs and todo is None:        # all of it is shown and done: on to what the step ends with
        end=pos['step_start']+float(step.get('duration',10))*.79+1e-6
        if pos['stage']=='OPERATE' and not TEACHER.voice_pending():S['elapsed']=max(S['elapsed'],end)
        return False
    if todo is not None:todo=next((n for n in range(todo,len(subs)) if not _action_done(i,subs[n]['key'])),todo)      # what is set already is not waited for
    if todo is None or _action_done(i,subs[todo]['key']) or not _acts(i,[subs[todo]['key']],False):return False
    a,b=op_actions.spans(subs)[todo];at=pos['step_start']+float(step.get('duration',10))*(.32+(.79-.32)*(a+.9*(b-a)))+1e-6
    if S['elapsed']>=at:return False
    if TEACHER.voice_pending():S['last_tick']=now;return True
    S['elapsed']=at;_maybe_action_hold(engine.position(S['lesson'],at),now);return True


def _acts(index,needs,first):
    """The gestures and sentences that show these actions (performing), or None: then they are explained as a whole."""
    out=[]
    for i,need in enumerate(needs):
        try:beats=_need_acts(index,need,first)
        except Exception as exc:print('[EXCAMPLE] gestures:',exc);beats=None
        if not beats:return None
        out+=[dict(b,need=need) for b in beats]
    return out+[dict(performing.NOW_YOU,need=needs[-1])]


def _habit(step,need):
    """What an action is called when the learner has done it before: the same tool, menu, mode or setting, whatever part it is for."""
    sub=_sub(step,need);args=step.get('args') or {};op=str(step.get('operator'));key=need.split(':')[0]
    if need=='mode':return 'mode '+('Object' if _object_step(step) else 'Edit')
    if need=='selectmode':return 'pick '+blender_look.select_mode(step.get('select'))
    if need=='select':
        frame=step['frames'][0];many=len(frame.get('selected_faces') or frame.get('selected_edges') or frame.get('selected_vertices') or ())>1
        return f"select {blender_look.select_mode(step.get('select'))} {'all' if step.get('select') in ('all_faces','all_edges','all_verts') else many}"
    if need=='mod_add':return 'add '+str(args.get('type'))
    if need=='mod_set':return 'choose the part' if 'object' in sub['check']['settings'] else 'set '+' '.join(sorted(sub['check']['settings']))
    if sub and sub.get('anchor') in ('add','Mesh','Object','Vertex') or need=='apply_all':return 'menu '+sub['label']
    if need=='draw':return 'draw '+str(args.get('kind'))
    if key in PART_TOOLS:return key+(' with Ctrl' if 'holding Ctrl' in str((sub or {}).get('hand')) else '')
    return op+' '+key


def _known(index,need):
    return S.get('replay_full')!=index and _practice()['known'].get(_habit(S['lesson']['steps'][index],need),0)>=adapt.KNOWN_AFTER


def _shown_before(index,needs):
    """The learner was shown all of this and then did it right: now they do it themselves at once (user decision 2027-01-02)."""
    return bool(needs) and all(_known(index,a) for a in needs)


def _show_now(turn,now):
    """They were left to do it and ask to see it: the demonstration after all, in full."""
    known=_practice()['known'];step=S['lesson']['steps'][turn['first']]
    for need in turn['needs']:known[_habit(step,need)]=0
    acts=_acts(turn['first'],turn['needs'],False)
    turn.update(alone=False,slipped=True,own=0.,phase='show',since=now,acts=acts,act=0,opened=None,tab_drawn=False,shown=None,set_off=True)
    for name in ('act_since','took','mark','rim'):turn.pop(name,None)
    if not acts:TEACHER.narrate({'index':('action',turn['first'],turn['action'],now),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=turn['explain'])


def _offers_help(turn,now):
    """Left alone with an action they know, after a mistake or a long pause: the button that shows it again is lit. Nothing is
    taken from them; they may just be thinking (user decision 2027-01-02)."""
    if not turn.get('alone') or turn.get('phase')!='you' or turn.get('ok_at') or _dragging():return False
    return bool(turn.get('slipped')) or now-max(turn.get('you_since') or now,TEACHER.learner_input_at or 0.)>adapt.STUCK


def _need_acts(index,need,first):
    """The gestures for one action, or None."""
    steps=S['lesson']['steps'];step=steps[index];sub=_sub(step,need);op=step.get('operator')
    if need in MODIFIER_KEYS:return _modifier_acts(index,sub,first)
    why=performing.reason(_action_explain(step,need,True)) if first else '';win,area,region=_learner_window();out=None
    if region is None:return None
    with bpy.context.temp_override(window=win,area=area,region=region):
        ctx=bpy.context;control=lambda *a:_control_point(ctx,*a) is not None
        if need=='mode':
            if _curve_edit(step) or step.get('part_switch') or not control('mode'):return None
            out=performing.mode('Object Mode' if _object_step(step) else 'Edit Mode',_known(index,need))
        elif need=='tool' and control(('tool',teacher.TOOL_IDS.get(op))):out=[performing.beat(f"Take {step.get('tool') or 'this tool'}.",('control',('tool',teacher.TOOL_IDS[op])))]
        elif need=='selectmode':
            m=blender_look.select_mode(step.get('select'))
            if control('selectmode',m):out=[performing.beat(f"We pick {({'VERT':'points','EDGE':'edges','FACE':'faces'})[m]}: click {blender_look.SELECT_LABELS[m]}.",('selectmode',m))]
        elif need=='select':
            found=_act_targets(step);kind='face' if step['frames'][0].get('selected_faces') else 'edge' if step['frames'][0].get('selected_edges') else 'point'
            everything=step.get('select') in ('all_faces','all_edges','all_verts')
            if everything or found and all(_in_view(region,q) for q in found):out=performing.select(len(found),kind,everything)
        elif sub is None:return None
        elif sub['check'].get('type')=='obj_pick':
            q=location_3d_to_region_2d(region,area.spaces.active.region_3d,Vector(_place_centre(sub['check']['place']))+TEACHER.offset)
            if _in_view(region,q):out=[performing.beat(sub['label'].rstrip('.')+'.','pick')]
        elif sub['check'].get('type')=='obj_picked':
            pieces=_pieces(index,sub)
            if all(_in_view(region,_part_middle(q)) for q in pieces):out=performing.select_parts(len(pieces))
        elif need=='draw':
            tool=_part_tool(step,sub);kind=step['args']['kind']
            if control(('tool',tool)) and _act_pull(sub,0.):out=performing.draw(kind,tool,kind!='cube')
        elif need.split(':')[0] in PART_TOOLS:
            tool=_part_tool(step,sub);keys=[x['key'] for x in _subs(step)];before=keys[keys.index(need)-1] if keys.index(need) else ''
            if tool and control(('tool',tool)) and _act_pull(sub,0.):out=performing.pull(sub['hand'],tool,before.split(':')[0]==need.split(':')[0] or getattr(win.workspace.tools.from_space_view3d_mode('OBJECT',create=False),'idname','')==tool)
        elif sub['check'].get('type')=='tool_setting':
            if control(sub['anchor']):out=performing.bar(sub['check']['name'].title(),sub['check']['value'],sub['anchor'])
        elif need=='use' and op in performing.PULLS and not _draws_corner(step):
            if _act_pull(sub,0.):out=[performing.beat(performing.PULLS[op],'drag','drag',sweep=(0.,1.))]
            elif op=='mesh.bevel' and _handle_middle(step):out=[performing.beat(performing.AROUND[0],'handle','circle'),performing.beat(performing.AROUND[1],'handle','rest')]
        elif sub['check'].get('type') in ('axis_move','axis_factor') and step.get('do') is None or need in ('move_x','move_y','move_z'):
            if _act_pull(sub,0.):out=[performing.beat(sub['label']+'.','drag','drag',sweep=(0.,1.))]
        elif sub['check'].get('type')=='outline' and need in ('first','line'):
            say='Press G, and click on 1.' if need=='first' else 'Press E, and click on the next number.'
            if _act_pull(sub,0.):out=[performing.beat(say,'drag','drag',sweep=(0.,1.),seconds=None if need=='first' else max(1.5,min(4.5,.7*(len(outline_drawing.corners(step))-1))))]
        elif sub['check'].get('type')=='outline' and need in ('all','fill'):
            out=[performing.beat('Press A: that selects the whole line.' if need=='all' else 'Press F: that fills it.','part','circle')]
        elif sub.get('anchor')==op_actions.REDO_ANCHOR and _redo_rect(ctx,_act_position(index,need,.9)):out=performing.fields(sub['fields'])
        elif need in ('apply_all','join'):
            pieces=_pieces(index,sub);menu=performing.menu([x.strip() for x in sub['label'].split('▸')][-3:],'Object',_known(index,need)) if need=='apply_all' else [performing.join(len(pieces)-1)]
            if menu and all(_in_view(region,_part_middle(q)) for q in pieces):out=performing.gather(len(pieces)-1)+menu
        elif need=='copy_here':
            q=_part_middle(sub['check']['place'])
            if _in_view(region,q):out=performing.copy_here(sub['keycap'])
        elif need=='copy_move':
            if _act_pull(sub,0.) and all(_in_view(region,_act_pull(sub,v)[0]) for v in (0.,1.)):out=performing.copy()
        elif sub.get('anchor') in ('add','Mesh','Object','Vertex') and control(sub['anchor']):out=performing.menu([x.strip() for x in sub['label'].split('▸')],sub['anchor'],_known(index,need))
    if out and why and need in ('copy_move','copy_here'):out[0]['say']=why         # it says the same
    elif out and why:
        at='part' if out[0]['at']=='drag' else ('piece',len(pieces)-1) if need in ('apply_all','join') else out[0]['at']
        if sub['check'].get('type')=='obj_picked':at='pick'
        out=[performing.beat(why,at,'circle')]+out
    return out


def _with_supports(turn):
    """The gestures of a turn, led by what the part will rest on when that helps now: judged as the hand sets off, where the view has come to.
    Of an action the learner is left alone with, only those."""
    index=turn['first'];acts=[] if turn.get('alone') else turn['acts'];need=next((s['key'] for s in _subs(S['lesson']['steps'][index]) or () if s['key']=='copy_move' or s['key'].split(':')[0]=='obj_translate'),None)
    if turn.get('phase')!='show' or need not in turn['needs'] or _rests_again(index):return acts
    found=_supports_seen(index)
    return [dict(b,need=need) for b in relating.beats(found)]+acts if found else acts


def _rests_again(index):
    """The learner has just been shown what such a part rests on, has put it there, and this is the same placing somewhere else in the chapter:
    now they find the faces themselves (user decision 2027-01-02). Shown again when anything differs, and in a replay."""
    last=S.get('rested')
    return last is not None and last<index and S.get('replay_full')!=index and engine.decision_index(S['lesson'],last)==engine.decision_index(S['lesson'],index) and relating.same(S['lesson']['steps'],last,index)


def _keep_rest(index,passed):
    """A step is over. What the learner was shown, or found again, and then did themselves is what the next placing is compared with."""
    if not _supports(index)[0]:return
    S['rested']=index if passed and (S.get('rest_told')==index or _rests_again(index)) else None


SEEN=.7        # this much of a face must be free to the eye


def _supports(index):
    """What the step's part is set down on (relating), and the parts that may hide it."""
    key=('supports',id(S['lesson']),index)
    if key not in _PICTURES:
        _PICTURES[key]=((),())
        try:
            steps=S['lesson']['steps'];found=relating.supports(steps,index)
            _PICTURES[key]=(found,[BVHTree.FromPolygons([Vector(v) for v in f['vertices']],[q for q in f['faces'] if len(q)>2]) for f in relating.built(steps,index).values()] if found else ())
        except Exception as exc:print('[EXCAMPLE] what it rests on:',exc)
    return _PICTURES[key]


def _supports_seen(index):
    """The same, if all of it is in the picture and no other part hides it; otherwise nothing, and the step is shown without it."""
    found,trees=_supports(index);_,area,region=_learner_window();view=area.spaces.active.region_3d
    back=view.view_rotation@Vector((0,0,1));eye=view.view_matrix.inverted().translation-TEACHER.offset;small=1e-3*_model_span();right=_free_right(bpy.context)
    for _,line,way in found:
        middle=sum((Vector(p) for p in line),Vector())/len(line);spots=[Vector(p).lerp(middle,.1)+Vector(way)*small for p in line]
        places=[location_3d_to_region_2d(region,view,Vector(p)+TEACHER.offset) for p in line]
        if not all(_in_view(region,q) and q[0]<right for q in places):return ()
        free=0
        for p in spots:
            to=back if view.view_perspective=='ORTHO' else (eye-p).normalized();free+=not any(t.ray_cast(p,to)[0] is not None for t in trees)
        if free<SEEN*len(spots):return ()
    return found


def _support_lines(index):
    """Round each face the part will rest on, in window pixels."""
    _,area,region=_learner_window();view=area.spaces.active.region_3d;out=[]
    for _,line,_ in _supports(index)[0]:
        spots=[location_3d_to_region_2d(region,view,Vector(p)+TEACHER.offset) for p in line]
        if any(q is None for q in spots):return []
        out.append(performing.round_it([(region.x+q[0],region.y+q[1]) for q in spots],26*_k()))
    return out


def _part_middle(place):
    """The middle of a part in the 3D view's pixels."""
    _,area,region=_learner_window()
    return location_3d_to_region_2d(region,area.spaces.active.region_3d,Vector(_place_centre(place))+TEACHER.offset)


def _pieces(index,sub):
    """The parts to click for an action on several, the one that stays last. A step that joins them only names them: where they are is known from the step before."""
    steps=S['lesson']['steps'];found=sub['check'].get('pieces')
    if found is None:
        names=steps[index]['args'].get('parts') or ();known={}
        for s in steps[max(0,index-3):index]:known.update({q['id']:q for x in _subs(s) or () for q in x['check'].get('pieces') or ()})
        found=[known[n] for n in names if n in known]
    return list(found)+[sub['check']['place']]


def _in_view(region,q):
    return q is not None and 0<q[0]<region.width and 0<q[1]<region.height


def _draws_corner(step):
    return step['operator']=='mesh.extrude_region_move' and camera.draws_side(step)


def _act_targets(step):
    """Where on the screen the learner clicks to select what the step changes: middles of faces or edges, or points."""
    first=step['frames'][0];_,area,region=_learner_window();vs=first['vertices']
    found=[first['faces'][i] for i in first.get('selected_faces') or ()] or list(first.get('selected_edges') or ()) or [[i] for i in first.get('selected_vertices') or ()]
    middle=lambda ids:[sum(vs[i][k] for i in ids)/len(ids) for k in range(3)]
    return [location_3d_to_region_2d(region,area.spaces.active.region_3d,Vector(middle(ids))+TEACHER.offset) for ids in found[:4]]


def _act_position(index,need,own):
    """The lesson's position when this much (0 to 1) of an action has been shown."""
    step=S['lesson']['steps'][index];subs=_subs(step);a,b=op_actions.spans(subs)[next(i for i,s in enumerate(subs) if s['key']==need)]
    return engine.position(S['lesson'],engine.step_start(S['lesson'],index)+float(step.get('duration',10))*(.32+(.79-.32)*(a+own*(b-a)))+1e-6)


def _shown_position(pos):
    """While the hand pulls, the teacher's shape follows it; before that it is as the action finds it."""
    if not _performing() or S['turn']['phase']=='result':return pos
    turn=S['turn'];acts=turn['acts'];at=turn['act'];pulls=[i for i,b in enumerate(acts) if b['sweep']]
    if pos['stage']!='OPERATE':return pos
    if not pulls:       # a menu or a number: the shape changes with the last click
        last=len(acts)-2;done=at>last or at==last and turn.get('clicked') and time.monotonic()-turn['clicked']>performing.PRESS
        return _act_position(pos['index'],acts[0]['need'],.98 if done else 0.)
    past=[i for i in pulls if i<at];own=acts[past[-1]]['sweep'][1] if past else 0.
    if at in pulls:own=turn.get('own',acts[at]['sweep'][0])
    return _act_position(pos['index'],acts[pulls[0]]['need'],.98*own)


def _act_pull(sub,own):
    """(where the hand is, where it took hold, the handle's colour) in the 3D view's pixels when this much of a pull is done, or None."""
    step=engine.position(S['lesson'],S['elapsed'])['step'] if not S.get('turn') else S['lesson']['steps'][S['turn']['first']];ctx=bpy.context
    project=lambda p:location_3d_to_region_2d(ctx.region,ctx.space_data.region_3d,Vector(_reference_point(p)))
    if sub['key']=='copy_move':
        a,b=(_part_middle(sub['check'][k]) for k in ('start','place'))
        return a and b and (a.lerp(b,own),a,None)
    if sub['key']=='draw':found=_draw_drag(ctx,step,own)
    elif sub['key'] in ('first','line'):found=_outline_hand(project,step,sub['key'],own)
    elif sub['key']=='use':found=_tool_drag(ctx,project,step,own)
    elif sub['key'].split(':')[0] in PART_TOOLS:found=_part_drag(ctx,project,step,sub,own)
    else:found=_handle_drag(ctx,project,step,sub,.25+.6*own)
    if not found:return None
    handle=found[2] if sub['key'].split(':')[0] in PART_TOOLS else found[3] if len(found)==4 and sub['key']!='draw' else None
    return found[0],found[1],handle


def _handle_line(sub,step):
    """The coloured ring or arrow of a whole part, as Blender's own tool shows it: [points] in the 3D view's pixels, or None. The learner
    has it only once they hold the tool, and the teacher speaks of it before."""
    ctx=bpy.context;view=ctx.space_data.region_3d;vs=(getattr(TEACHER,'frame',None) or {}).get('vertices') or step['frames'][0]['vertices']
    middle=Vector([(min(v[i] for v in vs)+max(v[i] for v in vs))/2 for i in range(3)])+TEACHER.offset;screen=lambda q:location_3d_to_region_2d(ctx.region,view,q)
    c,aside=screen(middle),screen(middle+view.view_rotation@Vector((1,0,0)))
    if c is None or aside is None:return None
    size=_handle_px()/((aside-c).length or 1.)
    if sub['key'].startswith('obj_rotate'):
        turn=turning.motion(step['frames'][0]['vertices'],step['frames'][-1]['vertices'])
        if not turn:return None
        axis=Vector(turn[0]).normalized();out=axis.orthogonal().normalized()*RING*size
        line=[screen(middle+Matrix.Rotation(i*math.tau/64,3,axis)@out) for i in range(65)]
    else:
        i=_axis_of(sub)
        if i<0:return None
        tip=Vector((0,0,0));tip[i]=size;line=[c,screen(middle+tip)]
    return None if None in line else [tuple(q) for q in line]


def _modifier_acts(index,sub,first):
    """A modifier in the Properties editor."""
    steps=S['lesson']['steps'];step=steps[index];area=_properties_area()
    if area is None or sub['key']=='mod_apply':return None
    place=_properties_place(sub)
    if place is None:return None
    way=place[3] if len(place)>3 else None
    if sub['key']=='mod_add':
        kind=step['args'].get('type');name,group,why=op_actions.MODIFIER_INFO.get(kind,('','',''))
        if group!='Generate' or name not in performing.GENERATE:return None
        later=next((i for i in range(index+1,min(index+3,len(steps))) if (steps[i].get('args') or {}).get('name')==step['args'].get('name') and cutting.piece(steps,i)),None)
        piece=cutting.piece(steps,later)[0] if later is not None else None;S['act_piece']=piece
        drawn=next((s for s in steps if s.get('object')==piece),{})
        acts=performing.add(why,None if piece is None else 'box' if (drawn.get('args') or {}).get('kind')=='cube' else 'piece',group,name,place[1].type=='WINDOW',first,_known(index,'mod_add'))
        return performing.scrolled(acts,way,f'Then add {performing.article(name)}.') if way else acts
    taught=sub['check']['settings'];extra=set(taught)-{'object'};name=_own_name(sub,'object') if isinstance(taught.get('object'),dict) else None
    if place[1].type!='WINDOW' or _missing_modifier(sub):return None
    if 'object' not in taught:
        if way:return performing.scrolled([],way,'Then set the numbers there.')
        rows=[(shown,value,'use_constant_offset' if key=='constant_offset_displace' else key,key=='constant_offset_displace') for key,(shown,value) in zip(taught,sub['fields'])]
        return performing.settings(rows) if all(_setting_box(sub,row,'arrow' if folded else None) for _,_,row,folded in rows) else None
    if not name or extra-{'operation'}:return None
    acts=performing.choose(name,taught.get('operation'),bool(_cut_rims(index)),_known(index,'mod_set'))
    return performing.scrolled(acts,way,f'Then choose {name} in the last Object box.') if way else acts


def _cut_rims(index):
    """The lines this step's cut leaves on the part, as points of the lesson; () where there are none."""
    key=('rims',id(S['lesson']),index)
    if key not in _PICTURES:
        _PICTURES[key]=()
        if cutting.piece(S['lesson']['steps'],index):
            try:
                made=step_picture.cut(S['lesson']['steps'],index);points,_,triangles=made['after'];size=max(float((points.max(0)-points.min(0)).max()),1e-9)
                near=[tuple(int(round(float(c)/size*1e4)) for c in p) for p in points]
                _PICTURES[key]=tuple([points[i] for i in line] for line in performing.rims(triangles.tolist(),made['new'].tolist(),near.__getitem__))
            except Exception as exc:print('[EXCAMPLE] line of the cut:',exc)
    return _PICTURES[key]


def _act_line():
    """The line of the cut nearest to the eye, in window pixels, or None if it is not in the picture."""
    turn=S['turn'];_,area,region=_learner_window();view=area.spaces.active.region_3d;lines=_cut_rims(turn['first'])
    if not lines:return None
    if 'rim' not in turn:
        back=view.view_rotation@Vector((0,0,1));length=lambda i:sum((Vector(b)-Vector(a)).length for a,b in zip(lines[i],lines[i][1:]));most=max(map(length,range(len(lines))))
        turn['rim']=max((i for i in range(len(lines)) if length(i)>.4*most),key=lambda i:sum(Vector(p).dot(back) for p in lines[i])/len(lines[i]))
    spots=[location_3d_to_region_2d(region,view,Vector(p)+TEACHER.offset) for p in lines[turn['rim']]]
    if any(q is None or not (0<q[0]<region.width and 0<q[1]<region.height) for q in spots):return None
    return [(region.x+q[0],region.y+q[1]) for q in spots]


def _act_rows(item):
    """What is drawn open while this gesture runs: [(x, y, w, h, words, wanted)], in window pixels."""
    turn=S['turn'];sub=_sub(S['lesson']['steps'][turn['first']],item['need']);opened=turn.get('opened')
    if isinstance(opened,int):return _menu_rows(item,opened)
    if opened not in ('groups','items','names'):return []
    region=next(r for r in _properties_area().regions if r.type=='WINDOW');ui=bpy.context.preferences.system
    unit=properties_guide.unit(ui.ui_scale,ui.pixel_size);high=1.15*unit;x0=region.x+4*_dpi();wide=region.width-8*_dpi()
    box=_act_box('row' if opened=='names' else 'add',sub);top=box[1]-2*_dpi();column=lambda x,w,names,wanted:[(x,top-(i+1)*high,w,high,n,n==wanted) for i,n in enumerate(names)]
    if opened=='names':
        names=performing.window(sorted(o.name for o in bpy.context.view_layer.objects if o.type=='MESH' and not snapping.is_point(o)),_own_name(sub,'object'))
        return column(x0+.36*wide,.64*wide,names,_own_name(sub,'object'))
    group,name=sub['label'].split('  ▸  ')[3:5];rows=column(x0,.36*wide,performing.GROUPS,group)
    return rows+(column(x0+.37*wide,.63*wide,performing.GENERATE,name) if opened=='items' else [])


def _setting_box(sub,row,at):
    """(x, y, w, h) in window pixels of a row of the learner's modifier, or of the small arrow in it; None where it is not known or scrolled away."""
    area=_properties_area();win,_,_=_learner_window();obj=win.view_layer.objects.active;asked=_next_setting(obj.modifiers,sub['check']) if obj else None
    if area is None or asked is None:return None
    region=next(r for r in area.regions if r.type=='WINDOW');ui=bpy.context.preferences.system;unit=properties_guide.unit(ui.ui_scale,ui.pixel_size)
    found=properties_guide.setting([(m.type,m.show_expanded) for m in obj.modifiers],asked[0],row,S.get('offsets_open',()),(ui.ui_scale,ui.pixel_size))
    if found is None or not obj.modifiers[asked[0]].show_expanded:return None
    y=region.view2d.view_to_region(0,-(found[0]+found[1])*unit,clip=False)[1]
    if y<0 or y+found[1]*unit>region.height:return None
    middle,half=(v*unit for v in properties_guide.ARROW) if at=='arrow' else (.6*region.width,.36*region.width)
    return region.x+middle-half,region.y+y,2*half,found[1]*unit


def _menu_rows(item,depth):
    """The open lists of a menu of the 3D view, in window pixels: the entries of performing.MENUS below the real button."""
    turn=S['turn'];step=S['lesson']['steps'][turn['first']];sub=_sub(step,item['need']);ctx=bpy.context;ui=ctx.preferences.system;_,_,region=_learner_window()
    path=[x.strip() for x in sub['label'].split('▸')][-3 if sub['key']=='apply_all' else 0:] if sub else [w for w in ('Object Mode' if _object_step(step) else 'Edit Mode',)*2]
    at=_control_point(ctx,sub['anchor'] if sub else 'mode')
    if at is None:return []
    unit=properties_guide.unit(ui.ui_scale,ui.pixel_size);high=1.05*unit;words=round(11.5*_dpi());x=region.x+at.x-20*_dpi();top=region.y+min(at.y-.6*unit,_visible_top(ctx)-2*_dpi());out=[]
    for level in range(1,min(depth,len(path)-1)+1):
        names=performing.MENUS[tuple(path[:level])];wide=max(_measure(n,words) for n in names)+26*_dpi()
        rows=[(x,top-(i+1)*high,wide,high,n,n==path[level]) for i,n in enumerate(names)];out+=rows
        x+=wide+5*_dpi();top=next(r[1]+r[3] for r in rows if r[5])
    return out


def _act_box(name,sub):
    """(x, y, w, h) in window pixels of what a gesture goes to in the Properties editor, or None."""
    turn=S['turn'];area=_properties_area()
    if area is None:return None
    if name=='add' and turn.get('tab_drawn'):       # the learner's editor still has another tab: its place on the tab that is drawn
        region=next(r for r in area.regions if r.type=='WINDOW');ui=bpy.context.preferences.system;unit=properties_guide.unit(ui.ui_scale,ui.pixel_size)
        top,high=properties_guide.ADD;return (region.x+3*_dpi(),region.y+region.height-(top+high)*unit,region.width-6*_dpi(),high*unit)
    place=_properties_place(sub)
    if place is None or len(place)>3:return None
    _,region,(x,y,w,h)=place
    if name=='operation':
        middle,half=performing.OPERATION_AT[sub['check']['settings']['operation']];ui=bpy.context.preferences.system
        rows=properties_guide.MODIFIERS['BOOLEAN'][1];unit=properties_guide.unit(ui.ui_scale,ui.pixel_size)
        return (region.x+(middle-half)*region.width,region.y+y+(rows['object']-rows['operation'])*unit,2*half*region.width,h)
    return (region.x+x,region.y+y,w,h)


def _corners_seen(index,name):
    """The corners of the step's part, or of the piece that cuts it, in the 3D view's pixels."""
    steps=S['lesson']['steps'];part=steps[index]['object'] if name=='part' else S.get('act_piece');_,area,region=_learner_window()
    frame=next((s['frames'][-1] for s in reversed(steps[:index]) if s.get('object')==part and s.get('frames')),None) or name=='part' and (_shown_position(engine.position(S['lesson'],S['elapsed']))['frame'] or None)
    spots=[location_3d_to_region_2d(region,area.spaces.active.region_3d,Vector(v)+TEACHER.offset) for v in frame['vertices']] if frame else []
    return [q for q in spots if q is not None]


def _act_lines(item):
    """The lines a gesture draws, in window pixels: from a piece to the part it belongs to, or under numbers of the small panel."""
    index=S['turn']['first'];step=S['lesson']['steps'][index];sub=_sub(step,item['need']);_,_,region=_learner_window()
    if item['act']=='underline':
        p=_act_position(index,item['need'],.9);x,y,w,h=_redo_rect(bpy.context,p);k=_k();rows=_redo_rows(p);_,first,count=item['at'];out=[]
        for i in range(first,min(first+count,len(rows))):
            half=max(18*k,.5*_measure(rows[i][1],round(17*k))+5*k);middle=region.x+x+w*.69;low=region.y+y+h-(40+(i+1)*34-6)*k
            out.append([(middle-half,low),(middle+half,low)])
        return out
    if item['at']=='supports':
        rounds=_support_lines(index)
        if item['act']=='trace' or not rounds:return rounds
        start=performing.middle(_corners_seen(index,'part'));return [[(region.x+start[0],region.y+start[1]),performing.middle(line)] for line in rounds]
    if item['need']=='join':
        spots=[_part_middle(q) for q in _pieces(index,sub)];spots=[(region.x+q[0],region.y+q[1]) for q in spots]
        return [[q,spots[-1]] for q in spots[:-1][:3]]
    ends=[_corners_seen(index,name) for name in ('piece','part')]
    if not all(ends):return []
    end=performing.beside(*ends);inside=[q for q in ends[0] if _in_view(region,q)]
    return [[(region.x+q[0],region.y+q[1]) for q in (performing.middle(ends[0]),end)]] if inside and end and _in_view(region,end) else []


def _handle_middle(step):
    """The middle of what the step marks, which a tool's handle stands beside, in the 3D view's pixels; None out of the picture."""
    _,area,region=_learner_window();q=location_3d_to_region_2d(region,area.spaces.active.region_3d,Vector(engine.selected_centroid(step['frames'][0]))+TEACHER.offset)
    return q if q is not None and _in_view(region,q) else None


def _act_goal(item):
    """(point, size) in window pixels of what a gesture goes to, or None."""
    steps=S['lesson']['steps'];index=S['turn']['first'];name=item['at'];step=steps[index];sub=_sub(step,item['need']);ctx=bpy.context;view=ctx.region
    if name=='rest':return _hand_rest(),60*_k()
    if name=='outliner':area=_list_area();return area and ((area.x+area.width*.6,area.y+area.height*.5),60*_k())
    if name=='rim':line=_act_line();return line and (line[0],20*_k())
    if name=='supports':lines=_act_lines(item);return (lines[0][0],20*_k()) if lines else None
    here=lambda q,size:q is not None and ((view.x+q[0],view.y+q[1]),size) or None
    if name=='handle':return here(_handle_middle(step),_handle_px()*BEVEL_DOT)
    if isinstance(name,tuple):
        kind,which=name[:2]
        if kind=='control':return here(_control_point(ctx,which),30*_k())
        if kind=='selectmode':return here(_control_point(ctx,'selectmode',which),24*_k())
        if kind=='list':r=next(r for r in _properties_area().regions if r.type=='WINDOW');return (r.x+r.width*.45,r.y+r.height*.45),60*_k()
        if kind=='target':return here(_act_targets(step)[which],24*_k())
        if kind=='piece':return here(_part_middle(_pieces(index,sub)[which]),30*_k())
        if kind=='setting':box=_setting_box(sub,which,name[2]);return box and ((box[0]+box[2]/2,box[1]+box[3]*.45),box[3])
        if kind=='field':x,y,w,h=_redo_rect(ctx,_act_position(index,item['need'],.9));return here((x+w*.7,y+h-(46+34*(which+.5))*_k()),34*_k())
        rows=[r for r in _act_rows(item) if r[5]];return ((rows[which-1][0]+rows[which-1][2]*.6,rows[which-1][1]+rows[which-1][3]*.4),rows[which-1][3]) if len(rows)>=which else None
    if name=='drag':found=_act_pull(sub,item['sweep'][0]);return found and here(found[0],24*_k())
    if name=='pick':return here(location_3d_to_region_2d(view,ctx.space_data.region_3d,Vector(_place_centre(sub['check']['place']))+TEACHER.offset),40*_k())
    if name in ('part','piece'):
        _,_,region=_learner_window();spots=_corners_seen(index,name)
        if not spots:return None
        lo=[min(q[i] for q in spots) for i in (0,1)];hi=[max(q[i] for q in spots) for i in (0,1)]
        middle=[(a+b)/2 for a,b in zip(lo,hi)]
        if not (0<middle[0]<region.width and 0<middle[1]<region.height):return None
        return (region.x+middle[0],region.y+middle[1]),max(26*_k(),min(90*_k(),.32*max(hi[0]-lo[0],hi[1]-lo[1])))
    if name in ('group','item','name'):
        wanted=[r for r in _act_rows(item) if r[5]];row=wanted[-1 if name!='group' else 0] if wanted else None
        return row and ((row[0]+row[2]*.55,row[1]+row[3]*.4),row[3])
    box=_act_box(name,sub)
    return box and ((box[0]+box[2]*(.5 if name=='tab' or name=='operation' else .62),box[1]+box[3]*.45),box[3])


def _perform_tick(turn,now):
    """One gesture after the other, each with its sentence; True once all are shown. Playback state only: what is to be drawn is kept in the turn."""
    win,area,region=_learner_window()
    if region is None:return False
    with bpy.context.temp_override(window=win,area=area,region=region):return _perform(turn,now)


def _perform(turn,now):
    if 'act_since' not in turn:
        if turn.get('alone') and not turn.get('set_off') and not _supports(turn['first'])[0]:return True        # nothing to point at: no waiting for the view
        if TEACHER.voice_pending() or TEACHER.focus_pending():return False
        if not turn.get('set_off'):
            acts=_with_supports(turn)
            if not acts:return True        # nothing new to see: their turn at once
            turn.update(set_off=True,acts=acts)
    item=turn['acts'][turn['act']];hand=_hand();act=item['act']
    if 'act_since' not in turn:
        if act=='link' and not any(math.dist(*line)>70*_k() for line in _act_lines(item)):      # one lies on the other: no line to see
            item=turn['acts'][turn['act']]=dict(item,act='circle',seconds=None);act='circle'
        TEACHER.narrate({'index':('act',turn['first'],turn['needs'][0],turn['act'],turn['since']),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=item['say'],brief=True)
        turn.update(act_since=now,clicked=None,own=(item['sweep'] or (0.,))[0])
    if item['at']=='outliner':S['list_at']=now
    clicked=turn['clicked'];shown=turn['shown']={'line':None,'from':None,'handle':None,'tool':None,'colour':None,'rows':[],'in_view':False,'tab':None,'box':None};goal=_act_goal(item)
    if goal and not (act in ('trace','drag','link','underline') and clicked is not None):
        at,size=goal
        if act=='circle':at=(at[0]+size,at[1])      # where its round begins and ends
        elif act in ('link','underline'):at=_act_lines(item)[0][0]
        hand.aim(at,now,size)
    if hand.there(now) and clicked is None and now-hand.since>=hand.takes+performing.SETTLE:clicked=turn['clicked']=now
    done=0. if clicked is None else min(1.,(now-clicked)/performing.takes(item))
    own=_sub(S['lesson']['steps'][turn['first']],item['need'])
    if act=='drag' and item['need'].split(':')[0] in PART_TOOLS:shown['tool']=_handle_line(own,S['lesson']['steps'][turn['first']]);shown['colour']=(_act_pull(own,turn['own']) or (0,0,None))[2]
    if act=='drag' and clicked is not None:
        turn.pop('mark',None)       # what it was drawn around moves
        a,b=item['sweep'];turn['own']=a+(b-a)*(done if item['need']=='line' else done*done*(3-2*done));found=_act_pull(own,turn['own'])
        if found:
            shown['handle']=found[2];place=(bpy.context.region.x+found[0][0],bpy.context.region.y+found[0][1])
            turn.setdefault('took',place);shown['from']=None if item['need']=='line' else turn['took'];hand.put(place)      # the line itself is drawn
    elif act=='trace' and item['at']=='rim' and clicked is not None and _act_line():
        shown['line']=performing.way(_act_line(),done);hand.put(shown['line'][-1])
    elif act=='circle' and clicked is not None and goal:
        a=math.tau*done;a=a-.5*math.sin(2*a)*.3;ring=[(goal[0][0]+goal[1]*math.cos(a*i/48),goal[0][1]+goal[1]*.7*math.sin(a*i/48)) for i in range(49)]
        shown['round']=ring[-1];turn['mark']={'lines':[ring],'dots':False,'done':now}
    elif act in ('link','underline','trace') and clicked is not None and _act_lines(item):
        lines,at=performing.strokes(_act_lines(item),done);hand.put(at);turn['mark']={'lines':lines,'dots':act=='link','done':now,'with':_support_lines(turn['first']) if item['at']=='supports' and act=='link' else ()}
    elif act=='click' and clicked is not None and now-clicked>=.5*performing.PRESS and item['opens'] is not None:
        if item['opens']=='tab':turn['tab_drawn']=True
        turn['opened']=item['opens']
    shown['rows']=_act_rows(item);shown['in_view']=isinstance(turn.get('opened'),int)
    shown['tab']=_act_box('add',own) if turn.get('tab_drawn') else None;shown['box']=_act_box(item['at'],own) if item['at'] in ('tab','add','row','operation') else None
    if clicked is None or done<1. or TEACHER.voice_pending() or not TEACHER.speech and now-turn['act_since']<performing.lasts(item):return False
    if item['at']=='supports' and act!='trace':S['rest_told']=turn['first']       # both sentences were shown to the end
    turn['act']+=1
    for name in ('act_since','took'):turn.pop(name,None)
    if turn['act']<len(turn['acts']):return False
    turn['act']=len(turn['acts'])-1;return True


def _draw_act():
    """The hand at its gesture, what its clicks open (drawn; Blender is not touched) and its sentence. Draw-only, in this region."""
    region=bpy.context.region;turn=S['turn'];shown=turn.get('shown')
    if not shown:return
    item=turn['acts'][min(turn['act'],len(turn['acts'])-1)];k=_k();d=_dpi();now=time.monotonic()
    S['properties_hand']=(0,0,now)        # its editor is drawn again too
    ox,oy=region.x,region.y;panel=bpy.context.area.type in ('PROPERTIES','OUTLINER');clicked=turn.get('clicked')
    x,y=shown.get('round') or _hand().at(now);x-=ox;y-=oy
    gpu.state.blend_set('ALPHA')
    try:
        mark=turn.get('mark');strength=performing.left(now-mark['done']) if mark else 0.
        if strength>0.:
            for line in mark['lines']:
                line=[(a-ox,b-oy) for a,b in line];blender_draw.stroke(line,4*k,(*FOCUS_YELLOW[:3],strength))
                if mark['dots']:
                    for q in (line[0],line[-1]):_disc(*q,6*k,(*FOCUS_YELLOW[:3],strength))
            for line in mark.get('with',()):blender_draw.stroke([(a-ox,b-oy) for a,b in line],4*k,(*FOCUS_YELLOW[:3],strength))
        if shown['line']:blender_draw.stroke([(a-ox,b-oy) for a,b in shown['line']],5*k,FOCUS_YELLOW)
        if shown['tool'] and shown['colour']:
            if len(shown['tool'])==2:_arrow(*shown['tool'][0],*shown['tool'][1],k,shown['colour'])
            else:blender_draw.stroke(shown['tool'],4*k,shown['colour'])
        if shown['from']:
            fx,fy=shown['from'][0]-ox,shown['from'][1]-oy
            if math.hypot(x-fx,y-fy)>6*k:_arrow(fx,fy,x,y,k*.6,(*TEACHER_HAND[:3],.75))
            if shown['handle']:_disc(x,y,7*k,shown['handle'])
        words=round(11.5*d)
        if panel and region.type=='WINDOW' and shown['tab']:
            bx,by,bw,bh=shown['tab'];_rect(0,0,region.width,region.height,(.19,.19,.19,1.))
            _rrect(bx-ox,by-oy,bw,bh,4*d,(.33,.33,.33,1.));text='+   Add Modifier';_font(bx-ox+(bw-_measure(text,words))/2,by-oy+(bh-words)/2+2*d,text,words,(.9,.9,.9,1.))
        rows=shown['rows'] if region.type=='WINDOW' and shown['in_view']!=panel else [];left=sorted({r[0] for r in rows})
        for at in left:
            column=[r for r in rows if r[0]==at];high=column[0][3];low=column[-1][1]
            _rrect(at-ox-2*d,low-oy-4*d,column[0][2]+4*d,column[0][1]+high-low+8*d,5*d,(.09,.09,.09,1.))
            for rx,ry,rw,rh,text,wanted in column:
                over=rx<=x+ox<=rx+rw and ry<=y+oy<ry+rh or wanted and at!=left[-1]
                if over:_rrect(rx-ox,ry-oy,rw,rh,3*d,(.28,.45,.72,1.))
                _font(rx-ox+8*d,ry-oy+(rh-words)/2+2*d,_fit_text(text,words,rw-10*d),words,(1.,1.,1.,1.) if over else (.82,.82,.82,1.))
        if item['act']=='scroll' and clicked and panel:_scroll_arrow(x,y,item['at'][1],k,now)
        if shown['box'] and panel:_ring(shown['box'][0]-ox,shown['box'][1]-oy,*shown['box'][2:],d,FOCUS_YELLOW)
        held=item['act']=='drag' and clicked and now-clicked<performing.takes(item)
        press=1. if held else max(0.,1.-abs(now-clicked-.5*performing.PRESS)/(.5*performing.PRESS)) if clicked and item['act']=='click' else 0.
        if clicked and item['act']=='click' and now-clicked<.45:
            t=(now-clicked)/.45;r=(6+26*t)*k
            _segments([(x+r*math.cos(i*math.tau/40),y+r*math.sin(i*math.tau/40)) for i in range(41)],(*TEACHER_HAND[:3],1.-t))
        _cursor(x,y,(2.2-.35*press)*k,(1,1,1,1),TEACHER_HAND)
        # What is said now, at the hand, in the editor the hand is in; a menu's own words say it in the menu.
        area=bpy.context.area;hx=x+ox
        if region.type!='WINDOW' or not item['say'] or shown['rows'] or not area.x<=hx<area.x+area.width:return
        small=round(16*k);room=min(320*k,region.width-16*k);lines=_wrap_px(item['say'],room-24*k,small,3)
        w=max(_measure(t,small) for t in lines)+24*k;h=(12+22*len(lines))*k;lx=max(8*k,min(region.width-w-8*k,x+22*k));ly=y-h-48*k
        if not panel:lx=min(lx,_free_right(bpy.context)-w-8*k)
        if item['at'][0]=='field':panel_at=_redo_rect(bpy.context,_act_position(turn['first'],item['need'],.9));lx=panel_at[0]+panel_at[2]+10*k       # beside the numbers, not on them
        below=S.get('turn_card_rect')
        if ly<8*k or below and lx<below[0]+below[2] and below[0]<lx+w and ly<below[1]+below[3]:ly=y+22*k       # not under the learner's card
        _card(lx,ly,w,h,k,fill=TEACHER_HAND,border=(1,1,1,1),radius=12,line=2)
        for i,line in enumerate(lines):_font(lx+12*k,ly+h-(24+22*i)*k,line,small,(1.,1.,1.,1.))
    finally:gpu.state.blend_set('NONE')


def _scroll_arrow(x,y,way,k,now):
    """Beside the hand: this list goes up or down. It moves a little that way, again and again. Draw-only."""
    way=-1 if way=='down' else 1;x-=34*k;y+=way*14*k*(now*1.3%1.)
    _arrow(x,y-way*22*k,x,y+way*34*k,2.2*k,FOCUS_YELLOW)


def _hand_in_properties():
    """The teacher's hand is at work in the Properties editor, or just left it (one more redraw clears it)."""
    hand=S.get('properties_hand')
    return bool(hand) and time.monotonic()-hand[2]<1.


def _properties_turn():
    """The modifier action the learner is asked for now, or None."""
    turn=S.get('turn')
    if not turn or turn.get('first')==START or S.get('callouts_hidden'):return None
    items=turn.get('checklist') or [];cur=turn_check.current_item(items)
    if cur is None or items[cur]['key'] not in MODIFIER_KEYS:return None
    return _sub(S['lesson']['steps'][turn['first']],items[cur]['key'])


def _draw_properties():
    """In the learner's Properties editor: light the button to click, and the teacher's hand on it. Draw-only."""
    ctx=bpy.context;region=ctx.region;hand=S.get('properties_hand')
    if ctx.window and ctx.window.as_pointer()==S['window_id'] and ctx.area==_properties_area():_draw_light()
    if _performing():
        if ctx.window and ctx.window.as_pointer()==S['window_id'] and ctx.area==_properties_area():_draw_act()
        return
    if not hand or time.monotonic()-hand[2]>.5 or _hands_off() or not S.get('studio_player') or S.get('studio_mode'):return
    if ctx.window is None or ctx.window.as_pointer()!=S['window_id']:return
    sub=_properties_turn() or _current_sub(engine.position(S['lesson'],S['elapsed']))
    place=_properties_place(sub) if sub and sub['key'] in MODIFIER_KEYS else None
    if place is None or place[0]!=ctx.area:return
    if region.type=='WINDOW' and sub['key']=='mod_set' and ctx.object:
        _see_offsets_open(region,ctx.object.modifiers);place=_properties_place(sub)
    box=place[2] if place[1]==region and len(place)==3 else None       # to scroll: nothing here is to be clicked
    if box:_ring(*box,_dpi(),FOCUS_YELLOW)
    k=_k();x,y=hand[0]-region.x,hand[1]-region.y;left=ctx.area.x-region.x
    if not _hand_helps(S.get('turn') or {},time.monotonic()):return
    head=_task_name(engine.position(S['lesson'],S['elapsed'])['index']);text=_properties_text(sub,place)
    gpu.state.blend_set('ALPHA')
    try:
        _cursor(x,y,2.2*k,(1,1,1,1),TEACHER_HAND)
        if hand[0]<ctx.area.x:return                       # still on its way
        if len(place)>3:_scroll_arrow(x,y,place[3],k,time.monotonic())
        # The caption under the hand, inside this editor: the task, and the one click to make now.
        room=ctx.area.width-16*k;big=round(17*k);small=round(14*k);head=_fit_text(head,big,room-24*k)
        lines=_wrap_px(text,room-24*k,small,3);lw=min(room,max([_measure(head,big)]+[_measure(t,small) for t in lines])+24*k);lh=(38+20*len(lines))*k
        lx=max(left+8*k,min(left+ctx.area.width-lw-8*k,x+20*k));ly=y-lh-52*k
        if ly<8:ly=y+30*k
        _card(lx,ly,lw,lh,k,fill=TEACHER_HAND,border=(1,1,1,1),radius=12,line=2)
        _font(lx+12*k,ly+lh-big-9*k,head,big,(1,1,1,1))
        for i,line in enumerate(lines):_font(lx+12*k,ly+lh-big-(29+20*i)*k,line,small,(.90,.86,1.,1.))
    finally:gpu.state.blend_set('NONE')


def _sidebar_point(ctx):
    """Inside this viewport, beside its open sidebar (N), or None when it is closed."""
    ui=next((r for r in ctx.area.regions if r.type=='UI' and r.width>1 and r.height>1),None)
    if ui is None:return None
    view=ctx.region;k=_k()
    return Vector((ui.x-view.x-30*k,ui.y-view.y+ui.height*.75))


def _fit_text(text,size,width):
    """`text`, shortened with an ellipsis to fit `width` pixels."""
    if _measure(text,size)<=width:return text
    while len(text)>4 and _measure(text+'…',size)>width:text=text[:-1]
    return text.rstrip(' ·▸,')+'…'


def _beside(box,lw,lh,free,height,card,k):
    """Where the caption stands while a coloured handle is pulled: next to the whole pull (box: x, y, w, h),
    never over the handle to take, and still while the hand moves. None when there is no room."""
    x,y,w,h=box;mx=max(8,min(free-lw-8,x+w/2-lw/2));my=max(8,min(height-lh-8,y+h/2-lh/2));gap=8*k
    for lx,ly in ((x+w+gap,my),(mx,y-gap-lh),(mx,y+h+gap),(x-gap-lw,my)):
        if lx>=8 and lx+lw<=free-8 and 8<=ly<=height-lh-8 and _clear_of(card,lx,ly,lw,lh,free,height,gap)==(lx,ly):return lx,ly
    return None


def _clear_of(card,lx,ly,lw,lh,width,height,gap):
    """Move the teacher's action caption off the turn card (user request
    2026-12-20: "Modifier panel ▸ …" was half hidden behind it). Lift it just
    above the card; if that leaves the window, slide it beside the card."""
    if not card:return lx,ly
    cx,cy,cw,ch=card
    if lx>=cx+cw or lx+lw<=cx or ly>=cy+ch or ly+lh<=cy:return lx,ly
    if cy+ch+gap+lh<=height-8:return lx,cy+ch+gap
    if cx-gap-lw>=8:return cx-gap-lw,ly
    return min(width-lw-8,cx+cw+gap),ly


def _keycap_width(label,k=None):
    return blender_draw.keycap_width(label,k or _k())



def _keycap(x,y,label,pressed=False,k=None):
    return blender_draw.keycap(x,y,label,pressed,k)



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


def _card_window(ctx):
    """The free view for a card at the bottom: right of Blender's small "Add Cylinder" panel, or above it while it is folded."""
    left,bottom,right,top=_usable_window(ctx);panel=_add_panel(ctx.area)
    if panel is None:return left,bottom,right,top
    if panel.height>60*_dpi():return max(left,panel.x-ctx.region.x+panel.width+10),bottom,right,top
    return left,max(bottom,panel.y-ctx.region.y+panel.height),right,top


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


def _lesson_mm():
    """Lengths in the teacher's header and Adjust panel are shown in mm."""
    blender_look.MM[0]=((S.get('lesson') or {}).get('source_scale') or {}).get('mm_per_unit')


def _current_sub(p):
    """The operation action (op_actions) the teacher is showing in OPERATE, or None."""
    if p['stage']!='OPERATE':return None
    subs=_subs(p['step'])
    if not subs:return None
    t=max(0.,min(1.,(p['fraction']-.32)/(.79-.32)))
    return subs[op_actions.part_of(subs,t)[0]]


def _redo_rows(p):
    sub=None if S.get('overview_active') else _current_sub(p)
    if sub and sub.get('fields'):
        # The teacher types into its Adjust panel; hidden on the learner's turn,
        # where Blender's own panel sits in the same corner.
        return [] if (S.get('turn') or {}).get('phase')=='you' else list(sub['fields'])
    if S.get('overview_active') or p['stage'] not in ('PARAMETER','WHY'):return []
    _lesson_mm()
    return blender_look.redo_rows(p['step'])


def _redo_rect(ctx,p):
    rows=_redo_rows(p)
    if not rows:return None
    left,bottom,_,_=_usable_window(ctx);k=_k();card=S.get('turn_card_rect')
    if card and card[0]<left+330*k:bottom=max(bottom,card[1]+card[3]+10*k)       # the learner's card is not laid over it
    return (left,bottom,330*k,(46+len(rows)*34)*k)  # plus a 32k Teacher tag above


def _draw_teacher_blender_ui():
    """Blender-looking teacher headers: mode, select mode, modal header text
    and 'Adjust Last Operation'. Drawn only; the learner's own Blender UI is
    untouched (the user-approved follow-along mode switch is separate)."""
    if not S['lesson'] or not getattr(TEACHER,'frame',None) or TEACHER.scene is None or _starting():return
    ctx=bpy.context;region=ctx.region;theme=blender_look.THEME;k=_k()
    p=None if S.get('overview_active') else engine.position(S['lesson'],S['elapsed'])
    mode,sel_mode=_shown_modes(p)
    gpu.state.blend_set('ALPHA')
    try:
        # 1. Teacher mode header above the reference model.
        if hasattr(TEACHER,'lesson_bounds'):
            lo,hi=TEACHER.lesson_bounds
            q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point([(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,hi[2]])))
            if q is not None and q.y+80*k>_usable_window(ctx)[3]:q=None      # the top of the model is out of view: no label over Blender's own header
        else:q=None
        if q is not None:
            fs=round(18*k);bh=36*k
            label='Edit Mode' if mode=='EDIT' else 'Object Mode'
            tw=_measure('EXCAMPLE',fs)+24*k;mw=_measure(label+'  ▾',fs)+46*k;bw=38*k
            total=tw+8*k+mw+(3*bw+10*k if mode=='EDIT' else 0)
            x=max(_visible_left(ctx)+8,min(_free_right(ctx)-total-8,q.x-total/2));y=max(8,min(region.height-bh-8,q.y+44*k))
            _card(x,y,tw,bh,k,radius=8,shadow=False)
            _font(x+12*k,y+(bh-fs)/2+2*k,'EXCAMPLE',fs,INK)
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
            _lesson_mm();header=blender_look.header_text(p['step'],t)
            # Boolean headers already name their own phase (Add Cube / Intersect).
            title='' if p['step']['operator']=='mesh.intersect_boolean' or header.startswith(blender_look.OPERATOR_TITLES.get(p['step']['operator'],'\0')) else blender_look.OPERATOR_TITLES.get(p['step']['operator'],'')+'     '
            text=title+header
            left,_,right,top_y=_usable_window(ctx)
            fs=round(19*k);tag=_measure('EXCAMPLE',round(16*k))+20*k
            w=min(right-left,_measure(text,fs)+tag+44*k);h=44*k
            y=top_y-h-60*k
            _rrect(left,y,w,h,8*k,theme['header'])
            _card(left+8*k,y+8*k,tag,h-16*k,k,radius=6,shadow=False,line=0)
            _font(left+18*k,y+(h-16*k)/2+2*k,'EXCAMPLE',round(16*k),INK)
            _font(left+tag+24*k,y+(h-fs)/2+2*k,text,fs,theme['header_text'])
        # 3. Adjust Last Operation panel after confirming.
        rect=_redo_rect(ctx,p)
        if rect and mode=='EDIT':
            x,y,w,h=rect;rows=_redo_rows(p);fs=round(17*k);hh=40*k
            _rrect(x,y,w,h,8*k,theme['panel'])
            _rrect(x,y+h-hh,w,hh,8*k,theme['header'])
            _font(x+14*k,y+h-hh+(hh-fs)/2+2*k,'▾  '+blender_look.OPERATOR_TITLES.get(p['step']['operator'],'Operation'),fs,theme['header_text'])
            tag=_measure('EXCAMPLE',round(15*k))+16*k;th=26*k
            _card(x,y+h+6*k,tag,th,k,radius=6,shadow=False,line=1)
            _font(x+8*k,y+h+6*k+(th-15*k)/2+2*k,'EXCAMPLE',round(15*k),INK)
            for i,(name,value) in enumerate(rows):
                ry=y+h-hh-(i+1)*34*k+4*k
                _font(x+w*.42-_measure(name,fs)-10*k,ry+7*k,name,fs,theme['label'])
                _rrect(x+w*.42,ry,w*.54,28*k,5*k,theme['field'])
                _font(x+w*.42+(w*.54-_measure(value,fs))/2,ry+7*k,value,fs,theme['header_text'])
    finally:
        gpu.state.blend_set('NONE')


def _draw_viewport_pixels():
    if _hud_target(bpy.context):S['callout_button']=None;S['callout_more']=None;S['callout_concept']=None;S['attention_overlay']=None
    player=_hud_target(bpy.context) and not S.get('studio_mode') and S.get('studio_player')
    if _ending():
        _draw_hud()
        if player:_rest_panel();_draw_ending()
        return
    _draw_2d()
    if player and comparing.held(S):_draw_compare_tag()      # nothing of the step's own on top of it
    elif player:
        if not _outline_asked():_draw_teacher_blender_ui()       # nothing lies on the outline while it is drawn
        if not _hand_lit():_draw_outline_marks();_draw_teacher_gesture()
        _draw_bar_value()
        _draw_opening_window_spotlight()
    _draw_hud()
    if player:_draw_orientation_view_frame()
    if player:_draw_orientation_arrow()
    if player:
        _draw_spotlight()       # everything above is dimmed except where to look; the cards below stay bright
        if _hand_lit():_draw_outline_marks();_draw_teacher_gesture()
        _draw_turn_card()
        if not S.get('clip') or S['clip']['todo'][0]['kind']!='callout':_draw_step_banner()      # a callout says enough
        _draw_clip()
        _draw_turn_callouts()
        _draw_drag_hint()
        if not S.get('clip'):_draw_aid_marks();_draw_drawing_marks()
    if _hud_target(bpy.context) and bpy.context.region.type=='WINDOW':
        overlay=S.get('attention_overlay')
        # During the learner's turn the turn card replaces the teacher's card.
        if overlay and not S.get('turn'):overlay()
        _prepare_pictures()


def _toggle_concept():
    """Foundational concept picture (Sketch-Sketch Revolution): a button shows
    only when the beat has one; the picture appears on request and holds playback."""
    cue=S.get('card_more_cue')
    if not S.get('card_concept'):
        S['card_concept']=True;S['tip_hold']=cue
        TEACHER.stop_voice()
        S['playing']=True;S['last_tick']=time.monotonic()
    else:
        S['card_concept']=False
        if not S.get('card_more'):_finish_tip()


def _toggle_tip():
    """Learner asked for (or dismissed) the optional tip on the current card."""
    cue=S.get('card_more_cue')
    if not S.get('card_more'):
        S['card_more']=True;S['tip_hold']=cue
        TEACHER.stop_voice()
        S['playing']=True;S['last_tick']=time.monotonic()
    else:
        S['card_more']=False
        if not S.get('card_concept'):_finish_tip()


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
    S['beat_wait_key']=None
    key=TOUR.acknowledge()
    if key and S.get('guide_save'):
        try:S['guide_save'](key)
        except Exception as exc:S['status']='Guidance progress could not be saved: '+str(exc)
    S['playing']=True;S['last_tick']=time.monotonic()


# --- Turn-taking (Sketch-Sketch Revolution flow, user-approved 2026-12-05) ------
# The teacher demonstrates one turn (an operation, a feature or a decision,
# chosen by the learner), then waits. The target appears on the learner's own
# mesh and their mesh is compared, read-only, with the turn's result.
TURN_CHECK_INTERVAL=.7
TURN_OK_SECONDS=2.5        # check mark; held while "Why?" is open
TURN_SAMPLES=600
FOLLOW_LABELS=viewport_hud.FOLLOW_LABELS
_TARGET_CACHE={}


def _maybe_start_turn(index,now):
    """Called after the clock advanced from step `index`: stop at the end of
    the demonstrated turn unless the learner already finished or skipped it."""
    if _free():return     # Watch mode: the teacher never holds for a turn
    level=_practice_level()
    first,last=engine.turn_bounds(S['lesson'],index,adapt.turn_level(level))
    end=engine.turn_end(S['lesson'],last)
    if index!=last or S['elapsed']<end-1e-6 or S.get('turn_passed')==last:return
    if all(engine.is_given(st) for st in S['lesson']['steps'][first:last+1]):
        return      # a given part (2026-12-17): shown, nothing for the learner to build
    S['elapsed']=end-1e-4
    S['turn']={'first':first,'last':last,'since':now,'ok_at':None,'next_check':now+TURN_CHECK_INTERVAL,'state':'waiting','level':level}
    # Keep authored design context for the completed modeling turn, where it
    # can be compared with the resulting geometry. Do not attach the same
    # step-level rationale to every intermediate mode/tool/selection pause.
    module=_module('design_goal')
    context=module.turn_context(S['lesson'],first,last) if module and hasattr(module,'turn_context') else None
    if context:
        S['turn']['more']=context['reasoning']
        S['turn']['more_image']=context.get('image')
        S['turn']['more_caption']=context.get('caption','')
    pr=_practice()
    if (pr['stats'] or {}).get('last')!=last:pr['stats']={'last':last,'replays':0,'seconds':0.,'wrong_seconds':0.}
    S['turn']['help']=adapt.help_shown(level,pr['stats']['seconds'],'waiting',pr['stats']['wrong_seconds'])
    how=blender_look.DRAG_HOW.get(S['lesson']['steps'][last].get('operator'))
    if level in adapt.FINE_LEVELS and first==last and how and not _subs(S['lesson']['steps'][last]):
        S['turn']['explain']=how            # the drag and the finish, spoken (in _turn_tick) and shown (2026-12-08)


# --- One UI action at a time (user decision 2026-12-08) -----------------------
# Learners do not know Blender. At the finest turn sizes the teacher stops
# inside a step's demonstration, right after each UI action it shows (Tab, the
# tool, the select mode, the selection), and waits until the learner has done
# the same in their own Blender (read only); the operation itself is the turn at
# the end of the step. Larger turn sizes merge these holds (adapt.holds_at).
ACTION_OK_SECONDS=1.3
RESULT_SECONDS=4.      # a result that has to be looked at on the card
ACTION_CHECK_INTERVAL=.35


def _action_points(pos):
    """Hold points the teacher's gesture has just passed in this step."""
    stage=pos['stage'];key=(pos['index'],stage)
    if TEACHER.gesture_key!=key:return []
    done=TEACHER.gesture_progress()>=1.;el=TEACHER.gesture_progress()*TEACHER.gesture_duration()
    late=teacher.tool_after_select(pos['step'])
    if stage=='TOOL':
        return (['mode'] if key==TEACHER.mode_switch_key and el>=.9 else [])+(['tool'] if done and not late else [])
    if stage=='SELECT':
        sm=.7 if key==TEACHER.select_switch_key else 0.
        # Select first, then the tool (script review 2026-12-10): the selection is
        # held as soon as the hand has picked it, the tool once it has clicked it.
        return (['selectmode'] if sm and el>=sm else [])+(['select'] if (el>=sm+.85 if late else done) else [])+(['tool'] if late and done else [])
    return []


def _op_points(pos):
    """The operation's own actions (op_actions) the teacher has shown so far
    in the OPERATE stage: each is held just before the next one starts."""
    if pos['stage']!='OPERATE':return []
    subs=_subs(pos['step'])
    if not subs:return []
    t=max(0.,min(1.,(pos['fraction']-.32)/(.79-.32)))
    return [sub['key'] for sub,(a,b) in zip(subs,op_actions.spans(subs)) if t>=a+.9*(b-a)]


def _stop_at_op_point(old,new):
    """Never step over an operation action's hold point in one tick (a short
    step at high speed would skip the teacher showing it)."""
    if _free() or _practice_level() not in adapt.FINE_LEVELS:return new
    subs=_subs(old['step'])
    if not subs:return new
    held=S.get('held_points') or set();d=float(old['step'].get('duration',10))
    for sub,(a,b) in zip(subs,op_actions.spans(subs)):
        at=old['step_start']+d*(.32+(.79-.32)*(a+.9*(b-a)))+1e-6
        if (old['index'],sub['key']) not in held and S['elapsed']<at<new:return at
    return new


_SUBS_CACHE={}


def _subs(step):
    """op_actions.sub_actions for this step, cached per lesson."""
    key=(id(S.get('lesson')),step.get('id'),id(step))
    if key not in _SUBS_CACHE:
        if len(_SUBS_CACHE)>400:_SUBS_CACHE.clear()
        mm=((S.get('lesson') or {}).get('source_scale') or {}).get('mm_per_unit')
        try:_SUBS_CACHE[key]=op_actions.sub_actions(step,mm)
        except Exception as exc:
            print('[EXCAMPLE] sub-actions:',exc);_SUBS_CACHE[key]=[]
        sw=step.get('part_switch')
        if sw and step.get('mode')=='OBJECT' and _SUBS_CACHE[key]:     # another part: click it first (design stages, 2026-12-18)
            name=sw['part']
            _SUBS_CACHE[key]=[{'key':'pick_part','keycap':'','label':'Click the '+name,'anchor':None,
                               'say':'Now we work on the '+name+' again, so I click it first.',
                               'again':'Click the '+name+'.','you':'Click the '+name,
                               'check':{'type':'obj_pick','place':sw}}]+_SUBS_CACHE[key]
        if _SUBS_CACHE[key] and _object_step(step):
            before,after=hiding.actions(step,outline.plain);_SUBS_CACHE[key]=before+_SUBS_CACHE[key]+after
    return _SUBS_CACHE[key]


_PRESENTATION_CACHE={}


def _module(name):
    loaded=S.get('loaded_tutorial') or {}
    return (loaded.get('modules') or {}).get(name)


def _selection_logic():
    return _module('target_selection') or turn_check


def _verification_logic():
    return _module('verification_recovery') or turn_check


def _action_presentation(step):
    """The modeling-action module owns the teacher/learner card view model."""
    key=(id(S.get('lesson')),step.get('id'),id(step))
    if key not in _PRESENTATION_CACHE:
        if len(_PRESENTATION_CACHE)>400:_PRESENTATION_CACHE.clear()
        module=_module('modeling_action')
        mm=((S.get('lesson') or {}).get('source_scale') or {}).get('mm_per_unit')
        try:
            _PRESENTATION_CACHE[key]=module.present(step,mm) if module else []
        except Exception as exc:
            print('[EXCAMPLE] action presentation:',exc)
            _PRESENTATION_CACHE[key]=[]
    return _PRESENTATION_CACHE[key]


def _presented_action(step,action):
    return next((row for row in _action_presentation(step) if row.get('key')==action),None)


def _sub(step,action):
    return next((x for x in _subs(step) if x['key']==action),None)


def _learner_parts():
    """Read-only: the learner's active mesh as {'count', 'sig', 'lo', 'hi',
    'sel_lo', 'sel_hi'} in object space times object scale, or None."""
    try:
        win,_,_=_learner_window()
        obj=win.view_layer.objects.active if win else None
        if obj is None or obj.type!='MESH':return None
        if obj.mode=='EDIT':
            import bmesh
            bm=bmesh.from_edit_mesh(obj.data);bm.verts.index_update();items=[(v.co,v.select) for v in bm.verts]
            edges=[(e.verts[0].index,e.verts[1].index) for e in bm.edges]
        else:
            items=[(v.co,v.select) for v in obj.data.vertices];edges=[tuple(e.vertices) for e in obj.data.edges]
        placed=_as_teacher(obj);pts=[(tuple(placed(c)),sel) for c,sel in items]
        if not pts:return None
        box=lambda ps:([min(p[i] for p in ps) for i in range(3)],[max(p[i] for p in ps) for i in range(3)]) if ps else (None,None)
        lo,hi=box([p for p,_ in pts]);slo,shi=box([p for p,sel in pts if sel])
        return {'obj':obj.name,'count':len(pts),'sig':_learner_signature(),'lo':lo,'hi':hi,'sel_lo':slo,'sel_hi':shi,
                'islands':op_actions.islands(len(pts),edges),'last_op':_learner_last_op()}
    except Exception:return None


LAST_OP_PROPS=('angle','steps','dupli','center','axis','inside')


def _learner_last_op():
    """Read-only: Blender's record of the learner's last operation and the
    settings it ran with (what the Adjust panel shows), or None."""
    try:
        ops=bpy.context.window_manager.operators
        if not len(ops):return None
        op=ops[-1];out={'id':op.bl_idname}
        for k in LAST_OP_PROPS:
            if k in op.properties.bl_rna.properties.keys():
                v=getattr(op.properties,k)
                out[k]=tuple(v) if hasattr(v,'__len__') else v
        return out
    except Exception:return None


def _refresh_op_ref(index):
    """Take the learner's current selection as the operation's start, unless
    the learner has already added geometry in this step. A step that starts by
    picking another part measures from that part, not the one before it."""
    now=_learner_parts();refs=S.setdefault('op_ref',{});ref=refs.get(index)
    if now is None:return
    # Watching a step again after doing it: it is still done, measured from where it really began.
    if ref and ref.get('kept') and ref.get('obj')==now.get('obj') and any(_sub_done(index,x['key']) for x in _subs(S['lesson']['steps'][index]) if x['check']['type'] in ('axis_factor','axis_move')):return
    if ref is None or ref.get('obj')!=now.get('obj'):refs[index]=now     # a part picked in this step starts afresh
    elif now['count']==ref['count']:ref.update(sel_lo=now['sel_lo'],sel_hi=now['sel_hi'])
    # Scaling, moving and turning never change the number of points: another count means the learner put the
    # shape right (or undid something) after the step began, so the old start no longer says anything.
    elif now['count']<ref['count'] or S['lesson']['steps'][index].get('operator','').startswith('transform.'):refs[index]=now


def _teacher_span(index):
    vs=S['lesson']['steps'][index]['frames'][0]['vertices']
    return max(max(v[i] for v in vs)-min(v[i] for v in vs) for i in range(3)) or 1.


def _sub_done(index,action):
    """Read-only: has the learner done this operation action (op_actions check)?"""
    sub=_sub(S['lesson']['steps'][index],action)
    if sub is None:return False
    spec=sub['check']
    if spec['type']=='match':
        try:return _check_turn(index,index)[0]=='match'
        except Exception:return False
    if spec['type']=='tool':return _learner_tool_id()==spec['id']
    if spec['type']=='tool_setting':return _tool_setting(spec)==spec['value'] or _sub_done(index,'use')
    if spec['type']=='outline':return outline_drawing.done(spec['what'],S['lesson']['steps'][index],_outline_state())
    if spec['type'].startswith(('obj_','mod_','curve_')):   # whole-part checks: placement, modifier stack, curve points
        try:
            if action=='mod_add':return _object_check(spec) and following.modifier_added(S['lesson']['steps'],index,_modifier_count(index),(S.get('mods_before') or {}).get(index))
            if action in ('add','draw','part_place') and _shape_spec(index):
                found=_new_part(index)
                return found is not None and (found[1] is None or action!='part_place' and isinstance(found[1],tuple))
            return _object_check(spec)
        except Exception:return False
    ref=(S.get('op_ref') or {}).get(index);now=_learner_parts()
    if ref is None or now is None:return False
    return op_actions.check(spec,ref,now,_teacher_span(index))


def _tool_setting(spec):
    """The value the learner's own tool has in its bar, or None while another tool is picked. Read-only."""
    if _learner_tool_id()!=spec['tool']:return None
    tool=_learner_window()[0].workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
    return getattr(tool.operator_properties(spec['operator']),spec['name'])


def _shape_spec(index):
    """What a step that adds a cube, cylinder or cone starts from (actions.PRIMITIVE_SHAPES); None for other steps."""
    step=S['lesson']['steps'][index];sub=_sub(step,{'object.primitive_add':'add','object.primitive_draw':'draw'}.get(step.get('operator')))
    return sub['check'] if sub and sub['check'].get('shape') else None


def _new_part(index):
    """(object, new_shape.wrong) for the part the learner added in this step, or None. Read-only."""
    spec=_shape_spec(index);win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if spec is None or obj is None or obj.type!='MESH' or obj.mode!='OBJECT':return None
    mesh=obj.data;m=obj.matrix_world;at=m.translation
    wrong=_drawn_wrong(obj,spec) if spec['type']=='obj_drawn' else 'shape' if len(mesh.vertices)>1000 else new_shape.wrong(spec['kind'],spec['shape'],[tuple(m@v.co-at) for v in mesh.vertices],[h-w for h,w in zip(at,spec['location'])])
    before=(S.get('parts_before') or {}).get(index)
    return (obj,wrong) if before is not None and obj.name not in before or wrong is None and len(_scene_parts())>=spec['objects'] else None


FACE_ANGLE=math.radians(12)


def _drawn_wrong(obj,spec):
    """What is not right yet about a shape drawn on a face: None, new_shape.drawn's word, or the panel's row to change. Read-only."""
    shape=spec['shape'];points=_world_points(obj);wide=max(new_shape.sizes(shape)[:2])
    if points is None or len(points)>1000:return 'away'
    turned=Euler(spec['rotation'],'XYZ').to_matrix();up=turned.col[2].copy();mine=obj.matrix_world.to_3x3().col[2].normalized();half=new_shape.sizes(shape)[2]/2
    foot=Vector(spec['location'])+TEACHER.offset-up*half
    if up.angle(mine)<FACE_ANGLE:turned=up.rotation_difference(mine).to_matrix()@turned;up=mine      # it stands on the learner's own face, turned by eye
    back=(Matrix.Translation(foot+up*half)@turned.to_4x4()).inverted()
    wrong=new_shape.drawn([tuple(back@Vector(p)) for p in points],shape,
                          max(op_actions.TOL_DRAG*wide,min(op_actions.TOL_PLACE*_model_span(),op_actions.TOL_SMALL*wide)))
    sides=len(points)//2
    if 'vertices' not in shape:return wrong
    return wrong or (('vertices',shape['vertices']) if sides!=shape['vertices'] and min(sides,shape['vertices'])<new_shape.ROUND else None)


def _add_panel(area):
    """Blender's small "Add Cylinder" panel, bottom left: its region, or None. Read-only."""
    return next((r for r in area.regions if r.type=='HUD' and r.width>1 and r.height>1),None) if area else None


def _panel_ask(ctx):
    """The one box to change now in that panel: {'region', 'box' in its pixels, 'text'}, or None."""
    turn=S.get('turn') or {};index=turn.get('first')
    if turn.get('phase')!='you' or index in (None,START) or not _shape_spec(index):return None
    found=_new_part(index);region=_add_panel(ctx.area)
    if not found or region is None or found[1] in (None,'shape'):return None
    spec=_shape_spec(index);row,value=found[1];ui=ctx.preferences.system;unit=properties_guide.unit(ui.ui_scale,ui.pixel_size)
    folded=region.height<2.2*unit;middle,high=new_shape.place(spec['shape'],None if folded else row,region.height/unit)
    mm=(S['lesson'].get('source_scale') or {}).get('mm_per_unit')
    if folded:text='Click here to open its numbers'
    elif row in 'xyz':text=f"Location {row.upper()}  ▸  {op_actions._len(spec['location']['xyz'.index(row)],mm)}"
    else:text=f"{op_actions.PRIMITIVE_LABELS.get(row,row.title())}  ▸  {value if row=='vertices' else op_actions._len(value,mm)}"
    return {'region':region,'box':(2,region.height-(middle+high/2)*unit,region.width-4,high*unit),'text':text}


def _follow_added(turn,step):
    """Another shape than the one asked for, or its small panel is gone while its numbers are not right. Read-only."""
    if not _shape_spec(turn['first']):return None
    found=_new_part(turn['first']);kind=str(step['args']['kind']).title()
    if not found or found[1] is None:return None
    if found[1]=='shape':return following.other_modifier(found[0].name,kind)
    if isinstance(found[1],str):return following.drawn(found[1])
    if _add_panel(_learner_window()[1]):turn.pop('panel_gone',None);return None
    since=turn.setdefault('panel_gone',time.monotonic())
    return following.add_again(kind.lower()) if time.monotonic()-since>1. else None


def _modifier_count(index):
    """Read-only: how many modifiers of the kind this step adds the learner's part has now; None for other steps."""
    step=S['lesson']['steps'][index]
    if step.get('operator')!='object.modifier_add':return None
    sub=_sub(step,'mod_add')
    if sub is None:return None
    return max((sum(m.type==step['args'].get('type') for m in it[0].modifiers) for it in _scene_parts() if _same_place(it,sub['check']['place'])),default=0)


def _object_step(step):
    """A whole-part operation in Object Mode (project lessons, 2026-12-16), or
    a curve's points moved in Edit Mode (curves, 2026-12-19): both are taught
    by their own actions and checked on the learner's parts."""
    return (step or {}).get('mode') in ('OBJECT','EDIT_CURVE')


def _curve_edit(step):
    return (step or {}).get('mode')=='EDIT_CURVE'


def _action_applies(step,action):
    op=step.get('operator');sel=step.get('select')
    if action=='mode':return step.get('mode','EDIT_MESH') in ('EDIT_MESH','OBJECT','EDIT_CURVE')
    if _object_step(step) and action in ('tool','selectmode','select'):return False
    if action=='tool':return bool(teacher.TOOL_IDS.get(op))   # Scale/Move too: their handles are dragged (2026-12-10)
    if action=='selectmode':
        return op not in blender_look.HOVER_OPERATORS and sel not in ('keep','linked','loose_parts','copies')
    if action=='select':
        return op not in blender_look.HOVER_OPERATORS and (bool(_selection_logic().selection_target(step)) or sel in ('all_faces','all_edges','all_verts'))
    return _sub(step,action) is not None


def _learner_edit_mesh():
    win,_,_=_learner_window()
    obj=win.view_layer.objects.active if win else None
    return (win,obj) if obj is not None and obj.type=='MESH' and obj.mode=='EDIT' else (win,None)


def _learner_vert_count():
    try:
        _,obj=_learner_edit_mesh()
        if obj is None:return None
        import bmesh
        return len(bmesh.from_edit_mesh(obj.data).verts)
    except Exception:return None


def _action_done(index,action,turn=None):
    """Read-only: has the learner done this UI action in their own Blender?"""
    step=S['lesson']['steps'][index]
    if action=='look':return _target_in_sight(index) or _action_done(index,'select',turn)
    if _object_step(step):
        win,_,_=_learner_window()
        active=win.view_layer.objects.active if win else None
        if action=='mode' and _curve_edit(step):      # Edit Mode on this curve
            return (active is not None and active.type=='CURVE' and active.mode=='EDIT'
                    and (not step.get('part_switch') or _is_part(active,step['part_switch'])))
        if action=='mode':return active is None or active.mode=='OBJECT'
        if action=='pick' and step['operator']=='object.duplicate' and any(_sub_done(index,k) for k in ('copy_move','copy_here')):return True      # copied: now the copy is selected
        return _sub_done(index,action)
    win,obj=_learner_edit_mesh()
    if action=='mode' and obj is not None and step.get('part_switch'):   # Edit Mode on the right part
        return _is_part(obj,step['part_switch'])
    if action=='mode':return obj is not None
    if obj is None:return False
    if action=='tool':
        if _learner_tool_id()==teacher.TOOL_IDS.get(step['operator']):return True
        return bool(turn) and turn.get('verts') is not None and _learner_vert_count()!=turn['verts']   # used the shortcut: it already ran
    if action=='selectmode':
        sm=tuple(win.scene.tool_settings.mesh_select_mode)
        return sm==tuple(m==blender_look.select_mode(step.get('select')) for m in blender_look.SELECT_MODES)
    if action=='select':
        if step.get('select') in ('all_faces','all_edges','all_verts'):
            import bmesh
            bm=bmesh.from_edit_mesh(obj.data)
            return bool(bm.verts) and all(v.select for v in bm.verts)
        sel=_selection_progress(index,index)
        return bool(sel) and sel[1]>0 and sel[0]==sel[1] and not sel[2]
    return _sub_done(index,action)


ACTION_ANCHORS={'mode':'mode','selectmode':'selectmode','select':'model','look':'model'}


def _looking():
    """The view has to be turned first: the side to click faces away."""
    turn=S.get('turn') or {};needs=list(turn.get('needs') or ())
    if 'look' not in needs or turn.get('ok_at'):return False
    return all(_action_done(turn['first'],a,turn) for a in needs[:needs.index('look')]) and not _action_done(turn['first'],'look',turn)


def _target_in_sight(index):
    """Read-only: does the learner's view show the side to click?"""
    try:
        _,area,_=_learner_window()
        eye=area.spaces.active.region_3d.view_matrix.inverted().translation
        offset=TEACHER.offset
        return camera.in_sight(S['lesson']['steps'][index]['frames'][0],tuple(e-o for e,o in zip(eye,offset)))
    except Exception:return True


def _action_text(step,action):
    sub=_sub(step,action)
    if sub:return sub['label']
    if action=='look':return 'Turn the view  ▸  hold the mouse wheel and drag'
    if action=='mode' and step.get('part_switch') and (_curve_edit(step) or not _object_step(step)):
        return 'Object Mode  ▸  click the '+step['part_switch']['part']+'  ▸  Edit Mode'
    if action=='mode':return 'Mode menu  ▸  '+('Object Mode' if _object_step(step) and not _curve_edit(step) else 'Edit Mode')
    if action=='tool':return (step.get('tool') or 'Tool')+'  ·  in the toolbar'
    if action=='selectmode':
        m=blender_look.select_mode(step.get('select'))
        return blender_look.SELECT_LABELS[m]+' select  ·  at the top'
    if step.get('select') in ('all_faces','all_edges','all_verts'):return 'Select  ▸  All'
    t=_selection_logic().selection_target(step)
    n=len(t['mids']) if t else 1
    if t and n>1:return f'Select the {n} flashing {t["kind"]}'   # e.g. the four Bevel edges, not "the flashing edge"
    return 'Click the flashing '+((t['kind'][:-1]) if t else 'part')


def _action_explain(step,action,first):
    """What the teacher does and why, in the teacher's voice, said while the
    hand does it (user script review 2026-12-10: like a person, no key lists;
    a concept in full the first time and shorter later).
    The learner's own instruction is _you_line."""
    presented=_presented_action(step,action)
    sub=_sub(step,action)
    hand=op_actions.hand_lines(step,sub) if sub and step.get('do') else None
    if hand:return hand[0]
    if presented:
        if first:return presented['teacher']
        if sub:return sub['again']
    if sub:return sub['say'] if first else sub['again']
    if action=='look':
        return ('The place we need is on the side we cannot see. I hold the mouse wheel down and drag, and the view turns around the model. The model itself does not move.'
                if first else 'It is on the hidden side, so I turn the view.')
    if action=='mode' and _curve_edit(step) and not step.get('part_switch'):
        return ('A curve is shaped by its control points. In Edit Mode I can click them and move them. I switch to Edit Mode up here.'
                if first else 'Edit Mode, to reach the curve\'s points.')
    if action=='mode' and _object_step(step) and not _curve_edit(step):
        return ('Object Mode works with whole parts: adding them, turning them and copying them. I switch to Object Mode up here.'
                if first else 'Back to Object Mode.')
    if action=='mode' and step.get('part_switch'):
        name=step['part_switch']['part']
        return ('Edit Mode changes one part at a time. To work on the '+name+', I go back to Object Mode, click the '+name+', and switch to Edit Mode again.'
                if first else 'Object Mode, click the '+name+', Edit Mode.')
    if action=='mode':
        return ('Edit Mode lets us change the shape itself: its points, edges and faces. I switch to Edit Mode up here.'
                if first else 'Back to Edit Mode.')
    if action=='tool':
        name=step.get('tool') or blender_look.OPERATOR_TITLES.get(step.get('operator'),'the tool')
        intro=str(step.get('tool_intro') or '').strip()
        return ((intro+' ' if intro else '')+'I click '+name+' in the toolbar on the left.') if first else 'I click '+name+' in the toolbar.'
    if action=='selectmode':
        m=blender_look.select_mode(step.get('select'));label=blender_look.SELECT_LABELS[m]
        kind={'VERT':'points','EDGE':'edges','FACE':'whole faces'}[m]
        return ('Up here you choose what a click picks: a point, an edge, or a whole face. We want to change '+kind+', so I click '+label+'.'
                if first else 'This time we need '+kind+', so I click '+label+'.')
    said=str(step.get('select_say') or '').strip()
    if said:return said
    if step.get('select') in ('all_faces','all_edges','all_verts'):
        return 'I select every face of the starting cube; the faces we can change turn orange.'
    t=_selection_logic().selection_target(step)
    kind=t['kind'] if t else 'parts';one=kind[:-1];n=len(t['mids']) if t else 1
    return 'I click the '+one+' that changes'+(', then hold Shift and click the others.' if n>1 else '.')


def _you_do(step,action,spoken=True):
    """The learner's instruction for one action: plain words, no 'Your turn'
    (user feedback 2026-12-10); the mouse first, keys only as an aside."""
    presented=_presented_action(step,action)
    sub=_sub(step,action)
    hand=op_actions.hand_lines(step,sub) if sub and step.get('do') else None
    if hand:return hand[1].rstrip('.')
    if presented:return presented['learner'].replace('Your turn: ','').rstrip('.')
    if sub:return sub['you'].replace('Your turn: ','').rstrip('.')
    if action=='look':
        return ('hold the mouse wheel down and drag, until you see the flashing part from the front'
                +('' if spoken and _practice().get('looked') else '. No wheel? Drag the ball with the coloured dots at the top right'))
    if action=='mode' and _object_step(step) and not _curve_edit(step):return 'switch to Object Mode in the menu at the top left'
    if action=='mode' and step.get('part_switch'):
        return 'switch to Object Mode, click the '+step['part_switch']['part']+', then switch to Edit Mode'
    if action=='mode':return 'switch to Edit Mode in the menu at the top left'
    if action=='tool':
        name=step.get('tool') or blender_look.OPERATOR_TITLES.get(step.get('operator'),'the tool')
        tid=teacher.TOOL_IDS.get(step.get('operator'))
        if tid and not _ui_exact(('tool',tid)):
            return 'click '+name+' in the toolbar on the left (hold the pointer over a button to see its name)'
        return 'click '+name+' in the toolbar on the left'
    if action=='selectmode':
        m=blender_look.select_mode(step.get('select'));label=blender_look.SELECT_LABELS[m]
        if not _ui_exact('selectmode'):   # no shortcut fallback (user 2026-12-10): say where the buttons are
            return 'click the '+label+' button: the three small buttons at the top, next to the Edit Mode menu'
        return 'click the '+label+' button at the top'
    if step.get('select')=='all_faces':return 'select every face; check that the whole mesh turns orange'
    if step.get('select') in ('all_edges','all_verts'):return 'select every '+('edge' if step.get('select')=='all_edges' else 'vertex')+'; check that the whole mesh turns orange'
    t=_selection_logic().selection_target(step)
    kind=t['kind'] if t else 'parts';one=kind[:-1];n=len(t['mids']) if t else 1
    return ('select the '+str(n)+' flashing '+kind+', holding Shift for the others' if n>1
            else 'click the flashing '+one)


def _you_line(step,needs):
    lines=[];tool=None
    for action in needs:
        line=_you_do(step,action);take,found,rest=line.partition(' from the toolbar on the left')
        if found and take==tool:line=rest.lstrip(', ').removeprefix('and ')      # the same tool again: only what to do with it
        elif found:tool=take
        lines.append(('then '+line[:1].lower()+line[1:] if lines else line)+'.')
    return ' '.join(x[:1].upper()+x[1:] for x in lines)


def _action_anchor(step,action):
    presented=_presented_action(step,action)
    if presented:
        cue=presented.get('card',{}).get('cue') or {}
        if cue.get('anchor') is not None:return cue['anchor']
    sub=_sub(step,action)
    if sub:return sub['anchor'] or 'model'
    return ACTION_ANCHORS.get(action,'tool:'+step['operator'])


def _action_items(turn):
    step=S['lesson']['steps'][turn['first']]
    items=[]
    for action in turn['needs']:
        presented=_presented_action(step,action)
        card=presented.get('card') if presented else None
        sub=_sub(step,action)
        items.append({'key':action,'text':_action_text(step,action),'anchor':_action_anchor(step,action),
                      'point':sub.get('point') if sub else None,
                      'visual_cue':card.get('cue') if card else None,
                      'done':_action_done(turn['first'],action,turn)})
    return items


AHEAD_CHECK_INTERVAL=.7


def _signatures(index):
    """Fingerprints of what the step is about to change: the active mesh, or the part the learner is first sent to
    (found in the thigh, 2027-01-01: another part than before counted as a changed one, and its rounding was never asked for)."""
    place=S['lesson']['steps'][index].get('part_switch')
    return [_learner_signature(it[0]) for it in _scene_parts() if _same_place(it,place)] if place else [_learner_signature()]


def _untouched(index):
    """Nothing was changed since the teacher began this step."""
    return _learner_signature() in (S.get('step_sigs') or {}).get(index,())


def _learner_signature(obj=None):
    """Cheap read-only fingerprint of the learner's active mesh, or of `obj`."""
    try:
        win,_,_=_learner_window()
        obj=obj or (win.view_layer.objects.active if win else None)
        if obj is None or obj.type!='MESH':return None
        verts,faces=_learner_points(obj)
        # Face winding too: Recalculate Outside / Flip change nothing else.
        turn=sum(sum((verts[f[(k+1)%len(f)]]-verts[f[k]]).cross(verts[f[(k+2)%len(f)]]-verts[f[k]]).z for k in range(len(f)-2))
                 for f in faces[:4000] if len(f)>2)
        return (len(verts),len(faces),round(sum(v.x+2*v.y+3*v.z for v in verts),4),
                round(sum(v.x*v.x+2*v.y*v.y+3*v.z*v.z for v in verts),4),   # sums alone miss a scale about the centre
                round(turn,4))
    except Exception:return None


def _learner_ahead(index,now):
    """The learner did the whole step in one go (tool, selection, drag) before
    the teacher finished showing it: count it as done and skip the teacher's
    demonstration to its reason (WHY). Reads the learner's mesh only."""
    if now<S.get('ahead_check',0.) or TEACHER.voice_pending():return False   # never cut a sentence
    S['ahead_check']=now+AHEAD_CHECK_INTERVAL
    try:state=_check_turn(index,index)[0]
    except Exception:return False
    if state!='match':return False
    # A part added inside the model (a cutter) is invisible to the shape check:
    # the operation's own actions must be done too (found in the 64-step enclosure, 2026-12-08).
    if not all(_sub_done(index,sub['key']) for sub in _subs(S['lesson']['steps'][index]) if sub['check']['type']!='match'):return False
    turn=S.get('turn')
    if turn and turn.get('action') and turn.get('phase')=='you' and not turn['ok_at']:
        turn.update(ok_at=now,state='match',fix=None,ahead=True);return True       # first the card says that it is right (user request 2026-12-28)
    if turn and turn.get('action'):S['turn']=None
    TEACHER.gesture_frozen=None
    pr=_practice();_keep_rest(index,not pr.pop('action_skips',None))
    pr['done']=index;pr['stats']=None;S['turn_passed']=index
    _log_turn({'result':'ahead','first':index,'last':index,'level':adapt.START_LEVEL})
    lesson=S['lesson']
    why=engine.step_start(lesson,index)+float(lesson['steps'][index].get('duration',10))*engine.STAGES[-1][1]
    if S['elapsed']<why:S['elapsed']=why
    S['last_tick']=now
    return True


def _step_intro(pos,now):
    """Before a step is shown, the teacher says which step and what it does
    ('Step 2 of 8: Split the top for the back support.'), spoken and shown in
    the top banner; the demonstration waits until it is said (2026-12-08)."""
    i=pos['index']
    if S.get('intro_done')!=i:
        if pos['stage']!='TOOL':S['intro_done']=i;return False      # arrived mid-step: banner only
        if TEACHER.voice_pending():TEACHER.gesture_since=now;return True   # wait for the last sentence
        S['intro_done']=i;S['intro_speaking']=True
        TEACHER.narrate({'index':('intro',i),'stage':'TOOL'},float(bpy.context.window_manager.excadmple_speed),
                        S['lesson'],text_override=_step_intro_text(i))
    if S.get('intro_speaking'):
        if TEACHER.voice_pending():
            TEACHER.gesture_since=now;S['last_tick']=now;return True    # the hand starts after the sentence
        S['intro_speaking']=False;TEACHER.gesture_since=now
    return False


def _play_clips(pos,now):
    """The author's clips before a step (clips.py): the teacher says one thing about the mode or
    the tool, then the step is shown. True while one plays. View and drawing only."""
    i=pos['index']
    if S.get('clips_done')==i:return False
    c=S.get('clip')
    if c is None or c['step']!=i:
        todo=clips.by_step(S['lesson']).get(i) if pos['stage']=='TOOL' else None    # arrived mid-step: none
        if not todo:S['clips_done']=i;S['clip']=None;return False
        c=S['clip']={'step':i,'todo':todo,'n':-1,'t':0.,'last':now}
    if TEACHER.voice_pending() and c['n']<0:TEACHER.gesture_since=now;S['last_tick']=now;return True    # wait for the last sentence
    speed=float(bpy.context.window_manager.excadmple_speed)
    c['t']+=max(0.,min(.12,now-c['last']))*speed;c['last']=now
    if c['n']<0 or (c['t']>=c['todo'][c['n']]['sec'] and not TEACHER.voice_pending()):
        if c['n']>=0 and c['todo'][c['n']]['kind']=='mode':c['mode_shown']=TEACHER.mode_switch_key==(i,'TOOL')
        c['n']+=1;c['t']=0.
        if c['n']>=len(c['todo']):
            S['clips_done']=i;S['clip']=None;S['last_tick']=now;TEACHER.gesture_frozen=None
            TEACHER.gesture_since=now-(.9 if c.get('mode_shown') else 0.)      # the way to the mode menu was just shown
            return False
        clip=c['todo'][c['n']]
        TEACHER.narrate({'index':('clip',i,c['n']),'stage':'CLIP'},speed,S['lesson'],text_override=clip['say'])
    clip=c['todo'][c['n']]
    TEACHER.gesture_since=now;TEACHER.gesture_frozen=None
    if TEACHER.mode_switch_key==(i,'TOOL'):        # the hand waits on the mode menu; then it holds the tool
        if clip['kind']=='mode':TEACHER.gesture_frozen=min(.89,c['t'])
        elif clip['kind']=='tool' or c.get('mode_shown'):TEACHER.gesture_frozen=.9
    if clip['kind']=='tool':
        frames=pos['step']['frames'];TEACHER.frame=frames[round(clips.tool_progress(c['t']/clip['sec'])*(len(frames)-1))]
    S['last_tick']=now
    return True


def _maybe_callout(index,now):
    """The clock leaves step `index`, done by the teacher and the learner: the author's callout about it comes first."""
    end=engine.turn_end(S['lesson'],index)
    if S.get('callout_done')==index or S['elapsed']<end-1e-6:return
    S['callout_done']=index;clip=clips.callouts(S['lesson']).get(index)
    if not clip:return
    S['elapsed']=end-1e-4
    S['clips_done']=None;S['clip']={'step':index,'todo':[clip],'n':-1,'t':0.,'last':now}
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found:return
    view=found[1].spaces.active.region_3d;spot=Vector(clip['at'])+TEACHER.offset;at=location_3d_to_region_2d(found[2],view,spot)
    with bpy.context.temp_override(window=found[0],area=found[1],region=found[2]):left,bottom,right,top=_usable_window(bpy.context)
    if at is None or not (left+20*_k()<at.x<right-20*_k() and bottom+20*_k()<at.y<top-20*_k()):       # out of the picture: the view goes there, with the work
        work=camera.work_target(S['lesson']['steps'],index,_model_sphere(S['lesson'])[1]);centre=(Vector(work[0])+Vector(clip['at']))/2 if work else Vector(clip['at'])
        reach=(Vector(clip['at'])-centre).length+(work[1] if work else 0.)
        TEACHER.request_focus(('callout',index),tuple(centre+TEACHER.offset),max(4.2*reach,work[2] if work else 0.),None,found[1])


CLIP_EDGE=(.96,.62,.04,1)      # orange: what the author emphasizes, as in the Studio


CLIP_ICONS=Path(__file__).resolve().parent.parent/'visuals'/'icons'


def _step_icon(x,y,size,index,k,letter):
    """The step's tool as Blender draws it, a letter only where there is no picture."""
    name=clips.icon(S['lesson'],index);picture=_picture_file(CLIP_ICONS/(name+'.icon')) if name else None
    _tool_icon(x,y,size,None if picture else TEACHER.tool_id,k,'' if picture else letter)
    if picture:_draw_texture(picture[0],x+size*.14,y+size*.14,size*.72,size*.72)


def _draw_clip():
    """What the teacher says in a clip, large, with the tool's own icon and key (draw-only)."""
    c=S.get('clip')
    if not c or c['n']<0 or not S['lesson'] or S.get('turn') or S.get('overview_active'):return
    clip=c['todo'][c['n']];step=S['lesson']['steps'][c['step']]
    if clip['kind']=='callout':return _draw_callout(c,clip)
    ctx=bpy.context;k=_k();left,bottom,right,top=_card_window(ctx)
    pad=18*k;fs=round(21*k);small=round(16*k);icon=64*k if clip['kind']=='tool' else 0
    room=min(620*k,right-left-24*k)-2*pad-(icon+pad if icon else 0)
    if room<120*k:return
    head='';name=_tool_name(c['step'])
    if clip['kind']=='tool':
        key=str(step.get('shortcut') or '').strip();head=name+('   '+key if key else '')
    lines=_wrap_px(attention.without_name(clip['say'],name if head else ''),room,fs,5)
    text_h=len(lines)*fs*1.4+(small*1.7 if head else 0);h=max(text_h,icon)+2*pad
    w=max([_measure(l,fs) for l in lines]+[_measure(head,small) if head else 0])+2*pad+(icon+pad if icon else 0)
    x=left+(right-left-w)/2;y=bottom+36*k
    gpu.state.blend_set('ALPHA')
    try:
        _card(x,y,w,h,k,border=CLIP_EDGE,line=3)
        tx=x+pad;ty=y+h-pad
        if icon:
            _toolbar_entries(ctx)
            _step_icon(tx,y+(h-icon)/2,icon,c['step'],k,(str(step.get('shortcut') or '') or str(step.get('tool') or ' '))[:1].upper())
            tx+=icon+pad
        if head:_font(tx,ty-small,head,small,ACCENT);ty-=small*1.7
        for n,l in enumerate(lines):_font(tx,ty-fs-n*fs*1.4+fs*.12,l,fs,INK)
    finally:gpu.state.blend_set('NONE')


def _draw_callout(c,clip):
    """The author's sentence beside the model, with a line to the spot it is about, as in the Studio (draw-only)."""
    ctx=bpy.context;k=_k();left,bottom,right,top=_card_window(ctx);region=ctx.region
    right=min(right,_free_right(ctx));top=min(top,_visible_top(ctx))      # beside the panel, not on it
    at=location_3d_to_region_2d(region,ctx.region_data,Vector(clip['at'])+TEACHER.offset)
    pad=16*k;fs=round(20*k);lines=_wrap_px(clip['say'],min(330*k,(right-left)*.4),fs,5)
    w=max(_measure(l,fs) for l in lines)+2*pad;h=len(lines)*fs*1.4+2*pad-fs*.3
    middle=(left+right)/2;beside=c.get('left')
    if at is not None and (beside is None or (at.x<left+(right-left)*.38 if beside else at.x>left+(right-left)*.62)):beside=c['left']=at.x>middle
    x=left+24*k if beside in (True,None) else right-24*k-w
    y=top-(64 if beside in (True,None) else 24)*k-h      # below Blender's own words in the corner
    if at is not None and at.y>y-40*k:y=max(bottom+30*k,at.y-60*k-h)       # the spot is high up: the words go below it
    gpu.state.blend_set('ALPHA')
    try:
        if at is not None:
            my=y+h/2;edge=x+w if beside else x;clear=at.x>edge+10*k if beside else at.x<edge-10*k
            road=[(edge,my),(at.x,my),(at.x,at.y)] if clear else [(max(x+14*k,min(x+w-14*k,at.x)),y if at.y<my else y+h),(at.x,at.y)]
            gpu.state.line_width_set(3*k);blender_draw.segments(road,CLIP_EDGE)
            _disc(at.x,at.y,8*k,(1,1,1,1));_disc(at.x,at.y,6*k,CLIP_EDGE);gpu.state.line_width_set(1)
        _card(x,y,w,h,k,border=CLIP_EDGE,line=3)
        for n,l in enumerate(lines):_font(x+pad,y+h-pad-fs*.85-n*fs*1.4,l,fs,INK)
    finally:gpu.state.blend_set('NONE')


def _step_intro_text(i):
    """Said before a step is shown: the reason first, like a person ("So the
    stand won't tip over, it needs a wide, low base, like this."), from the
    step's `intro`; else its title (user script review 2026-12-10)."""
    st=S['lesson']['steps'][i]
    intro=str(st.get('intro') or '').strip();save=_save_hint(i)
    if save:return save+' '+_step_label(i)+'.'
    if intro:return intro
    module=_module('design_goal')
    try:
        view=module.present(S['lesson'],i) if module else None
        if view and view.get('reasoning') and view.get('source') in ('authored-example','author-recorded','author-written'):
            return str(view['reasoning']).strip()
    except Exception as exc:
        print('[EXCAMPLE] design-goal presentation:',exc)
    return _step_label(i)+'.'


def _save_hint(i):
    """At the start of a section, while the learner's work is not saved: a good moment to save it. Without
    their file there is nothing to go on with next time (user goal 2026-12-25). Read-only."""
    lesson=S['lesson']
    if not lesson.get('project') or not bpy.data.is_dirty:return ''
    starts={(x.get('step_ids') or (None,))[0] for d in engine.design_decisions(lesson) for x in d.get('sections') or ()}
    return 'Good moment to save: press Ctrl+S.' if i and lesson['steps'][i].get('id') in starts else ''


def _tool_name(index):
    """The tool as the panel calls it: a modifier by its own name (Array), not 'Modifier'."""
    step=S['lesson']['steps'][index]
    return outline.tool_of(S['lesson'],index)[1] if step['operator'] in ('object.modifier_add','object.modifier_set') else str(step.get('tool') or '')


def _step_banner(ctx):
    """(rect, text, size) of the step's title at the top of the view, or None."""
    if not S['lesson'] or S.get('overview_active') or S.get('turn') or S.get('intro_done') is None:return
    if S['intro_done']>=len(S['lesson']['steps']):return
    k=_k();left,bottom,right,top=_usable_window(ctx);right=min(right,_free_right(ctx))
    text=_save_hint(S['intro_done']) or _step_label(S['intro_done']);fs=round(17*k);pad=14*k
    said,when=S.get('hand_says') or ('',0)
    if text==said and time.monotonic()-when<.5:return       # the hand says it already
    kind='right' if S.get('turn_passed')==S['intro_done'] else 'watch'
    w=_measure(text,fs)+2*pad+_verdict_wide(kind,24*k)+10*k;h=fs+2*pad
    return (left+(right-left-w)/2,top-h-56*k,w,h),text,fs,kind


def _draw_step_banner():
    """Which step the teacher is showing, at the top of the viewport (draw-only)."""
    banner=_step_banner(bpy.context);k=_k()
    if not banner:return
    (x,y,w,h),text,fs,kind=banner
    gpu.state.blend_set('ALPHA')
    try:
        th=24*k;_card(x,y,w,h,k);_draw_verdict(x+14*k,y+(h-th)/2,th,kind,k);_font(x+24*k+_verdict_wide(kind,th),y+16*k,text,fs,INK)
    finally:gpu.state.blend_set('NONE')


LATE_POINTS=('tool','select')    # held only once the teacher has finished explaining that stage


def _late_points(step):
    """With the tool after the selection, the selection is held mid-gesture
    (before the hand goes to the toolbar) and only the tool waits for the end."""
    return ('tool',) if teacher.tool_after_select(step) else LATE_POINTS


def _soon(pos,held):
    """The next action of this stage if its gestures are shown sentence by sentence: it is not shown once more in silence before."""
    step,stage=pos['step'],pos['stage'];key=(pos['index'],stage)
    if stage not in ('TOOL','SELECT') or TEACHER.gesture_key!=key:return []
    late=teacher.tool_after_select(step)
    order=(['mode'] if key==TEACHER.mode_switch_key else [])+([] if late else ['tool']) if stage=='TOOL' else (['selectmode'] if key==TEACHER.select_switch_key else [])+['select']+(['tool'] if late else [])
    for a in order:
        if (pos['index'],a) in held or not _action_applies(step,a) or _action_done(pos['index'],a):continue
        return [a] if _acts(pos['index'],[a],False) else []
    return []


def _shown_until(point):
    """How far (seconds) the silent gesture of a stage is once this action is done, so that it does not begin again after the turn."""
    key=TEACHER.gesture_key;switch=.7 if key==TEACHER.select_switch_key else 0.
    return {'mode':.9,'selectmode':.7,'select':switch+.85}.get(point,TEACHER.gesture_duration())


def _maybe_action_hold(pos,now,late=False):
    """Stop the demonstration after a UI action the learner has not done yet.
    Tab and the select mode are held mid-gesture; the tool and the selection
    only after the stage's explanation has been spoken and shown in full."""
    if _free() or S.get('overview_active') or S.get('turn'):return False
    level=_practice_level()
    if level not in adapt.FINE_LEVELS:return False
    held=S.setdefault('held_points',set())
    groups=op_actions.pair_groups(_subs(pos['step']))
    soon=_soon(pos,held)
    for point in _action_points(pos)+[a for a in soon if a not in _action_points(pos)]+_op_points(pos):
        if (point in _late_points(pos['step']) and point not in soon)!=late:continue
        key=(pos['index'],point)
        if key in held:continue
        held.add(key)
        if pos['stage']=='OPERATE' and not any(k[0]==pos['index'] and k[1]!=point and _sub(pos['step'],k[1]) for k in held):
            _refresh_op_ref(pos['index'])     # the selection the operation starts from (made in this step's SELECT)
        needs=[a for a in adapt.holds_at(level,point,groups,teacher.tool_after_select(pos['step'])) if _action_applies(pos['step'],a)]
        if needs and 'mode' not in needs and _action_applies(pos['step'],'mode') and not _action_done(pos['index'],'mode'):
            needs.insert(0,'mode')    # the learner left Edit Mode: Tab first, said on the card too
        if 'select' in needs and pos['step'].get('select') not in ('all_faces','all_edges','all_verts') and not S['lesson'].get('project') and not _action_done(pos['index'],'look'):
            needs.insert(needs.index('select'),'look')     # it faces away: turn the view first (user request 2026-12-24); in a lesson of parts the view goes there by itself (_request_tool_view)
        if 'select' in needs and pos['step'].get('select')=='keep' and not _action_done(pos['index'],'select') and not _action_done(pos['index'],'selectmode'):
            guide=_selection_guide(pos['index'],pos['index'])[1]
            if guide and guide['kind']=='faces':needs.insert(0,'selectmode')     # the selection was lost, and a click would pick a point now
        if not needs or all(_action_done(pos['index'],a) for a in needs):continue
        if TEACHER.voice_pending():held.discard(key);return True    # never cut a sentence: hold once it ends
        said=S.setdefault('explained',set())
        op=pos['step'].get('operator')
        # Explain an operation's own actions per operation, a tool per tool,
        # and select modes once; a replay explains in full again.
        said_key=lambda a:(op,a) if (_sub(pos['step'],a) or a=='tool') else a
        full=lambda a:said_key(a) not in said or S.get('replay_full')==pos['index']
        first=full(needs[0]);explain=' '.join(_action_explain(pos['step'],a,full(a)) for a in needs)
        if 'select' in needs and 'selectmode' not in needs and _action_applies(pos['step'],'selectmode'):
            # Say which select mode even when it is already on (user feedback 2026-12-10).
            m=blender_look.select_mode(pos['step'].get('select'))
            explain=f"We are in {blender_look.SELECT_LABELS[m]} select, so a click picks a whole {({'VERT':'point','EDGE':'edge','FACE':'face'})[m]}. "+explain
        said.update(said_key(a) for a in needs)
        you=_you_line(pos['step'],needs)
        if 'look' in needs:_practice()['looked']=True
        S['turn']={'explain':explain,'you':you,'phase':'show',
                   'first':pos['index'],'last':pos['index'],'action':point,'needs':needs,'since':now,'ok_at':None,
                   'next_check':now,'state':'waiting','level':level,'alone':_shown_before(pos['index'],needs),'gesture_key':TEACHER.gesture_key,
                   'frozen':TEACHER.gesture_progress()*TEACHER.gesture_duration(),'verts':_learner_vert_count()}
        _practice()['stats']={'last':key,'replays':0,'seconds':0.,'wrong_seconds':0.}
        S['turn']['help']=adapt.help_shown(level,0.,'waiting',0.)
        acts=_acts(pos['index'],needs,first)
        if acts:S['turn'].update(acts=acts,act=0,frozen=_shown_until(point))       # shown sentence by sentence (performing)
        TEACHER.gesture_frozen=S['turn']['frozen']    # the teacher's hand waits
        if S['turn']['alone']:_action_tick(S['turn'],now)
        if acts or S['turn']['alone']:return True
        more=_tool_card_more(pos['step'],pos['index']) if 'tool' in needs else ''
        if more:S['turn']['more']=more     # the tool card, now at the tool (see _stage_beat)
        TEACHER.narrate({'index':('action',)+key,'stage':point},float(bpy.context.window_manager.excadmple_speed),
                        S['lesson'],text_override=explain)
        return True
    return False


SHOW_SECONDS=2.0      # the teacher's part of a hold lasts at least this long (and until its sentence ends)


FOLLOWED={*op_actions.MOVING,'object.modifier_add','object.modifier_set','object.modifier_apply'}      # steps about one part that is there already


PICK_PX=8      # Blender's own reach around a click


def _part_spot(place,beside=None):
    """(name, where on the screen) of the learner's part at `place`: a spot of it that no other part covers or crowds, so that a
    click there takes it; (name, None) when others cover all of it, None when it is not there or not in view.
    beside: a box to stay clear of on the screen, where the coloured goal is drawn. Read-only."""
    found=TEACHER.target(S['window_id'],S['area_id']);win,_,_=_learner_window()
    if not found or not win:return None
    region=found[2];view=found[1].spaces.active.region_3d;now=time.monotonic();seen=S.get('part_spot')
    key=(tuple(place['lo']),tuple(place['hi']),bool(beside),region.width,region.height,tuple(round(x,4) for row in view.perspective_matrix for x in row))
    if seen and seen[0]==key and now-seen[1]<1.:return seen[2]
    off=lambda it:float(abs(it[2]-place['lo']).sum()+abs(it[3]-place['hi']).sum())
    obj=min((it for it in _scene_parts() if _same_place(it,place)),key=off,default=(None,))[0];spot=None
    if obj is not None and obj.type=='MESH':
        m=obj.matrix_world;faces=obj.data.polygons;some=lambda a:[a[i] for i in range(0,len(a),max(1,len(a)//80))]
        # the middle of a face, and between it and each corner: the edge of a part is hard to hit
        points=[m@f.center.lerp(obj.data.vertices[v].co,.6) for f in some(faces) for v in some(f.vertices)[:8]]+[m@f.center for f in some(faces)]
        points=[q for q in (location_3d_to_region_2d(region,view,p) for p in points) if q is not None and 0<=q.x<region.width and 0<=q.y<region.height]
        goal=beside and _screen_box(lambda c:location_3d_to_region_2d(region,view,Vector(c)+TEACHER.offset),_place_corners(beside))
        if goal:points=[q for q in points if not (goal[0]<=q.x<=goal[0]+goal[2] and goal[1]<=q.y<=goal[1]+goal[3])] or points
        layer=win.view_layer;free=[];reach=PICK_PX*bpy.context.preferences.system.ui_scale
        def hit(q):          # (part, how far away) under this point of the screen
            eye=region_2d_to_origin_3d(region,view,q);h=win.scene.ray_cast(layer.depsgraph,eye,region_2d_to_vector_3d(region,view,q))
            return (h[4].name,(h[1]-eye).length) if h[0] else (None,math.inf)
        def clear(q,far):    # Blender takes the nearest part a few pixels around a click: is it this one all around?
            around=[hit(q+Vector((math.cos(a),math.sin(a)))*reach) for a in (i*math.pi/4 for i in range(8))]
            return all(name==obj.name or away>far for name,away in around)
        for q in points:
            name,far=hit(q)
            if name==obj.name:free.append((q,far))
        if free:
            mid=sum((q for q,_ in free),Vector((0,0)))/len(free);free.sort(key=lambda it:(it[0]-mid).length)
            spot=(obj.name,next((q for q,far in free if clear(q,far)),None))
        elif points:spot=(obj.name,None)
    S['part_spot']=(key,now,spot)
    return spot


def _follow_part(turn,step):
    """Is the learner working on this step's part? Read-only (following.part)."""
    key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None);spec=(_sub(step,key) or {}).get('check') or {}
    boxes=[b for b in (spec.get('start'),spec.get('place')) if b]
    if key in hiding.KEYS:
        win,_,_=_learner_window();there={it[0].name for it in _there(spec['place'])}
        gone={p for s in S['lesson']['steps'][:turn['first']] for p in s.get('put_away') or ()}        # hidden earlier, as asked
        there|={it[0].name for p in step.get('placements') or () if p['id'] in gone for it in _there(p)}
        wrong=key!='show_parts' and any(it[0].hide_get(view_layer=win.view_layer) and it[0].name not in there for it in _scene_parts())
        return hiding.other(outline.plain(spec['place']['part']).lower()) if wrong else None
    if spec.get('type')=='obj_picked':return _other_in_set(turn,spec)
    if key=='pick' and boxes:return _other_part_to_copy(turn,step,boxes[0])
    if step.get('operator') not in FOLLOWED or not boxes or key in ('pick','copy_move'):return None
    parts=_scene_parts()
    if spec.get('type')=='obj_copied' and spec.get('set') and spec['objects']-len(spec['set'])<len(parts)<spec['objects'] and not _dragging():return following.some_copied()
    if spec.get('type')=='obj_at' and spec.get('set'):boxes=[m['start'] for m in spec['set']]
    if 'mine' not in turn:       # as the learner's turn begins: which of their parts it is, and where the others are
        at=lambda bs:[it for it in parts if any(_exact_place(it,b) for b in bs)] or [it for it in parts if any(_same_place(it,b) for b in bs)]
        mine=[it for b in boxes for it in at([b])] if spec.get('set') else at(boxes)       # a set: one of them may be exact and another a little off
        win,_,_=_learner_window();held=[it for it in mine if it[0]==win.view_layer.objects.active]
        if spec.get('set'):held=[it for it in mine if it[0].select_get(view_layer=win.view_layer)]
        if step['operator']=='object.duplicate' and held:mine=held      # the copy, which is still where the first one is
        turn['mine']={it[0].name for it in mine};turn['modifiers']={it[0].name:len(it[0].modifiers) for it in mine};turn['pieces']={m.name:m.object for it in mine for m in it[0].modifiers if m.type=='BOOLEAN'}
        called=lambda it:next((outline.plain(p.get('part')).lower() for p in step.get('placements') or () if _exact_place(it,p)),'other part')
        turn['others']={it[0].name:(it[2],it[3],called(it)) for it in parts if it[0].name not in turn['mine']}
    if len(parts)*2<sum(not p.get('given') for p in step.get('placements') or ()):return following.missing()      # they jumped ahead
    if not turn['mine']:return None        # the learner's own way of building it: nothing to compare with
    now={it[0].name:it for it in parts};tol=1e-3*_model_span()
    moved=[label for name,(lo,hi,label) in turn['others'].items() if name not in now or max(abs(now[name][2]-lo).max(),abs(now[name][3]-hi).max())>tol]
    win,_,_=_learner_window();layer=win.view_layer;active=layer.objects.active
    ready=active is not None and active.name in turn['mine'];clicked=active.name if active else ''
    if step['operator'] in op_actions.MOVING:ready=ready and {o.name for o in layer.objects if o.select_get(view_layer=layer)}<=turn['mine'] and active.select_get(view_layer=layer)
    spot=None if ready else _part_spot(boxes[0]);listed=spot[0] if spot and spot[1] is None else ''
    found=following.part('copies' if spec.get('set') else outline.plain(step.get('part')).lower() or 'part',moved,ready,listed)
    if listed and found['key']=='part':S['list_at']=time.monotonic()
    if found and found['key']=='part' and key=='pick_part' and not listed and clicked==turn.setdefault('held_first',clicked):return None       # just asked for: no mistake until another part is clicked
    if found:return dict(found,place=boxes[0]) if found['key']=='part' and not listed else found
    if step['operator']=='object.modifier_add' and key=='mod_add' and len(active.modifiers)>turn['modifiers'][active.name]:
        return following.other_modifier(active.modifiers[-1].name,op_actions.MODIFIER_INFO[step['args']['type']][0])       # not the one asked for, or it would be done
    if key=='mod_set':return _other_setting(turn,_sub(step,key),active.modifiers)
    if spec.get('set'):points=_held_points(active);return _other_handle(turn,step,key,(active,0,points.min(0),points.max(0)))
    return _other_handle(turn,step,key,now[next(iter(turn['mine']))]) if len(turn['mine'])==1 else None


def _other_in_set(turn,spec):
    """While the learner selects a set of parts: something else is selected too, or a click without Shift let go of the others. Read-only."""
    win,_,_=_learner_window();layer=win.view_layer;picked={o.name for o in layer.objects if o.select_get(view_layer=layer)}
    if picked==turn.setdefault('held_first',picked):return None       # as the turn began: no mistake yet
    wanted={it[0].name for p in [*spec['pieces'],spec['place']] for it in _there(p)};got=len(picked&wanted);best=turn['most']=max(turn.get('most',0),got)
    return following.several(got,len(wanted),bool(picked-wanted),0<got<best)


def _other_part_to_copy(turn,step,place):
    """Before a copy the learner clicked another part than the one to copy. Read-only."""
    win,_,_=_learner_window();active=win.view_layer.objects.active;clicked=active.name if active else ''
    if clicked==turn.setdefault('held_first',clicked):return None       # just asked for: no mistake until another part is clicked
    there=[it for it in _scene_parts() if _same_place(it,place)]
    if not there or any(it[0]==active for it in there):return None
    spot=_part_spot(place);listed=spot[0] if spot and spot[1] is None else ''
    if listed:S['list_at']=time.monotonic()
    name=place.get('part') or next((p.get('part') for p in step.get('placements') or () if _exact_place(there[0],p)),None)
    found=following.part(outline.plain(name).lower() or 'part to copy',listed=listed)
    return found if listed else dict(found,place=place)


def _other_setting(turn,sub,modifiers):
    """In this turn the learner chose another piece or another operation for the Boolean than the lesson's. Read-only."""
    spec=sub['check'];row=_next_setting(modifiers,spec);mod=row and modifiers[row[0]]
    if not mod or mod.type!='BOOLEAN':return None
    wants=cutting.settings(mod.type,spec['settings']);piece='object' in wants and _setting_matches(mod,spec,'object',wants['object'])
    if row[1]=='operation':return following.other_setting('operation',wants['operation'].title()) if mod.operation!=cutting.DEFAULT[mod.type]['operation'] and (piece or mod.object is None) else None       # left as Blender has it: not chosen yet
    if row[1]!='object' or piece or mod.object in (None,turn['pieces'].get(mod.name)):return None
    return following.other_setting('object',_own_name(sub,'object') or 'the marked part')


def _other_handle(turn,step,key,item):
    """The right part, pulled or turned by another coloured handle than the one asked for. Read-only."""
    sub=_sub(step,key) if key else None;what=str(key).split(':')[0]
    if step['operator'] not in op_actions.MOVING or what not in PART_TOOLS or not (sub or {}).get('hand'):return None
    turned=item[0].matrix_world.to_quaternion()
    if (turn.get('at') or (None,))[0]!=key:turn['at']=(key,item[2],item[3],turned)       # as this pull began
    _,lo,hi,then=turn['at']
    left=_part_left(turn,step,sub,item)
    if what=='obj_rotate':
        goal=turning.motion(step['frames'][0]['vertices'],step['frames'][-1]['vertices']);by=turned@then.inverted()
        angle=min(by.angle,2*math.pi-by.angle)
        return following.handle('turned',sub['hand']) if goal and angle>math.radians(12) and abs(by.axis.dot(Vector(goal[0]).normalized()))<.9 else _not_there(what,sub,left)
    axis=_axis_of(sub);goal=(_subs(step)[-1].get('check') or {}).get('place')
    if axis<0 or not goal:return None
    size=lambda l,h:[y-x for x,y in zip(l,h)];mid=lambda l,h:[(x+y)/2 for x,y in zip(l,h)]
    if what=='obj_resize':
        return following.handle('resized',sub['hand']) if following.other_way(axis,size(lo,hi),size(item[2],item[3]),size(goal['lo'],goal['hi']),[.15*s for s in size(lo,hi)]) else _not_there(what,sub,left)
    tol=max(.02*_model_span(),.1*max(size(lo,hi)))
    return following.handle('moved',sub['hand']) if following.other_way(axis,mid(lo,hi),mid(item[2],item[3]),mid(goal['lo'],goal['hi']),[tol]*3) else _not_there(what,sub,left)


def _part_left(turn,step,sub,item):
    """(done, left) of one move, turn or resize of a whole part along its own handle, since this pull began: scene units,
    radians, or shares of the size. Read-only."""
    check=sub.get('check') or {};key,lo,hi,then=turn['at'] if turn.get('at') else (None,item[2],item[3],None)
    if key!=sub['key']:lo,hi,then=item[2],item[3],None
    if sub['key'].startswith('obj_rotate'):
        goal=turning.motion(step['frames'][0]['vertices'],step['frames'][-1]['vertices'])
        if not goal:return None
        by=item[0].matrix_world.to_quaternion()@then.inverted() if then else None
        done=math.remainder(by.angle*(1 if by.axis.dot(Vector(goal[0]))>=0 else -1),math.tau) if by else 0.
        return done,math.remainder(goal[1]-done,math.tau)
    i=_axis_of(sub);place=check.get('place')
    if i<0 or not place:return None
    if sub['key'].startswith('obj_resize'):
        was,now,want=(max(1e-9,h[i]-l[i]) for l,h in ((lo,hi),(item[2],item[3]),(place['lo'],place['hi'])))
        return now/was-1,want/now-1
    was,now,want=((h[i]+l[i])/2 for l,h in ((lo,hi),(item[2],item[3]),(place['lo'],place['hi'])))
    return now-was,want-now


def _not_there(what,sub,left):
    """Pulled by the right handle and let go, but not at the goal: go on from there. The action itself is not done, or it would be ticked."""
    if not left or _dragging():return None
    done,rest=left;seen={'obj_rotate':math.radians(4),'obj_resize':.01,'obj_translate':.01*_model_span()}[what]
    if abs(done)<seen:return None
    return following.not_there(what,sub['hand'],rest<0 if what=='obj_resize' else done*rest<0,sub.get('pull') or '')


def _follow(turn):
    """What the learner has to put right before the action they are asked for can work, or None. A step's
    earlier actions stay true or are asked for again: the mode, the selection, the part. Read-only."""
    index=turn['first'];step=S['lesson']['steps'][index];asked={point for i,point in S.get('held_points') or () if i==index}
    if _action_applies(step,'mode') and 'mode' not in turn['needs'] and not step.get('part_switch') and not _action_done(index,'mode'):
        return following.mode('Object Mode' if step.get('mode')=='OBJECT' else 'Edit Mode')
    if step.get('operator') in ('object.primitive_add','object.primitive_draw'):return _follow_added(turn,step)
    if step.get('mode')=='OBJECT':return _follow_part(turn,step)
    if step.get('operator')==outline_drawing.OPERATOR:
        state=_outline_state() if 'line' in turn['needs'] else None;corner=state and outline_drawing.astray(step,state)
        return outline_drawing.hint(corner) if corner else None
    if 'select' not in asked or not _selection_guide(index,index)[1]:return None
    changed=not _untouched(index)
    if not changed:S['picked']=(index,_selection_progress(index,index))      # what the tool will be used on
    at,picked=S.get('picked') or (None,None)
    if at!=index or not picked or 'select' in turn['needs'] and not changed:return None       # being asked for the selection right now
    wrong=following.selection(picked,changed)
    if wrong or not changed or 'use' not in turn['needs']:return wrong
    share=_pulled_share(step)
    return None if share is None or share<.02 or _pulled_enough(step,share) else following.pulled(share,step['operator'])


PULLS={'mesh.extrude_region_move':'distance','mesh.inset':'thickness','mesh.bevel':'offset'}      # tools whose handle is pulled once
SAME_PX=6       # nobody sees, or can pull, a smaller difference than this


def _part_move(turn,step):
    """(axis, length left, (centre, radius) of the part here and there) of the move the learner is asked for, or None. Read-only."""
    key=next((k for k in _asked_keys(turn) if k.startswith('obj_translate')),None);sub=_sub(step,key) if key else None
    win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if not sub or not (sub.get('check') or {}).get('place') or obj is None or obj.type!='MESH' or obj.name not in turn.get('mine',()):return None
    points=_held_points(obj);left=_part_left(turn,step,sub,(obj,0,points.min(0),points.max(0)))
    i=_axis_of(sub)
    if not left or i<0:return None
    axis=tuple(float(j==i) for j in range(3));there=points.copy();there[:,i]+=left[1]
    return axis,abs(left[1]),camera.sphere([tuple(p-TEACHER.offset) for q in (points,there) for p in (Vector(q.min(0)),Vector(q.max(0)))])


def _pull_px(step,rotation=None,move=None):
    """How long the step's whole pull, or the `move` of a part, is on the learner's screen, in pixels (seen from `rotation`, else as now)."""
    found=TEACHER.target(S['window_id'],S['area_id'])
    if not found:return 0.
    view=found[1].spaces.active.region_3d;at=Vector(move[2][0])+TEACHER.offset if move else _learner_selection_world() or view.view_location
    a,b=(location_3d_to_region_2d(found[2],view,q) for q in (at,at+view.view_rotation@Vector((1,0,0))))
    if a is None or b is None:return 0.
    n=move[0] if move else camera.selection_normal(step['frames'][0]) if step['operator']=='mesh.extrude_region_move' else None
    facing=abs(Vector(n).dot((rotation or view.view_rotation)@Vector((0,0,1)))) if n else 0.
    return (b-a).length*(move[1] if move else abs(float(step['args'].get(PULLS[step['operator']]) or 0)))*math.sqrt(max(0.,1-facing*facing))


def _pulled_enough(step,share):
    return following.near(share,step['operator'],abs(1-share)*_pull_px(step)<SAME_PX*_k())


def _pulled_share(step):
    """How much of the way the learner has pulled the face out, drawn its border inward or cut its edges off;
    None for other tools. Read-only."""
    if step.get('operator') not in PULLS or not step.get('frames'):return None
    _,obj=_learner_edit_mesh()
    if obj is None:return None
    import bmesh
    now=[obj.matrix_world@v.co-TEACHER.offset for v in bmesh.from_edit_mesh(obj.data).verts if v.select]
    if not now or not (S.get('lesson') or {}).get('project'):return None
    def ends(frame):
        points=[Vector(frame['vertices'][i]) for i in {i for f in frame.get('selected_faces') or () for i in frame['faces'][f]}]
        return points or [Vector(engine.selected_centroid(frame))]
    middle=lambda ps:sum(ps,Vector())/len(ps)
    start,goal=ends(step['frames'][0]),ends(step['frames'][-1])
    if step['operator']=='mesh.bevel':       # how far the old corners are from the nearest new ones
        away=lambda ps:sum(min((p-c).length for p in ps) for c in start)/len(start)
        whole=away([Vector(v) for v in step['frames'][-1]['vertices']])
        return away([obj.matrix_world@v.co-TEACHER.offset for v in bmesh.from_edit_mesh(obj.data).verts])/whole if whole>1e-6 else None
    after=step['frames'][-1];picked=[after['faces'][f] for f in after.get('selected_faces') or ()]
    if not new_shape.same_sides([len(f.verts) for f in bmesh.from_edit_mesh(obj.data).faces if f.select],[len(f) for f in picked]):return None        # something else is selected now
    if step['operator']=='mesh.inset':
        reach=lambda ps:sum((p-middle(ps)).length for p in ps)/len(ps)
        whole=reach(start)-reach(goal);return (reach(start)-reach(now))/whole if whole>1e-6 else None
    way=middle(goal)-middle(start)
    return (middle(now)-middle(start)).dot(way)/way.length_squared if way.length>1e-6 else None


def _dragging():
    """A tool is in the middle of its drag: what is there now is not yet what the learner made."""
    return any(m.bl_idname.startswith(('MESH_OT','TRANSFORM_OT','OBJECT_OT_duplicate','VIEW3D_OT_interactive')) for w in bpy.context.window_manager.windows for m in w.modal_operators)


def _follow_tick(turn,now):
    """Shows and says it once it has been so for two checks: a click on the way to the next one is no mistake."""
    try:found=_follow(turn)
    except Exception as exc:found=None;S['status']='Following: '+str(exc)
    if found and found['key']=='select':turn['sel']=S['picked'][1]
    text=found and found['text'];same=text==turn.get('fix_seen');turn.update(fix_seen=text,fix_key=found and found['key'])
    if not same or text==(turn.get('fix') or {}).get('text'):return
    before=turn.get('fix');turn['fix']=found
    if found and not following.unfinished(found):turn['slipped']=True
    if not following.unfinished(found or before):turn['you_since']=now          # a mistake, or one put right: the light comes on again
    if found and (before or {}).get('key')!=found['key']:
        if turn.get('acts'):TEACHER.stop_voice()       # said at once: what it was saying no longer fits
        TEACHER.narrate({'index':('fix',turn['first'],found['key'],now),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=found.get('say') or found['text'])


def _action_tick(turn,now):
    if turn.get('phase')=='show' and turn.get('acts') and not _perform_tick(turn,now):return
    if turn.get('phase')=='show':
        # The teacher has shown the action and explains it; then the learner's
        # turn (user request 2026-12-08). Checked meanwhile: what is right already counts.
        if turn.get('acts') or turn.get('alone') or now-turn['since']>=SHOW_SECONDS and not TEACHER.voice_pending():
            turn['phase']='you';turn['you_since']=now;turn['sel_start']=_selected_now()
            try:already=all(_action_done(turn['first'],a,turn) for a in turn['needs'])
            except Exception:already=False
            if not already and not turn.get('acts') and not turn.get('alone'):
                TEACHER.narrate({'index':('you',turn['first'],turn['action']),'stage':'YOU'},
                                float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=_click_line(turn) or turn['you'])
        else:
            if now>=turn['next_check']:
                turn['next_check']=now+ACTION_CHECK_INTERVAL
                try:turn['checklist']=_action_items(turn)
                except Exception:turn['checklist']=[]
            return
    if turn['ok_at']:
        if 'outcome' not in turn:turn['outcome']='';_show_outcome(turn,now)
        if turn.get('phase')=='result' and not _dragging():        # they have begun the next thing: the hand leaves it to them
            if not _perform_tick(turn,now):return
        done=turn['outcome']
        if done and turn.get('phase')!='result' and not turn.get('told') and not TEACHER.voice_pending():       # out of the picture: the card shows and says it
            turn['told']=True;TEACHER.narrate({'index':('cut',turn['first']),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=done)
        if now-turn['ok_at']>=(RESULT_SECONDS if done and turn.get('phase')!='result' else ACTION_OK_SECONDS) and not TEACHER.voice_pending() and not comparing.held(S):   # the explanation is read to the end
            _end_turn('pass',now);S['last_tick']=now
            if turn.get('ahead'):S['ahead_check']=0.;_learner_ahead(turn['first'],now)
        return
    if now<turn['next_check']:return
    turn['next_check']=now+ACTION_CHECK_INTERVAL
    if _dragging() or _learner_ahead(turn['first'],now):return      # judged once the mouse is let go
    try:
        if 'select' in turn['needs']:turn['sel']=_selection_progress(turn['first'],turn['first']);turn['sel_left']=_selected_now()==turn.get('sel_start')
        turn['checklist']=_action_items(turn)
    except Exception as exc:
        turn['checklist']=[];S['status']='Action check: '+str(exc)
    _follow_tick(turn,now)
    try:asked=_asked(turn)
    except Exception:asked=turn.get('asked')
    if asked!=turn.get('asked'):
        known='asked' in turn;turn['asked']=asked;turn['you_since']=now
        if known and not turn.get('acts') and not (asked[2] or '').startswith('Choose ') and _click_line(turn):       # a wrong operation: said as a mistake
            TEACHER.narrate({'index':('click',turn['first'],now),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=_click_line(turn))
    if _hand_helps(turn,now) and not turn.get('fix') and turn.get('helped',0)!=turn.get('asked') and not _hands_off():
        turn['helped']=turn.get('asked')        # left alone first; now the hand comes and says it
        TEACHER.narrate({'index':('click',turn['first'],now),'stage':'YOU'},float(bpy.context.window_manager.excadmple_speed),S['lesson'],text_override=_click_line(turn) or turn['you'])
    _update_help(turn,now)
    if turn['checklist'] and all(it['done'] for it in turn['checklist']) and turn.get('fix_key') not in ('undo','more'):      # never a tick for the wrong shape
        turn['ok_at']=now;turn['state']='match';turn['fix']=None
        _keep_own(turn['first'])


# --- Turns: always one step, one card (user decision 2026-12-26, adapt.py) -----
# Only playback state is touched; nothing in the learner's scene.

def _practice():
    if not S.get('practice'):
        S['practice']={'done':None,'stats':None,'known':{}}
    return S['practice']


def _practice_level():
    return adapt.START_LEVEL


def _concise():
    """Two lengths of explanation (user-approved 2026-12-06): concise only
    once the learner builds whole decisions per turn; detailed in one-step and
    one-feature turns, in Watch, and whenever the learner replays a turn."""
    return not _free() and _practice_level()=='CHAPTER' and not S.get('replay_detail')


def _end_turn(result,now):
    """Close the current turn ('pass' or 'skip')."""
    turn=S['turn'];S['turn']=None;S['replay_detail']=False
    if turn.get('ask'):return _start_turn(now)        # their file is not open: from the start
    if turn.get('action'):
        TEACHER.gesture_frozen=None
        if TEACHER.gesture_key==turn['gesture_key']:TEACHER.gesture_since=now-turn['frozen']   # the hand goes on from where it waited
    else:S['turn_passed']=turn['last']
    if turn['first']==START:return
    pr=_practice()
    if turn.get('action'):
        # A skipped action counts against the step's operation turn.
        if result=='skip':pr['action_skips']=pr.get('action_skips',0)+1
        steps=S['lesson']['steps'];trouble=bool(turn.get('slipped')) or S.get('replay_full')==turn['first']
        pr['known']=adapt.practised(pr['known'],[_habit(steps[turn['first']],a) for a in turn.get('needs') or ()],result,(turn.get('ok_at') or now)-(turn.get('you_since') or now),trouble)
        pr['stats']=None
        _log_turn({'result':result,'first':turn['first'],'last':turn['last'],'level':turn.get('level'),
                   'action':'+'.join(turn.get('needs') or ())})
        return
    stats=pr['stats'] or {'replays':0,'seconds':0.,'wrong_seconds':0.}
    stats['seconds']=stats.get('seconds',0.)+max(0.,(turn.get('ok_at') or now)-turn['since'])
    if pr.pop('action_skips',0) and result=='pass':result='partial'   # skipped some of its UI actions
    outcome={'result':result,'replays':stats.get('replays',0),'seconds':round(stats['seconds'],1),
             'wrong_seconds':round(stats.get('wrong_seconds',0.),1)}
    pr['done']=turn['last'];pr['stats']=None;_keep_rest(turn['last'],result=='pass')
    if adapt.struggled(outcome):S['callouts_hidden']=False   # guides come back when it gets hard
    _log_turn(dict(outcome,first=turn['first'],last=turn['last'],level=turn.get('level')))


def _log_turn(record):
    """Append one line per turn to a local study log (never committed, never uploaded)."""
    try:
        import json
        path=Path(bpy.utils.user_resource('CONFIG'))/'excadmple'/'practice_log.jsonl'
        path.parent.mkdir(parents=True,exist_ok=True)
        record=dict(record,time=time.strftime('%Y-%m-%dT%H:%M:%S'),
                    lesson=str((S['lesson'] or {}).get('title','')),spec=Path(str(S.get('spec') or '')).name)
        with path.open('a',encoding='utf8') as f:f.write(json.dumps(record)+'\n')
    except Exception as exc:print('[EXCAMPLE] practice log:',exc)


START=-1        # the start turn (before step 1): begin from the teacher's base object


def _parts_there(index):
    """Read-only: the parts made before this step are in the learner's scene (most of them: they may have
    changed some). A new Blender starts empty, and there is nothing to go on with."""
    wanted=[p for p in S['lesson']['steps'][index-1].get('placements') or () if not p.get('given')]
    return len(_match_places(wanted,_scene_parts()))*2<=len(wanted)


def _start_turn(now):
    """After the overview: the learner first sets up the same starting object
    as the teacher (normal Blender operations, one at a time), with the
    teacher's base traced on top. Nothing in the learner's scene is changed."""
    if S.get('turn_passed')==START or not S['lesson'] or _free():return
    S['turn']={'first':START,'last':START,'since':now,'ok_at':None,'next_check':now,'state':'waiting'}
    try:    # the objects already there (e.g. Blender's default cube, which a cube lesson starts from)
        win,_,_=_learner_window();layer=win.view_layer if win else bpy.context.view_layer
        S['start_uids']={o.session_uid for o in layer.objects if o.type=='MESH' and not snapping.is_point(o)}
    except Exception:S['start_uids']=set()
    try:_request_whole_focus()
    except Exception as exc:S['status']='View: '+str(exc)
    try:state=_check_start()[0]
    except Exception:state='start_add'
    S['turn']['explain']=_start_explain(state)     # spoken (in _turn_tick) and shown


def _start_explain(state):
    """Say what we are about to do before asking for it (user feedback
    2026-12-08), like a person (2026-12-10): with Blender's cube already
    there, we simply start shaping it."""
    base=_base_kind()
    if base=='empty':      # a recorded lesson: every part is built from an empty scene
        if state=='match':return 'Let’s start from an empty scene.'
        return 'You will build every part yourself, so the old shapes can go.'
    if state=='match':
        return f'Let’s start from the {base}.'      # user script review 2026-12-10
    how='' if _ui_exact('add') else f' Open Add in the menu bar at the top of the view, then Mesh, then {base.title()}.'
    if state=='start_add':return f'Let’s add a {base} and shape it into the stand.'+how
    return f'Let’s clear the existing shape, then add a {base} and shape it into the stand.'+how


def _base_kind():
    return str((S['lesson'].get('base') or {}).get('kind','cube'))


def _check_start():
    """Read-only: the learner's mesh objects in the tutorial's view layer."""
    win,_,_=_learner_window()
    layer=win.view_layer if win else bpy.context.view_layer
    active=layer.objects.active
    objs=[o for o in layer.objects if o.type=='MESH' and not snapping.is_point(o) and o.visible_get(view_layer=layer)]
    objs.sort(key=lambda o:o!=active)
    mode=active.mode if active else 'OBJECT'
    old=S.get('start_uids') or set()
    state=_verification_logic().start_state(_base_kind(),[tuple(o.dimensions) for o in objs],'OBJECT' if mode=='OBJECT' else 'EDIT',
                                 [o.session_uid not in old for o in objs])
    return state,None,[]


def _turn_tick(now):
    turn=S['turn'];S['last_tick']=now
    if turn.get('action'):return _action_tick(turn,now)
    if turn.get('explain') and not turn.get('said') and not TEACHER.voice_pending():
        turn['said']=True       # spoken once the previous sentence has ended
        TEACHER.narrate({'index':('operate',turn['last']),'stage':'OPERATE'},float(bpy.context.window_manager.excadmple_speed),
                        S['lesson'],text_override=turn['explain'])
    if turn.get('ask'):return
    if turn['ok_at']:
        if not turn.get('why') and now-turn['ok_at']>=TURN_OK_SECONDS and not TEACHER.voice_pending():
            _end_turn('pass',now)        # the sentence is finished before the teacher goes on
        return
    if now<turn['next_check']:return
    turn['next_check']=now+TURN_CHECK_INTERVAL
    try:turn['state'],turn['score'],turn['feedback']=_check_start() if turn['first']==START else _check_turn(turn['first'],turn['last'])
    except Exception as exc:
        turn['state'],turn['score'],turn['feedback']='error',None,[];S['status']='Turn check: '+str(exc)
    if turn['state']=='match':turn['ok_at']=now;turn['why']=False   # a match starts the usual ✓ flow
    if turn['first']!=START and turn['state'] in adapt.WRONG_SHAPES and _practice()['stats']:
        _practice()['stats']['wrong_seconds']+=TURN_CHECK_INTERVAL
    if turn['first']!=START:
        _update_help(turn,now)
        try:turn['sel']=None if turn['ok_at'] else _selection_progress(turn['first'],turn['last'])
        except Exception:turn['sel']=None
        try:turn['checklist']=_turn_checklist(turn)
        except Exception:turn['checklist']=[]


def _update_help(turn,now):
    """Which helps this turn shows (adapt.help_shown): guides fade with turn
    size and come back where the learner is stuck. Once shown, a guide stays
    for the turn; the Replay hint follows the current state."""
    st=_practice()['stats'] or {}
    shown=adapt.help_shown(turn.get('level'),st.get('seconds',0.)+max(0.,now-turn['since']),
                           turn['state'],st.get('wrong_seconds',0.))
    old=turn.get('help') or {}
    turn['help']={k:v or (k!='replay' and old.get(k,False)) for k,v in shown.items()}


def _helped(turn,key):
    return bool((turn.get('help') or {}).get(key))


def _turn_checklist(turn):
    """Read-only: the learner's UI actions for this turn with check marks."""
    win,_,_=_learner_window()
    obj=win.view_layer.objects.active if win else None
    mode=obj.mode if obj is not None else None
    sm=tuple(win.scene.tool_settings.mesh_select_mode) if win else (False,False,False)
    select_mode=next((m for m,on in zip(blender_look.SELECT_MODES,sm) if on),None)
    steps=S['lesson']['steps'][turn['first']:turn['last']+1]
    _,target=_selection_guide(turn['first'],turn['last'])
    learner={'mode':mode,'select_mode':select_mode,'sel':turn['sel'][:3] if target and turn.get('sel') else None,
             'ok':bool(turn['ok_at'])}
    guided=_helped(turn,'select')
    module=_module('target_selection')
    try:
        if module:
            view=module.present(steps,learner,guided=guided)
            cues=view.get('cues') or []
            items=view.get('items') or []
            for index,item in enumerate(items):
                if index<len(cues):item['visual_cue']=cues[index]
            turn['selection_guidance']=view.get('guidance') or []
            return items
    except Exception as exc:
        print('[EXCAMPLE] selection presentation:',exc)
    turn['selection_guidance']=[]
    return turn_check.checklist(steps,learner,target['kind'] if target else None,guided=guided)


def _selection_guide(first,last):
    """(step, target) for the first step in this turn whose tool needs a
    partial edge/face selection, else (None, None). Cached per turn."""
    key=(id(S['lesson']),first,last)
    if _SELECT_CACHE.get('key')!=key:
        found=(None,None)
        for st in S['lesson']['steps'][first:last+1]:
            t=_selection_logic().selection_target(st)
            if t:found=(st,t);break
        _SELECT_CACHE.clear();_SELECT_CACHE.update(key=key,found=found)
    return _SELECT_CACHE['found']


def _selection_progress(first,last):
    """Read-only: how many of the yellow edges/faces the learner has selected
    on their own mesh (Edit Mode), as (matched, total, extra, kind, shortcut)."""
    st,t=_selection_guide(first,last)
    if not t:return None
    win,_,_=_learner_window()
    obj=win.view_layer.objects.active if win else None
    if obj is None or obj.type!='MESH' or obj.mode!='EDIT':return None
    import bmesh
    bm=bmesh.from_edit_mesh(obj.data)
    placed=_as_teacher(obj);sc=lambda c:tuple(placed(c))
    pts=[sc(v.co) for v in bm.verts]
    if not pts:return None
    lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)]
    if t['kind']=='edges':mids=[sc((e.verts[0].co+e.verts[1].co)/2) for e in bm.edges if e.select]
    else:mids=[sc(f.calc_center_median()) for f in bm.faces if f.select]
    mapped,tspan=turn_check.fit(mids,lo,hi,*t['bounds'])
    own=[sc((e.verts[0].co+e.verts[1].co)/2) for e in bm.edges] if t['kind']=='edges' else [sc(f.calc_center_median()) for f in bm.faces]
    logic=_selection_logic();mapped=logic.snap(t['every'],turn_check.fit(own,lo,hi,*t['bounds'])[0],mapped,.12*tspan)
    m,n,extra=logic.selection_progress(t['mids'],mapped,.02*tspan)
    return m,n,extra,t['kind'],st.get('shortcut') or '',logic.selection_matches(t['mids'],mapped,.02*tspan)


def _selected_now():
    """The very points, edges and faces selected on the learner's part in Edit Mode, to tell a change from what was left
    selected before. Reads only."""
    win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if obj is None or obj.type!='MESH' or obj.mode!='EDIT':return None
    import bmesh
    bm=bmesh.from_edit_mesh(obj.data)
    return tuple(tuple(i for i,x in enumerate(every) if x.select) for every in (bm.verts,bm.edges,bm.faces))


def _turn_action(action):
    turn=S.get('turn')
    if not turn:return
    if action in ('TURN_REPLAY','TURN_SHOW'):
        if turn['first']==START:return
        if turn.get('alone') and turn['phase']=='you' and not turn['ok_at']:return _show_now(turn,time.monotonic())       # only what they are at
        pr=_practice();stats=pr['stats']
        if stats:stats['replays']+=1;stats['seconds']+=max(0.,time.monotonic()-turn['since'])
        S['callouts_hidden']=False        # asking to see it again: the guides come back
        refs={i:r for i,r in (S.get('op_ref') or {}).items() if r and turn['first']<=i<=turn['last']}
        _time_set(engine.step_start(S['lesson'],turn['first']))
        S['replay_ref']=refs
        S['replay_detail']=True       # a replayed turn is always explained in full
        S['replay_full']=turn['first']   # every action of the replayed step, with its concepts (2026-12-10)
        _play()
    elif action=='TURN_COMPARE':
        if comparing.possible(S):S['compare']=comparing.begin(S)
    elif action=='TURN_WHY':
        turn['why']=not turn.get('why')
    elif action=='TURN_MORE':
        # Reveal design context at the completed modeling turn, not on a
        # preliminary mode/tool/selection hold; opening it does not replay audio.
        turn['more_open']=not turn.get('more_open')
    elif action=='TURN_SKIP':
        _end_turn('pass' if turn['ok_at'] else 'skip',time.monotonic())   # 'Next ›' after a match is a pass
        S['playing']=True;S['last_tick']=time.monotonic()


def _tri_samples(frame,limit=TURN_SAMPLES):
    vs=[Vector(v) for v in frame['vertices']]
    tris=frame.get('triangles') or [f[:3] for f in frame['faces']]
    return vs,[Vector(p) for p in turn_check.surface_samples(frame['vertices'],tris,limit)]


def _turn_target(first,last):
    """Result and starting shape of a turn, with samples of the surfaces the
    turn creates (appeared) and removes (vanished). Cached."""
    key=(id(S['lesson']),first,last)
    if _TARGET_CACHE.get('key')!=key:
        from mathutils.bvhtree import BVHTree
        after=S['lesson']['steps'][last]['frames'][-1];before=S['lesson']['steps'][first]['frames'][0]
        avs,asamples=_tri_samples(after,4000);bvs,bsamples=_tri_samples(before,4000)
        logic=_verification_logic()
        if logic.is_wire(after) or logic.is_wire(before):
            # An outline drawn vertex by vertex has no surface yet: compare
            # point sets (surface samples plus points along loose edges).
            _TARGET_CACHE.clear()
            lo=[min(v[i] for v in avs) for i in range(3)] if avs else [0.]*3
            hi=[max(v[i] for v in avs) for i in range(3)] if avs else [0.]*3
            _wire_target(after,before,asamples,bsamples,max(h-l for h,l in zip(hi,lo)))
            _TARGET_CACHE.update(key=key)
            return _TARGET_CACHE
        atree=BVHTree.FromPolygons(avs,[list(f) for f in after['faces']])
        btree=BVHTree.FromPolygons(bvs,[list(f) for f in before['faces']])
        lo=[min(v[i] for v in avs) for i in range(3)];hi=[max(v[i] for v in avs) for i in range(3)]
        span=max(h-l for h,l in zip(hi,lo));tiny=turn_check.NEAR*span
        appeared=[q for q in asamples if (btree.find_nearest(q)[3] or 0)>tiny]
        vanished=[q for q in bsamples if (atree.find_nearest(q)[3] or 0)>tiny]
        thin=lambda pts:pts[::max(1,len(pts)//TURN_SAMPLES)]
        dims=lambda vs:[max(v[i] for v in vs)-min(v[i] for v in vs) for i in range(3)]
        _TARGET_CACHE.clear()
        _TARGET_CACHE.update(key=key,after=atree,before=btree,span=span,
                             center=Vector([(h+l)/2 for h,l in zip(hi,lo)]),
                             samples=thin(asamples),appeared=thin(appeared),vanished=thin(vanished),
                             before_dims=dims(bvs),after_dims=dims(avs))
    return _TARGET_CACHE


def _wire_points(vertices,faces,edges):
    return [Vector(p) for p in _verification_logic().wire_samples(vertices,faces,edges)]


def _kd(points):
    from mathutils.kdtree import KDTree
    tree=KDTree(max(1,len(points)))
    for i,p in enumerate(points):tree.insert(p,i)
    tree.balance()
    return tree


def _shape(vertices,faces,wire):
    """(surface BVH or None, wire KD-tree or None): distance to a mesh made of
    faces and a wire part (loose vertices and edges, as points along them)."""
    from mathutils.bvhtree import BVHTree
    bvh=BVHTree.FromPolygons([Vector(v) for v in vertices],[list(f) for f in faces]) if faces else None
    return bvh,(_kd(wire) if wire else None)


def _shape_dist(shape,q):
    bvh,kd=shape;best=float('inf')
    if bvh is not None:
        hit=bvh.find_nearest(q)
        if hit[0] is not None:best=hit[3]
    if kd is not None:best=min(best,kd.find(q)[2])
    return best


def _lesson_span():
    """Size of the finished model (teacher units): the scale for turns whose
    result is a single point or a short edge."""
    vs=S['lesson']['steps'][-1]['frames'][-1]['vertices'] if S['lesson'].get('steps') else []
    return max((max(v[i] for v in vs)-min(v[i] for v in vs) for i in range(3)),default=1.) or 1.


WIRE_FIT_SHARE=.05    # wire results smaller than this share of the model are judged in place, not resized


def _wire_target(after,before,asamples,bsamples,span):
    """_turn_target for a turn with a wire part (an outline drawn vertex by
    vertex). Fills _TARGET_CACHE."""
    aw=_wire_points(after['vertices'],after.get('faces') or [],after.get('wire_edges') or [])
    bw=_wire_points(before['vertices'],before.get('faces') or [],before.get('wire_edges') or [])
    ashape=_shape(after['vertices'],after.get('faces') or [],aw);bshape=_shape(before['vertices'],before.get('faces') or [],bw)
    whole=_lesson_span();fitted=span>=WIRE_FIT_SHARE*whole
    scale=span if fitted else whole;tiny=turn_check.NEAR*scale
    a=asamples+aw;b=bsamples+bw
    appeared=[q for q in a if _shape_dist(bshape,q)>tiny]
    vanished=[q for q in b if _shape_dist(ashape,q)>tiny]
    thin=lambda pts:pts[::max(1,len(pts)//TURN_SAMPLES)]
    vs=[Vector(v) for v in after['vertices']] or [Vector()]
    lo=[min(v[i] for v in vs) for i in range(3)];hi=[max(v[i] for v in vs) for i in range(3)]
    dims=lambda pts:[max(v[i] for v in pts)-min(v[i] for v in pts) for i in range(3)] if pts else [0.,0.,0.]
    _TARGET_CACHE.update(wire=True,after_shape=ashape,before_shape=bshape,span=scale,fitted=fitted,
                         center=Vector([(h+l)/2 for h,l in zip(hi,lo)]),samples=thin(a),
                         appeared=thin(appeared),vanished=thin(vanished),
                         before_dims=dims(b),after_dims=dims(a))


def _learner_edges(obj):
    """Read-only: the learner's edges as vertex index pairs (same order as _learner_points)."""
    if obj.mode=='EDIT':
        import bmesh
        bm=bmesh.from_edit_mesh(obj.data)
        order={v:i for i,v in enumerate(bm.verts)}
        return [(order[e.verts[0]],order[e.verts[1]]) for e in bm.edges]
    return [tuple(e.vertices) for e in obj.data.edges]


def _check_wire_turn(obj,first,last,t):
    """_check_turn for a turn with a wire part (vertex/edge outline): distances
    to the learner's faces and to points along their loose edges."""
    verts,faces=_learner_points(obj)
    wire=_wire_points(verts,faces,_learner_edges(obj))
    pts=list(verts)
    if not pts:return 'missing',None,[]
    logic=_verification_logic()
    lo=[min(v[i] for v in pts) for i in range(3)];hi=[max(v[i] for v in pts) for i in range(3)]
    span=max(h-l for h,l in zip(hi,lo))
    size='ok'
    if t['fitted'] and span>1e-9:
        if logic.still_before([h-l for h,l in zip(hi,lo)],t['before_dims'],t['after_dims']):
            return 'missing',None,[]
        mm=(S['lesson'].get('source_scale') or {}).get('mm_per_unit')
        size=logic.size_verdict(span,t['span'],t['span']*mm/1000 if mm else None)
        center=Vector([(h+l)/2 for h,l in zip(hi,lo)]);k=t['span']/span
        if S.get('turn'):S['turn']['fit']=(tuple(center),1/k,tuple(t['center']))
        move=lambda v:(v-center)*k+t['center']
    else:
        move=lambda v:v            # a point or a short edge: judged where it is
    mverts=[move(v) for v in verts];mwire=[move(v) for v in wire]
    mine=_shape(mverts,faces,mwire)
    appeared=[(_shape_dist(mine,q),_shape_dist(t['before_shape'],q)) for q in t['appeared']]
    vanished=[(_shape_dist(mine,q),_shape_dist(t['after_shape'],q)) for q in t['vanished']]
    own=mverts+mwire
    both=[_shape_dist(mine,q) for q in t['samples']]+[_shape_dist(t['after_shape'],v) for v in own[::max(1,len(own)//TURN_SAMPLES)]]
    result=logic.judge(appeared,vanished,both,t['span'])
    shown=logic.state(result,size)
    if shown!=result['reason']:return shown,None,[]
    steps=S['lesson']['steps']
    key=next((st for st in steps[first:last+1] if st.get('teaching',{}).get('emphasis')=='key'),steps[last])
    mm=(S['lesson'].get('source_scale') or {}).get('mm_per_unit')
    return result['reason'],logic.score(result),logic.feedback(result,key,mm)


def _as_teacher(obj):
    """How a point of the learner's mesh is compared with the teacher's frames: in the scene for a
    lesson made of parts (a part can be turned and moved before it is edited), else only scaled. Reads only."""
    m=obj.matrix_world.copy()
    if (S.get('lesson') or {}).get('project'):return lambda c:m@c
    scale=m.decompose()[2]
    return lambda c:Vector((c.x*scale.x,c.y*scale.y,c.z*scale.z))


def _learner_points(obj):
    """Read-only copy of the learner's mesh, placed as the teacher's frames. Writes nothing."""
    if obj.mode=='EDIT':
        import bmesh
        bm=bmesh.from_edit_mesh(obj.data)
        order={v:i for i,v in enumerate(bm.verts)}
        cos=[v.co for v in bm.verts];faces=[[order[v] for v in f.verts] for f in bm.faces]
    else:
        mesh=obj.data
        cos=[v.co for v in mesh.vertices];faces=[list(f.vertices) for f in mesh.polygons]
    placed=_as_teacher(obj)
    return [placed(c) for c in cos],faces


# Steps that leave the surface where it was (face direction, merging points
# that lie together): a turn made only of them is judged on the learner's
# own last operation.
FACE_DIRECTION_ONLY=('mesh.normals_make_consistent','mesh.flip_normals','mesh.remove_doubles')


def _check_turn(first,last):
    """(state, feedback lines). The learner's active mesh is brought to the
    teacher's size and position, then judged on the design move, not on exact
    numbers (turn_check). Reads only."""
    if _object_step(S['lesson']['steps'][last]):
        return _check_objects(first,last)
    win,_,_=_learner_window()
    obj=win.view_layer.objects.active if win else None
    if obj is None or obj.type!='MESH':return 'no_mesh',None,[]
    steps=S['lesson']['steps'][first:last+1]
    if steps and all(st.get('operator') in FACE_DIRECTION_ONLY for st in steps):
        # Only face directions change (Recalculate Outside): nothing to measure
        # on the surface, so the learner's own last operation decides. Reads only.
        op=_learner_last_op() or {}
        want={'mesh.normals_make_consistent':'MESH_OT_normals_make_consistent','mesh.flip_normals':'MESH_OT_flip_normals',
              'mesh.remove_doubles':'MESH_OT_remove_doubles'}
        return ('match',None,[]) if op.get('id')==want[steps[-1]['operator']] else ('missing',None,[])
    if _untouched(first):
        return 'missing',None,[]      # untouched since the teacher began: small changes must not pass by themselves
    t=_turn_target(first,last)
    if t.get('wire'):return _check_wire_turn(obj,first,last,t)
    verts,faces=_learner_points(obj)
    if not faces or len(faces)>40000:return 'shape',None,[]
    if first==last:       # one pull by hand is judged as a pull, by eye: "about there" counts (user, 2026-12-24)
        step=S['lesson']['steps'][last];share=_pulled_share(step)
        if step['operator']=='transform.resize' and S['lesson'].get('project') and _subs(step) and all(_sub_done(last,x['key']) for x in _subs(step)):
            return 'match',100,[]        # each direction was already accepted: no second, stricter look
        if share is not None and share>=.02:
            return ('match',100,[]) if _pulled_enough(step,share) else ('bigger' if share>1 else 'smaller',None,[])
    from mathutils.bvhtree import BVHTree
    lo=[min(v[i] for v in verts) for i in range(3)];hi=[max(v[i] for v in verts) for i in range(3)]
    span=max(h-l for h,l in zip(hi,lo))
    if span<=1e-9:return 'shape',None,[]
    logic=_verification_logic()
    if logic.still_before([h-l for h,l in zip(hi,lo)],t['before_dims'],t['after_dims']):
        return 'missing',None,[]      # proportions still the starting shape's: "not there yet", never "smaller"
    mm=(S['lesson'].get('source_scale') or {}).get('mm_per_unit')
    size=_verification_logic().size_verdict(span,_turn_target(first,last)['span'],_turn_target(first,last)['span']*mm/1000 if mm else None)
    center=Vector([(h+l)/2 for h,l in zip(hi,lo)]);k=t['span']/span
    if S.get('turn'):S['turn']['fit']=(tuple(center),1/k,tuple(t['center']))   # overlay follows the learner's size
    mapped=[(v-center)*k+t['center'] for v in verts]
    mine=BVHTree.FromPolygons(mapped,faces)
    def d(tree,q):
        hit=tree.find_nearest(q)
        return hit[3] if hit[0] is not None else float('inf')
    appeared=[(d(mine,q),d(t['before'],q)) for q in t['appeared']]
    vanished=[(d(mine,q),d(t['after'],q)) for q in t['vanished']]
    both=[d(mine,q) for q in t['samples']]+[d(t['after'],v) for v in mapped[::max(1,len(mapped)//TURN_SAMPLES)]]
    result=logic.judge(appeared,vanished,both,t['span'])
    last_step=S['lesson']['steps'][last]
    if last_step.get('operator')=='mesh.loopcut_slide' and not logic.has_cut(
            mapped,'XYZ'.index(last_step['args'].get('axis','X'))):
        return 'missing',None,[]      # the cut adds no surface: look for the new edge loop instead
    shown=_verification_logic().state(result,size)
    if shown!=result['reason']:return shown,None,[]
    steps=S['lesson']['steps']
    key=next((st for st in steps[first:last+1] if st.get('teaching',{}).get('emphasis')=='key'),steps[last])
    logic=_verification_logic()
    return result['reason'],logic.score(result),logic.feedback(result,key,mm)


OBJECT_TOL=.03     # a placed part's box as typed: within 3 % of its own size; by hand: op_actions.box_fits


def _scene_parts():
    """Read-only: every mesh object of the learner, hidden with H or not, as (object, vertex
    count, scene box lo, hi), from its mesh as last left in Object Mode."""
    import numpy as np
    win,_,_=_learner_window()
    layer=win.view_layer if win else bpy.context.view_layer
    out=[]
    for o in layer.objects:
        if o.type not in ('MESH','CURVE') or snapping.is_point(o) or not (o.visible_get(view_layer=layer) or o.hide_get(view_layer=layer)):continue      # hidden with H: still in its place
        if o.type=='CURVE':          # a curve as drawn: the line, or its tube (2026-12-19)
            co=_curve_drawn(o)
            if co is None:continue
            n=len(co)
        else:
            n=len(o.data.vertices)
            if not n:continue
            co=np.empty(n*3,dtype=np.float64);o.data.vertices.foreach_get('co',co);co=co.reshape(-1,3)
        m=np.array(o.matrix_world,dtype=np.float64)
        w=co@m[:3,:3].T+m[:3,3]
        out.append((o,n,w.min(axis=0),w.max(axis=0)))
    return out


def _curve_drawn(o):
    """Read-only: a curve object's drawn points (object space), or None."""
    import numpy as np
    try:
        ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get());me=ev.to_mesh()
        try:
            n=len(me.vertices)
            if not n:return None
            co=np.empty(n*3,dtype=np.float64);me.vertices.foreach_get('co',co);return co.reshape(-1,3)
        finally:ev.to_mesh_clear()
    except Exception:return None


def _curve_points_of(o):
    """Read-only: (scene position, selected) of every control point of a curve."""
    m=o.matrix_world;out=[]
    for sp in o.data.splines:
        if sp.type=='BEZIER':out+=[(m@p.co,p.select_control_point) for p in sp.bezier_points]
        else:out+=[(m@Vector(tuple(p.co)[:3]),p.select) for p in sp.points]
    return out


def _curve_check(spec,active):
    """Read-only checks of a curve action (actions.py 'curve_*')."""
    if active.type!='CURVE':return spec['type']=='obj_mesh' and active.type=='MESH' and active.mode=='OBJECT' and any(
        it[0]==active and _same_place(it,spec['place']) for it in _scene_parts())
    tol=OBJECT_TOL*float(spec.get('span') or 1.)+1e-4
    near=lambda a,b:all(abs(float(x)-float(y))<=tol for x,y in zip(a,b))
    if spec['type']=='curve_added':
        return active.mode=='OBJECT' and any(it[0]==active and _same_place(it,spec['place']) for it in _scene_parts())
    if spec['type']=='curve_bevel':
        return (abs(active.data.bevel_depth-spec['depth'])<=1e-3*max(1.,spec['depth'])+1e-6
                and active.data.bevel_resolution==spec['resolution'])
    pts=_curve_points_of(active)
    if spec['type']=='curve_pick':       # just these control points selected
        if active.mode!='EDIT':return False
        sel=[p for p,s in pts if s]
        return len(sel)==len(spec['at']) and all(any(near(p,w) for p in sel) for w in spec['at'])
    if spec['type']=='curve_points':     # every control point where it goes
        want=[q for sp in spec['points'] for q in sp]
        return len(pts)==len(want) and all(near(p,w) for (p,_),w in zip(pts,want))
    return False


def _is_part(obj,place):
    """Read-only: is this learner object the part at `place` (its box as last left in Object Mode)?"""
    return any(it[0]==obj and _same_place(it,place) for it in _scene_parts())


def _same_place(item,want,start=None):
    """The part is where it goes: as typed, or near enough by hand (op_actions.box_fits)."""
    if _exact_place(item,want) or op_actions.box_fits(item[2],item[3],want,start,_model_span()) or _tilted_there(item,want,start):return True
    own,start=_own_places(want,start)
    return own is not None and op_actions.box_fits(item[2],item[3],own,start,_model_span())


def _own_places(*places):
    """These places as the learner's own part, or the one it is a copy of, really stands there, if an earlier step took it
    although it is a little different (_keep_own): what was right then is not wrong later. None for all when it is not so."""
    kept=S.get('own_parts');name=places[0].get('id')
    if not kept or kept[0]!=id(S['lesson']) or name is None:return (None,)*len(places)
    by=following.copied_from(S['lesson']['steps'],name,kept[1])
    return tuple(p and by and {**p,'lo':[a+b for a,b in zip(p['lo'],by[0])],'hi':[a+b for a,b in zip(p['hi'],by[1])]} for p in places)


def _keep_own(index):
    """A step has just been ticked: how the learner's part differs from the lesson's, when it is not about the same. Reads only."""
    step=S['lesson']['steps'][index];want=next((p for p in step.get('placements') or () if p['id']==step.get('object') and not p.get('given')),None)
    if want is None or not _object_step(step) or (step.get('args') or {}).get('with') or not all(_sub_done(index,x['key']) for x in _subs(step) or ()):return
    win,_,_=_learner_window();item=next((it for it in _scene_parts() if win and it[0]==win.view_layer.objects.active),None)
    if item is None:return
    if (S.get('own_parts') or (None,))[0]!=id(S['lesson']):S['own_parts']=(id(S['lesson']),{})
    by=tuple([float(a)-b for a,b in zip(now,want[k])] for now,k in ((item[2],'lo'),(item[3],'hi')));kept=S['own_parts'][1];kept.pop(want['id'],None)
    if not _same_place(item,want) and max(map(abs,[*by[0],*by[1]]))<.5*max(h-l for l,h in zip(want['lo'],want['hi'])):kept[want['id']]=by


def _tilted_there(item,want,start,axis=slice(None)):
    """A part turned a few degrees off in an earlier step fills a wider box ever after, most of all a small
    one: it is judged by its own shape and its middle (in the direction `axis`, or all), whatever is done with it next."""
    tol=op_actions.TOL_PLACE*_model_span()
    if not turning.middle_near(item[2],item[3],want,tol,axis):return False
    turn=S.get('turn');steps=S['lesson']['steps']
    last=turn['last'] if turn and turn['last']!=START else engine.position(S['lesson'],S['elapsed'])['index']
    shape=turning.shape_in_box(steps[:last+1],want);points=_world_points(item[0]) if shape is not None else None
    return points is not None and turning.moved_there(points,shape,want,start,tol,axis)


def _exact_place(item,want):
    import numpy as np
    _,n,lo,hi=item       # the box only: a hand-built part may have a few more or fewer points
    span=max(h-l for l,h in zip(want['lo'],want['hi'])) or 1.
    tol=OBJECT_TOL*span+1e-4
    return bool(np.all(np.abs(lo-np.array(want['lo']))<=tol) and np.all(np.abs(hi-np.array(want['hi']))<=tol))


def _world_points(o):
    """Read-only: a part's points in the scene, as (n, 3), or None."""
    import numpy as np
    if o.type=='CURVE':
        co=_curve_drawn(o)
        if co is None:return None
    else:
        co=np.empty(len(o.data.vertices)*3,dtype=np.float64);o.data.vertices.foreach_get('co',co);co=co.reshape(-1,3)
    m=np.array(o.matrix_world,dtype=np.float64)
    return co@m[:3,:3].T+m[:3,3]


def _placed(item,want,spec):
    """One whole-part action done: in place by its box, and for a turn also turned the right way. A part turned
    by eye, a few degrees off, fills a wider box and is judged by its shape instead."""
    ok=_same_place(item,want,spec.get('start'));shape=spec.get('shape')
    last=shape and want is (spec.get('places') or [spec['place']])[-1]      # the shape is known for the step's end only
    if not last or ok and not spec.get('turned'):return ok
    points=_world_points(item[0])
    if points is None:return ok
    if ok:return turning.faces_right(points,shape[1],shape[0])
    return turning.in_place(points,shape[1],shape[0],op_actions.TOL_PLACE*_model_span())


def _turned_wrong(first,last):
    """Parts turned in steps first..last that now face another way than the teacher's."""
    steps=S['lesson']['steps'];wrong=[]
    turned={st.get('object') for st in steps[first:last+1] if st.get('operator')=='object.transform' and (st.get('args') or {}).get('transform')=='rotate'}
    for part in turned:
        done=[st for st in steps[first:last+1] if st.get('object')==part and st.get('frames')][-1]
        want=next((p for p in steps[last].get('placements') or [] if p.get('id')==part and not p.get('given')),None)
        item=next((it for it in _scene_parts() if want and _same_place(it,want)),None)
        points=_world_points(item[0]) if item else None
        if points is not None and not turning.faces_right(points,done['frames'][-1]['vertices'],done['frames'][0]['vertices'] if done['operator']=='object.transform' else None):wrong.append(want)
    return wrong


def _match_places(wanted,parts,starts=None):
    """One-to-one match of the parts that should be in place: exact ones first,
    then each of the rest with the closest part near enough by hand. `starts`:
    {part id: its box before the step}, for the part the step moves."""
    free=list(parts);rest=[]
    for want in wanted:
        hit=next((it for it in free if _exact_place(it,want)),None)
        if hit is None:rest.append(want)
        else:free.remove(hit)
    off=lambda it,want:sum(abs(float(a)-b) for a,b in zip([*it[2],*it[3]],[*want['lo'],*want['hi']]))
    missing=[]
    for want in rest:
        near=[it for it in free if _same_place(it,want,(starts or {}).get(want.get('id')))]
        if near:free.remove(min(near,key=lambda it:off(it,want)))
        else:missing.append(want)
    return missing


def _starts(step):
    """{part id: box before the step} for the part a step moves, turns or sizes."""
    box=op_actions.start_box(step)
    return {step.get('object'):box} if box else {}


def _by_shape(want,parts,last):
    """A part turned a few degrees off fills a wider box: judged by its shape at this point of the lesson."""
    shape=next((st['frames'][-1]['vertices'] for st in reversed(S['lesson']['steps'][:last+1]) if st.get('object')==want.get('id') and st.get('frames')),None)
    if shape is None:return False
    tol=op_actions.TOL_PLACE*_model_span()
    return any(turning.in_place(p,shape,None,tol) for p in (_world_points(it[0]) for it in parts) if p is not None)


def _apart(index):
    """Pieces that step `index` joins and that are still parts of their own. The joined part can be about as large as
    its biggest piece, so its box alone does not tell. Read-only."""
    steps=S['lesson']['steps'];step=steps[index]
    pieces=[p for p in steps[index-1].get('placements') or () if p['id'] in step['args']['parts']]
    wanted=[p for p in step.get('placements') or () if not p.get('given')]
    missing=_match_places(wanted+pieces,_scene_parts())
    return [p for p in pieces if p not in missing]


def _check_objects(first,last):
    """(state, score, feedback) for whole-part turns: every part that should
    be in the scene by now is there, with its shape and place (any object
    name, any order). Reads only."""
    places=S['lesson']['steps'][last].get('placements') or []
    wanted=[p for p in places if not p.get('given')]    # given parts are the teacher's only
    if not wanted:return ('match',None,[]) if places else ('error',None,[])
    parts=_scene_parts();missing=_match_places(wanted,parts,_starts(S['lesson']['steps'][last]))
    missing=[w for w in missing if not _by_shape(w,parts,last)]+_turned_wrong(first,last)
    missing+=[p for i in range(first,last+1) if S['lesson']['steps'][i].get('operator')=='object.join' for p in _apart(i)]
    if not missing:return 'match',None,[f'All {len(wanted)} parts are in place.']
    return 'place',None,[f'{len(wanted)-len(missing)} of {len(wanted)} parts are in place.']


def _part_at_goal(item,spec):
    """One of several moves in a row (S X, S Y, S Z): done once the part is where it, or a later one, puts it."""
    if any(_placed(item,p,spec) for p in spec.get('places') or [spec['place']]):return True
    axis=spec.get('axis');place,start=spec['place'],spec.get('start')
    if item[0].name in (S.get('turn') or {}).get('others',()):return False      # another part that happens to be as high (or as far) as this one goes
    if axis is None:return False
    own=_own_places(place,start)
    return any(p and op_actions.box_fits(item[2],item[3],p,s,_model_span(),axis) for p,s in ((place,start),own)) or _tilted_there(item,place,start,axis)


def _object_check(spec):
    """Read-only checks of one Object Mode action (actions.py 'obj_*')."""
    win,_,_=_learner_window()
    active=win.view_layer.objects.active if win else None
    if spec['type'] in ('obj_hidden','obj_shown','obj_put_away'):
        away=any(it[0].hide_get(view_layer=win.view_layer) for it in _there(spec['place'])) if win else False
        if spec['type']!='obj_hidden':return away==(spec['type']=='obj_put_away')
        turn=S.get('turn') or {};i=turn.get('first')
        return away or i not in (None,START) and _check_turn(i,i)[0]=='match'      # done without hiding it: fine too
    if active is not None and (spec['type'].startswith('curve_') or spec['type']=='obj_mesh'):return _curve_check(spec,active)
    if active is None or active.type not in ('MESH','CURVE') or active.mode!='OBJECT':return False
    item=next((it for it in _scene_parts() if it[0]==active),None)
    if item is None:return False
    if spec['type']=='obj_picked':return all(_selected_there(p) for p in [*spec['pieces'],spec['place']])
    if spec['type']=='obj_at' and spec.get('set'):       # a whole set: every part of it is there
        free=[it for it in _scene_parts() if it[0].name not in (S.get('turn') or {}).get('others',())]
        return all(any(_part_at_goal(it,m) for it in free) for m in spec['set'])
    if spec['type']=='obj_added':        # a new plane/cube is the active object
        return item[1]==spec['count'] and len(_scene_parts())>=spec['objects']
    # Each item stays done once done (the card ticks them in order): the part
    # to copy is clicked, or the active object already shares its mesh (it is
    # a linked copy of it, even after being moved).
    if spec['type'] in ('obj_pick','obj_linked'):
        parts=_scene_parts();place=spec['place']
        src=[it for it in parts if _exact_place(it,place)] or [it for it in parts if _same_place(it,place)]
        # obj_linked: Alt+D, a linked copy of the part to copy
        return any(active.data==it[0].data for it in src) and (spec['type']=='obj_pick' or active.data.users>=spec['users'])
    if spec['type']=='obj_copied':       # the copy is there, on top of the first one or already on its way
        return not _dragging() and len(_scene_parts())>=spec['objects'] and any(_same_place(item,p) for m in spec.get('set') or [spec] for p in [m['place'],*m['places']])
    if spec['type']=='obj_all_applied':  # Convert to Mesh: no piece has a modifier left
        return _same_place(item,spec['place']) and not any(it[0].modifiers for p in [spec['place'],*spec['pieces']] for it in _there(p))
    if spec['type']=='obj_joined':
        steps=S['lesson']['steps'];place=spec['place']
        index=next(i for i,st in enumerate(steps) if st.get('operator')=='object.join' and st.get('object')==place['id'] and place in st['placements'])
        return _same_place(item,place) and not _apart(index)
    if spec['type']=='obj_at':           # this part where it goes (typed Location / Rotation / Size)
        return _part_at_goal(item,spec)
    if spec['type']=='obj_applied':      # Ctrl+A leaves the shape where it is: the numbers themselves read 0, 0 and 1 again
        turned=active.matrix_basis.to_quaternion().angle
        off={'location':max(map(abs,active.location))/_model_span(),'rotation':min(turned,2*math.pi-turned),'scale':max(abs(v-1) for v in active.scale)}
        return all(off[k]<1e-3 for k in spec['applied']) and _same_place(item,spec['place'],spec.get('start'))
    if spec['type']=='mod_on':           # a modifier on this part with the taught settings
        return _same_place(item,spec['place']) and any(_modifier_matches(m,spec) for m in active.modifiers)
    if spec['type']=='mod_applied':      # applied: the modifier is gone, its result is the mesh
        return all(m.name!=spec['name_hint'] for m in active.modifiers) and _same_place(item,spec['place'])
    return False


def _modifier_matches(mod,spec):
    """Read-only: the learner's modifier has the type and every taught setting."""
    if spec.get('modifier') and mod.type!=spec['modifier']:return False
    return all(_setting_matches(mod,spec,key,want) for key,want in cutting.settings(mod.type,spec.get('settings') or {}).items())


def _setting_matches(mod,spec,key,want):
    """One setting: numbers within a small tolerance, another part by where it is."""
    have=getattr(mod,key,None)
    if isinstance(want,dict):
        place=(spec.get('parts') or {}).get(want['part'])
        return have is not None and (place is None or any(it[0]==have for it in _there(place)))
    if isinstance(want,(bool,str)):return have==want
    try:
        got=list(have) if isinstance(want,list) else [have];want=want if isinstance(want,list) else [want]
        return len(got)==len(want) and all(bool(g)==w if isinstance(w,bool) else abs(float(g)-float(w))<=1e-3*max(1.,abs(float(w))) for g,w in zip(got,want))
    except (TypeError,ValueError):return False


def _step_label(index):
    """The step's own name ('Make a wide, low base'); no 'Step 2 of 8' (user feedback 2026-12-10)."""
    st=S['lesson']['steps'][index]
    return str(st.get('title') or st.get('tool') or 'Next operation')


def _turn_label(turn):
    if turn['first']==START:
        return 'Let’s start: '+str(S['lesson'].get('title') or 'the model').lower()
    return _step_label(turn['last'])


def _turn_text(turn):
    """Title of the turn the learner now builds: the step, feature or decision."""
    lesson=S['lesson'];steps=lesson['steps'];level=turn.get('level','FEATURE')
    if turn.get('ask'):return 'Welcome back'
    if turn['first']==START:return 'Start from an empty scene' if _base_kind()=='empty' else 'Start from a '+_base_kind().title()
    if turn.get('action'):
        step=steps[turn['first']]
        return '   →   '.join(_action_text(step,a) for a in turn['needs'])
    if level=='CHAPTER':
        d=engine.design_decisions(lesson)[engine.decision_index(lesson,turn['first'])]
        return str(d.get('title','This decision'))
    if level=='STEP':
        st=steps[turn['first']]
        name=st.get('tool') or blender_look.OPERATOR_TITLES.get(st.get('operator'),'Operation')
        n=turn['last']-turn['first']+1
        return name+(f' ×{n}' if n>1 else '')+(('  ·  '+st['shortcut']) if st.get('shortcut') else '')
    key=next((st for st in steps[turn['first']:turn['last']+1] if st.get('teaching',{}).get('emphasis')=='key'),steps[turn['last']])
    return str(key.get('title') or steps[turn['first']].get('group') or 'This feature')


_SELECT_CACHE={}
TURN_STATUS={'waiting':'','missing':'Highlighted part not there yet','place':'Not every part is in place yet  ·  check Location and Rotation','shape':'Differs from the teacher’s  ·  keep going or Ctrl+Z',
             'bigger':'Much bigger than the teacher’s','smaller':'Much smaller than the teacher’s',
             'no_mesh':'Select your mesh','error':'Could not compare',
             'start_mode':'Back to Object Mode:  mode menu, top left','start_delete':'Delete the existing shape:  Object  ▸  Delete',
             'start_clear':'Clear the scene:  Select  ▸  All (A), then Object  ▸  Delete (X)',
             'start_add':'Add it:  Add  ▸  Mesh  ▸  {base}'}


_STEP_THUMBS={}
THUMB_PX=168     # offscreen size; drawn smaller on HiDPI-independent cards


THUMB_NEW=(.93,.45,.93)   # the part this stage adds (project lessons), the teacher's magenta, softer


def _thumb_triangles(lesson,index):
    """(triangles, 0 / 1 new / 2 only shown per triangle, framing points) for the picture
    at the end of step `index`. A project lesson's picture is the whole
    teacher model so far (user feedback 2026-12-18: a rod or a block alone
    says nothing about the engine; the cards should build it up), framed on
    the finished model so every card shares one view, with the part of this
    stage's parts in a soft magenta. Single-part lessons: that step's mesh."""
    import numpy as np
    steps=lesson['steps']
    def tris(frame):
        frame=frame.get('shown') or frame
        v=np.asarray(frame['vertices'],dtype=np.float32)
        t=np.asarray(frame.get('triangles') or [x for f in frame['faces'] for x in _fan(f)],dtype=np.int64).reshape(-1,3)
        return v,v[t]
    if not lesson.get('project'):
        v,tri=tris(steps[index]['frames'][-1])
        return tri,np.zeros(len(tri),dtype=int),v
    def latest(upto):
        last={}
        for i in range(upto):
            name=steps[i].get('object')
            if name is not None and steps[i].get('frames'):last[name]=i
        return last
    try:          # the parts this stage works on (a design stage spans several parts, 2026-12-18)
        d=engine.design_decisions(lesson)[engine.decision_index(lesson,index)]
        now={steps[i].get('object') for i in range(d['start'],d['end']+1)}
    except Exception:
        now={steps[index].get('object')}
    parts=[];flags=[]
    for name,i in latest(index+1).items():
        _,tri=tris(steps[i]['frames'][-1]);parts.append(tri);flags.append(np.full(len(tri),2 if engine.is_given(steps[i]) else int(name in now)))
    whole=[tris(steps[i]['frames'][-1])[0] for i in latest(len(steps)).values()]
    return np.concatenate(parts),np.concatenate(flags),np.concatenate(whole)


def _step_thumb(index):
    """The teacher's model at the end of step `index`, rendered once into an
    offscreen texture (depth-tested, Blender-grey, fixed 3/4 view)."""
    import numpy as np
    key=(id(S['lesson']),index)
    if key in _STEP_THUMBS:return _STEP_THUMBS[key]
    off=None
    try:
        tri,new,v=_thumb_triangles(S['lesson'],index)
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
        eye=np.array(THUMB_EYE,dtype=np.float32);eye/=np.linalg.norm(eye)
        light=eye+np.array((-.3,.2,.6),dtype=np.float32);light/=np.linalg.norm(light)
        shade=np.clip(.30+.55*np.abs(n@light)+.15*np.abs(n@eye),0,1)
        tint=np.array([(.80,.80,.80),THUMB_NEW,TEACHER_GIVEN],dtype=np.float32)[new]
        rgb=np.repeat(shade[:,None]*tint,3,axis=0)
        colors=np.concatenate([rgb,np.ones((len(rgb),1),dtype=np.float32)],axis=1)
        pos=tri.reshape(-1,3)
        lo,hi=v.min(axis=0),v.max(axis=0);c=(lo+hi)/2;r=float(np.linalg.norm(hi-lo))/2 or 1.
        view=(Matrix.Translation((0,0,-3*r))@Vector(tuple(eye)).to_track_quat('Z','Y').to_matrix().to_4x4().inverted()
              @Matrix.Translation(Vector(tuple(-c))))
        f=1/(.8*r)      # framed close: the model fills the card picture (user request 2026-12-19)
        proj=Matrix(((f,0,0,0),(0,f,0,0),(0,0,-1/(3*r),-1),(0,0,0,1)))
        off=gpu.types.GPUOffScreen(THUMB_PX,THUMB_PX)
        shader=gpu.shader.from_builtin('SMOOTH_COLOR')
        batch=batch_for_shader(shader,'TRIS',{'pos':pos,'color':colors})
        with off.bind():
            fb=gpu.state.active_framebuffer_get();fb.clear(color=(0.,0.,0.,0.),depth=1.)
            gpu.state.depth_test_set('LESS_EQUAL');gpu.state.depth_mask_set(True)
            with gpu.matrix.push_pop(),gpu.matrix.push_pop_projection():
                gpu.matrix.load_matrix(view);gpu.matrix.load_projection_matrix(proj)
                shader.bind();batch.draw(shader)
            gpu.state.depth_test_set('NONE');gpu.state.depth_mask_set(False)
    except Exception as exc:
        S['status']='Thumbnail: '+str(exc)[:80];off=None
    _STEP_THUMBS[key]=off
    return off


def _draw_turn_card():
    """A compact action card with a visual teacher/learner phase cue.

    The teacher's moving cursor marks the demonstration; the learner phase is
    marked by the focused target and arrow. Optional design context belongs to
    the completed modeling turn, not each intermediate UI action."""
    S['turn_buttons']={};S['turn_card_rect']=None
    turn=S.get('turn')
    if not turn or not S['lesson']:return
    ctx=bpy.context;k=_k();left,bottom,right,top=_card_window(ctx)
    ok=bool(turn['ok_at'])
    title='';what=_turn_text(turn)   # phase is shown by teacher cursor vs learner spotlight, not a text label
    label=_turn_label(turn)       # what we are doing, always above the action (user feedback 2026-12-08)
    status='✓  Right' if ok else TURN_STATUS.get(turn['state'],'')     # no score (user decision 2026-12-05)
    ts=round(22*k);bs=round(17*k);fs=round(15*k);pad=18*k;bh=38*k;gap=10*k
    status=status.replace('{base}',_base_kind().title())
    sel=turn.get('sel')
    if sel and not ok and (_helped(turn,'select') or (sel[0]==sel[1] and not sel[2])):
        status=turn_check.selection_text(sel[:3],sel[3],sel[4])   # live selection guide (or its ✓ once done)
        if turn.get('action') and len(sel)>5:status=turn_check.pick_text(sel[5],sel[3],sel[2])   # one at a time
        if turn.get('phase')=='you' and sel[2] and turn.get('sel_left'):status=''       # left from the step before: not their mistake
        if status==what:status=''
    replay_hint=not ok and _helped(turn,'replay')
    if replay_hint:status=TURN_STATUS['missing']+'  ·  ↺ watch it again'
    # Action cards stay task-focused: the teacher's explanation is spoken, and
    # the learner card needs only the next action. Repeating the goal and full
    # explanation here made both cards dense (especially for Boolean steps).
    why_lines=[turn.get('you')] if turn.get('action') and turn.get('phase')!='show' and turn.get('you') else [] if turn.get('action') else [turn['explain']] if turn.get('explain') and not ok else turn.get('feedback') if ok else (_differs_feedback(turn) if _helped(turn,'why') else None)
    # A recorded lesson whose author (or the Studio's AI) wrote the step in plain words: the card shows those words in
    # place of the action label (user request 2026-12-24); the exact keys stay in the hint at the cursor.
    if turn.get('fix') and not ok or turn.get('action') and turn['first']!=START and _step_do(turn['first']):
        return _draw_task_card(turn,status,ok,replay_hint or _offers_help(turn,time.monotonic()),(left,bottom,right,top),k)
    told=_told_how(turn)
    if told:what=label;label='';why_lines=[told]     # the step's name moves into the row beside the buttons
    if turn.get('more') and turn.get('more_open') and why_lines is not None:why_lines=list(why_lines)+[turn['more']]
    labels=([] if turn['first']==START else [('TURN_REPLAY','↺')])+([('TURN_MORE','Less' if turn.get('more_open') else 'Tell me more')] if turn.get('more') else [])+(
        [('TURN_WHY','Why?')] if ok and why_lines and not turn.get('action') else [])+(
        [('TURN_COMPARE',COMPARE)] if comparing.possible(S) else [])+[('TURN_SKIP','Next  ›' if ok else 'From the start  ›' if turn.get('ask') else 'Skip  ›')]
    nudge={'TURN_REPLAY'} if replay_hint else set()
    bws=[max(bh,_measure(l,bs)+30*k) for _,l in labels]
    head=(_measure(title,ts)+14*k if title else 0)+_measure(what,bs)
    w=min(right-left-20*k,head+sum(bws)+gap*len(bws)+2*pad+20*k)
    notes=[]
    if why_lines and (turn.get('why') or not ok or turn.get('action')):     # before a match the teacher's reason shows directly
        w=max(w,min(right-left-20*k,(640 if told else 520)*k))
        for line in why_lines:notes+=_wrap_px(line,w-2*pad,fs,4 if told else 3)
    picture=_illustration(turn.get('more_image')) if turn.get('more_open') and turn.get('more_image') else None
    pic_w=pic_h=0;pic_caption=[]
    if picture:
        _,iw,ih=picture[:3]
        pic_w=min(w-2*pad,420*k)
        pic_h=min(pic_w*ih/max(1,iw),220*k)
        pic_caption=_wrap_px(turn.get('more_caption',''),pic_w,round(fs*.8),2) if turn.get('more_caption') else []
    w=max(w,min(right-left-20*k,_measure(label,fs)+2*pad))
    if status:w=max(w,min(right-left-20*k,_measure(status,bs)+2*pad))   # the status line is not wrapped
    notes_h=len(notes)*fs*1.35+(8*k if notes else 0)
    image_h=pic_h+(len(pic_caption)*fs*.95+6*k if pic_h else 0)
    lab_h=fs*1.6 if label else 0
    h=pad*2+bh+((bs+8*k) if status else 0)+notes_h+image_h+lab_h
    x=left+(right-left-w)/2;y=bottom+24*k
    S['turn_card_rect']=(x,y,w,h)      # the teacher's caption keeps clear of it (next frame)
    gpu.state.blend_set('ALPHA')
    try:
        point=_focus_point_in_view(ctx) if not ok and _pointing() else None
        if point:     # one big arrow from the card to the real control (2026-12-08)
            a=.75+.25*math.sin(time.monotonic()*5)
            _arrow(x+24*k,y+h,point[0]+6*k,point[1]-(4*k if point[1]>y+h else 0),k*1.4,(1.,.78,.05,a))
        _card(x,y,w,h,k)
        # Lavender marks the teacher's demonstration; the learner phase uses
        # the active amber cue together with the live spotlight and arrow.
        _rrect(x,y+h-6*k,w,6*k,3*k,(.16,.62,.32,1) if ok else (TEACHER_SOLID+(1.,) if turn.get('phase')=='show' else ACCENT))
        lx=x+pad
        _font(lx,y+h-pad-fs+2*k,label,fs,ACCENT)
        row=y+h-pad-bh-lab_h
        _font(lx,row+(bh-ts)/2+3*k,title,ts,INK)
        _font(lx+(_measure(title,ts)+14*k if title else 0),row+(bh-bs)/2+3*k,what,bs,ACCENT if told else (.30,.34,.40,1))
        base=y+pad
        for line in reversed(notes):
            _font(lx,base,line,fs,(.30,.34,.40,1));base+=fs*1.35
        if notes:base+=8*k
        if picture:
            _draw_texture(picture[0],lx,base,pic_w,pic_h)
            base+=pic_h+6*k
            for line in pic_caption:
                _font(lx,base,line,round(fs*.8),(.42,.45,.50,1));base+=fs*.95
            base+=6*k
        if status:_font(lx,base,status,bs,(.16,.55,.28,1) if ok else ACCENT)
        bx=x+w-pad
        for (action,label),bw in reversed(list(zip(labels,bws))):
            bx-=bw;rect=(bx,row,bw,bh)
            primary=action=='TURN_SKIP' or action=='TURN_COMPARE' and comparing.held(S)
            if action in nudge:_rrect(rect[0]-5*k,rect[1]-5*k,bw+10*k,bh+10*k,bh/2+5*k,SELECT_GUIDE)   # the help that fits now
            if not primary:_rrect(rect[0]-1.5*k,rect[1]-1.5*k,bw+3*k,bh+3*k,bh/2+1.5*k,(.30,.39,.47,1))
            _rrect(*rect,bh/2,ACCENT if primary else (1,1,1,1))
            _font(rect[0]+(bw-_measure(label,bs))/2,rect[1]+(bh-bs)/2+3*k,label,bs,(1,1,1,1) if primary else (.30,.39,.47,1))
            S['turn_buttons'][action]=rect
            bx-=gap
    finally:gpu.state.blend_set('NONE')

def _step_do(index):
    """What this step does to the shape, in one plain sentence without keys or numbers, if the lesson has it."""
    return str(S['lesson']['steps'][index].get('do') or '').strip()


def _now_line(turn):
    """The one thing to do now, in the words of the card's large line (user decision 2027-01-01): the next click in a list, the
    tool before the pull, or the next action of the step. '' where nothing is open."""
    key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None);step=S['lesson']['steps'][turn['first']]
    full=lambda text:re.sub(r' {2,}',' ',text[:1].upper()+text[1:]).rstrip('.')+'.'
    if _put_down(turn):return full(_pick_line(turn))
    sub=_properties_turn();place=sub and _properties_place(sub)
    if place:return full(_click_line(turn) or _properties_text(sub,place))      # as it is said
    if key is None:return ''
    line=_you_do(step,key,False);take,found,rest=line.partition(' from the toolbar on the left');tool=_part_tool(step,_sub(step,key))
    if found and tool:line=take+found if _learner_tool()!=tool else rest.lstrip('., ').removeprefix('and ')
    return full(line)


def _step_reason(index):
    """What the step is good for, if the lesson says it in one short sentence without sizes. A piece that is made to cut
    with says what it will cut, unless the author wrote a reason. The same reason is given once, at its first step."""
    steps=S['lesson']['steps'];own=steps[index].get('why_source')=='author-written'
    if not own and cutting.purpose(steps,index):return cutting.purpose(steps,index)
    text=str(steps[index].get('why') or '').strip()
    if not own and any(str(s.get('why') or '').strip()==text for s in steps[:index]):return ''
    return text if _step_do(index) and len(text.split())<=16 and not re.search(r'\d',text) else ''


_PICTURES={}


def _step_picture(first,last,w,h,cut_by=None):
    """The step card's before/after picture (offscreen, arrows), drawn once per step and size.
    cut_by: a step that cuts; then the part as it leaves it."""
    key=(id(S['lesson']),first,last,w,h,cut_by)
    if key not in _PICTURES:
        if len(_PICTURES)>24:_PICTURES.clear()
        lesson=S['lesson']
        try:
            d=engine.design_decisions(lesson)[engine.decision_index(lesson,first)]
            chapter={st.get('id') for st in lesson['steps'][d['start']:d['end']+1]};a=lesson['steps'][last].get('args') or {}
            if a.get('with'):chapter|={s.get('id') for s in lesson['steps'][:first] if s.get('object') in {a['source'],*(w['source'] for w in a['with'])}}      # the first set, whole
            _PICTURES[key]=step_picture.render(lesson['steps'],first,last,w,h,chapter,cut_by)
        except Exception as exc:
            print('[EXCAMPLE] step picture:',exc);_PICTURES[key]=None
    return _PICTURES[key]


COMPARE='Hold to compare'
CONTROLS=(.925,.937,.961,1)      # the Studio's ground for what one presses


def _aside(turn):
    """The part to hide, or to bring back, that is asked for now: the card is about that; None otherwise."""
    items=turn.get('checklist') or ();key=next((it['key'] for it in items if not it['done']),items[-1]['key'] if items else None)
    return _sub(S['lesson']['steps'][turn['first']],key) if key in hiding.KEYS else None


def _verdict_wide(kind,h):
    return _measure(VERDICTS[kind][0],round(h*.6))+h*.9


def _draw_verdict(x,y,h,kind,k):
    """The coloured word on a card: watch, your turn, not right yet, or right."""
    text,colour=VERDICTS[kind];size=round(h*.6)
    _rrect(x,y,_verdict_wide(kind,h),h,h/2,colour);_font(x+h*.45,y+(h-size)/2+2*k,text,size,(1,1,1,1))


SHOW_ME='Show me'


def _draw_task_card(turn,status,ok,replay_hint,window,k):
    """The step card of a lesson written as tasks (user request 2026-12-24): a picture, what to do in
    one sentence and, in grey, what it is good for. The buttons stand on their own ground at the right (user decision
    2026-12-28: what to look at and what to press are apart, no exact sizes). Slim (user decision 2026-12-26): the name of
    the step is at the hand already, so the card has a title only when it says something else."""
    left,bottom,right,_=window;first,last=turn['first'],turn['last'];step=S['lesson']['steps'][first]
    ts=round(18*k);fs=round(17*k);ss=round(14*k);pad=11*k;bh=30*k;gap=6*k
    pw,ph=round(138*k),round(92*k)
    steps=S['lesson']['steps'];done=turn.get('outcome') or '' if ok else ''
    picture=None if turn.get('fix') and not ok else _step_picture(first,last,pw,ph,first if done and cutting.result(steps,first) else cutting.begins(steps,first))
    tx=pad+(pw+14*k if picture else 0)
    fix=turn.get('fix') if not ok else None;looking=not ok and not fix and _looking()
    if fix or ok:status=''        # behind: what to put right first, instead of the step
    skip='Next  ›' if ok else 'Skip  ›';side=_measure(skip,ss+k)+22*k     # the buttons, one above the other
    compare=comparing.possible(S)
    if compare:side=max(side,bh+gap+_measure(COMPARE,ss)+22*k)        # beside the second one
    named=fix['title'] if fix else 'Look at the other side' if looking else ''
    words=_you_do(step,'look',False)[0].upper()+_you_do(step,'look',False)[1:]+'.' if looking else fix['text'] if fix else done or _step_do(first)
    aside=None if fix or looking else _aside(turn)
    if aside:words=aside['you']+'.'
    if looking:status=''
    reason='' if fix or looking or ok else aside['why'] if aside else _step_reason(first)
    if turn.get('phase')=='you' and not (ok or fix or looking or aside):        # their turn: the action is large, what it is for is grey; the reason was the teacher's
        now=_now_line(turn)
        if now:words,reason=now,'' if now==words else words
    kind=following.verdict(turn.get('phase'),ok,fix);th=24*k;tag=_verdict_wide(kind,th)+10*k;beside=named or status       # what is wrong, or what to choose, stands beside the word
    for w in (470*k,570*k,690*k):        # as narrow as the words allow
        w=min(right-left-20*k,w);room=w-tx-side-2*pad-14*k
        fits=not beside or _measure(beside,fs)<=room-tag
        title=[] if fits else _wrap_px(beside,room,fs,2);text=_wrap_px(words,room,fs,5);grey=_wrap_px(reason,room,ss,2) if reason else []
        if len(title)+len(text)+len(grey)<=3 and fits:break
    lines=th+4*k+len(title)*fs*1.4+len(text)*fs*1.4+len(grey)*ss*1.45;body=max(ph if picture else 0,2*bh+gap,lines)
    h=pad*2+body;x=left+(right-left-w)/2;y=bottom+24*k
    S['turn_card_rect']=(x,y,w,h)
    gpu.state.blend_set('ALPHA')
    try:
        point=_focus_point_in_view(bpy.context) if not ok and _pointing() and (fix or not S['lesson'].get('project')) else None      # in a lesson made of parts the hand points
        if point:
            a=.75+.25*math.sin(time.monotonic()*5)
            _arrow(x+24*k,y+h,point[0]+6*k,point[1]-(4*k if point[1]>y+h else 0),k*1.4,(1.,.78,.05,a))
        _card(x,y,w,h,k)
        ground=side+2*pad;_rrect(x+w-ground,y+1.5*k,ground-1.5*k,h-3*k,10*k,CONTROLS);_rect(x+w-ground,y+1.5*k,12*k,h-3*k,CONTROLS)     # where one presses
        _rrect(x,y+h-4*k,w,4*k,2*k,VERDICTS[kind][1])
        up=y+h-pad
        if picture:
            px,py=x+pad,up-(body+ph)/2
            _rrect(px-3*k,py-3*k,pw+6*k,ph+6*k,7*k,(*step_picture.PAPER,1))     # a rounded frame around the square picture
            _draw_texture(picture[0].texture_color,px,py,pw,ph)
            for points in picture[1]:
                at=[(px+p[0]*pw,py+p[1]*ph) for p in points]
                if len(at)>2:blender_draw.curved_arrow(at,.42*k,ACCENT)      # a turn
                else:_arrow(*at[0],*at[1],.42*k,ACCENT)
        bx=x+w-pad-side;mid=up-body/2
        low=mid-gap/2-bh;held=comparing.held(S)
        buttons=[('TURN_SKIP',skip,(bx,mid+gap/2,side,bh)),('TURN_REPLAY','↺',(bx,low,bh if compare else side,bh))]+(
            [('TURN_COMPARE',COMPARE,(bx+bh+gap,low,side-bh-gap,bh))] if compare else [])
        for action,caption,rect in buttons:
            rx,ry,rw,rh=rect;primary=action=='TURN_SKIP' or action=='TURN_COMPARE' and held
            if replay_hint and action=='TURN_REPLAY':_rrect(rx-4*k,ry-4*k,rw+8*k,rh+8*k,rh/2+4*k,SELECT_GUIDE)
            if not primary:_rrect(rx-1.5*k,ry-1.5*k,rw+3*k,rh+3*k,rh/2+1.5*k,(.30,.39,.47,1))
            _rrect(*rect,rh/2,ACCENT if primary else (1,1,1,1));size=ss if action=='TURN_COMPARE' else round(15*k)
            _font(rx+(rw-_measure(caption,size))/2,ry+(rh-size)/2+3*k,caption,size,(1,1,1,1) if primary else (.30,.39,.47,1))
            S['turn_buttons'][action]=rect
            if replay_hint and turn.get('alone') and action=='TURN_REPLAY':        # what the lit button does, under the card
                tw=_measure(SHOW_ME,ss)+18*k;_rrect(rx+rw/2-tw/2,y-22*k,tw,20*k,10*k,SELECT_GUIDE);_font(rx+rw/2-tw/2+9*k,y-22*k+(20*k-ss)/2+3*k,SHOW_ME,ss,INK)
                S['turn_buttons']['TURN_SHOW']=(rx+rw/2-tw/2,y-22*k,tw,20*k)
        base=mid+lines/2
        base-=th;_draw_verdict(x+tx,base,th,kind,k)
        if beside and fits:_font(x+tx+tag,base+(th-fs)/2+2*k,beside,fs,VERDICTS[kind][1])
        base-=4*k
        for line in title:base-=fs*1.4;_font(x+tx,base+fs*.3,line,fs,VERDICTS[kind][1])
        for line in text:base-=fs*1.4;_font(x+tx,base+fs*.3,line,fs,INK)
        for line in grey:base-=ss*1.45;_font(x+tx,base+ss*.3,line,ss,(.40,.44,.50,1))
    finally:gpu.state.blend_set('NONE')


def _told_how(turn):
    """The author's plain-words instruction for an action turn of a recorded lesson, if the export carried one."""
    lesson=S['lesson']
    # A lesson made from a .blend recording: its steps carry the recorded action ('rec'); STEP lessons keep their cards.
    if not turn.get('action') or turn['first']==START or not any('rec' in st for st in lesson['steps']):return ''
    return str(lesson['steps'][turn['first']].get('how') or '').strip()


def _differs_feedback(turn):
    """Why? before a match: the teacher's value and reason for this turn."""
    steps=S['lesson']['steps'];first,last=turn['first'],turn['last']
    key=next((st for st in steps[first:last+1] if st.get('teaching',{}).get('emphasis')=='key'),steps[last])
    return turn_check.differs_feedback(key,(S['lesson'].get('source_scale') or {}).get('mm_per_unit'))


def _header_control_x(ctx,anchor):
    """x of a 3D View header control in window-region pixels."""
    header=next((r for r in ctx.area.regions if r.type=='HEADER' and r.height>1),None)
    x0=(header.x-ctx.region.x) if header else 0
    if header is None:return None
    box,exact=_ui_place(ctx,header,anchor)
    if not exact:return None             # not sure where it is: no arrow (the whole header is framed)
    return x0+box[0]+box[2]/2


# Real Blender controls in the 3D View header: computed from Blender's own text
# widths and UI scale (replacing fixed positions that missed on a Mac, 2026-12-08).
def _header_boxes(ctx,edit=None):
    """Header control boxes from Blender's own text widths and UI scale (blender_look.header_boxes)."""
    prefs=bpy.context.preferences;ui=prefs.system.ui_scale
    try:points=prefs.ui_styles[0].widget.points
    except Exception:points=11.
    blf.size(0,points*ui)
    if edit is None:edit=ctx.mode=='EDIT_MESH'
    return blender_look.header_boxes(edit,lambda t:blf.dimensions(0,t)[0],ui)


def _header_translated():
    try:
        tr=bpy.app.translations.pgettext_iface
        return any(tr(t)!=t for t in ('Object Mode','Edit Mode')+blender_look.OBJECT_MENUS+blender_look.EDIT_MENUS)
    except Exception:return False


def _header_prepended():
    """True if an add-on draws before Blender's own header items (shifts every control)."""
    for name in ('VIEW3D_HT_header','VIEW3D_MT_editor_menus'):
        funcs=getattr(getattr(getattr(bpy.types,name,None),'draw',None),'_draw_funcs',None)
        if funcs and getattr(funcs[0],'__module__','')!='bl_ui.space_view3d':return True
    return False


def _header_doubt(ctx,area,header,edit=None):
    boxes=_header_boxes(ctx,edit)
    try:scroll=header.view2d.region_to_view(0,0)[0]
    except Exception:scroll=0.
    return boxes,blender_look.header_doubt(boxes,header.width,scroll,_header_translated(),
                                           getattr(area,'show_menus',True),_header_prepended())


def _ui_exact(target):
    """Read-only: can the precise frame for `target` be trusted in the learner's
    viewport? Decides whether the words name a "yellow-framed button" or say
    where to look (plus a shortcut). True when unknown."""
    try:
        _,area,_=_learner_window()
        if area is None:return True
        region=next((r for r in area.regions if r.type==_ui_region(target) and r.width>1),None)
        if region is None:return False
        return _ui_place(bpy.context,region,target,area=area,edit=True if target=='selectmode' else None)[1]
    except Exception:return True


def _real_ui_target():
    """The real Blender control the learner needs now (2026-12-08): ('tool', id),
    'mode', 'add', or None. The teacher's tool while it picks it; on the learner's
    turn, the current checklist action; in the start turn, the next setup action."""
    turn=S.get('turn')
    if S.get('overview_active'):
        return None
    if not S['lesson'] or S.get('overview_active') and not turn:return None
    if turn:
        if turn['first']==START:
            return {'start_mode':'mode','start_add':'add'}.get(turn.get('state'))
        if _put_down(turn):return ('tool','builtin.select_box')
        if turn.get('fix'):return 'mode' if turn['fix']['key']=='mode' else None
        if S.get('callouts_hidden') or not _helped(turn,'checklist'):return None
        items=turn.get('checklist') or [];cur=turn_check.current_item(items)
        if cur is None:return None
        if items[cur]['key'] in MODIFIER_KEYS:return 'properties' if _properties_area() else None
        tool=_part_tool(S['lesson']['steps'][turn['first']],_sub(S['lesson']['steps'][turn['first']],items[cur]['key']))
        if tool:return ('tool',tool) if bpy.context.mode=='OBJECT' and _learner_tool()!=tool else None
        a=items[cur]['anchor']
        if a in ('mode','selectmode','add','Object','Face','Mesh',op_actions.REDO_ANCHOR,*blender_look.TOOL_BAR):return a
        if a.startswith('tool:') and teacher.TOOL_IDS.get(a[5:]):return ('tool',teacher.TOOL_IDS[a[5:]])
        return None
    p=engine.position(S['lesson'],S['elapsed'])
    if not teacher.TOOL_IDS.get(p['step']['operator']):return None
    shown=p['stage']=='SELECT' and _gesture_phase(p)[0]=='TOOLPICK' if teacher.tool_after_select(p['step']) else p['stage']=='TOOL'
    return ('tool',teacher.TOOL_IDS[p['step']['operator']]) if shown else None


def _ring(x,y,w,h,k,color=(1.,.78,.05,1.)):
    """Pulse the same yellow focus around a control in either teaching phase."""
    a=.55+.45*math.sin(time.monotonic()*5)
    gpu.state.blend_set('ALPHA');gpu.state.line_width_set(4*_dpi())
    try:
        _segments([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)],(color[0],color[1],color[2],a))
    finally:gpu.state.line_width_set(1);gpu.state.blend_set('NONE')


# --- Spotlight (user feedback 2026-12-08: "I can't tell where to look") -------
# Darkening is the teacher's way to say "look here": while the teacher works, all but what the
# hand is at is a little darker. On the learner's turn nothing is darkened, they are free
# (user decision 2026-12-31; before, it was the other way round). A yellow frame, an arrow and the
# hand show what is asked, and go while the learner works; they come back for the next thing,
# a mistake, or a long pause.
DIM=(0.,0.,0.,.68)
TEACHER_DIM=(0.,0.,0.,.42)
LIGHT=110          # half the side of the light around the teacher's hand
OPENING_DIM=(0.,0.,0.,.18)
PANEL_REST=(0.,0.,0.,.38)


def _spotlight_on():
    if (S.get('turn') or {}).get('phase')=='show':return False     # look at the teacher while it shows the action
    return bool(S.get('turn')) and not S.get('overview_active') and bool(S.get('studio_player')) and not S.get('studio_mode')


def _learner_operating():
    """Has the learner pressed a key or clicked since this turn asked them?"""
    turn=S.get('turn') or {};start=turn.get('you_since') or turn.get('since');t=TEACHER.learner_input_at
    now=time.monotonic();busy=_dragging()
    if busy:turn['busy_at']=now
    if t is not None:t=max(t,turn.get('busy_at') or t)      # the pause is counted from the end of the drag
    return following.working(start,t,now,busy)


def _hands_off():
    """The learner is at work, or a cut is made and its result is looked at: no hand, frame or arrow; nor while they compare."""
    if comparing.held(S):return True
    turn=S.get('turn') or {}
    if turn.get('phase')=='result':return _dragging()
    return turn.get('phase')=='you' and _learner_operating() or bool(turn.get('ok_at') and turn.get('outcome'))


def _asked(turn):
    """The one thing asked for now; another thing is pointed at again."""
    key=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None);sub=_properties_turn()
    place=_properties_place(sub) if sub else None;ask=None
    win,area,region=_learner_window()
    if area is not None:
        with bpy.context.temp_override(window=win,area=area):ask=_panel_ask(bpy.context)
    return key,_focus_ui(),place and _properties_text(sub,place),ask and ask['text']


def _pointing():
    """The learner is asked for something and has not started yet: a frame or an arrow shows where."""
    return _spotlight_on() and not _learner_operating()


def _teacher_light():
    """(box in window pixels, how dark it is around it) while the teacher works, or None. The light goes along with the hand,
    from one thing to the next; on the learner's turn the whole picture is bright (user decision 2026-12-31). Draw-only."""
    turn=S.get('turn') or {};now=time.monotonic()
    if S.get('overview_active') or not S.get('studio_player') or S.get('studio_mode'):return None
    if not _performing() or turn['phase']=='result':        # the result is looked at in the bright picture
        lit=S.get('light');left=performing.fades(now-lit['seen']) if lit and turn.get('phase') in ('you','result') else 0.
        return (lit['box'],left) if left>0. else None
    lit=S.get('light')
    if not lit or now-lit['seen']>performing.LIGHT_FADES:lit=S['light']={'since':now,'at':now,'box':None}
    if lit['at']<now or lit['box'] is None:
        x,y=(turn.get('shown') or {}).get('round') or _hand().at(now);wanted=performing.around([(x,y)],LIGHT*_k())
        near=S.get('work_box') if turn['acts'][min(turn['act'],len(turn['acts'])-1)]['at'] in performing.ON_THE_MODEL else None
        rows=(turn.get('shown') or {}).get('rows') or ()
        if near and near[0]<=x<=near[0]+near[2] and near[1]<=y<=near[1]+near[3]:wanted=performing.around([(near[0],near[1]),(near[0]+near[2],near[1]+near[3]),(x,y)],20*_k())
        elif rows:wanted=performing.around([(x,y)]+[(a[0],a[1]) for a in rows]+[(a[0]+a[2],a[1]+a[3]) for a in rows],20*_k())
        lit.update(box=performing.moved(lit['box'],wanted,now-lit['at']),at=now)
    lit['seen']=now
    return lit['box'],1.-performing.fades(now-lit['since'])


def _draw_light():
    """Darken this region a little around the teacher's light. Draw-only."""
    found=_teacher_light()
    if not found:return
    region=bpy.context.region;(x,y,w,h),strength=found
    _dim_except(region.width,region.height,(x-region.x,y-region.y,w,h),(*TEACHER_DIM[:3],TEACHER_DIM[3]*strength),soft=70*_k())
    S['real_ui_redraw']=True


def _dim_except(w,h,hole,color=DIM,soft=0.):
    """Darken a region except `hole` = (x, y, w, h) in region pixels, or all of
    it. With `soft`, the light fades out over that many pixels around the hole."""
    if hole and soft:
        n=10;x,y,hw,hh=hole;layer=tuple(color[:3])+(1-(1-color[3])**(1/n),)
        for i in range(n):
            g=soft*i/(n-1);x0=max(0.,x-g);y0=max(0.,y-g)
            _dim_except(w,h,(x0,y0,min(w,x+hw+g)-x0,min(h,y+hh+g)-y0),layer)
        return
    gpu.state.blend_set('ALPHA')
    try:
        if not hole:_rect(0,0,w,h,color);return
        x,y,hw,hh=hole
        _rect(0,0,w,max(0.,y),color);_rect(0,y+hh,w,max(0.,h-y-hh),color)
        _rect(0,y,max(0.,x),hh,color);_rect(x+hw,y,max(0.,w-x-hw),hh,color)
    finally:gpu.state.blend_set('NONE')


def _focus_ui():
    """The real control to look at now, as drawn: ('tool', id), 'mode', 'selectmode', 'add', 'Object' or None."""
    target=_real_ui_target()
    turn=S.get('turn')
    if turn and turn.get('phase')=='result':return None       # done: now the model is looked at
    if isinstance(target,tuple) and turn and turn['first']!=START and _object_step(S['lesson']['steps'][turn['first']]):return target     # a whole part: Object Mode's own toolbar
    if isinstance(target,tuple) and bpy.context.mode!='EDIT_MESH':target='mode'
    return target


def _model_hole(region):
    """Screen box of the part of the model to look at, or None."""
    turn=S.get('turn');rv3d=bpy.context.region_data
    if not turn or rv3d is None:return None
    m=Matrix.Translation(TEACHER.offset);pts=[]
    if turn['first']==START:
        win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
        if obj is not None:pts=[obj.matrix_world@Vector(c) for c in obj.bound_box]
    else:
        _,target=_selection_guide(turn['first'],turn['last'])
        point=next((it.get('point') for it in turn.get('checklist') or () if not it['done']),None)
        step=S['lesson']['steps'][turn['first']]
        items=turn.get('checklist') or ()
        cur=next((it.get('key') for it in items if not it['done']),None)
        place=(turn.get('fix') or {}).get('place') or _pick_place(step,cur) if turn.get('action') else None
        if place:                                 # the part to click (2026-12-21): only it stays bright
            pts=[m@Vector(c) for c in _place_corners(place)]
        elif turn.get('action') and point:          # a curve's control point to click
            pts=[m@Vector(point)]
        elif turn.get('action') and target and ('select' in turn.get('needs',()) or (turn.get('fix') or {}).get('key')=='select'):
            pts=[m@Vector(v) for lines in target['items'] for line in lines for v in line]
        elif not turn.get('action'):
            g=_ghost(S['lesson'],turn['first'],turn['last'])
            pts=[m@v for v in (g['changed'] or g['same'])]
        elif 'select' not in turn.get('needs',()):
            # Sizing, moving, turning, adding…: the part being changed stays lit,
            # from where it is to where it goes (user decision 2026-12-24).
            pts=[m@Vector(c) for c in _change_box(turn['first'],turn['last'])]+_mine_now(turn)      # and where the learner's own part is
    xy=[q for q in (location_3d_to_region_2d(region,rv3d,p) for p in pts) if q is not None]
    if not xy:return None
    k=_k();pad=60*k
    x0=max(0.,min(q.x for q in xy)-pad);y0=max(0.,min(q.y for q in xy)-pad)
    free=_free_right(bpy.context)       # the light stays off the EXCAMPLE panel
    x1=min(free if x0<free else region.width,max(q.x for q in xy)+pad);y1=min(region.height,max(q.y for q in xy)+pad)
    return (x0,y0,x1-x0,y1-y0) if x1>x0 and y1>y0 else None


def _mine_now(turn):
    """Corners of the learner's own part of this step, where it is now (read-only)."""
    obj=bpy.context.view_layer.objects.active
    return [o.matrix_world@Vector(c) for o in _held_together(obj) for c in o.bound_box] if obj is not None and obj.name in turn.get('mine',()) else []


def _change_box(first,last):
    """Corners of the box around what these steps change, with its start."""
    g=_ghost(S['lesson'],first,last)
    if 'box' not in g:
        ps=list(g['changed'] or g['same']);frame=S['lesson']['steps'][first]['frames'][0]
        if ps and frame.get('selected_faces'):ps.append(Vector(engine.selected_centroid(frame)))
        g['box']=[Vector(c) for c in itertools.product(*((min(p[i] for p in ps),max(p[i] for p in ps)) for i in range(3)))] if ps else []
    return g['box']


def _hand_lit():
    """The hand and its label are drawn above the darkening: always while the teacher works; for the learner when it is on the model."""
    if _performing():return True
    if not _pointing():return False
    target=_focus_ui()
    return target in (None,'properties') or target in ('add','Object',op_actions.REDO_ANCHOR) or isinstance(target,tuple)     # or on the tool to click first


def _rest_panel():
    """The bright panel steps back: it is not what to look at now."""
    if not S.get('hud_open') or getattr(S.get('hud'),'collapsed',True):return
    x,y,w,h=S['hud'].panel(_hud_width(bpy.context),bpy.context.region.height)[:4];gpu.state.blend_set('ALPHA')
    try:_rect(x,y,w,h,PANEL_REST)
    finally:gpu.state.blend_set('NONE')


def _draw_spotlight():
    """In the viewport: the teacher's light."""
    # The opening has its own workspace spotlight and draws the EXCAMPLE HUD after it.
    if S.get('overview_active') or bpy.context.region.type!='WINDOW':return
    if _performing():
        region=bpy.context.region;box=_model_hole(region);S['work_box']=box and (box[0]+region.x,box[1]+region.y,box[2],box[3])
    _draw_light()


def _ui_place(ctx,region,target,area=None,edit=None):
    """((x, y, w, h), exact) for the real control `target` inside `region`.
    exact=False: the computed spot cannot be trusted here (other language,
    folded menus, add-on items, scrolled or narrow header, wide or scrolled
    toolbar), so the box is the whole header/toolbar (user request 2026-12-08).
    (None, False) when `region` does not hold the control."""
    k=_dpi();ui=bpy.context.preferences.system.ui_scale
    whole=(2*k,2*k,region.width-4*k,region.height-4*k)
    if isinstance(target,tuple):
        if region.type!='TOOLS':return None,False
        found=blender_look.toolbar_slot(_toolbar_entries(ctx),target[1],ui,region.width)
        top=bottom=0.
        if found:
            off,hh=found
            try:top=region.view2d.view_to_region(0,-off,clip=False)[1];bottom=region.view2d.view_to_region(0,-off-hh,clip=False)[1]
            except Exception:top=region.height-off;bottom=top-hh
        if blender_look.toolbar_doubt(found,top,bottom,region.height):return whole,False
        return (2*k,bottom+1*k,region.width-4*k,top-bottom-2*k),True
    if target==op_actions.REDO_ANCHOR:           # Blender's Adjust Last Operation panel (its own region)
        if region.type!='HUD' or region.width<=1 or region.height<=1:return None,False
        ask=_panel_ask(ctx);return (ask['box'] if ask else whole),True
    if target in blender_look.TOOL_BAR:
        if region.type!='TOOL_HEADER' or region.width<=1:return None,False
        x,w=(v*ui for v in blender_look.TOOL_BAR[target])
        if x+w>region.width or abs(region.view2d.region_to_view(0,0)[0])>2 or _header_translated():return whole,False
        return (x,3*k,w,region.height-6*k),True
    if region.type!='HEADER' or target not in ('mode','selectmode','add','Object','Face','Mesh','Vertex'):return None,False
    boxes,doubt=_header_doubt(ctx,area or ctx.area,region,edit)
    if doubt or target not in boxes:return whole,False
    x,w=boxes[target]
    return (x,3*k,w,region.height-6*k),True      # already in pixels at this UI scale


def _ui_box(ctx,region,target):
    """(x, y, w, h) of the real control `target` inside `region`, or None."""
    return _ui_place(ctx,region,target)[0]


def _turn_points_at_ui():
    """Keep one yellow pointer on a control at a time during learner turns."""
    turn=S.get('turn')
    return bool(turn) and turn.get('first')!=START and not turn.get('ok_at') and not S.get('overview_active')


def _focus_point_in_view(ctx):
    """Centre of the real control to look at, in this viewport region's pixels."""
    target=_focus_ui();view=ctx.region
    if target is None or ctx.area is None or target not in ('mode','selectmode') and _hand_lit():return None       # one pointer: the hand is on the tool already
    for region in ctx.area.regions:
        if region.type not in ('TOOLS','HEADER','TOOL_HEADER','HUD'):continue
        try:box,exact=_ui_place(ctx,region,target)
        except Exception:box,exact=None,False
        if box and not exact:return None       # whole strip framed: no arrow to a guessed spot
        if box:
            x,y,w,h=box
            return (region.x-view.x+x+w/2+(w/2 if region.type=='TOOLS' else 0),
                    region.y-view.y+y+(h/2 if region.type=='TOOLS' else 0))
    return None


def _draw_real_ui():
    """Light up the real control in Blender's own header or toolbar (not a drawn
    copy): the tool's toolbar button in Edit Mode, else the mode menu (mesh tools
    appear only in Edit Mode), or the Add menu in the start turn. Read-only."""
    ctx=bpy.context
    if not _hud_target(ctx) or S.get('studio_mode') or not S.get('studio_player'):return
    region=ctx.region
    if S.get('overview_active'):
        focus=S.get('orientation_focus')
        expected=_opening_ui_region()
        if expected is None:return
        if region.type==expected:
            if focus in ('blender_toolbar','blender_header','blender_mode','blender_select_modes') and region.width>1 and region.height>1:
                k=_dpi();_draw_focus_frame((2*k,2*k,region.width-4*k,region.height-4*k),FOCUS_YELLOW)
                S['real_ui_redraw']=True
        elif region.width>1 and region.height>1:
            _dim_except(region.width,region.height,None,OPENING_DIM)
            S['real_ui_redraw']=True
        return
    target=_focus_ui()
    if target in ('toolbar','header'):
        expected='TOOLS' if target=='toolbar' else 'HEADER'
        if region.type==expected and region.width>1 and region.height>1:
            k=_dpi();_draw_focus_frame((2*k,2*k,region.width-4*k,region.height-4*k),FOCUS_YELLOW)
            S['real_ui_redraw']=True
        return
    _draw_light()
    if target is None:return
    k=_dpi();box=_ui_box(ctx,region,target)
    if box and not _hands_off():_ring(*box,k,FOCUS_YELLOW)
    if box and not _hands_off() and region.type=='HUD' and _panel_ask(ctx):_cursor(box[0]+box[2]*.72,box[1]+box[3]*.4,2.2*_k(),(1,1,1,1),TEACHER_HAND)
    S['real_ui_redraw']=True


_SEL_CACHE=[0.,None]


def _part_shift(index):
    """A part put near its place by eye is right, so what is marked on it afterwards (the face to click, the outline to pull
    it to) follows the learner's own part. Measured once a step, while the part is as it was: a pull changes its middle too,
    and the outline would run ahead of the face. Only for steps that edit a part of a lesson made of parts. Reads only."""
    none=Vector((0,0,0));step=S['lesson']['steps'][index]
    if TEACHER.world and step.get('operator')=='object.primitive_draw':return _face_shift(index,step)
    win,_,_=_learner_window();obj=win.view_layer.objects.active if win else None
    if not TEACHER.world or str(step.get('operator')).startswith(('object.','curve.')) or obj is None or obj.type!='MESH' or not step.get('frames'):return none
    m=obj.matrix_world;key=(index,obj.name,tuple(round(x,5) for row in m for x in row))
    now=time.monotonic();seen=S.get('part_shift')
    if seen and seen[0]==key and (seen[3] or now-seen[1]<.3):return seen[2]
    if obj.mode=='EDIT':
        import bmesh
        points=[m@v.co for v in bmesh.from_edit_mesh(obj.data).verts]
    else:
        points=_world_points(obj)
        if points is None:points=[]
    by=None
    if len(points):
        lo,hi=([f(float(q[i]) for q in points) for i in range(3)] for f in (min,max))
        by=following.shift((lo,hi),op_actions.box_of(step['frames'][0]['vertices']),op_actions.TOL_PLACE*_model_span())
    found=by is not None
    if by is None and seen and seen[0][1]==obj.name:by=seen[2]       # already pulled: as before the pull
    S['part_shift']=(key,now,Vector(by) if by is not None else none,found)
    return S['part_shift'][2]


def _face_shift(index,step):
    """A shape is drawn on the face the learner made, by eye a little higher or lower than the lesson's: how far that face
    is from the lesson's. Measured until the shape is there, then kept, because the shape covers the face. Reads only."""
    win,_,_=_learner_window();count=sum(not snapping.is_point(o) for o in win.scene.objects) if win else 0
    seen=S.get('face_shift');now=time.monotonic()
    if seen and seen[0]==index and (count>seen[1] or now-seen[2]<.3):return seen[3]
    by=Vector((0,0,0));a=step['args']
    if win and a.get('place')!='beside':
        up=Euler(a['rotation'],'XYZ').to_matrix()@Vector((0,0,1));face=Vector(a['location'])-up*new_shape.sizes(a['params'])[2]/2
        near=op_actions.TOL_PLACE*_model_span();hit=win.scene.ray_cast(win.view_layer.depsgraph,face+up*near,-up,distance=2*near)
        if hit[0] and hit[2].dot(up)>.95:by=up*(hit[1]-face).dot(up)
    S['face_shift']=(index,count,now,by);return by


def _home():
    """Where the rest of the model is traced: it does not follow the part that is edited."""
    return (0.,0.,0.) if TEACHER.world or TEACHER.scene is None else tuple(TEACHER.offset)


def _learner_selection_world():
    """Read-only: world centre of the learner's selected vertices (Edit Mode), cached briefly."""
    now=time.monotonic()
    if now-_SEL_CACHE[0]<.25:return _SEL_CACHE[1]
    _SEL_CACHE[0]=now;_SEL_CACHE[1]=None
    try:
        import bmesh
        _,obj=_learner_edit_mesh()
        if obj is None:return None
        ps=[v.co for v in bmesh.from_edit_mesh(obj.data).verts if v.select]
        if ps:_SEL_CACHE[1]=obj.matrix_world@(sum(ps,Vector())/len(ps))
    except Exception:pass
    return _SEL_CACHE[1]


def _drag_hint():
    """(axis index or None, 3D direction, outward) of the drag the learner is
    asked for now, or None."""
    turn=S.get('turn')
    if not turn or turn['first']==START or turn.get('phase')!='you' or turn.get('ok_at'):return None
    step=S['lesson']['steps'][turn['first']]
    if turn.get('action'):
        need=next((it['key'] for it in turn.get('checklist') or () if not it['done']),None) or turn['needs'][-1]
        sub=_sub(step,need);spec=(sub or {}).get('check') or {}
        if spec.get('type') not in ('axis_factor','sel_axis_dim','axis_move','sel_axis_centre'):return None
        if spec['type']=='axis_factor' and _face_scale_drag(bpy.context,step,sub):return None      # the hand itself shows it
        i=int(spec['axis']);e=Vector((0,0,0));e[i]=1.
        if spec['type'] in ('axis_factor','sel_axis_dim'):
            f=float(spec['value']) if spec['type']=='axis_factor' else float(spec['value'])/2
            return i,e,f>=1.
        v=float(spec['value'])
        return i,(e if v>=0 else -e),True
    if step.get('operator') not in ('mesh.extrude_region_move','transform.translate'):return None
    a=engine.selected_centroid(step['frames'][0]);b=engine.selected_centroid(step['frames'][-1])
    d=Vector(b)-Vector(a)
    return (None,d.normalized(),True) if d.length>1e-6 else None


def _draw_drag_hint():
    """While the learner is to drag: a small arrow that keeps sliding in the
    drag direction from their own selection (script review 2026-12-10: a
    looping hint of which way to drag, not a repeated demonstration). Draw-only."""
    try:hint=_drag_hint()
    except Exception:hint=None
    if not hint or _hands_off() or bpy.context.region.type!='WINDOW':return
    i,d3,out=hint;c3=_learner_selection_world()
    if c3 is None:return
    ctx=bpy.context;region=ctx.region;rv3d=ctx.space_data.region_3d
    c=location_3d_to_region_2d(region,rv3d,c3);a=location_3d_to_region_2d(region,rv3d,c3+d3*max(.2,rv3d.view_distance*.08))
    if c is None or a is None:return
    k=_k();d=a-c
    if d.length<2:return
    d.normalize();L=75*k
    ph=(time.monotonic()*.9)%1.
    base=c+d*L if out else c+d*(L+70*k)
    step=d if out else -d
    p0=base+step*(8*k+70*k*ph);p1=p0+step*64*k
    col=AXIS_RGBA.get(i,ACCENT);alpha=.95*(1-ph*.5)
    gpu.state.blend_set('ALPHA')
    try:
        _arrow(p0.x-1.5*k,p0.y-1.5*k,p1.x-1.5*k,p1.y-1.5*k,k*1.35,(0,0,0,alpha*.35))   # soft shadow, readable on any colour
        _arrow(p0.x,p0.y,p1.x,p1.y,k*1.2,(col[0],col[1],col[2],alpha))
    finally:gpu.state.blend_set('NONE')
    S['real_ui_redraw']=True


def _draw_turn_callouts():
    """Checklist of the learner's UI actions under the header (✓ when done)
    with one callout arrow from the current action to its control: the mode
    menu, the select-mode buttons, the toolbar icon or the model. Draw-only;
    replaces the automatic follow-along (user decision 2026-12-06)."""
    turn=S.get('turn')
    if not turn or turn['first']==START or not S['lesson'] or S.get('overview_active') or S.get('callouts_hidden'):return
    if turn.get('action'):return      # the card already says the one action; the spotlight shows where (2026-12-08)
    if not _helped(turn,'checklist'):return       # larger turns: the checklist waits until needed
    items=turn.get('checklist') or []
    if not items:return
    ctx=bpy.context;region=ctx.region;k=_k();left,bottom,right,top=_usable_window(ctx)
    cur=turn_check.current_item(items)
    fs=round(15*k);rh=30*k;pad=12*k
    w=max(_measure('✓  '+it['text'],fs) for it in items)+2*pad+30*k
    h=len(items)*rh+2*pad-6*k
    x=left+6*k;y=top-h-56*k
    gpu.state.blend_set('ALPHA')
    try:
        _card(x,y,w,h,k,radius=10)
        for i,it in enumerate(items):
            ry=y+h-pad-(i+1)*rh+6*k
            if i==cur:_rrect(x+4*k,ry-6*k,w-8*k,rh,8*k,(1.,.95,.70,1))
            mark='✓' if it['done'] else ('›' if i==cur else '·')
            color=(.16,.55,.28,1) if it['done'] else (INK if i==cur else (.55,.58,.62,1))
            _font(x+pad,ry+2*k,mark,fs,color)
            _font(x+pad+22*k,ry+2*k,it['text'],fs,color)
        cs=24*k;cx=x+w-cs-6*k;cy=y+h-pad-rh+6*k-3*k      # × closes the checklist, on the first row
        _font(cx+6*k,cy+6*k,'×',round(18*k),(.40,.43,.47,1))
        S.setdefault('turn_buttons',{})['CALLOUTS_HIDE']=(cx,cy,cs,cs)
        if cur is None:return
        it=items[cur];ry=y+h-pad-(cur+1)*rh+6*k+rh/2-4*k
        start=Vector((x+w,ry));end=None
        cue=it.get('visual_cue') or {}
        anchor=cue.get('anchor') or it['anchor']
        if anchor in ('mode','selectmode','Face','Mesh'):
            hx=_header_control_x(ctx,anchor)
            if hx is not None:
                end=Vector((hx,region.height-4*k));start=Vector((min(x+w-20*k,end.x+40*k),y+h))
                if anchor in ('selectmode','Face','Mesh'):start=Vector((x+w*.7,y+h))
        elif anchor.startswith('tool:'):
            tool=teacher.TOOL_IDS.get(anchor[5:])
            tools=next((r for r in ctx.area.regions if r.type=='TOOLS' and r.width>1),None)
            if tool and tools and ctx.mode=='EDIT_MESH':
                found=blender_look.toolbar_slot(_toolbar_entries(ctx),tool,ctx.preferences.system.ui_scale,tools.width)
                if found and not _ui_place(ctx,tools,('tool',tool))[1]:found=None
                if found:
                    off,hh=found
                    try:ty=tools.view2d.view_to_region(0,-off-hh/2,clip=False)[1]+tools.y-region.y
                    except Exception:ty=tools.y-region.y+tools.height-off-hh/2
                    end=Vector((tools.x-region.x+tools.width+2*k,ty));start=Vector((x+4*k,ry))
        elif anchor=='point' and it.get('point'):        # a curve's control point to click
            q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point(it['point'])))
            if q is not None:end=Vector((q.x,q.y))
        elif anchor=='model' and hasattr(TEACHER,'lesson_bounds'):
            lo,hi=TEACHER.lesson_bounds
            q=location_3d_to_region_2d(region,ctx.space_data.region_3d,Vector(_reference_point([(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,hi[2]])))
            if q is not None:end=Vector((q.x,q.y))
        if end is not None:
            col=(.95,.70,.05,1)
            gpu.state.line_width_set(3*_dpi())
            _segments([(start.x,start.y),(end.x,end.y)],col)
            d=(end-start);d=d.normalized() if d.length>1e-6 else Vector((0,1))
            n=Vector((-d.y,d.x));a=12*k
            _segments([(end.x,end.y),(end.x-d.x*a+n.x*a*.6,end.y-d.y*a+n.y*a*.6)],col)
            _segments([(end.x,end.y),(end.x-d.x*a-n.x*a*.6,end.y-d.y*a-n.y*a*.6)],col)
            gpu.state.line_width_set(1)
    finally:gpu.state.blend_set('NONE')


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


def _starting():
    """The start turn is on: the learner sets up; the teacher only shows its base."""
    turn=S.get('turn')
    return bool(turn) and turn['first']==START


def _hud_action(context,area,region,action,value):
    """UI dispatch runs only inside Blender's main-thread modal operator."""
    try:
        if action=='GUIDE_NEXT' and TOUR.waiting:
            _acknowledge_guide()
        elif action=='GUIDE_NEXT' and S.get('tip_hold'):
            _finish_tip()
        elif action=='GUIDE_NEXT' and S.get('beat_wait_key'):
            # Next pressed before the stop begins: count this cue as seen.
            key=S['beat_wait_key'];S['beat_wait_key']=None
            TOUR.seen.add(key)
            if S.get('guide_save'):
                try:S['guide_save'](key)
                except Exception as exc:S['status']='Guidance progress could not be saved: '+str(exc)
        elif action=='TIP':
            _toggle_tip()
        elif action=='CONCEPT':
            _toggle_concept()
        elif action=='LIBRARY' and S.get('studio_player'):
            S['overview_active']=False;S['overview_hold']=None
            TOUR.clear()
            TEACHER.leave()
            S['playing']=False;S['autoplay']=False;S['visible']=False
            S['studio_mode']=True;S['hud'].scroll=0;S['hud'].last_active=None
            S['intro_done']=None;S['chapter_intro']=None
        elif S.get('studio_mode') and action!='CLOSE':
            if S.get('studio_action'):S['studio_action'](context,area,region,action,value)
        elif action=='CLOSE':
            S['overview_active']=False;S['overview_hold']=None
            TOUR.clear()
            TEACHER.leave()
            S['studio_mode']=False
            S['hud_open']=False
            _transport('HIDE')
            if S.get('studio_player'):
                area.spaces.active.show_region_ui=True
                S['studio_player']=False
        elif action in ('TURN_REPLAY','TURN_SHOW','TURN_SKIP','TURN_WHY','TURN_MORE','TURN_COMPARE'):
            _turn_action(action)
        elif action=='CALLOUTS_HIDE':
            S['callouts_hidden']=True       # the learner closed the checklist (×) for this session
        elif action=='RESET_VIEW':
            _reset_view(area)
        elif action=='SPEED_SET':
            speeds=viewport_hud.SPEEDS
            _transport('SPEED',speeds[round(float(value)*(len(speeds)-1))])
        elif action=='OVERVIEW':
            S['intro_done']=None;S['chapter_intro']=None
            TOUR.clear();TEACHER.stop_voice();TEACHER.step=None;TEACHER.focus_key=None
            S['overview_active']=True;S['overview_hold']=None;S['teaching_beat']=None;S['callout_button']=None
            S['orientation_index']=0;S['orientation_started']=None;S['orientation_hold']=None
            S['orientation_focus']=None;S['orientation_triangles']=[];S['orientation_edges']=[]
            S['elapsed']=0.;S['hud'].reason_scroll=0;_play()
        elif action=='STEP':
            S['hud'].reason_scroll=0
            chapters=engine.design_decisions(S['lesson'] or {})
            if 0<=value<len(chapters):
                S['overview_active']=False;S['overview_hold']=None
                _jump_to_step(chapters[value]['start']);_play()
        elif action=='GOTO':
            S['overview_active']=False;S['overview_hold']=None
            _jump_to_step(value);_play()
        elif action=='SETTLE' and S['lesson']:      # the timeline was let go: that step from its start, on if it was playing
            _jump_to_step(engine.position(S['lesson'],S['elapsed'])['index'])
            if value:_play()
        elif action in ('NEXT','PREVIOUS') and S['lesson']:
            p=engine.position(S['lesson'],S['elapsed'])
            chapters=engine.design_decisions(S['lesson'])
            index=-1 if S.get('overview_active') else engine.decision_index(S['lesson'],p['index'])
            if action=='PREVIOUS' and index<=0:
                _hud_action(context,area,region,'OVERVIEW',None);return
            target=max(0,min(len(chapters)-1,index+(1 if action=='NEXT' else -1)))
            _jump_to_step(chapters[target]['start'])
            _play()
        elif action in ('PLAY','PAUSE','SEEK'):
            _transport(action,value)
    except Exception as exc:
        S['error']='HUD: '+str(exc)
    finally:
        _redraw()


def _shader():
    return blender_draw.shader()



def _reference_point(p):
    """Teacher geometry is traced on the learner's model (Teacher.offset = its origin)."""
    if TEACHER.scene is not None:return tuple(Vector(p)+TEACHER.offset)
    return tuple(p)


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
    shader.uniform_float('color',tuple(color))
    batch.draw(shader)


def _draw_3d():
    if not _view_is_target():return
    if _ending():
        if not S['ending']['whole']:         # steps were skipped: the lesson's own parts stand in for the missing ones
            gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL')
            try:_draw_references(engine.position(S['lesson'],S['elapsed']),_blender_theme())
            finally:gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')
        return
    if S.get('studio_player'):
        frame=getattr(TEACHER,'frame',None)
        if frame is None:return
        p=engine.position(S['lesson'],S['elapsed'])
        # All vertices are native Blender operation results; no model data
        # or Undo entries are inserted in the learner scene. Only the look
        # imitates Blender's own Object/Edit Mode display.
        mode,sel_mode=_shown_modes(p)
        if _starting():mode='OBJECT'        # just the base object, as the learner adds it
        edit=mode=='EDIT'
        phase,t=_gesture_phase(p)
        selecting=edit and p['stage']!='TOOL' and (p['stage']!='SELECT' or (phase=='SELECT' and t>.55))
        mesh=_teacher_mesh(frame,camera.turned_shape(S['lesson']['steps'],p['index']))
        theme=_blender_theme()
        if TEACHER.scene is not None:TEACHER.offset=teacher.learner_origin(TEACHER.scene,TEACHER.offset,TEACHER.world)+_part_shift(p['index'])   # follows the learner's model
        if comparing.held(S):_draw_compare(p,theme);_draw_behind();return
        gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL');gpu.state.depth_mask_set(True)
        try:
            # Tracing paper on top of the learner's model: the teacher's front
            # surface wins the depth test everywhere (ALWAYS), then one
            # see-through colour pass shows only that surface.
            gpu.state.color_mask_set(False,False,False,False)
            gpu.state.depth_test_set('ALWAYS')
            _draw_shaded(mesh,theme['solid'],theme['light'])
            gpu.state.depth_test_set('LESS_EQUAL')
            _draw_shaded(mesh,theme['solid'],theme['light'])     # keep the nearest teacher surface only
            gpu.state.color_mask_set(True,True,True,True)
            gpu.state.depth_mask_set(False)
            project=bool(S['lesson'].get('project'))
            _draw_shaded(mesh,TEACHER_GIVEN if engine.is_given(S['lesson']['steps'][p['index']]) else TEACHER_NOW if project else TEACHER_SOLID,theme['light'],_trace_alpha())  # keep the teacher's model visible
            if project:
                _draw_references(p,theme)
                _draw_goal(p)
                _draw_curve(frame,edit)
            else:
                for given in _given_meshes(p):_draw_shaded(given,TEACHER_GIVEN,theme['light'],_trace_alpha())
            if S.get('overview_active') and S.get('orientation_triangles'):
                _batch('TRIS',S['orientation_triangles'],GEOMETRY_FOCUS_FILL)
                _batch('LINES',S.get('orientation_edges') or (),GEOMETRY_FOCUS_EDGE)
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
            gpu.state.color_mask_set(True,True,True,True)
            gpu.state.depth_mask_set(True);gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')
        try:_draw_ghost(p);_draw_behind()
        except (AttributeError,ReferenceError,RuntimeError,IndexError,KeyError) as exc:S['status']='Target overlay: '+str(exc)
        return
# Teaching aids (user request 2026-12-20): while the teacher demonstrates a part
# of a project lesson, drawings that help a novice read what happens: the part's
# finished shape as thin dashed lines, the other parts faded, and for the step's
# change an arrow (move, extrude), arrows (scale) or an arc (rotate) with its
# number, or a short label (inset, bevel, modifiers ...). View-only: nothing is
# added to the learner's scene. Kept quiet and in the player's own style
# (user feedback 2026-12-20: no warning box, nothing that looks foreign); the
# outline is said once per lesson so it is not mistaken for the model.
AID_SPEECH={'goal':'The dashed outline shows the finished part.'}
AID_ORDER=('goal',)
COMPARE_FILL=.16
GOAL_EDGE=(1.,.36,1.,.75)          # the part being taught, finished: its own magenta (TEACHER_NOW), dashed


def _aids(p):
    """{kind: detail} of the teaching aids shown now: only while the teacher
    demonstrates (not during the learner's turn or the overview) a project lesson."""
    lesson=S.get('lesson')
    if not p or not lesson or not lesson.get('project') or S.get('turn') or S.get('overview_active'):return {}
    if S.get('aids_at')!=(id(lesson),p['index']):S.update(aids_at=(id(lesson),p['index']),aids_now=aids_for(lesson,p['index']))
    return S['aids_now']


def _length(v,lesson):
    mm=(lesson.get('source_scale') or {}).get('mm_per_unit')
    return f'{abs(v)*float(mm):.0f} mm' if mm else f'{abs(v):.2f} m'


def _signed(v,lesson):
    return ('−' if v<0 else '+')+_length(v,lesson)


def _change(lesson,step):
    """What the step changes, as {'kind': move|scale|rotate|label, 'text', ...}, or None."""
    op=step.get('operator','');a=step.get('args') or {}
    vec=lambda v:isinstance(v,list) and len(v)==3 and all(isinstance(x,(int,float)) for x in v)
    kind=a.get('transform') if op=='object.transform' else {'transform.translate':'translate','transform.resize':'resize',
        'transform.rotate':'rotate','mesh.duplicate_move':'translate','object.duplicate':'translate',
        'curve.point_move':'translate'}.get(op)
    if kind=='translate' and vec(a.get('value')):
        v=a['value'];i=max(range(3),key=lambda j:abs(v[j]))
        if abs(v[i])<1e-6:return None
        copy='Copy, ' if 'duplicate' in op else ''
        return {'kind':'move','axis':i,'text':f"{copy}{'XYZ'[i]} {_signed(v[i],lesson)}"}
    if kind=='resize' and vec(a.get('value')):
        v=a['value'];axes=[j for j in range(3) if abs(v[j]-1)>1e-6]
        if not axes:return None
        same=len(axes)==3 and max(v)-min(v)<1e-6;i=max(axes,key=lambda j:abs(v[j]-1))
        return {'kind':'scale','axis':None if same else i,'factor':v[i],'text':f"{'' if same else 'XYZ'[i]+' '}×{v[i]:g}"}
    if kind=='rotate':
        angle=a.get('angle',a.get('value'));axis=str(a.get('orient_axis','Z'))
        if isinstance(angle,(int,float)) and abs(angle)>1e-6 and axis in 'XYZ':
            deg=math.degrees(angle)
            return {'kind':'rotate','axis':'XYZ'.index(axis),'angle':angle,'text':f"{'−' if deg<0 else ''}{abs(deg):.0f}° around {axis}"}
        return None
    if op=='mesh.extrude_region_move' and isinstance(a.get('distance'),(int,float)) and vec(a.get('direction')):
        d=a['direction'];i=max(range(3),key=lambda j:abs(d[j]))
        return {'kind':'move','axis':i,'text':f"Extrude {_length(a['distance'],lesson)}"}
    label=None
    if op=='mesh.inset' and 'thickness' in a:label=f"Inset {_length(a['thickness'],lesson)}"
    elif op=='transform.shrink_fatten' and 'value' in a:label=f"Push out {_length(a['value'],lesson)}"
    elif op=='mesh.bevel' and 'offset' in a:label=f"Bevel {_length(a['offset'],lesson)}, {a.get('segments',1)} segments"
    elif op=='mesh.loopcut_slide':label=f"{a.get('number_cuts',1)} cuts"
    elif op=='mesh.spin' and isinstance(a.get('angle'),(int,float)):label=f"Spin {math.degrees(a['angle']):.0f}°"
    elif op=='object.curve_settings' and isinstance(a.get('bevel_depth'),(int,float)):label=f"{_length(2*a['bevel_depth'],lesson)} thick"
    elif op in ('object.modifier_set','object.modifier_add'):
        st=a.get('settings') or {}
        names={q.get('id'):q.get('part') for x in lesson['steps'] for q in x.get('placements') or ()} if any(isinstance(v,dict) for v in st.values()) else {}
        other=lambda o:outline.plain(names.get((o or {}).get('part'),'other part')).lower() if isinstance(o,dict) else str(o)
        if 'count' in st:
            off=st.get('constant_offset_displace') if st.get('use_constant_offset') else None
            i=max(range(3),key=lambda j:abs(off[j])) if vec(off) else None
            label=f"{st['count']} copies"+(f", {_length(off[i],lesson)} apart in {'XYZ'[i]}" if i is not None and abs(off[i])>1e-9 else '')
        elif 'mirror_object' in st:label=f"Mirrored across the {other(st['mirror_object'])}"
        elif 'object' in st:label=f"Cut by the {other(st['object'])}"
        elif 'width' in st:label=f"Rounded edges {_length(st['width'],lesson)}"
        elif 'thickness' in st:label=f"Wall {_length(st['thickness'],lesson)} thick"
        elif 'levels' in st:label=f"Smoothed, level {st['levels']}"
    return {'kind':'label','text':label} if label else None


def aids_for(lesson,i):
    steps=lesson['steps']
    if not isinstance(i,int) or not 0<=i<len(steps):return {}
    step=steps[i];name=step.get('object');out={}
    if name is None:return out
    k=i
    while k+1<len(steps) and steps[k+1].get('object')==name:k+=1
    if k>i and steps[k].get('frames'):out['goal']=k
    if any(steps[j].get('object') not in (None,name) for j in range(i)):out['fade']=True
    change=_change(lesson,step)
    if change:out['change']=change
    return out


def _announce_aids(p):
    """Say the outline once per lesson, the first time it shows."""
    lesson=S.get('lesson')
    if S.get('aids_said',(None,))[0]!=id(lesson):S['aids_said']=(id(lesson),set())
    said=S['aids_said'][1]
    for kind in AID_ORDER:
        if kind not in _aids(p) or kind in said:continue
        if TEACHER.voice_pending():return True
        said.add(kind)
        TEACHER.narrate({'index':('aid',kind),'stage':'AID'},float(bpy.context.window_manager.excadmple_speed),
                        lesson,text_override=AID_SPEECH[kind])
        return bool(TEACHER.voice_pending())
    return False


def _draw_goal(p):
    """The part being demonstrated as it will be when finished: thin dashed lines
    in the part's own colour, like the other parts' outlines."""
    goal=_aids(p).get('goal')
    if goal is None:return
    import numpy as np
    ref=_reference_mesh(S['lesson'],goal)
    if not ref['edges']:return
    shader=_shader()
    offset=tuple(TEACHER.offset) if TEACHER.scene is not None else (0.,0.,0.)
    if ref.get('goal_offset')!=offset:
        pts=engine.dashed(ref['edges'],REFERENCE_DASH*_model_span())+np.array(offset,dtype=np.float32)
        ref['goal_lines']=batch_for_shader(shader,'LINES',{'pos':pts});ref['goal_offset']=offset
    gpu.state.depth_test_set('NONE')
    try:shader.bind();shader.uniform_float('color',GOAL_EDGE);ref['goal_lines'].draw(shader)
    finally:gpu.state.depth_test_set('LESS_EQUAL')


def _draw_compare(p,theme):
    """Hold to compare (user decision 2027-01-02): the finished part over the learner's own, always where the lesson has it,
    never moved to theirs; the step's own target is away meanwhile. Draw-only."""
    import numpy as np
    at=comparing.finished(S['lesson']['steps'],S['turn']['first']);ref=_reference_mesh(S['lesson'],at);shader=_shader()
    gpu.state.blend_set('ALPHA');gpu.state.depth_test_set('LESS_EQUAL');gpu.state.depth_mask_set(False)
    try:
        _draw_references(p,theme,S['lesson']['steps'][at].get('object'))
        _draw_shaded(ref,TEACHER_NOW,theme['light'],COMPARE_FILL,_home())
        if 'whole_lines' not in ref:ref['whole_lines']=batch_for_shader(shader,'LINES',{'pos':np.array(ref['edges'],dtype=np.float32).reshape(-1,3)})
        gpu.state.depth_test_set('NONE');gpu.state.line_width_set(2.5*_dpi())       # seen through the learner's own part too
        shader.bind();shader.uniform_float('color',(*TEACHER_NOW,1.));ref['whole_lines'].draw(shader)
    finally:
        gpu.state.line_width_set(1);gpu.state.depth_mask_set(True);gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')


def _draw_compare_tag():
    """What the outline is: the original, or what was rebuilt of it."""
    ctx=bpy.context;ref=_reference_mesh(S['lesson'],comparing.finished(S['lesson']['steps'],S['turn']['first']))
    import numpy as np
    points=np.array(ref['edges'],dtype=np.float32).reshape(-1,3);points=points[::max(1,len(points)//400)]
    spots=[q for v in points if (q:=location_3d_to_region_2d(ctx.region,ctx.space_data.region_3d,Vector(v)))]
    if not spots:return
    gpu.state.blend_set('ALPHA')
    try:_aid_tag((min(q.x for q in spots)+max(q.x for q in spots))/2,max(q.y for q in spots)+26*_k(),comparing.title(S['lesson']),_k(),centred=True)
    finally:gpu.state.blend_set('NONE')


def _aid_tag(x,y,text,k,centred=False):
    """A number by the arrow, in the same white card as the step banner, left of
    its anchor (the action caption sits to the right of the cursor), kept inside
    the viewport."""
    fs=round(15*k);pad=9*k;w=_measure(text,fs)+2*pad;h=fs+2*pad
    left,bottom,right,top=_usable_window(bpy.context)
    x0=x-w/2 if centred else x-w-28*k
    x0=min(max(x0,left+8*k),right-w-8*k);y=min(max(y,bottom+h),top-h-60*k)
    _card(x0,y-h/2,w,h,k,radius=8,shadow=False,line=1.5)
    _font(x0+pad,y-h/2+pad+1*k,text,fs,INK)


def _draw_aid_marks():
    """The step's change: move/extrude arrow, scale arrows or rotation arc with
    its number, or a short label on the part. Draw-only."""
    if not S.get('lesson') or bpy.context.region.type!='WINDOW':return
    p=engine.position(S['lesson'],S['elapsed'])
    change=_aids(p).get('change')
    step=S['lesson']['steps'][p['index']] if p else None
    frames=(step or {}).get('frames') or ()
    if not change or not frames:return
    ctx=bpy.context;region=ctx.region;rv3d=ctx.space_data.region_3d;k=_k()
    off=Vector(TEACHER.offset) if TEACHER.scene is not None else Vector()
    edit=str(step.get('mode','')).startswith('EDIT')     # 'EDIT_MESH' in compiled lessons
    def centre(frame):
        if edit:return off+Vector(engine.selected_centroid(frame))
        vs=frame.get('vertices') or ()
        return off+sum((Vector(v) for v in vs),Vector())/len(vs) if vs else None
    def half(frame,j):
        vs=frame.get('vertices') or ()
        return max(1e-3,(max(v[j] for v in vs)-min(v[j] for v in vs))/2) if vs else .5
    to2d=lambda q:location_3d_to_region_2d(region,rv3d,q) if q is not None else None
    col=AXIS_RGBA.get(change.get('axis'),ACCENT)
    gpu.state.blend_set('ALPHA')
    try:
        if change['kind']=='move':
            a2,b2=to2d(centre(frames[0])),to2d(centre(frames[-1]))
            if a2 is None or b2 is None:return
            if (b2-a2).length<12*k and step.get('operator')=='mesh.extrude_region_move':   # a single frame: show the direction
                d=Vector(step['args']['direction']).normalized()*step['args']['distance']
                b2=to2d(centre(frames[0])+d)
                if b2 is None:return
            if (b2-a2).length<12*k:return
            _arrow(a2.x,a2.y,b2.x,b2.y,k*1.4,col)
            m=(a2+b2)/2;_aid_tag(min(a2.x,b2.x),m.y,change['text'],k)
        elif change['kind']=='scale':
            c=centre(frames[-1]);c2=to2d(c)
            if c2 is None:return
            axes=[change['axis']] if change['axis'] is not None else [0,1,2]
            for j in axes:
                for sgn in (1,-1):
                    e=Vector((0,0,0));e[j]=sgn*half(frames[-1],j)
                    p0,p1=to2d(c+e*.75),to2d(c+e*1.25)
                    if p0 is None or p1 is None or (p1-p0).length<6*k:continue
                    q0,q1=(p0,p1) if change['factor']>=1 else (p1,p0)
                    _arrow(q0.x,q0.y,q1.x,q1.y,k*1.3,AXIS_RGBA.get(j,ACCENT))
            _aid_tag(c2.x,c2.y,change['text'],k)
        elif change['kind']=='rotate':
            c=centre(frames[-1]);j=change['axis']
            e=Vector((0,0,0));e[j]=1.
            # A screen-space arc around the selection, like Blender's rotate gizmo:
            # turning the way the part turns as seen from this view (a 3D arc
            # around the axis is often seen edge-on and reads as a line).
            s2=to2d(c)
            if s2 is None:return
            look=rv3d.view_rotation@Vector((0,0,-1))
            ccw=(change['angle']>0)==(e.dot(look)<0)
            sweep=max(abs(change["angle"]),math.radians(80))*(1 if ccw else -1)    # the label gives the exact angle
            R=92*k;t0=-math.pi/2-sweep/2           # centred below the selection, clear of the cursor
            pts=[s2+Vector((math.cos(t0+sweep*n/32),math.sin(t0+sweep*n/32)))*R for n in range(33)]
            if any(q is None for q in pts):return
            # The head takes the last ~30 px of the arc; the rest is a ribbon as thick as the arrow's shaft.
            n=len(pts)-2
            while n>0 and (pts[-1]-pts[n]).length<30*k:n-=1
            tris=[]
            for q0,q1 in zip(pts[:n],pts[1:n+1]):
                d=q1-q0
                if d.length<1e-6:continue
                m=Vector((-d.y,d.x)).normalized()*3.2*k*1.3
                tris+=[tuple(q0+m),tuple(q0-m),tuple(q1+m),tuple(q0-m),tuple(q1-m),tuple(q1+m)]
            if tris:
                shader=_shader();shader.bind();shader.uniform_float('color',col)
                batch_for_shader(shader,'TRIS',{'pos':tris}).draw(shader)
            _arrow(pts[n].x,pts[n].y,pts[-1].x,pts[-1].y,k*1.3,col)
            _aid_tag(s2.x-R,s2.y-R,change['text'],k)
        else:
            c2=to2d(centre(frames[-1]))
            if c2 is not None:_aid_tag(c2.x,c2.y,change['text'],k,centred=True)
    finally:gpu.state.blend_set('NONE')
    S['real_ui_redraw']=True


def _draw_curve(frame,edit):
    """A curve being drawn (user request 2026-12-19): the line thick and
    bright, its control points as dots, seen even inside the learner's solid
    parts (a curve is often started at the centre, inside the block)."""
    wires=frame.get('wire_edges') or ()
    points=[q for sp in frame.get('curve_points') or () for q in sp]
    if not wires and not points:return
    vs=frame['vertices']
    gpu.state.depth_test_set('NONE')
    try:
        gpu.state.line_width_set(4*_dpi())
        _batch('LINES',[vs[i] for a,b in wires if a<len(vs) and b<len(vs) for i in (a,b)],TEACHER_NOW+(1.,))
        gpu.state.line_width_set(1)
        if edit and points:
            gpu.state.point_size_set(10*_dpi())
            _batch('POINTS',points,(1.,1.,1.,1.))
            gpu.state.point_size_set(6*_dpi())
            _batch('POINTS',points,(.1,.1,.1,1.))
            gpu.state.point_size_set(1)
    finally:gpu.state.depth_test_set('LESS_EQUAL')


_MESH_CACHE={}
_GIVEN_CACHE={}


def _given_meshes(p):
    """Given parts (2026-12-17) placed before this step, or all of them in the
    overview: drawn like the teacher's model, never added to the learner's scene.
    The step that shows a given part draws it as its own frame."""
    import numpy as np
    lesson=S['lesson'];steps=lesson['steps']
    upto=len(steps) if S.get('overview_active') else p['index']
    out=[]
    for i in range(upto):
        if not engine.is_given(steps[i]):continue
        frame=steps[i]['frames'][-1]
        key=(id(lesson),i)
        if key not in _GIVEN_CACHE:
            vs=np.array(frame['vertices'],dtype=np.float32)
            tris=vs[np.array(frame.get('triangles') or [f[:3] for f in frame['faces']],dtype=np.int64).reshape(-1)]
            tri=tris.reshape(-1,3,3)
            normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
            if len(_GIVEN_CACHE)>256:_GIVEN_CACHE.clear()
            _GIVEN_CACHE[key]={'tris':tris,'normals':normals}
        out.append(_GIVEN_CACHE[key])
    return out
_REFERENCE_CACHE={}
TEACHER_NOW=(1.,.36,1.)          # the part being taught now: bright magenta (user-approved 2026-12-18)
REFERENCE_FILL=(.32,.36,.48)      # the teacher's finished parts: a faint see-through fill ...
REFERENCE_ALPHA=(.14,.05,.03)     # (near the part being taught, far from it, faded by the teaching aid)
REFERENCE_EDGE=((.80,.88,1.,.70),(.80,.88,1.,.22),(.80,.88,1.,.10))   # ... and their real edges as dashed lines (2026-12-18: quieter)
REFERENCE_DASH=.008                # dash length, share of the finished model's size
FUTURE_EDGE=(.80,.88,1.,.12)       # parts still to come, finished, as faint dashed lines: the whole model from the first step (user request 2026-12-23)


def _part_references(p):
    """The teacher's finished parts before this step (user decision 2026-12-18):
    each part's latest shape so far, drawn as lines and a faint fill, never added
    to the learner's scene. The part being taught now is not among them."""
    lesson=S['lesson'];steps=lesson['steps']
    overview=bool(S.get('overview_active')) or _ending()
    upto=len(steps) if overview else p['index']
    now=None if overview else steps[p['index']].get('object')
    last={}
    for i in range(upto):
        name=steps[i].get('object')
        if name is not None and name!=now and steps[i].get('frames'):last[name]=i
    return [_reference_mesh(lesson,i) for i in last.values()]


def future_parts(lesson,index):
    """{part: step of its finished shape} for the parts not started before step
    `index` (nor the one taught at `index`): with the parts so far, the whole model."""
    steps=lesson['steps'];now=steps[index].get('object')
    started={st.get('object') for st in steps[:index]}
    out={}
    for i,st in enumerate(steps):
        name=st.get('object')
        if name is not None and name!=now and name not in started and st.get('frames'):out[name]=i
    return out


def _future_references(p):
    """The parts still to come, finished (not in the overview, which shows them all). Cached per step."""
    if S.get('overview_active'):return []
    lesson=S['lesson'];key=(id(lesson),p['index'])
    if _FUTURE_CACHE.get('key')!=key:
        _FUTURE_CACHE.clear();_FUTURE_CACHE.update(key=key,refs=_chapter_first(lesson,p['index']))
    return _FUTURE_CACHE['refs']


_FUTURE_CACHE={}


def _chapter_first(lesson,index):
    """[(mesh, made in this chapter)] of the parts still to come."""
    d=engine.design_decisions(lesson)[engine.decision_index(lesson,index)]
    return [(_reference_mesh(lesson,i),d['start']<=i<=d['end']) for i in future_parts(lesson,index).values()]


def future_alpha(distance,span,mine):
    """How clear the parts still to come are: the whole model from afar; close to a small part its lines
    would hide the work, so they fade, those of other chapters completely (user decision 2026-12-25)."""
    far=max(0.,min(1.,(distance/max(span,1e-9)-.35)/.65))
    return FUTURE_EDGE[3]*(max(.5,far) if mine else far)


def _reference_mesh(lesson,i):
    """Triangles, normals and feature edges of step i's finished shape, cached."""
    import numpy as np
    steps=lesson['steps']
    key=(id(lesson),i)
    if key not in _REFERENCE_CACHE:
        frame=steps[i]['frames'][-1]
        frame=frame.get('shown') or frame       # as Blender shows it, with live modifiers
        vs=np.array(frame['vertices'],dtype=np.float32)
        tris=vs[np.array(frame.get('triangles') or [t for f in frame['faces'] for t in _fan(f)],dtype=np.int64).reshape(-1)]
        tri=tris.reshape(-1,3,3)
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
        if len(_REFERENCE_CACHE)>512:_REFERENCE_CACHE.clear()
        _REFERENCE_CACHE[key]={'part':steps[i].get('object'),'given':engine.is_given(steps[i]),'tris':tris,'normals':normals,'edges':engine.feature_edges(frame),
                               'center':vs.mean(axis=0) if len(vs) else np.zeros(3,dtype=np.float32)}
    return _REFERENCE_CACHE[key]


def _fan(face):
    return [[face[0],face[j],face[j+1]] for j in range(1,len(face)-1)]


def _near(center,p):
    """Parts close to the one being taught stay clear; the rest fade."""
    if S.get('overview_active'):return True
    frame=getattr(TEACHER,'frame',None)
    if not frame or not frame.get('vertices'):return True
    here=[sum(v[i] for v in frame['vertices'])/len(frame['vertices']) for i in range(3)]
    bounds=getattr(TEACHER,'lesson_bounds',None)
    span=max(bounds[1][i]-bounds[0][i] for i in range(3)) if bounds else 4.
    return sum((float(center[i])-here[i])**2 for i in range(3))**.5<.3*span


_SPAN={}


def _model_span():
    """Size of the teacher's finished model (bounding-box diagonal), cached."""
    lesson=S['lesson'];key=id(lesson)
    if key not in _SPAN:
        try:
            v=_thumb_triangles(lesson,len(lesson['steps'])-1)[2]
            _SPAN.clear();_SPAN[key]=float(((v.max(axis=0)-v.min(axis=0))**2).sum()**.5) or 1.
        except Exception:
            _SPAN[key]=1.
    return _SPAN[key]


def _draw_references(p,theme,but=None):
    """but: a part that is drawn in another way now."""
    import numpy as np
    shader=_shader()
    offset=_home()
    faded='fade' in _aids(p)
    view=getattr(bpy.context.space_data,'region_3d',None);distance=view.view_distance if view else _model_span()
    clear=2*max(.2,future_alpha(distance,_model_span(),False)/FUTURE_EDGE[3])    # parts only shown: clear from afar, faint close to the work
    for ref in _part_references(p):
        if but is not None and ref['part']==but:continue
        k=2 if faded else 0 if _near(ref['center'],p) else 1
        _draw_shaded(ref,TEACHER_GIVEN if ref['given'] else REFERENCE_FILL,theme['light'],REFERENCE_ALPHA[k]*(clear if ref['given'] else 1),offset)
        if not ref['edges']:continue
        if ref.get('line_offset')!=offset:     # built once; thousands of lines per part
            pts=engine.dashed(ref['edges'],REFERENCE_DASH*_model_span())+np.array(offset,dtype=np.float32)
            ref['lines']=batch_for_shader(shader,'LINES',{'pos':pts});ref['line_offset']=offset
        shader.bind();shader.uniform_float('color',(*(TEACHER_GIVEN if ref['given'] else REFERENCE_EDGE[k][:3]),REFERENCE_EDGE[k][3]*(min(1.,clear/2) if ref['given'] else 1.)));ref['lines'].draw(shader)
    for ref,mine in _future_references(p):      # lines only: hundreds of parts stay cheap to draw
        alpha=future_alpha(distance,_model_span(),mine)
        if not ref['edges'] or alpha<.005 or but is not None and ref['part']==but:continue
        if ref.get('line_offset')!=offset:
            pts=engine.dashed(ref['edges'],REFERENCE_DASH*_model_span())+np.array(offset,dtype=np.float32)
            ref['lines']=batch_for_shader(shader,'LINES',{'pos':pts});ref['line_offset']=offset
        shader.bind();shader.uniform_float('color',(*FUTURE_EDGE[:3],alpha));ref['lines'].draw(shader)


_GHOST_CACHE={}
FOCUS_YELLOW=(1.,.78,.05,1.)
FOCUS_ARROW=(1.,.78,.05,1.)
GEOMETRY_FOCUS_FILL=(.87,.72,1.,.34)  # a slightly brighter lavender over the teacher model
GEOMETRY_FOCUS_EDGE=(.91,.78,1.,.92)
GHOST_CHANGE=(*FOCUS_YELLOW[:3],.42)    # the region this turn changes
GHOST_EDGE=(*FOCUS_YELLOW[:3],.95)
SELECT_GUIDE=FOCUS_YELLOW              # edges/faces the learner should select (2026-12-06)


def _around(changed,vertices,faces):
    """The ends of the lines around the changed triangles: edges that only one of them has. Only edges of the shape
    itself count, not the lines that cut a large flat face into triangles."""
    edge=lambda a,b:tuple(sorted((tuple(round(x,5) for x in a),tuple(round(x,5) for x in b))))
    real={edge(vertices[a],vertices[b]) for f in faces for a,b in zip(f,(*f[1:],f[0]))};count={}
    for i in range(0,len(changed),3):
        for a,b in ((0,1),(1,2),(2,0)):
            e=edge(changed[i+a],changed[i+b]);count[e]=count.get(e,0)+1
    return [v for e,n in count.items() if n==1 and e in real for v in e]


def _ghost(lesson,first,last):
    """Target of the current turn as triangles, split into unchanged and
    changed (surfaces that differ from the turn's starting shape). Cached."""
    key=(id(lesson),first,last)
    if _GHOST_CACHE.get('key')!=key:
        from mathutils.bvhtree import BVHTree
        before=lesson['steps'][first]['frames'][0]
        after=lesson['steps'][last]['frames'][-1]
        vs=after['vertices']
        tris=after.get('triangles') or [f[:3] for f in after['faces']]
        bounds=[max(v[i] for v in vs)-min(v[i] for v in vs) for i in range(3)]
        tol=max(1e-4,.004*max(bounds))
        tree=BVHTree.FromPolygons([Vector(v) for v in before['vertices']],[list(f) for f in before['faces']])
        same,changed=[],[]
        for t in tris:
            a,b,c=(Vector(vs[i]) for i in t)
            probes=((a+b+c)/3,a.lerp(b,.5),b.lerp(c,.5))
            moved=any((tree.find_nearest(q)[3] or 0)>tol for q in probes)
            (changed if moved else same).extend((a,b,c))
        outline=[Vector(v) for v in _around(changed,vs,after['faces'])]
        _GHOST_CACHE.clear();_GHOST_CACHE.update(key=key,same=same,changed=changed,outline=outline)
    return _GHOST_CACHE


def _draw_ghost(p):
    """Draw-only target on the learner's OWN mesh during their turn (after the
    teacher's demonstration), in Edit Mode: the finished shape of this turn,
    faint, with the part to build or cut highlighted. Reads the object's transform; writes nothing (F17)."""
    win,_,_=_learner_window()
    obj=win.view_layer.objects.active if win else None
    turn=S.get('turn')
    if turn is None or turn['first']==START or obj is None or obj.type!='MESH' or obj.mode!='EDIT' or S.get('overview_active'):return
    ghost=_ghost(S['lesson'],turn['first'],turn['last'])
    # On the traced teacher (same place and size), which already shows the
    # whole target; only the part this turn builds or cuts is highlighted.
    m=Matrix.Translation(TEACHER.offset)
    shader=_shader()
    place=tuple(tuple(r) for r in m)
    if ghost.get('place')!=place:   # rebuild only when the object moves
        ghost['place']=place
        ghost['batches']={k:batch_for_shader(shader,kind,{'pos':[m@v for v in ghost[k]]}) if ghost[k] else None
                          for k,kind in (('same','TRIS'),('changed','TRIS'),('outline','LINES'))}
    def draw(kind,color):
        batch=ghost['batches'][kind]
        if batch is None:return
        shader.bind();shader.uniform_float('color',color);batch.draw(shader)
    gpu.state.blend_set('ALPHA');gpu.state.depth_mask_set(False)
    try:
        gpu.state.depth_test_set('NONE')      # visible even inside the learner's solid
        # When the turn builds most of the shape (Each feature/decision), a
        # fill would hide the see-through teacher: outline only (2026-12-06).
        action=turn.get('action')
        # The result to build: during a UI-action hold its outline only, so the
        # goal is visible before the learner acts and the face to click stays clear.
        if not action and turn_check.fill_target(len(ghost['changed']),len(ghost['same'])):draw('changed',GHOST_CHANGE)
        gpu.state.line_width_set(2*_dpi())
        draw('outline',GHOST_EDGE)
        _,target=_selection_guide(turn['first'],turn['last'])
        sel=turn.get('sel')
        if action and ('select' in (turn.get('needs') or ()) or (turn.get('fix') or {}).get('key')=='select') and target and not turn['ok_at'] and sel and len(sel)>5:
            _draw_next_pick(shader,m,target,sel[5])
        elif action:pass
        elif target and not turn['ok_at'] and _helped(turn,'select'):      # what to select: yellow on the traced teacher
            gpu.state.line_width_set(4*_dpi())
            shader.bind();shader.uniform_float('color',SELECT_GUIDE)
            batch_for_shader(shader,'LINES',{'pos':[m@Vector(v) for line in target['lines'] for v in line]}).draw(shader)
        gpu.state.line_width_set(1)
    finally:
        gpu.state.depth_mask_set(True);gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')


BEHIND=(.95,.97,1.,.5)         # the learner's own part, where another part stands in front of it
_BEHIND_CACHE={}


def _parts_at_work():
    """The selected parts of the learner's that this turn is about, a fresh copy included, in Object Mode."""
    turn=S.get('turn') or {};win,_,_=_learner_window()
    if turn.get('phase')!='you' or 'others' not in turn or win is None or S.get('overview_active'):return []
    layer=win.view_layer;active=layer.objects.active
    if active is not None and active.mode!='OBJECT':return []
    return [o for o in layer.objects if o.type=='MESH' and o.name not in turn['others'] and o.select_get(view_layer=layer) and o.visible_get(view_layer=layer)][:4]


def _draw_behind():
    """Where another part hides the part the learner works on, it shows through (user decision 2026-12-28: parts in
    the way are the software's business). Reads the learner's part; hides and changes nothing (F17)."""
    parts=_parts_at_work()
    if not parts:return
    graph=bpy.context.evaluated_depsgraph_get();eye=Vector(bpy.context.region_data.view_matrix.inverted().translation);shader=_shader()
    gpu.state.blend_set('ALPHA');gpu.state.depth_mask_set(False);gpu.state.depth_test_set('GREATER');gpu.state.face_culling_set('BACK')
    try:
        for obj in parts:
            shape=obj.evaluated_get(graph);mesh=shape.data;key=(obj.name,len(mesh.vertices),len(mesh.polygons),tuple(round(v,5) for c in (shape.bound_box[0],shape.bound_box[6]) for v in c))
            if _BEHIND_CACHE.get('key')!=key:
                mesh.calc_loop_triangles();points=[v.co.copy() for v in mesh.vertices]
                _BEHIND_CACHE.update(key=key,batch=batch_for_shader(shader,'TRIS',{'pos':points},indices=[tuple(t.vertices) for t in mesh.loop_triangles]))
            # A hair nearer to the eye than the part itself, so that the part does not count as in front of itself.
            place=shape.matrix_world
            with gpu.matrix.push_pop():
                gpu.matrix.multiply_matrix(Matrix.Translation(eye)@Matrix.Scale(.997,4)@Matrix.Translation(-eye)@place)
                gpu.state.face_culling_set('FRONT' if place.determinant()<0 else 'BACK')
                shader.bind();shader.uniform_float('color',BEHIND);_BEHIND_CACHE['batch'].draw(shader)
    finally:
        gpu.state.face_culling_set('NONE');gpu.state.depth_mask_set(True);gpu.state.depth_test_set('NONE');gpu.state.blend_set('NONE')


PICK_DONE=(.35,.85,.45,1.)      # an item the learner has already selected


def _draw_next_pick(shader,m,target,matches):
    """One item at a time: the next face/edge to click flashes (filled for a
    face), selected ones turn green, the rest stay thin yellow. Draw-only."""
    nxt=_selection_logic().next_pick(matches)
    pulse=.5+.5*math.sin(time.monotonic()*6.)
    for i,lines in enumerate(target['items']):
        if i==nxt:continue
        gpu.state.line_width_set((4 if matches[i] else 2)*_dpi())
        shader.bind();shader.uniform_float('color',PICK_DONE if matches[i] else (*SELECT_GUIDE[:3],.55))
        batch_for_shader(shader,'LINES',{'pos':[m@Vector(v) for line in lines for v in line]}).draw(shader)
    if nxt is None:return
    poly=target['polys'][nxt]
    if len(poly)>=3:
        tris=[m@Vector(v) for j in range(1,len(poly)-1) for v in (poly[0],poly[j],poly[j+1])]
        shader.bind();shader.uniform_float('color',(*SELECT_GUIDE[:3],.25+.45*pulse))
        batch_for_shader(shader,'TRIS',{'pos':tris}).draw(shader)
    gpu.state.line_width_set((5+4*pulse)*_dpi())
    shader.bind();shader.uniform_float('color',SELECT_GUIDE)
    batch_for_shader(shader,'LINES',{'pos':[m@Vector(v) for line in target['items'][nxt] for v in line]}).draw(shader)


def _teacher_mesh(frame,turned=None):
    """Triangles and per-triangle normals of a native snapshot, cached per frame."""
    key=(id(S['lesson']),id(frame),len(frame['vertices']),bool(turned))
    if _MESH_CACHE.get('key')!=key:
        import numpy as np
        solid,selected,edges=engine.triangles(frame)
        # With live modifiers the teacher's part is drawn as Blender shows it
        # (all Array copies, both Mirror halves); Edit Mode lines stay the mesh's.
        shape=engine.triangles(turned or frame['shown'])[0] if frame.get('shown') else solid+selected
        tris=np.array(shape,dtype=np.float32).reshape(-1,3)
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


TEACHER_HAND=(.44,.28,.80,1.)   # the teacher's cursor and its label: the lavender's deep tone, readable under white text
TEACHER_SOLID=(.72,.56,.95)   # lavender: the teacher's model never looks like the learner's grey (user feedback 2026-12-08);
                              # yellow focus marks the relevant target; orange remains Blender's own selection
TEACHER_GIVEN=(.25,.55,.95)   # a part without steps, only shown: blue, on the website too (user decision 2026-12-29); orange is Blender's selection
TRACE_ALPHA=.38      # the teacher's model is always there, semi-transparent (user-approved 2026-12-05)
DEMO_ALPHA=.85       # while the teacher models it is nearly solid; on the learner's turn it turns
                     # see-through and stays as tracing paper (user-approved 2026-12-06)


def _free():
    """Watch mode was removed (user decision 2026-12-08): Practice is the only
    mode, so the teacher never plays through without turns."""
    return False


def _trace_alpha():
    """Opacity of the traced teacher: nearly solid while demonstrating, see-through
    during the learner's turn."""
    return TRACE_ALPHA if S.get('turn') else DEMO_ALPHA


def _draw_shaded(mesh,base,light_mode='STUDIO',alpha=1.,at=None):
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
    colors=np.concatenate([rgb,np.full((len(rgb),1),alpha,dtype=np.float32)],axis=1)
    pos=mesh['tris']+np.array(tuple(TEACHER.offset) if at is None else at,dtype=np.float32)
    shader=gpu.shader.from_builtin('SMOOTH_COLOR')
    batch=batch_for_shader(shader,'TRIS',{'pos':pos,'color':colors})
    shader.bind();batch.draw(shader)


def _rect(x,y,w,h,color):
    return blender_draw.rect(x,y,w,h,color)



INK=blender_draw.INK
ACCENT=blender_draw.ACCENT
VERDICTS={'watch':('Watch',(.48,.33,.80,1)),'yours':('Your turn',ACCENT),'wrong':('✗  Not right yet',(.80,.20,.16,1)),'right':('✓  Right',(.16,.62,.32,1))}      # following.verdict
UI_BOOST=blender_draw.UI_BOOST


def _dpi():
    return blender_draw.dpi()



def _k():
    return blender_draw.scale()



def _rrect(x,y,w,h,r,color):
    return blender_draw.rounded_rect(x,y,w,h,r,color)



def _card(x,y,w,h,k,fill=(1,1,1,1),border=INK,radius=12,shadow=True,line=2):
    return blender_draw.card(x,y,w,h,k,fill,border,radius,shadow,line)



def _wrap_px(text,width,size,max_lines):
    return blender_draw.wrap_px(text,width,size,max_lines)



def _arrow(ax,ay,bx,by,k,color):
    return blender_draw.arrow(ax,ay,bx,by,k,color)



_TEX_CACHE={}
IMAGE_LABELS={'ai-generated':'AI-generated illustration','web':'Web image','author-supplied':'Author image'}


def _illustration(rel):
    """GPU texture for a teaching illustration prepared by the isolated compiler.

    Reads <image>.rgba.z only; never loads images into the learner's bpy.data."""
    lesson=S.get('lesson') or {}
    source=lesson.get('source')
    if not rel or not source:return None
    return _picture_file(Path(source).parent/(rel+'.rgba.z'))


def _picture_file(path):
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
    return blender_draw.segments(points,color)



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
    return blender_draw.font(x,y,value,size,color)



def _draw_2d():
    """Teaching card for the current cue, anchored to the teacher's selection."""
    if not _view_is_target() or S.get('overview_active'):return
    ctx=bpy.context;region=ctx.region
    if not region or not getattr(TEACHER,'frame',None):return
    p=engine.position(S['lesson'],S['elapsed'])
    point=Vector(_reference_point(engine.selected_centroid(TEACHER.frame)))
    try:anchor=location_3d_to_region_2d(region,ctx.space_data.region_3d,point)
    except Exception:anchor=None
    _draw_teaching_card(p,p['stage'],p['step'],anchor)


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


def _draw_teaching_card(p,stage,step,anchor):
    """The teacher points, speaks and waits at the same visible referent.

    One large white card per cue, with an arrow to its referent. A tool cue
    shows Blender's real tool icon, the toolbar slot, the shortcut and, on a
    first visit, "Your turn" with a local Next (auto-continues when the
    learner picks the same tool)."""
    ctx=bpy.context
    beat=S.get('teaching_beat')
    if S.get('attention_key')!=(p['index'],stage):return
    # One thing at a time: chapter line, then Tab, then the tool card.
    if S.get('chapter_intro') or (stage=='TOOL' and _gesture_phase(p)[0]=='MODE'):return
    if not beat or TEACHER.scene is None or S.get('clip'):return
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
    caption=attention.display_text(beat,_concise())
    shortcut=step.get('shortcut','')
    icon=(52 if compact else 64)*k if tool_target else 0
    if tool_target:
        title=_tool_name(p['index']) or beat.get('title') or 'Tool'
    else:
        title=beat.get('title') or step.get('title','')
        if offscreen:caption='Outside the view: orbit or pan to see it. '+caption
    text_w=cw-2*pad
    lines=_wrap_px(attention.without_name(caption,title),text_w,round(body),99)
    if not tool_target:title=outline.sentence(title)
    # Progressive disclosure: tip / how-to / menu location only on request.
    cue=(p['index'],stage)
    if S.get('card_more_cue')!=cue:S['card_more']=False;S['card_concept']=False;S['card_more_cue']=cue
    details=list(beat.get('details',[]))
    more=bool(details) and bool(S.get('card_more'))
    detail_lines=[l for d in details for l in _wrap_px('• '+d,text_w,round(body*.85),99)] if more else []
    more_button=bool(details)
    # Same words as the narration; silent beats fall back to a short prompt.
    turn=S.get('beat_turn','')
    turn_lines=_wrap_px(turn,text_w-8*k,round(body),2) if turn else []
    header_h=max(icon,head*1.3)
    concept_button=bool(beat.get('image'))
    picture=_illustration(beat.get('image')) if beat.get('image') and S.get('card_concept') else None
    pic_h=0;pic_lines=[]
    if picture:
        _,pw,ph=picture[:3]
        pic_h=min(text_w*ph/max(1,pw),(240 if compact else 300)*k)
        label=IMAGE_LABELS.get(beat.get('image_source'),'Illustration')
        if beat.get('image_source')=='web' and beat.get('image_credit'):label+=' · '+beat['image_credit']
        pic_lines=_wrap_px(' · '.join(t for t in (beat.get('image_caption',''),label) if t),text_w,round(body*.75),2)
    ch=pad+header_h+(14*k)+len(lines)*line_h+(len(turn_lines)*line_h+18*k if turn_lines else 0)
    ch+=(pic_h+14*k+len(pic_lines)*body*.95) if picture else 0
    ch+=len(detail_lines)*body*1.2+(10*k if detail_lines else 0)
    holding=S.get('tip_hold')==cue
    button=(150*k,56*k) if (waiting or holding or S.get('beat_wait_key')) else None
    ch+=(max(button[1] if button else 0,40*k)+14*k) if (button or more_button or concept_button) else 0
    ch+=pad
    panel=None
    if _hud_target(ctx) and S['hud']:panel=S['hud'].panel(_hud_width(ctx),H)
    obstacles=[r for r in (panel,_redo_rect(ctx,p),spot,_teacher_screen_rect(ctx),(_step_banner(ctx) or (None,))[0]) if r]
    cx,cy,cw,ch=attention.best_bubble((ax,ay),(cw,ch),(left,bottom,right,top),obstacles)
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
                if ww>0 and hh>0:_rect(xx,yy,ww,hh,FOCUS_YELLOW)
    finally:
        gpu.state.blend_set('NONE')
    def overlay():
        gpu.state.blend_set('ALPHA')
        try:
            highlighted=tool_target and TEACHER.tool_id and _learner_tool_id()==TEACHER.tool_id
            if highlighted:
                pass   # Blender itself highlights the learner's own tool button.
            elif slot:
                # Pulsing frame on the toolbar button (estimated slot).
                sx,sy,sw,sh=slot;b=(3+3*pulse)*k
                for xx,yy,ww,hh in [(sx-b,sy-b,sw+2*b,b),(sx-b,sy+sh,sw+2*b,b),(sx-b,sy,b,sh),(sx+sw,sy,b,sh)]:
                    _rect(xx,yy,ww,hh,FOCUS_YELLOW)
            elif tool_target and native:
                lo,hi=extent;x0=ax-4*k
                _rect(x0,lo,5*k,hi-lo,FOCUS_YELLOW)
            if not offscreen and not compact and (native if tool_target else not S['lesson'].get('project')) and not _turn_points_at_ui():      # lessons made of parts: the hand points
                # Arrow from the card edge to the referent.
                ex=cx+cw/2;ey=cy+ch/2
                sx=cx if ax<cx else cx+cw if ax>cx+cw else ex
                sy=cy if ay<cy else cy+ch if ay>cy+ch else ey
                _arrow(sx,sy,ax,ay,k,FOCUS_YELLOW)
            _card(cx,cy,cw,ch,k)
            _rrect(cx,cy+ch-7*k,cw,7*k,3*k,ACCENT)
            y=cy+ch-pad
            if tool_target:
                _step_icon(cx+pad,y-icon,icon,p['index'],k,title[:1].upper())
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
            if detail_lines:
                y-=10*k
                for line in detail_lines:
                    y-=body*1.2;_font(cx+pad,y+body*.3,line,round(body*.85),(.30,.34,.40,1))
            S['callout_more']=None;S['callout_concept']=None;bx0=cx+pad
            if more_button:
                label=('Hide how' if more else 'How  ›');size=round(17*k)
                mw=_measure(label,size)+28*k;mh=40*k
                rect=(cx+pad,cy+pad+((56*k-mh)/2 if button else 0),mw,mh)
                _rrect(rect[0]-1.5*k,rect[1]-1.5*k,mw+3*k,mh+3*k,mh/2+1.5*k,(.30,.39,.47,1))
                _rrect(*rect,mh/2,(1,1,1,1))
                _font(rect[0]+14*k,rect[1]+(mh-size)/2+3*k,label,size,(.30,.39,.47,1))
                S['callout_more']=rect;bx0=rect[0]+mw+12*k
            if concept_button:
                label=('Hide why' if S.get('card_concept') else 'Why  ›');size=round(17*k)
                mw=_measure(label,size)+28*k;mh=40*k
                rect=(bx0,cy+pad+((56*k-mh)/2 if button else 0),mw,mh)
                _rrect(rect[0]-1.5*k,rect[1]-1.5*k,mw+3*k,mh+3*k,mh/2+1.5*k,(.30,.39,.47,1))
                _rrect(*rect,mh/2,(1,1,1,1))
                _font(rect[0]+14*k,rect[1]+(mh-size)/2+3*k,label,size,(.30,.39,.47,1))
                S['callout_concept']=rect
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


def load_lesson(path):
    """Select a validated lesson file for playback (Library -> Player)."""
    loaded=tutorial.load_tutorial(path,engine.read_spec)
    if S['worker'] is not None:
        raise RuntimeError('Finish the current native lesson compilation first')
    S['playing']=False;S['lesson']=None;S['elapsed']=0
    S['overview_active']=False;S['overview_hold']=None
    S['orientation_index']=0;S['orientation_started']=None;S['orientation_hold']=None
    S['orientation_focus']=None;S['orientation_triangles']=[];S['orientation_edges']=[]
    if S['hud']:S['hud'].scroll=0;S['hud'].last_active=None
    S['steps_done']=set();S['outline_at']=None;S['progress_save']=None;_PLACES.clear()
    S['spec']=loaded['path'];S['rested']=S['rest_told']=None
    S['loaded_tutorial']=loaded
    S['intro_done']=None;S['chapter_intro']=None
    S['practice']=None
    S['autoplay']=False;S['status']='';S['error']=None
    _redraw()


_PASSIVE_EVENTS={'MOUSEMOVE','INBETWEEN_MOUSEMOVE','TIMER','TIMER0','TIMER1','TIMER2',
                 'TIMER_JOBS','TIMER_AUTOSAVE','TIMER_REPORT','TIMERREGION','NONE',
                 'WINDOW_DEACTIVATE','ACTIONZONE_AREA','ACTIONZONE_REGION'}


def _locked():
    return learner_lock.locked(S,bool(TOUR.waiting))


def _show_lock(win,on):
    """Blender's own "not here" pointer while the learner's clicks do nothing. Only the pointer is set."""
    if not win or bool(S.get('lock_shown'))==on:return
    S['lock_shown']=on
    if on:win.cursor_modal_set('STOP')
    else:win.cursor_modal_restore()


def _note_learner_event(event):
    """The learner is navigating or modeling: the teacher must not move the view."""
    if event.type not in _PASSIVE_EVENTS and event.value!='NOTHING':
        TEACHER.note_learner_input(event.type=='LEFTMOUSE')


class EXCAD_OT_open_floating(bpy.types.Operator):
    bl_idname='view3d.excad_native_floating_player'
    bl_label='EXCAMPLE: Open Floating Player'
    bl_description='Open the draggable tutorial player directly inside the 3D Viewport'
    bl_options={'INTERNAL'}

    @classmethod
    def poll(cls,context):
        return context.area is not None and context.area.type=='VIEW_3D'

    def execute(self,context):
        try:
            if _hud_target(context):
                S['hud'].collapsed=False
                S['visible']=True
                _redraw()
                return {'FINISHED'}
            _start_in_context(context)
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
            self.token=S['hud_token'];self.down=False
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
            _show_lock(context.window,False)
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
            S['compare']=None
            return {'PASS_THROUGH'}
        area=next((a for a in win.screen.areas if a.as_pointer()==S['area_id']
                   and a.type=='VIEW_3D'),None)
        if area is None:
            S['hud_open']=False;S['playing']=False;S['autoplay']=False;S['visible']=False
            self.hud.reset_input();_show_lock(win,False)
            return {'CANCELLED','PASS_THROUGH'}
        region=next((r for r in area.regions if r.type=='WINDOW'),None)
        if region is None:return {'PASS_THROUGH'}
        x,y=event.mouse_x-region.x,event.mouse_y-region.y
        if S.get('compare'):        # held down: one looks, and nothing reaches the model
            button=(S.get('turn_buttons') or {}).get('TURN_COMPARE')
            if not comparing.held(S) or not comparing.goes_on(event.type,event.value,bool(button) and viewport_hud.contains(button,x,y)):
                S['compare']=None;area.tag_redraw()
            elif comparing.keeps_back(event.type,event.value):return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE' and event.value=='RELEASE' and S.pop('callout_capture',False):
            return {'RUNNING_MODAL'}
        # The learner's clicks and keys reach Blender whenever it is not the teacher's part (learner_lock).
        # When dragging a HUD control, retain ownership until mouse release.
        locked=_locked()
        down=self.down
        if event.type=='LEFTMOUSE':self.down=event.value!='RELEASE' and not locked
        self.hud.dpi=_dpi()
        _show_lock(win,locked and not self.hud.over(x,y,_hud_width(context),region.height))
        if not self.hud.capture:
            if not (0<=x<region.width and 0<=y<region.height):
                if self.hud.hover is not None:
                    self.hud.hover=None;area.tag_redraw()
                return {'RUNNING_MODAL'} if locked and learner_lock.keeps_back(event.type,event.value,False,down) else {'PASS_THROUGH'}
            # Overlapping N-sidebar/toolbar should keep their native input.
            if any(r.type in ('UI','TOOLS','HEADER','TOOL_HEADER') and r.width>1 and r.height>1
                   and r.x<=event.mouse_x<r.x+r.width and r.y<=event.mouse_y<r.y+r.height
                   for r in area.regions):
                if locked and learner_lock.keeps_back(event.type,event.value,False,down):return {'RUNNING_MODAL'}
                _note_learner_event(event)
                return {'PASS_THROUGH'}
        # The contextual Next is owned by its local callout, not the player HUD.
        if event.type=='LEFTMOUSE' and event.value=='PRESS' and S.get('turn'):
            for action,rect in (S.get('turn_buttons') or {}).items():
                if viewport_hud.contains(rect,x,y):
                    S['callout_capture']=True
                    _hud_action(context,area,region,action,None)
                    return {'RUNNING_MODAL'}
        if event.type=='LEFTMOUSE':
            button=S.get('callout_button')
            more=S.get('callout_more');concept=S.get('callout_concept')
            if event.value=='PRESS' and concept and viewport_hud.contains(concept,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'CONCEPT',None)
                return {'RUNNING_MODAL'}
            if event.value=='PRESS' and more and viewport_hud.contains(more,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'TIP',None)
                return {'RUNNING_MODAL'}
            if event.value=='PRESS' and (TOUR.waiting or S.get('tip_hold') or S.get('beat_wait_key')) and button and viewport_hud.contains(button,x,y):
                S['callout_capture']=True
                _hud_action(context,area,region,'GUIDE_NEXT',None)
                return {'RUNNING_MODAL'}
        previous_hover=self.hud.hover
        try:
            consumed=self.hud.handle(event,x,y,_hud_width(context),region.height,_hud_state(),
                                      lambda action,value:_hud_action(context,area,region,action,value))
        except Exception as exc:
            S['error']='HUD input: '+str(exc)
            self.hud.reset_input()
            area.tag_redraw()
            return {'PASS_THROUGH'}
        # Modeling events are the learner's own input. The reference has no
        # object, mode, selection or tool state to reset, so playback can continue.
        if consumed or previous_hover!=self.hud.hover:area.tag_redraw()
        if not consumed and locked and learner_lock.keeps_back(event.type,event.value,True,down):return {'RUNNING_MODAL'}
        if not consumed:_note_learner_event(event)
        return {'RUNNING_MODAL'} if consumed else {'PASS_THROUGH'}

    def cancel(self,context):
        if getattr(self,'token',None)==S['hud_token']:
            S['hud_open']=False;S['playing']=False;S['autoplay']=False;S['visible']=False
            if S['hud']:S['hud'].reset_input()
            _redraw()


CLASSES=(EXCAD_OT_open_floating,)


@persistent
def _file_loaded(_dummy):
    S['units_saved']=None;S['grid_saved']=None
    TEACHER.stop_voice();TEACHER.__init__()
    TOUR.clear()
    S['studio_mode']=False
    S['hud_open']=False;S['hud_token']+=1;S['hud']=None
    S['autoplay']=False
    worker=S.get('worker')
    if worker and worker.poll() is None:worker.terminate()
    S['worker']=None
    if S['log_handle']:S['log_handle'].close();S['log_handle']=None
    S['playing']=False;S['visible']=False;S['area_id']=None;S['window_id']=None
    S['elapsed']=0.0
    S['lesson']=None;S['spec']=None


_registered_classes=[]

def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
        _registered_classes.append(cls)
    bpy.types.WindowManager.excadmple_speed=FloatProperty(
        name='Speed',min=.25,max=3,default=1)
    if not bpy.app.background:
        S['draw3d']=bpy.types.SpaceView3D.draw_handler_add(_draw_3d,(),'WINDOW','POST_VIEW')
        S['draw2d']=bpy.types.SpaceView3D.draw_handler_add(_draw_viewport_pixels,(),'WINDOW','POST_PIXEL')
        S['draw_header']=bpy.types.SpaceView3D.draw_handler_add(_draw_real_ui,(),'HEADER','POST_PIXEL')
        S['draw_bar']=bpy.types.SpaceView3D.draw_handler_add(_draw_real_ui,(),'TOOL_HEADER','POST_PIXEL')
        S['draw_tools']=bpy.types.SpaceView3D.draw_handler_add(_draw_real_ui,(),'TOOLS','POST_PIXEL')
        try:S['draw_hud']=bpy.types.SpaceView3D.draw_handler_add(_draw_real_ui,(),'HUD','POST_PIXEL')   # Adjust Last Operation panel
        except Exception as exc:S['draw_hud']=None;print('[EXCAMPLE] HUD frame:',exc)
        S['draw_list']=bpy.types.SpaceOutliner.draw_handler_add(_draw_list,(),'WINDOW','POST_PIXEL')
        for kind in ('WINDOW','NAVIGATION_BAR'):
            S['draw_properties_'+kind]=bpy.types.SpaceProperties.draw_handler_add(_draw_properties,(),kind,'POST_PIXEL')
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick,first_interval=.05,persistent=True)
    if _file_loaded not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_file_loaded)
    if _undone not in bpy.app.handlers.undo_post:bpy.app.handlers.undo_post.append(_undone)
    if _saving not in bpy.app.handlers.save_pre:bpy.app.handlers.save_pre.append(_saving)


def unregister():
    TEACHER.leave()
    S['playing']=False;S['visible']=False
    S['hud_open']=False;S['hud_token']+=1
    if S['hud']:S['hud'].reset_input()
    S['hud']=None
    try:snapping.remove();_sync_units()          # the learner's own units and snap settings back
    except Exception:pass
    worker=S.get('worker')
    if worker and worker.poll() is None:
        worker.terminate()
    S['worker']=None
    if S['log_handle']:
        S['log_handle'].close();S['log_handle']=None
    for name,kind in (('draw3d','WINDOW'),('draw2d','WINDOW'),('draw_header','HEADER'),('draw_bar','TOOL_HEADER'),('draw_tools','TOOLS'),('draw_hud','HUD')):
        if S.get(name) is not None:
            bpy.types.SpaceView3D.draw_handler_remove(S[name],kind);S[name]=None
    if S.get('draw_list') is not None:
        bpy.types.SpaceOutliner.draw_handler_remove(S['draw_list'],'WINDOW');S['draw_list']=None
    for kind in ('WINDOW','NAVIGATION_BAR'):
        if S.get('draw_properties_'+kind) is not None:
            bpy.types.SpaceProperties.draw_handler_remove(S['draw_properties_'+kind],kind);S['draw_properties_'+kind]=None
    if bpy.app.timers.is_registered(_tick):bpy.app.timers.unregister(_tick)
    if _undone in bpy.app.handlers.undo_post:bpy.app.handlers.undo_post.remove(_undone)
    if _saving in bpy.app.handlers.save_pre:bpy.app.handlers.save_pre.remove(_saving)
    if _file_loaded in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(_file_loaded)
    for prop in ('excadmple_speed',):
        if hasattr(bpy.types.WindowManager,prop):delattr(bpy.types.WindowManager,prop)
    for cls in reversed(_registered_classes):bpy.utils.unregister_class(cls)
    _registered_classes.clear()
