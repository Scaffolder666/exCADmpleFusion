"""Readers that turn an uploaded design file into one common model summary.

Supported uploads and what each gives the tutorial planner:

  STEP (.step/.stp), IGES (.igs/.iges)  exact B-rep: faces, holes, fillets; no history
  FreeCAD (.FCStd)                       B-rep + the ordered feature tree (real history)
  Blender (.blend)                       evaluated mesh + each object's modifier stack

Proprietary formats (Fusion .f3d, SolidWorks, Inventor, Creo) cannot be read
without their applications: the user is asked to export STEP instead.

Runs in the external STEP Python (cadquery/OCP). A .blend is read by a
separate background Blender with auto-run scripts disabled (blend_reader.py).
Nothing here writes the learner's scene.
"""
from collections import Counter
import json
import math
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

CAD_FORMATS = {'.step': 'STEP', '.stp': 'STEP', '.igs': 'IGES', '.iges': 'IGES',
               '.fcstd': 'FreeCAD', '.blend': 'Blender'}
EXPORT_HINT = {'.f3d': 'Fusion', '.f3z': 'Fusion', '.sldprt': 'SolidWorks', '.sldasm': 'SolidWorks',
               '.ipt': 'Inventor', '.iam': 'Inventor', '.prt': 'Creo/NX', '.catpart': 'CATIA',
               '.3dm': 'Rhino', '.skp': 'SketchUp'}
MESH_FORMATS = {'.stl', '.obj', '.fbx', '.glb', '.gltf', '.ply', '.3mf'}


def check_upload(path):
    """Return the format name, or raise a plain-language error for the user."""
    ext = Path(path).suffix.lower()
    if ext in CAD_FORMATS:
        return CAD_FORMATS[ext]
    if ext in EXPORT_HINT:
        raise ValueError(f'{EXPORT_HINT[ext]} files cannot be read directly. '
                         f'Please export the model as STEP (.step) from {EXPORT_HINT[ext]} and upload that.')
    if ext in MESH_FORMATS:
        raise ValueError('Mesh files (STL/OBJ/...) carry no design features. '
                         'Please upload STEP, IGES, FreeCAD (.FCStd) or Blender (.blend).')
    raise ValueError('Unsupported file. Upload STEP, IGES, FreeCAD (.FCStd) or Blender (.blend).')


def _vec(v):
    return [round(float(x), 5) for x in v.toTuple()]


# --- B-rep (STEP / IGES / FreeCAD shapes) --------------------------------------

def read_step(path):
    import cadquery as cq
    objects = cq.importers.importStep(str(path)).vals()
    if not objects:
        raise ValueError('STEP contains no readable shapes')
    return cq.Compound.makeCompound(objects) if len(objects) > 1 else objects[0]


def read_iges(path):
    import cadquery as cq
    from OCP.IGESControl import IGESControl_Reader
    from OCP.IFSelect import IFSelect_RetDone
    reader = IGESControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise ValueError('IGES file could not be read')
    reader.TransferRoots()
    shape = cq.Shape.cast(reader.OneShape())
    if shape is None or not shape.Faces():
        raise ValueError('IGES contains no readable surfaces')
    return shape


def _brep_from_bytes(data):
    import cadquery as cq
    from OCP.BRep import BRep_Builder
    from OCP.BRepTools import BRepTools
    from OCP.TopoDS import TopoDS_Shape
    with tempfile.NamedTemporaryFile(suffix='.brp') as handle:
        handle.write(data)
        handle.flush()
        shape = TopoDS_Shape()
        if not BRepTools.Read_s(shape, handle.name, BRep_Builder()):
            raise ValueError('FreeCAD shape data could not be read')
    return cq.Shape.cast(shape)


def _face_features(shape):
    """Recognise the features a designer would name: holes, bosses, fillets."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepTools import BRepTools
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Torus
    holes, bosses, rounds, fillets = Counter(), Counter(), Counter(), Counter()
    for face in shape.Faces():
        adaptor = BRepAdaptor_Surface(face.wrapped)
        kind = adaptor.GetType()
        if kind == GeomAbs_Cylinder:
            cyl = adaptor.Cylinder()
            radius = round(cyl.Radius(), 3)
            u0, u1, _, _ = BRepTools.UVBounds_s(face.wrapped)
            axis = cyl.Axis().Direction()
            axis = tuple(round(abs(c), 2) for c in (axis.X(), axis.Y(), axis.Z()))
            if u1 - u0 < 1.9 * math.pi:
                # Partial cylinder between faces: a fillet / round of that radius.
                rounds[radius] += 1
                continue
            loc = cyl.Location();d = cyl.Axis().Direction()
            # Evaluate at the face's own parameter midpoint (always on the surface).
            _, _, v0, v1 = BRepTools.UVBounds_s(face.wrapped)
            point = adaptor.Value((u0 + u1) / 2, (v0 + v1) / 2)
            normal = face.normalAt()
            rel = (point.X() - loc.X(), point.Y() - loc.Y(), point.Z() - loc.Z())
            along = rel[0] * d.X() + rel[1] * d.Y() + rel[2] * d.Z()
            radial = (rel[0] - along * d.X(), rel[1] - along * d.Y(), rel[2] - along * d.Z())
            inward = radial[0] * normal.x + radial[1] * normal.y + radial[2] * normal.z < 0
            (holes if inward else bosses)[(round(2 * radius, 3), axis)] += 1
        elif kind == GeomAbs_Torus:
            fillets[round(adaptor.Torus().MinorRadius(), 3)] += 1
    return {
        'holes': [{'diameter_mm': d, 'axis': list(a), 'count': n} for (d, a), n in sorted(holes.items())],
        'cylindrical_bosses': [{'diameter_mm': d, 'axis': list(a), 'count': n} for (d, a), n in sorted(bosses.items())],
        'fillets_or_rounds': [{'radius_mm': r, 'faces': n} for r, n in sorted((rounds + fillets).items())],
    }


def shape_summary(shape):
    bounds = shape.BoundingBox()
    faces = shape.Faces()
    largest = []
    for f in sorted(faces, key=lambda f: f.Area(), reverse=True)[:150]:
        item = {'type': f.geomType(), 'area_mm2': round(f.Area(), 5), 'center_mm': _vec(f.Center())}
        try:item['normal'] = _vec(f.normalAt())
        except Exception:pass
        largest.append(item)
    summary = {'units': 'mm', 'bounds_mm': {
        'min': [bounds.xmin, bounds.ymin, bounds.zmin],
        'max': [bounds.xmax, bounds.ymax, bounds.zmax],
        'size': [bounds.xlen, bounds.ylen, bounds.zlen]},
        'solids': len(shape.Solids()), 'faces': len(faces),
        'face_types': dict(Counter(f.geomType() for f in faces)),
        'features': _face_features(shape),
        'largest_faces': largest, 'volume_mm3': round(shape.Volume(), 5)}
    span = max(bounds.xlen, bounds.ylen, bounds.zlen, .001)
    vertices, triangles = shape.tessellate(max(.01, span * .012))
    points = [(float(v.x), float(v.y), float(v.z)) for v in vertices]
    return summary, points, [list(t) for t in triangles]


# --- FreeCAD ------------------------------------------------------------------

FREECAD_KEYS = ('Length', 'Length2', 'Angle', 'Angle2', 'Type', 'Reversed', 'Midplane', 'Radius',
                'Size', 'Occurrences', 'Diameter', 'Depth', 'Offset', 'Profile', 'Base', 'Axis',
                'ReferenceAxis', 'MirrorPlane', 'Refine', 'Value')


def _fc_property(prop):
    child = next(iter(prop), None)
    if child is None:
        return None
    for key in ('value', 'valueStr'):
        if key in child.attrib:
            return child.attrib[key]
    links = [c.attrib.get('value') for c in child if 'value' in c.attrib]
    return links or None


def read_fcstd(path):
    """FreeCAD document: the ordered PartDesign feature tree and the final shape."""
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo('Document.xml')
        if info.file_size > 30_000_000:
            raise ValueError('FreeCAD document is too large')
        root = ET.fromstring(archive.read('Document.xml'))
        types = {o.get('name'): o.get('type') for o in root.iter('Object') if o.get('type')}
        data = {o.get('name'): o for o in root.find('ObjectData') if o.get('name')}

        def props(name):
            out = {}
            node = data.get(name)
            if node is None:
                return out
            for prop in node.iter('Property'):
                if prop.get('name') in FREECAD_KEYS:
                    value = _fc_property(prop)
                    if value not in (None, '', []):
                        out[prop.get('name')] = value
            return out

        bodies = [n for n, t in types.items() if t == 'PartDesign::Body']
        history = []
        for body in bodies:
            group = data[body].find(".//Property[@name='Group']")
            order = [l.get('value') for l in group.iter('Link')] if group is not None else []
            for name in order:
                kind = types.get(name, '')
                if not kind.startswith(('PartDesign::', 'Sketcher::')):
                    continue
                entry = {'name': name, 'feature': kind.split('::')[1], **props(name)}
                if kind == 'Sketcher::SketchObject':
                    node = data.get(name)
                    geo = node.find(".//Property[@name='Geometry']") if node is not None else None
                    cons = node.find(".//Property[@name='Constraints']") if node is not None else None
                    entry['geometry'] = dict(Counter(g.get('type') for g in geo.iter('Geometry'))) if geo is not None else {}
                    entry['dimensions'] = [{'type': c.get('Type'), 'value': c.get('Value')} for c in cons.iter('Constrain')
                                           if cons is not None and c.get('Value') not in (None, '0')][:20] if cons is not None else []
                history.append(entry)
        # Final shape: the body's own shape, else the last feature with a shape.
        candidates = [f'{b}.Shape.brp' for b in bodies] + [f"{h['name']}.Shape.brp" for h in reversed(history)]
        names = set(archive.namelist())
        brep = next((n for n in candidates if n in names), None)
        if brep is None:
            raise ValueError('FreeCAD file has no saved shape (open and save it in FreeCAD first)')
        shape = _brep_from_bytes(archive.read(brep))
    return shape, history


# --- Blender --------------------------------------------------------------------

def read_blend(path, blender):
    """Evaluated mesh and modifier stacks from a background Blender (no auto-run scripts)."""
    if not blender or not Path(blender).is_file():
        raise ValueError('Blender executable not available to read .blend files')
    script = Path(__file__).with_name('blend_reader.py')
    with tempfile.TemporaryDirectory(prefix='excam-blend-') as tmp:
        out = Path(tmp) / 'blend.json'
        proc = subprocess.run([str(blender), '--background', '--factory-startup', '--disable-autoexec',
                               str(path), '--python', str(script), '--', str(out)],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        if not out.is_file():
            tail = proc.stdout.decode('utf8', 'replace').splitlines()[-3:]
            raise ValueError('Blender could not read the file: ' + ' | '.join(tail)[-300:])
        data = json.loads(out.read_text(encoding='utf8'))
    if not data.get('triangles'):
        raise ValueError('The .blend file contains no visible mesh objects')
    return data


def mesh_summary(vertices, triangles, unit_scale=1.0):
    """Bounds/volume of a triangle mesh (Blender units scaled to mm)."""
    vs = [[c * unit_scale for c in v] for v in vertices]
    lo = [min(v[i] for v in vs) for i in range(3)];hi = [max(v[i] for v in vs) for i in range(3)]
    volume = 0.
    for a, b, c in triangles:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = vs[a], vs[b], vs[c]
        volume += (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6
    return {'units': 'mm', 'bounds_mm': {'min': lo, 'max': hi, 'size': [h - l for l, h in zip(lo, hi)]},
            'triangles': len(triangles), 'volume_mm3': round(abs(volume), 3)}, vs


# --- One entry point --------------------------------------------------------------

def read_model(path, blender=None):
    """Return (summary, points_mm, triangles) for any supported upload."""
    path = Path(path)
    fmt = check_upload(path)
    history = None
    if fmt in ('STEP', 'IGES', 'FreeCAD'):
        if fmt == 'STEP':shape = read_step(path)
        elif fmt == 'IGES':shape = read_iges(path)
        else:shape, history = read_fcstd(path)
        summary, points, triangles = shape_summary(shape)
    else:
        data = read_blend(path, blender)
        summary, points = mesh_summary(data['vertices'], data['triangles'], data.get('unit_scale_mm', 1000.))
        triangles = data['triangles']
        history = data['objects']
        summary['materials'] = data.get('materials', [])
    summary['source_format'] = fmt
    if history is not None:
        summary['history'] = history
        summary['history_note'] = ('Real modeling history from the source file, in order.' if fmt == 'FreeCAD'
                                   else 'Modifier stacks (non-destructive steps); direct mesh edits are not recorded.')
    return summary, points, triangles
