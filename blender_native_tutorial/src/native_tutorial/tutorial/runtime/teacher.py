"""Protected teacher reference in the learner viewport. Native operation samples are compiled in an isolated Blender process. The foreground renderer owns no Blender model data."""
import bpy
import sys
import re
import subprocess
import tempfile
from pathlib import Path
from mathutils import Vector, Matrix, Quaternion
import time
from .. import engine
from ... import op_actions
from . import camera, blender_look, hiding, outline_drawing, snapping

TOOL_IDS={
    'mesh.extrude_region_move':'builtin.extrude_region',
    'mesh.bevel':'builtin.bevel',
    'mesh.inset':'builtin.inset_faces',
    'transform.translate':'builtin.move',
    'transform.rotate':'builtin.rotate',
    'transform.resize':'builtin.scale',
    'mesh.loopcut_slide':'builtin.loop_cut',
}
AUDIO_TAIL=.4
# Set by the Blender adapter: area -> screen x offset (pixels) from the 3D view's
# centre to the centre of the part the EXCAMPLE panel leaves free. The teacher's
# framing puts its referent there, so the floating panel does not hide it.
VIEW_SHIFT=None


def tool_after_select(step):
    """Select first, then the tool (script review 2026-12-10): the toolbar click
    ends the SELECT demonstration. Not for hover tools (Loop Cut needs the tool
    to pick its edge) or steps that keep the selection."""
    from . import blender_look
    op=step.get('operator')
    return bool(TOOL_IDS.get(op)) and op not in blender_look.HOVER_OPERATORS and step.get('select') not in (None,'keep','linked','loose_parts','copies')


def learner_origin(scene,fallback=None,world=False):
    """Where the teacher is traced: the learner's active mesh object's origin
    (else the first mesh, else the world origin). Reads only.
    A multi-part lesson (world=True) is traced in place: its parts are already
    where they go, so the teacher stays at the world origin whichever part is
    selected (user report 2026-12-20: the dashed model drifted with the selection)."""
    if world:return Vector((0,0,0))
    try:
        obj=bpy.context.view_layer.objects.active
        if obj is None or obj.type!='MESH':
            obj=next((o for o in scene.objects if o.type=='MESH'),None)
        if obj is not None:return obj.matrix_world.translation.copy()
    except (AttributeError,ReferenceError):pass
    return fallback.copy() if fallback is not None else Vector((0,0,0))


def pick_voice(listing):
    """The most natural free English voice in `say -v '?'` output: a downloaded
    Premium voice, then Enhanced, then the system default (None). Ava first,
    as agreed with the user 2026-12-10; any other Premium/Enhanced English voice next."""
    best=None
    for line in listing.splitlines():
        m=re.match(r'^(.+?)\s+(en[_-]\w+)\s+#',line)
        if not m:continue
        name=m.group(1).strip()
        tier=2 if '(Premium)' in name else 1 if '(Enhanced)' in name else 0
        if not tier:continue
        rank=(tier,name.startswith('Ava'),m.group(2).startswith('en_US'))
        if best is None or rank>best[0]:best=(rank,name)
    return best[1] if best else None


VOICE_WPM=145      # a calm pace for beginners (user: "too fast", 2026-12-10)


def voice_rate(speed):
    """Words per minute for `say`: the playback speed changes it only a little,
    so a faster timeline never makes the teacher gabble."""
    return int(VOICE_WPM*max(.85,min(1.25,float(speed)**.5)))


def spoken_script(text,rest=600):
    """`say` input with a short breath after each sentence and a pause at the
    end (macOS drops the last few hundred ms of a file)."""
    t=re.sub(r'([.!?])\s+',r'\1 [[slnc 350]] ',text.strip())
    return t+f' [[slnc {rest}]]'


_VOICE=[]
def mac_voice():
    if not _VOICE:
        try:out=subprocess.run(['/usr/bin/say','-v','?'],capture_output=True,text=True,timeout=5).stdout
        except (OSError,subprocess.SubprocessError):out=''
        _VOICE.append(pick_voice(out))
    return _VOICE[0]


def shifted_location(centre,right,shift_px,pixels_per_unit,current_distance,goal_distance):
    """View location that shows `centre` `shift_px` pixels right of the view's
    centre (negative: left). Pixels per world unit scale with 1/view_distance in
    both perspective and orthographic views, so the scale measured at the
    current distance carries over to the goal distance."""
    if not shift_px or pixels_per_unit<=1e-9 or current_distance<=1e-9:return centre
    world_per_px=goal_distance/(current_distance*pixels_per_unit)
    return centre-right*(shift_px*world_per_px)


def _shifted_centre(goal,area,view):
    """The goal's view location, moved so its referent lands in the free part
    of the 3D view. View only: no object, mode, selection, tool or Undo."""
    centre=goal[0].copy()
    if VIEW_SHIFT is None:return centre
    try:
        shift=float(VIEW_SHIFT(area) or 0.)
        region=next((r for r in area.regions if r.type=='WINDOW'),None)
        if abs(shift)<.5 or region is None:return centre
        from bpy_extras.view3d_utils import location_3d_to_region_2d
        a=location_3d_to_region_2d(region,view,view.view_location)
        b=location_3d_to_region_2d(region,view,view.view_location+view.view_rotation@Vector((1,0,0)))
        if a is None or b is None:return centre
        right=goal[2]@Vector((1,0,0))
        return shifted_location(centre,right,shift,(b-a).length,float(view.view_distance),float(goal[1]))
    except Exception:
        return centre


def looking_from(eye):
    """The view's rotation, with Z up, for an eye in this direction; None straight from above or below."""
    z=Vector(eye).normalized();x=Vector((0,0,1)).cross(z)
    if x.length<1e-6:return None
    x.normalize();return Matrix((x,z.cross(x),z)).transposed().to_quaternion()


def facing(front):
    """The same, also straight from above or below: then with X to the right."""
    z=Vector(front).normalized();x=Vector((1,0,0))
    return looking_from(front) or Matrix((x,z.cross(x),z)).transposed().to_quaternion()


def looking_at_part(eye,part,goal,area):
    """The view's rotation from which `part` itself is seen from `eye`: it lies aside of the middle of the work, and
    the whole picture makes room for the panel, by how much depends on the rotation. None straight from above."""
    view=area.spaces.active.region_3d;middle,distance=goal;rotation=looking_from(eye)
    for _ in range(8):
        if rotation is None:return None
        rotation=looking_from(camera.aside(eye,tuple(_shifted_centre((middle,distance,rotation),area,view)-part),distance))
    return rotation


class Teacher:
    # Undo gives every scene a new Python object: the tutorial's scene is known by its number.
    @property
    def scene(self):return next((s for s in bpy.data.scenes if s.session_uid==self.scene_uid),None)
    @scene.setter
    def scene(self,scene):self.scene_uid=scene.session_uid if scene else None
    def __init__(self):
        self.scene=None;self.original=None;self.object=None;self.world=False
        self.step=None
        self.window_id=None;self.area_id=None
        self.speech=None;self.spoken=None;self.said=set()
        self.audio_dir=None;self.audio_file=None;self.audio_phase=None;self.audio_error=None
        self.focus_key=None;self.focus_from=None;self.focus_to=None;self.focus_time=0;self.round=None
        self.tool_id=None
        # Displayed teacher state (drawn imitation of Blender's headers only).
        self.teacher_mode='OBJECT';self.select_mode='VERT';self.prev_select_mode='VERT'
        self.mode_switch_key=None;self.select_switch_key=None
        self.learner_input_at=None;self.focus_area=None;self.focus_last=None
        self.view_goal=None;self.settled=None;self.cut_short=False
    def note_learner_input(self,click=False):
        self.learner_input_at=time.monotonic();self.round=None
        if self.focus_to is not None:
            self.focus_to=None;self.cut_short=click       # stopped half way by their work, not by turning the view themselves
    def target(self,window_id,area_id):
        for win in bpy.context.window_manager.windows:
            if win.as_pointer()!=window_id:continue
            for area in win.screen.areas:
                if area.type=='VIEW_3D' and area.as_pointer()==area_id:
                    region=next((r for r in area.regions if r.type=='WINDOW'),None)
                    if region:return win,area,region
        return None
    def enter(self,window_id,area_id):
        target=self.target(window_id,area_id)
        if not target:raise RuntimeError('Tutorial viewport is no longer available.')
        win,area,region=target
        if self.scene_uid is not None and win.scene.session_uid!=self.scene_uid:
            raise RuntimeError('Return to the scene containing the tutorial.')
        if self.scene_uid is None:
            self.scene=win.scene;self.window_id=window_id;self.area_id=area_id
            self.offset=Vector((0,0,0))
            self.frame=None;self.did_frame=False;self.gesture_key=None;self.gesture_since=0.;self.gesture_frozen=None
        return target
    def stop_voice(self):
        if self.speech and self.speech.poll() is None:
            self.speech.terminate()
        self.speech=None;self.spoken=None;self.audio_phase=None
        if self.audio_dir:
            self.audio_dir.cleanup();self.audio_dir=None
        self.audio_file=None
    def narrate(self,p,speed=1,lesson=None,text_override=None,brief=False):
        """brief: one of several short sentences of a gesture, with only a breath before the next."""
        if sys.platform!='darwin':return
        key=(p['index'],p['stage'])
        if key==self.spoken or key in getattr(self,'said',()):return   # each sentence once until the learner seeks or replays
        # Never interrupt an unfinished sentence on an automatic transition: the
        # next sentence waits (the caller retries every tick). Raising here used
        # to stop playback and cut the sentence (found 2026-12-08).
        if self.voice_pending():return False
        self.stop_voice();self.spoken=key;self.audio_error=None;self.audio_done_at=None
        if not hasattr(self,'said'):self.said=set()
        self.said.add(key);self.tail=.05 if brief else AUDIO_TAIL
        text=text_override if text_override is not None else (engine.decision_narration(lesson,p) if lesson else '')
        if not text.strip():return
        try:
            self.audio_dir=tempfile.TemporaryDirectory(prefix='excam-voice-')
            script=Path(self.audio_dir.name)/'sentence.txt'
            # Trailing silence (spoken_script) keeps the last words from being cut.
            script.write_text(spoken_script(text,200 if brief else 600),encoding='utf8')
            self.voice_cmd=['-r',str(voice_rate(speed)),'-f',str(script)]
            self.voice_used=mac_voice()
            self.speech=subprocess.Popen(['/usr/bin/say']+(['-v',self.voice_used] if self.voice_used else [])+self.voice_cmd,
                                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            # Spoken straight to the speakers: one process that ends when the
            # sentence ends. Before 2026-12-10 it was rendered to a file and
            # played with afplay, and a learner heard only "Hi" before the
            # player moved on; speaking directly removes the file step.
            self.audio_phase='play'
        except OSError as exc:self.audio_error=str(exc)
    def voice_active(self):
        # Read-only status for draw handlers; only the timer advances audio.
        return self.audio_phase in ('render','play') and self.speech is not None and (self.audio_phase=='render' or self.speech.poll() is None)
    def voice_pending(self):
        if self.audio_phase=='failed':return False
        if not self.speech:return False
        code=self.speech.poll()
        if code is None:return True
        if code!=0 and getattr(self,'voice_used',None):
            # The chosen voice failed (removed, not fully downloaded): the system voice, once.
            _VOICE[:]=[None];self.voice_used=None
            try:
                self.speech=subprocess.Popen(['/usr/bin/say']+self.voice_cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                return True
            except OSError:pass
        if code!=0:
            self.audio_error='Narration '+str(self.audio_phase)+' failed (exit '+str(code)+')'
            self.audio_phase='failed';return False
        # Let the audio device finish the tail before anything moves on.
        now=time.monotonic()
        if getattr(self,'audio_done_at',None) is None:self.audio_done_at=now
        return now-self.audio_done_at<getattr(self,'tail',AUDIO_TAIL)
    def focus_pending(self):
        return self.focus_to is not None

    def request_focus(self,key,center,distance,normal,area,force=False):
        """Smoothly frame a referent once per key, only when the learner is idle.

        Only the viewport's RegionView3D is changed (view, not model data):
        no object, mode, selection, tool or Undo entry is touched."""
        if key==self.focus_key and not force:return
        self.focus_key=key
        now=time.monotonic()
        view=area.spaces.active.region_3d
        rot=view.view_rotation.copy()
        if view.view_perspective=='PERSP':
            eye=camera.eye_direction(normal,tuple(rot@Vector((0,0,1))))
            rot=looking_from(eye) or rot
        # Remember the teacher's framing so the learner can return to it later.
        self.view_goal=(Vector(center),float(distance),rot)
        if not force and not camera.may_refocus(now,self.learner_input_at):return
        self.go_to(self.view_goal,area)

    def go_to(self,goal,area):
        snapping.open_view(area.spaces.active)          # a view that was cut open for an outline: whole again
        view=area.spaces.active.region_3d
        self.focus_from=(view.view_location.copy(),float(view.view_distance),view.view_rotation.copy())
        self.focus_to=(_shifted_centre(goal,area,view),goal[1],goal[2].copy())
        self.focus_time=time.monotonic();self.focus_area=area.as_pointer();self.focus_last=None

    def go_round(self,goal,area):
        """Once round the finished model, until the learner clicks or turns the view. Only the view moves."""
        self.round=(goal,area.as_pointer(),time.monotonic(),None)

    def step_round(self):
        if self.round is None:return
        goal,area,since,last=self.round;found=self.target(self.window_id,area) if self.window_id else None
        if not found:self.round=None;return
        view=found[1].spaces.active.region_3d;now=time.monotonic()-since
        if last and ((view.view_location-last[0]).length>1e-4 or last[1].rotation_difference(view.view_rotation).angle>1e-3):
            self.round=None;return                 # the learner turned it: theirs
        turned=Quaternion((0,0,1),camera.round_angle(now))@goal[2]
        view.view_location=_shifted_centre((goal[0],goal[1],turned),found[1],view);view.view_rotation=turned
        self.round=None if now>=camera.ROUND_SECONDS else (goal,area,since,(view.view_location.copy(),view.view_rotation.copy()))
        found[1].tag_redraw()

    def looking_at(self,area):
        """(centre, distance) of the learner's view, as if no panel took a part of it. Only reads the view."""
        view=area.spaces.active.region_3d;at=snapping.centre(area.spaces.active)
        moved=_shifted_centre((at,float(view.view_distance),view.view_rotation),area,view)-at
        return tuple(at-moved),float(view.view_distance)

    def turned_round(self,area):
        """The learner only turned the view since the teacher last placed it: no pan, no jump. Only reads the view."""
        if self.settled is None or self.focus_to is not None:return False
        view=area.spaces.active.region_3d;at,rot=self.settled
        return (view.view_location-at).length<1e-4 and rot.rotation_difference(view.view_rotation).angle>.05

    def view_away(self,area):
        """The learner looks from somewhere else than the teacher's framing. Only reads the view."""
        if self.view_goal is None or self.focus_to is not None:return False
        view=area.spaces.active.region_3d;centre,distance,rot=self.view_goal
        return camera.looks_elsewhere(rot.rotation_difference(view.view_rotation).angle,
            (snapping.centre(area.spaces.active)-_shifted_centre(self.view_goal,area,view)).length,float(view.view_distance),distance)

    def step_focus(self):
        if self.focus_to is None:return
        found=self.target(self.window_id,self.focus_area) if self.window_id else None
        if not found:self.focus_to=None;return
        view=found[1].spaces.active.region_3d
        if self.focus_last is not None:
            loc,dist,rot=self.focus_last
            # The learner moved the view meanwhile: give it back immediately.
            if (view.view_location-loc).length>1e-4 or abs(view.view_distance-dist)>1e-4 or rot.rotation_difference(view.view_rotation).angle>1e-3:
                self.focus_to=None;return
        t=camera.ease((time.monotonic()-self.focus_time)/camera.FOCUS_SECONDS)
        (l0,d0,r0),(l1,d1,r1)=self.focus_from,self.focus_to
        view.view_location=l0.lerp(l1,t)
        view.view_distance=d0+(d1-d0)*t
        view.view_rotation=r0.slerp(r1,t)
        self.focus_last=(view.view_location.copy(),float(view.view_distance),view.view_rotation.copy())
        found[1].tag_redraw()
        if t>=1.:self.focus_to=None;self.settled=(view.view_location.copy(),view.view_rotation.copy())

    def gesture_duration(self):
        key=getattr(self,'gesture_key',None)
        if not key:return .85
        late=tool_after_select(getattr(self,'step_dict',None) or {})
        if key[1]=='TOOL':return (0. if late else 1.4)+(.9 if key==self.mode_switch_key else 0.) or .2
        if key[1]=='SELECT':return .85+(.7 if key==self.select_switch_key else 0.)+(1.4 if late else 0.)
        return .85

    def gesture_progress(self):
        frozen=getattr(self,'gesture_frozen',None)   # the hand waits for the learner (action hold)
        if frozen is not None:return min(1.,max(0.,frozen/self.gesture_duration()))
        return min(1.,max(0.,(time.monotonic()-getattr(self,'gesture_since',0.))/self.gesture_duration()))

    def leave(self):
        self.stop_voice()
        # This reference owns no Blender scene, object, mesh, selection or Undo state.
        self.__init__()

    def _place(self,lesson_bounds,area):
        """Tracing paper (user-approved 2026-12-05): the teacher is drawn on the
        learner's own model, at its origin, semi-transparent. Reads only."""
        lo,hi=lesson_bounds
        span=max(1.,max(hi[i]-lo[i] for i in range(3)))
        self.offset=learner_origin(self.scene,self.offset,self.world)
        if not self.did_frame and bpy.context.mode=='OBJECT':
            view=area.spaces.active.region_3d
            view.view_location=tuple((lo[i]+hi[i])/2+self.offset[i] for i in range(3))
            view.view_distance=max(view.view_distance,span*2.2)
        self.did_frame=True

    def _display(self,frame,key,bounds,area):
        if not self.did_frame:self._place(bounds,area)
        self.frame=frame

    def bounds(self,lesson):
        frames=[s['frames'][j] for s in lesson['steps'] for j in (0,-1)]
        return ([min(v[i] for f in frames for v in f['vertices']) for i in range(3)],
                [max(v[i] for f in frames for v in f['vertices']) for i in range(3)])

    def overview(self,lesson,window_id,area_id):
        win,area,region=self.enter(window_id,area_id)
        frame=lesson['steps'][-1]['frames'][-1]
        if not hasattr(self,'lesson_bounds'):self.lesson_bounds=self.bounds(lesson)
        self._display(frame,('overview',),self.lesson_bounds,area)
        self.step=-1
        self.teacher_mode='OBJECT'
        area.tag_redraw()
        return {'index':-1,'stage':'OVERVIEW','step':{'frames':[frame]}}

    def update(self,p,window_id,area_id):
        win,area,region=self.enter(window_id,area_id)
        step=p['step'];self.step=p['index'];self.step_dict=step
        key=(p['index'],p['stage'])
        if key!=self.gesture_key:
            self.gesture_key=key;self.gesture_since=time.monotonic()
            # Demonstrate Blender's own mode and select-mode switches once.
            want='OBJECT' if step.get('mode')=='OBJECT' else 'EDIT'    # whole parts in Object Mode (projects, 2026-12-16)
            # Another part's Edit Mode (design stages, 2026-12-18): back to Object Mode, click it, Edit Mode again.
            other=want=='EDIT' and step.get('part_switch') is not None and p['stage']=='TOOL'
            if self.teacher_mode!=want or other:
                self.teacher_mode=want;self.mode_switch_key=(p['index'],'TOOL') if p['stage']=='TOOL' else None
            wanted='VERT' if camera.is_line(step['frames'][0]) else blender_look.select_mode(step.get('select')) if want=='EDIT' and step.get('mode')!='EDIT_CURVE' else self.select_mode
            if p['stage']=='SELECT' and wanted!=self.select_mode and step['operator'] not in blender_look.HOVER_OPERATORS:
                self.prev_select_mode=self.select_mode
                self.select_mode=wanted;self.select_switch_key=key
        self.tool_id=TOOL_IDS.get(step['operator'])
        # The learner owns the real active tool; nothing sets it. Never inject input.
        sample=p['sample']
        frame=step['frames'][sample]
        if p['stage']=='OPERATE':      # Scale/Move: one axis after another, as the learner does it
            t=max(0.,min(1.,(p['fraction']-.32)/(.79-.32)))
            if step.get('hide') or step.get('show'):        # the part moves once the one in its way is hidden
                t=hiding.own_time(step,t,len(op_actions.sub_actions(step)));frame=step['frames'][round(t*(len(step['frames'])-1))]
            if step['operator']==outline_drawing.OPERATOR:
                subs=op_actions.sub_actions(step);i,own=op_actions.part_of(subs,t);frame=outline_drawing.frame(step,subs[i]['key'],0. if p.get('asked') else own)      # asked: the learner draws it, on empty ground
            else:frame=op_actions.copy_frame(step,t) or op_actions.axis_frame(step,t,blender_look) or frame
        if not hasattr(self,'lesson_bounds'):
            vs=[v for f in step['frames'] for v in f['vertices']]
            self.lesson_bounds=([min(v[i] for v in vs) for i in range(3)],
                                [max(v[i] for v in vs) for i in range(3)])
        self._display(frame,(p['index'],sample),self.lesson_bounds,area)
        area.tag_redraw()
