#!/usr/bin/env python3
"""Fit world->minimap transforms per map by matching position density to the map image."""
import json, sys
import numpy as np
from PIL import Image, ImageDraw

maps = json.load(open("/tmp/grid/raw/state.json"))["maps"]
N = 256

def positions(mp):
    xs=[];ys=[]
    for fn,kx,ky in (("/tmp/grid/raw/casts.jsonl","x","y"),("/tmp/grid/raw/kills.jsonl","kx","ky")):
        with open(fn) as f:
            for line in f:
                r=json.loads(line)
                if r["map"]==mp:
                    xs.append(r[kx]); ys.append(r[ky])
    return np.array(xs,dtype=np.float64), np.array(ys,dtype=np.float64)

def mask_of(path):
    im = Image.open(path).convert("RGBA")
    a = np.array(im)
    alpha = a[...,3] > 10
    rgb = a[...,:3].astype(int)
    bright = rgb.mean(axis=2)
    floor = alpha & (bright > 25)   # exclude pure black background
    return im, floor

def density_grid(x, y, b):
    x0,y0,x1,y1 = b["min"]["x"],b["min"]["y"],b["max"]["x"],b["max"]["y"]
    u = (x-x0)/(x1-x0); v = 1-(y-y0)/(y1-y0)
    g = np.zeros((N,N),dtype=np.float64)
    xi = np.clip((u*N).astype(int),0,N-1); yi = np.clip((v*N).astype(int),0,N-1)
    np.add.at(g,(yi,xi),1.0)
    return g

def score(g, m, ax, bx, ay, by):
    """Histogram intersection between warped density and mask, both normalised."""
    yy, xx = np.mgrid[0:N,0:N]
    u = (xx+0.5)/N; v=(yy+0.5)/N
    su = (u-bx)/ax; sv=(v-by)/ay
    ok = (su>=0)&(su<1)&(sv>=0)&(sv<1)
    gi = np.clip((sv*N).astype(int),0,N-1); gj=np.clip((su*N).astype(int),0,N-1)
    mass = np.where(ok, g[gi,gj], 0.0)
    tot = mass.sum()
    if tot <= 0: return -1
    p = mass/tot
    q = m/m.sum()
    return np.minimum(p,q).sum()

def fit(mp, b, path):
    x,y = positions(mp)
    g = density_grid(x,y,b); g = g/g.max()
    im, mask = mask_of(path)
    m = np.array(Image.fromarray((mask*255).astype(np.uint8)).resize((N,N), Image.BILINEAR),dtype=np.float64)/255.0
    best=(-1,1,0,1,0)
    for ax in np.arange(0.55,1.21,0.05):
        for bx in np.arange(-0.40,0.26,0.05):
            for ay in np.arange(0.55,1.21,0.05):
                for by in np.arange(-0.40,0.26,0.05):
                    s=score(g,m,ax,bx,ay,by)
                    if s>best[0]: best=(s,ax,bx,ay,by)
    # refine
    s0,ax0,bx0,ay0,by0 = best
    for ax in np.arange(ax0-0.04,ax0+0.041,0.01):
        for bx in np.arange(bx0-0.04,bx0+0.041,0.01):
            for ay in np.arange(ay0-0.04,ay0+0.041,0.01):
                for by in np.arange(by0-0.04,by0+0.041,0.01):
                    s=score(g,m,ax,bx,ay,by)
                    if s>best[0]: best=(s,ax,bx,ay,by)
    return best

if __name__=="__main__":
    targets = sys.argv[1:] or ["ascent"]
    out = {}
    try: out = json.load(open("web/data/transforms.json"))
    except Exception: out = {}
    for mp in targets:
        b=maps[mp]; path=f"web/assets/maps/{mp}.png"
        s,ax,bx,ay,by = fit(mp,b,path)
        out[mp]={"ax":ax,"bx":bx,"ay":ay,"by":by,"score":round(s,4),"bounds":b}
        print(mp, out[mp], flush=True)
    import os; os.makedirs("web/data",exist_ok=True)
    json.dump(out, open("web/data/transforms.json","w"), indent=1)
