"""Live native teacher. Watch uses a separate Blender scene, never the learner's mesh.

The compiled first frame is a seek checkpoint only. Each demonstrated operation
is executed once through the original Blender operator in the visible Edit Mode.
"""
import bpy
import sys
import subprocess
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
                raise RuntimeError('Exit Edit Mode before starting Watch. Follow leaves your scene unchanged.')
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
        if self.speech and self.speech.poll() is None:self.speech.terminate()
        self.speech=None;self.spoken=None
    def narrate(self,p,speed=1):
        if sys.platform!='darwin':return
        key=(p['index'],p['stage'])
        if key==self.spoken:return
        self.stop_voice();self.spoken=key
        step=p['step'];stage=p['stage']
        text={'TOOL':step.get('tool_why') or step.get('why',''),
              'SELECT':step.get('selection_why') or 'Select the '+step.get('select','geometry').replace('_',' '),
              'OPERATE':step.get('how') or step.get('tool','Execute the operation'),
              'PARAMETER':'Set the parameters as shown.',
              'WHY':step.get('why','')}[stage]
        if text:
            try:self.speech=subprocess.Popen(['/usr/bin/say','-r',str(int(175*max(.5,min(2,speed)))),'--',text],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except OSError:pass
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
    def update(self,p,window_id,area_id):
        win,area,region=self.enter(window_id,area_id)
        with bpy.context.temp_override(window=win,area=area,region=region):
            step=p['step'];fraction=p['fraction']
            reset=self.step!=p['index'] or fraction<self.last_fraction-.001
            if reset:
                self._checkpoint(step['frames'][0])
                self.step=p['index'];self.applied=False;self.tool_active=False
                self.selected=False
                # Set the real active workspace tool, highlighting its native toolbar button.
                ident=TOOL_IDS.get(step['operator'])
                if ident:
                    try:
                        result=bpy.ops.wm.tool_set_by_id(name=ident,space_type='VIEW_3D')
                        active=bpy.context.workspace.tools.from_space_view3d_mode('EDIT_MESH',create=False)
                        self.tool_active='FINISHED' in result and bool(active and active.idname==ident)
                    except Exception:self.tool_active=False
            if fraction>=.16 and not self.selected:
                if step['operator']=='mesh.intersect_boolean':native_compiler._prepare_boolean(step['args'])
                else:native_compiler._select(self.object,step['select'])
                self.selected=True
            if fraction>=.55 and not self.applied:
                if self.object.mode!='EDIT':raise RuntimeError('Teacher demonstration is not in Edit Mode.')
                if step['operator']=='mesh.intersect_boolean':native_compiler._execute_boolean(step['args'])
                else:native_compiler._apply_builtin(step['operator'],step['args'],1.)
                self.applied=True
            self.last_fraction=fraction
        area.tag_redraw()
