#!/usr/bin/env python3
"""Fast world->minimap fit: robust density bbox -> floor mask bbox, then small local refine."""
import json, sys, os
import numpy as np
from PIL import Image

maps = json.load(open("/tmp/grid/raw/state.json"))["maps"]
N = 128

def positions(mp):
    xs=[];ys=[]
    for fn,kx,ky in (("/tmp/grid/raw/casts.jsonl","x","y"),("/tmp/grid/raw/kills.jsonl","kx","ky")):
        with open(fn) as f:
            for line in f:
                r=json.loads(line)
                if r["map"]==mp: xs.append(r[kx]); ys.append(r[ky])
    return np.array(xs), np.array(ys)

def mask_of(path, n=N):
    a = np.array(Image.open(path).convert("RGBA"))
    alpha = a[...,3] > 10
    bright = a[...,:3].astype(int).mean(axis=2)
    floor = alpha & (bright > 25)
    im = Image.fromarray((floor*255).astype(np.uint8)).resize((n,n), Image.BILINEAR)
    m = np.array(im, dtype=np.float64)/255.0
    ys,xs = np.nonzero(m > 0.5)
    return m, xs.min()/n, xs.max()/n, ys.min()/n, ys.max()/n

def density(x,y,b,n=N):
    x0,y0,x1,y1=b["min"]["x"],b["min"]["y"],b["max"]["x"],b["max"]["y"]
    u=(x-x0)/(x1-x0); v=1-(y-y0)/(y1-y0)
    g=np.zeros((n,n))
    xi=np.clip((u*n).astype(int),0,n-1); yi=np.clip((v*n).astype(int),0,n-1)
    np.add.at(g,(yi,xi),1.0)
    ys,xs=np.nonzero(g)
    # robust bbox on weighted percentiles
    px=np.percentile(np.repeat(np.arange(n), g.sum(axis=0).astype(int)),[1,99])
    py=np.percentile(np.repeat(np.arange(n), g.sum(axis=1).astype(int)),[1,99])
    return g, px[0]/n, px[1]/n, py[0]/n, py[1]/n

def fit(mp,b,path):
    m, mx0,mx1,my0,my1 = mask_of(path)
    g, dx0,dx1,dy0,dy1 = density(*positions(mp),b)
    ax=(mx1-mx0)/max(dx1-dx0,1e-6); bx=mx0-ax*dx0
    ay=(my1-my0)/max(dy1-dy0,1e-6); by=my0-ay*dy0
    # local refine on histogram intersection
    yy,xx=np.mgrid[0:N,0:N]; u=(xx+0.5)/N; v=(yy+0.5)/N
    q=m/m.sum(); g=g/g.max()
    best=(-1,ax,bx,ay,by)
    for sax in (0.94,0.97,1.0,1.03,1.06):
        for sbx in (-0.02,-0.01,0,0.01,0.02):
            for say in (0.94,0.97,1.0,1.03,1.06):
                for sby in (-0.02,-0.01,0,0.01,0.02):
                    A=ax*sax; B=bx+sbx; C=ay*say; D=by+sby
                    su=(u-B)/A; sv=(v-D)/C
                    ok=(su>=0)&(su<1)&(sv>=0)&(sv<1)
                    gi=np.clip((sv*N).astype(int),0,N-1); gj=np.clip((su*N).astype(int),0,N-1)
                    mass=np.where(ok,g[gi,gj],0.0); t=mass.sum()
                    if t<=0: continue
                    s=np.minimum(mass/t,q).sum()
                    if s>best[0]: best=(s,A,B,C,D)
    return best

if __name__=="__main__":
    targets=sys.argv[1:] or ["ascent"]
    try: out=json.load(open("web/data/transforms.json"))
    except Exception: out={}
    for mp in targets:
        s,ax,bx,ay,by=fit(mp,maps[mp],f"web/assets/maps/{mp}.png")
        out[mp]={"ax":float(ax),"bx":float(bx),"ay":float(ay),"by":float(by),"score":float(round(s,4)),"bounds":maps[mp]}
        print(mp,{k:round(v,4) if isinstance(v,float) else v for k,v in out[mp].items() if k!="bounds"},flush=True)
    os.makedirs("web/data",exist_ok=True); json.dump(out,open("web/data/transforms.json","w"),indent=1)
