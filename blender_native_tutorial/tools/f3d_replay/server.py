"""HTTP service that replays an F3D extract in headless Blender.

    BLENDER=/path/to/blender python3 server.py          # listens on $PORT (8080)

POST /replay   body: the website's F3D extract (JSON, optionally gzip)
               reply: {"report": replay.json, "states": replay_states.json,
                       "lesson": the Blender player's lesson.json (to_lesson.py) or null,
                       "lesson_report": which bodies the lesson builds, "lesson_error"?}
POST /plan     body: {"extract": {"meshes": {...}, "final_bodies": [the body]}, "plan": {...}}
               reply: plan_exec.py's result (each feature built in Blender, compared
               with the Fusion body)
POST /blend?name=model.blend   body: a .blend file (bytes)
               reply: blend_to_player.py's viewer package (each mesh object's
               starting mesh, then one step per modifier). Blender opens it
               with automatic scripts off (--disable-autoexec) and never saves it.
               A recorded .blend also gets its Blender lesson, written and proved
               by recording_to_lesson.py, as models[0].blender_lesson (or
               blender_lesson_error).
               A STEP file (name=part.step) is first taken apart into simple shapes
               and made in Blender with its own tools (../csg_first/step_to_blend.py,
               run by $CAD_PYTHON); then it goes the way of a recorded .blend.
               Equal parts are made once and copied; a part that is too hard is only shown.
               With &job=ID (a new UUID) the answer waits for the page: a page that lost the
               connection asks GET /blend?job=ID and gets the same answer, or 404 when this
               server does not know the job.
POST /view     body: {"lesson", "outline", "texts", "keys": [recorded action, ...] (at most 40)}
               reply: {"frames": {key: JPEG data URL}, "held": {key: bool}} — the real Blender
               window while the teacher shows each step (capture_view.py, the installed
               player in a throwaway profile under Xvfb). Needs $PLAYER_PROFILE.
POST /lesson   body: {"lesson": that Blender lesson, "outline": the Studio's outline,
                      "texts": {recorded action: {title, how, why}},
                      "draft": true for the steps the Studio shows, before the author edits them,
                      "ways": {part: number of a place or "beside"}, the AI's choice (place_parts.place)}
               reply: the lesson as the author left it (recording_to_lesson.author_lesson;
               no Blender, no AI). The Studio's Export lesson; Blender only plays it.
GET  /say?text=…  reply: the sentence as an MP3 (voice.py; at most 400 characters).
GET  /health   reply: {"ok": true, "blender": "<version line>"}

Each request runs replay.py in a fresh Blender process in a temporary
directory, which is deleted afterwards; nothing is stored. Only the answer to a
job is kept, in memory, for half an hour (KEEP_ANSWER_S). Browsers may call
it only from the origins in $ALLOWED_ORIGINS (comma separated).
"""
import gzip
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import hashlib
import uuid
import zlib
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FutureTimeout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER", "blender")
ORIGINS = [o.strip() for o in os.environ.get(
    "ALLOWED_ORIGINS", "https://excadmplefusion.vercel.app").split(",") if o.strip()]
MAX_BODY = int(os.environ.get("MAX_BODY_MB", "30")) * 1024 * 1024
KEEP_ALIVE_S = 20
CAD_PYTHON = os.environ.get("CAD_PYTHON", "python3")       # a Python with cadquery, for STEP files
TIMEOUT = int(os.environ.get("REPLAY_TIMEOUT_S", "600"))
STEP_TIMEOUT = 1380         # a file with many different parts takes some minutes

KEEP_ANSWER_S = 1800        # a page that lost the connection can still fetch its answer for so long
KEEP_ANSWERS = 8
JOBS, JOBS_LOCK = {}, threading.Lock()      # {ID: [the running or finished job, when it finished]}


def start_job(work, ident=None):
    """work() in the background; under an ID it can be found again by a page that lost the connection."""
    with JOBS_LOCK:
        now = time.monotonic()
        done = sorted((k for k, j in JOBS.items() if j[1]), key=lambda k: JOBS[k][1])
        for k in [k for k in done if now - JOBS[k][1] > KEEP_ANSWER_S] + done[:-KEEP_ANSWERS]:
            JOBS.pop(k, None)
        if ident in JOBS:
            return JOBS[ident][0]
        job = Future()
        if ident:
            JOBS[ident] = entry = [job, None]
            job.add_done_callback(lambda _: entry.__setitem__(1, time.monotonic()))

        def run():
            try:
                job.set_result(work())
            except BaseException as e:
                job.set_exception(e)
        threading.Thread(target=run, daemon=True).start()
        return job


def blender_version():
    try:
        out = subprocess.run([BLENDER, "-b", "--factory-startup", "--version"], capture_output=True,
                             text=True, timeout=60).stdout
        return out.strip().splitlines()[0] if out.strip() else "unknown"
    except Exception as e:  # reported, not raised
        return "unavailable: %s" % e


# One throwaway Blender at a time per instance (uploads, F3D replays, plans), beside the resident
# viewer: requests run in threads (Cloud Run --concurrency 4), so an export or a page's other
# calls are not queued behind a long Blender view (user report 2026-12-23).
HEAVY = threading.Semaphore(1)


def run_replay(extract_bytes):
    work = tempfile.mkdtemp(prefix="replay-")
    try:
        src = os.path.join(work, "extract.json")
        with open(src, "wb") as fh:
            fh.write(extract_bytes)
        proc = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", os.path.join(HERE, "replay.py"),
                               "--", src, os.path.join(work, "out")], capture_output=True, text=True, timeout=TIMEOUT)
        out = os.path.join(work, "out")
        if not os.path.exists(os.path.join(out, "replay.json")):
            tail = (proc.stdout + proc.stderr)[-1500:]
            raise RuntimeError("Blender replay produced no result. " + tail)
        report = json.load(open(os.path.join(out, "replay.json")))
        states = json.load(open(os.path.join(out, "replay_states.json")))
        result = {"report": report, "states": states, "lesson": None, "lesson_report": None}
        # The same timeline as a lesson for the Blender player (the hand-off
        # file). A separate run, so a lesson problem never changes the replay.
        les = os.path.join(work, "lesson")
        try:
            proc = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", os.path.join(HERE, "to_lesson.py"),
                                   "--", src, les], capture_output=True, text=True, timeout=TIMEOUT)
            if os.path.exists(os.path.join(les, "lesson.json")):
                result["lesson"] = json.load(open(os.path.join(les, "lesson.json")))
                result["lesson_report"] = json.load(open(os.path.join(les, "lesson_report.json")))
            else:
                result["lesson_error"] = "Blender wrote no lesson. " + (proc.stdout + proc.stderr)[-800:]
        except subprocess.TimeoutExpired:
            result["lesson_error"] = "The lesson took longer than %d s." % TIMEOUT
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_plan(extract, plan):
    work = tempfile.mkdtemp(prefix="plan-")
    try:
        src, pl, out = (os.path.join(work, n) for n in ("extract.json", "plan.json", "result.json"))
        json.dump(extract, open(src, "w"))
        json.dump(plan, open(pl, "w"))
        proc = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", os.path.join(HERE, "plan_exec.py"),
                               "--", src, pl, out], capture_output=True, text=True, timeout=TIMEOUT)
        if not os.path.exists(out):
            raise RuntimeError("Blender produced no plan result. " + (proc.stdout + proc.stderr)[-1500:])
        return json.load(open(out))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _run_lesson(src, work):
    out = os.path.join(work, "lesson")
    proc = subprocess.run(["python3", os.path.join(HERE, "recording_to_lesson.py"), "run", src, out, BLENDER],
                          capture_output=True, text=True, timeout=TIMEOUT * 3)
    return proc, os.path.join(out, os.path.splitext(os.path.basename(src))[0])


def _attach_lesson(model, proc, stem):
    """The Blender lesson of a recorded .blend (user decision 2026-12-23: the Studio
    exports it; the Blender player only plays it). A failure leaves the preview."""
    if proc.returncode == 0 and os.path.exists(stem + ".lesson.json"):
        model["blender_lesson"] = json.load(open(stem + ".lesson.json"))
    else:
        lines = [l for l in (proc.stdout + proc.stderr).splitlines() if l.strip()]
        model["blender_lesson_error"] = (lines[-1] if lines else "The Blender lesson could not be written.")[:300]


# A .blend starts with "BLENDER" (plain), or is gzip / Zstandard compressed.
BLEND_MAGIC = (b"BLENDER", b"\x1f\x8b", b"\x28\xb5\x2f\xfd")


STEP_MAGIC = b"ISO-10303-21"


def run_step(data, name):
    """A STEP file: its shapes are worked out, made in Blender and recorded, then read like any recorded .blend."""
    work = tempfile.mkdtemp(prefix="step-")
    try:
        src, out = os.path.join(work, "in.step"), os.path.join(work, "out.blend")
        with open(src, "wb") as fh:
            fh.write(data)
        proc = subprocess.run([CAD_PYTHON, os.path.join(HERE, "..", "csg_first", "step_to_blend.py"), src, out, BLENDER],
                              capture_output=True, text=True, timeout=STEP_TIMEOUT)
        print(proc.stderr[-3000:], flush=True)          # for the service's log
        if proc.returncode or not os.path.exists(out):
            lines = [l for l in proc.stderr.splitlines() if l.strip()]
            e = RuntimeError(lines[-1][:300] if lines else "This STEP file could not be read.")
            e.detail = [l[:200] for l in lines if l.startswith("ai")][-40:]     # how the AI got on: calls, dollars, versions
            raise e
        made = json.loads(next(l for l in proc.stdout.splitlines() if l.startswith("STEP "))[5:])
        with open(out, "rb") as fh:
            package = run_blend(fh.read(), name)
        package.setdefault("provenance", {})["step"] = made
        return package
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_blend(data, name):
    work = tempfile.mkdtemp(prefix="blend-")
    try:
        stem = re.sub(r"[^A-Za-z0-9._ -]", "_", os.path.splitext(os.path.basename(name or ""))[0])[:60].strip() or "model"
        src, out = os.path.join(work, stem + ".blend"), os.path.join(work, "tutorial-player.json")
        with open(src, "wb") as fh:
            fh.write(data)
        # The lesson is written beside the preview, not after it. One thread each: with more,
        # Blender's Booleans wait for each other, several times slower on Cloud Run.
        lesson = ThreadPoolExecutor(1)
        lesson_run = lesson.submit(_run_lesson, src, work)
        try:
            proc = subprocess.run([BLENDER, "-b", "-t", "1", "--factory-startup", "--disable-autoexec", src,
                                   "--python", os.path.join(HERE, "blend_to_player.py"), "--", out],
                                  capture_output=True, text=True, timeout=TIMEOUT)
        finally:
            lesson.shutdown()
        if not os.path.exists(out):
            text = proc.stdout + proc.stderr
            reason = next((line.split(":", 1)[1].strip() for line in reversed(text.splitlines())
                           if line.startswith(("ValueError:", "RuntimeError:"))), None)
            raise RuntimeError(reason or "Blender could not read this file. " + text[-800:])
        package = json.load(open(out))
        if package.get("models") and package["models"][0].get("provenance", {}).get("recorded_step_count"):
            _attach_lesson(package["models"][0], *lesson_run.result())     # only a .blend with Recorder steps has a lesson
        return package
    finally:
        shutil.rmtree(work, ignore_errors=True)


PROFILE = os.environ.get("PLAYER_PROFILE", "")     # a Blender user profile with the exCAMple player installed
MAX_VIEW_KEYS = 40


def run_view(req):
    """Screens of the real Blender player at the given steps of the author's lesson."""
    import base64
    import recording_to_lesson as RL
    if not PROFILE or not os.path.isdir(os.path.join(PROFILE, "extensions")):
        raise RuntimeError("This service has no Blender player installed (PLAYER_PROFILE).")
    keys = [str(k) for k in req.get("keys") or []][:MAX_VIEW_KEYS]
    lesson = RL.author_lesson(req["lesson"], req.get("outline"), req.get("texts"))
    index = {id(st): i for i, st in enumerate(lesson["steps"])}
    where = {}
    for k in keys:
        st = RL._step_for(lesson["steps"], k)
        if st is not None:
            where[k] = index[id(st)]
    shots = VIEWER.run(lesson, sorted(set(where.values())))
    frames, held = {}, {}
    for k, i in where.items():
        if i in shots:
            frames[k] = "data:image/jpeg;base64," + base64.b64encode(shots[i]["jpg"]).decode()
            held[k] = shots[i]["held"]
    return {"frames": frames, "held": held}


class Viewer:
    """One Blender with the installed player that stays open between requests
    (user choice 2026-12-23): capture_view.py --serve takes job files, and opens
    a lesson again only when it changed, so the Studio's prefetch keeps up with
    playback. Restarted when it exits; one job at a time."""

    def __init__(self):
        self.proc, self.work, self.lock = None, None, threading.Lock()

    def _start(self):
        self.stop()
        self.work = tempfile.mkdtemp(prefix="viewer-")
        prof = os.path.join(self.work, "profile")
        shutil.copytree(os.path.join(PROFILE, "extensions"), os.path.join(prof, "extensions"))
        os.makedirs(os.path.join(prof, "config"))
        if os.path.exists(os.path.join(PROFILE, "config", "userpref.blend")):
            shutil.copy2(os.path.join(PROFILE, "config", "userpref.blend"), os.path.join(prof, "config", "userpref.blend"))
        os.makedirs(os.path.join(self.work, "jobs"))
        env = dict(os.environ, BLENDER_USER_RESOURCES=prof, HOME=self.work)
        self.proc = subprocess.Popen(["xvfb-run", "-a", "-s", "-screen 0 1600x1000x24", BLENDER, "--gpu-backend", "opengl",
                                      "--python", os.path.join(HERE, "capture_view.py"), "--", "--serve", os.path.join(self.work, "jobs")],
                                     stdout=open(os.path.join(self.work, "blender.log"), "w"), stderr=subprocess.STDOUT, env=env,
                                     start_new_session=True)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, 9)
            except OSError:
                pass
            self.proc.wait()
        self.proc = None
        if self.work:
            shutil.rmtree(self.work, ignore_errors=True)
        self.work = None

    def run(self, lesson, steps):
        """{step index: {"jpg", "held"}} for the steps of this lesson."""
        text = json.dumps(lesson, sort_keys=True)
        sig = hashlib.sha1(text.encode()).hexdigest()
        with self.lock:
            for attempt in range(2):
                if not self.proc or self.proc.poll() is not None:
                    self._start()
                spec = os.path.join(self.work, "lesson-%s.json" % sig[:16])
                if not os.path.exists(spec):
                    for old in os.listdir(self.work):
                        if old.startswith("lesson-"):
                            os.remove(os.path.join(self.work, old))
                    open(spec, "w").write(text)
                ident = uuid.uuid4().hex
                out = os.path.join(self.work, "out-" + ident)
                job = os.path.join(self.work, "jobs", "job-%s.json" % ident)
                json.dump({"spec": spec, "sig": sig, "steps": steps, "out": out}, open(job + ".tmp", "w"))
                os.replace(job + ".tmp", job)
                done, end = os.path.join(out, "capture.json"), time.monotonic() + TIMEOUT
                while not os.path.exists(done) and self.proc.poll() is None and time.monotonic() < end:
                    time.sleep(.2)
                if os.path.exists(done):
                    result = json.load(open(done))
                    shots = {d["step"]: {"jpg": open(os.path.join(out, d["file"]), "rb").read(), "held": d["held"]}
                             for d in result["shots"] if os.path.exists(os.path.join(out, d["file"]))}
                    shutil.rmtree(out, ignore_errors=True)
                    if result.get("error") and not shots:
                        raise RuntimeError("The Blender player could not show this lesson: " + result["error"])
                    return shots
                if self.proc.poll() is None:      # stuck: start again next time
                    self.stop()
                    raise RuntimeError("The Blender view took too long.")
            raise RuntimeError("Blender stopped while showing this lesson.")


VIEWER = Viewer()


class Speaker:
    """voice.py, started with the first sentence and kept: loading the voice takes longer than speaking."""

    def __init__(self):
        self.lock, self.proc = threading.Lock(), None

    def say(self, text):
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self.proc = subprocess.Popen([os.environ["VOICE_PYTHON"], os.path.join(HERE, "voice.py"), os.environ["VOICE_MODEL"]],
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self.proc.stdin.write(" ".join(text.split()).encode() + b"\n")
            self.proc.stdin.flush()
            head = self.proc.stdout.read(4)
            return self.proc.stdout.read(struct.unpack(">I", head)[0]) if len(head) == 4 else b""


SPEAKER = Speaker()


class Handler(BaseHTTPRequestHandler):
    def cors(self):
        origin = self.headers.get("Origin")
        if origin and (origin in ORIGINS or "*" in ORIGINS):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Content-Encoding")
            self.send_header("Access-Control-Max-Age", "3600")

    def reply(self, code, payload):
        body = json.dumps(payload).encode()
        gz = "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gz:
            body = gzip.compress(body, 6)
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply_when_done(self, job):
        """Answer with the job's (code, payload). A browser gives up on a server that says nothing for five
        minutes: a long job starts its answer early and sends blanks, which JSON ignores, until it is done.
        The code is 200 by then, so the page looks at "error"."""
        try:
            return self.reply(*job.result(timeout=KEEP_ALIVE_S))
        except FutureTimeout:
            pass
        gz = "gzip" in (self.headers.get("Accept-Encoding") or "")
        pack = zlib.compressobj(6, zlib.DEFLATED, 31) if gz else None
        self.send_response(200)
        self.cors()
        self.send_header("Content-Type", "application/json")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        while True:
            try:
                payload = job.result(timeout=KEEP_ALIVE_S)[1]
                break
            except FutureTimeout:
                self.wfile.write(pack.compress(b" ") + pack.flush(zlib.Z_SYNC_FLUSH) if gz else b" ")
                self.wfile.flush()
        body = json.dumps(payload).encode()
        self.wfile.write(pack.compress(body) + pack.flush() if gz else body)

    def job_id(self):
        ident = (parse_qs(urlparse(self.path).query).get("job") or [""])[0]
        return ident if re.fullmatch(r"[0-9a-f-]{36}", ident) else None

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/health":
            return self.reply(200, {"ok": True, "blender": blender_version()})
        if self.path.split("?")[0] == "/blend":
            with JOBS_LOCK:
                entry = JOBS.get(self.job_id())
            if entry:
                return self.reply_when_done(entry[0])
        if self.path.split("?")[0] == "/say":
            return self.say((parse_qs(urlparse(self.path).query).get("text") or [""])[0].strip())
        self.reply(404, {"error": "not found"})

    def say(self, text):
        if not text or len(text) > 400:
            return self.reply(400, {"error": "Send ?text= with 1 to 400 characters."})
        try:
            body = SPEAKER.say(text)
        except (KeyError, OSError):
            body = b""
        if not body:
            return self.reply(503, {"error": "No voice here."})
        self.send_response(200)
        self.cors()
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Cache-Control", "public, max-age=604800")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        route = self.path.split("?")[0]
        if route not in ("/replay", "/plan", "/blend", "/lesson", "/view"):
            return self.reply(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return self.reply(413, {"error": "Extract must be between 1 byte and %d MB." % (MAX_BODY // 2 ** 20)})
        data = self.rfile.read(length)
        if (self.headers.get("Content-Encoding") or "").lower() == "gzip":
            data = gzip.decompress(data)
        if route == "/blend":
            step = data[:200].lstrip().startswith(STEP_MAGIC)
            if not step and not data.startswith(BLEND_MAGIC):
                return self.reply(400, {"error": "This is not a STEP or Blender (.blend) file."})
            name = (parse_qs(urlparse(self.path).query).get("name") or ["model.blend"])[0]

            def work():
                try:
                    with HEAVY:
                        return 200, (run_step if step else run_blend)(data, name)
                except subprocess.TimeoutExpired:
                    return 504, {"error": "Blender took longer than %d s on this file." % TIMEOUT}
                except Exception as e:
                    return 422, {"error": str(e), **({"detail": e.detail} if getattr(e, "detail", None) else {})}
            return self.reply_when_done(start_job(work, self.job_id()))
        if route == "/view":
            try:
                req = json.loads(data)
                if not isinstance(req.get("lesson", {}).get("steps"), list) or not isinstance(req.get("keys"), list):
                    raise ValueError
            except (ValueError, TypeError, AttributeError):
                return self.reply(400, {"error": "Send {lesson, outline, texts, keys} as JSON."})
            try:
                return self.reply(200, run_view(req))
            except subprocess.TimeoutExpired:
                return self.reply(504, {"error": "Blender took longer than %d s." % TIMEOUT})
            except Exception as e:
                return self.reply(422, {"error": str(e)[:300]})
        if route == "/lesson":
            try:
                req = json.loads(data)
                lesson = req["lesson"]
                if not isinstance(lesson, dict) or not isinstance(lesson.get("steps"), list):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                return self.reply(400, {"error": "Send {lesson, outline, texts} as JSON."})
            try:
                import recording_to_lesson
                return self.reply(200, recording_to_lesson.author_lesson(lesson, req.get("outline"), req.get("texts"),
                                                                        bool(req.get("draft")), req.get("ways")))
            except Exception as e:
                return self.reply(422, {"error": str(e)[:300]})
        if route == "/plan":
            try:
                req = json.loads(data)
                extract, plan = req["extract"], req["plan"]
                if not isinstance(plan, dict) or not isinstance(plan.get("features"), list) or len(plan["features"]) > 40:
                    return self.reply(400, {"error": "A plan needs 1-40 features."})
            except (ValueError, KeyError, TypeError):
                return self.reply(400, {"error": "Send {extract, plan} as JSON."})
            try:
                with HEAVY:
                    out = run_plan(extract, plan)
                return self.reply(200, out)
            except subprocess.TimeoutExpired:
                return self.reply(504, {"error": "Blender plan exceeded %d s." % TIMEOUT})
            except Exception as e:
                return self.reply(500, {"error": str(e)})
        try:
            extract = json.loads(data)
            if extract.get("format") != "excadmple-extract" or not isinstance(extract.get("features"), list):
                return self.reply(400, {"error": "Not an exCAMple F3D extract."})
        except ValueError:
            return self.reply(400, {"error": "Body is not JSON."})
        try:
            with HEAVY:
                out = run_replay(data)
            self.reply(200, out)
        except subprocess.TimeoutExpired:
            self.reply(504, {"error": "Blender replay exceeded %d s." % TIMEOUT})
        except Exception as e:
            self.reply(500, {"error": str(e)})

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print("replay service on :%d, Blender: %s" % (port, BLENDER), flush=True)
    ThreadingHTTPServer(("", port), Handler).serve_forever()
