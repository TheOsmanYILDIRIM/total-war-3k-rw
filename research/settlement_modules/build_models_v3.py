"""Han model library V2. Geometry-only, consistent UVs, one light. Z up, plan Y south.
Uses archived technical model body definitions (not baked sprite pixels).
"""
import argparse, math, json, random, zipfile, re
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
from numba import njit
from scipy.ndimage import distance_transform_edt
from upgrade import enhance, beam
p=argparse.ArgumentParser();p.add_argument('--compact',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--textures',type=Path);p.add_argument('--mesh-only',action='store_true');a=p.parse_args();out=a.out;out.mkdir(exist_ok=True,parents=True)
MAT=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay']
PAL=np.array([(177,158,122),(111,80,57),(100,108,103),(168,139,83),(148,119,83),(144,139,123),(87,115,129),(61,49,40),(153,113,77),(83,91,86),(143,82,61),(167,109,78)],float)
REPEAT=np.array([3,2,2,2,4,3,2,2,2,1,2,2],float)
# Materials represent albedo; all shadows are computed later. UV repeats in physical units.
class Mesh:
 def __init__(self,seed=0):self.tri=[];self.uv=[];self.norm=[];self.mat=[];self.rng=random.Random(seed)
 def face(self,q,col,normal=None,uv=None):
  q=np.asarray(q,float);mi=col if isinstance(col,(int,np.integer)) else classify(col)
  for j in range(1,len(q)-1):
   v=q[[0,j,j+1]];n=np.cross(v[1]-v[0],v[2]-v[0]);l=np.linalg.norm(n)
   if l<1e-8:continue
   n=n/l
   if normal is not None and n@normal<0:v=v[[0,2,1]];n=-n; inds=[0,j+1,j]
   else:inds=[0,j,j+1]
   if uv is not None:t=np.asarray(uv)[inds]
   else:
    # Face-independent axes, not a new arbitrary orientation for each triangle.
    if abs(n[2])>.75:u=np.array([1.,0,0]);vv=np.array([0.,1,0])
    elif abs(n[0])>abs(n[1]):u=np.array([0.,1,0]);vv=np.array([0.,0,1])
    else:u=np.array([1.,0,0]);vv=np.array([0.,0,1])
    t=np.column_stack([v@u,v@vv])/REPEAT[mi]
   self.tri.append(v);self.uv.append(t);self.norm.append(n);self.mat.append(mi)
 def box(self,x,y,z,w,d,h,col,variation=0):
  if min(w,d,h)<=1e-7:return
  v=np.array([[x-w/2,y-d/2,z],[x+w/2,y-d/2,z],[x+w/2,y+d/2,z],[x-w/2,y+d/2,z]]);q=v+[0,0,h]
  mi=col if isinstance(col,(int,np.integer)) else classify(col)
  def add(pts):
   pts=np.asarray(pts);uv=None
   if mi in (1,7,8,10):
    # Wood grain follows the longest tangent dimension of each beam or board.
    axes=np.where(np.ptp(pts,axis=0)>1e-8)[0];sizes=np.array([w,d,h]);g=axes[np.argmax(sizes[axes])];u=next(i for i in axes if i!=g);uv=pts[:,[u,g]]/REPEAT[mi]
   self.face(pts,mi,uv=uv)
  add(v[::-1]);add(q)
  for i in range(4):j=(i+1)%4;add([v[i],v[j],q[j],q[i]])
 def body(self,x,y,z,w,d,h,wall='plaster',wood='wood',door=True,window=True):
  self.box(x,y,z,w,d,h,wall)
  for yy in (y-d/2,y+d/2):
   for xx in np.linspace(x-w/2+.14,x+w/2-.14,4):self.box(xx,yy,z,.24,.22,h,wood)
   for zz in (z+.15,z+h-.20):self.box(x,yy,zz,w,.14,.18,wood)
  for xx in (x-w/2,x+w/2):
   self.box(xx,y,z,.18,.22,h,wood);self.box(xx,y,z+h-.18,.14,d,.18,wood)
  if door:
   yy=y-d/2-.08;self.box(x,yy,z,1.25,.14,h*.76,7)
   for xx in (x-.65,x,x+.65):self.box(xx,yy-.08,z,.10,.09,h*.76,1)
  if window:
   for xx in (x-w*.28,x+w*.28):
    self.box(xx,y-d/2-.09,z+h*.42,.84,.12,.65,7)
    for dx in (-.4,0,.4):self.box(xx+dx,y-d/2-.16,z+h*.42,.075,.07,.65,1)
 def append(self,m,center=(0,0,0),angle=0,scale=1):
  t=math.radians(angle);r=np.array([[math.cos(t),-math.sin(t),0],[math.sin(t),math.cos(t),0],[0,0,1]])
  self.tri.extend(np.asarray(m.tri)@r.T*scale+center);self.norm.extend(np.asarray(m.norm)@r.T);self.uv.extend(m.uv);self.mat.extend(m.mat)
 def arrays(self):return np.asarray(self.tri,np.float32),np.asarray(self.uv,np.float32),np.asarray(self.norm,np.float32),np.asarray(self.mat,np.int32)
# Explicit mapping of original reference body colors; no technical roof colors used.
COLORS={0:[(203,184,145),(198,176,135),(201,178,134),(190,169,134),(187,169,141),(177,156,119),(178,145,106),(197,165,119)],1:[(105,75,53),(106,74,56),(106,77,60),(101,72,48),(105,76,57),(92,64,43),(126,92,61)],5:[(135,142,148),(143,146,146),(123,130,138),(139,143,145),(142,143,146),(135,139,139),(112,126,105),(108,108,117)],7:[(66,59,55),(59,49,44),(68,56,45),(63,51,45),(57,48,42)],8:[(150,109,72),(173,132,85),(159,117,77),(157,113,81),(173,146,95),(180,145,101)],10:[(139,76,64),(164,72,57)],11:[(171,112,83),(155,103,79),(154,108,90),(118,86,73)]}
STR={'plaster':0,'wood':1,'woodlight':8,'dark':7,'earth':4,'stone':5,'thatch':3,'red':10}
def classify(col):
 if isinstance(col,str):return STR[col]
 q=np.array(col);return min(COLORS,key=lambda k:min(np.linalg.norm(q-np.array(c)) for c in COLORS[k]))
def shade(col,f):return col # remove reference shading from material identity
# Curved roofs with matching hip seams, thick fascia and actual raised ridge + tile rolls.
def roof(m,cx,cy,w,d,z,rise,mat=2,hip=.32,angle=0,lift=.19,gable=False):
 x,y=w/2,d/2;r=x*(1-hip) if not gable else x;theta=math.radians(angle);ct,st=math.cos(theta),math.sin(theta)
 def tr(q):return np.array([cx+q[0]*ct-q[1]*st,cy+q[0]*st+q[1]*ct,q[2]])
 def height(t,s):return z+rise*(1-t)**1.48+lift*(t**6)*abs(s)**6+.055*t**6
 def pt(f,s,t):
  span=r+(x-r)*t
  if f<2:return tr([s*span,(-1 if f==0 else 1)*y*t,height(t,s)])
  return tr([(-1 if f==2 else 1)*span,s*y*t,height(t,1)])
 @lru_cache(maxsize=None)
 def uv(f,s,t):
  # u across tile rows; v follows the curved slope, uniform across each roof patch.
  run=y if f<2 else x-r
  tt=np.linspace(0,t,24);hh=np.array([height(j,0 if f<2 else 1) for j in tt]);arc=np.sum(np.hypot(np.diff(tt)*run,np.diff(hh)))
  return [s*((r+(x-r)*t) if f<2 else y*t)/REPEAT[mat],-arc/REPEAT[mat]]
 fs=range(2 if gable else 4);T=np.linspace(0,1,13)
 for f in fs:
  # fixed tessellation, with roof roll relief represented by shallow corrugation across u
  span=w if f<2 else d;count=max(12,round(span/.36));S=np.linspace(-1,1,count*2+1)
  def rib(s,t):
   q=pt(f,s,t)
   if mat==2:q[2]+=.068*(.5+.5*math.cos((s+1)*math.pi*count))*(1-t*.08)*min(1,(1-abs(s))*18)*min(1,t*20)
   return q
  for i in range(len(S)-1):
   s,ss=S[i:i+2]
   for t,tt in zip(T[:-1],T[1:]):
    coords=[(s,t),(ss,t),(ss,tt),(s,tt)];m.face([rib(k,l) for k,l in coords],mat,[0,0,1],[uv(f,k,l) for k,l in coords])
  for s,ss in zip(S[:-1],S[1:]):
   q1,q2=pt(f,s,1),pt(f,ss,1);v1=q1-[0,0,.16];v2=q2-[0,0,.16];m.face([q1,q2,v2,v1],mat);m.face([v1,v2,tr([0,0,z-.16])],1,[0,0,-1])
  if gable:
   for s in (-1,1):
    for t,tt in zip(T[:-1],T[1:]):
     q1,q2=pt(f,s,t),pt(f,s,tt);v1=q1.copy();v2=q2.copy();v1[2]=v2[2]=z-.12;m.face([q1,q2,v2,v1],0,tr([s,0,0])-tr([0,0,0]))
 # Real rafter tails beneath eaves and broad overlapping thatch lips.
 for f in fs:
  if mat==2:
   for s in np.linspace(-.93,.93,max(5,round((w if f<2 else d)/.56))):
    p0=pt(f,s,.90)-[0,0,.24];p1=pt(f,s,.998)-[0,0,.21];beam(m,p0,p1,.15,.16,1)
  else:
   for t in (.48,.74,.96):
    for s,ss in zip(np.linspace(-1,1,21)[:-1],np.linspace(-1,1,21)[1:]):
     a,b=pt(f,s,t),pt(f,ss,t);c,d0=pt(f,ss,min(1,t+.035)),pt(f,s,min(1,t+.035));m.face([a+[0,0,.06],b+[0,0,.06],c+[0,0,.022],d0+[0,0,.022]],3,[0,0,1])
 # Ridge caps are independent geometry, and later use a separate ridge material.
 def tube(points,radius,mi):
  for u,v in zip(points[:-1],points[1:]):
   u,v=np.array(u),np.array(v);axis=v-u;ll=np.linalg.norm(axis)
   if ll<1e-7:continue
   axis/=ll;n=np.cross(axis,[0,0,1]);n/=max(np.linalg.norm(n),1e-8);b=np.cross(axis,n);rings=[]
   for q in (u,v):rings.append([q+radius*(n*math.cos(j*math.pi/3)+b*math.sin(j*math.pi/3)) for j in range(6)])
   for j in range(6):
    k=(j+1)%6;radial=rings[0][j]+rings[0][k]-2*u;m.face([rings[0][j],rings[0][k],rings[1][k],rings[1][j]],mi,radial)
 ridge=[tr([s*r,0,z+rise+.10+lift*.32*abs(s)**8]) for s in np.linspace(-1,1,17)];tube(ridge,.15 if mat==2 else .12,9 if mat==2 else 3)
 if not gable:
  for f in (0,1):
   for s in (-1,1):tube([pt(f,s,t)+[0,0,.055] for t in T],.095 if mat==2 else .06,9 if mat==2 else 3)
# Read only the geometry prefix of trusted local archived sources; no original render or VTK required.
def source(key,name):
 d=next(a.work.glob('TW3K_Han_'+key+'*'))/'source'
 if (d/name).exists():return (d/name).read_text()
 with zipfile.ZipFile(next(d.glob('*.zip'))) as z:return z.read(name).decode()
def body_from(key,name,stop):
 s=source(key,name).split(stop,1)[0];s='\n'.join(l for l in s.splitlines() if not (l.startswith('import vtk') or l.startswith('from vtk') or l.startswith('from build_refs')))
 ns={'Mesh':Mesh,'__file__':name,'shade':shade};exec(compile(s,name,'exec'),ns);return ns['m']
def model(key):
 m=Mesh()
 if key=='home_a':
  m=body_from(key,'redesign_home_A.py','# True four-sided');roof(m,0,0,10.1,7.24,3.28,2.38,hip=.38)
 elif key=='home_b':
  m=body_from(key,'redesign_home_B.py','# Grid strips');roof(m,-.35,1.4,10,6.06,3.20,1.96,gable=True);roof(m,3,-3,4.7,3.18,2.57,.91,hip=.62,angle=90)
 elif key=='thatch_a':
  m.box(0,0,0,9.35,6.35,.3,4);m.body(0,0,.3,9,6,2.25,4,door=True,window=False);roof(m,0,0,10,7,2.55,2.50,3,.34,lift=.05);m.box(0,-3.2,0,1.65,.5,.22,5)
 elif key=='thatch_b':
  m.box(-.5,.4,0,7.75,6.15,.24,4);m.body(-.5,.4,.24,7.4,5.8,2.3,0,window=False);roof(m,-.5,.4,8.32,6.62,2.54,2.16,3,gable=True,lift=.05)
  m.box(4.6,-.875,0,2.8,3.15,1.72,4);m.box(4.6,-2.49,.24,.9,.12,1.15,7)
  for yy in (-2.45,.7):m.face([(3.2,yy,1.72),(6,yy,1.72),(3.2,yy,2.24)],4)
  m.face([(3.18,-2.77,2.28),(6.35,-2.77,1.70),(6.35,1.02,1.70),(3.18,1.02,2.28)],3,[0,0,1]);m.face([(6.35,-2.77,1.70),(6.35,1.02,1.70),(6.35,1.02,1.55),(6.35,-2.77,1.55)],3)
 elif key=='granary':
  m=body_from(key,'render_granary_grid.py','# Grid strips');roof(m,0,0,10.8,6.7,4.40,1.62,hip=.324)
 elif key=='market':
  # capture body up to the tent grid, replace its technical colored tent faces.
  m=body_from(key,'render_market_grid.py','# two lightweight');roof(m,0,.95,13.76,6.34,3.15,1.60,hip=.324)
  for x,y,w in [(-4.12,-3.22,3.75),(4.08,-3.62,3.8)]:
   for xx in (x-w/2+.12,x+w/2-.12):
    for yy in (y-.82,y+.82):m.box(xx,yy,0,.15,.15,2.04 if yy<y else 2.54,1)
   m.box(x,y,0,w-.45,1.15,.85,8);m.box(x,y,.85,w-.25,1.27,.13,1)
   for dx in (-.85,.05,.82):m.box(x+dx,y,.98,.48,.45,.32,8)
   def tent(u,v):return (x+u*w/2,y+v*1.02,2.13+(v+1)*.24-.1*(1-u*u)*(1-v*v))
   for u,uu in zip(np.linspace(-1,1,13)[:-1],np.linspace(-1,1,13)[1:]):
    for v,vv in zip(np.linspace(-1,1,5)[:-1],np.linspace(-1,1,5)[1:]):m.face([tent(u,v),tent(uu,v),tent(uu,vv),tent(u,vv)],6,[0,0,1])
   q1,q2=np.array(tent(-1,-1)),np.array(tent(1,-1));m.face([q1,q2,q2-[0,0,.26],q1-[0,0,.26]],6)
 elif key=='workshop':
  m=body_from(key,'render_workshop_grid.py','# Front roof plane');
  for x0,x1,y0,y1,z0,z1 in [(-5.65,5.65,-1.02,.94,3.20,4.42),(-5.65,5.65,.97,3.68,3.62,2.95),(-5.58,5.58,.76,1.32,4.46,4.28),(-5.70,1.72,-3.55,-.84,2.26,3.06)]:
   def pt(u,v):return [x0+(x1-x0)*u,y0+(y1-y0)*v,z0+(z1-z0)*v-.08*math.sin(math.pi*v)+.045*math.cos(u*math.pi*2*round((x1-x0)/.36))]
   us=np.linspace(0,1,max(20,round((x1-x0)/.18))+1);vs=np.linspace(0,1,9)
   for u,uu in zip(us[:-1],us[1:]):
    for v,vv in zip(vs[:-1],vs[1:]):m.face([pt(u,v),pt(uu,v),pt(uu,vv),pt(u,vv)],2,[0,0,1],[[u*(x1-x0)/2,v*math.hypot(y1-y0,z1-z0)/2],[uu*(x1-x0)/2,v*math.hypot(y1-y0,z1-z0)/2],[uu*(x1-x0)/2,vv*math.hypot(y1-y0,z1-z0)/2],[u*(x1-x0)/2,vv*math.hypot(y1-y0,z1-z0)/2]])
   for v in (0,1):q1,q2=np.array(pt(0,v)),np.array(pt(1,v));m.face([q1,q2,q2-[0,0,.14],q1-[0,0,.14]],9)
 elif key=='admin':
  m=body_from('landmarks','render_admin_grid.py','# Broad hipped');roof(m,0,0,15.8,9.7,4.30,2.92,hip=.354,lift=.36)
  # two small ridge finials; official hall has no golden palace roof.
  for x in (-5.1,5.1):m.box(x,0,7.22,.27,.30,.28,9);m.box(x,0,7.47,.20,.23,.19,9)
 else:
  # Additional city tiers and defense roofs; same material library.
  def hall(w,d,z,h,cols,red=False):
   mi=10 if red else 1;m.box(0,.35,z,w-.7,d-1.45,h,0)
   for x in np.linspace(-w/2+.45,w/2-.45,cols):
    for y in (-d/2+.32,d/2-.32):m.box(x,y,z,.34,.34,h,mi);m.box(x,y,z,.55,.55,.16,5);m.box(x,y,z+h-.22,.65,.55,.22,mi)
   for y in (-d/2+.32,d/2-.32):m.box(0,y,z+h-.21,w,.31,.24,mi)
   yy=-(d-1.45)/2+.35-.09;m.box(0,yy,z,w*.19,.15,h*.82,7)
   for x in (-w*.30,w*.30):
    m.box(x,yy,z+h*.4,w*.16,.11,h*.32,7)
    for dx in np.linspace(-w*.07,w*.07,5):m.box(x+dx,yy-.09,z+h*.4,.08,.09,h*.32,mi)
  def steps(w,y,d,h):
   for i in range(5):m.box(0,y-d/2+d*(i+.5)/5,0,w,d/5+.025,h*(i+1)/5,5)
  if key=='barracks':m.box(0,0,0,17.6,9,.35,5);hall(16.3,7.7,.35,2.75,7,True);roof(m,0,.2,18,8.9,3.15,2.15,hip=.08,gable=True);steps(3.1,-4.6,1.2,.35)
  elif key=='ritual':m.box(0,0,0,12.6,12,.46,5);m.box(0,.5,.46,10.9,10.1,.44,5);hall(9.5,8.6,.9,3.85,4,True);roof(m,0,.5,11.6,10.6,4.78,3,hip=.78,lift=.37);roof(m,0,-4.75,6.3,3.4,3.12,1.15,hip=.27);steps(3.1,-6.1,1.3,.46)
  elif key=='palace':m.box(0,0,0,21,13.4,.48,5);m.box(0,.25,.48,19.5,11.9,.57,5);steps(5.4,-6.7,2,1.05);hall(17.6,10.4,1.05,3.65,8,True);roof(m,0,.3,20,12.4,4.75,.95,hip=.3,lift=.24);hall(12.7,6.6,5.85,1.7,7,True);roof(m,0,.3,15.5,8.6,7.6,2.5,hip=.32,lift=.43)
  elif key=='gate_house':m.box(0,0,0,9.8,5.2,.24,5);hall(8.8,4.3,.24,2.1,5,True);roof(m,0,0,10,5.5,2.38,1.96,hip=.35,lift=.24)
  elif key=='tower_house':m.box(0,0,0,7.2,7.2,.23,5);hall(5.8,5.8,.23,2.5,4,True);roof(m,0,0,7.3,7.3,2.76,2.25,hip=.67,lift=.25)
  else:raise ValueError(key)
 return m
# Continuous walls and gates: geometry shares mitered wall endpoints.
def walls(mf,library):
 m=Mesh();core=np.array([b['center'] for b in mf['placements'] if b['id'].startswith('tower_')]);n=len(core);ds=np.roll(core,-1,axis=0)-core;length=np.linalg.norm(ds,axis=1);ds/=length[:,None];ns=np.stack([ds[:,1],-ds[:,0]],1);mit=np.array([(ns[i-1]+ns[i])/(1+ns[i-1]@ns[i]) for i in range(n)])
 def pt(i,t,d,z):
  q=core[i]+ds[i]*t+(mit[i] if abs(t)<1e-7 else mit[(i+1)%n] if abs(t-length[i])<1e-7 else ns[i])*d;return [*q,z]
 def strip(i,a,b,d0,d1,z0,z1,mat,normal):
  q=[pt(i,a,d0,z0),pt(i,b,d0,z0),pt(i,b,d1,z1),pt(i,a,d1,z1)];v=math.hypot(d1-d0,z1-z0);r=REPEAT[mat];m.face(q,mat,normal,[[a/r,0],[b/r,0],[b/r,v/r],[a/r,v/r]])
 def span(i,a,b,low=0,teeth=True):
  if b-a<.01:return
  for s in (-1,1):
   if low==0:
    strip(i,a,b,s*2.4,s*2.4,0,.48,5,[*(ns[i]*s),0]);strip(i,a,b,s*2.4,s*1.8,.48,4.65,4,[*(ns[i]*s),.14]);strip(i,a,b,s*2.39,s*2.39,.65,.82,5,[*(ns[i]*s),0]);strip(i,a,b,s*2.35,s*2.39,.82,.82,5,[0,0,1])
   else:strip(i,a,b,s*1.8,s*1.8,low,4.65,4,[*(ns[i]*s),0])
   strip(i,a,b,s*1.8,s*1.96,4.65,4.86,5,[*(ns[i]*s),0]);strip(i,a,b,s*1.96,s*1.35,4.86,4.86,5,[0,0,1])
   if teeth:
    strip(i,a,b,s*1.92,s*1.92,4.86,5.15,5,[*(ns[i]*s),0]);strip(i,a,b,s*1.45,s*1.45,4.86,5.15,5,[*(-ns[i]*s),0]);strip(i,a,b,s*1.45,s*1.92,5.15,5.15,5,[0,0,1])
    for k in np.arange(a+.45,b-.4,2.1):
     e=min(k+1.08,b);strip(i,k,e,s*1.45,s*1.92,5.86,5.86,5,[0,0,1])
     for d,sg in [(s*1.45,-1),(s*1.92,1)]:strip(i,k,e,d,d,5.15,5.86,5,[*(ns[i]*s*sg),0])
     for t,sg in [(k,-1),(e,1)]:m.face([pt(i,t,s*1.45,5.15),pt(i,t,s*1.92,5.15),pt(i,t,s*1.92,5.86),pt(i,t,s*1.45,5.86)],5,[*(ds[i]*sg),0])
  strip(i,a,b,-1.8,1.8,4.86,4.86,5,[0,0,1])
  if low:strip(i,a,b,-1.8,1.8,low,low,4,[0,0,-1])
 for i in range(n):
  start=0
  for port in sorted([q for q in mf['gate_ports'] if q['edge']==i],key=lambda q:q['station']):
   v=port['station'];h=port['passage_width']/2;span(i,start,v-h);span(i,v-h,v+h,3.65,False);start=v+h
   for t,sg in ((v-h,1),(v+h,-1)):m.face([pt(i,t,-2.4,0),pt(i,t,2.4,0),pt(i,t,1.8,4.65),pt(i,t,-1.8,4.65)],4,[*(ds[i]*sg),0])
   m.append(library['gate_house'],(*port['center'],4.86),port['edge_angle'])
  span(i,start,length[i])
 for b in mf['placements']:
  if b['id'].startswith('tower_'):
   q=Mesh();q.box(0,0,0,8,8,.48,5);q.box(0,0,.48,7.7,7.7,4.17,4);q.box(0,0,.60,7.95,7.95,.20,5);q.box(0,0,4.38,7.92,7.92,.27,5);q.box(0,0,4.65,8,8,.24,5);q.append(library['tower_house'],(0,0,4.89));m.append(q,(*b['center'],0))
 return m
keys=['thatch_a','thatch_b','home_a','home_b','granary','market','workshop','admin','barracks','ritual','palace','gate_house','tower_house'];library={}
for key in keys:
 m=enhance(model(key),key);v=np.asarray(m.tri);lo=v.min((0,1));hi=v.max((0,1));offset=np.r_[(lo[:2]+hi[:2])/2,lo[2]];m.tri=list(v-offset);library[key]=m;print(key,len(m.tri),np.round(hi-lo,2),flush=True)
for m in library.values():
 v,t,n,k=m.arrays();v[:,:,1]*=-1;n[:,1]*=-1;m.tri=list(v[:,[0,2,1]]);m.uv=list(t[:,[0,2,1]]);m.norm=list(n)
manifest=json.loads((a.compact/'render_manifest.json').read_text());scene=Mesh();fit=[]
from shapely.geometry import MultiPoint
for b in manifest['placements']:
 if not b['id'].startswith('building'):continue
 q=library[b['asset']];v=np.asarray(q.tri);size=np.ptp(v,axis=(0,1));slot=b['slot'];theta=math.radians(b['angle']-slot['angle']);w=abs(math.cos(theta))*size[0]+abs(math.sin(theta))*size[1];h=abs(math.sin(theta))*size[0]+abs(math.cos(theta))*size[1];scale=min(slot['w']/w,slot['h']/h)*.97
 scene.append(q,(*b['center'],0),b['angle'],scale);r=scene.tri[-len(q.tri):];hull=MultiPoint(np.array(r).reshape(-1,3)[:,:2]).convex_hull;fit.append(hull)
 assert all(hull.distance(other)>0 for other in fit[:-1]),b['id']
defenses=walls(manifest,library);scene.append(defenses)
if a.mesh_only:
 V,UV,N,M=scene.arrays();np.savez_compressed(out/'scene_mesh.npz',triangles=V,uv=UV,normals=N,material=M,albedo=PAL[M]);print('scene',len(V),flush=True);raise SystemExit(0)
models=out/'models';models.mkdir(exist_ok=True);mtl=''
for i,k in enumerate(MAT):
 c=PAL[i]/255;mtl+=f'newmtl {k}\nKa 0.2 0.2 0.2\nKd {c[0]:.4f} {c[1]:.4f} {c[2]:.4f}\nKs 0.02 0.02 0.02\nNs 10\nillum 2\n\n'
if a.textures:
 import shutil
 (models/'textures').mkdir(exist_ok=True)
 for k in MAT:
  f=a.textures/(k+'.png')
  if f.exists():
   shutil.copyfile(f,models/'textures'/f.name)
   mtl=re.sub(r'(newmtl '+k+r'\nKa [^\n]+\n)Kd [^\n]+',r'\g<1>Kd 1 1 1\nmap_Kd textures/'+f.name,mtl)
(models/'materials.mtl').write_text(mtl)
def export_obj(mesh,name):
 V,UV,N,M=mesh.arrays();assert np.isfinite(V).all() and np.isfinite(UV).all();assert (np.linalg.norm(np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]),axis=1)>1e-9).all()
 with (models/(name+'.obj')).open('w') as f:
  f.write('mtllib materials.mtl\n');f.write('o '+name+'\n');np.savetxt(f,V.reshape(-1,3),fmt='v %.5f %.5f %.5f');np.savetxt(f,UV.reshape(-1,2),fmt='vt %.5f %.5f');np.savetxt(f,N,fmt='vn %.5f %.5f %.5f')
  for i,k in enumerate(MAT):
   f.write('usemtl '+k+'\n')
   for j in np.where(M==i)[0]:f.write('f '+' '.join(f'{3*j+t+1}/{3*j+t+1}/{j+1}' for t in range(3))+'\n')
 return len(V)
for k,q in library.items():export_obj(q,k)
# Standalone defense assets, with a 4.8-unit base and 4.86-unit walk height.
def wall_module(length,gate=False):
 q=Mesh();half=length/2;opening=3.05
 for x0,x1 in ([(-half,-opening),(opening,half)] if gate else [(-half,half)]):
  q.box((x0+x1)/2,0,0,x1-x0,4.8,.48,5)
  for s in (-1,1):
   q.face([(x0,s*2.4,.48),(x1,s*2.4,.48),(x1,s*1.8,4.65),(x0,s*1.8,4.65)],4,[0,s,0]);q.box((x0+x1)/2,s*2.30,.65,x1-x0,.18,.17,5)
  for x,sg in ((x0,-1),(x1,1)):q.face([(x,-2.4,.48),(x,2.4,.48),(x,1.8,4.65),(x,-1.8,4.65)],4,[sg,0,0])
  q.box((x0+x1)/2,0,4.65,x1-x0,3.92,.21,5)
  if not gate:
   for s in (-1,1):
    q.box((x0+x1)/2,s*1.685,4.86,x1-x0,.47,.29,5)
    for x in np.arange(x0+.7,x1-.45,2.1):q.box(x,s*1.685,5.15,1.08,.47,.71,5)
 if gate:q.box(0,0,3.65,2*opening,3.6,1.21,4);q.append(library['gate_house'],(0,0,4.86))
 return q
q=wall_module(15);export_obj(q,'wall_straight_15');q=wall_module(11.8,True);export_obj(q,'gate_complete');q=Mesh();q.box(0,0,0,8,8,.48,5);q.box(0,0,.48,7.7,7.7,4.17,4);q.box(0,0,.60,7.95,7.95,.20,5);q.box(0,0,4.38,7.92,7.92,.27,5);q.box(0,0,4.65,8,8,.24,5);q.append(library['tower_house'],(0,0,4.89));export_obj(q,'tower_complete')
export_obj(defenses,'lv4_defenses');V,UV,N,M=scene.arrays();np.savez_compressed(out/'scene_mesh.npz',triangles=V,uv=UV,normals=N,material=M,albedo=PAL[M]);print('scene',len(V),flush=True)
@njit(cache=True)
def raster(pts,z,ix,bar):
 H,W=z.shape
 for i in range(len(pts)):
  a,b,c=pts[i];x0=max(0,int(np.floor(min(a[0],b[0],c[0]))));x1=min(W-1,int(np.ceil(max(a[0],b[0],c[0]))));y0=max(0,int(np.floor(min(a[1],b[1],c[1]))));y1=min(H-1,int(np.ceil(max(a[1],b[1],c[1]))));den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
  if abs(den)<1e-9:continue
  for y in range(y0,y1+1):
   for x in range(x0,x1+1):
    u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den;v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;t=1-u-v
    if min(u,v,t)<-1e-5:continue
    d=u*a[2]+v*b[2]+t*c[2]
    if d>z[y,x]:z[y,x]=d;ix[y,x]=i;bar[y,x,0]=u;bar[y,x,1]=v
az,el=np.radians([10,60]);E=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.array([np.cos(az),-np.sin(az),0]);U=np.array([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=np.array([-48.,30,58]);L/=np.linalg.norm(L);LR=np.cross([0,0,1],L);LR/=np.linalg.norm(LR);LU=np.cross(L,LR)
textures={}
if a.textures:
 for i,k in enumerate(MAT):
  f=a.textures/(k+'.png')
  if f.exists():textures[i]=np.asarray(Image.open(f).convert('RGB'),np.float32)
def render(mesh,w,h,k,o,shadow_size=1800,shadow_scale=12):
 V,UV,N,M=mesh.arrays()
 def buf(r,u,e,k,w,h,o):
  q=np.stack([V@r*k+o[0],-V@u*k+o[1],V@e],-1).astype(np.float32);z=np.full((h,w),-1e8,np.float32);ix=np.full((h,w),-1,np.int32);b=np.zeros((h,w,2),np.float32);raster(q,z,ix,b);return z,ix,b
 S=shadow_scale;SW=shadow_size;SO=np.array([SW/2,SW/2]);sz,_,_=buf(LR,LU,L,S,SW,SW,SO);z,ix,b=buf(R,U,E,k,w,h,o);mask=ix>=0;ids=ix[mask];weights=np.column_stack([b[mask],1-b[mask].sum(1)]);world=(V[ids]*weights[:,:,None]).sum(1);tex=(UV[ids]*weights[:,:,None]).sum(1);yy,xx=np.indices((h,w),dtype=np.float32);q=((xx+.5-o[0])/k)[:,:,None]*R-((yy+.5-o[1])/k)[:,:,None]*U;q+=(-q[:,:,2]/E[2])[:,:,None]*E;q[mask]=world
 sx=q@LR*S+SO[0];sy=-q@LU*S+SO[1];dep=q@L;vis=np.zeros((h,w),np.float32)
 for dy in (-2,0,2):
  for dx in (-2,0,2):
   X=np.clip(np.rint(sx+dx-.5).astype(int),0,SW-1);Y=np.clip(np.rint(sy+dy-.5).astype(int),0,SW-1);vis+=(dep+.12>=sz[Y,X])
 vis/=9;del q,sx,sy,dep,X,Y
 D=np.maximum(0,N[ids]@L);mat=M[ids];base=PAL[mat].copy()
 # Screen-space UV derivatives select trilinear mip levels, avoiding nearest-neighbor aliasing.
 screen=np.stack([V@R*k,-V@U*k],-1);e1=screen[:,1]-screen[:,0];e2=screen[:,2]-screen[:,0];t1=UV[:,1]-UV[:,0];t2=UV[:,2]-UV[:,0];det=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];safe=np.where(abs(det)>1e-8,det,1e-8);dx=(t1*e2[:,1,None]-t2*e1[:,1,None])/safe[:,None];dy=(t2*e1[:,0,None]-t1*e2[:,0,None])/safe[:,None]
 def sample(tx,uv,level):
  h,w=tx.shape[:2];x=np.mod(uv[:,0],1)*w-.5;y=np.mod(1-uv[:,1],1)*h-.5;xx=np.floor(x).astype(int);yy=np.floor(y).astype(int);fx=(x-xx)[:,None];fy=(y-yy)[:,None];return (tx[yy%h,xx%w]*(1-fx)+tx[yy%h,(xx+1)%w]*fx)*(1-fy)+(tx[(yy+1)%h,xx%w]*(1-fx)+tx[(yy+1)%h,(xx+1)%w]*fx)*fy
 for i,tx in textures.items():
  f=mat==i;fid=ids[f];uv=tex[f];mips=[tx];size=tx.shape[:2]
  while min(mips[-1].shape[:2])>1:
   h0,w0=mips[-1].shape[:2];mips.append(cv2.resize(mips[-1],(max(1,w0//2),max(1,h0//2)),interpolation=cv2.INTER_AREA))
  rho=np.maximum(np.linalg.norm(dx[fid]*[size[1],size[0]],axis=1),np.linalg.norm(dy[fid]*[size[1],size[0]],axis=1));lod=np.clip(np.log2(np.maximum(rho,1)),0,len(mips)-1);lo=np.floor(lod).astype(int);mix=lod-lo;res=np.zeros((len(uv),3),np.float32)
  for level,mt in enumerate(mips):
   a0=lo==level;a1=(lo+1==level)&(mix>0)
   if a0.any():res[a0]+=sample(mt,uv[a0],level)*(1-mix[a0,None])
   if a1.any():res[a1]+=sample(mt,uv[a1],level)*mix[a1,None]
  base[f]=res
 rgb=np.clip(base*(.40+.79*D*vis[mask])[:,None]**.78,0,255);ar=np.zeros((h,w,4),np.uint8);ar[mask,:3]=rgb;ar[mask,3]=255;ao=np.exp(-distance_transform_edt(~mask)/(k*.38))*.09;ao[mask]=0;alpha=np.clip((1-vis)*.51*.56+ao,0,.55);alpha[mask]=0;sh=Image.new('RGBA',(w,h),(40,39,27,0));sh.putalpha(Image.fromarray(np.uint8(alpha*255)));return Image.fromarray(ar),sh
W,H=Image.open(a.compact/'ground.png').size;O=np.array([W/2,H/2+30]);arch,sh=render(scene,W,H,8,O,2700,12);ground=Image.open(a.compact/'ground.png').convert('RGBA');dec=Image.alpha_composite(Image.alpha_composite(ground,sh),arch);dec.save(out/'lv4_decal.png');grass=np.asarray(Image.open(next(a.work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'));yy,xx=np.indices((H,W),dtype=np.float32);inv=np.linalg.inv(np.array([R[:2],-U[:2]])*8);wx=(xx-O[0])*inv[0,0]+(yy-O[1])*inv[0,1];wy=(xx-O[0])*inv[1,0]+(yy-O[1])*inv[1,1];bg=Image.fromarray(cv2.remap(grass,(wx*3+grass.shape[1]/2).astype(np.float32),(wy*3+grass.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)).convert('RGBA');bg.alpha_composite(dec);bbox=arch.getbbox();detail=bg.crop((bbox[0]-70,bbox[1]-70,bbox[2]+70,bbox[3]+70));detail.thumbnail((1450,1250));detail.convert('RGB').save(out/'lv4_detail.jpg',quality=95)
shot=Image.open(next(a.work.glob('TW3K_Han_Integration*/reference/Screenshot*'))).convert('RGBA');pp=1.9;small=dec.resize((round(W*pp/8),round(H*pp/8)),Image.Resampling.LANCZOS);shot.alpha_composite(small,(round(350-O[0]*pp/8),round(1365-O[1]*pp/8)));shot.save(out/'lv4_on_screen.png')
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22);font2=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17)
labels=['Thatched house A','Thatched house B','Residence A','Residence B','Raised granary','Open market','Workshop','Administrative hall','Barracks','Ritual hall','Palace','Gatehouse upper','Watchtower upper']
sheet=Image.new('RGB',(1500,4*340),(192,190,181));draw=ImageDraw.Draw(sheet)
for i,(key,label) in enumerate(zip(keys,labels)):
 x=i%4*375;y=i//4*340;q=library[key];ar,sh=render(q,375,285,14,np.array([187.5,190]),700,20);tile=Image.new('RGBA',ar.size,(205,202,192,255));tile.alpha_composite(sh);tile.alpha_composite(ar);sheet.paste(tile.convert('RGB'),(x,y+34));draw.text((x+12,y+5),label,font=font,fill=(43,42,36));draw.text((x+12,y+322),key,font=font2,fill=(68,66,60));print('preview',key,flush=True)
sheet.save(out/'model_atlas.jpg',quality=95)
board=Image.new('RGB',(1024,768),(224,221,211));dr=ImageDraw.Draw(board)
for i,key in enumerate(MAT):
 x=i%4*256;y=i//4*256;dr.rectangle((x+2,y+2,x+253,y+253),fill=tuple(PAL[i].astype(int)));dr.rectangle((x+2,y+208,x+253,y+253),fill=(42,41,36));dr.text((x+9,y+215),f'{i+1:02d} {key}',font=font2,fill=(246,242,230));dr.text((x+9,y+234),f'{REPEAT[i]:g} model units / repeat',font=font2,fill=(246,242,230))
board.save(out/'texture_layout.png')
(out/'materials.json').write_text(json.dumps({'color_space':'sRGB albedo only','uv':'repeat; local model coordinates; roof u across tile rows, v decreases from ridge to eave (image y increases)','texture_size':next(iter(textures.values())).shape[0] if textures else 512,'materials':[{'index':i,'name':k,'file':k+'.png','repeat_model_units':float(REPEAT[i]),'rgb':PAL[i].astype(int).tolist(),'atlas_cell':[i//4,i%4]} for i,k in enumerate(MAT)]},indent=2));(out/'manifest.json').write_text(json.dumps({'buildings':37,'gates':4,'towers':6,'triangles':len(V),'models':{k:len(q.tri) for k,q in library.items()},'camera':[60,10,0],'world_light':[-48,-30,58],'textures_loaded':[MAT[i] for i in textures],'limitations':['offline decal; no live game test','mesh component overlaps allowed; not watertight printable solid','supplied albedo atlas, contrast reduced; mip-filtered sampling; baked lighting cannot be fully removed','building footprint fit recalculated uniformly; no plan relocation','upper gate and tower models separate from continuous defense base']},indent=2));print('DONE',flush=True)
