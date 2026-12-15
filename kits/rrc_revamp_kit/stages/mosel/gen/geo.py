import json, math, numpy as np
LAT0,LON0=49.56,7.265
S_M=0.28           # metres per stud
E0,N0=3300.0,-1000.0  # real local metres of map (0,0)
def en(lat,lon): return (lon-LON0)*111320*math.cos(math.radians(LAT0)), (lat-LAT0)*110540
def ll(E,N): return LAT0+N/110540, LON0+E/(111320*math.cos(math.radians(LAT0)))
def map2en(x,z): return E0+np.asarray(x)*S_M, N0-np.asarray(z)*S_M
def en2map(E,N): return (np.asarray(E)-E0)/S_M, -(np.asarray(N)-N0)/S_M
