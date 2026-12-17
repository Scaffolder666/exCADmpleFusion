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
      const mesh = calculator.calculate();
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
      names.push({ mesh: id, body: safe(() => body.name, ""), component: safe(() => body.parentComponent.name, ""),
        occurrence: safe(() => body.assemblyContext.name, null) });
    } catch (error) {
      errors.push({ component: safe(() => body.parentComponent.name, ""), body: safe(() => body.name, ""), error: String(error) });
    }
  }
  return { meshes: state, errors, bodies: names };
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
// Autodesk stops the job at 900 s and then uploads nothing, so the script
// keeps its own budget and always writes what it has before that limit.
const started = Date.now();
const GEOMETRY_BUDGET_MS = 540 * 1000, HISTORY_BUDGET_MS = 720 * 1000;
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
  const features = [], library = { meshes: {}, _keys: {} };
  const params = parametric ? safe(() => featureParameters(design), {}) : {};
  const taskParameters = safe(() => JSON.parse(adsk.parameters), {});
  const historyOnly = taskParameters.mode === "history";
  // Rolling the timeline marker back for intermediate geometry hung the
  // hosted Fusion engine on 4 of 6 tested files (V8 and three SDRAC parts),
  // and Autodesk then has no time left to upload anything. Intermediate
  // checkpoints are therefore opt-in; the default reads the complete history
  // and the final geometry without any rollback.
  const captureCheckpoints = !historyOnly && taskParameters.checkpoints === true;
  const timing = { import_s: elapsed(), final_geometry_s: null, history_s: null, geometry_stopped_at_index: null, history_stopped_at_index: null };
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
        timing, time_budget_reached: timing.geometry_stopped_at_index !== null || stopped !== null },
      component_tree: componentTree(design), meshes: library.meshes, features,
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

module.exports = { script };
