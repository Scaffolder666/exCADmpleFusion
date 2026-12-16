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


def label_key(label):
    tags = []
    while not label.IsNull():
        tags.append(str(label.Tag()))
        if label.IsRoot():
            break
        label = label.Father()
    return ':'.join(reversed(tags))


def parts(tool, with_ids=False):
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
            uses[label_key(label)] += 1
            seen.setdefault(label_key(label), label)

    seen = {}
    for i in range(1, free.Length() + 1):
        walk(free.Value(i))
    for tag, label in seen.items():
        row = (name_of(label), tool.GetShape_s(label), uses[tag])
        yield (*row, tag) if with_ids else row


def assembly_manifest(tool, definitions):
    """Preserve occurrence paths and accumulated parent-to-world transforms."""
    from OCP.TopLoc import TopLoc_Location
    roots = TDF_LabelSequence()
    tool.GetFreeShapes(roots)
    nodes = []

    def walk(label, occurrence, parent, world, local, path, ancestors):
        key = label_key(label)
        if key in ancestors:
            raise ValueError('cyclic STEP product structure')
        is_assembly = tool.IsAssembly_s(label)
        def matrix(location):
            t = location.Transformation()
            return [[t.Value(i, j) for j in range(1, 5)]
                    for i in range(1, 4)] + [[0., 0., 0., 1.]]
        nodes.append({'id': path, 'parent': parent, 'instance': name_of(occurrence),
                      'product': name_of(label), 'definition_id': key,
                      'kind': 'assembly' if is_assembly else 'part',
                      'part': definitions.get(key), 'local_from_definition_mm': matrix(local),
                      'world_from_definition_mm': matrix(world)})
        if is_assembly:
            comps = TDF_LabelSequence()
            tool.GetComponents_s(label, comps, False)
            for i in range(1, comps.Length() + 1):
                c = comps.Value(i)
                ref = TDF_Label()
                if not tool.GetReferredShape_s(c, ref):
                    raise ValueError('unresolved STEP component')
                loc = tool.GetLocation_s(c)
                walk(ref, c, path, world.Multiplied(loc), loc,
                     f'{path}/{i}', ancestors | {key})

    for i in range(1, roots.Length() + 1):
        root = roots.Value(i)
        identity = TopLoc_Location()
        walk(root, root, None, identity, identity, str(i), set())
    return {'format': 'excadmple.assembly.v1', 'units': 'mm',
            'matrix_convention': 'row-major, column vectors',
            'definitions': definitions, 'nodes': nodes}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('assembly')
    ap.add_argument('out')
    ap.add_argument('--prefix', default='P')
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta, used = [], Counter()
    tool = read(a.assembly)
    definitions = {}
    for k, (name, shape, copies, key) in enumerate(parts(tool, with_ids=True), 1):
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
        definitions[key] = stem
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
    (out / 'assembly.json').write_text(json.dumps(assembly_manifest(tool, definitions), indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
