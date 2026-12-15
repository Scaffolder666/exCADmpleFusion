"""Read-only: print the product structure of an assembly STEP file.

  python assembly_tree.py ASSEMBLY.step

Counts sub-assembly uses, leaf part uses, instances with a rotation, distinct
part names and tree depth. Used to check what multi-part information the
original files keep (see tools/feature_probe/MULTIPART.md). Writes nothing.
"""
import sys, json, collections
sys.path.insert(0, __import__('os').path.dirname(__file__))
from split_assembly import read, name_of
from OCP.TDF import TDF_LabelSequence, TDF_Label
from OCP.XCAFDoc import XCAFDoc_ShapeTool
tool=read(sys.argv[1])
roots=TDF_LabelSequence(); tool.GetFreeShapes(roots)
stats=collections.Counter(); rows=[]
def walk(lab,depth,path):
    if tool.IsAssembly_s(lab):
        stats['assemblies']+=1
        comps=TDF_LabelSequence(); tool.GetComponents_s(lab,comps,False)
        for i in range(1,comps.Length()+1):
            c=comps.Value(i); ref=TDF_Label(); tool.GetReferredShape_s(c,ref)
            loc=tool.GetLocation_s(c).Transformation()
            t=loc.TranslationPart(); 
            rows.append({'depth':depth,'assembly':name_of(lab),'instance':name_of(c),'part':name_of(ref),
                         'translation':[round(t.X(),2),round(t.Y(),2),round(t.Z(),2)],
                         'rotated': abs(abs(loc.GetRotation().W())-1)>1e-9})
            walk(ref,depth+1,path+[name_of(c)])
    else: stats['leaf_uses']+=1
for i in range(1,roots.Length()+1): walk(roots.Value(i),0,[])
print(json.dumps({"roots":roots.Length(),**stats,"instances":len(rows),"rotated":sum(r["rotated"] for r in rows),"defs":len({r["part"] for r in rows}),"max_depth":max(r["depth"] for r in rows)+1},indent=0))
