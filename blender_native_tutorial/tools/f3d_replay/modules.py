"""One table of modules for a lesson (user decision 2026-12-31): each module does one thing, and all it needs stands together.
The program makes the table from this template; the AI only names the modules (/api/wording) and groups the parts into chapters
(/api/assemble); the author may cut them differently in the Studio. The Studio's sections and the player's card both read it.
  {"id", "kind", "title", "why", "parts": [object ids], "needs": [module ids], "step_ids", "skills": [...]}
Each step also carries its "skill" (user decision 2027-01-01): what is learned by it, whatever part it is done on. Drawing one
outline or another is the same skill. Nothing shows it yet; it is for teaching that counts how often a skill was used."""
import re

# what a learner does in each kind of module, and its title until the AI or the author names it
KINDS = {
    "make": "Make the %s",
    "round": "Round the %s",
    "cut": "Cut the %s",
    "repeat": "Repeat the %s",
    "join": "Join the %s",
    "copy": "Copy the %s",
    "set": "Copy the whole set%.0s",       # the parts of it have names of their own
    "given": "%s, in place already",
}
AGAIN = "Go on with the %s"       # a person shapes a part, rounds it, and shapes it further
BY_MODIFIER = {"BOOLEAN": "cut", "ARRAY": "repeat", "MIRROR": "repeat", "BEVEL": "round", "SUBSURF": "round", "WEIGHTED_NORMAL": "round"}
BY_OPERATOR = {"mesh.bevel": "round", "object.join": "join", "object.apply_all": "join", "object.duplicate": "copy",
               "object.duplicate_linked": "copy", "object.part_given": "given"}
SKILLS = {          # the Blender operator -> the skill
    "start": ("object.primitive_add", "object.primitive_draw", "object.part_add", "object.curve_add"),
    "outline": ("mesh.draw_outline", "curve.extrude_move", "curve.point_move"),
    "pull": ("mesh.extrude_region_move", "mesh.extrude_region", "mesh.extrude_region_shrink_fatten"),
    "inset": ("mesh.inset",),
    "turn round": ("mesh.spin",),
    "round": ("mesh.bevel", "object.shade_smooth", "object.shade_smooth_by_angle", "object.shade_auto_smooth", "object.subdivision_set"),
    "divide": ("mesh.loopcut_slide", "mesh.subdivide"),
    "close": ("mesh.edge_face_add", "mesh.merge"),
    "sides": ("mesh.normals_make_consistent",),
    "cut": ("mesh.intersect_boolean",),
    "copy": ("object.duplicate", "object.duplicate_linked", "mesh.duplicate_move"),
    "apply": ("object.apply_all", "object.transform_apply"),
    "join": ("object.join",),
    "given": ("object.part_given",),
}
SKILL_OF = {op: skill for skill, ops in SKILLS.items() for op in ops}
MOVES = {"translate": "move", "rotate": "rotate", "resize": "scale"}
BY_SETTING = {("BOOLEAN", "UNION"): "join", ("BOOLEAN", "INTERSECT"): "intersect", ("SCREW", None): "turn round", ("SOLIDIFY", None): "thicken"}
FOLLOWS = ("object.transform", "object.transform_apply", "mesh.normals_make_consistent")      # belongs to what was done just before
SAY = {"BOOLEAN": "Add a Boolean to the %s. It cuts.", "ARRAY": "Add an Array to the %s. It makes copies in a row.", "MIRROR": "Add a Mirror to the %s."}


def _kinds(steps):
    """the kind of each step, and the part its module is about (what cuts, not what is cut)"""
    types = {(st["object"], st["args"]["name"]): st["args"]["type"] for st in steps if st["operator"] == "object.modifier_add"}
    tool = {(st["object"], st["args"]["name"]): v["part"] for st in steps if st["operator"] == "object.modifier_set"
            for v in st["args"]["settings"].values() if isinstance(v, dict) and v.get("part")}
    out = []
    for st in steps:
        op, a, ob = st["operator"], st.get("args") or {}, st.get("object")
        kind, about = BY_OPERATOR.get(op, "make"), ob
        if op.startswith("object.modifier"):
            kind = BY_MODIFIER.get(types.get((ob, a.get("name"))), "make")
            if kind == "cut":
                about = tool.get((ob, a["name"]), ob)
        elif op == "mesh.spin" and a.get("dupli"):
            kind = "repeat"
        elif kind == "copy":
            kind, about = ("set", ob) if a.get("with") else (kind, a.get("source", ob))
        elif op in FOLLOWS and out and out[-1][2] == ob:
            kind, about = out[-1][:2]
        out.append((kind, about, ob))
    first = {}              # a copy of a copy is still the same part
    for st in steps:
        if BY_OPERATOR.get(st["operator"]) == "copy":
            first[st["object"]] = first.get(st["args"].get("source"), st["args"].get("source"))
    return [(k, first.get(about, about) if k == "copy" else about) for k, about, _ in out]


def skills(steps):
    """The skill of each step, in order."""
    added = {(st["object"], st["args"]["name"]): st["args"].get("type") for st in steps if st["operator"] == "object.modifier_add"}
    how = {(st["object"], st["args"]["name"]): st["args"]["settings"]["operation"] for st in steps
           if st["operator"] in ("object.modifier_add", "object.modifier_set") and (st["args"].get("settings") or {}).get("operation")}
    out = []
    for st in steps:
        op, a = st["operator"], st.get("args") or {}
        if op.startswith("object.modifier"):
            key = (st.get("object"), a.get("name"))
            kind = added.get(key)
            out.append(BY_SETTING.get((kind, how.get(key))) or BY_MODIFIER.get(kind, "other"))
        elif op == "mesh.spin" and a.get("dupli"):
            out.append("repeat")
        else:
            out.append(SKILL_OF.get(op) or MOVES.get(a.get("transform") or op.rpartition(".")[2], "other"))
    return out


def mark(lesson):
    """Writes the skill on every step, and on every module the skills it uses."""
    for st, skill in zip(lesson["steps"], skills(lesson["steps"])):
        st["skill"] = skill
    of = {st["id"]: st["skill"] for st in lesson["steps"]}
    for m in lesson.get("modules") or ():
        m["skills"] = list(dict.fromkeys(of[i] for i in m["step_ids"]))


MANY = {"lens": "lens", "gas": "gas", "series": "series", "shelves": "shelf", "halves": "half", "leaves": "leaf", "knives": "knife", "axes": "axis"}


def one_of(name):
    """'Backrest slats' -> 'Backrest slat': what one of several equal parts is called (same as Emphasis.oneOf on the website)"""
    last = re.search(r"[A-Za-z]+$", name)
    w = last.group().lower() if last else ""
    if w in MANY:
        new = MANY[w]
    elif len(w) < 4 or not w.endswith("s") or w[-2] in "suiao":
        return name
    else:
        new = w[:-3] + "y" if w.endswith("ies") else w[:-2] if re.search(r"(x|ch|sh|ss)es$", w) else w[:-1]
    return name[:last.start()] + last.group()[:1] + new[1:]


def short(name, group=""):
    """'Body chassis lower body' of the group 'Body chassis' -> 'lower body'"""
    name = re.sub(r"\.\d{3}$", "", str(name))
    rest = (name[len(group):].strip() if group and name.lower().startswith(group.lower()) else "") or name
    return rest[:1].lower() + rest[1:] if rest[1:2].islower() else rest


def _modifier(st):
    """the Studio's name for a step that adds a saved modifier"""
    return "mod:%s:%s" % (st["part"], st["args"]["name"]) if st["operator"] == "object.modifier_add" else None


def table(steps, groups=(), cuts=None, chapters=()):
    """The modules of the ordered steps. cuts: [{"first": a recorded action, "title", "why"}], where the author's sections begin.
    chapters: the ids of the steps that begin one."""
    kinds, called = _kinds(steps), {st["object"]: st["part"] for st in steps}
    group = {p: g["title"] for g in groups or () for p in g["parts"]}
    begins = {}
    for c in cuts or ():
        i = next((i for i, st in enumerate(steps) if str(c.get("first")) in (str(st.get("rec")), _modifier(st))), None)
        if i is not None:
            begins.setdefault(i, c)
    runs = []
    for i, st in enumerate(steps):
        new = i in begins if begins else kinds[i] != kinds[i - 1]
        if not runs or new or st["id"] in chapters or st.get("group_index") != steps[i - 1].get("group_index"):      # never across two chapters
            runs.append([])
        runs[-1].append(i)
    out, made = [], {}
    for n, run in enumerate(runs):
        kind, about = kinds[run[0]]
        mine = begins.get(run[0]) or {}
        again = [w["object"] for i in run for w in (steps[i].get("args") or {}).get("with") or ()]        # copied in the same go
        parts = list(dict.fromkeys([about, *(steps[i]["object"] for i in run), *again]))
        name = short(called.get(about, about), group.get(called.get(about), ""))
        out.append({"id": "m%d" % (n + 1), "kind": kind, "title": str(mine.get("title") or (AGAIN if kind == "make" and about in made else KINDS[kind]) % name)[:80], "why": str(mine.get("why") or "")[:300],
                    "parts": parts, "needs": sorted({made[p] for p in parts if p in made}, key=lambda m: int(m[1:])),
                    "step_ids": [steps[i]["id"] for i in run]})
        out[-1]["title"] = out[-1]["title"][:1].upper() + out[-1]["title"][1:]
        for p in parts:
            made[p] = out[-1]["id"]
    return out


def say_all(steps, groups=()):
    """every step has a sentence: the one of the same action just before, or a plain one"""
    group = {p: g["title"] for g in groups or () for p in g["parts"]}
    before = None
    for st in steps:
        if not st.get("do"):
            name = short(st["part"], group.get(st["part"], ""))
            if before and before.get("title") == st.get("title") and before["object"] == st["object"]:
                st["do"] = before["do"]
            elif st["operator"] == "object.modifier_add":
                st["do"] = SAY.get(st["args"]["type"], "Add this modifier to the %s.") % name
            elif st["operator"] != "object.part_given":
                said = re.sub(r"\s*\([^)]*\)", "", str(st.get("title") or "")).strip().rstrip(".")
                for p in sorted({s["part"] for s in steps}, key=len, reverse=True):
                    said = said.replace(p, short(p)) if re.search(r"\.\d{3}$", p) else said
                st["do"] = said + "."
        before = st if st.get("do") else before
