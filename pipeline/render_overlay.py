import json, sys
import numpy as np
from PIL import Image
maps=json.load(open("/tmp/grid/raw/state.json"))["maps"]
T=json.load(open("web/data/transforms.json"))
mp=sys.argv[1]
b=maps[mp]; t=T[mp]
xs=[];ys=[]
for fn,kx,ky in (("/tmp/grid/raw/casts.jsonl","x","y"),("/tmp/grid/raw/kills.jsonl","kx","ky")):
    for line in open(fn):
        r=json.loads(line)
        if r["map"]==mp: xs.append(r[kx]); ys.append(r[ky])
x=np.array(xs); y=np.array(ys)
u=(x-b["min"]["x"])/(b["max"]["x"]-b["min"]["x"]); v=1-(y-b["min"]["y"])/(b["max"]["y"]-b["min"]["y"])
u=t["ax"]*u+t["bx"]; v=t["ay"]*v+t["by"]
img=Image.open(f"web/assets/maps/{mp}.png").convert("RGBA"); W,H=img.size
h=np.zeros((H,W),dtype=np.float32)
xi=np.clip((u*W).astype(int),0,W-1); yi=np.clip((v*H).astype(int),0,H-1)
ok=(u>=0)&(u<1)&(v>=0)&(v<1)
np.add.at(h,(yi[ok],xi[ok]),1)
h=np.log1p(h); h/=max(h.max(),1e-6)
over=np.zeros((H,W,4),dtype=np.uint8); over[...,0]=255; over[...,3]=(h*230).astype(np.uint8)
img.alpha_composite(Image.fromarray(over))
img.save(f"/tmp/grid/ov_{mp}.png")
print("saved", mp, "in-bounds frac", round(ok.mean(),3))
