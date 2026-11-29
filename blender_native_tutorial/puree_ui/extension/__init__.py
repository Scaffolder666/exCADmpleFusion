"""exCAMple Puree extension — UI and modeling state are separate."""
import sys
import json
from pathlib import Path
import bpy
from bpy.app.handlers import persistent
from . import native_tutorial as backend
from . import bridge, studio_store, studio_jobs

bl_info = {'name':'exCAMple Puree', 'version':(1,4,1),
           'blender':(5,1,0), 'category':'3D View'}
ROOT=Path(__file__).resolve().parent
PUREE=None
ERROR=''

class EXCAM_OT_open_puree(bpy.types.Operator):
    bl_idname='view3d.excam_open_puree'
    bl_label='exCAMple: Open Puree Player'
    @classmethod
    def poll(cls,context):
        return context.area and context.area.type=='VIEW_3D'
    def execute(self,context):
        try:
            if PUREE is None: raise RuntimeError(ERROR or 'Puree not available')
            bridge.open_player(context)
            return {'FINISHED'}
        except Exception as exc:
            bridge.close_player()
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_open_studio(bpy.types.Operator):
    bl_idname='view3d.excam_open_studio'
    bl_label='exCAMple: Open Tutorial Studio'
    @classmethod
    def poll(cls,context):
        return context.area and context.area.type=='VIEW_3D'
    def execute(self,context):
        try:
            if PUREE is None:raise RuntimeError(ERROR or 'Puree not available')
            bridge.open_studio(context)
            return {'FINISHED'}
        except Exception as exc:
            bridge.close_player()
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_studio_file(bpy.types.Operator):
    bl_idname='view3d.excam_studio_file'
    bl_label='Add a model or existing tutorial'
    filepath:bpy.props.StringProperty(subtype='FILE_PATH',options={'SKIP_SAVE'})
    filter_glob:bpy.props.StringProperty(default='*.step;*.stp;*.json',options={'HIDDEN'})
    def invoke(self,context,event):
        if self.filepath:return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}
    def execute(self,context):
        try:
            bridge.select_file(self.filepath)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_FH_step(bpy.types.FileHandler):
    bl_idname='EXCAM_FH_step'
    bl_label='Create exCAMple tutorial from STEP'
    bl_import_operator='view3d.excam_studio_file'
    bl_file_extensions='.step;.stp'
    @classmethod
    def poll_drop(cls,context):
        return bool(bridge.active and bridge.surface=='studio' and
                    context.area and context.area.type=='VIEW_3D' and bridge.target and
                    context.area.as_pointer()==bridge.target[1])

class EXCAM_OT_studio_context(bpy.types.Operator):
    bl_idname='view3d.excam_studio_context'
    bl_label='Optional design and teaching context'
    notes:bpy.props.StringProperty(name='Context',maxlen=10000)
    def invoke(self,context,event):
        return context.window_manager.invoke_props_dialog(self,width=500)
    def draw(self,context):
        self.layout.label(text='Design goals, intended function, constraints or teaching notes.')
        self.layout.prop(self,'notes',text='')
    def execute(self,context):
        try:
            bridge.save_context(self.notes)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

def _load_draft_step(self,context):
    entry=studio_store.get(bridge.studio_selected)
    if not entry or not entry.get('draft'):return
    draft=json.loads(Path(entry['draft']).read_text(encoding='utf8'))
    steps=draft.get('steps',[])
    if not steps:return
    self.step_index=max(1,min(self.step_index,len(steps))) if self.step_index>len(steps) else self.step_index
    step=steps[self.step_index-1]
    self.step_title=str(step.get('title',''))
    self.teaching_note=str(step.get('teaching_note','') or '')

class EXCAM_OT_studio_review(bpy.types.Operator):
    bl_idname='view3d.excam_studio_review'
    bl_label='Review AI draft (optional)'
    step_index:bpy.props.IntProperty(name='Step',default=1,min=1,max=80,update=_load_draft_step)
    step_title:bpy.props.StringProperty(name='Title',maxlen=200)
    teaching_note:bpy.props.StringProperty(name='Teaching note',maxlen=2000)
    def invoke(self,context,event):
        _load_draft_step(self,context)
        return context.window_manager.invoke_props_dialog(self,width=500)
    def draw(self,context):
        self.layout.label(text='Draft only · not yet validated for native playback.')
        self.layout.prop(self,'step_index')
        self.layout.prop(self,'step_title')
        self.layout.prop(self,'teaching_note')
    def execute(self,context):
        try:
            entry=studio_store.get(bridge.studio_selected)
            path=Path(entry['draft'])
            draft=json.loads(path.read_text(encoding='utf8'))
            step=draft['steps'][self.step_index-1]
            step['title']=self.step_title
            step['teaching_note']=self.teaching_note
            step['teaching_note_source']='author-edited'
            temp=path.with_suffix('.tmp')
            temp.write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
            temp.replace(path)
            bridge.studio_message='Author changes saved to draft.'
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_close_puree(bpy.types.Operator):
    bl_idname='view3d.excam_close_puree'
    bl_label='Close exCAMple'
    def execute(self,context):
        bridge.close_player()
        return {'FINISHED'}

class EXCAM_PT_puree(bpy.types.Panel):
    bl_label='exCAMple · Studio (1.4.1)'
    bl_idname='EXCAM_PT_puree'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCADmple'
    def draw(self,context):
        l=self.layout
        if PUREE is None:
            l.label(text='Puree unavailable',icon='ERROR')
            row=l.row();row.enabled=False
            row.operator('view3d.excam_open_studio',text='Open Tutorial Studio')
            l.label(text='See error below; use fallback if needed.')
        elif bridge.active:
            l.operator('view3d.excam_close_puree')
        else:
            l.operator('view3d.excam_open_studio',text='Open Tutorial Studio',icon='FILE_FOLDER')
            l.operator('view3d.excam_open_puree',text='Open Player',icon='WINDOW')
        l.separator()
        l.operator('view3d.excad_native_import',text='Open Tutorial…',icon='FILE_FOLDER')
        if ERROR: l.label(text=ERROR[:70])

CLASSES=(EXCAM_OT_open_puree,EXCAM_OT_open_studio,EXCAM_OT_studio_file,
         EXCAM_FH_step,EXCAM_OT_studio_context,EXCAM_OT_studio_review,
         EXCAM_OT_close_puree,EXCAM_PT_puree)

@persistent
def on_load(_):
    bridge.close_player()

def register():
    global PUREE,ERROR
    backend.register()
    for cls in CLASSES: bpy.utils.register_class(cls)
    sys.modules['excam_puree_bridge']=bridge
    bridge.configure(backend)
    try:
        if bpy.app.version < (5,1,0): raise RuntimeError('Puree requires Blender 5.1+')
        import puree
        if hasattr(bpy.types.WindowManager,'xwz_ui_conf_path'):
            raise RuntimeError('Another Puree extension is active; disable it first')
        puree.set_addon_root(str(ROOT))
        # Puree's optional ModernGL compute path is unnecessary for its
        # Blender-native draw pass. Avoid acquiring an OpenGL context in
        # Blender's Metal renderer; a driver crash cannot be caught in Python.
        if sys.platform=='darwin':
            from puree import render
            def skip_legacy_gl(self):
                self.mgl_context=None
                print('[exCAMple] macOS: using native GPU path, skipping ModernGL',flush=True)
                return False
            render.RenderPipeline.init_moderngl_context=skip_legacy_gl
        puree.register()
        PUREE=puree
        wm=bpy.context.window_manager
        wm.xwz_auto_start=False
        wm.xwz_ui_conf_path=''
        wm.xwz_debug_panel=False
        ERROR=''
    except Exception as exc:
        ERROR=str(exc)
        print('exCAMple Puree:',ERROR)
    if on_load not in bpy.app.handlers.load_post: bpy.app.handlers.load_post.append(on_load)

def unregister():
    global PUREE
    bridge.close_player()
    studio_jobs.shutdown()
    if on_load in bpy.app.handlers.load_post: bpy.app.handlers.load_post.remove(on_load)
    if PUREE:
        PUREE.unregister()
        PUREE=None
    if sys.modules.get('excam_puree_bridge') is bridge: del sys.modules['excam_puree_bridge']
    for cls in reversed(CLASSES): bpy.utils.unregister_class(cls)
    backend.unregister()
