import json, sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.optimize import minimize
maps=json.load(open("/tmp/grid/raw/state.json"))["maps"]
N=192
def load(mp):
    xs=[];ys=[]
    for fn,kx,ky in (("/tmp/grid/raw/casts.jsonl","x","y"),("/tmp/grid/raw/kills.jsonl","kx","ky")):
        for line in open(fn):
            r=json.loads(line)
            if r["map"]==mp: xs.append(r[kx]); ys.append(r[ky])
    b=maps[mp]; x=np.array(xs); y=np.array(ys)
    u=(x-b["min"]["x"])/(b["max"]["x"]-b["min"]["x"]); v=1-(y-b["min"]["y"])/(b["max"]["y"]-b["min"]["y"])
    return u,v
def floor_mask(path):
    a=np.array(Image.open(path).convert("RGBA").resize((N,N),Image.BILINEAR))
    alpha=a[...,3]>10; bright=a[...,:3].astype(int).mean(axis=2)
    return (alpha&(bright>25))
def bilin(img,u,v):
    x=np.clip(u*(N-1),0,N-1); y=np.clip(v*(N-1),0,N-1)
    x0=np.floor(x).astype(int); y0=np.floor(y).astype(int)
    x1=np.clip(x0+1,0,N-1); y1=np.clip(y0+1,0,N-1)
    fx=x-x0; fy=y-y0
    return img[y0,x0]*(1-fx)*(1-fy)+img[y0,x1]*fx*(1-fy)+img[y1,x0]*(1-fx)*fy+img[y1,x1]*fx*fy
ORI={
 "id": lambda u,v:(u,v), "flipx": lambda u,v:(1-u,v), "flipy": lambda u,v:(u,1-v), "flipxy": lambda u,v:(1-u,1-v),
 "rot90": lambda u,v:(v,1-u), "rot270": lambda u,v:(1-v,u), "rot90f": lambda u,v:(1-v,1-u), "rot270f": lambda u,v:(v,u),
}
mp=sys.argv[1]
u,v=load(mp); m=floor_mask(f"web/assets/maps/{mp}.png")
d_floor=distance_transform_edt(~m)/N; d_occ=distance_transform_edt(~(np.zeros((N,N),bool)))/N
res={}
for name,f in ORI.items():
    uu,vv=f(u,v)
    g=np.zeros((N,N)); 
    xi=np.clip((uu*N).astype(int),0,N-1); yi=np.clip((vv*N).astype(int),0,N-1)
    np.add.at(g,(yi,xi),1.0)
    ys,xs=np.nonzero(g>0); w=g[ys,xs]; w/=w.sum()
    pu=(xs+0.5)/N; pv=(ys+0.5)/N
    fy,fx=np.nonzero(m); fu=(fx+0.5)/N; fv=(fy+0.5)/N
    d_occ=distance_transform_edt(~(g>0))/N
    def obj(p):
        ax,bx,ay,by=p
        if not(0.5<ax<1.6 and 0.5<ay<1.6): return 5.0
        d1=float((bilin(d_floor,ax*pu+bx,ay*pv+by)*w).sum())
        iu=(fu-bx)/ax; iv=(fv-by)/ay
        ins=(iu>=0)&(iu<1)&(iv>=0)&(iv<1)
        d2=float(bilin(d_occ,iu[ins],iv[ins]).mean()) if ins.any() else 1.0
        return d1+0.5*d2
    r=minimize(obj,[1,0,1,0],method="Nelder-Mead",options={"maxiter":1200})
    res[name]=(round(float(r.fun),5),[round(float(x),4) for x in r.x])
    print(name,res[name],flush=True)
best=min(res.items(),key=lambda kv:kv[1][0]); print("BEST",best)
import os, json as _j
path="web/data/transforms.json"
try: out=_j.load(open(path))
except Exception: out={}
fun,p=best[1]
out[mp]={"ori":best[0],"ax":p[0],"bx":p[1],"ay":p[2],"by":p[3],"score":fun,"bounds":maps[mp]}
os.makedirs("web/data",exist_ok=True); _j.dump(out,open(path,"w"),indent=1)
