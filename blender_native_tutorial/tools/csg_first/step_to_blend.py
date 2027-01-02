"""One STEP file -> a .blend with a recording, ready for the Studio (f3d_replay/server.py runs this for an uploaded STEP file).
  python step_to_blend.py model.step out.blend BLENDER [seconds]      (a Python with cadquery)
Bodies that are the same part (same.py) are worked out once; to_blend.py makes one of them and copies it to the other places.
Every part is taken apart by csgfirst.py, anew for each file; where it finds no way, by layers.py. A part neither gets is shown finished,
in a colour of its own.
Prints "STEP {...}" at the end: what is made, how close it is, and what is only shown."""
import json, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
import ai_program, repeats, same, small, teeth, understand

HERE = os.path.dirname(os.path.abspath(__file__))
CLOSE = .99         # as close as this, nothing else is tried
DRAWN = .95         # as close as this, outlines a person would draw are good enough (rounded edges are left out)
MANY = 60           # more to draw than this: outlines pulled up may be shorter
AGAIN = 90          # seconds for the second try
ENOUGH = 600        # after so many seconds no second try begins, so that a file with many parts comes to an end
LIKE = .9           # less like the original than this is not taught
MOST_FACES = 8000   # of a part that is only shown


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


def strokes(pieces):
    """about how much there is to draw: the sides of every outline, and four actions for a cube or a cylinder"""
    return sum(len(p["plain"].get("path", "four")) for p in pieces or ())


def by_copies(done, solid):
    """the same result with equal shapes made once and copied (teeth.py, repeats.py), if that stays as close"""
    info, pieces, like = done
    if not pieces: return done
    few = repeats.together(teeth.easier(pieces), solid.BoundingBox().DiagonalLength)
    if few == pieces: return done
    try: close = ai_program.likeness(few, solid)
    except Exception: return done
    return (info, few, close) if close >= min(like, CLOSE) - .01 else done


def in_new_order(done, pieces, solid):
    """the same result as the AI ordered it (understand.py), if that is still the same part"""
    info, before, like = done
    if pieces is before: return done
    try: close = ai_program.likeness(pieces, solid)
    except Exception: return done
    return (info, pieces, close) if close >= min(like, CLOSE) - .005 else done


def with_lumps(done, solid):
    """the same result with the small parts it forgot, such as pins (small.py)"""
    info, pieces, like = done
    if not pieces or not LIKE <= like < 1: return done
    try: more = small.with_lumps(pieces, solid); close = ai_program.likeness(more, solid) if more is not pieces else 0
    except Exception as e: print("small parts not looked for: %s" % str(e)[:200], file=sys.stderr); return done
    return (info, more, close) if close >= like else done


def by_layers(solid, stem):
    """as take_apart(), outlines pulled up one on the other (layers.py)"""
    solid.exportStep(stem + ".step")
    try:
        subprocess.run([sys.executable, os.path.join(HERE, "layers.py"), stem + ".step", stem + ".json"], capture_output=True, timeout=3 * AGAIN)
        return {"shapes_way": "layers"}, *json.load(open(stem + ".json"))
    except (subprocess.TimeoutExpired, OSError, ValueError): return {}, None, 0


def finished(solid):
    """a body as a plain mesh, coarse enough for the lesson to carry"""
    size = solid.BoundingBox().DiagonalLength
    for part, bend in ((2e-3, .3), (5e-3, .5), (1e-2, .8), (3e-2, 1.2)):
        v, f = solid.copy().tessellate(size * part, bend)
        if len(f) <= MOST_FACES: break
    return {"v": [[round(c, 4) for c in p.toTuple()] for p in v], "f": [list(t) for t in f]}


def called(name, taken):
    """the part's name in the file, as words; a plain one where the file has none"""
    name = re.sub(r"(?i)^open cascade step translator[\d. ]*$", "", re.sub(r"[\s_]+", " ", name).strip()) or "Part"       # what the CAD kernel writes when nobody gave a name
    name = name[0].upper() + name[1:40]; k = 2; full = name
    while full in taken: full = "%s %d" % (name, k); k += 1
    taken.add(full); return full


def main():
    src, out, blender = sys.argv[1:4]; seconds = float(sys.argv[4]) if len(sys.argv) > 4 else 30
    begun = time.time()
    try: bodies = same.read(src)
    except Exception: raise SystemExit("This STEP file could not be read.")
    bodies = [b for b in bodies if b[1].Volume() > 0]      # below 0: a broken copy
    if not bodies: raise SystemExit("There is no solid body in this STEP file.")
    bodies = [bodies[i] for i in same.by_place([s for _, s in bodies])]
    groups = sorted(same.kinds([s for _, s in bodies]), key=lambda g: -bodies[g[0][0]][1].Volume()); solids = [bodies[g[0][0]][1] for g in groups]
    with tempfile.TemporaryDirectory() as tmp:
        with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
            done = list(pool.map(lambda k: by_copies(take_apart(solids[k], os.path.join(tmp, "s%d" % k), seconds), solids[k]), range(len(solids))))
            unsure = [k for k in range(len(solids)) if done[k][2] < CLOSE or strokes(done[k][1]) > MANY]; good = set()        # these also as a person draws them
            for k, d in zip(unsure, pool.map(lambda k: by_copies(by_layers(solids[k], os.path.join(tmp, "l%d" % k)), solids[k]), unsure)):
                if d[2] >= LIKE and (d[2] > done[k][2] or d[2] > done[k][2] - .02 and strokes(d[1]) < strokes(done[k][1])): done[k] = d
                if done[k][0].get("shapes_way") == "layers" and d[2] >= DRAWN: good.add(k)
            again = [(k, seed) for k in unsure if k not in good and done[k][2] < CLOSE for seed in (2, 3)]
            more = lambda q: take_apart(solids[q[0]], os.path.join(tmp, "s%d_%d" % q), AGAIN, q[1]) if time.time() - begun < ENOUGH else ({}, None, 0)
            for (k, _), d in zip(again, pool.map(more, again)):
                if d[2] > done[k][2]: done[k] = by_copies(d, solids[k])
            done = list(pool.map(with_lumps, done, solids))
        good = [k for k in range(len(solids)) if done[k][1] and done[k][2] >= LIKE]        # taken apart; now as a person sees it
        for k, ps in zip(good, understand.understood([(bodies[groups[k][0][0]][0], len(groups[k]), done[k][1]) for k in good])): done[k] = in_new_order(done[k], ps, solids[k])
        kinds, taken, made = [], set(), []; box = [b.BoundingBox() for _, b in bodies]
        whole = sum((max(getattr(b, k + 'max') for b in box) - min(getattr(b, k + 'min') for b in box)) ** 2 for k in 'xyz') ** .5      # the size of the model
        for k, (g, (_, pieces, like)) in enumerate(zip(groups, done)):
            can = bool(pieces) and like >= LIKE
            if can: made.append(k)
            kinds.append(dict(name=called(min((bodies[i][0] for i, _ in g), key=len), taken) if len(groups) > 1 else "", at=[m.tolist() for _, m in g], low=min(bodies[i][1].BoundingBox().zmin for i, _ in g), whole=whole,
                              **({"pieces": [dict(op=p["op"], plain=p["plain"]) for p in pieces]} if can else {"mesh": finished(solids[k])})))
        if not made: raise SystemExit("This shape cannot be turned into steps yet.")
        json.dump(kinds, open(os.path.join(tmp, "all.kinds"), "w"))
        r = subprocess.run([blender, "-b", "-t", "1", "--factory-startup", "--python", os.path.join(HERE, "to_blend.py"), "--",
                            os.path.join(tmp, "all.kinds"), os.path.abspath(out)], capture_output=True, text=True)
    if not os.path.exists(out): raise SystemExit("Blender could not make the shapes. " + (r.stdout + r.stderr)[-300:])
    print("STEP", json.dumps({"bodies": sum(len(g) for g in groups), "kinds": len(kinds), "shapes": sum(len(kinds[k]["pieces"]) for k in made),
                              "shown": [q["name"] for q in kinds if "mesh" in q], "same": round(min(done[k][2] for k in made), 4),
                              "rounding_left_out": any(done[k][0].get("shapes_way") in ("simple unrounded", "unrounded", "layers") for k in made)}))


if __name__ == "__main__":
    main()
