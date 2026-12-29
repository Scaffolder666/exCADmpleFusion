"""One STEP file -> a .blend with a recording, ready for the Studio (f3d_replay/server.py runs this for an uploaded STEP file).
  python step_to_blend.py model.step out.blend BLENDER [seconds]      (a Python with cadquery)
Every solid is taken apart by csgfirst.py, worked out anew for each file; to_blend.py makes the shapes in Blender. That costs nothing.
Where the result is not close enough, or has an outline nobody would draw, an AI tries too (ai_program.py), and the closer one is used.
Bodies that neither of them gets are left out. Prints "STEP {...}" at the end: what was made, how close it is, and what was left out."""
import json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import cadquery as cq
import ai_program

HERE = os.path.dirname(os.path.abspath(__file__))
MOST = 12           # solids in one file
MOST_AI = 1         # of them, for the AI: each costs money
MOST_SIDES = 24     # an outline with more is for nobody to draw
CLOSE = .99         # as close as this, nothing else is tried
AGAIN = 90          # seconds for the second try, which still costs nothing


def take_apart(solid, stem, seconds, seed=1):
    """({csgfirst's report}, its shapes or None, how close they are to the solid 0..1)"""
    solid.exportStep(stem + ".step")
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "csgfirst.py"), stem + ".step", stem + ".json", str(seconds), str(seed)],
                       capture_output=True, timeout=seconds * 3, env=env)
        info = json.load(open(stem + ".json")); pieces = json.load(open(stem + ".shapes")) if os.path.exists(stem + ".shapes") else None
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return {}, None, 0
    if not pieces: return info, None, 0
    if info["shapes_way"] == "simple unrounded" or info["shapes_iou"] > .99999 and info["shapes_way"] != "unrounded": return info, pieces, 1
    try: return info, pieces, ai_program.likeness(pieces, solid)
    except Exception as e: print("not compared: %s" % str(e)[:200], file=sys.stderr); return info, None, 0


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
            again = [(k, seed) for k in range(len(solids)) if done[k][2] < CLOSE for seed in (2, 3)]
            for (k, _), d in zip(again, pool.map(lambda q: take_apart(solids[q[0]], os.path.join(tmp, "s%d_%d" % q), AGAIN, q[1]), again)):
                if d[2] > done[k][2]: done[k] = d
        long = lambda ps: any(len(p["plain"].get("path", ())) > MOST_SIDES for p in ps or ())
        hard = sorted((k for k, (_, p, like) in enumerate(done) if long(p) or like < CLOSE), key=lambda k: done[k][2]); why = None
        for k in hard[:MOST_AI] if ai_program.ready() else ():
            try: shapes, like = ai_program.rebuild(solids[k], os.path.join(tmp, "ai%d" % k))
            except ai_program.Refused as e: why = str(e)
            except Exception as e: print("ai: %s: %s" % (type(e).__name__, str(e)[:300]), file=sys.stderr)
            else:
                if long(done[k][1]) or like > done[k][2]: done[k] = ({"way": "ai"}, shapes, like)
        made = [k for k, (_, p, like) in enumerate(done) if p and like >= ai_program.LIKE]
        if not made: raise SystemExit(why or "This shape cannot be turned into steps yet.")
        pieces = []
        for k in made:
            first = len(pieces)
            for p in done[k][1]:
                p["plain"]["cuts"] = [i + first for i in p["plain"].get("cuts") or ()]
                pieces.append(dict(op=p["op"], plain=p["plain"], body=k + 1 if len(done) > 1 else 0))
        json.dump(pieces, open(os.path.join(tmp, "all.shapes"), "w"))
        r = subprocess.run([blender, "-b", "-t", "1", "--factory-startup", "--python", os.path.join(HERE, "to_blend.py"), "--",
                            os.path.join(tmp, "all.shapes"), os.path.abspath(out)], capture_output=True, text=True, timeout=300)
    if not os.path.exists(out): raise SystemExit("Blender could not make the shapes. " + (r.stdout + r.stderr)[-300:])
    print("STEP", json.dumps({"bodies": len(solids), "shapes": len(pieces), "left_out": len(solids) - len(made),
                              "same": round(min(done[k][2] for k in made), 4), "ai": any(done[k][0].get("way") == "ai" for k in made),
                              "rounding_left_out": any(done[k][0].get("shapes_way") in ("simple unrounded", "unrounded") for k in made)}))


if __name__ == "__main__":
    main()
