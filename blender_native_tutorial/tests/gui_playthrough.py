"""Real-GUI regression: drive the INSTALLED add-on through the whole Phone Stand.

Opens the Library, plays at 3x, chooses the optional Tip at the first two
CAD-tool stops (checks that playback holds), presses the local Next at every
first-visit stop, and fails on any Python error. It needs a display; headless:

  BLENDER_USER_RESOURCES=/tmp/excam-profile \\
    python3 blender_native_tutorial/puree_ui/build_native.py --install --blender "$B"
  rm -rf /tmp/excam-profile/config/excadmple/tutorial_library   # fresh first visit
  BLENDER_USER_RESOURCES=/tmp/excam-profile xvfb-run -a -s "-screen 0 1600x1000x24" \\
    "$B" --gpu-backend opengl --python blender_native_tutorial/tests/gui_playthrough.py

Prints 'GUI PLAYTHROUGH PASS' and exits 0, or exits 1. Not a Metal/macOS check.
"""
import bpy, os, sys, time, traceback, importlib

T0 = time.monotonic()
state = {'phase': 'boot', 'seen': set(), 'next': 0, 'tips': 0, 'tip_t': None, 'errors': []}
NAME = 'bl_ext.user_default.excam_puree.native_tutorial'
ENTRY = os.environ.get('EXCAM_TEST_ENTRY', 'demo-phone-stand')   # any ready Library entry
TIPS_REQUIRED = 2 if ENTRY == 'demo-phone-stand' else 0


def log(*a):print('[gui]', *a, flush=True)


def finish(ok, why=''):
    log('GUI PLAYTHROUGH', 'PASS' if ok else 'FAIL', why)
    bpy.ops.wm.quit_blender()
    if not ok:sys.exit(1)


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    return win, area, next(r for r in area.regions if r.type == 'WINDOW')


def step():
    try:
        nt = importlib.import_module(NAME);S = nt.S
        win, area, region = view3d();t = time.monotonic()-T0
        if state['phase'] == 'boot':
            if t < 2:return .5
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.screen.screen_full_area()
            state['phase'] = 'open';return 1.
        if state['phase'] == 'open':
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.view3d.excam_open_studio()
                bpy.ops.view3d.excam_play(entry_id=ENTRY)
            bpy.context.window_manager.excadmple_speed = 3.
            state['phase'] = 'play';return 1.
        if S.get('error'):return finish(False, 'player error: '+str(S['error']))
        p = nt.engine.position(S['lesson'], S['elapsed']) if S.get('lesson') else None
        key = ('overview',) if S.get('overview_active') or not p else (p['index'], p['stage'])
        if key not in state['seen']:state['seen'].add(key);log('at', key, 'mode', bpy.context.object.mode if bpy.context.object else None)
        if S.get('tip_hold'):
            if state['tip_t'] is None:state['tip_t'] = (time.monotonic(), S['elapsed']);return .3
            if time.monotonic()-state['tip_t'][0] > 2.:
                if abs(S['elapsed']-state['tip_t'][1]) > 1e-6:return finish(False, 'tip did not hold playback')
                nt._hud_action(bpy.context, area, region, 'GUIDE_NEXT', None);state['tip_t'] = None
                if S.get('tip_hold'):return finish(False, 'Next did not end the tip')
            return .3
        if nt.TOUR.waiting and S.get('callout_more') and state['tips'] < 2 and not S.get('card_more'):
            nt._hud_action(bpy.context, area, region, 'TIP', None);state['tips'] += 1;return .3
        if nt.TOUR.waiting:
            nt._hud_action(bpy.context, area, region, 'GUIDE_NEXT', None);state['next'] += 1;return .4
        if S.get('lesson') and not S['playing'] and S['elapsed'] >= nt.engine.total_seconds(S['lesson'])-.01:
            if state['tips'] < TIPS_REQUIRED:return finish(False, 'tips offered %d/%d'%(state['tips'], TIPS_REQUIRED))
            return finish(True, 'stops %d, tips %d, cues %d, %.0fs'%(state['next'], state['tips'], len(state['seen']), t))
        # Longer computed lessons get proportionally more time (3x playback plus stops).
        limit = 240 + (nt.engine.total_seconds(S['lesson'])/3*2 if S.get('lesson') else 0)
        if t > limit:return finish(False, 'timeout at %s (%.0fs; lesson %.0fs at 3x)'%(key, t, S['elapsed']))
        return .25
    except Exception:
        log(traceback.format_exc());return finish(False, 'exception')


bpy.app.timers.register(step, first_interval=1.)
