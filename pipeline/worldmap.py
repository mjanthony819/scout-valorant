"""World -> minimap pixel conversion shared by pipeline and checks."""
import json
ORI = {
 "id": lambda u,v:(u,v), "flipx": lambda u,v:(1-u,v), "flipy": lambda u,v:(u,1-v), "flipxy": lambda u,v:(1-u,1-v),
 "rot90": lambda u,v:(v,1-u), "rot270": lambda u,v:(1-v,u), "rot90f": lambda u,v:(1-v,1-u), "rot270f": lambda u,v:(v,u),
}
def to_uv(x, y, bounds):
    u = (x - bounds["min"]["x"]) / (bounds["max"]["x"] - bounds["min"]["x"])
    v = 1 - (y - bounds["min"]["y"]) / (bounds["max"]["y"] - bounds["min"]["y"])
    return u, v
def to_px(x, y, t, W, H):
    u, v = to_uv(x, y, t["bounds"])
    u, v = ORI[t.get("ori","id")](u, v)
    return (t["ax"]*u + t["bx"]) * W, (t["ay"]*v + t["by"]) * H
