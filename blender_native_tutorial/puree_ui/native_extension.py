"""Minimal Blender-native Studio: choose STEP, optional context, upload, or play."""
import bpy
import sys
import subprocess
import json
from pathlib import Path
from . import native_tutorial as backend, studio_store, studio_jobs
bl_info={'name':'exCAMple Native','version':(1,8,0),'blender':(4,2,0),'category':'3D View'}
_picker=None
_current_job=None
_notice=''

def _redraw():
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type=='VIEW_3D':area.tag_redraw()

def _validate_path(path,kind):
    p=Path(path).expanduser().resolve()
    allowed=('.step','.stp') if kind=='MODEL' else ('.txt','.json')
    if not p.is_file() or p.suffix.lower() not in allowed:
        raise ValueError('Choose '+('a STEP model (.step / .stp)' if kind=='MODEL' else 'a context file (.txt / .json)'))
    if kind=='CONTEXT' and p.stat().st_size>100_000:raise ValueError('Context file exceeds 100 KB')
    return str(p)

def _set_path(wm,kind,path):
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
        if proc.returncode==0:_set_path(bpy.context.window_manager,kind,output.strip());_notice=''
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
            prompt='Choose a STEP model' if self.kind=='MODEL' else 'Choose optional TXT or JSON context'
            try:
                proc=subprocess.Popen(['/usr/bin/osascript','-e','POSIX path of (choose file with prompt "'+prompt+'")'],
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                _picker=(proc,self.kind);_notice=''
                bpy.app.timers.register(_poll_picker,first_interval=.2)
                return {'FINISHED'}
            except Exception as exc:
                self.report({'ERROR'},str(exc));return {'CANCELLED'}
        self.filter_glob='*.step;*.stp' if self.kind=='MODEL' else '*.txt;*.json'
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
        added=False
        for item in self.files:
            p=Path(self.directory)/item.name
            try:
                kind='MODEL' if p.suffix.lower() in ('.step','.stp') else 'CONTEXT'
                _set_path(context.window_manager,kind,str(p));added=True
            except Exception as exc:_notice=str(exc)
        if added:_notice=''
        return {'FINISHED'} if added else {'CANCELLED'}
    def invoke(self,context,event):return self.execute(context)

class EXCAM_FH_drop(bpy.types.FileHandler):
    bl_idname='EXCAM_FH_drop'
    bl_label='Load exCAMple model or context'
    bl_import_operator='view3d.excam_drop'
    bl_file_extensions='.step;.stp;.txt;.json'
    @classmethod
    def poll_drop(cls,context):return bool(context.area and context.area.type=='VIEW_3D' and not backend.S['hud_open'])

def _open_player(context,ident):
    entry=studio_store.get(ident)
    if not entry or entry['status']!='ready' or not entry.get('lesson'):raise ValueError('Tutorial is not ready.')
    if backend.S['worker'] is not None:raise RuntimeError('Wait for the current tutorial to finish loading.')
    result=bpy.ops.view3d.excad_native_import('EXEC_DEFAULT',filepath=entry['lesson'])
    if 'FINISHED' not in result:raise RuntimeError('Could not load tutorial.')
    backend.S['hud_open']=False
    backend.S['hud_token']+=1
    if backend.S['hud']:backend.S['hud'].reset_input()
    result=bpy.ops.view3d.excad_native_floating_player('EXEC_DEFAULT')
    if 'CANCELLED' in result:raise RuntimeError('Could not open player.')
    backend.S['studio_player']=True
    if context.area and context.area.type=='VIEW_3D':
        context.area.spaces.active.show_region_ui=False
    backend._frame_workspace()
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

class EXCAM_PT_studio(bpy.types.Panel):
    bl_idname='EXCAM_PT_native_studio'
    bl_label='exCAMple · Tutorial Studio'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCAMple'
    @classmethod
    def poll(cls,context):
        return not (backend.S['hud_open'] and backend.S.get('area_id')==context.area.as_pointer())
    def draw(self,context):
        import textwrap
        l=self.layout;wm=context.window_manager
        box=l.box()
        box.label(text='Upload Model',icon='IMPORT')
        row=box.row()
        row.enabled=not studio_jobs.jobs and not _picker
        row.operator('view3d.excam_choose',text='Load STEP Model',icon='FILE_FOLDER').kind='MODEL'
        if wm.excam_model_path:box.label(text=Path(wm.excam_model_path).name,icon='CHECKMARK')
        row=box.row(align=True);row.enabled=not studio_jobs.jobs and not _picker
        row.operator('view3d.excam_choose',text='Context (Optional)',icon='FILE_TEXT').kind='CONTEXT'
        if wm.excam_context_path:
            row.operator('view3d.excam_clear_context',text='',icon='X')
            box.label(text=Path(wm.excam_context_path).name,icon='CHECKMARK')
        row=box.row();row.enabled=bool(wm.excam_model_path) and not studio_jobs.jobs and not _picker
        row.scale_y=1.4;row.operator('view3d.excam_upload',text='Upload',icon='EXPORT')
        entry=studio_store.get(_current_job) if _current_job else None
        if entry:
            status=entry.get('status','')
            box.label(text={'generating':'Generating tutorial…','compiling':'Preparing playback…','error':'Upload failed','draft':'Generation incomplete','analyzed':'Generation incomplete'}.get(status,status.title()),icon='TIME' if studio_jobs.jobs else 'INFO')
            if not studio_jobs.jobs:
                for line in textwrap.wrap(entry.get('message',''),35)[:6]:box.label(text=line)
        if _notice:
            for line in textwrap.wrap(_notice,35)[:6]:box.label(text=line,icon='INFO')
        l.separator()
        l.label(text='Tutorial Library',icon='BOOKMARKS')
        for item in studio_store.entries():
            if item.get('status')!='ready' or not item.get('lesson'):continue
            row=l.row()
            row.enabled=not studio_jobs.jobs
            row.operator('view3d.excam_play',text=item['title'],icon='PLAY').entry_id=item['id']

CLASSES=(EXCAM_OT_choose,EXCAM_OT_drop,EXCAM_FH_drop,EXCAM_OT_upload,EXCAM_OT_play,EXCAM_OT_clear_context,EXCAM_PT_studio)
def register():
    backend.register(include_panel=False)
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
