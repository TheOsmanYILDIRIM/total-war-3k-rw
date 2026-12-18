"""V3 local-space detail geometry. No bitmap changes."""
import numpy as np, math

def beam(m,p,q,w,d,mat):
 p,q=np.array(p,float),np.array(q,float);a=q-p;ln=np.linalg.norm(a)
 if ln<1e-7:return
 a/=ln;b=np.cross(a,[0,0,1] if abs(a[2])<.95 else [0,1,0]);b/=np.linalg.norm(b);c=np.cross(a,b);u=b*w/2;v=c*d/2;ring=np.array([-u-v,u-v,u+v,-u+v]);lo=p+ring;hi=q+ring
 m.face(lo[::-1],mat,-a);m.face(hi,mat,a)
 for i in range(4):
  j=(i+1)%4;m.face([lo[i],lo[j],hi[j],hi[i]],mat,(ring[i]+ring[j])*.5,[[0,0],[np.linalg.norm(ring[j]-ring[i])/2,0],[np.linalg.norm(ring[j]-ring[i])/2,ln/2],[0,ln/2]])

def vessel(m,x,y,z,r,h,mat=11,basket=False):
 profile=[(.68,0),(.95,.14),(1,.47),(.86,.78),(.56,.91),(.64,1),(.46,1),(.46,.85),(.28,.68)] if not basket else [(.82,0),(1,.15),(1,.93),(1.04,1),(.85,1),(.82,.82)]
 n=12;rs=[np.array([[x+r*rr*math.cos(i*2*math.pi/n),y+r*rr*math.sin(i*2*math.pi/n),z+hh*h] for i in range(n)]) for rr,hh in profile]
 for a,b in zip(rs[:-1],rs[1:]):
  for i in range(n):
   j=(i+1)%n;m.face([a[i],a[j],b[j],b[i]],mat)
 m.face(rs[-1][::-1],7,[0,0,1])

def door(m,x,y,z,w,h,mat=8,side=-1):
 m.box(x,y,z,w,.13,h,mat)
 for u in (-.5,0,.5):m.box(x+w*u,y+side*.085,z,.105,.10,h,1)
 for t in (.16,.76):m.box(x,y+side*.095,z+h*t,w,.11,.12,1)
 for u in (-.12,.12):m.box(x+w*u,y+side*.16,z+h*.45,.09,.09,.14,7)

def window(m,x,y,z,w,h,side=-1,mat=1):
 m.box(x,y,z,w,.10,h,7)
 for u in np.linspace(-.5,.5,5):m.box(x+u*w,y+side*.08,z,.085,.09,h,mat)
 for v in (0,.5,1):m.box(x,y+side*.085,z+h*v,w,.10,.095,mat)
 m.box(x,y+side*.07,z-.10,w+.20,.24,.11,mat)

def rail(m,x0,x1,y,z,h,mat=1):
 if x1-x0<.5:return
 for x in np.linspace(x0,x1,max(2,round((x1-x0)/1.15)+1)):
  m.box(x,y,z,.15,.15,h,mat);m.box(x,y,z+h,.21,.21,.12,mat)
 for t in (.34,.82):m.box((x0+x1)/2,y,z+h*t,x1-x0,.12,.13,mat)

def bracket(m,x,y,z,mat=1):
 for dz,w,d in [(0,.48,.38),(.13,.75,.32),(.26,.37,.76)]:m.box(x,y,z+dz,w,d,.13,mat)

def enhance(m,key):
 if key=='thatch_a':
  door(m,0,-3.10,.30,1.23,1.68);window(m,-2.35,-3.10,1.10,.92,.56);window(m,2.4,3.10,1.15,.88,.55,1);m.box(0,3.08,.41,8.8,.18,.18,1);vessel(m,3.65,-3.05,.30,.36,.66);vessel(m,2.95,-3.08,.30,.26,.45)
 elif key=='thatch_b':
  door(m,-.5,-2.64,.24,1.25,1.72);window(m,-2.75,-2.65,1.15,.90,.56);door(m,4.6,-2.58,.24,.9,1.15);vessel(m,3.67,-2.42,.24,.26,.56);m.box(4.6,-2.55,1.47,2.60,.18,.17,1)
  for x in (3.45,5.76):m.box(x,-2.56,.24,.17,.17,1.36,1)
 elif key=='home_a':
  door(m,0,-2.73,.39,1.30,2.22);rail(m,-4.23,-1.18,-3.14,.28,.62);rail(m,1.18,4.23,-3.14,.28,.62)
  for x in (-4.15,-1.38,1.38,4.15):bracket(m,x,-3.01,2.82)
  vessel(m,3.75,-2.93,.27,.27,.59);window(m,0,3.04,1.40,1.15,.68,1)
 elif key=='home_b':
  door(m,-.95,-1.17,.28,1.24,2.0);rail(m,-4.48,-1.95,-1.64,.28,.58);rail(m,-.10,.51,-1.64,.28,.58)
  for x in (-4.64,-2.06,.55):bracket(m,x,-1.53,2.75)
  vessel(m,.97,-2.4,0,.31,.63);vessel(m,.98,-3.35,0,.32,.68);m.box(1.55,-2.65,2.12,.16,1.44,.19,1);m.box(3,-4.87,1.25,.95,.18,.14,1)
 elif key=='granary':
  for x in (-4.1,0,4.1):
   for y in (-2.35,2.35):
    m.box(x,y,1.33,.77,.77,.13,5);beam(m,(x,y,1.05),(x+(.62 if x<=0 else -.62),y,1.65),.17,.18,1)
  for x in (-1.03,1.03):beam(m,(x,-4.60,.54),(x,-3.0,2.45),.13,.13,1)
  for y,z in [(-4.48,.31),(-4.04,.76),(-3.60,1.20),(-3.15,1.70)]:
   for x in (-1.03,1.03):m.box(x,y,z,.13,.13,.74,1)
  door(m,0,-3.24,2.02,1.94,1.90)
 elif key=='market':
  for x in (-4.12,4.08):
   y=-3.22 if x<0 else -3.62
   for dx in (-1.0,.1,.94):vessel(m,x+dx,y-.25,1.00,.23,.36,11 if dx!=.1 else 8,dx==.1)
   for dx in (-1.63,1.63):beam(m,(x+dx,y-.81,1.6),(x+dx*.73,y-.81,2.09),.10,.10,1)
  for x in (-5.3,5.3):vessel(m,x,1.2,1.32,.33,.46,11)
  for x in (-6,-3,0,3,6):bracket(m,x,-1.65,2.63)
 elif key=='workshop':
  for x in (-4.9,-1.85,1.45):bracket(m,x,-3.10,1.74)
  for x in (-4.1,-3.1):vessel(m,x,-1.87,1.12,.23,.38,11)
  m.box(3.05,-1.35,2.46,.93,.82,.36,11);m.box(3.05,-1.35,2.82,1.15,1.02,.16,11)
  for x in (2.66,3.44):m.box(x,-1.35,2.98,.18,.78,.15,11)
  for y in (-1.65,-1.05):m.box(3.05,y,2.98,.61,.18,.15,11)
  for x in np.linspace(-4.7,4.7,8):m.box(x,.80,3.66,.44,.15,.14,7)
 elif key=='admin':
  for x in (-6.65,-4,-1.35,1.35,4,6.65):bracket(m,x,-4.12,3.63,10)
  rail(m,-7.25,-2.46,-4.54,.66,.78);rail(m,2.46,7.25,-4.54,.66,.78);door(m,0,-2.85,.75,2.02,2.87,10)
  for x in (-7.12,7.12):
   for y in (-3.8,-1.1,1.6,4.2):m.box(x,y,.66,.26,.26,.81,5)
 elif key=='barracks':
  for x in np.linspace(-7.70,7.70,7):bracket(m,x,-3.53,2.62,1)
  for x in (-5.4,-2.6,2.6,5.4):window(m,x,-3.02,1.17,1.35,.79,mat=1)
  for x in (-6.7,6.7):m.box(x,-3.98,.35,.95,.60,.55,8)
  door(m,0,-3.12,.35,2.70,2.18)
 elif key=='ritual':
  for x in (-3.85,3.85):vessel(m,x,-4.7,.90,.46,.83,11);bracket(m,x,-3.98,4.31,10)
  rail(m,-5.0,-2.0,-4.25,.9,.79,10);rail(m,2,5,-4.25,.9,.79,10);door(m,0,-3.42,.90,1.72,3.0,10)
 elif key=='palace':
  rail(m,-9.15,-2.85,-5.5,1.05,.92,10);rail(m,2.85,9.15,-5.5,1.05,.92,10)
  for x in np.linspace(-8.35,8.35,8):bracket(m,x,-4.88,4.29,10)
  for x in np.linspace(-5.9,5.9,7):bracket(m,x,-2.98,7.15,10)
  for x in (-4.2,-2.15,2.15,4.2):window(m,x,-2.30,6.17,1.42,.75,mat=10)
  door(m,0,-4.31,1.05,3.10,2.9,10)
 elif key in ('gate_house','tower_house'):
  w,d,h=(8.8,4.3,2.1) if key=='gate_house' else (5.8,5.8,2.5);z=.24 if key=='gate_house' else .23
  for x in np.linspace(-w/2+.45,w/2-.45,5 if key=='gate_house' else 4):
   for y in (-d/2+.32,d/2-.32):bracket(m,x,y,z+h-.48,10)
  for y,side in [(-(d-1.45)/2+.35-.18,-1),((d-1.45)/2+.35+.12,1)]:
   for x in (-w*.28,w*.28):window(m,x,y,z+.65,w*.18,.65,side,10)
  y=-d/2-.25;rail(m,-w/2+.18,-w*.22,y,z,.58,10);rail(m,w*.22,w/2-.18,y,z,.58,10)
 else:raise ValueError(key)
 return m
