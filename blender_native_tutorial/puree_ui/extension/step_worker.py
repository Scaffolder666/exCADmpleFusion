"""External Python worker for local STEP analysis and optional AI draft.

Requires cadquery in EXCAM_STEP_PYTHON. No Blender API or user scene writes.
Only geometry summaries and the user-entered context are sent to an explicitly
configured model endpoint when Generate is requested.
"""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import urllib.request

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
    endpoint=os.environ.get('EXCAM_AI_ENDPOINT','').strip()
    model=os.environ.get('EXCAM_AI_MODEL','').strip()
    if not endpoint or not model:
        return {'status':'analyzed','message':'STEP analyzed. Configure EXCAM_AI_ENDPOINT and EXCAM_AI_MODEL to generate an AI draft.'}
    if not endpoint.startswith('https://') and not endpoint.startswith(('http://127.0.0.1:','http://localhost:')):
        raise ValueError('AI endpoint must use HTTPS (or local loopback HTTP)')
    system="""You are an expert Blender modeling instructor. Use the provided B-rep
summary to propose a plausible Blender-native reconstruction from an empty scene.
Do not claim to recover the original design history. Never output executable code.
Return a JSON object with title, assumptions, and steps (array). Each step has
title, native Blender operator identifier, user-facing tool name, shortcut,
selection instruction, numerical parameters, expected geometry change, and
optional teaching_note. Include teaching_note only for important decisions,
explain tool choice and benefits. Identify inferred explanations vs user-provided
context. Explicitly mark uncertain or unsupported geometry. The output is a draft,
not a verified reconstruction. Do not suggest non-native proprietary tools."""
    payload={'model':model,'messages':[{'role':'system','content':system},
        {'role':'user','content':json.dumps({'geometry':summary,'optional_context':context})}],
        'response_format':{'type':'json_object'}}
    headers={'Content-Type':'application/json'}
    token=os.environ.get('EXCAM_AI_API_KEY')
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(endpoint,data=json.dumps(payload).encode(),headers=headers,method='POST')
    with urllib.request.urlopen(req,timeout=180) as res:
        response=json.load(res)
    draft=json.loads(response['choices'][0]['message']['content'])
    if not isinstance(draft,dict) or not isinstance(draft.get('steps'),list) or not draft['steps']:
        raise ValueError('Model response did not contain a structured tutorial draft')
    if len(draft['steps'])>80:raise ValueError('Draft exceeds prototype step limit')
    (out/'draft.json').write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf8')
    return {'status':'draft','message':'AI draft saved. Native geometry reconstruction and validation are required before Play.'}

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
