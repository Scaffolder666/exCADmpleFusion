"""What was forgotten: a likeness by volume hardly sees a thin pin. The result is laid over the original, and every solid lump that is
missing (not the thin skin a rounded edge leaves) becomes one more shape at the end, whatever the model is."""
import cadquery as cq, numpy as np
import csgfirst as C, layers, repeats

LONG = .05          # a lump shorter than this, as a part of the whole size, is not missed by anyone
THICK = .006        # a skin left by a rounded edge is thinner
FULL = .7           # of its hull: a lump, not a frame or a shell
LIKE = .9           # a shape less like its lump than this is not added
MOST = 24


def made_of(shapes, size):
    """the shapes as one mesh, each cut taken out of what it goes through"""
    body = {}
    for k, q in enumerate(shapes):
        p = q["plain"]; all_ = layers.mesh(C.solid_of(p), size).copied(p)
        if not q["op"]: body[k] = all_; continue
        for j in p.get("cuts") or list(body): body[j] = body[j].cut(all_)
    made, *more = body.values()
    for m in more: made = made.fuse(m)
    return made


def like(a, b):
    """the volume both have, as a part of the volume either has"""
    both = a.intersect(b).Volume(); return float(both / (a.Volume() + b.Volume() - both))


def lumps(shapes, solid, size):
    """the missing ones, as meshes, the largest first"""
    out = []
    for m in layers.mesh(solid, size).cut(made_of(shapes, size)).m.decompose():
        b = np.array(m.bounding_box()); v = m.volume()
        if (b[3:] - b[:3]).max() >= LONG * size and v > 0 and 2 * v / m.surface_area() >= THICK * size and v >= FULL * m.hull().volume(): out.append(m)
    return sorted(out, key=lambda m: -m.volume())[:MOST]


def shape_of(lump, solid):
    """the lump as shapes a learner makes, else None. The original inside the lump's box has the true round sides, which the mesh has lost"""
    b = np.array(lump.bounding_box()); size = float(np.linalg.norm(b[3:] - b[:3])); mesh = layers.Mesh(lump)
    box = cq.Workplane(cq.Plane(C.V3(*b[:3]))).box(*(b[3:] - b[:3]).tolist(), centered=False).val()
    for part in solid.intersect(box).Solids():
        try:
            if like(layers.mesh(part, size), mesh) < LIKE: continue
            made, close = layers.drawn(part, lambda s, t: like(made_of(s, size), layers.mesh(t, size)))
        except Exception: continue
        if made and close >= LIKE: return made
    return None


def with_lumps(shapes, solid):
    """the shapes, and after them those that were forgotten"""
    size = solid.BoundingBox().DiagonalLength; new = list(shapes)
    for m in lumps(shapes, solid, size):
        more = shape_of(m, solid); n = len(new)
        for q in more or ():
            p = dict(q["plain"])
            if q["op"]: p["cuts"] = [n + j for j in p.get("cuts") or range(len(more)) if not more[j]["op"]]
            new.append(dict(q, plain=p))
    return shapes if len(new) == len(shapes) else repeats.together(new, size)
