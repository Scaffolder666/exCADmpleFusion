"""Main-thread bridge between Puree view and the existing tutorial backend."""
from collections import deque
import bpy

backend=None
active=False
target=None
view=None
pending=deque()
geometry_bounds=None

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
    return backend._hud_state()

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
                    close_player()
                    return None
                backend._hud_action(bpy.context,area,region,action,value)
            if view is not None:view.sync(state())
    except Exception as exc:
        backend.S['error']='Puree UI: '+str(exc)
        print(backend.S['error'])
    return .05

def open_player(context):
    global active,target
    if active:return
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
    if not parse_space_config(wm.xwz_ui_conf_path):raise RuntimeError('Puree could not parse exCAMple UI')
    with context.temp_override(area=context.area,region=region):
        result=bpy.ops.xwz.start_ui()
    if 'CANCELLED' in result or view is None:raise RuntimeError('Puree did not start or bind the UI; see Blender console')
    if backend.S['lesson'] is None and backend.S['worker'] is None:
        backend.S['autoplay']=False
        backend._begin_compile()
    if not bpy.app.timers.is_registered(tick):bpy.app.timers.register(tick,first_interval=.05)
    backend._redraw()

def close_player():
    global active,target,view,geometry_bounds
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
    if backend is not None:backend._redraw()
