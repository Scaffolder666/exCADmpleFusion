"""Native-only exCAMple extension. No Puree, ModernGL or file-browser calls."""
import bpy
import json
import math
import shlex
import uuid
from pathlib import Path
from . import native_tutorial as backend, studio_store, studio_jobs

bl_info={'name':'exCAMple Native','version':(1,6,0),'blender':(4,2,0),'category':'3D View'}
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
            if not entry or entry['status'] not in ('ready','candidate') or not entry.get('lesson'):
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
    bl_label='Process STEP'
    generate:bpy.props.BoolProperty(default=False)
    def execute(self,context):
        try:
            entry=studio_store.get(selected)
            if not entry or entry.get('kind')!='step':raise ValueError('Select a STEP model.')
            studio_store.update(selected,context=context.window_manager.excam_context)
            studio_jobs.start(studio_store.get(selected),generate=self.generate)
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

class EXCAM_OT_native_author(bpy.types.Operator):
    bl_idname='view3d.excam_native_author'
    bl_label='Create Tutorial'
    title:bpy.props.StringProperty(name='Title',default='My Blender tutorial')
    base_kind:bpy.props.EnumProperty(name='Starting geometry',items=[
        ('cube','Cube','Native Blender cube'),('plane','Plane','Native Blender plane'),
        ('mesh','Selected mesh','Copy selected active mesh geometry')],default='cube')
    def invoke(self,context,event):
        return context.window_manager.invoke_props_dialog(self,width=340)
    def draw(self,context):
        self.layout.prop(self,'title')
        self.layout.prop(self,'base_kind')
    def execute(self,context):
        global selected
        try:
            base={'kind':self.base_kind}
            if self.base_kind=='mesh':
                obj=context.active_object
                if not obj or obj.type!='MESH' or obj.mode!='OBJECT':raise ValueError('Select a mesh in Object Mode.')
                if len(obj.data.vertices)>12000 or len(obj.data.polygons)>12000:raise ValueError('Mesh too large.')
                base.update(vertices=[list(v.co) for v in obj.data.vertices],faces=[list(p.vertices) for p in obj.data.polygons])
            ident=uuid.uuid4().hex
            folder=studio_store.root()/ident
            folder.mkdir()
            path=folder/'lesson.json'
            spec={'format':backend.engine.FORMAT,'title':self.title,'base':base,'steps':[]}
            path.write_text(json.dumps(spec,indent=2),encoding='utf8')
            records=studio_store.read()
            records.insert(0,{'id':ident,'title':self.title,'kind':'authored','status':'authoring','context':'','lesson':str(path)})
            studio_store.write(records)
            selected=ident
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

TOOLS={
    'mesh.extrude_region_move':('Extrude Region','E'),
    'mesh.bevel':('Bevel Edges','Ctrl+B'),
    'mesh.inset':('Inset Faces','I'),
    'transform.translate':('Move','G'),
    'transform.rotate':('Rotate','R'),
    'transform.resize':('Scale','S'),
    'mesh.subdivide':('Subdivide','Right-click > Subdivide'),
}

class EXCAM_OT_native_add_step(bpy.types.Operator):
    bl_idname='view3d.excam_native_add_step'
    bl_label='Add Native Modeling Step'
    title:bpy.props.StringProperty(name='Step title')
    tool:bpy.props.EnumProperty(name='Tool',items=[(k,v[0],v[1]) for k,v in TOOLS.items()])
    selector:bpy.props.EnumProperty(name='Selection',items=[(x,x.replace('_',' ').title(),'') for x in sorted(backend.engine.SELECTORS)],default='top_face')
    amount:bpy.props.FloatProperty(name='Amount',default=1)
    vector:bpy.props.FloatVectorProperty(name='XYZ',size=3,default=(1,1,1))
    axis:bpy.props.EnumProperty(name='Axis',items=[(x,x,'') for x in 'XYZ'],default='Z')
    segments:bpy.props.IntProperty(name='Segments / Cuts',default=1,min=1,max=16)
    duration:bpy.props.FloatProperty(name='Duration (s)',default=10,min=2,max=120)
    why:bpy.props.StringProperty(name='Design rationale',maxlen=500)
    def invoke(self,context,event):
        return context.window_manager.invoke_props_dialog(self,width=380)
    def draw(self,context):
        l=self.layout
        l.prop(self,'title');l.prop(self,'tool');l.prop(self,'selector')
        if self.tool in ('transform.translate','transform.resize'):l.prop(self,'vector')
        elif self.tool=='transform.rotate':
            l.prop(self,'amount',text='Angle (degrees)');l.prop(self,'axis')
        elif self.tool=='mesh.subdivide':l.prop(self,'segments',text='Cuts (1–4)')
        else:
            l.prop(self,'amount')
            if self.tool=='mesh.bevel':l.prop(self,'segments',text='Segments')
        l.prop(self,'duration');l.prop(self,'why')
    def execute(self,context):
        try:
            entry=studio_store.get(selected)
            if not entry or entry['kind']!='authored':raise ValueError('Create an authored tutorial first.')
            path=Path(entry['lesson'])
            spec=json.loads(path.read_text(encoding='utf8'))
            args={
                'mesh.extrude_region_move':{'distance':self.amount},
                'mesh.bevel':{'offset':self.amount,'segments':self.segments},
                'mesh.inset':{'thickness':self.amount},
                'transform.translate':{'value':list(self.vector)},
                'transform.resize':{'value':list(self.vector)},
                'transform.rotate':{'angle':math.radians(self.amount),'orient_axis':self.axis},
                'mesh.subdivide':{'number_cuts':self.segments},
            }[self.tool]
            tool,shortcut=TOOLS[self.tool]
            step={'id':uuid.uuid4().hex,'title':self.title or tool,'operator':self.tool,'tool':tool,
                  'shortcut':shortcut,'select':self.selector,'mode':'EDIT_MESH','args':args,
                  'duration':self.duration,'why':self.why,'why_source':'author-written'}
            spec['steps'].append(step)
            backend.engine.validate_spec(spec)
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(spec,indent=2),encoding='utf8');tmp.replace(path)
            studio_store.update(selected,status='ready')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}

class EXCAM_OT_native_remove_step(bpy.types.Operator):
    bl_idname='view3d.excam_native_remove_step'
    bl_label='Remove Last Step'
    def execute(self,context):
        try:
            entry=studio_store.get(selected)
            if not entry or entry['kind']!='authored':raise ValueError('Select authored tutorial.')
            path=Path(entry['lesson']);spec=json.loads(path.read_text(encoding='utf8'))
            if spec['steps']:spec['steps'].pop()
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(spec,indent=2),encoding='utf8');tmp.replace(path)
            studio_store.update(selected,status='ready' if spec['steps'] else 'authoring')
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}

class EXCAM_PT_native_studio(bpy.types.Panel):
    bl_idname='EXCAM_PT_native_studio'
    bl_label='exCAMple · Tutorial Studio (1.6)'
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
                if entry['status'] in ('ready','candidate') and entry.get('lesson'):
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
            l.label(text='Or drag STEP / JSON into the viewport')
        except Exception as exc:
            l.label(text=str(exc)[:75],icon='ERROR')
        l.separator()
        l.operator('view3d.excad_native_practice',text='Create Editable Practice Base',icon='MESH_CUBE')
        l.operator('view3d.excad_native_frame',text='Frame Practice and Reference')
        l.label(text='Watch or Follow in the 3D viewport')

CLASSES=(EXCAM_OT_native_add,EXCAM_OT_native_select,EXCAM_OT_native_context,EXCAM_OT_native_play,
         EXCAM_OT_native_drop,EXCAM_FH_native_drop,EXCAM_OT_native_process,EXCAM_OT_native_reference,
         EXCAM_OT_native_author,EXCAM_OT_native_add_step,EXCAM_OT_native_remove_step,EXCAM_PT_native_studio)

def register():
    backend.register()
    bpy.types.WindowManager.excam_source_path=bpy.props.StringProperty(name='Path',subtype='NONE',options={'SKIP_SAVE'})
    bpy.types.WindowManager.excam_context=bpy.props.StringProperty(name='Design context',maxlen=10000,options={'SKIP_SAVE'})
    for cls in CLASSES:bpy.utils.register_class(cls)

def unregister():
    studio_jobs.shutdown()
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
    for prop in ('excam_source_path','excam_context'):
        if hasattr(bpy.types.WindowManager,prop):delattr(bpy.types.WindowManager,prop)
    backend.unregister()            if entry and entry['kind']=='step':
                l.label(text=entry.get('status','').title())
                if entry.get('message'):l.label(text=entry['message'][:68])
                l.prop(wm,'excam_context',text='Context')
                l.operator('view3d.excam_native_save_context')
                row=l.row(align=True)
                row.enabled=entry['status'] not in ('analyzing','generating')
                row.operator('view3d.excam_native_process',text='Analyze').generate=False
                row.operator('view3d.excam_native_process',text='Generate').generate=True
                if (Path(entry['source']).parent/'reference.json').exists():
                    l.operator('view3d.excam_native_reference')
                if entry['status']=='candidate':l.label(text='AI candidate · target not verified',icon='INFO')
            if entry and entry['kind']=='authored':
                spec=json.loads(Path(entry['lesson']).read_text(encoding='utf8'))
                for i,step in enumerate(spec['steps']):l.label(text=f"{i+1}. {step['title']}")
                l.operator('view3d.excam_native_add_step',icon='ADD')
                if spec['steps']:l.operator('view3d.excam_native_remove_step')
            l.operator('view3d.excam_native_author',icon='ADD')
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
