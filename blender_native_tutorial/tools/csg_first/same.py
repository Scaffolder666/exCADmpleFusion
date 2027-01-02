"""Which bodies of a STEP file are the same part, and how each one stands: one of them is made, the others are copies of it."""
import itertools
import numpy as np
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool
import cadquery as cq

NEAR = 2e-3         # how far a corner of a copy may be off, as a share of the part's size


def read(path):
    """[(the part's name in the file, its solid where it stands)]"""
    doc = TDocStd_Document(TCollection_ExtendedString("step")); reader = STEPCAFControl_Reader(); reader.SetNameMode(True)
    if "Done" not in str(reader.ReadFile(path)) or not reader.Transfer(doc): raise ValueError("not a STEP file")
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); out = []

    def walk(label, place):
        if tool.IsReference_s(label):
            part = TDF_Label(); tool.GetReferredShape_s(label, part); place = place * tool.GetLocation_s(label); label = part
        if tool.IsAssembly_s(label):
            for k in children(lambda seq: tool.GetComponents_s(label, seq)): walk(k, place)
            return
        name = TDataStd_Name(); found = label.FindAttribute(TDataStd_Name.GetID_s(), name)
        shape = cq.Shape.cast(tool.GetShape_s(label).Moved(place))
        out.extend((name.Get().ToExtString() if found else "", s) for s in shape.Solids())

    def children(fill):
        seq = TDF_LabelSequence(); fill(seq); return [seq.Value(i) for i in range(1, seq.Length() + 1)]

    for label in children(tool.GetFreeShapes): walk(label, TopLoc_Location())
    return out


def _frame(solid):
    """(middle, its own three axes, how heavy it is around each, its corners)"""
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(solid.wrapped, g); m = g.MatrixOfInertia()
    weight, axes = np.linalg.eigh([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]); c = g.CentreOfMass()
    points = np.array([v.toTuple() for v in solid.Vertices()] + [e.positionAt(.5).toTuple() for e in solid.Edges()])
    return np.array([c.X(), c.Y(), c.Z()]), axes, weight, points


def _onto(a, b):
    """the 4x4 matrix that lays body a on body b, turned rather than mirrored where both do; None when they are not the same part"""
    (ca, xa, wa, pa), (cb, xb, wb, pb) = a, b
    if len(pa) != len(pb) or np.abs(wa - wb).max() > 5e-3 * wa.max(): return None
    size = np.ptp(pa, axis=0).max(); best = None
    for signs in itertools.product((1, -1), repeat=3):
        r = xb @ np.diag(signs) @ xa.T; moved = (pa - ca) @ r.T + cb
        off = max(np.sqrt(((p - pb) ** 2).sum(1).min()) for p in moved)
        if off < NEAR * size: best = max(best or (-2, None), (round(np.linalg.det(r)), signs))
    if not best: return None
    m = np.eye(4); m[:3, :3] = r = xb @ np.diag(best[1]) @ xa.T; m[:3, 3] = cb - r @ ca
    return m


def by_place(solids):
    """the order in which equal parts are made: the lowest first, then from one side to the other. So where the same few parts come
    again further on, the ones that are made all belong to the first set, in whatever order the file has them."""
    box = [s.BoundingBox() for s in solids]; grain = 1e-3 * max(max(getattr(b, k + "max") for b in box) - min(getattr(b, k + "min") for b in box) for k in "xyz")
    return sorted(range(len(solids)), key=lambda i: [int(np.floor(getattr(box[i], k + "min") / grain + .37)) for k in "zxy"])


def _twice(a, b):
    """two equal parts in the very same place, as some files have them by mistake"""
    size = np.ptp(a[3], axis=0).max()
    return np.abs(a[0] - b[0]).max() < NEAR * size and max(np.sqrt(((p - b[3]) ** 2).sum(1).min()) for p in a[3]) < NEAR * size


def kinds(solids):
    """[[(body, how the first one is moved to lie on it)]]: every group is one part, its first body leading with the identity; a body that
    lies exactly on an equal one is left out"""
    groups = []; frames = [_frame(s) for s in solids]
    for k, s in enumerate(solids):
        for g in groups:
            if abs(solids[g[0][0]].Volume() - s.Volume()) > 5e-3 * s.Volume(): continue
            m = _onto(frames[g[0][0]], frames[k])
            if m is not None:
                if not any(_twice(frames[i], frames[k]) for i, _ in g): g.append((k, m))
                break
        else: groups.append([(k, np.eye(4))])
    return groups
