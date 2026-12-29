"""One STEP file -> a .blend with a recording, ready for the Studio (f3d_replay/server.py runs this for an uploaded STEP file).
  python step_to_blend.py model.step out.blend BLENDER [seconds]      (a Python with cadquery)
Every solid is taken apart by csgfirst.py, worked out anew for each file; to_blend.py makes the shapes in Blender.
A solid it cannot take apart, or only with an outline nobody would draw, goes to an AI (ai_program.py), if the service can reach it.
Prints "STEP {...}" at the end: what was made, and what was left out."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import cadquery as cq
import ai_program

HERE = os.path.dirname(os.path.abspath(__file__))
MOST = 12           # solids in one file
MOST_AI = 1         # of them, for the AI: each costs money
MOST_SIDES = 24     # an outline with more is for nobody to draw


def take_apart(solid, stem, seconds):
    """({csgfirst's report}, its shapes or None)"""
    solid.exportStep(stem + ".step")
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "csgfirst.py"), stem + ".step", stem + ".json", str(seconds)],
                       capture_output=True, timeout=seconds * 3, env=env)
        info = json.load(open(stem + ".json")); pieces = json.load(open(stem + ".shapes")) if os.path.exists(stem + ".shapes") else None
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return {}, None
    good = info.get("iou", 0) > .99999 or info.get("way") == "simple unrounded"
    return info, pieces if good else None


def main():
    src, out, blender = sys.argv[1:4]; seconds = float(sys.argv[4]) if len(sys.argv) > 4 else 30
    try: solids = cq.importers.importStep(src).val().Solids()
    except Exception: raise SystemExit("This STEP file could not be read.")
    if not solids: raise SystemExit("There is no solid body in this STEP file.")
    if len(solids) > MOST: raise SystemExit("This STEP file has %d bodies. Up to %d work for now." % (len(solids), MOST))
    solids.sort(key=lambda s: -s.Volume())
    with tempfile.TemporaryDirectory() as tmp:
        with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            done = list(pool.map(lambda k: take_apart(solids[k], os.path.join(tmp, "s%d" % k), seconds), range(len(solids))))
        long = lambda ps: ps is None or any(len(p["plain"].get("path", ())) > MOST_SIDES for p in ps)
        hard = [k for k, (_, p) in enumerate(done) if long(p)]; same = None; why = None
        if hard and len(hard) <= MOST_AI and ai_program.ready():
            for k in hard:
                try: shapes, same = ai_program.rebuild(solids[k], os.path.join(tmp, "ai%d" % k)); done[k] = ({"way": "ai"}, shapes)
                except ai_program.Refused as e: why = str(e)
                except Exception as e: print("ai: %s: %s" % (type(e).__name__, str(e)[:300]), file=sys.stderr)
        missing = [k + 1 for k, (_, p) in enumerate(done) if p is None]
        if missing and len(solids) == 1:
            raise SystemExit(why or "This shape cannot be turned into steps yet.")
        if missing:
            raise SystemExit("%d of the %d bodies cannot be turned into steps yet." % (len(missing), len(solids)))
        pieces = []
        for k, (_, ps) in enumerate(done):
            first = len(pieces)
            for p in ps:
                p["plain"]["cuts"] = [i + first for i in p["plain"].get("cuts") or ()]
                pieces.append(dict(op=p["op"], plain=p["plain"], body=k + 1 if len(done) > 1 else 0))
        json.dump(pieces, open(os.path.join(tmp, "all.shapes"), "w"))
        r = subprocess.run([blender, "-b", "-t", "1", "--factory-startup", "--python", os.path.join(HERE, "to_blend.py"), "--",
                            os.path.join(tmp, "all.shapes"), os.path.abspath(out)], capture_output=True, text=True, timeout=300)
    if not os.path.exists(out): raise SystemExit("Blender could not make the shapes. " + (r.stdout + r.stderr)[-300:])
    print("STEP", json.dumps({"bodies": len(solids), "shapes": len(pieces), "ai_same": same,
                              "rounding_left_out": any(i.get("way") == "simple unrounded" for i, _ in done)}))


if __name__ == "__main__":
    main()
