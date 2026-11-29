"""Protected teacher reference in the learner viewport. Native operation samples are compiled in an isolated Blender process. The foreground renderer owns no Blender model data."""
import bpy
import sys
import subprocess
import tempfile
from pathlib import Path
from mathutils import Vector
import time
from . import engine

TOOL_IDS={
    'mesh.extrude_region_move':'builtin.extrude_region',
    'mesh.bevel':'builtin.bevel',
    'mesh.inset':'builtin.inset_faces',
    'transform.translate':'builtin.move',
    'transform.rotate':'builtin.rotate',
    'transform.resize':'builtin.scale',
}
class Teacher:
    def __init__(self):
        self.scene=None;self.original=None;self.object=None
        self.step=None;self.applied=False;self.tool_active=False
        self.window_id=None;self.area_id=None
        self.last_fraction=-1;self.view=None
        self.speech=None;self.spoken=None;self.manual=False
        self.audio_dir=None;self.audio_file=None;self.audio_phase=None;self.audio_error=None
        self.focus_key=None;self.focus_from=None;self.focus_to=None;self.focus_time=0
        self.tool_id=None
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
        if self.scene is not None and win.scene!=self.scene:
            raise RuntimeError('Return to the scene containing the tutorial.')
        if self.scene is None:
            self.scene=win.scene;self.window_id=window_id;self.area_id=area_id
            self.offset=Vector((0,0,0));self.display_key=None
            self.frame=None;self.did_frame=False;self.gesture_key=None;self.gesture_since=0.
        return target
    def stop_voice(self):
        if self.speech and self.speech.poll() is None:
            self.speech.terminate()
        self.speech=None;self.spoken=None;self.audio_phase=None
        if self.audio_dir:
            self.audio_dir.cleanup();self.audio_dir=None
        self.audio_file=None
    def narrate(self,p,speed=1,lesson=None,text_override=None):
        if sys.platform!='darwin':return
        key=(p['index'],p['stage'])
        if key==self.spoken:return
        # Never interrupt an unfinished sentence on an automatic transition.
        if self.voice_pending():raise RuntimeError('Narration transition attempted before audio ended')
        self.stop_voice();self.spoken=key;self.audio_error=None
        text=text_override if text_override is not None else (engine.decision_narration(lesson,p) if lesson else '')
        if not text.strip():return
        try:
            self.audio_dir=tempfile.TemporaryDirectory(prefix='excam-voice-')
            self.audio_file=Path(self.audio_dir.name)/'sentence.aiff'
            script=Path(self.audio_dir.name)/'sentence.txt'
            script.write_text(text,encoding='utf8')
            self.speech=subprocess.Popen(['/usr/bin/say','-r',str(int(165*max(.5,min(2,speed)))),
                                         '-f',str(script),'-o',str(self.audio_file)],
                                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.audio_phase='render'
        except OSError as exc:self.audio_error=str(exc)
    def voice_active(self):
        # Read-only status for draw handlers; only the timer advances audio.
        return self.audio_phase in ('render','play') and self.speech is not None and (self.audio_phase=='render' or self.speech.poll() is None)
    def voice_pending(self):
        if self.audio_phase=='failed':return False
        if not self.speech:return False
        code=self.speech.poll()
        if code is None:return True
        if code!=0:
            self.audio_error='Narration '+str(self.audio_phase)+' failed (exit '+str(code)+')'
            self.audio_phase='failed';return False
        if self.audio_phase=='render':
            try:
                if not self.audio_file.is_file() or self.audio_file.stat().st_size<100:raise OSError('Empty speech file')
                self.speech=subprocess.Popen(['/usr/bin/afplay',str(self.audio_file)],
                                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                self.audio_phase='play'
                return True
            except OSError as exc:
                self.audio_error=str(exc);self.audio_phase='failed';return False
        return False
    def focus_pending(self):
        return False

    def gesture_progress(self):
        return min(1.,max(0.,(time.monotonic()-getattr(self,'gesture_since',0.))/.85))

    def leave(self):
        self.stop_voice()
        # This reference owns no Blender scene, object, mesh, selection or Undo state.
        self.__init__()

    def _place(self,lesson_bounds,area):
        lo,hi=lesson_bounds
        span=max(1.,max(hi[i]-lo[i] for i in range(3)))
        right=0.;left=0.
        for obj in self.scene.objects:
            if obj.type!='MESH':continue
            try:
                xs=[(obj.matrix_world @ Vector(v)).x for v in obj.bound_box]
                right=max(right,max(xs));left=min(left,min(xs))
            except (ReferenceError,ValueError):pass
        self.offset=Vector((right-lo[0]+span*.65,0,0))
        if not self.did_frame and bpy.context.mode=='OBJECT':
            view=area.spaces.active.region_3d
            end=hi[0]+self.offset.x
            view.view_location=((left+end)/2,(lo[1]+hi[1])/2,(lo[2]+hi[2])/2)
            view.view_distance=max(view.view_distance,(end-left)*1.65,span*2.8)
        self.did_frame=True

    def _display(self,frame,key,bounds,area):
        if not self.did_frame:self._place(bounds,area)
        self.display_key=key;self.frame=frame

    def bounds(self,lesson):
        frames=[s['frames'][j] for s in lesson['steps'] for j in (0,-1)]
        return ([min(v[i] for f in frames for v in f['vertices']) for i in range(3)],
                [max(v[i] for f in frames for v in f['vertices']) for i in range(3)])

    def overview(self,lesson,window_id,area_id):
        win,area,region=self.enter(window_id,area_id)
        frame=lesson['steps'][-1]['frames'][-1]
        if not hasattr(self,'lesson_bounds'):self.lesson_bounds=self.bounds(lesson)
        self._display(frame,('overview',),self.lesson_bounds,area)
        self.step=-1;self.applied=True;self.tool_active=False
        area.tag_redraw()
        return {'index':-1,'stage':'OVERVIEW','step':{'frames':[frame]}}

    def update(self,p,window_id,area_id,allow_tool=True,focus_override=None):
        win,area,region=self.enter(window_id,area_id)
        step=p['step'];self.step=p['index']
        key=(p['index'],p['stage'])
        if key!=self.gesture_key:
            self.gesture_key=key;self.gesture_since=time.monotonic()
        self.tool_id=TOOL_IDS.get(step['operator'])
        # The learner owns the real active tool. Never switch it or inject input.
        self.tool_active=False
        self.applied=p['fraction']>=.79
        sample=p['sample']
        frame=step['frames'][sample]
        if not hasattr(self,'lesson_bounds'):
            vs=[v for f in step['frames'] for v in f['vertices']]
            self.lesson_bounds=([min(v[i] for v in vs) for i in range(3)],
                                [max(v[i] for v in vs) for i in range(3)])
        self._display(frame,(p['index'],sample),self.lesson_bounds,area)
        self.last_fraction=p['fraction']
        area.tag_redraw()
