"""Split an assembly STEP into one STEP per distinct part, in the part's own frame.

  python split_assembly.py ASSEMBLY.step OUT_DIR [--prefix P]

Uses the STEP product structure (XCAF): every part definition is exported once, in the
coordinates it was designed in (not where the assembly places it), named after the
product. Writes OUT_DIR/parts.json with per-part copies, faces, face types and validity.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

import cadquery as cq
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool


_KEEP = []


def read(path):
    doc = TDocStd_Document(TCollection_ExtendedString('XmlOcaf'))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    if r.ReadFile(str(path)) != IFSelect_RetDone or not r.Transfer(doc):
        raise RuntimeError('cannot read ' + str(path))
    _KEEP.append(doc)                 # the labels die with the document
    return XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())


def name_of(label):
    attr = TDataStd_Name()
    return attr.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), attr) else 'part'


def parts(tool):
    """Yield (name, shape, copies) for each simple (non-assembly) part definition."""
    uses = Counter()
    free = TDF_LabelSequence()
    tool.GetFreeShapes(free)

    def walk(label):
        if tool.IsAssembly_s(label):
            comps = TDF_LabelSequence()
            tool.GetComponents_s(label, comps, False)
            for i in range(1, comps.Length() + 1):
                ref = TDF_Label()
                tool.GetReferredShape_s(comps.Value(i), ref)
                walk(ref)
        else:
            uses[label.Tag()] += 1
            seen.setdefault(label.Tag(), label)

    seen = {}
    for i in range(1, free.Length() + 1):
        walk(free.Value(i))
    for tag, label in seen.items():
        yield name_of(label), tool.GetShape_s(label), uses[tag]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('assembly')
    ap.add_argument('out')
    ap.add_argument('--prefix', default='P')
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta, used = [], Counter()
    for k, (name, shape, copies) in enumerate(parts(read(a.assembly)), 1):
        solids = []
        ex = TopExp_Explorer(shape, TopAbs_SOLID)
        while ex.More():
            solids.append(cq.Solid(ex.Current()))
            ex.Next()
        if not solids:
            meta.append({'name': name, 'skipped': 'no solid (surface or wire body)', 'copies': copies})
            continue
        safe = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_') or 'part'
        used[safe] += 1
        stem = f'{a.prefix}{k:02d}_{safe}' + (f'_{used[safe]}' if used[safe] > 1 else '')
        body = solids[0] if len(solids) == 1 else cq.Compound.makeCompound(solids)
        cq.exporters.export(cq.Workplane().add(body), str(out / f'{stem}.step'))
        b = body.BoundingBox()
        faces = body.Faces()
        meta.append({'name': stem, 'product': name, 'category': Path(a.assembly).stem,
                     'description': f'{name}: {copies} copies, {len(solids)} solid(s), bbox {b.xlen:.1f}x{b.ylen:.1f}x{b.zlen:.1f}',
                     'copies': copies, 'solids': len(solids), 'faces': len(faces),
                     'face_types': dict(Counter(f.geomType() for f in faces)),
                     'valid': bool(BRepCheck_Analyzer(body.wrapped).IsValid())})
        print(stem, meta[-1]['description'], meta[-1]['face_types'], 'valid' if meta[-1]['valid'] else 'INVALID', flush=True)
    (out / 'parts.json').write_text(json.dumps(meta, indent=1), encoding='utf8')


if __name__ == '__main__':
    main()
