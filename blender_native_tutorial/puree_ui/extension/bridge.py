"""Main-thread bridge between Puree view and the existing tutorial backend."""
from collections import deque
import bpy
from . import studio_store, studio_jobs

backend=None
active=False
target=None
view=None
pending=deque()
geometry_bounds=None
surface='player'
studio_selected=None
studio_message=''
from_library=False

def configure(module):
    global backend
    backend=module

def context_target():
    if target is None:return None
    win_id,area_id=target
    for win in bpy.context.window_manager.windows:
        if win.as_pointer()!=win_id:continue
        for area in win.screen.areas:
            if area.as_pointer()!=area_id or area.type!='VIEW_3D':continue
            for region in area.regions:
                if region.type=='WINDOW':return win,area,region
    return None

def region_size():
    ctx=context_target()
    return (ctx[2].width,ctx[2].height) if ctx else (0,0)

def set_bounds(bounds):
    global geometry_bounds
    geometry_bounds=bounds
    backend.S['puree_bounds']=bounds
    backend._redraw()

def state():
    if surface=='studio':
        entry=studio_store.get(studio_selected)
        return {'entries':studio_store.entries(),'selected':studio_selected,
                'message':studio_message or (entry.get('message','') if entry else '')}
    return backend._hud_state()

def select_file(path):
    global studio_selected,studio_message
    entry=studio_store.add_file(path)
    studio_selected=entry['id']
    studio_message=''
    if entry['kind']=='step':
        try:studio_jobs.start(entry)
        except Exception as exc:
            studio_store.update(entry['id'],status='error',message=str(exc))
    return entry

def save_context(value):
    global studio_message
    studio_store.update(studio_selected,context=value)
    studio_message='Context saved.'

def studio_command(context,action,value):
    global studio_selected,studio_message,from_library
    if action=='STUDIO_BROWSE':
        print('[exCAMple] Studio: opening Blender file selector',flush=True)
        bpy.ops.view3d.excam_studio_file('INVOKE_DEFAULT')
    elif action=='STUDIO_SELECT':
        studio_selected=value
        studio_message=''
    elif action=='STUDIO_CONTEXT':
        entry=studio_store.get(studio_selected)
        if entry and entry['kind']=='step':
            bpy.ops.view3d.excam_studio_context('INVOKE_DEFAULT',notes=entry.get('context',''))
    elif action=='STUDIO_REVIEW':
        entry=studio_store.get(studio_selected)
        if entry and entry.get('draft'):
            bpy.ops.view3d.excam_studio_review('INVOKE_DEFAULT')
    elif action=='STUDIO_GENERATE':
        entry=studio_store.get(studio_selected)
        if not entry:
            studio_message='Drop or browse for a STEP model first.'
            return
        if entry['status']=='ready':
            if backend.S['worker'] is not None:
                studio_message='Wait for the current native lesson compilation to finish.'
                return
            lesson=entry['lesson']
            close_player()
            result=bpy.ops.view3d.excad_native_import('EXEC_DEFAULT',filepath=lesson)
            if 'FINISHED' not in result:raise RuntimeError('Could not open the tutorial.')
            from_library=True
            open_player(context)
        elif entry['status'] in ('analyzing','generating'):
            studio_message='Model processing is in progress.'
        else:
            studio_message=''
            studio_jobs.start(entry,generate=True)

def open_studio(context):
    global active,target,surface,studio_message
    if active:
        if surface=='studio':return
        close_player()
    from puree.space_config import parse_space_config
    if not context.area or context.area.type!='VIEW_3D':raise RuntimeError('Open from a 3D View')
    region=next(r for r in context.area.regions if r.type=='WINDOW')
    backend.S['hud_open']=False
    backend.S['hud_token']+=1
    backend.S['playing']=False
    backend.S['autoplay']=False
    backend.S['visible']=False
    target=(context.window.as_pointer(),context.area.as_pointer())
    surface='studio'
    active=True
    studio_message=''
    wm=context.window_manager
    wm.xwz_ui_conf_path='static/studio.yaml'
    print('[exCAMple] Studio: parsing layout',flush=True)
    if not parse_space_config(wm.xwz_ui_conf_path):raise RuntimeError('Could not parse Studio UI')
    print('[exCAMple] Studio: starting native UI',flush=True)
    with context.temp_override(area=context.area,region=region):
        result=bpy.ops.xwz.start_ui()
    print('[exCAMple] Studio: start result',result,flush=True)
    if 'CANCELLED' in result or view is None:raise RuntimeError('Puree Studio did not start')
    if not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=.05)
    backend._redraw()

def send(action,value=None):
    # Defer operations until outside Puree's event dispatch.
    if not active:return
    if action=='SEEK' and pending and pending[-1][0]=='SEEK':pending.pop()
    if len(pending)<128:pending.append((action,value))

def bind(new_view):
    global view
    if view is not None:view.dispose()
    view=new_view

def tick():
    if not active:return None
    ctx=context_target()
    if ctx is None:
        close_player()
        return None
    win,area,region=ctx
    try:
        from puree import render
        if render._render_data is None or not render._render_data.running:
            close_player()
            return None
        with bpy.context.temp_override(window=win,area=area,region=region):
            while pending:
                action,value=pending.popleft()
                if action=='CLOSE':
                    if surface=='player' and from_library:
                        close_player()
                        open_studio(bpy.context)
                        return .05
                    close_player()
                    return None
                if surface=='studio':
                    studio_command(bpy.context,action,value)
                else:
                    backend._hud_action(bpy.context,area,region,action,value)
            if view is not None:view.sync(state())
    except Exception as exc:
        global studio_message
        if surface=='studio':studio_message=str(exc)
        else:backend.S['error']='Puree UI: '+str(exc)
        print('exCAMple UI:',exc)
    return .05

def open_player(context):
    global active,target,surface
    if active:
        if surface=='player':return
        close_player()
    surface='player'
    from puree.space_config import parse_space_config
    if not context.area or context.area.type!='VIEW_3D':raise RuntimeError('Open from a 3D View')
    region=next(r for r in context.area.regions if r.type=='WINDOW')
    backend.S['hud_open']=False
    backend.S['hud_token']+=1
    if backend.S['hud']:backend.S['hud'].reset_input()
    backend._start_in_context(context)
    if backend.S['spec_meta'] is None:backend.S['spec_meta']=backend.engine.read_spec(backend._spec_path())
    backend._init_follow_selection()
    # The compact player has no step-inclusion toggles. Every feature is
    # navigable, even if a previous fallback HUD session excluded it.
    backend.S['included']=[True]*len(backend.S['included'])
    if backend.FOLLOW.mode not in ('WATCH','FOLLOW'):
        backend.FOLLOW.set_mode('WATCH')
    backend.S['explore']=False
    target=(context.window.as_pointer(),context.area.as_pointer())
    active=True
    backend.S['puree_open']=True
    if backend.S['lesson'] is None:backend.PREVIEW='FINAL'
    wm=context.window_manager
    wm.xwz_ui_conf_path='static/index.yaml'
    print('[exCAMple] Player: parsing layout',flush=True)
    if not parse_space_config(wm.xwz_ui_conf_path):raise RuntimeError('Puree could not parse exCAMple UI')
    print('[exCAMple] Player: starting native UI',flush=True)
    with context.temp_override(area=context.area,region=region):
        result=bpy.ops.xwz.start_ui()
    print('[exCAMple] Player: start result',result,flush=True)
    if 'CANCELLED' in result or view is None:raise RuntimeError('Puree did not start or bind the UI; see Blender console')
    if backend.S['lesson'] is None and backend.S['worker'] is None:
        backend.S['autoplay']=False
        backend._begin_compile()
    if not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=.05)
    backend._redraw()

def close_player():
    global active,target,view,geometry_bounds,from_library
    was_active=active
    active=False
    pending.clear()
    if view is not None:
        view.dispose()
        view=None
    if backend is not None:
        backend.S['puree_open']=False
        backend.S['puree_bounds']=None
        if was_active:
            backend.FOLLOW.waiting=False
            backend.PREVIEW=None
            backend.S['playing']=False
            backend.S['autoplay']=False
            backend.S['visible']=False
    if was_active:
        try:
            ctx=context_target()
            if ctx:
                win,area,region=ctx
                with bpy.context.temp_override(window=win,area=area,region=region):bpy.ops.xwz.stop_ui()
            else:bpy.ops.xwz.stop_ui()
        except Exception as exc:print('exCAMple Puree stop:',exc)
        try:bpy.context.window_manager.xwz_ui_conf_path=''
        except Exception:pass
    target=None
    geometry_bounds=None
    from_library=False
    if backend is not None:backend._redraw()
