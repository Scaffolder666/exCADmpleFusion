"""Screenshots of what a learner sees in Blender while the teacher shows a step.

    xvfb-run -a -s "-screen 0 1600x1000x24" blender --gpu-backend opengl \
        --python capture_view.py -- LESSON.json 4,5,6 OUT_DIR
    ... --python capture_view.py -- --serve JOB_DIR

The second form stays open (user choice 2026-12-23, so the Studio's view keeps
up with playback): it takes job files JOB_DIR/job-*.json, {"spec", "sig",
"steps", "out"}, one at a time, opens a lesson only when its sig changes, and
writes each job's OUT/capture.json when its screens are taken.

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
SERVE = ARGS[:1] == ["--serve"]
JOBS = ARGS[1] if SERVE else None
LESSON, STEPS, OUT = (None, [], None) if SERVE else \
    (os.path.abspath(ARGS[0]), [int(x) for x in ARGS[1].split(",") if x.strip()], ARGS[2])
NAME = "bl_ext.user_default.excam_puree.native_tutorial"
ENTRY = "studio-view"
WIDTH = int(os.environ.get("CAPTURE_WIDTH", "1280"))
st = {"phase": "boot", "t0": time.monotonic(), "i": 0, "done": [], "sig": None, "job": None}


def log(*a):
    print("[capture]", *a, flush=True)


def finish(error=None):
    """The screens of this run (or job) are taken: write OUT/capture.json; a one-off run quits."""
    out = st["job"]["out"] if SERVE else OUT
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "capture.tmp")
    json.dump({"shots": st["done"], "error": error} if SERVE else st["done"], open(tmp, "w"))
    os.replace(tmp, os.path.join(out, "capture.json"))
    if not SERVE:
        bpy.ops.wm.quit_blender()
        return
    try:
        os.remove(st["job"]["file"])
    except OSError:
        pass
    st.update(phase="idle", job=None, done=[], i=0)


def add_to_library(lesson, entry):
    root = os.path.join(bpy.utils.user_resource("CONFIG"), "excadmple", "tutorial_library")
    os.makedirs(root, exist_ok=True)
    title = json.load(open(lesson)).get("title") or "Lesson"
    json.dump([{"id": entry, "title": title, "kind": "lesson", "context": "", "status": "ready", "lesson": lesson,
                "source": None, "original_filename": os.path.basename(lesson)}], open(os.path.join(root, "library.json"), "w"))


def next_job():
    names = sorted(n for n in os.listdir(JOBS) if n.startswith("job-") and n.endswith(".json"))
    if not names:
        return None
    path = os.path.join(JOBS, names[0])
    try:
        job = json.load(open(path))
    except (OSError, ValueError):
        return None
    job["file"] = path
    return job


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return win, area, next(r for r in area.regions if r.type == "WINDOW")


def screen(k, held, at):
    out = st["job"]["out"] if SERVE else OUT
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "%04d.jpg" % k)
    # The X display as shown (Blender's own screenshot is black under Xvfb).
    subprocess.run(["import", "-window", "root", "-resize", "%dx" % WIDTH, "-quality", "82", path], check=False)
    st["done"].append({"step": k, "held": held, "at": at, "file": os.path.basename(path)})


def keep_view(area):
    """The view as a fresh session shows it, so every screen starts the same
    (a Blender kept open drifts: the camera follows each part, panels close)."""
    space = area.spaces.active
    r = space.region_3d
    return {"loc": r.view_location.copy(), "rot": r.view_rotation.copy(), "dist": r.view_distance,
            "persp": r.view_perspective, "ui": space.show_region_ui}


def restore_view(area, v):
    space = area.spaces.active
    r = space.region_3d
    r.view_location, r.view_rotation, r.view_distance, r.view_perspective = v["loc"], v["rot"], v["dist"], v["persp"]
    space.show_region_ui = v["ui"]


def open_lesson(spec, entry):
    add_to_library(spec, entry)
    win, area, region = view3d()      # looked up again: going full screen replaces the area
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.view3d.excam_play(entry_id=entry)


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
            bpy.context.window_manager.excadmple_speed = 3.
            if SERVE:
                st["phase"] = "idle"
                return .2
            open_lesson(LESSON, ENTRY)
            st["phase"] = "jump"
            return 1.
        if st["phase"] == "idle":
            job = next_job()
            if not job:
                return .2
            st.update(job=job, done=[], i=0, t0=now)
            if job["sig"] != st["sig"] or not S.get("lesson"):
                if S.get("worker") is not None:
                    return .5
                S["error"] = None
                open_lesson(job["spec"], ENTRY + "-" + job["sig"][:12])
                st["sig"] = job["sig"]
            st["phase"] = "jump"
            return .5
        if S.get("error"):
            log("player error:", S["error"])
            st["sig"] = None
            finish(str(S["error"]))
            return .5 if SERVE else None
        if not S.get("lesson"):
            if now - st["t0"] > 300:
                log("the lesson did not open")
                st["sig"] = None
                finish("the lesson did not open")
                return .5 if SERVE else None
            return .5
        n = len(S["lesson"]["steps"])
        steps = st["job"]["steps"] if SERVE else STEPS
        if st["phase"] == "jump":
            while st["i"] < len(steps) and not 0 <= steps[st["i"]] < n:
                st["i"] += 1
            if st["i"] >= len(steps):
                S["playing"] = False
                finish()
                return .2 if SERVE else None
            k = steps[st["i"]]
            if st.get("view") is None:
                st["view"] = keep_view(area)
            restore_view(area, st["view"])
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
    except Exception as exc:
        import traceback
        traceback.print_exc()
        if SERVE and st["job"] is None:
            return 1.
        st["sig"] = None
        finish(repr(exc))
        return .5 if SERVE else None


if not SERVE:
    os.makedirs(OUT, exist_ok=True)
bpy.app.timers.register(tick, first_interval=1.)
