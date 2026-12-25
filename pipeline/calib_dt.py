#!/usr/bin/env python3
"""Symmetric distance-transform fit of world->minimap transform (no collapse, no rotation)."""
import json, sys, os
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.optimize import minimize

maps=json.load(open("/tmp/grid/raw/state.json"))["maps"]
N=256

def load(mp):
    xs=[];ys=[]
    for fn,kx,ky in (("/tmp/grid/raw/casts.jsonl","x","y"),("/tmp/grid/raw/kills.jsonl","kx","ky")):
        for line in open(fn):
            r=json.loads(line)
            if r["map"]==mp: xs.append(r[kx]); ys.append(r[ky])
    b=maps[mp]
    x=np.array(xs); y=np.array(ys)
    u=(x-b["min"]["x"])/(b["max"]["x"]-b["min"]["x"]); v=1-(y-b["min"]["y"])/(b["max"]["y"]-b["min"]["y"])
    g=np.zeros((N,N),dtype=np.float32)
    xi=np.clip((u*N).astype(int),0,N-1); yi=np.clip((v*N).astype(int),0,N-1)
    np.add.at(g,(yi,xi),1.0)
    return g

def floor_mask(path):
    a=np.array(Image.open(path).convert("RGBA").resize((N,N),Image.BILINEAR))
    alpha=a[...,3]>10; bright=a[...,:3].astype(int).mean(axis=2)
    return (alpha&(bright>25))

def bilin(img, u, v):
    # u,v in [0,1] image coords
    x=np.clip(u*(N-1),0,N-1); y=np.clip(v*(N-1),0,N-1)
    x0=np.floor(x).astype(int); y0=np.floor(y).astype(int)
    x1=np.clip(x0+1,0,N-1); y1=np.clip(y0+1,0,N-1)
    fx=x-x0; fy=y-y0
    return (img[y0,x0]*(1-fx)*(1-fy)+img[y0,x1]*fx*(1-fy)+img[y1,x0]*(1-fx)*fy+img[y1,x1]*fx*fy)

def fit(mp):
    g=load(mp)
    m=floor_mask(f"web/assets/maps/{mp}.png")
    d_to_floor=distance_transform_edt(~m)/N     # distance to nearest floor pixel
    occ=g>0
    d_to_occ=distance_transform_edt(~occ)/N
    # sample points
    ys,xs=np.nonzero(g>0)
    w=g[ys,xs]; w=w/w.sum()
    pu=(xs+0.5)/N; pv=(ys+0.5)/N
    # floor pixels to match the other way
    fy,fx=np.nonzero(m)
    fu=(fx+0.5)/N; fv=(fy+0.5)/N
    sel=np.random.default_rng(0).choice(len(fu), size=min(20000,len(fu)), replace=False)
    fu,fv=fu[sel],fv[sel]
    def obj(p):
        ax,bx,ay,by=p
        if not(0.4<ax<1.8 and 0.4<ay<1.8): return 10.0
        U=ax*pu+bx; V=ay*pv+by
        # density points should be on floor
        d1=float((bilin(d_to_floor,U,V)*w).sum())
        # floor should be near occupied (inverse map)
        iu=(fu-bx)/ax; iv=(fv-by)/ay
        inside=(iu>=0)&(iu<1)&(iv>=0)&(iv<1)
        d2=float(bilin(d_to_occ,iu[inside],iv[inside]).mean()) if inside.any() else 1.0
        return d1+0.5*d2
    best=None
    for start in [(1.0,0,1.0,0),(0.9,0.05,0.9,0.05),(1.1,-0.05,1.1,-0.05)]:
        r=minimize(obj,start,method="Nelder-Mead",options={"maxiter":2000,"xatol":1e-4,"fatol":1e-6})
        if best is None or r.fun<best.fun: best=r
    return float(best.fun), [float(v) for v in best.x]

if __name__=="__main__":
    try: out=json.load(open("web/data/transforms.json"))
    except Exception: out={}
    for mp in sys.argv[1:]:
        s,p=fit(mp)
        ax,bx,ay,by=p
        out[mp]={"ax":ax,"bx":bx,"ay":ay,"by":by,"score":round(s,5),"bounds":maps[mp]}
        print(mp, round(s,5), [round(v,4) for v in p], flush=True)
    os.makedirs("web/data",exist_ok=True); json.dump(out,open("web/data/transforms.json","w"),indent=1)
