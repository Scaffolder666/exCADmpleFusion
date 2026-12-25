"""Minimal Blender-native Studio: choose STEP, optional context, upload, or play."""
import bpy
import sys
import subprocess
import json
from importlib import import_module
from pathlib import Path
from . import native_tutorial as backend, studio_store, studio_jobs, model_readers
from .native_tutorial.tutorial.loader import is_lesson_file
bl_info={'name':'EXCAMPLE Native','version':(1,16,1),'blender':(4,2,0),'category':'3D View'}
_picker=None
_current_job=None
_notice=''

def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type=='VIEW_3D':area.tag_redraw()

def _validate_path(path,kind):
    p=Path(path).expanduser().resolve()
    if not p.is_file():raise ValueError('File not found: '+p.name)
    if kind=='MODEL':
        if p.suffix.lower()=='.json':raise ValueError('This JSON file is not an exported lesson. Export it in the Studio (*.lesson.json).')
        model_readers.check_upload(p)   # plain-language error, e.g. 'export STEP from Fusion'
        return str(p)
    if p.suffix.lower() not in ('.txt','.json'):
        raise ValueError('Choose a context file (.txt / .json)')
    if kind=='CONTEXT' and p.stat().st_size>100_000:raise ValueError('Context file exceeds 100 KB')
    return str(p)

def _open_exported(path,context=None):
    """A lesson exported by the Studio needs no building: it goes into the library and opens."""
    p=Path(path).expanduser().resolve()
    if not p.is_file() or not is_lesson_file(p):return False
    entry=studio_store.add_file(p)
    if context and context.window and context.area:where=context.window.as_pointer(),context.area.as_pointer()
    else:where=backend.S.get('window_id'),backend.S.get('area_id')
    _on_ready(entry['id'],*where)
    return True

def _set_path(wm,kind,path,context=None):
    if _open_exported(path,context):return
    value=_validate_path(path,kind)
    if kind=='MODEL':wm.excam_model_path=value
    else:wm.excam_context_path=value

def _poll_picker():
    global _picker,_notice
    if not _picker:return None
    proc,kind=_picker
    if proc.poll() is None:return .2
    _picker=None
    output,err=proc.communicate()
    try:
        if proc.returncode==0:_notice='';_set_path(bpy.context.window_manager,kind,output.strip())
        elif '(-128)' not in err:_notice='File selection failed. Drop the file into the viewport instead.'
    except Exception as exc:_notice=str(exc)
    _redraw()
    return None

class EXCAM_OT_choose(bpy.types.Operator):
    bl_idname='view3d.excam_choose'
    bl_label='Load file'
    kind:bpy.props.EnumProperty(items=[('MODEL','STEP Model',''),('CONTEXT','Context','')])
    filepath:bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob:bpy.props.StringProperty(default='*',options={'HIDDEN'})
    def invoke(self,context,event):
        global _picker,_notice
        if _picker:return {'CANCELLED'}
        if sys.platform=='darwin':
            # macOS chooser in a separate process, never Blender's crashing file browser.
            prompt='Choose a model: STEP, IGES, FreeCAD (.FCStd), Blender (.blend) or an exported lesson (.lesson.json)' if self.kind=='MODEL' else 'Choose optional TXT or JSON context'
            try:
                proc=subprocess.Popen(['/usr/bin/osascript','-e','POSIX path of (choose file with prompt "'+prompt+'")'],
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                _picker=(proc,self.kind);_notice=''
                bpy.app.timers.register(_poll_picker,first_interval=.2)
                return {'FINISHED'}
            except Exception as exc:
                self.report({'ERROR'},str(exc));return {'CANCELLED'}
        self.filter_glob='*.step;*.stp;*.igs;*.iges;*.FCStd;*.fcstd;*.blend;*.json' if self.kind=='MODEL' else '*.txt;*.json'
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:_set_path(context.window_manager,self.kind,self.filepath);return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}

class EXCAM_OT_drop(bpy.types.Operator):
    bl_idname='view3d.excam_drop'
    bl_label='Load model or context'
    directory:bpy.props.StringProperty(subtype='DIR_PATH',options={'SKIP_SAVE'})
    files:bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement,options={'SKIP_SAVE'})
    def execute(self,context):
        global _notice
        added=False;_notice=''
        for item in self.files:
            p=Path(self.directory)/item.name
            try:
                kind='CONTEXT' if p.suffix.lower() in ('.txt','.json') else 'MODEL'
                _set_path(context.window_manager,kind,str(p),context);added=True
            except Exception as exc:_notice=str(exc)
        return {'FINISHED'} if added else {'CANCELLED'}
    def invoke(self,context,event):return self.execute(context)

class EXCAM_FH_drop(bpy.types.FileHandler):
    bl_idname='EXCAM_FH_drop'
    bl_label='Load EXCAMPLE model or context'
    bl_import_operator='view3d.excam_drop'
    bl_file_extensions='.step;.stp;.igs;.iges;.FCStd;.fcstd;.txt;.json'
    @classmethod
    def poll_drop(cls,context):return bool(context.area and context.area.type=='VIEW_3D' and (not backend.S['hud_open'] or backend.S.get('studio_mode')))

def _open_player(context,ident):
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
    global _current_job,_notice
    _current_job=None
    try:
        for win in bpy.context.window_manager.windows:
            if win.as_pointer()!=window_id:continue
            for area in win.screen.areas:
                if area.as_pointer()!=area_id or area.type!='VIEW_3D':continue
                region=next((r for r in area.regions if r.type=='WINDOW'),None)
                if not region:continue
                with bpy.context.temp_override(window=win,area=area,region=region):
                    _open_player(bpy.context,ident)
                    wm=bpy.context.window_manager
                    wm.excam_model_path='';wm.excam_context_path=''
                return
        _notice='Tutorial ready. Open it in Tutorial Library.'
    except Exception as exc:_notice='Tutorial saved; open from library. '+str(exc)
    _redraw()

class EXCAM_OT_upload(bpy.types.Operator):
    bl_idname='view3d.excam_upload'
    bl_label='Upload'
    bl_description='Generate a tutorial using Gemini; send geometry summary and optional context to Google'
    def execute(self,context):
        global _current_job,_notice
        try:
            if studio_jobs.jobs:raise RuntimeError('A tutorial is already generating.')
            wm=context.window_manager
            model=_validate_path(wm.excam_model_path,'MODEL')
            if not studio_jobs.gemini_key():raise RuntimeError('Gemini key not configured. Run build_native.py --configure-gemini once.')
            content=''
            if wm.excam_context_path:
                p=Path(_validate_path(wm.excam_context_path,'CONTEXT'))
                content=p.read_text(encoding='utf-8-sig')
                if p.suffix.lower()=='.json':content=json.dumps(json.loads(content),ensure_ascii=False)
                if len(content)>100000:raise ValueError('Context exceeds 100,000 characters.')
            entry=studio_store.add_file(model)
            studio_store.update(entry['id'],context=content)
            window_id=context.window.as_pointer();area_id=context.area.as_pointer()
            studio_jobs.start(studio_store.get(entry['id']),generate=True,on_ready=lambda ident:_on_ready(ident,window_id,area_id))
            _current_job=entry['id'];_notice=''
            return {'FINISHED'}
        except Exception as exc:
            _notice=str(exc);self.report({'ERROR'},str(exc));return {'CANCELLED'}

class EXCAM_OT_play(bpy.types.Operator):
    bl_idname='view3d.excam_play'
    bl_label='Open Tutorial'
    entry_id:bpy.props.StringProperty(options={'SKIP_SAVE'})
    def execute(self,context):
        try:_open_player(context,self.entry_id);return {'FINISHED'}
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}

class EXCAM_OT_clear_context(bpy.types.Operator):
    bl_idname='view3d.excam_clear_context'
    bl_label='Remove context file'
    def execute(self,context):
        context.window_manager.excam_context_path=''
        return {'FINISHED'}

def _studio_state():
    wm=bpy.context.window_manager
    entry=studio_store.get(_current_job) if _current_job else None
    status=_notice
    if entry and not status:status=entry.get('message','')
    return {'studio':True,'model':Path(wm.excam_model_path).name if wm.excam_model_path else '',
            'context':Path(wm.excam_context_path).name if wm.excam_context_path else '',
            'busy':bool(studio_jobs.jobs or _picker),
            'entries':[{'id':e['id'],'title':e['title'],'lesson':e.get('lesson')} for e in studio_store.entries()
                       if e.get('status')=='ready' and e.get('lesson')],
            'status':status}

def _studio_action(context,area,region,action,value):
    global _notice
    try:
        with context.temp_override(area=area,region=region):
            if action=='STUDIO_MODEL':bpy.ops.view3d.excam_choose('INVOKE_DEFAULT',kind='MODEL')
            elif action=='STUDIO_CONTEXT':bpy.ops.view3d.excam_choose('INVOKE_DEFAULT',kind='CONTEXT')
            elif action=='STUDIO_CLEAR':bpy.ops.view3d.excam_clear_context()
            elif action=='STUDIO_UPLOAD':bpy.ops.view3d.excam_upload()
            elif action=='STUDIO_PLAY':_open_player(bpy.context,value)
    except Exception as exc:_notice=str(exc)
    _redraw()

class EXCAM_OT_studio(bpy.types.Operator):
    bl_idname='view3d.excam_open_studio'
    bl_label='EXCAMPLE: Open Tutorial Library'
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
        self.layout.operator('view3d.excam_open_studio',text='Open Tutorial Library',icon='WINDOW')

CLASSES=(EXCAM_OT_choose,EXCAM_OT_drop,EXCAM_FH_drop,EXCAM_OT_upload,EXCAM_OT_play,EXCAM_OT_clear_context,EXCAM_OT_studio,EXCAM_PT_studio)
def register():
    backend.register(include_panel=False)
    backend.S['studio_state']=_studio_state
    backend.S['studio_action']=_studio_action
    for name in ('excam_model_path','excam_context_path'):
        setattr(bpy.types.WindowManager,name,bpy.props.StringProperty(options={'SKIP_SAVE'}))
    for cls in CLASSES:bpy.utils.register_class(cls)
def unregister():
    global _picker
    if _picker:
        _picker[0].terminate();_picker=None
    if bpy.app.timers.is_registered(_poll_picker):bpy.app.timers.unregister(_poll_picker)
    studio_jobs.shutdown()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    for name in ('excam_model_path','excam_context_path'):
        if hasattr(bpy.types.WindowManager,name):delattr(bpy.types.WindowManager,name)
    backend.unregister()
    backend.S.pop('studio_state',None);backend.S.pop('studio_action',None)
