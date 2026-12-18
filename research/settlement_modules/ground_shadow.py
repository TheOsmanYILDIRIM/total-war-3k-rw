from PIL import Image, ImageDraw, ImageFilter
import numpy as np, math, json
from pathlib import Path
S=4
az=math.radians(10); el=math.radians(60)
r=np.array([math.cos(az),math.sin(az),0]); up=np.array([-math.sin(el)*math.sin(az),math.sin(el)*math.cos(az),math.cos(el)])
def rect(x,y,w,d,z=0):return [(x-w/2,y-d/2,z),(x+w/2,y-d/2,z),(x+w/2,y+d/2,z),(x-w/2,y+d/2,z)]
models={
 'Thatch A':('thatch_a',[rect(0,0,9.35,6.35)],[rect(0,0,10,7,2.55)],5.05),
 'Thatch B':('thatch_b',[rect(-1.345,.4,7.75,6.15),rect(3.755,-.875,2.95,3.4)],[rect(-1.345,.4,8.32,6.62,2.54),rect(3.91,-.875,3.175,3.79,2.1)],4.7),
 'Tile A':('home_a',[rect(0,0,9.4,6.5),rect(0,-3.39,1.75,.47)],[rect(0,0,10.1,7.24,3.28)],5.66),
 'Tile B':('home_b',[rect(-.35,1.4,9.52,5.12),rect(3,-2.85,2.82,4.02),rect(-1,-1.27,1.55,.55)],[rect(-.35,1.4,10,6.06,3.2),rect(3,-3,3.18,4.7,2.57)],5.16)}
def layers(key,angle,root,ppu=2.8):
 # ppu=2.8 reproduces the accepted 100% preview. Anchors are approximate until city integration.
 # Ground only; unchanged RGB. Returns separate shadow and architecture layers plus anchor metadata.
 if ppu!=2.8: raise ValueError("Preview is calibrated only at 2.8 px/model unit; rescale shadow parameters and test for other scales")
 folder,foot,roofs,h=models[key];t=math.radians(-angle);rot=np.array([[math.cos(t),-math.sin(t),0],[math.sin(t),math.cos(t),0],[0,0,1]])
 def rotate(v):return np.array(v)@rot.T
 def project(v):return np.column_stack((v@r,-v@up))*ppu
 fp=[project(rotate(q)) for q in foot];rp=[rotate(q) for q in roofs];allx=np.concatenate([project(q) for q in rp]); minx,maxx=allx[:,0].min(),allx[:,0].max(); bottom=np.concatenate(fp)[:,1].max()
 name={0:'front',90:'right',180:'rear',270:'left'}[angle];src=Image.open(Path(root)/folder/f'{name}.png').convert('RGBA');w=round(maxx-minx);hh=round(w*src.height/src.width);canvas=(w+36,hh+34);off=np.array([14-minx,hh+12-bottom]);
 obj=src.resize((w,hh),Image.Resampling.LANCZOS)
 def shadow(polys,alpha,blur,dilate=0):
  im=Image.new('L',(canvas[0]*S,canvas[1]*S));d=ImageDraw.Draw(im)
  for q in polys:d.polygon([tuple(x) for x in ((q+off)*S)],fill=alpha)
  if dilate:im=im.filter(ImageFilter.MaxFilter(2*dilate*S+1))
  return im.filter(ImageFilter.GaussianBlur(blur*S)).resize(canvas,Image.Resampling.LANCZOS)
 rgba=Image.new('RGBA',canvas)
 if True:
  cast=[]
  for q in rp:
   v=q.copy();v[:,0]+=.55*h;v[:,1]-=.35*h;v[:,2]=0;cast.append(project(v))
  # diffuse cast and narrow dense contact; anchored to footprint, not alpha silhouette
  for mask,col in [(shadow(cast,104,1.45),(27,29,19)),(shadow(fp,130,1.25,1),(27,29,19)),(shadow(fp,190,.45,1),(22,24,17))]:
   sh=Image.new('RGBA',canvas,(*col,0));sh.putalpha(mask);rgba.alpha_composite(sh)
 architecture=Image.new('RGBA',canvas);architecture.alpha_composite(obj,(14,12));return rgba,architecture,{'ground_anchor':off.tolist(),'sprite_size':[w,hh],'pixels_per_unit':ppu,'sprite_offset':[14,12]}
