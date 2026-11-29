"""Live native teacher. Watch uses a separate Blender scene, never the learner's mesh.

The compiled first frame is a seek checkpoint only. Each demonstrated operation
is executed once through the original Blender operator in the visible Edit Mode.
"""
import bpy
import sys
import subprocess
import tempfile
from pathlib import Path
from mathutils import Vector
import time
from . import engine
from . import native_compiler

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
        if self.scene and win.scene==self.scene:return target
        if self.scene:self.leave()
        with bpy.context.temp_override(window=win,area=area,region=region):
            if bpy.context.mode!='OBJECT':
                raise RuntimeError('Exit Edit Mode before opening the demonstration.')
        self.original=win.scene
        self.window_id=window_id;self.area_id=area_id
        self.scene=bpy.data.scenes.new('exCAMple | Teacher demonstration')
        view=area.spaces.active.region_3d
        self.view=(view.view_location.copy(),view.view_distance,view.view_rotation.copy(),view.view_perspective,
                   area.spaces.active.show_region_toolbar)
        win.scene=self.scene
        area.spaces.active.show_region_toolbar=True
        view.view_location=(0,0,1)
        view.view_distance=9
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
    def update_focus(self,p,area,focus_override=None):
        """Smooth geometry-aware framing; no camera jumps during explanations."""
        view=area.spaces.active.region_3d
        key=(p['index'],focus_override or p['stage'],self.applied)
        frame=p['step']['frames'][-1 if self.applied else 0]
        if key!=self.focus_key:
            self.focus_key=key
            vertices=[Vector(v) for v in frame['vertices']]
            low=Vector(tuple(min(v[i] for v in vertices) for i in range(3)))
            high=Vector(tuple(max(v[i] for v in vertices) for i in range(3)))
            span=max(1.,(high-low).length)
            overall=(low+high)/2
            selected=Vector(engine.selected_centroid(frame))
            teaching=p['step'].get('teaching',{})
            if focus_override in ('overview','tool') or (not focus_override and (p['stage'] in ('TOOL','WHY') or teaching.get('focus')=='overview')):
                center=overall;distance=span*1.9
            elif focus_override=='none':
                self.focus_to=None;return
            else:
                center=selected;distance=max(span*1.1,1.5)
            self.focus_from=(view.view_location.copy(),view.view_distance)
            self.focus_to=(center,distance)
            self.focus_time=time.monotonic()
        if self.focus_to:
            t=min(1.,max(0.,(time.monotonic()-self.focus_time)/.65))
            t=t*t*(3-2*t)
            view.view_location=self.focus_from[0].lerp(self.focus_to[0],t)
            view.view_distance=self.focus_from[1]*(1-t)+self.focus_to[1]*t
            if t>=1:self.focus_to=None
    def focus_pending(self):
        return self.focus_to is not None and time.monotonic()-self.focus_time<.65
    def leave(self):
        self.stop_voice()
        if not self.scene:return
        target=self.target(self.window_id,self.area_id)
        scene=self.scene;obj=self.object
        if target:
            win,area,region=target
            if win.scene==scene:
                with bpy.context.temp_override(window=win,area=area,region=region):
                    if bpy.context.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
                win.scene=self.original
                if self.view:
                    v=area.spaces.active.region_3d
                    v.view_location,v.view_distance,v.view_rotation,v.view_perspective=self.view[:4]
                    area.spaces.active.show_region_toolbar=self.view[4]
        # Never delete user-created objects. Keep the scene if they added any.
        if not any(w.scene==scene for w in bpy.context.window_manager.windows):
            if obj and obj.name in bpy.data.objects:
                if len(scene.objects)==1 and not self.manual:
                    mesh=obj.data
                    bpy.data.objects.remove(obj,do_unlink=True)
                    if mesh.users==0:bpy.data.meshes.remove(mesh)
            if not scene.objects:bpy.data.scenes.remove(scene)
        self.__init__()
    def _checkpoint(self,frame):
        obj=self.object
        if obj and obj.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        mesh=bpy.data.meshes.new('Teacher checkpoint')
        mesh.from_pydata(frame['vertices'],[],frame['faces']);mesh.update()
        if obj is None:
            obj=bpy.data.objects.new('Teacher | Native modeling',mesh)
            self.scene.collection.objects.link(obj);self.object=obj
        else:
            old=obj.data;obj.data=mesh
            if old.users==0:bpy.data.meshes.remove(old)
        for other in bpy.context.selected_objects:other.select_set(False)
        obj.select_set(True);bpy.context.view_layer.objects.active=obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
    def overview(self,lesson,window_id,area_id):
        """Show the completed reconstruction in the real teacher scene before teaching."""
        win,area,region=self.enter(window_id,area_id)
        frame=lesson['steps'][-1]['frames'][-1]
        p={'index':-1,'stage':'OVERVIEW','step':{'frames':[frame]}}
        with bpy.context.temp_override(window=win,area=area,region=region):
            if self.step!=-1:
                self._checkpoint(frame)
                bpy.ops.object.mode_set(mode='OBJECT')
                self.step=-1;self.applied=True;self.tool_active=False
                self.last_fraction=-1;self.focus_key=None
            self.update_focus(p,area,'overview')
        area.tag_redraw()
        return p

    def update(self,p,window_id,area_id,allow_tool=True,focus_override=None):
        win,area,region=self.enter(window_id,area_id)
        with bpy.context.temp_override(window=win,area=area,region=region):
            step=p['step'];fraction=p['fraction']
            reset=self.step!=p['index'] or fraction<self.last_fraction-.001
            if reset:
                self._checkpoint(step['frames'][0])
                self.step=p['index'];self.applied=False;self.tool_active=False
                self.selected=False;self.tool_attempted=False
            if allow_tool and not self.tool_attempted:
                self.tool_attempted=True
                # Set the real active workspace tool, highlighting its native toolbar button.
                ident=TOOL_IDS.get(step['operator'])
                self.tool_id=ident
                if ident:
                    try:
                        result=bpy.ops.wm.tool_set_by_id(name=ident,space_type='VIEW_3D')
                        active=bpy.context.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
                        self.tool_active='FINISHED' in result and bool(active and active.idname==ident)
                    except Exception:self.tool_active=False
            if allow_tool and fraction>=.16 and not self.selected:
                if step['operator']=='mesh.intersect_boolean':native_compiler._prepare_boolean(step['args'])
                else:native_compiler._select(self.object,step['select'])
                self.selected=True
            if allow_tool and fraction>=.55 and not self.applied:
                if self.object.mode!='EDIT':raise RuntimeError('Teacher demonstration is not in Edit Mode.')
                if step['operator']=='mesh.intersect_boolean':native_compiler._execute_boolean(step['args'])
                else:native_compiler._apply_builtin(step['operator'],step['args'],1.)
                self.applied=True
            self.last_fraction=fraction
            self.update_focus(p,area,focus_override)
        area.tag_redraw()
