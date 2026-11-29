"""exCAMple Puree extension — UI and modeling state are separate."""
import sys
from pathlib import Path
import bpy
from bpy.app.handlers import persistent
from . import native_tutorial as backend
from . import bridge

bl_info = {'name':'exCAMple Puree', 'version':(1,3,0),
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

class EXCAM_OT_close_puree(bpy.types.Operator):
    bl_idname='view3d.excam_close_puree'
    bl_label='Close Puree Player'
    def execute(self,context):
        bridge.close_player()
        return {'FINISHED'}

class EXCAM_PT_puree(bpy.types.Panel):
    bl_label='exCAMple · Puree'
    bl_idname='EXCAM_PT_puree'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCADmple'
    def draw(self,context):
        l=self.layout
        if PUREE is None:
            l.label(text='Puree unavailable; use HUD below',icon='ERROR')
        elif bridge.active:
            l.operator('view3d.excam_close_puree')
        else:
            l.operator('view3d.excam_open_puree',icon='WINDOW')
        l.separator()
        l.operator('view3d.excad_native_import',text='Open Tutorial…',icon='FILE_FOLDER')
        if ERROR: l.label(text=ERROR[:70])

CLASSES=(EXCAM_OT_open_puree,EXCAM_OT_close_puree,EXCAM_PT_puree)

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
    if on_load in bpy.app.handlers.load_post: bpy.app.handlers.load_post.remove(on_load)
    if PUREE:
        PUREE.unregister()
        PUREE=None
    if sys.modules.get('excam_puree_bridge') is bridge: del sys.modules['excam_puree_bridge']
    for cls in reversed(CLASSES): bpy.utils.unregister_class(cls)
    backend.unregister()
