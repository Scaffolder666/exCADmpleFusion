"""Key geometry: fabrication-critical measurements of the uploaded part, each
tied to the build step that makes it (user-approved 2026-12-06).

The issue vocabulary (issue_id, layer) is CAD Observer's question templates
(aCADemy), restricted to issues that can be measured from geometry; intent
questions (material, function) stay with the AI and the learner's context.

Pure: numpy only, no Blender, no CadQuery. Input is the reference mesh in mm
and the computed lesson; output is a JSON-ready dict stored on the lesson.
"""
import math
import re

import numpy as np

# CAD Observer issue ids and layers (prompts/templates/questions.py).
ISSUES = {
    '3d_printing': {'print_orientation': 2, 'wall_thickness_nozzle': 2, 'solid_vs_shell': 2, 'warping_risk': 3},
    'cnc_milling': {'internal_corners': 2, 'tool_access': 2, 'undercuts': 2},
}
PROCESS_WORDS = (
    ('cnc_milling', r'\b(cnc|mill(ed|ing)?|router|machin(ed|ing))\b'),
    ('laser_cutting', r'\blaser'),
    ('3d_printing', r'\b(3d[- ]?print\w*|print(ed|ing)?|fdm|sla|pla|petg|abs|asa|tpu|filament|resin)\b'),
)
DEFAULT_PROCESS = '3d_printing'     # formative study: novices default to 3D printing

# Thresholds (FDM: 0.4 mm nozzle; CNC: 3x tool reach).
NOZZLE_MM = .4
MIN_WALL_MM = 3 * NOZZLE_MM          # fewer than three perimeters is weak
SOLID_MM = 10.                       # thicker than this is worth shelling
OVERHANG_COS = math.cos(math.radians(45))   # faces tilted more than 45 deg past vertical need support
OVERHANG_MIN_MM2 = 20.
SHARP_DEG = 45.                      # one mesh edge turning this much is a sharp corner, not a fillet
DEPTH_RATIO = 3.
DENSITY_G_CM3 = {'PLA': 1.24, 'PETG': 1.27, 'ABS': 1.04, 'ASA': 1.07, 'TPU': 1.21}
KEY_OPERATORS = ('mesh.intersect_boolean', 'mesh.bevel', 'mesh.inset', 'mesh.extrude_region_move')


def process_from_context(context):
    """(process, source): the fabrication process named in the learner's
    context, else 3D printing labelled as an assumption."""
    text = (context or '').lower()
    for process, pattern in PROCESS_WORDS:
        if re.search(pattern, text):
            return process, 'context'
    return DEFAULT_PROCESS, 'assumed'


def _material(context):
    for name in DENSITY_G_CM3:
        if re.search(r'\b' + name.lower() + r'\b', (context or '').lower()):
            return name
    return 'PLA'


# -- where each build group sits (mm), simulated from the step arguments ------

def group_boxes(lesson, bounds_mm, pieces=None):
    """{group: (lo, hi)} in mm for every group of the computed lesson. Shapes
    added and moved into place give their own extent; groups that work on the
    whole part (floor plan, stock, wall) get the part's bounds. `pieces`, if
    given, collects {group: [(lo, hi) of each cutter or copy]}."""
    scale = lesson['source_scale']['mm_per_unit']
    center = np.array(lesson['source_scale']['center_mm'], float)
    whole = (np.array(bounds_mm[0], float), np.array(bounds_mm[1], float))
    boxes, piece, copies = {}, None, []

    def put(group, lo, hi):
        lo, hi = np.asarray(lo, float) * scale + center, np.asarray(hi, float) * scale + center
        if group in boxes:
            lo, hi = np.minimum(lo, boxes[group][0]), np.maximum(hi, boxes[group][1])
        boxes[group] = (lo, hi)

    for st in lesson['steps']:
        op, a, g = st['operator'], st.get('args', {}), st['group']
        if op == 'mesh.primitive_cube_add':
            piece = [np.zeros(3), np.full(3, .5 * a.get('size', 1.))];copies = []
        elif op in ('mesh.primitive_cylinder_add', 'mesh.primitive_cone_add'):
            r = max(a.get('radius', 0.), a.get('radius1', 0.), a.get('radius2', 0.))
            th, ph = (a.get('rotation') or [0, 0, 0])[1:3]
            axis = np.array([math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)])
            half = np.abs(axis) * a.get('depth', 0.) / 2 + r * np.sqrt(np.maximum(0., 1 - axis ** 2))
            piece = [np.zeros(3), half];copies = []
        elif op == 'transform.resize' and piece is not None and st.get('select') != 'all_faces':
            piece[1] = piece[1] * np.abs(np.array(a.get('value', [1, 1, 1]), float))
        elif op == 'transform.translate' and piece is not None:
            piece[0] = piece[0] + np.array(a.get('value', [0, 0, 0]), float)
        elif op == 'mesh.duplicate_move' and piece is not None:
            last = copies[-1] if copies else piece[0]
            copies.append(last + np.array(a.get('value', [0, 0, 0]), float))
        elif op == 'mesh.bevel' and isinstance(st.get('select'), dict) and st['select'].get('edges_on'):
            pts = np.array([p for e in st['select']['edges_on'] for p in e], float)
            put(g, pts.min(0), pts.max(0))
        elif op == 'mesh.intersect_boolean' and piece is not None:
            for c in [piece[0]] + copies:
                put(g, c - piece[1], c + piece[1])
                if pieces is not None:
                    pieces.setdefault(g, []).append(((c - piece[1]) * scale + center, (c + piece[1]) * scale + center))
            piece, copies = None, []
    ordered = {}
    for st in lesson['steps']:
        if st['group'] not in ordered:
            ordered[st['group']] = boxes.get(st['group'], whole)
    return ordered


def group_step(lesson, group):
    """The step that makes a group visible: its last key operation."""
    members = [st for st in lesson['steps'] if st['group'] == group]
    return next((st for st in reversed(members) if st['operator'] in KEY_OPERATORS), members[-1])['id']


def locate(point, boxes, span, whole=None):
    """The local group (a cut, boss, slot or hole: box smaller than the part)
    whose box holds `point`, the most specific one; else `whole`, the
    whole-part group chosen for the issue."""
    p = np.asarray(point, float);tol = .02 * span
    full = max(float(np.prod(np.maximum(hi - lo, 1e-9))) for lo, hi in boxes.values())
    inside = [(float(np.prod(np.maximum(hi - lo, 1e-9))), k, g) for k, (g, (lo, hi)) in enumerate(boxes.items())
              if np.all(p >= lo - tol) and np.all(p <= hi + tol)]
    inside = [it for it in inside if it[0] < .9 * full]
    if inside:
        return min(inside, key=lambda t: (t[0], -t[1]))[2]
    return whole if whole is not None else next(iter(boxes))


def whole_group(lesson, operators, fallback=None):
    """First group (in build order) with one of `operators`, e.g. the Inset
    that sets the wall; else `fallback` or the first group."""
    for st in lesson['steps']:
        if st['operator'] in operators:
            return st['group']
    return fallback or lesson['steps'][0]['group']


# -- mesh measurements ----------------------------------------------------------

def _tri(points, triangles):
    v = np.asarray(points, float);t = np.asarray(triangles, int)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    cross = np.cross(b - a, c - a)
    area = np.linalg.norm(cross, axis=1) / 2
    n = cross / np.maximum(2 * area, 1e-12)[:, None]
    return v, t, a, b, c, n, area


def surface_points(points, triangles, count, seed=0):
    """Area-weighted random points on the surface with their triangle normals."""
    v, t, a, b, c, n, area = _tri(points, triangles)
    rng = np.random.default_rng(seed)
    k = rng.choice(len(t), size=count, p=area / area.sum())
    r1 = np.sqrt(rng.random(count))[:, None];r2 = rng.random(count)[:, None]
    p = (1 - r1) * a[k] + r1 * (1 - r2) * b[k] + r1 * r2 * c[k]
    return p, n[k]


def ray_thickness(points, triangles, count=400, seed=0):
    """[(thickness_mm, point)] along the inward normal at area-weighted
    samples. A ray can slip past an edge and read too long, never too short,
    so the minimum is a reliable thinnest wall."""
    v, t, a, b, c, n, area = _tri(points, triangles)
    if not len(t) or area.sum() <= 0:
        return []
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(t), size=min(count, len(t)), replace=False, p=area / area.sum())
    e1, e2 = b - a, c - a
    out = []
    for i in pick:
        d = -n[i];o = (a[i] + b[i] + c[i]) / 3 + d * 1e-4
        p = np.cross(d, e2);det = np.einsum('ij,ij->i', e1, p)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s0 = o - a;u = np.einsum('ij,ij->i', s0, p) * inv
        q = np.cross(s0, e1);w = (q @ d) * inv
        dist = np.einsum('ij,ij->i', e2, q) * inv
        hit = ok & (u >= 0) & (w >= 0) & (u + w <= 1) & (dist > 1e-3)
        hit[i] = False
        if hit.any():
            out.append((float(dist[hit].min()), o))
    return out


def ball_thickness(points, triangles, count=500, cloud=20000, seed=0):
    """[(thickness_mm, point)]: diameter of the largest ball touching the
    surface there from inside without crossing it (shrinking-ball estimate).
    It measures across a wall, never along it, so its maximum is the
    thickest solid region (near convex edges it reads short: not for minima)."""
    v, t, a, b, c, n, area = _tri(points, triangles)
    if not len(t) or area.sum() <= 0:
        return []
    span = float(np.ptp(v, axis=0).max())
    q, _ = surface_points(points, triangles, cloud, seed + 1)
    p, pn = surface_points(points, triangles, count, seed)
    out = []
    for i in range(len(p)):
        d = q - p[i];inward = -(d @ pn[i])          # distance along the inward normal
        dd = np.einsum('ij,ij->i', d, d)
        ok = (inward > 1e-6 * span) & (dd > (1e-4 * span) ** 2)
        if not ok.any():
            continue
        r = float((dd[ok] / (2 * inward[ok])).min())
        if r < span:
            out.append((2 * r, p[i]))
    return out


def _edges(t):
    edges = {}
    for k, tri in enumerate(t):
        for i in range(3):
            key = tuple(sorted((int(tri[i]), int(tri[(i + 1) % 3]))))
            edges.setdefault(key, []).append((k, int(tri[(i + 2) % 3])))
    return edges


def sharp_vertical_edges(points, triangles):
    """(concave, convex_on_bed): vertical mesh edges where the surface turns by
    more than SHARP_DEG in one step (a sharp corner, not a tessellated fillet).
    Each item is (midpoint, length)."""
    v, t, a, b, c, n, area = _tri(points, triangles)
    if not len(t):
        return [], []
    zmin = v[:, 2].min();tol = 1e-3 * max(float(np.ptp(v, axis=0).max()), 1e-9)
    concave, bed = [], []
    for (i, j), faces in _edges(t).items():
        if len(faces) != 2:
            continue
        d = v[j] - v[i];length = float(np.linalg.norm(d))
        if length <= tol or abs(d[2]) / length < .9:
            continue
        (f1, o1), (f2, o2) = faces
        if math.degrees(math.acos(max(-1., min(1., float(n[f1] @ n[f2]))))) < SHARP_DEG:
            continue
        mid = (v[i] + v[j]) / 2
        if float(n[f1] @ (v[o2] - v[i])) > tol:          # the neighbour rises above this face: a valley
            concave.append((mid, length))
        elif min(v[i][2], v[j][2]) <= zmin + tol:
            bed.append((mid, length))
    return concave, bed


def downward_faces(points, triangles, cos_limit):
    """Triangles facing down by more than `cos_limit` and not resting on the
    bed: [(centroid, area, angle_from_vertical_deg)]."""
    v, t, a, b, c, n, area = _tri(points, triangles)
    if not len(t):
        return []
    zmin = v[:, 2].min();tol = 1e-3 * float(np.ptp(v, axis=0).max())
    cen = (a + b + c) / 3
    pick = (n[:, 2] < -cos_limit) & (cen[:, 2] > zmin + tol)
    return [(cen[k], float(area[k]), math.degrees(math.asin(min(1., -float(n[k, 2])))) ) for k in np.nonzero(pick)[0]]


# -- findings -----------------------------------------------------------------

def _mm(x):
    return f'{x:.1f}'.rstrip('0').rstrip('.') + ' mm'


def _finding(issue, process, flagged, group, lesson, measured, values, speech, short, consequence):
    return {'issue_id': issue, 'layer': ISSUES[process][issue], 'flagged': bool(flagged), 'group': group,
            'step_id': group_step(lesson, group), 'measured': measured, 'values': values,
            'consequence': consequence, 'speech': speech, 'speech_short': short}


def _by_group(items, boxes, span, whole):
    grouped = {}
    for point, value, *rest in items:
        grouped.setdefault(locate(point, boxes, span, whole), []).append((point, value, *rest))
    return grouped


def analyze(points, triangles, lesson, context='', volume_mm3=None):
    """Key geometry of the part for the fabrication process in `context`."""
    process, source = process_from_context(context)
    out = {'process': process, 'process_source': source, 'findings': []}
    if process not in ISSUES or not len(triangles):
        return out
    v = np.asarray(points, float)
    lo, hi = v.min(0), v.max(0);span = float((hi - lo).max())
    pieces = {}
    boxes = group_boxes(lesson, (lo, hi), pieces)
    first = lesson['steps'][0]['group']
    F = out['findings']
    if process == '3d_printing':
        thick = ray_thickness(points, triangles)
        if thick:
            t, p = min(thick, key=lambda s: s[0])
            g = locate(p, boxes, span, whole_group(lesson, ('mesh.inset',), first));passes = t / NOZZLE_MM
            weak = t < MIN_WALL_MM
            F.append(_finding('wall_thickness_nozzle', process, weak, g, lesson,
                              f'thinnest wall {_mm(t)} (about {passes:.1f} passes of a {NOZZLE_MM} mm nozzle)',
                              {'min_wall_mm': round(t, 2), 'nozzle_mm': NOZZLE_MM},
                              f'This wall is only {_mm(t)}, under three nozzle passes, so it prints weak and may leave gaps.'
                              if weak else f'The thinnest wall is {_mm(t)}, about {passes:.0f} nozzle passes, enough to print solid.',
                              f'{_mm(t)} wall: too thin to print well.' if weak else f'{_mm(t)} walls print solid.',
                              'fewer than three perimeters: weak, may leave gaps' if weak else 'enough perimeters to print solid'))
            balls = ball_thickness(points, triangles)
            thickest = max(s[0] for s in balls) if balls else t
            vol = volume_mm3 if volume_mm3 else None
            mat = _material(context)
            grams = round(vol / 1000 * DENSITY_G_CM3[mat], 1) if vol else None
            solid = thickest > SOLID_MM
            F.append(_finding('solid_vs_shell', process, solid, first, lesson,
                              f'solid up to {_mm(thickest)} thick' + (f', about {grams} g of {mat} if printed solid' if grams else ''),
                              {'max_thickness_mm': round(thickest, 1), 'grams_solid': grams, 'material': mat},
                              f'The body is solid up to {_mm(thickest)}; printed with sparse infill inside, it keeps its shape and saves material and time.'
                              if solid else f'No region is thicker than {_mm(thickest)}, so the part prints with little hidden material.',
                              'Thick solid body: infill saves material.' if solid else 'Thin body: little hidden material.',
                              'thick solid regions: shell or infill saves material and time' if solid else 'little hidden material'))
        down = downward_faces(points, triangles, OVERHANG_COS)
        for g, items in _by_group(down, boxes, span, first).items():
            area = sum(it[1] for it in items)
            if area < OVERHANG_MIN_MM2:
                continue
            steep = max(it[2] for it in items)
            F.append(_finding('print_orientation', process, True, g, lesson,
                              f'{area:.0f} mm² faces down more than 45° (steepest {steep:.0f}° past vertical) above the bed',
                              {'overhang_mm2': round(area), 'steepest_deg': round(steep)},
                              'These faces hang over empty space, so the printer needs supports here unless the part is turned to rest them on the bed.',
                              'Overhang here: needs supports or turning.',
                              'needs support material, or a different print orientation'))
        concave, bed = sharp_vertical_edges(points, triangles)
        rounded = [g for g in boxes if g.startswith('fillet')]
        if bed:
            g = locate(bed[0][0], boxes, span, first)
            F.append(_finding('warping_risk', process, True, g, lesson,
                              f'{len(bed)} sharp corner(s) on the bed face',
                              {'sharp_bed_corners': len(bed)},
                              'Sharp corners on the bed cool and shrink first, so they tend to lift; rounding them keeps the base flat.',
                              'Sharp base corners can lift.',
                              'sharp base corners can lift off the bed while printing'))
        elif rounded:
            F.append(_finding('warping_risk', process, False, rounded[0], lesson, 'base corners are rounded',
                              {'sharp_bed_corners': 0},
                              'Rounded base corners shrink evenly, so the base stays flat on the bed instead of lifting.',
                              'Rounded corners stay flat on the bed.',
                              'rounded base corners resist lifting'))
    elif process == 'cnc_milling':
        concave, _ = sharp_vertical_edges(points, triangles)
        for g, items in _by_group([(m, l) for m, l in concave], boxes, span, whole_group(lesson, ('mesh.inset', 'mesh.intersect_boolean'), first)).items():
            F.append(_finding('internal_corners', process, True, g, lesson,
                              f'{len(items)} sharp inside corner(s)',
                              {'sharp_inside_corners': len(items)},
                              'A round cutter cannot reach into a sharp inside corner; it leaves a radius unless the corner is filleted or relieved.',
                              'Round tools cannot cut sharp inside corners.',
                              'sharp inside corners are left rounded by the tool'))
        for g, cuts in pieces.items():
            members = [st for st in lesson['steps'] if st['group'] == g]
            if not any(st['operator'] == 'mesh.intersect_boolean' and st['args'].get('operation') == 'DIFFERENCE' for st in members):
                continue
            # one cutter (all copies are the same): depth into the part from its top, narrowest width
            blo, bhi = cuts[0];size = bhi - blo
            depth = float(min(bhi[2], hi[2]) - max(blo[2], lo[2]));width = float(min(size[0], size[1]))
            opens_on_top = bhi[2] >= hi[2] - .01 * span       # a cut from above; side cuts are undercuts
            if opens_on_top and width > 0 and depth / width > DEPTH_RATIO:
                F.append(_finding('tool_access', process, True, g, lesson,
                                  f'cut {_mm(depth)} deep but only {_mm(width)} wide ({depth / width:.1f}x)',
                                  {'depth_mm': round(depth, 1), 'width_mm': round(width, 1)},
                                  'This cut is deeper than three times its width, so a tool thin enough to fit bends and chatters.',
                                  'Deep narrow cut: tool may chatter.',
                                  'deeper than 3x the tool diameter: long reach, deflection and chatter'))
        under = downward_faces(points, triangles, .2)
        for g, items in _by_group(under, boxes, span, first).items():
            F.append(_finding('undercuts', process, True, g, lesson,
                              f'{sum(it[1] for it in items):.0f} mm² faces down, out of reach from the top',
                              {'undercut_mm2': round(sum(it[1] for it in items))},
                              'These faces point down, so a cutter coming from above cannot reach them; the part must be flipped or redesigned.',
                              'Faces down: flip the part or redesign.',
                              'not reachable from the top: needs a flip or redesign'))
    return out


def prompt_findings(key):
    """Compact list for the AI (no fallback speech)."""
    return {'process': key['process'], 'process_source': key['process_source'],
            'findings': [{k: f[k] for k in ('issue_id', 'layer', 'flagged', 'group', 'step_id', 'measured', 'consequence')}
                         for f in key['findings']]}
