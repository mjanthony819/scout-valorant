#!/usr/bin/env python3
"""Align player-position occupancy to the minimap floor mask by IoU, coordinate descent."""
import json, sys, os
import numpy as np
from PIL import Image

maps=json.load(open("/tmp/grid/raw/state.json"))["maps"]
N=128

def occ(mp):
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
    a=np.array(Image.open(path).convert("RGBA"))
    alpha=a[...,3]>10; bright=a[...,:3].astype(int).mean(axis=2)
    fl=(alpha&(bright>25)).astype(np.uint8)*255
    m=np.array(Image.fromarray(fl).resize((N,N),Image.BILINEAR),dtype=np.float32)/255.0
    return (m>0.5).astype(np.float32)

yy,xx=np.mgrid[0:N,0:N]
UU=(xx+0.5)/N; VV=(yy+0.5)/N

def warp_occ(g, ax,bx,ay,by):
    su=(UU-bx)/ax; sv=(VV-by)/ay
    ok=(su>=0)&(su<1)&(sv>=0)&(sv<1)
    gi=np.clip((sv*N).astype(int),0,N-1); gj=np.clip((su*N).astype(int),0,N-1)
    w=np.where(ok,g[gi,gj],0.0)
    return (w>0).astype(np.float32), ok

def iou(g,m,ax,bx,ay,by):
    w,ok=warp_occ(g,ax,bx,ay,by)
    inter=(w*m).sum(); union=w.sum()+m.sum()-inter
    if union<=0: return 0.0, 0.0
    return inter/union, ok.mean()

def fit(mp):
    g=occ(mp); m=floor_mask(f"web/assets/maps/{mp}.png")
    # start: bounds map to full image
    ax=ay=1.0; bx=by=0.0
    best,_=iou(g,m,ax,bx,ay,by)
    for step in (0.08,0.04,0.02,0.01):
        improved=True
        while improved:
            improved=False
            for name in ("ax","bx","ay","by"):
                for d in (-step,step):
                    cand=dict(ax=ax,bx=bx,ay=ay,by=by); cand[name]=cand[name]+d
                    s,_=iou(g,m,cand["ax"],cand["bx"],cand["ay"],cand["by"])
                    if s>best+1e-5:
                        best=s; ax,bx,ay,by=cand["ax"],cand["bx"],cand["ay"],cand["by"]; improved=True
    return best,ax,bx,ay,by

if __name__=="__main__":
    targets=sys.argv[1:]
    try: out=json.load(open("web/data/transforms.json"))
    except Exception: out={}
    for mp in targets:
        s,ax,bx,ay,by=fit(mp)
        out[mp]={"ax":ax,"bx":bx,"ay":ay,"by":by,"score":round(float(s),4),"bounds":maps[mp]}
        print(mp, round(s,4), round(ax,4), round(bx,4), round(ay,4), round(by,4), flush=True)
    os.makedirs("web/data",exist_ok=True); json.dump(out,open("web/data/transforms.json","w"),indent=1)
