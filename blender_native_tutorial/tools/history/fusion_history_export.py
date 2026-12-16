"""Run inside Fusion's Python scripting environment on the open benchmark.
Exports source history, not inferred operations. Does not save the design.
"""
import json
import traceback
from pathlib import Path

def items(collection):
    return [collection.item(i) for i in range(collection.count)]

def vec(p):
    return [p.x * 10, p.y * 10, p.z * 10]

def parameter(p):
    return {"name": p.name, "expression": p.expression, "value_internal": p.value,
            "unit": p.unit}

def snapshot(design):
    result = []
    for comp in items(design.allComponents):
        for body in items(comp.bRepBodies):
            try:
                mesh = body.meshManager.createMeshCalculator()
                mesh.setQuality(1)
                m = mesh.calculate()
                result.append({"component": comp.name, "body": body.name,
                               "vertices_mm": [vec(p) for p in m.nodeCoordinates],
                               "triangles": list(m.nodeIndices), "volume_mm3": body.volume * 1000})
            except Exception as exc:
                result.append({"component": comp.name, "body": body.name, "error": str(exc)})
    return result

def feature(entity):
    if entity is None:
        return {}
    out = {"name": entity.name if hasattr(entity, "name") else "",
           "type": entity.objectType}
    if hasattr(entity, "parentComponent"):
        out["component"] = entity.parentComponent.name
    for attr in ("operation", "isSolid", "isSuppressed"):
        try:
            value = getattr(entity, attr)
            if isinstance(value, (bool, int, float, str)):
                out[attr] = value
        except Exception:
            pass
    for attr in ("extentOne", "extentTwo", "angle", "distance"):
        try:
            value = getattr(entity, attr)
            if hasattr(value, "expression"):
                out[attr] = parameter(value)
            elif hasattr(value, "distance"):
                out[attr] = {"type": value.objectType, "distance": parameter(value.distance)}
            elif hasattr(value, "angle"):
                out[attr] = {"type": value.objectType, "angle": parameter(value.angle)}
        except Exception:
            pass
    if entity.objectType.endswith("::Sketch"):
        curves = []
        for curve in items(entity.sketchCurves):
            entry = {"type": curve.objectType}
            for attr in ("startSketchPoint", "endSketchPoint", "centerSketchPoint"):
                try:
                    entry[attr] = vec(getattr(curve, attr).worldGeometry)
                except Exception:
                    pass
            try:
                entry["radius_mm"] = curve.radius * 10
            except Exception:
                pass
            curves.append(entry)
        out["curves"] = curves
    return out

def export(design, destination):
    timeline = design.timeline
    original = timeline.markerPosition
    records = []
    try:
        for i in range(timeline.count):
            obj = timeline.item(i)
            record = {"index": i, "name": obj.name}
            try:
                timeline.markerPosition = i + 1
                record.update(feature(obj.entity))
                record["after"] = snapshot(design)
            except Exception as exc:
                record["error"] = str(exc)
            records.append(record)
        timeline.moveToEnd()
        final = snapshot(design)
        report = {"format": "excample.fusion-history.v1", "source": "Fusion native API",
                  "units": "mm", "coordinate_space": "component-local",
                  "timeline": records, "final": final,
                  "parameters": [parameter(p) for p in items(design.allParameters)]}
        Path(destination).write_text(json.dumps(report), encoding="utf-8")
    finally:
        timeline.markerPosition = original

def run(context):
    import adsk.core
    import adsk.fusion
    app = adsk.core.Application.get()
    ui = app.userInterface
    try:
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            raise ValueError("Open the F3D design first.")
        dialog = ui.createFileDialog()
        dialog.title = "Export exCAMple native history"
        dialog.filter = "JSON files (*.json)"
        dialog.initialFilename = "fusion-history.json"
        if dialog.showSave() == adsk.core.DialogResults.DialogOK:
            export(design, dialog.filename)
            ui.messageBox("History exported. No design save was performed.")
    except Exception:
        ui.messageBox(traceback.format_exc())
