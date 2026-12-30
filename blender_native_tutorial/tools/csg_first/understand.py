"""After a part is taken apart: what would a person make of these shapes? The program measures (which shapes repeat, what goes through what),
the AI thinks: in which order somebody would make them, and what they would call them. It sees a list in words, never changes a shape, and
costs one short question for a file. An answer that breaks a rule is not used for that part."""
import json, re, sys, urllib.request
import numpy as np
import ai_program, repeats

SECONDS = 60
ASK = """You plan how a beginner rebuilds machine parts in Blender. A program has already taken each part apart into simple shapes that are added
or that cut. Read each part as an experienced designer would: what is the main body, what belongs together, what is one idea.

For each part give the order of ALL its shapes and a name for each.
Order: the main body first, then what is added to it, large before small, then what cuts. Shapes that make one feature (a hole and the wider
hole round its end) follow each other. A shape that cuts comes after every shape in its "through" list.
Names: one to three plain English words for what a person sees, or what it is for when the list makes that certain ("Screw holes", "Air holes",
"Pocket", "Side wall"). Plural for a repeated shape. No numbers, no names of files, no two equal names in a part. If in doubt, say what it looks like.

Answer with JSON only: {"parts": [{"part": 0, "shapes": [{"id": 0, "name": "Base plate"}]}]}"""


def told(k, q, low):
    """one shape in words and round numbers"""
    p = q["plain"]; r = lambda v: [round(float(c), 1) for c in v]; at = np.array(p.get("center") or p["start"]) - low
    d = dict(id=k, does="cuts" if q["op"] else "is added", shape={"turned": "outline turned round an axis", "outline": "outline pulled up"}.get(p["shape"], p["shape"]), at=r(at))
    if "size" in p: d["size"] = r(p["size"])
    if "radius" in p: d.update(diameter=round(2 * p["radius"], 1), length=round(p["depth"], 1))
    if p["shape"] == "outline":
        P = np.array([s["to"] for s in p["path"]]); d.update(sides=len(P), box=r(np.ptp(np.vstack([P, P + np.array(p["vec"])]), axis=0)), pulled=round(float(np.linalg.norm(p["vec"])), 1))
    if "grid" in p: d["repeated"] = "%s, %s mm apart" % (" x ".join(map(str, p["grid"]["n"])), " and ".join("%.1f" % np.linalg.norm(v) for v in p["grid"]["step"]))
    if "ring" in p: d["repeated"] = "%d round a circle" % p["ring"]["n"]
    if q["op"]: d["through"] = p.get("cuts", [])
    return d


def asked(parts):
    """the AI's answer for [(name, pieces)] as {part: [(id, name)]}"""
    say = [dict(part=i, name_in_file=n, copies=c, shapes=[told(k, q, np.min([np.array(q["plain"].get("center") or q["plain"]["start"]) for q in ps], axis=0)) for k, q in enumerate(ps)]) for i, (n, c, ps) in enumerate(parts)]
    body = {"contents": [{"role": "user", "parts": [{"text": json.dumps(say)}]}], "systemInstruction": {"parts": [{"text": ASK}]},
            "generationConfig": {"temperature": .2, "responseMimeType": "application/json", "maxOutputTokens": 20000, "thinkingConfig": {"thinkingLevel": "low"}}}
    url, who = ai_program.where_to_ask()
    a = json.load(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **who}), timeout=SECONDS))
    u = a.get("usageMetadata", {}); new, _, wrote = ai_program.price(); cost = (u.get("promptTokenCount", 0) * new + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * wrote) / 1e6
    ai_program.spent_today(cost); print("understand: $%.4f" % cost, file=sys.stderr)
    text = "".join(p.get("text", "") for p in a["candidates"][0]["content"]["parts"] if not p.get("thought"))
    return {q["part"]: [(s["id"], s["name"]) for s in q["shapes"]] for q in json.loads(text)["parts"]}


def in_order(pieces, plan):
    """the pieces in the AI's order and with its names, or None when the answer breaks a rule"""
    ids = [i for i, _ in plan]
    if sorted(ids) != list(range(len(pieces))) or pieces[ids[0]]["op"]: return None
    named = [dict(q, plain=dict(q["plain"])) for q in pieces]; taken = set()
    for k, name in plan:
        name = re.sub(r"[^A-Za-z -]", "", str(name)).strip()[:30]
        if name and name.lower() not in taken: named[k]["plain"]["name"] = name[0].upper() + name[1:].lower(); taken.add(name.lower())
    out = repeats.put(named, ids)
    return None if any(i > n for n, q in enumerate(out) for i in q["plain"].get("cuts", ())) else out


def understood(parts):
    """[(name, how many of it, pieces)] -> the pieces of each as a person would make them; as they came when the AI cannot be asked"""
    out = [ps for _, _, ps in parts]; many = [i for i, ps in enumerate(out) if len(ps) > 1]
    if not many or not (ai_program.KEY or ai_program.CLOUD) or ai_program.spent_today() >= ai_program.DAY: return out
    for last in (False, True):
        try: plans = asked([parts[i] for i in many]); break
        except Exception as e:                          # a busy moment: once more
            print("understand: not asked: %s" % type(e).__name__, file=sys.stderr)
            if last: return out
    for n, i in enumerate(many):
        try: out[i] = in_order(out[i], plans[n]) or out[i]
        except (KeyError, IndexError, TypeError): pass
    return out
