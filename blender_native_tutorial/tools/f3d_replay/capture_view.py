"""Screenshots of what a learner sees in Blender while the teacher shows a step.

    xvfb-run -a -s "-screen 0 1600x1000x24" blender --gpu-backend opengl \
        --python capture_view.py -- LESSON.json 4,5,6 OUT_DIR

Runs the INSTALLED exCAMple player in its own throwaway Blender session (a
temporary user profile; nothing is saved): the lesson is added to that
profile's Library, opened, and for each step index the player jumps to the
step and lets the teacher show it. The screen is taken once the teacher holds
at the step's action (the moment a learner is asked to do it), or after the
step's demonstration if it has no hold. Each step is written as OUT_DIR/NNNN.jpg;
OUT_DIR/capture.json lists, per step, whether the hold was reached.

Used by server.py (POST /view) so the Studio's left player can show the real
Blender view (user decision 2026-12-23).
"""
import importlib
import json
import os
import subprocess
import sys
import time

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
LESSON, STEPS, OUT = os.path.abspath(ARGS[0]), [int(x) for x in ARGS[1].split(",") if x.strip()], ARGS[2]
NAME = "bl_ext.user_default.excam_puree.native_tutorial"
ENTRY = "studio-view"
WIDTH = int(os.environ.get("CAPTURE_WIDTH", "1280"))
st = {"phase": "boot", "t0": time.monotonic(), "i": 0, "done": []}


def log(*a):
    print("[capture]", *a, flush=True)


def finish():
    json.dump(st["done"], open(os.path.join(OUT, "capture.json"), "w"))
    bpy.ops.wm.quit_blender()


def add_to_library():
    root = os.path.join(bpy.utils.user_resource("CONFIG"), "excadmple", "tutorial_library")
    os.makedirs(root, exist_ok=True)
    title = json.load(open(LESSON)).get("title") or "Lesson"
    json.dump([{"id": ENTRY, "title": title, "kind": "lesson", "context": "", "status": "ready", "lesson": LESSON,
                "source": None, "original_filename": os.path.basename(LESSON)}], open(os.path.join(root, "library.json"), "w"))


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return win, area, next(r for r in area.regions if r.type == "WINDOW")


def screen(k, held, at):
    path = os.path.join(OUT, "%04d.jpg" % k)
    # The X display as shown (Blender's own screenshot is black under Xvfb).
    subprocess.run(["import", "-window", "root", "-resize", "%dx" % WIDTH, "-quality", "82", path], check=False)
    st["done"].append({"step": k, "held": held, "at": at, "file": os.path.basename(path)})


def tick():
    try:
        nt = importlib.import_module(NAME)
        S = nt.S
        win, area, region = view3d()
        now = time.monotonic()
        if st["phase"] == "boot":
            if now - st["t0"] < 2:
                return .5
            with bpy.context.temp_override(window=win, area=area, region=region):
                bpy.ops.screen.screen_full_area()
                bpy.ops.view3d.excam_open_studio()
                bpy.ops.view3d.excam_play(entry_id=ENTRY)
            bpy.context.window_manager.excadmple_speed = 3.
            st["phase"] = "jump"
            return 1.
        if S.get("error"):
            log("player error:", S["error"])
            finish()
            return None
        if not S.get("lesson"):
            if now - st["t0"] > 300:
                log("the lesson did not open")
                finish()
                return None
            return .5
        n = len(S["lesson"]["steps"])
        if st["phase"] == "jump":
            while st["i"] < len(STEPS) and not 0 <= STEPS[st["i"]] < n:
                st["i"] += 1
            if st["i"] >= len(STEPS):
                finish()
                return None
            k = STEPS[st["i"]]
            S["overview_active"] = False
            S["overview_hold"] = None
            S["turn"] = None
            nt._jump_to_step(k, "OPERATE")
            nt._play()
            st.update(phase="wait", k=k, t=now, held=None, here=None)
            return .2
        turn = S.get("turn")
        p = nt.engine.position(S["lesson"], S["elapsed"])
        if turn and turn.get("first") == nt.START:
            nt._hud_action(bpy.context, area, region, "TURN_SKIP", None)
            return .3
        if S.get("tip_hold"):
            nt._hud_action(bpy.context, area, region, "GUIDE_NEXT", None)
            return .3
        k = st["k"]
        if turn and turn.get("action") and turn.get("phase") == "show" and turn.get("first") == k and st["held"] is None:
            st["held"] = now
        if p["index"] == k and st["here"] is None:
            st["here"] = now
        if (st["held"] and now - st["held"] > .4) or (not st["held"] and st["here"] and now - st["here"] > 2.5) \
                or (not st["held"] and p["index"] > k) or now - st["t"] > 15:
            screen(k, bool(st["held"]), p["index"])
            st["i"] += 1
            st["phase"] = "jump"
        return .1
    except Exception:
        import traceback
        traceback.print_exc()
        finish()
        return None


os.makedirs(OUT, exist_ok=True)
add_to_library()
bpy.app.timers.register(tick, first_interval=1.)
