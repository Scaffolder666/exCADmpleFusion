"""an independent check of each rebuilt part: how far its surface is from the original (both ways), and its volume"""
import sys,json,os,numpy as np,cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
def pts(s,n,rng):
    v,t=s.tessellate(s.BoundingBox().DiagonalLength*1e-4,.1); v=np.array([p.toTuple() for p in v]); t=np.array(t); a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]]
    ar=np.linalg.norm(np.cross(b-a,c-a),axis=1); k=rng.choice(len(t),n,p=ar/ar.sum()); u=rng.dirichlet((1,1,1),n)
    return u[:,:1]*a[k]+u[:,1:2]*b[k]+u[:,2:]*c[k]
def far(P,s):
    f=cq.Compound.makeCompound(s.Faces()); return max(BRepExtrema_DistShapeShape(cq.Vertex.makeVertex(*map(float,p)).wrapped,f.wrapped).Value() for p in P)
src,js=sys.argv[1:3]; i=json.load(open(js)); r=js.replace('.json','.step')
if os.path.exists(r):
    T=cq.importers.importStep(src).val(); S=cq.importers.importStep(r).val(); rng=np.random.default_rng(5); d=T.BoundingBox().DiagonalLength
    n=250 if len(T.Faces())<80 else 120
    dev=max(far(pts(T,n,rng),S),far(pts(S,n,rng),T))/d*100; dv=abs(S.Volume()/T.Volume()-1)*100
    i.update(dev_pct=round(dev,4),vol_pct=round(dv,4),grade='exact' if dev<=.5 and dv<=1 else 'close' if dev<=3 and dv<=5 else 'wrong')
else: i['grade']='none'
json.dump(i,open(js,'w')); print(i['part'],i.get('faces'),i.get('grade'),i.get('iou'),i.get('dev_pct'),i.get('vol_pct'),i.get('steps'),i.get('way'),i.get('note',''),i.get('error',''),i.get('seconds'))
