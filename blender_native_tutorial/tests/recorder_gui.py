"""Real-keystroke check of the exCAMple Recorder (needs a display; not run by pytest).

    xvfb-run -a -s "-screen 0 1400x900x24" blender --factory-startup --enable-event-simulate \\
        --gpu-backend opengl --python tests/recorder_gui.py

Blender is driven with simulated key and mouse events, as a person would:
click the top face, E 1, I 0.2, E -0.3, S 0.5 then Undo, Redo and Undo again,
Ctrl+B 0.05 then Segments 3 in the Adjust Last Operation panel, a loop cut with
two cuts (Ctrl+R, wheel, click, right-click), Tab, G Z 2, Ctrl+1. The recording saved in the .blend must hold
exactly the finished tools, with Undo honoured. Prints RECORDER PASS or FAIL.
Env: EXCAM_OUT (folder for recorded.blend and recorder.png; default a temp dir).
"""
import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

import bpy
from bpy_extras import view3d_utils
from mathutils import Vector

ADDON = Path(__file__).resolve().parents[1] / "tools" / "workflow" / "viewer" / "tools" / "excample_recorder.py"
OUT = os.environ.get("EXCAM_OUT") or tempfile.mkdtemp(prefix="excample-recorder-")
spec = importlib.util.spec_from_file_location("excample_recorder", ADDON)
rec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rec)
rec.register()
win = bpy.context.window
area = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
region = next(r for r in area.regions if r.type == 'WINDOW')
pos = [region.x + region.width // 2, region.y + region.height // 2]
KEYS = {'.': 'PERIOD', '-': 'MINUS', **{str(i): n for i, n in enumerate(
    ['ZERO', 'ONE', 'TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT', 'NINE'])}}
log = {}


def press(kind, ctrl=False, shift=False, text=None):
    win.event_simulate('MOUSEMOVE', 'NOTHING', x=pos[0], y=pos[1])
    extra = {'unicode': text} if text else {}
    win.event_simulate(kind, 'PRESS', x=pos[0], y=pos[1], ctrl=ctrl, shift=shift, **extra)
    win.event_simulate(kind, 'RELEASE', x=pos[0], y=pos[1], ctrl=ctrl, shift=shift)


def typed(value):
    return [lambda ch=ch: press(KEYS[ch], text=ch) for ch in value]


def key(kind, **kw):
    return lambda: press(kind, **kw)


def click_top_face():
    obj = bpy.context.object
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d,
                                              obj.matrix_world @ Vector((0.3, 0.3, 1)))
    pos[:] = [region.x + int(p.x), region.y + int(p.y)]
    press('LEFTMOUSE')


def point_at(co):
    obj = bpy.context.object
    p = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, obj.matrix_world @ Vector(co))
    pos[:] = [region.x + int(p.x), region.y + int(p.y)]
    win.event_simulate('MOUSEMOVE', 'NOTHING', x=pos[0], y=pos[1])


def adjust_panel_field(row):
    """Open the Adjust Last Operation panel (bottom left) and click the number
    field in the given row (0 = first row under the header)."""
    hud = next(r for r in area.regions if r.type == 'HUD')
    if hud.height < 60:
        pos[:] = [hud.x + 30, hud.y + hud.height - 12]
        press('LEFTMOUSE')
        return False
    pos[:] = [hud.x + 205, hud.y + hud.height - 49 - 23 * row]
    press('LEFTMOUSE')
    press('A', ctrl=True)
    return True


def note(name):
    return lambda: log.__setitem__(name, [s["op"] for s in rec._recording()["steps"]])


def screenshot():
    next(r for r in area.regions if r.type == 'UI').active_panel_category = 'exCAMple'
    area.tag_redraw()
    # Blender's own screenshot is black under Xvfb: take the X display.
    bpy.app.timers.register(lambda: subprocess.run(['import', '-window', 'root', os.path.join(OUT, 'recorder.png')])
                            and None, first_interval=0.5)


def finish():
    path = os.path.join(OUT, 'recorded.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    saved = json.loads(bpy.data.texts['excample_recording.json'].as_string())
    ops = [s["op"] for s in saved["steps"]]
    print("RECORDED", ops, flush=True)
    extrude = "mesh.extrude_region_move"
    want = [extrude, "mesh.inset", extrude, "mesh.bevel", "mesh.bevel", "mesh.loopcut_slide", "transform.translate",
            "object.subdivision_set", "object.modifier_add", "modifier.settings"]
    checks = {
        "steps": ops == want,
        "undo removes": log["after_undo"] == want[:3],
        "redo restores": log["after_redo"] == want[:3] + ["transform.resize"],
        "first face": saved["steps"][0]["before"]["faces"] == 1 and saved["steps"][0]["before"]["normal"] == [0, 0, 1],
        # the exact face picked (recorded lessons replay it by its number)
        "face number": len((saved["steps"][0].get("before_indices") or {}).get("faces") or []) == 1,
        # picked before Extrude ran: a face of the starting cube, not the new top
        "face picked before the tool": all(i < 6 for i in saved["steps"][0]["before_indices"]["faces"])
                                       and all(i < 8 for i in saved["steps"][0]["before_indices"]["verts"]),
        "selection kept": [s.get("reselected") for s in saved["steps"][:4]] == [True, False, False, False],
        "typed values": (saved["steps"][1]["props"].get("thickness") == 0.2
                         and saved["steps"][3]["props"].get("offset") == 0.05),
        "panel adjusts the step": saved["steps"][3]["props"].get("segments") == 3,
        # undo-and-rerun of the second Bevel must not replace the first one
        "second bevel kept": (saved["steps"][4]["props"].get("segments") == 2
                              and saved["steps"][4]["props"].get("offset") == 0.02),
        "loop cut": saved["steps"][5]["macros"][0]["props"].get("number_cuts") == 2,
        "loop cut edges kept": len(saved["steps"][5]["after"]["e"]) == 16 and not saved["steps"][5]["after"]["s"],
        "object move": saved["steps"][6]["mode"] == "OBJECT" and saved["steps"][6]["props"]["value"][2] == 2.0,
        "shapes": all(s["after"]["t"] for s in saved["steps"]),
        # Add Modifier ▸ Array, then Count and Relative Offset typed in its panel: one settings step
        "modifier added": ops[8:9] == ["object.modifier_add"] and (saved["steps"][8].get("modifier") or {}).get("type") == "ARRAY",
        "modifier fields": ops[9:10] == ["modifier.settings"]
                           and saved["steps"][9]["props"] == {"count": 3, "relative_offset_displace": [0.0, 1.2, 0.0]}
                           and saved["steps"][9]["modifier"]["name"] == saved["steps"][8]["modifier"]["name"],
    }
    print("RECORDER", "PASS" if all(checks.values()) else "FAIL", json.dumps(checks), ops, OUT, flush=True)
    bpy.ops.wm.quit_blender()


plan = ([key('ESC'), lambda: bpy.ops.excample.record(), key('N'), key('TAB'), key('THREE', text='3'),
         click_top_face, key('E')] + typed('1') + [key('RET'), key('I')] + typed('0.2') + [key('RET'),
         key('E')] + typed('-0.3') + [key('RET'), key('S')] + typed('0.5') + [key('RET'),
         key('Z', ctrl=True), note('after_undo'), key('Z', ctrl=True, shift=True), note('after_redo'),
         key('Z', ctrl=True), key('B', ctrl=True)] + typed('0.05') + [key('RET'), screenshot,
         lambda: adjust_panel_field(3), lambda: adjust_panel_field(3)] + typed('3') + [key('RET'),
         # a second Bevel straight after, adjusted in its own panel: both steps stay
         lambda: point_at((0, 0, 1)), key('B', ctrl=True)] + typed('0.02') + [key('RET'),
         lambda: adjust_panel_field(3), lambda: adjust_panel_field(3)] + typed('2') + [key('RET'),
         lambda: point_at((1, -1, 0.2)), key('R', ctrl=True), lambda: win.event_simulate(
             'WHEELUPMOUSE', 'PRESS', x=pos[0], y=pos[1]), key('LEFTMOUSE'), key('RIGHTMOUSE'),
         key('TAB'), key('G'), key('Z')] + typed('2') + [key('RET'), key('ONE', ctrl=True),
         # Properties > Modifiers: the Add Modifier menu runs this operator; typing in the panel sets the fields
         lambda: bpy.ops.object.modifier_add(type='ARRAY'), lambda: None,
         lambda: setattr(bpy.context.object.modifiers[-1], 'count', 3), lambda: None,
         lambda: setattr(bpy.context.object.modifiers[-1], 'relative_offset_displace', (0, 1.2, 0)), lambda: None,
         finish])


def tick():
    if plan:
        plan.pop(0)()
        return 0.4
    return None


bpy.app.timers.register(tick, first_interval=1.5)
