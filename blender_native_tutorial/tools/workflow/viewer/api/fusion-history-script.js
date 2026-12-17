// Executed by Autodesk's hosted Fusion engine. This reads a disposable
// imported copy and never saves or changes the uploaded source archive.
const script = String.raw`
import { adsk } from "@adsk/fusion/automation";
import { writeFileSync } from "fs";

function items(collection) {
  const out = [];
  for (let i = 0; i < collection.count; i++) out.push(collection.item(i));
  return out;
}
function point(p) {
  if (!p) return null;
  try { return [Number(p.x) * 10, Number(p.y) * 10, Number(p.z) * 10]; } catch { return null; }
}
function safe(getter, fallback = null) {
  try { const value = getter(); return value === undefined ? fallback : value; } catch { return fallback; }
}
function meshSnapshot(design, library, solidsOnly = false) {
  const state = [], errors = [], names = [], root = design.rootComponent;
  const bodies = items(root.bRepBodies);
  for (const occurrence of items(root.allOccurrences)) {
    for (const body of items(occurrence.bRepBodies)) bodies.push(body);
  }
  for (const body of bodies) {
    if (safe(() => body.isVisible, true) === false) continue;
    // Fusion's mesher was observed to hang on an intermediate surface body;
    // intermediate checkpoints therefore mesh solids only and say so.
    if (solidsOnly && safe(() => body.isSolid, true) === false) {
      errors.push({ component: safe(() => body.parentComponent.name, ""), body: safe(() => body.name, ""), error: "Surface body not meshed at an intermediate checkpoint." });
      continue;
    }
    try {
      const calculator = body.meshManager.createMeshCalculator();
      calculator.setQuality(adsk.fusion.TriangleMeshQualityOptions.NormalQualityTriangleMesh);
      // Final bodies are the answer key: normal quality leaves chords up to
      // ~0.09 mm off a 18.5 mm hole, so they are meshed to 0.02 mm while a
      // vertex budget lasts (cm units).
      const fine = !solidsOnly && library._fineBudget > 0;
      if (fine) safe(() => { calculator.surfaceTolerance = 0.002; return true; });
      const mesh = calculator.calculate();
      if (fine) library._fineBudget -= safe(() => Number(mesh.nodeCount), 0);
      const coordinates = Array.from(mesh.nodeCoordinatesAsDouble) as number[];
      const indices = Array.from(mesh.nodeIndices) as number[];
      const vertices = [];
      for (let i = 0; i + 2 < coordinates.length; i += 3) {
        vertices.push([+((coordinates[i] || 0) * 10).toFixed(4),
          +((coordinates[i + 1] || 0) * 10).toFixed(4),
          +((coordinates[i + 2] || 0) * 10).toFixed(4)]);
      }
      const triangles = [];
      for (let i = 0; i + 2 < indices.length; i += 3) triangles.push([indices[i], indices[i + 1], indices[i + 2]]);
      const geometry = { vertices, triangles };
      // Exact serialization is used as a deduplication key; no hash collision
      // can cause one intermediate body to be silently replaced by another.
      const exactKey = JSON.stringify(geometry);
      let id = library._keys[exactKey];
      if (!id) {
        id = "mesh-" + (Object.keys(library.meshes).length + 1);
        library._keys[exactKey] = id;
        library.meshes[id] = geometry;
      }
      state.push(id);
      const row: any = { mesh: id, body: safe(() => body.name, ""), component: safe(() => body.parentComponent.name, ""),
        occurrence: safe(() => body.assemblyContext.name, null) };
      // Final bodies also carry their B-rep faces, so a planner can name the
      // faces a feature explains and every number is read from them.
      if (!solidsOnly && library._faceBudget > 0) row.faces = bodyFaces(body, library);
      names.push(row);
    } catch (error) {
      errors.push({ component: safe(() => body.parentComponent.name, ""), body: safe(() => body.name, ""), error: String(error) });
    }
  }
  return { meshes: state, errors, bodies: names };
}
function bodyFaces(body, library) {
  const faces = safe(() => items(body.faces), []);
  if (!faces.length || faces.length > 600) return null;
  library._faceBudget -= faces.length;
  const index = new Map();
  faces.forEach((f, i) => index.set(safe(() => f.tempId, -1 - i), i));
  const adjacent = faces.map(() => new Set());
  for (const e of safe(() => items(body.edges), [])) {
    const ids = safe(() => items(e.faces), []).map(f => index.get(safe(() => f.tempId, null))).filter(i => i !== undefined);
    for (const a of ids) for (const b of ids) if (a !== b) adjacent[a].add(b);
  }
  return faces.map((f, i) => {
    const g: any = entityGeometry(f) || {};
    delete g.name; delete g.body; delete g.type; delete g.world;
    const area = safe(() => Number(f.area) * 100, null); if (area !== null) g.area_mm2 = +area.toFixed(3);
    g.id = i; g.adjacent = Array.from(adjacent[i]);
    return g;
  });
}
function componentTree(design) {
  const rows = [];
  for (const component of items(design.allComponents)) {
    rows.push({ id: safe(() => component.entityToken, ""), name: safe(() => component.name, ""),
      parent: safe(() => component.parentComponent.name, null), bodyCount: safe(() => component.bRepBodies.count, null) });
  }
  const placements = [];
  for (const occurrence of items(design.rootComponent.allOccurrences)) {
    placements.push({ name: safe(() => occurrence.name, ""), component: safe(() => occurrence.component.name, ""),
      transform: safe(() => Array.from(occurrence.transform2.asArray()), null) });
  }
  return { components: rows, occurrences: placements };
}
function featureParameters(design) {
  const grouped = {};
  for (const parameter of items(design.allParameters)) {
    const index = safe(() => parameter.createdBy.timelineObject.index, null);
    if (index === null) continue;
    (grouped[index] ||= []).push({ name: safe(() => parameter.name, ""), expression: safe(() => parameter.expression, ""),
      value: safe(() => parameter.value, null), unit: safe(() => parameter.unit, "") });
  }
  return grouped;
}
function sketchData(entity) {
  const result = [];
  const curves = safe(() => entity.sketchCurves, null);
  if (!curves) return result;
  for (const curve of items(curves)) {
    result.push({ type: safe(() => curve.objectType, ""),
      start: safe(() => point(curve.startSketchPoint.worldGeometry), null),
      end: safe(() => point(curve.endSketchPoint.worldGeometry), null),
      center: safe(() => point(curve.centerSketchPoint.worldGeometry), null),
      radius_mm: safe(() => Number(curve.radius) * 10, null) });
  }
  return result;
}
// Geometry needed to replay a feature elsewhere (for example in Blender):
// profile loops, sketch frames, extents, axes, planes and transforms. Read
// with the marker at the end of the timeline; lengths in mm, angles in rad.
function vec(v) {
  if (!v) return null;
  try { return [Number(v.x), Number(v.y), Number(v.z)]; } catch { return null; }
}
function matrix(m) {
  const a = safe(() => Array.from(m.asArray()) as number[], null);
  return a && a.length === 16 ? a.map(Number) : null;
}
function applyMatrix(a, p) {
  // Fusion Matrix3D.asArray is row-major; translation is in cm.
  return [(a[0] * p[0] + a[1] * p[1] + a[2] * p[2] + a[3]) * 10,
    (a[4] * p[0] + a[5] * p[1] + a[6] * p[2] + a[7]) * 10,
    (a[8] * p[0] + a[9] * p[1] + a[10] * p[2] + a[11]) * 10];
}
function curvePoints(geometry) {
  // Points of one sketch-space curve, in cm, in curve direction.
  const type = String(safe(() => geometry.objectType, "")).split("::").pop();
  const xyz = p => [Number(p.x), Number(p.y), Number(p.z)];
  if (type === "Line3D") return [xyz(geometry.startPoint), xyz(geometry.endPoint)];
  if (type === "Circle3D" || type === "Arc3D") {
    const c = xyz(geometry.center), n = xyz(geometry.normal), r = Number(geometry.radius);
    let ref = type === "Arc3D" ? xyz(geometry.referenceVector) : (Math.abs(n[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0]);
    const d = ref[0] * n[0] + ref[1] * n[1] + ref[2] * n[2];
    ref = [ref[0] - d * n[0], ref[1] - d * n[1], ref[2] - d * n[2]];
    const l = Math.hypot(ref[0], ref[1], ref[2]) || 1; ref = ref.map(x => x / l);
    const side = [n[1] * ref[2] - n[2] * ref[1], n[2] * ref[0] - n[0] * ref[2], n[0] * ref[1] - n[1] * ref[0]];
    const a0 = type === "Arc3D" ? Number(geometry.startAngle) : 0, a1 = type === "Arc3D" ? Number(geometry.endAngle) : 2 * Math.PI;
    const steps = Math.max(4, Math.ceil(Math.abs(a1 - a0) / (2 * Math.PI) * 64)), out = [];
    for (let k = 0; k <= steps; k++) {
      const a = a0 + (a1 - a0) * k / steps, ca = Math.cos(a) * r, sa = Math.sin(a) * r;
      out.push([c[0] + ca * ref[0] + sa * side[0], c[1] + ca * ref[1] + sa * side[1], c[2] + ca * ref[2] + sa * side[2]]);
    }
    if (type === "Circle3D") out.pop();
    return out;
  }
  const ev: any = safe(() => geometry.evaluator, null);
  if (ev) {
    const ext: any = safe(() => ev.getParameterExtents(), null);
    const s = safe(() => ext.startParameter ?? ext[1], null), e = safe(() => ext.endParameter ?? ext[2], null);
    if (s !== null && e !== null) {
      const strokes: any = safe(() => ev.getStrokes(s, e, 0.005), null);
      const pts = safe(() => strokes.vertexCoordinates ?? strokes[1], null);
      if (pts && pts.length) return Array.from(pts as any[]).map(p => xyz(p));
    }
  }
  return [];
}
function profileData(profile, m) {
  const loops = [];
  for (const loop of safe(() => items(profile.profileLoops), [])) {
    const curves = [];
    for (const pc of safe(() => items(loop.profileCurves), [])) {
      const pts = safe(() => curvePoints(pc.geometry), []);
      curves.push({ type: String(safe(() => pc.geometry.objectType, "")).split("::").pop(), points: m ? pts.map(p => applyMatrix(m, p).map(x => +x.toFixed(4))) : [] });
    }
    loops.push({ outer: !!safe(() => loop.isOuter, false), curves });
  }
  const area = safe(() => profile.areaProperties(adsk.fusion.CalculationAccuracy.LowCalculationAccuracy).area, null);
  return { token: safe(() => profile.entityToken, null), area_mm2: area === null ? null : Number(area) * 100, loops };
}
function sketchFrame(m) {
  return m ? { origin: [m[3] * 10, m[7] * 10, m[11] * 10], x: [m[0], m[4], m[8]], y: [m[1], m[5], m[9]], normal: [m[2], m[6], m[10]] } : null;
}
function sketchProfiles(sketch) {
  const m = matrix(safe(() => sketch.transform, null));
  const profiles = [];
  for (const profile of safe(() => items(sketch.profiles), [])) profiles.push(profileData(profile, m));
  return { frame: sketchFrame(m), profiles };
}
// A body face used as an extrude profile: its boundary loops in mm and a
// frame whose normal points out of the body, in the same shape as a sketch
// profile so a replay can extrude it the same way.
function faceProfile(face) {
  const plane: any = safe(() => face.geometry, null);
  if (String(safe(() => plane.objectType, "")).split("::").pop() !== "Plane") return null;
  let n = vec(plane.normal), x = vec(safe(() => plane.uDirection, null));
  if (!n) return null;
  if (safe(() => face.isParamReversed, false)) n = n.map(v => -v);
  if (!x) x = Math.abs(n[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0];
  const d = x[0] * n[0] + x[1] * n[1] + x[2] * n[2];
  x = [x[0] - d * n[0], x[1] - d * n[1], x[2] - d * n[2]];
  const l = Math.hypot(x[0], x[1], x[2]) || 1; x = x.map(v => v / l);
  const y = [n[1] * x[2] - n[2] * x[1], n[2] * x[0] - n[0] * x[2], n[0] * x[1] - n[1] * x[0]];
  const loops = [];
  for (const loop of safe(() => items(face.loops), [])) {
    const curves = [];
    for (const ce of safe(() => items(loop.coEdges), [])) {
      let pts = safe(() => curvePoints(ce.edge.geometry), []);
      if (safe(() => ce.isOpposedToEdge, false)) pts = pts.slice().reverse();
      curves.push({ type: String(safe(() => ce.edge.geometry.objectType, "")).split("::").pop(), points: pts.map(p => p.map(v => +(v * 10).toFixed(4))) });
    }
    loops.push({ outer: !!safe(() => loop.isOuter, false), curves });
  }
  const o = point(safe(() => plane.origin, null)) || [0, 0, 0];
  const area = safe(() => Number(face.area) * 100, null);
  return { token: safe(() => face.entityToken, null), body: safe(() => face.body.name, null), area_mm2: area, loops,
    frame: { origin: o, x, y, normal: n } };
}
// Names of public properties that currently hold a value; recorded once per
// feature kind whose inputs stay unresolved, to find where Fusion keeps them.
function liveProperties(obj) {
  const names = new Set<string>();
  for (let p = obj; p && p !== Object.prototype; p = Object.getPrototypeOf(p)) {
    for (const k of Object.getOwnPropertyNames(p)) if (k !== "constructor" && !k.startsWith("_")) names.add(k);
  }
  return Array.from(names).filter(k => { const v = safe(() => obj[k], null); return v !== null && v !== undefined && typeof v !== "function"; }).sort();
}
function entityGeometry(e) {
  if (!e) return null;
  const type = String(safe(() => e.objectType, "")).split("::").pop();
  const out: any = { type, name: safe(() => e.name, "") };
  // A pattern's directionOne is a bare Vector3D, not an entity.
  if (type === "Vector3D") { const d = vec(e); if (d) out.direction = d; return out; }
  const body = safe(() => e.body.name, null); if (body) out.body = body;
  if (type === "BRepBody") out.body = out.name;
  const ti = safe(() => e.timelineObject.index, null); if (ti !== null) out.timeline_index = ti;
  // Sketch entities: worldGeometry is in model space, geometry in sketch space.
  const world: any = safe(() => e.worldGeometry, null);
  const g: any = world || safe(() => e.geometry, null);
  if (world) out.world = true;
  if (g) {
    const gt = String(safe(() => g.objectType, "")).split("::").pop(); out.geometry_type = gt;
    const origin = point(safe(() => g.origin, null)); if (origin) out.origin = origin;
    const normal = vec(safe(() => g.normal, null)); if (normal) out.normal = normal;
    const dir = vec(safe(() => g.direction, null)) || vec(safe(() => g.axis, null)); if (dir) out.direction = dir;
    const sp = point(safe(() => g.startPoint, null)); if (sp) { out.start = sp; out.end = point(safe(() => g.endPoint, null)); }
    const radius = safe(() => Number(g.radius) * 10, null); if (radius !== null && !Number.isNaN(radius)) out.radius_mm = radius;
    const major = safe(() => Number(g.majorRadius) * 10, null); if (major !== null && !Number.isNaN(major)) { out.major_radius_mm = major; out.minor_radius_mm = Number(g.minorRadius) * 10; }
    const half = safe(() => Number(g.halfAngle), null); if (half !== null && !Number.isNaN(half)) out.half_angle_rad = half;
  }
  const pof = point(safe(() => e.pointOnFace, null)); if (pof) out.point_on_face = pof;
  const bmin = point(safe(() => e.boundingBox.minPoint, null)); if (bmin && type.startsWith("BRep")) out.bbox = [bmin, point(e.boundingBox.maxPoint)];
  if (type === "BRepEdge") { const a = point(safe(() => e.startVertex.geometry, null)); if (a) { out.start = a; out.end = point(safe(() => e.endVertex.geometry, null)); } }
  return out;
}
function entityList(value) {
  if (!value) return [];
  const count = safe(() => value.count, null);
  if (typeof count === "number" && count >= 0 && count < 10000) { const r = []; for (let k = 0; k < count; k++) r.push(entityGeometry(safe(() => value.item(k), null))); return r.filter(Boolean); }
  const one = entityGeometry(value); return one ? [one] : [];
}
function extentInfo(e) {
  if (!e) return null;
  const out: any = { type: String(safe(() => e.objectType, "")).split("::").pop() };
  const d = safe(() => e.distance.value, null); if (d !== null) out.distance_mm = Number(d) * 10;
  const a = safe(() => e.angle.value, null); if (a !== null) out.angle_rad = Number(a);
  const sym = safe(() => e.isSymmetric, null); if (sym !== null) out.symmetric = sym;
  const pos = safe(() => e.isPositiveDirection, null); if (pos !== null) out.positive = pos;
  const off = safe(() => e.offset.value, null); if (off !== null) out.offset_mm = Number(off) * 10;
  const to = safe(() => e.toEntity, null); if (to) out.to_entity = entityGeometry(to);
  return out;
}
function featureGeometry(entity, kind) {
  const f: any = entity, g: any = {};
  const put = (key, value) => { if (value !== null && value !== undefined && !(Array.isArray(value) && !value.length)) g[key] = value; };
  put("operation", safe(() => f.operation, null));
  put("extent_type", safe(() => f.extentType, null));
  put("start", extentInfo(safe(() => f.startExtent, null)));
  put("extent_one", extentInfo(safe(() => f.extentOne, null)));
  put("extent_two", extentInfo(safe(() => f.extentTwo, null)));
  put("extent", extentInfo(safe(() => f.extentDefinition, null)));
  put("taper_one_rad", safe(() => Number(f.taperAngleOne.value), null));
  put("axis", entityGeometry(safe(() => f.axis, null)));
  put("mirror_plane", entityGeometry(safe(() => f.mirrorPlane, null)));
  put("input_entities", entityList(safe(() => f.inputEntities, null)));
  put("participant_bodies", entityList(safe(() => f.participantBodies, null)).map(b => b.name));
  put("target_body", safe(() => f.targetBody.name, null));
  put("tool_bodies", entityList(safe(() => f.toolBodies, null)).map(b => b.name));
  put("keep_tool_bodies", safe(() => f.isKeepToolBodies, null));
  put("source_bodies", entityList(safe(() => f.sourceBody, null)).map(b => b.name));
  put("transform", matrix(safe(() => f.transform, null)) || matrix(safe(() => f.definition.transform, null)));
  put("distance_mm", safe(() => Number(f.distance.value) * 10, null));
  for (const key of ["quantityOne", "quantityTwo", "quantity"]) put(key, safe(() => Number(f[key].value), null));
  for (const key of ["distanceOne", "distanceTwo"]) put(key + "_mm", safe(() => Number(f[key].value) * 10, null));
  put("total_angle_rad", safe(() => Number(f.totalAngle.value), null));
  put("pattern_distance_type", safe(() => f.patternDistanceType, null));
  put("direction_one", entityGeometry(safe(() => f.directionOne, null)));
  put("direction_two", entityGeometry(safe(() => f.directionTwo, null)));
  put("is_symmetric", safe(() => f.isSymmetric, null));
  put("faces", kind === "ExtrudeFeature" || kind === "RevolveFeature" ? null : entityList(safe(() => f.faces, null)));
  // Fillet / chamfer edge sets: size and (when Fusion still exposes them)
  // the input edges; the result faces above locate the rounded edges.
  put("edge_sets", safe(() => items(f.edgeSets).map(es => {
    const o: any = { type: String(safe(() => es.objectType, "")).split("::").pop() };
    const r = safe(() => Number(es.radius.value) * 10, null); if (r !== null) o.radius_mm = r;
    for (const k of ["distance", "distanceOne", "distanceTwo"]) { const d = safe(() => Number(es[k].value) * 10, null); if (d !== null) o[k + "_mm"] = d; }
    const t = safe(() => es.isTangentChain, null); if (t !== null) o.tangent_chain = t;
    o.edges = entityList(safe(() => es.edges, null));
    return o;
  }), []));
  put("inside_thickness_mm", safe(() => Number(f.insideThickness.value) * 10, null));
  put("outside_thickness_mm", safe(() => Number(f.outsideThickness.value) * 10, null));
  put("pattern_entity_type", safe(() => f.patternEntityType, null));
  put("result_body_names", safe(() => items(f.bodies).map(b => b.name), []));
  if (kind === "ExtrudeFeature") {
    const faces = asList(safe(() => f.profile, null)).filter(p => String(safe(() => p.objectType, "")).endsWith("BRepFace"));
    put("face_profiles", faces.map(faceProfile).filter(Boolean));
  }
  // The faces an offset-faces step moves (Fusion exposes them before the step).
  if (kind === "OffsetFacesFeature") {
    for (const key of ["faces", "inputFaces", "inputEntities"]) {
      const list = entityList(safe(() => f[key], null)).filter(e => e.type === "BRepFace");
      if (list.length) { put("offset_faces", list); break; }
    }
  }
  return g;
}
// Read public API references without inferring missing geometry or dependencies.
// Keep only references represented by actual public Fusion entities.
function referenceInfo(value) {
  if (!value) return null;
  const type = safe(() => value.objectType, "");
  const name = safe(() => value.name, "");
  const token = safe(() => value.entityToken, null);
  const timelineIndex = safe(() => value.timelineObject.index, null);
  const sketchIndex = safe(() => value.parentSketch.timelineObject.index, null);
  const body = safe(() => value.body.name, null);
  if (!type && !name && !token && timelineIndex === null && sketchIndex === null && !body) {
    const nested = safe(() => value.entity, null) || safe(() => value.sketch, null);
    return nested ? referenceInfo(nested) : null;
  }
  return { type, name, token, timeline_index: timelineIndex, sketch_index: sketchIndex, body };
}
function references(value) {
  if (!value) return [];
  if (Array.isArray(value)) return value.flatMap(item => references(item));
  const count = safe(() => value.count, null);
  if (typeof count === "number" && count >= 0 && count < 10000) {
    const result = [];
    for (let k = 0; k < count; k++) result.push(...references(safe(() => value.item(k), null)));
    return result;
  }
  const ref = referenceInfo(value);
  return ref ? [ref] : [];
}
function expectedReferenceFields(kind) {
  if (kind === "Sketch") return ["referencePlane"];
  if (kind === "ExtrudeFeature") return ["profile"];
  if (kind === "RevolveFeature") return ["profile", "axis"];
  if (kind === "SweepFeature") return ["profile", "path"];
  if (kind === "LoftFeature") return ["profiles"];
  if (kind === "PipeFeature") return ["path"];
  if (/CircularPatternFeature/.test(kind)) return ["inputEntities", "axis"];
  if (/RectangularPatternFeature/.test(kind)) return ["inputEntities", "directionOne"];
  if (/MirrorFeature/.test(kind)) return ["inputEntities", "mirrorPlane"];
  if (kind === "CombineFeature") return ["targetBody", "toolBodies"];
  if (/FilletFeature|ChamferFeature|ShellFeature|OffsetFacesFeature|MoveFeature|SplitBodyFeature|SplitFaceFeature/.test(kind)) return ["inputEntities"];
  return [];
}
function featureInputs(entity, kind) {
  const groups = {}, referenceFields = {};
  for (const key of ["profile", "profiles", "axis", "path", "inputEntities", "participantBodies", "targetBody",
    "toolBodies", "mirrorPlane", "faces", "edges", "startExtent", "extentOne", "extentTwo",
    "referencePlane", "referenceEntity", "operation", "directionOne", "directionTwo"]) {
    const value = safe(() => (entity as any)[key], null);
    if (value === null) continue;
    if (typeof value === "number" || typeof value === "string" || typeof value === "boolean") groups[key] = value;
    else {
      const refs = references(value);
      if (refs.length) {
        groups[key] = refs;
        referenceFields[key] = refs;
      }
    }
  }
  const required = expectedReferenceFields(kind);
  const missing = required.filter(key => !referenceFields[key]?.length);
  const hasRefs = Object.keys(referenceFields).length > 0;
  const reference_status = required.length ? (missing.length ? (hasRefs ? "partial" : "unresolved") : "resolved")
    : hasRefs ? "partial_public_api" : "not_applicable";
  return { reference_status, reference_fields: referenceFields, missing_reference_fields: missing, groups };
}
// With the marker at the end of the timeline Fusion no longer exposes inputs
// that later steps consumed: a fillet's edges were rounded away, an extrude's
// sketch profile or a copied body may be gone. Fusion's documented remedy is
// to roll the marker to just before the feature (timelineObject.rollTo(true))
// and read again. needsRepair lists what is missing for one record.
function needsRepair(record) {
  const kind = record.kind, g = record.geometry || {}, out = [];
  if (!kind || kind === "Sketch" || record.suppressed) return out;
  for (const key of record.inputs?.missing_reference_fields || []) out.push(key);
  if (/FilletFeature|ChamferFeature/.test(kind)) {
    if (!(g.edge_sets || []).some(es => (es.edges || []).length)) out.push("edge_sets");
    if (!(g.faces || []).length) out.push("faces");
  }
  if (kind === "CopyPasteBody" && !(g.source_bodies || []).length) out.push("source_bodies");
  if (kind === "ExtrudeFeature" && (record.inputs?.groups?.profile || []).some(r => /BRepFace/.test(r.type || "")) && !(g.face_profiles || []).length) out.push("face_profiles");
  if (kind === "OffsetFacesFeature" && !(g.offset_faces || []).length) out.push("offset_faces");
  if (kind === "RectangularPatternFeature") {
    const d = g.direction_one;
    if (!d || !(d.direction || d.start || d.normal)) out.push("direction_one");
  }
  return Array.from(new Set(out));
}
function asList(v) {
  if (!v) return [];
  const count = safe(() => v.count, null);
  return typeof count === "number" && count >= 0 && count < 10000 ? items(v) : [v];
}
function emptyValue(v) {
  return v === null || v === undefined || (Array.isArray(v) && !v.length) || (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length);
}
// Fill only what the first read left empty; never overwrite a value read at the end.
function mergeGeometry(old, fresh, keys) {
  const g = old || {}, filled = [];
  for (const key of Object.keys(fresh || {})) {
    if (keys && !keys.includes(key)) continue;
    if (key === "edge_sets") {
      const hasEdges = (g.edge_sets || []).some(es => (es.edges || []).length);
      const freshEdges = (fresh.edge_sets || []).some(es => (es.edges || []).length);
      if (!hasEdges && freshEdges) { g.edge_sets = fresh.edge_sets; filled.push(key); }
      continue;
    }
    if (key === "direction_one" || key === "direction_two") {
      const d = g[key], f = fresh[key];
      if (f && (!d || !(d.direction || d.start || d.normal)) && (f.direction || f.start || f.normal)) { g[key] = f; filled.push(key); }
      continue;
    }
    if (emptyValue(g[key]) && !emptyValue(fresh[key])) { g[key] = fresh[key]; filled.push(key); }
  }
  return { geometry: g, filled };
}
// Autodesk stops the job at 900 s and then uploads nothing, so the script
// keeps its own budget and always writes what it has before that limit.
const started = Date.now();
const GEOMETRY_BUDGET_MS = 540 * 1000, HISTORY_BUDGET_MS = 720 * 1000, REPAIR_BUDGET_MS = 660 * 1000;
function elapsed() { return Math.round((Date.now() - started) / 1000); }
function progress(message) { try { adsk.log("[exCAMple " + elapsed() + "s] " + message); } catch {} }
function run() {
  const app = adsk.core.Application.get();
  if (!app) throw new Error("Fusion Application API is unavailable.");
  const importOptions = app.importManager.createFusionArchiveImportOptions("source.f3d");
  if (!importOptions) throw new Error("Fusion could not read the uploaded .f3d archive.");
  progress("importing source.f3d");
  const document = app.importManager.importToNewDocument(importOptions);
  if (!document) throw new Error("Fusion did not import the uploaded .f3d archive.");
  const designProduct = document.products.itemByProductType("DesignProductType");
  const design = designProduct as adsk.fusion.Design;
  if (!design) throw new Error("The imported archive does not expose a Fusion Design.");
  // A direct-modeling design (for example an imported STEP) has no timeline;
  // Fusion throws "this is not a parametric design". Report its final
  // geometry with an explicit note instead of failing the whole job.
  const parametric = safe(() => design.timeline.count >= 0, false) === true;
  const timeline: any = parametric ? design.timeline : { count: 0, markerPosition: 0, item: () => null };
  const original = timeline.markerPosition;
  progress("imported; " + timeline.count + " timeline items, " + safe(() => design.rootComponent.allOccurrences.count, "?") + " occurrences");
  timeline.markerPosition = timeline.count;
  // Occurrence placements are read once, at the end of the timeline; later
  // writes can happen while the marker is rolled back.
  const tree = componentTree(design);
  const features = [], library: any = { meshes: {}, _keys: {}, _faceBudget: 40000, _fineBudget: 600000 };
  const params = parametric ? safe(() => featureParameters(design), {}) : {};
  const taskParameters = safe(() => JSON.parse(adsk.parameters), {});
  const historyOnly = taskParameters.mode === "history";
  // Rolling the timeline marker back for intermediate geometry hung the
  // hosted Fusion engine on 4 of 6 tested files (V8 and three SDRAC parts),
  // and Autodesk then has no time left to upload anything. Intermediate
  // checkpoints are therefore opt-in; the default reads the complete history
  // and the final geometry without any rollback.
  const captureCheckpoints = !historyOnly && taskParameters.checkpoints === true;
  // Targeted re-reads (one marker move per feature that lacks inputs) are on
  // by default; { "repair": false } turns them off.
  const repairInputs = parametric && taskParameters.repair !== false;
  const timing = { import_s: elapsed(), final_geometry_s: null, history_s: null, geometry_stopped_at_index: null, history_stopped_at_index: null,
    repair_s: null, repair_planned: 0, repair_done: 0, repair_filled: 0, repair_stopped_at_index: null };
  // The final model is captured first: if the budget runs out, the note still
  // has the finished geometry and the intermediate checkpoints that fit.
  progress("parameters read; capturing final geometry");
  const finalState = historyOnly ? { meshes: [], errors: [] } : safe(() => meshSnapshot(design, library), { meshes: [], errors: [{ error: "Final geometry capture failed" }] });
  timing.final_geometry_s = elapsed();
  progress("final geometry: " + finalState.meshes.length + " bodies");
  // Large assemblies can contain hundreds of timeline objects. Capture a
  // bounded set of geometry checkpoints while retaining every source item.
  const snapshotInterval = historyOnly ? null : Math.max(1, Math.ceil(timeline.count / 8));
  const checkpoints = [];
  // Pass 1 reads every timeline item with the marker at the end. Rolling the
  // marker back is what was observed to hang Fusion, so it is left to pass 2
  // and the complete history is written before any rollback.
  for (let i = 0; i < timeline.count; i++) {
    if (Date.now() - started > HISTORY_BUDGET_MS) {
      if (timing.history_stopped_at_index === null) { timing.history_stopped_at_index = i; progress("time budget reached; remaining timeline items are listed without details from index " + i); }
      features.push({ index: i, name: safe(() => timeline.item(i).name, ""), kind: "", component: "", suppressed: false, parameters: params[i] || [],
        inputs: { sketches: [], features: [], reference_status: "not_extracted" }, sketch: [], state: [],
        extraction_error: "Not extracted: the Autodesk 900-second processing limit was reached before this item." });
      continue;
    }
    const item = timeline.item(i);
    progress("item " + i + " / " + timeline.count + ": " + safe(() => item.name, ""));
    const record: any = { index: i, name: safe(() => item.name, ""), kind: "", component: "", suppressed: false,
      parameters: params[i] || [], inputs: { sketches: [], features: [], reference_status: "not_extracted" },
      sketch: [], state: [] };
    try {
      const entity = item.entity;
      if (entity) {
        record.kind = String(safe(() => entity.objectType, "")).split("::").pop();
        record.component = safe(() => (entity as any).parentComponent.name, "");
        record.suppressed = !!safe(() => (entity as any).isSuppressed, false);
        record.inputs = safe(() => featureInputs(entity, record.kind), record.inputs);
        if (record.kind === "Sketch") record.sketch = sketchData(entity);
        if (record.kind === "Sketch") record.sketch_geometry = safe(() => sketchProfiles(entity), null);
        else record.geometry = safe(() => featureGeometry(entity, record.kind), null);
        // Bodies this feature created or changed, read at the end of the
        // timeline; the page highlights them on the final model.
        const resultBodies = safe(() => items((entity as any).bodies), []);
        if (resultBodies.length) record.result_bodies = resultBodies.map(b => ({ body: safe(() => b.name, ""), component: safe(() => b.parentComponent.name, "") }));
      } else {
        record.kind = String(safe(() => item.objectType, "TimelineObject")).split("::").pop();
        record.inputs.reference_status = "not_applicable";
        record.reference_note = "This source timeline row has no single public API entity; its name and order were retained.";
        if (!/TimelineGroup|Snapshot|Joint|MotionLink|Occurrence|TimelineObject/i.test(record.kind)) record.unresolved = "No public Fusion API entity was exposed for " + record.kind + ".";
      }
    } catch (error) {
      record.extraction_error = String(error);
    }
    features.push(record);
    if (captureCheckpoints && (i === 0 || (i + 1) % snapshotInterval === 0 || i === timeline.count - 1)) checkpoints.push(i);
  }
  timing.history_s = elapsed();
  // Autodesk uploads this file even when it stops the job, so the complete
  // history and final geometry survive a hang in pass 2.
  writeOutput(checkpoints.length ? checkpoints[0] : null);
  progress("history written (" + features.length + " items); " + checkpoints.length + " geometry checkpoints to capture");
  // Pass 1b: re-read only the features that lack inputs, in timeline order so
  // the marker mostly moves forward. The file is rewritten every 15 s, so a
  // hang loses at most the last few re-reads.
  if (repairInputs) {
    const todo = features.filter(r => !r.extraction_error && needsRepair(r).length).map(r => r.index);
    timing.repair_planned = todo.length;
    progress("re-reading " + todo.length + " features with missing inputs");
    let lastWrite = Date.now();
    const probed = {};
    try {
      for (const i of todo) {
        if (Date.now() - started > REPAIR_BUDGET_MS) { timing.repair_stopped_at_index = i; progress("repair budget reached at index " + i); break; }
        const record = features[i], wanted = needsRepair(record), t0 = Date.now();
        const repair: any = { wanted, filled: [] };
        try {
          const item = timeline.item(i);
          // Before the feature: its input edges, faces, profiles and bodies exist.
          item.rollTo(true);
          const entity: any = timeline.item(i).entity;
          if (entity) {
            const inputs = safe(() => featureInputs(entity, record.kind), null);
            if (inputs) {
              for (const key of Object.keys(inputs.reference_fields)) {
                if (!record.inputs.reference_fields?.[key]?.length) {
                  (record.inputs.reference_fields ||= {})[key] = inputs.reference_fields[key];
                  (record.inputs.groups ||= {})[key] = inputs.groups[key];
                  repair.filled.push("inputs." + key);
                }
              }
              const missing = expectedReferenceFields(record.kind).filter(key => !record.inputs.reference_fields?.[key]?.length);
              record.inputs.missing_reference_fields = missing;
              if (!missing.length && expectedReferenceFields(record.kind).length) record.inputs.reference_status = "resolved";
            }
            // A profile whose token the sketch record lacks is added to that
            // sketch, so a replay finds it by token as usual.
            for (const p of asList(safe(() => entity.profiles ?? entity.profile, null))) {
              if (!p) continue;
              const token = safe(() => p.entityToken, null), si = safe(() => p.parentSketch.timelineObject.index, null);
              const sketch = si !== null ? features[si] : null;
              if (!token || !sketch || !sketch.sketch_geometry) continue;
              if (sketch.sketch_geometry.profiles.some(q => q.token === token)) continue;
              const m = matrix(safe(() => p.parentSketch.transform, null));
              const data: any = profileData(p, m); data.added_by_repair = i;
              sketch.sketch_geometry.profiles.push(data);
              if (!sketch.sketch_geometry.frame) sketch.sketch_geometry.frame = sketchFrame(m);
              repair.filled.push("profile@" + si);
            }
            const before = safe(() => featureGeometry(entity, record.kind), null);
            // Result faces only exist after the feature; everything else is read before it.
            const merged = mergeGeometry(record.geometry, before, Object.keys(before || {}).filter(k => k !== "faces"));
            record.geometry = merged.geometry; repair.filled.push(...merged.filled);
            if (needsRepair(record).length && !probed[record.kind]) { probed[record.kind] = true; repair.live_properties = safe(() => liveProperties(entity), []); }
          }
          if (wanted.includes("faces")) {
            item.rollTo(false);
            const after = safe(() => featureGeometry(timeline.item(i).entity, record.kind), null);
            const merged = mergeGeometry(record.geometry, after, ["faces"]);
            record.geometry = merged.geometry; repair.filled.push(...merged.filled);
          }
        } catch (error) {
          repair.error = String(error);
        }
        repair.s = +((Date.now() - t0) / 1000).toFixed(2);
        record.repair = repair;
        timing.repair_done += 1; if (repair.filled.length) timing.repair_filled += 1;
        if (Date.now() - lastWrite > 15000) { writeOutput(checkpoints.length ? checkpoints[0] : null); lastWrite = Date.now(); }
      }
    } finally {
      timeline.markerPosition = timeline.count;
    }
    timing.repair_s = elapsed();
    progress("re-read " + timing.repair_done + " of " + todo.length + "; " + timing.repair_filled + " gained data");
    writeOutput(checkpoints.length ? checkpoints[0] : null);
  }
  // Pass 2: intermediate geometry, saved after every checkpoint.
  try {
    for (let k = 0; k < checkpoints.length; k++) {
      const i = checkpoints[k];
      if (Date.now() - started > GEOMETRY_BUDGET_MS) { timing.geometry_stopped_at_index = i; progress("geometry budget reached at index " + i); break; }
      try {
        progress("rolling marker to " + (i + 1));
        timeline.markerPosition = i + 1;
        progress("meshing checkpoint " + i);
        const state = meshSnapshot(design, library, true);
        features[i].state = state.meshes;
        if (state.errors.length) features[i].mesh_errors = state.errors;
      } catch (error) {
        features[i].mesh_errors = [{ error: "Geometry checkpoint failed: " + String(error) }];
      }
      writeOutput(k + 1 < checkpoints.length ? checkpoints[k + 1] : null);
    }
  } finally {
    timeline.markerPosition = original;
  }
  writeOutput(timing.geometry_stopped_at_index);
  document.close(false);
  progress("output written");
  adsk.log("exCAMple extracted " + features.length + " actual Fusion timeline items and " + Object.keys(library.meshes).length + " unique mesh states.");
  // pendingCheckpoint: the index of the next intermediate capture not yet
  // done (null once all are done). The page marks such a result as partial.
  function writeOutput(pendingCheckpoint) {
    const stopped = timing.history_stopped_at_index;
    const data = { format: "excadmple-extract", version: 1,
      source: { file: safe(() => JSON.parse(adsk.parameters).sourceName, "uploaded.f3d"), units: safe(() => design.unitsManager.defaultLengthUnits, "unknown"),
        coordinate_space: "Fusion API mesh coordinates converted from cm to mm", timeline_count: features.length,
        extraction_complete: pendingCheckpoint === null, history_complete: stopped === null,
        partial_stopped_at_index: pendingCheckpoint, geometry_checkpoints_planned: checkpoints.length,
        extracted_at: new Date().toISOString(), extraction: "Autodesk Fusion Automation API",
        capture_mode: historyOnly ? "history-only" : captureCheckpoints ? "history-final-and-intermediate-geometry" : "history-and-final-geometry",
        parametric, history_note: parametric ? null : "This Fusion design has no parametric timeline (direct-modeling design, e.g. imported geometry); only its final geometry is available.",
        intermediate_geometry_note: captureCheckpoints || historyOnly ? null : "Intermediate geometry was not captured: rolling the Fusion timeline back hung Autodesk's hosted engine on several test files.",
        geometry_snapshot_interval: snapshotInterval, geometry_checkpoint_count: features.filter(feature => feature.state.length).length,
        input_repair: repairInputs ? "Features lacking inputs at the end of the timeline were re-read with the marker just before them (and after them for result faces); see each feature's repair field." : null,
        timing, time_budget_reached: timing.geometry_stopped_at_index !== null || stopped !== null || timing.repair_stopped_at_index !== null },
      component_tree: tree, meshes: library.meshes, features,
      final_state: finalState.meshes, final_bodies: finalState.bodies || [], final_mesh_errors: finalState.errors };
    try { writeFileSync("history.extract.json", JSON.stringify(data)); }
    catch (error) { progress("output write failed: " + String(error)); }
  }
}
try { run(); }
catch (error) {
  // Without this line Autodesk reports only a missing output file.
  try { adsk.log("[exCAMple] extraction failed: " + String(error) + " " + String((error as any)?.stack || "").slice(0, 600)); } catch {}
  throw error;
}
`;

// Autodesk refused a work item ("failedinstructions") once the inline
// script grew past about 40 KB; a 38 KB one ran. Comment lines and
// indentation are dropped before sending (the script has no multi-line
// strings, so this changes no code).
function compactScript(text) {
  return text.split("\n").filter(line => !/^\s*\/\//.test(line)).map(line => line.trim()).filter(Boolean).join("\n");
}
const SCRIPT_LIMIT = 38000;

module.exports = { script, compactScript, SCRIPT_LIMIT };
