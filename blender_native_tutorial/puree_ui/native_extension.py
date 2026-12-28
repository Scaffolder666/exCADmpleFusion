"""The first screen: open a lesson, or one opened before (user decision 2026-12-28)."""
import bpy
import sys
import subprocess
from importlib import import_module
from pathlib import Path
from . import native_tutorial as backend, studio_store
from .native_tutorial.tutorial.loader import is_lesson_file
bl_info={'name':'EXCAMPLE Native','version':(1,16,1),'blender':(4,2,0),'category':'3D View'}
_picker=None
_notice=''

def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type=='VIEW_3D':area.tag_redraw()

def _open_file(path,context=None):
    """A lesson exported by the Studio goes among the learner's lessons and opens."""
    p=Path(path).expanduser().resolve()
    if not p.is_file():raise ValueError('File not found: '+p.name)
    if p.suffix.lower()!='.json' or not is_lesson_file(p):raise ValueError('Not a lesson. Lesson files end in .lesson.json')
    entry=studio_store.add_file(p)
    if context and context.window and context.area:where=context.window.as_pointer(),context.area.as_pointer()
    else:where=backend.S.get('window_id'),backend.S.get('area_id')
    _on_ready(entry['id'],*where)

def _poll_picker():
    global _picker,_notice
    if not _picker:return None
    if _picker.poll() is None:return .2
    proc,_picker=_picker,None
    output,err=proc.communicate()
    try:
        if proc.returncode==0:_notice='';_open_file(output.strip())
        elif '(-128)' not in err:_notice='Could not open the file window. Drop the lesson here.'
    except Exception as exc:_notice=str(exc)
    _redraw()
    return None

class EXCAM_OT_choose(bpy.types.Operator):
    bl_idname='view3d.excam_choose'
    bl_label='Open a lesson'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*.json',options={'HIDDEN'})
    def invoke(self,context,event):
        global _picker,_notice
        if _picker:return {'CANCELLED'}
        if sys.platform=='darwin':
            # macOS chooser in a separate process, never Blender's crashing file browser.
            try:
                _picker=subprocess.Popen(['/usr/bin/osascript','-e','POSIX path of (choose file with prompt "Open a lesson (.lesson.json)")'],
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                _notice=''
                bpy.app.timers.register(_poll_picker,first_interval=.2)
                return {'FINISHED'}
            except Exception as exc:
                self.report({'ERROR'},str(exc));return {'CANCELLED'}
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        global _notice
        _notice=''
        try:_open_file(self.filepath);return {'FINISHED'}
        except Exception as exc:_notice=str(exc);_redraw();return {'CANCELLED'}

class EXCAM_OT_drop(bpy.types.Operator):
    bl_idname='view3d.excam_drop'
    bl_label='Open a lesson'
    directory:bpy.props.StringProperty(subtype='DIR_PATH',options={'SKIP_SAVE'})
    files:bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement,options={'SKIP_SAVE'})
    def execute(self,context):
        global _notice
        _notice=''
        try:_open_file(Path(self.directory)/self.files[0].name,context);return {'FINISHED'}
        except Exception as exc:_notice=str(exc);_redraw();return {'CANCELLED'}
    def invoke(self,context,event):return self.execute(context)

class EXCAM_FH_drop(bpy.types.FileHandler):
    bl_idname='EXCAM_FH_drop'
    bl_label='Open an EXCAMPLE lesson'
    bl_import_operator='view3d.excam_drop'
    bl_file_extensions='.json'
    @classmethod
    def poll_drop(cls,context):return bool(context.area and context.area.type=='VIEW_3D' and (not backend.S['hud_open'] or backend.S.get('studio_mode')))

def _open_player(context,ident):
    global _notice
    _notice=''
    entry=studio_store.get(ident)
    if not entry or entry['status']!='ready' or not entry.get('lesson'):raise ValueError('Tutorial is not ready.')
    if backend.S['worker'] is not None:raise RuntimeError('Wait for the current tutorial to finish loading.')
    backend.load_lesson(entry['lesson'])
    backend.TEACHER.leave()
    # The player's own module holds TOUR; the root package is a lazy facade, so
    # assigning backend.TOUR would only shadow it there (seen Next stops lost).
    runtime=import_module('.tutorial.runtime.blender_adapter',backend.__name__)
    runtime.TOUR=runtime.guidance.Tour(studio_store.guide_seen(ident))
    backend.S['guide_save']=lambda key:studio_store.guide_ack(ident,key)
    backend.S['steps_done']=set(studio_store.progress(ident))      # where the learner was last time
    backend.S['progress_save']=lambda steps:studio_store.save_progress(ident,steps)
    backend.S['studio_mode']=False
    backend.S['studio_player']=True
    backend.S['overview_active']=True;backend.S['overview_hold']=None
    backend.S['teaching_beat']=None;backend.S['callout_button']=None
    if backend.S['hud_open'] and backend._hud_target(context):
        backend.S['hud'].scroll=0;backend.S['hud'].last_active=None
        backend.S['visible']=True
        if backend.S['lesson'] is None and backend.S['worker'] is None:
            backend.S['autoplay']=False
            backend._begin_compile()
    else:
        backend.S['hud_open']=False;backend.S['hud_token']+=1
        result=bpy.ops.view3d.excad_native_floating_player('EXEC_DEFAULT')
        if 'CANCELLED' in result:raise RuntimeError('Could not open player.')
    if context.area and context.area.type=='VIEW_3D':
        context.area.spaces.active.show_region_ui=False
    backend._play()
    backend._redraw()


def _on_ready(ident,window_id,area_id):
    global _notice
    try:
        for win in bpy.context.window_manager.windows:
            if win.as_pointer()!=window_id:continue
            for area in win.screen.areas:
                if area.as_pointer()!=area_id or area.type!='VIEW_3D':continue
                region=next((r for r in area.regions if r.type=='WINDOW'),None)
                if not region:continue
                with bpy.context.temp_override(window=win,area=area,region=region):
                    _open_player(bpy.context,ident)
                return
        _notice='The lesson is here now. Click it to open.'
    except Exception as exc:_notice=str(exc)
    _redraw()

class EXCAM_OT_play(bpy.types.Operator):
    bl_idname='view3d.excam_play'
    bl_label='Open Tutorial'
    entry_id:bpy.props.StringProperty(options={'SKIP_SAVE'})
    def execute(self,context):
        try:_open_player(context,self.entry_id);return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}

def _studio_state():
    return {'studio':True,'busy':bool(_picker),'status':_notice,
            'entries':[{'id':e['id'],'title':e['title'],'lesson':e['lesson']} for e in studio_store.entries()
                       if e.get('status')=='ready' and e.get('lesson')]}

def _studio_action(context,area,region,action,value):
    global _notice
    try:
        with context.temp_override(area=area,region=region):
            if action=='STUDIO_OPEN':bpy.ops.view3d.excam_choose('INVOKE_DEFAULT')
            elif action=='STUDIO_PLAY':_open_player(bpy.context,value)
    except Exception as exc:_notice=str(exc)
    _redraw()

class EXCAM_OT_studio(bpy.types.Operator):
    bl_idname='view3d.excam_open_studio'
    bl_label='EXCAMPLE: Lessons'
    def execute(self,context):
        try:
            backend.TEACHER.leave()
            backend.S['studio_mode']=True
            backend.S['studio_player']=True
            backend.S['studio_state']=_studio_state
            backend.S['studio_action']=_studio_action
            backend.S['playing']=False;backend.S['autoplay']=False;backend.S['visible']=False
            result=bpy.ops.view3d.excad_native_floating_player('EXEC_DEFAULT')
            if 'CANCELLED' in result:return {'CANCELLED'}
            context.area.spaces.active.show_region_ui=False
            return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}

class EXCAM_PT_studio(bpy.types.Panel):
    bl_idname='EXCAM_PT_native_studio'
    bl_label='EXCAMPLE'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='EXCAMPLE'
    def draw(self,context):
        self.layout.operator('view3d.excam_open_studio',text='Lessons',icon='FILE_FOLDER')

CLASSES=(EXCAM_OT_choose,EXCAM_OT_drop,EXCAM_FH_drop,EXCAM_OT_play,EXCAM_OT_studio,EXCAM_PT_studio)
def register():
    backend.register(include_panel=False)
    backend.S['studio_state']=_studio_state
    backend.S['studio_action']=_studio_action
    for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
    global _picker
    if _picker:
        _picker.terminate();_picker=None
    if bpy.app.timers.is_registered(_poll_picker):bpy.app.timers.unregister(_poll_picker)
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    backend.unregister()
    backend.S.pop('studio_state',None);backend.S.pop('studio_action',None)
