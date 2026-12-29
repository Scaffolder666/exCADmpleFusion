"""Build the found steps in Blender: every step is one simple shape, joined or cut with a Boolean modifier. Then compare with the STEP part.
blender -b --python inblender.py -- <result folder> <out.json> <original meshes .json> part part ..."""
import bpy, bmesh, sys, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import random
folder, out, orig, *parts = sys.argv[sys.argv.index("--") + 1:]
O = json.load(open(orig)); res = {}


def obj(name, v, f, c, k):
    me = bpy.data.meshes.new(name); me.from_pydata([[(a - b) * k for a, b in zip(p, c)] for p in v], [], f)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def tree(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); v = abs(bm.calc_volume())
    t = BVHTree.FromBMesh(bm); random.seed(1); fs = list(bm.faces); ar = [f.calc_area() for f in fs]; P = []
    for f in random.choices(fs, ar, k=1500):
        a, b = random.random(), random.random()
        if a + b > 1: a, b = 1 - a, 1 - b
        p = [q.co for q in f.verts]; P.append(p[0] + a * (p[1] - p[0]) + b * (p[2] - p[0]))
    odd = sum(not e.is_manifold for e in bm.edges); bm.free(); return t, P, v, odd


for n in parts:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    try:
        s = json.load(open(f"{folder}/{n}.pieces")); T = O[n]
        lo = [min(p[i] for p in T["v"]) for i in range(3)]; hi = [max(p[i] for p in T["v"]) for i in range(3)]
        c = [(a + b) / 2 for a, b in zip(lo, hi)]; k = 10 / sum((b - a) ** 2 for a, b in zip(lo, hi)) ** .5
        ref = obj("ref", T["v"], T["f"], c, k); best = None
        for solver in ("MANIFOLD", "EXACT"):
            base = None
            for i, q in enumerate(s):
                o = obj(f"s{i}", q["v"], q["f"], c, k)
                if base is None: base = o; continue
                m = base.modifiers.new("b", "BOOLEAN"); m.operation = "UNION" if q["op"] == 0 else "DIFFERENCE"; m.solver = solver; m.object = o
                me = bpy.data.meshes.new_from_object(base.evaluated_get(bpy.context.evaluated_depsgraph_get())); base.modifiers.clear(); base.data = me
                bpy.data.objects.remove(o)
            a, b = tree(base), tree(ref)
            dev = max(max(b[0].find_nearest(p)[3] for p in a[1]), max(a[0].find_nearest(p)[3] for p in b[1])) * 10; dv = abs(a[2] / b[2] - 1) * 100
            g = "exact" if dev <= .5 and dv <= 1 else "close" if dev <= 3 and dv <= 5 else "wrong"
            r = dict(grade=g, dev=round(dev, 3), vol=round(dv, 3), steps=len(s), open_edges=a[3], solver=solver)
            if best is None or dev + dv < best["dev"] + best["vol"]: best = r
            if g == "exact": break
            bpy.data.objects.remove(base)
        res[n] = best
    except Exception as e: res[n] = dict(grade="none", error=str(e)[:100])
    json.dump(res, open(out, "w"))
