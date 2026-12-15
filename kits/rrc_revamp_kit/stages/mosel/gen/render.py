from route import *
from PIL import Image, ImageDraw
def render(paths, fn, win=(-2000,8000,-8000,7000), S=0.09):
    x0,x1,y0,y1=win; W,H=int((x1-x0)*S),int((y1-y0)*S)
    im=Image.open('/home/claude/area2.png').convert('RGB') if win==(-2000,8000,-8000,7000) and S==0.09 else Image.new('RGB',(W,H),'white')
    d=ImageDraw.Draw(im)
    def px(e,n): return (e-x0)*S,(y1-n)*S
    cols=[(255,0,0),(255,0,255),(0,160,255),(255,140,0)]
    for i,p in enumerate(paths):
        d.line([px(*NODEPOS[n]) for n in p],fill=cols[i%4],width=4)
        a=px(*NODEPOS[p[0]]); d.ellipse([a[0]-7,a[1]-7,a[0]+7,a[1]+7],fill=cols[i%4])
    im.save(fn)
