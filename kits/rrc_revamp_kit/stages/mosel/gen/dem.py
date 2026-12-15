import numpy as np, math, os
from PIL import Image
from scipy.ndimage import map_coordinates
from geo import *
Z=14; X0,X1,Y0,Y1=8518,8527,5581,5593
A=np.zeros(((Y1-Y0+1)*256,(X1-X0+1)*256),np.float32)
for x in range(X0,X1+1):
    for y in range(Y0,Y1+1):
        im=np.asarray(Image.open(f'/home/claude/mm/dem/{Z}_{x}_{y}.png').convert('RGB')).astype(np.float32)
        A[(y-Y0)*256:(y-Y0+1)*256,(x-X0)*256:(x-X0+1)*256]=im[...,0]*256+im[...,1]+im[...,2]/256-32768
def demm(E,N):
    lat,lon=ll(np.asarray(E,float),np.asarray(N,float)); n=2**Z
    px=((lon+180)/360*n-X0)*256
    py=((1-np.log(np.tan(np.radians(lat))+1/np.cos(np.radians(lat)))/math.pi)/2*n-Y0)*256
    return map_coordinates(A,[py-0.5,px-0.5],order=1,mode='nearest')
