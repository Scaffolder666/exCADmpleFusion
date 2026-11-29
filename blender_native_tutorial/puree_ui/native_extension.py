"""Native-only exCAMple extension. No Puree, ModernGL or file-browser calls."""
import bpy
from pathlib import Path
from . import native_tutorial as backend, studio_store

bl_info={'name':'exCAMple Native','version':(1,5,0),'blender':(4,2,0),'category':'3D View'}
selected=studio_store.DEMO

class EXCAM_OT_native_add(bpy.types.Operator):
    bl_idname='view3d.excam_native_add'
    bl_label='Add to Tutorial Library'
    def execute(self,context):
        global selected
        try:
            path=context.window_manager.excam_source_path.strip().strip('"').strip("'")
            entry=studio_store.add_file(bpy.path.abspath(path))
            selected=entry['id']
            context.window_manager.excam_source_path=''
            self.report({'INFO'},'Added '+entry['title'])
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_native_select(bpy.types.Operator):
    bl_idname='view3d.excam_native_select'
    bl_label='Select tutorial'
    entry_id:bpy.props.StringProperty(options={'SKIP_SAVE'})
    def execute(self,context):
        global selected
        selected=self.entry_id
        entry=studio_store.get(selected)
        context.window_manager.excam_context=entry.get('context','') if entry else ''
        return {'FINISHED'}

class EXCAM_OT_native_context(bpy.types.Operator):
    bl_idname='view3d.excam_native_save_context'
    bl_label='Save design context'
    def execute(self,context):
        try:
            studio_store.update(selected,context=context.window_manager.excam_context)
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_native_play(bpy.types.Operator):
    bl_idname='view3d.excam_native_play'
    bl_label='Open Tutorial Player'
    entry_id:bpy.props.StringProperty(options={'SKIP_SAVE'})
    def execute(self,context):
        try:
            entry=studio_store.get(self.entry_id or selected)
            if not entry or entry['status']!='ready' or not entry.get('lesson'):
                raise ValueError('Choose a playable tutorial.')
            if backend.S['worker'] is not None:
                raise RuntimeError('A tutorial is compiling. Finish it before switching.')
            # Never open a file selector: the library provides a validated path.
            result=bpy.ops.view3d.excad_native_import('EXEC_DEFAULT',filepath=entry['lesson'])
            if 'FINISHED' not in result:raise RuntimeError('Could not load tutorial.')
            backend.S['hud_open']=False
            backend.S['hud_token']+=1
            if backend.S['hud']:backend.S['hud'].reset_input()
            result=bpy.ops.view3d.excad_native_floating_player('EXEC_DEFAULT')
            if 'CANCELLED' in result:raise RuntimeError('Could not open viewport player.')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_PT_native_studio(bpy.types.Panel):
    bl_idname='EXCAM_PT_native_studio'
    bl_label='exCAMple · Tutorial Studio (1.5)'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCADmple'
    def draw(self,context):
        l=self.layout
        wm=context.window_manager
        l.label(text='Tutorial library',icon='BOOKMARKS')
        try:
            entries=studio_store.entries()
            for entry in entries:
                row=l.row(align=True)
                op=row.operator('view3d.excam_native_select',text=entry['title'],depress=entry['id']==selected)
                op.entry_id=entry['id']
                if entry['status']=='ready' and entry.get('lesson'):
                    op=row.operator('view3d.excam_native_play',text='',icon='PLAY')
                    op.entry_id=entry['id']
            entry=studio_store.get(selected)
            if entry and entry['status']!='ready':
                l.label(text='STEP saved; not playable',icon='INFO')
                l.prop(wm,'excam_context',text='Context')
                l.operator('view3d.excam_native_save_context')
            l.separator()
            l.label(text='Paste absolute STEP / JSON path')
            l.prop(wm,'excam_source_path',text='')
            l.operator('view3d.excam_native_add',icon='ADD')
            l.label(text='No file-browser window required')
        except Exception as exc:
            l.label(text=str(exc)[:75],icon='ERROR')
        l.separator()
        l.operator('view3d.excad_native_practice',text='Create Editable Practice Base',icon='MESH_CUBE')
        l.operator('view3d.excad_native_frame',text='Frame Practice and Reference')
        l.label(text='Watch or Follow in the 3D viewport')

CLASSES=(EXCAM_OT_native_add,EXCAM_OT_native_select,EXCAM_OT_native_context,EXCAM_OT_native_play,EXCAM_PT_native_studio)

def register():
    backend.register()
    bpy.types.WindowManager.excam_source_path=bpy.props.StringProperty(name='Path',subtype='NONE',options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_context=bpy.props.StringProperty(name='Design context',maxlen=10000,options={'SKIP_SAVE'})
    for cls in CLASSES:bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    for prop in ('excam_source_path','excam_context'):
        if hasattr(bpy.types.WindowManager,prop):delattr(bpy.types.WindowManager,prop)
    backend.unregister()
