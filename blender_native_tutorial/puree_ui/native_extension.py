"""Native-only exCAMple extension. No Puree, ModernGL or file-browser calls."""
import bpy
import json
import math
from pathlib import Path
from . import native_tutorial as backend, studio_store, studio_jobs

bl_info={'name':'exCAMple Native','version':(1,7,0),'blender':(4,2,0),'category':'3D View'}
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
            context.window_manager.excam_context=entry.get('context','')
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

class EXCAM_OT_native_drop(bpy.types.Operator):
    bl_idname='view3d.excam_native_drop'
    bl_label='Add STEP or tutorial'
    directory:bpy.props.StringProperty(subtype='DIR_PATH',options={'SKIP_SAVE'})
    files:bpy.props.CollectionProperty(type=bpy.types.OperatorFileListElement,options={'SKIP_SAVE'})
    def execute(self,context):
        global selected
        added=0
        for item in self.files:
            try:
                entry=studio_store.add_file(str(Path(self.directory)/item.name))
                selected=entry['id']
                context.window_manager.excam_context=entry.get('context','')
                added+=1
            except Exception as exc:self.report({'WARNING'},str(exc))
        return {'FINISHED'} if added else {'CANCELLED'}
    def invoke(self,context,event):
        # This operator only accepts a supplied drag/drop path.
        return self.execute(context)

class EXCAM_FH_native_drop(bpy.types.FileHandler):
    bl_idname='EXCAM_FH_native_drop'
    bl_label='Add to exCAMple Tutorial Library'
    bl_import_operator='view3d.excam_native_drop'
    bl_file_extensions='.step;.stp;.json'
    @classmethod
    def poll_drop(cls,context):
        return bool(context.area and context.area.type=='VIEW_3D')

class EXCAM_OT_native_process(bpy.types.Operator):
    bl_idname='view3d.excam_native_process'
    bl_label='Generate Interactive Tutorial'
    def execute(self,context):
        try:
            entry=studio_store.get(selected)
            if not entry or entry.get('kind')!='step':raise ValueError('Select a STEP model.')
            studio_store.update(selected,context=context.window_manager.excam_context)
            wm=context.window_manager
            studio_jobs.start(studio_store.get(selected),generate=True,ai_config={
                'EXCAM_AI_ENDPOINT':wm.excam_ai_endpoint.strip(),
                'EXCAM_AI_MODEL':wm.excam_ai_model.strip(),
                'EXCAM_AI_API_KEY':wm.excam_ai_key})
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_native_reference(bpy.types.Operator):
    bl_idname='view3d.excam_native_reference'
    bl_label='Show STEP Target in Viewport'
    bl_options={'REGISTER','UNDO'}
    def execute(self,context):
        try:
            entry=studio_store.get(selected)
            path=Path(entry['source']).parent/'reference.json'
            data=json.loads(path.read_text(encoding='utf8'))
            verts,faces=data['vertices'],data['faces']
            if not 3<=len(verts)<=60000 or not 1<=len(faces)<=60000:raise ValueError('Reference mesh exceeds limit.')
            if any(len(v)!=3 or any(not isinstance(n,(int,float)) or not math.isfinite(n) for n in v) for v in verts):raise ValueError('Invalid vertices')
            if any(len(f)!=3 or any(type(i)!=int or not 0<=i<len(verts) for i in f) for f in faces):raise ValueError('Invalid faces')
            mesh=bpy.data.meshes.new('exCAMple STEP target')
            mesh.from_pydata(verts,[],faces);mesh.update()
            obj=bpy.data.objects.new('STEP target | '+entry['title'],mesh)
            context.collection.objects.link(obj)
            obj.location.x=10.4
            obj.display_type='WIRE';obj.hide_render=True
            self.report({'INFO'},'Normalized STEP reference added. Longest axis = 4 Blender units.')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_PT_native_studio(bpy.types.Panel):
    bl_idname='EXCAM_PT_native_studio'
    bl_label='exCAMple · Tutorial Studio (1.7)'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='exCADmple'
    def draw(self,context):
        l=self.layout
        wm=context.window_manager
        try:
            new=l.box()
            new.label(text='Create tutorial from STEP',icon='IMPORT')
            new.label(text='Drop a STEP file into the viewport')
            new.prop(wm,'excam_source_path',text='Path')
            new.operator('view3d.excam_native_add',text='Add model',icon='ADD')
            entry=studio_store.get(selected)
            if entry and entry.get('kind')=='step':
                new.label(text=entry['title'],icon='MESH_DATA')
                new.prop(wm,'excam_context',text='Context (optional)')
                status=entry.get('status','')
                busy=selected in studio_jobs.jobs
                row=new.row()
                row.enabled=not busy
                row.operator('view3d.excam_native_process',text='Generate Tutorial',icon='PLAY')
                new.label(text='Working…' if busy else status.replace('_',' ').title())
                if entry.get('message'):
                    import textwrap
                    for line in textwrap.wrap(entry['message'],width=35)[:8]:new.label(text=line)
                if (Path(entry['source']).parent/'reference.json').exists():
                    new.operator('view3d.excam_native_reference',text='Show STEP reference')
                if status=='ready' and entry.get('lesson'):
                    op=new.operator('view3d.excam_native_play',text='Open Interactive Tutorial',icon='PLAY')
                    op.entry_id=selected
            new.prop(wm,'excam_ai_settings',text='AI connection',toggle=True)
            if wm.excam_ai_settings:
                new.prop(wm,'excam_ai_endpoint',text='Endpoint')
                new.prop(wm,'excam_ai_model',text='Model')
                new.prop(wm,'excam_ai_key',text='API key')
                new.label(text='Geometry summary sent on Generate only')
                new.label(text='Key is session-only; env vars also work')
            l.separator()
            l.label(text='Tutorial library',icon='BOOKMARKS')
            for item in studio_store.entries():
                if item.get('kind')=='authored' and item.get('status')!='ready':continue
                row=l.row(align=True)
                op=row.operator('view3d.excam_native_select',text=item['title'],depress=item['id']==selected)
                op.entry_id=item['id']
                if item.get('status')=='ready' and item.get('lesson'):
                    op=row.operator('view3d.excam_native_play',text='',icon='PLAY')
                    op.entry_id=item['id']
            if backend.S['spec_meta'] or backend.S['lesson']:
                l.separator()
                l.operator('view3d.excad_native_practice',text='Create Editable Practice Base',icon='MESH_CUBE')
                l.operator('view3d.excad_native_frame',text='Frame Practice and Reference')
        except Exception as exc:
            l.label(text=str(exc)[:75],icon='ERROR')

CLASSES=(EXCAM_OT_native_add,EXCAM_OT_native_select,EXCAM_OT_native_context,EXCAM_OT_native_play,
         EXCAM_OT_native_drop,EXCAM_FH_native_drop,EXCAM_OT_native_process,EXCAM_OT_native_reference,EXCAM_PT_native_studio)

def register():
    backend.register()
    bpy.types.WindowManager.excam_source_path=bpy.props.StringProperty(name='Path',subtype='NONE',options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_context=bpy.props.StringProperty(name='Design context',maxlen=10000,options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_ai_settings=bpy.props.BoolProperty(default=False,options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_ai_endpoint=bpy.props.StringProperty(name='Endpoint',options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_ai_model=bpy.props.StringProperty(name='Model',options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_ai_key=bpy.props.StringProperty(name='API key',subtype='PASSWORD',options={'SKIP_SAVE'})
    for cls in CLASSES:bpy.utils.register_class(cls)

def unregister():
    studio_jobs.shutdown()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    for prop in ('excam_source_path','excam_context','excam_ai_settings','excam_ai_endpoint','excam_ai_model','excam_ai_key'):
        if hasattr(bpy.types.WindowManager,prop):delattr(bpy.types.WindowManager,prop)
    backend.unregister()
