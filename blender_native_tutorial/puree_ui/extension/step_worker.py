"""External Python worker for local STEP analysis and optional AI draft.

Requires cadquery in EXCAM_STEP_PYTHON. No Blender API or user scene writes.
Only geometry summaries and the user-entered context are sent to the Gemini API when Upload is requested.
"""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import urllib.request
import urllib.error

def vec(v):
    return [round(float(x),5) for x in v.toTuple()]

def analyze(source,out):
    import cadquery as cq
    objects=cq.importers.importStep(str(source)).vals()
    if not objects:raise ValueError('STEP contains no readable shapes')
    shape=cq.Compound.makeCompound(objects) if len(objects)>1 else objects[0]
    bounds=shape.BoundingBox()
    faces=shape.Faces()
    face_info=[]
    for f in sorted(faces,key=lambda f:f.Area(),reverse=True)[:150]:
        item={'type':f.geomType(),'area_mm2':round(f.Area(),5),'center_mm':vec(f.Center())}
        try:item['normal']=vec(f.normalAt())
        except Exception:pass
        face_info.append(item)
    summary={'units':'mm (OpenCASCADE import)','bounds_mm':{
        'min':[bounds.xmin,bounds.ymin,bounds.zmin],
        'max':[bounds.xmax,bounds.ymax,bounds.zmax],
        'size':[bounds.xlen,bounds.ylen,bounds.zlen]},
        'solids':len(shape.Solids()),'faces':len(faces),
        'face_types':dict(Counter(f.geomType() for f in faces)),
        'largest_faces':face_info,'volume_mm3':round(shape.Volume(),5)}
    out.mkdir(parents=True,exist_ok=True)
    (out/'geometry.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    # SVG of the actual tessellated target model, not a generic CAD icon.
    span=max(bounds.xlen,bounds.ylen,bounds.zlen,.001)
    vertices,triangles=shape.tessellate(max(.01,span*.012))
    points=[(float(v.x),float(v.y),float(v.z)) for v in vertices]
    if not points:raise ValueError('No tessellated geometry')
    # Optional target geometry for comparison. Normalize the longest axis
    # to four Blender units; preserve original millimetres in the summary.
    if len(points)<=60000 and len(triangles)<=60000:
        center=[(lo+hi)/2 for lo,hi in zip(summary['bounds_mm']['min'],summary['bounds_mm']['max'])]
        factor=4/span
        mesh={'vertices':[[round((p[i]-center[i])*factor,6) for i in range(3)] for p in points],
              'faces':[list(t) for t in triangles],
              'scale_mm_per_unit':span/4}
        (out/'reference.json').write_text(json.dumps(mesh,separators=(',',':')),encoding='utf8')
        summary['normalized_reference']={'longest_axis_blender_units':4,'mm_per_blender_unit':span/4}
        (out/'geometry.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    def project(p):
        x,y,z=p
        return ((x-y)*.7071,(x+y)*.4082-z*.8165,(x+y+z)*.57735)
    projected=[project(p) for p in points]
    x0=min(p[0] for p in projected);x1=max(p[0] for p in projected)
    y0=min(p[1] for p in projected);y1=max(p[1] for p in projected)
    scale=min(210/max(.001,x1-x0),120/max(.001,y1-y0))
    cx=(x0+x1)/2;cy=(y0+y1)/2
    polys=[]
    for tri in triangles:
        a,b,c=(projected[i] for i in tri)
        u=[b[j]-a[j] for j in range(3)];v=[c[j]-a[j] for j in range(3)]
        normal=u[0]*v[1]-u[1]*v[0]
        color='#9eb5c4' if normal>0 else '#6e899d'
        coords=' '.join(f'{120+(p[0]-cx)*scale:.1f},{70+(p[1]-cy)*scale:.1f}' for p in (a,b,c))
        polys.append(((a[2]+b[2]+c[2])/3,f'<polygon points="{coords}" fill="{color}" stroke="#516b7d" stroke-width=".25"/>'))
    # Thumbnail quality bounded; do not generate giant SVG documents.
    polys.sort(key=lambda p:p[0])
    if len(polys)>12000:polys=polys[::math.ceil(len(polys)/12000)]
    svg='<svg xmlns="http://www.w3.org/2000/svg" width="240" height="140" viewBox="0 0 240 140"><rect width="240" height="140" fill="#e7edf1"/>'+''.join(p[1] for p in polys)+'</svg>'
    (out/'preview.svg').write_text(svg,encoding='utf8')
    return summary

def ai_draft(summary,context,out):
    token=os.environ.get('GEMINI_API_KEY','').strip()
    if not token:raise ValueError('Gemini API key not configured.')
    model=os.environ.get('EXCAM_GEMINI_MODEL','gemini-3.8-flash').strip()
    import re
    if not re.fullmatch(r'gemini-[a-zA-Z0-9.-]+',model):raise ValueError('Invalid Gemini model identifier')
    endpoint='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
    system="""You are a fabrication-aware design instructor generating an executable interactive Blender tutorial from STEP geometry and optional design/fabrication context.
CORE GOAL: explain how fabrication considerations influence design choices. Do not provide a general product-design lecture or invent a designer's intent. Use supplied fabrication process, material, machine limits and intended use when available. If absent, explicitly identify any assumed process and distinguish plausible implications from verified manufacturing constraints. Never infer exact machine limits, cost, strength, tolerance, material, printability or historical design intent from shape alone.
TEACHER VOICE: write as an instructor designing the part live in Blender, speaking to a learner who models alongside ("we"). Follow the order a teacher uses: what we are making and what it must do; which fabrication condition or assumption shapes that; therefore which geometric decision we make; then we carry it out with a native operation. Function is stated only as the requirement a fabrication trade-off acts on, never as a separate design lecture.
Overview: 2 short sentences, 25–45 words. Identify the artifact and purpose; state the fabrication context/assumption and the main fabrication-driven design goal(s). Do not list every operation.
Chapter reasoning: open with the part's requirement in one clause, then the fabrication cause, geometric consequence and trade-off, labelled as an assumption where not supplied.
The player itself demonstrates Blender's mechanics in Blender's own look: entering Edit Mode (Tab), switching select mode (1/2/3), clicking the toolbar tool or pressing its shortcut, the modal header value and the Adjust Last Operation panel, and it frames the view at chapter starts. Do not narrate these mechanics; speech carries the design reasoning. Each beat's speech is shown verbatim in the on-screen card while it is spoken, so write it as readable on-screen text (15–40 words); caption is used only for silent beats.
Organize chapters by manufacturing-related decisions (e.g., assembly/part consolidation, material use, accessibility, tool radius, stock dimensions, build direction, support/overhang, thickness/clearance, achievable detail). Choose only concerns supported by geometry and context. No generic comfort/aesthetics/function narration unless it creates a specific fabrication trade-off.
Separate routine implementation operations from meaningful teaching moments. Every operation must be executable and visibly demonstrated with tool, selected geometry and parameters. The player synthesizes selection and drag gestures from native operation results; do NOT invent recorded mouse coordinates or arbitrary code. Most routine operations should run silently without spotlight, callout, camera jump or Next. Use at most 1–2 spoken teaching beats and at most one first-visit confirmation per chapter, only when a fabrication constraint materially changes a decision. Explain the cause, geometric consequence and relevant trade-off in natural concise sentences (15–40 words per beat). Show the relevant geometry before the operation, or the result after it. No repetition of tool names, shortcut instructions or the chapter rationale in speech unless necessary for understanding. Chapters without meaningful fabrication reasoning should not be invented; group their routine actions into adjacent real decisions.
Return JSON only, format "excadmple.native-ops.v1", title, description, overview, base {"kind":"cube"} or {"kind":"plane"}, decisions array and steps array (1–20). Each decision has id, title (fabrication-driven goal), reasoning (concise fabrication-to-geometry explanation, with assumptions or checks, max 1800 characters), source "ai-inferred" or "context-supported", step_ids (ordered operation IDs), script (ordered teaching beats). Decisions must partition all steps exactly once in execution order. Each teaching beat has step_id, phase, target, title, caption (max 250 chars), speech (max 1000 chars), confirm (boolean). Legal phase/target pairs: TOOL/tool or overview, SELECT/geometry or overview, OPERATE/geometry, PARAMETER/result, WHY/result or overview. Only include meaningful beats, ordered by step and phase, at most one per phase. Each decision needs at least one spoken fabrication explanation. Every step has unique id,title,tool,shortcut,mode "EDIT_MESH",select,operator,args,duration (2–120 seconds). teaching {"emphasis":"key" or "routine","focus":"detail" or "overview"}. Use short 2–5 second durations for routine steps. 
Native operation whitelist:
mesh.extrude_region_move {"distance":number} (global Z);
mesh.bevel {"offset":positive number,"segments":integer 1–16};
mesh.inset {"thickness":positive number,"depth":number};
transform.translate {"value":[x,y,z]};
transform.rotate {"angle":radians,"orient_axis":"X" or "Y" or "Z"};
transform.resize {"value":[x,y,z]};
mesh.subdivide {"number_cuts":integer 1–4};
mesh.intersect_boolean {"cutter_center":[x,y,z],"cutter_size":[x,y,z],"operation":"DIFFERENCE" or "UNION" or "INTERSECT"} (closed cube operand).
Selectors: top_face,bottom_face,front_face,back_face,left_face,right_face,all_faces,all_verts,all_edges,highest_edges. Cube and plane start at size 2. Use normalized target geometry with longest axis 4 Blender units; do not treat normalized dimensions as real manufacturing units. If plausible reconstruction is unsupported, return description explaining limitation and steps as an empty array. Never claim exact geometry correspondence or fabricate a manufacturing analysis."""
    payload={'systemInstruction':{'parts':[{'text':system}]},
             'contents':[{'role':'user','parts':[{'text':json.dumps({'geometry':summary,'optional_context':context})}]}],
             'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':12000}}
    headers={'Content-Type':'application/json','x-goog-api-key':token}
    req=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=headers,method='POST')
    try:
        with urllib.request.urlopen(req,timeout=180) as res:response=json.load(res)
    except urllib.error.HTTPError as exc:
        raise RuntimeError('Gemini API request failed (HTTP '+str(exc.code)+'). Check key, quota and model access.') from None
    candidates=response.get('candidates',[])
    if not candidates:raise ValueError('Gemini returned no tutorial candidate')
    parts=candidates[0].get('content',{}).get('parts',[])
    draft=json.loads(''.join(p.get('text','') for p in parts if not p.get('thought')))
    if not isinstance(draft,dict) or not isinstance(draft.get('steps'),list):
        raise ValueError('Model response did not contain a structured tutorial draft')
    if len(draft['steps'])>80:raise ValueError('Draft exceeds prototype step limit')
    (out/'draft.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    if not draft['steps']:
        return {'status':'draft','message':str(draft.get('description','Model cannot be reconstructed using supported tools.'))[:600]}
    if draft['steps']:
        (out/'candidate.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    return {'status':'draft','message':'AI draft saved. Geometry correspondence is not verified.'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--generate',action='store_true')
    args=p.parse_args()
    out=args.directory
    try:
        summary=analyze(args.source,out)
        result={'status':'analyzed','message':'STEP geometry ready.'}
        if args.generate:
            context=(out/'context.txt').read_text(encoding='utf8') if (out/'context.txt').exists() else ''
            result=ai_draft(summary,context,out)
    except Exception as exc:
        result={'status':'error','message':str(exc)[:600]}
    (out/'result.json').write_text(json.dumps(result),encoding='utf8')

if __name__=='__main__':main()
