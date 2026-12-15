import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
import os
D=os.environ.get("POLAND_DATA","/mnt/user-data/uploads/rrc_revamp_kit/stages/poland/terrain/")
def tris(name):
    a=np.loadtxt(D+name+"_tris.txt",delimiter=",").reshape(-1,3,3)
    return a
def union(T,buf=0.0):
    polys=[]
    for t in T:
        p=Polygon(t[:,[0,2]])
        if p.area>1e-4: polys.append(p.buffer(buf) if buf else p)
    return unary_union(polys)
