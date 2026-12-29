"""A solid that csgfirst.py cannot take apart -> a CadQuery program by CADMAGEDDON (arXiv 2611.22563, MIT) -> shapes to teach.
rebuild(solid, folder) -> (shapes, likeness 0..1). step_to_blend.py calls it.

CADMAGEDDON's own program lies in $CADMAGEDDON (Dockerfile: a fixed version, with cadmageddon.patch and teaching_rules.md).
It speaks to a chat server; here that is a small one on this machine, which passes everything on to Gemini, counts the
money and stops at the limits: $CAD_MONEY dollars for a part, $CAD_MONEY_DAY for a day on this server.
On Cloud Run there is no key: the website asks Gemini with its own (its /api/cad), and knows this service by a token that
Google signs for it. Elsewhere $GEMINI_API_KEY is used; neither CADMAGEDDON nor the programs it writes can see it."""
import base64, datetime, glob, io, json, math, os, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get("CADMAGEDDON", "")
KEY = os.environ.get("GEMINI_API_KEY", "")
SITE = os.environ.get("AI_SITE", "https://excadmplefusion.vercel.app/api/cad")
CLOUD = bool(os.environ.get("K_SERVICE"))           # set by Cloud Run
MODEL = os.environ.get("CAD_MODEL", "gemini-3.8-flash")
PART, DAY = float(os.environ.get("CAD_MONEY", ".30")), float(os.environ.get("CAD_MONEY_DAY", "3"))
LEDGER = os.path.join(tempfile.gettempdir(), "cad_money.json")
SECONDS = 1200              # money is the real limit; a slow machine only needs longer
LIKE = .9                   # less than this is not the same part


class Refused(Exception): pass


def ready(): return bool(HOME and (KEY or CLOUD) and os.path.exists(os.path.join(HOME, "agent_run.py")))


def price():
    """dollars for a million tokens: new, repeated, written (Google doubles them on 2027-01-01)"""
    k = 1 if datetime.date.today() < datetime.date(2027, 1, 1) else 2
    return .75 * k, .075 * k, 3.75 * k


def spent_today(more=0.):
    today = datetime.date.today().isoformat()
    try: d = json.load(open(LEDGER))
    except (OSError, ValueError): d = {}
    total = (d.get("spent", 0) if d.get("day") == today else 0) + more
    if more: json.dump(dict(day=today, spent=total), open(LEDGER, "w"))
    return total


def small(data):
    """a picture as WebP: the website takes at most 4.5 MB at once"""
    from PIL import Image
    out = io.BytesIO(); Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB").save(out, "WEBP", quality=80); return base64.b64encode(out.getvalue()).decode()


def where_to_ask():
    """(address, headers)"""
    if KEY: return "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % MODEL, {"x-goog-api-key": KEY}
    r = urllib.request.Request("http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity?audience=" + SITE, headers={"Metadata-Flavor": "Google"})
    return SITE, {"Authorization": "Bearer " + urllib.request.urlopen(r, timeout=10).read().decode()}


def pieces(content):
    if isinstance(content, str): return [{"text": content}]
    out = []
    for p in content or []:
        if p["type"] == "text": out.append({"text": p["text"]})
        else:
            out.append({"inlineData": {"mimeType": "image/webp", "data": small(p["image_url"]["url"].split(",", 1)[1])}})
    return out


def ask(q):
    """one chat request, in Gemini's form -> its answer"""
    talk = []
    for m in q["messages"]:
        if m["role"] == "system": continue
        role = "model" if m["role"] == "assistant" else "user"; ps = pieces(m["content"]) or [{"text": " "}]
        if talk and talk[-1]["role"] == role: talk[-1]["parts"] += ps
        else: talk.append({"role": role, "parts": ps})
    body = {"contents": talk, "systemInstruction": {"parts": [p for m in q["messages"] if m["role"] == "system" for p in pieces(m["content"])]},
            "generationConfig": {"maxOutputTokens": q.get("max_tokens", 15000), "temperature": q.get("temperature", .2), "thinkingConfig": {"thinkingLevel": "medium"}}}
    for t in range(3):
        try:
            url, who = where_to_ask(); r = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **who})
            return json.load(urllib.request.urlopen(r, timeout=300))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or t == 2: raise
            time.sleep(8 * (t + 1))


class Chat(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def answer(self, code, o):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        S = self.server; q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if S.spent >= PART or spent_today() >= DAY: S.why = "money"; return self.answer(400, {"error": {"message": "the money limit is reached"}})
        t = time.time()
        try: a = ask(q)
        except Exception as e:                      # the key never stands in these messages
            S.why = "HTTP %s" % e.code if isinstance(e, urllib.error.HTTPError) else type(e).__name__
            return self.answer(400, {"error": {"message": S.why}})
        u = a.get("usageMetadata", {}); new, again, wrote = price()
        n, old = u.get("promptTokenCount", 0), u.get("cachedContentTokenCount", 0); out = u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
        cost = ((n - old) * new + old * again + out * wrote) / 1e6; S.spent += cost; spent_today(cost); S.calls += 1; S.waited += time.time() - t
        print("ai call %d: %d in, %d of them repeated, %d out, $%.4f so far" % (S.calls, n, old, out, S.spent), file=sys.stderr, flush=True)
        c = (a.get("candidates") or [{}])[0]; text = "".join(p.get("text", "") for p in c.get("content", {}).get("parts", []) if not p.get("thought"))
        self.answer(200, {"id": "x", "object": "chat.completion", "created": 0, "model": MODEL,
                          "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "length" if c.get("finishReason") == "MAX_TOKENS" else "stop"}],
                          "usage": {"prompt_tokens": n, "completion_tokens": out, "total_tokens": n + out}})


def write_program(solid, folder):
    """CADMAGEDDON's program for this solid: (the files of all its versions, dollars)"""
    import cadquery as cq
    stl = os.path.join(folder, "part.stl"); size = solid.BoundingBox().DiagonalLength
    cq.exporters.export(cq.Workplane(obj=solid), stl, tolerance=size * 1e-4, angularTolerance=.1)
    chat = ThreadingHTTPServer(("127.0.0.1", 0), Chat); chat.spent = chat.waited = 0.; chat.calls = 0; began = time.time(); chat.why = None
    threading.Thread(target=chat.serve_forever, daemon=True).start()
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}; env.update(PYVISTA_OFF_SCREEN="true", KEEP_REASONING="30", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", LP_NUM_THREADS="1", VTK_SMP_MAX_THREADS="1", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
    log = open(os.path.join(folder, "agent.txt"), "w")
    try:
        # One thread for each tool: with more they wait for each other, several times slower on Cloud Run.
        # Nothing is shortened on the way: what was said stays the same, and repeated words cost a tenth
        p = subprocess.Popen(["xvfb-run", "-a", sys.executable, os.path.join(HOME, "agent_run.py"), "--mesh", stl, "--out", os.path.join(folder, "ai"), "--no-export",
                              "--base-url", "http://127.0.0.1:%d/v1" % chat.server_port, "--model", MODEL, "--api-key", "none", "--context-window", "250000",
                              "--max-calls", "30", "--keep-outputs", "30", "--keep-image-commands", "30", "--keep-images", "30"],
                             cwd=HOME, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=env, start_new_session=True)
        try: p.wait(SECONDS)
        except subprocess.TimeoutExpired: os.killpg(p.pid, 9); p.wait()
    finally: chat.shutdown(); log.close()
    print("ai: %d s, %d of them waiting for its answers" % (time.time() - began, chat.waited), file=sys.stderr)
    log = os.path.join(folder, "ai", "part", "agent.log")
    if os.path.exists(log): print(open(log).read()[-6000:], file=sys.stderr)
    run = os.path.join(folder, "ai", "part", "run"); made = sorted(glob.glob(os.path.join(run, ".m2c_history", "reconstruction", "*.py")))
    if not made:
        raise Refused("The AI's limit for today is reached. Try again tomorrow." if chat.why == "money" and spent_today() >= DAY else
                      "The AI's credit has run out. Add funds in Google AI Studio, then try again." if chat.why == "HTTP 402" else
                      "The AI could not be reached. Try again later." if chat.why and chat.why != "money" else "This shape cannot be turned into steps yet.")
    return made, chat.spent


def likeness(shapes, solid):
    """the volume both have, as a part of the volume either has"""
    import numpy as np, trimesh, csgfirst as C
    def mesh(s):
        s = s.copy(); v, f = s.tessellate(solid.BoundingBox().DiagonalLength * 1e-3, .15); return trimesh.Trimesh([C.arr(q) for q in v], f, process=True)
    body = {}
    for k, q in enumerate(shapes):
        p = q["plain"]; one = mesh(C.solid_of(p)); all_ = [one]; g = p.get("ring")
        if one.volume < 0: one.invert()
        for i in range(1, g["n"] if g else 1):
            m = one.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(2 * math.pi * i / g["n"], g["axis"], g["center"])); all_.append(m)
        if not q["op"]: body[k] = trimesh.boolean.union(all_, engine="manifold") if len(all_) > 1 else one; continue
        for j in p.get("cuts") or list(body): body[j] = trimesh.boolean.difference([body[j]] + all_, engine="manifold")
    made = trimesh.boolean.union(list(body.values()), engine="manifold") if len(body) > 1 else next(iter(body.values())); real = mesh(solid)
    both = trimesh.boolean.intersection([made, real], engine="manifold").volume
    return float(both / (made.volume + real.volume - both))


def best(made, solid):
    """[(shapes, likeness)] of the versions that can be taught and come close to the closest. The last is the one to take: a key way
    is a small part of the volume, and the version with it may even fit a little worse than the one before."""
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
    def one(f):
        out = f[:-3] + ".shapes"
        try: r = subprocess.run([sys.executable, os.path.join(HERE, "program_to_shapes.py"), f, out], capture_output=True, text=True, timeout=120, env=env)
        except subprocess.TimeoutExpired: return None
        return json.load(open(out)) if os.path.exists(out) else print(os.path.basename(f), r.stderr[-200:], file=sys.stderr)
    with ThreadPoolExecutor(3) as pool: every = [p for p in pool.map(one, made[-9:]) if p]
    found = []
    for p in every:
        try: found.append((p, likeness(p, solid)))
        except Exception as e: print("ai: not compared: %s" % str(e)[:200], file=sys.stderr)
    top = max((q for _, q in found), default=0)
    return [(p, q) for p, q in found if q > top - .02]


def rebuild(solid, folder):
    if not ready(): raise Refused("This shape cannot be turned into steps yet.")
    if spent_today() >= DAY: raise Refused("The AI's limit for today is reached. Try again tomorrow.")
    os.makedirs(folder, exist_ok=True)
    made, money = write_program(solid, folder); found = best(made, solid)
    print("ai: $%.2f, versions %s" % (money, [(len(p), round(q, 3)) for p, q in found]), file=sys.stderr)
    if not found: raise Refused("This shape cannot be turned into steps yet.")
    shapes, same = found[-1]
    if same < LIKE: raise Refused("The AI's version of this part differs too much from the original (%d%% the same)." % round(same * 100))
    return shapes, same
