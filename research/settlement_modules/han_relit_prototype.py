'''Common-light, true geometry prototype; no active asset changes.'''
import numpy as np, json, math, cv2, argparse
from pathlib import Path
from PIL import Image,ImageDraw
from numba import njit
from scipy.ndimage import distance_transform_edt
p=argparse.ArgumentParser();p.add_argument('--compact',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out;out.mkdir(exist_ok=True,parents=True)
m=json.loads((a.compact/'render_manifest.json').read_text());ground=Image.open(a.compact/'ground.png').convert('RGBA');W,H=ground.size;K=8;O=np.array([W/2,H/2+30]);az,el=np.radians([10,60]);E=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.array([np.cos(az),-np.sin(az),0]);U=np.array([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=np.array([-30.,-15,60]);L/=np.linalg.norm(L);LR=np.cross([0,0,1],L);LR/=np.linalg.norm(LR);LU=np.cross(L,LR)
V=[];UV=[];N=[];C=[];M=[];A=np.eye(3);T=np.zeros(3);rng=np.random.default_rng(301)
# neutral material RGB values, not baked shading
palette=[(166,142,105),(95,73,50),(100,103,99),(171,138,79),(143,115,79),(131,125,105),(83,104,117),(49,45,36)]
def face(q,mat,col=None,uv=None,normal=None):
 q=np.asarray(q,float);q=q@A.T+T;n=np.cross(q[1]-q[0],q[2]-q[0]) if normal is None else A@np.asarray(normal);ln=np.linalg.norm(n)
 if ln<1e-9:return
 n=n/ln
 if uv is None:
  e=q[1]-q[0];e/=max(np.linalg.norm(e),1e-8);uv=np.stack([q@e,q@np.cross(n,e)],1)
 uv=np.array(uv);c=np.array(palette[mat] if col is None else col)*rng.uniform(.97,1.03)
 for j in range(1,len(q)-1):V.append(q[[0,j,j+1]]);UV.append(uv[[0,j,j+1]]);N.append(n);C.append(c);M.append(mat)
def box(x,y,z,w,d,h,mat,col=None):
 if min(w,d,h)<=0:return
 v=np.array([[x-w/2,y-d/2,z],[x+w/2,y-d/2,z],[x+w/2,y+d/2,z],[x-w/2,y+d/2,z]]);q=v+[0,0,h];face(q,mat,col,normal=[0,0,1]);
 for i in range(4):
  j=(i+1)%4;t=v[j]-v[i];face([v[i],v[j],q[j],q[i]],mat,col,normal=[t[1],-t[0],0])
def roof(w,d,z,rise,mat,col,hip=.72):
 x=w/2;y=d/2;h=x*hip
 def ht(t,u):return z+rise*t**1.35+(.42 if mat==2 else .13)*abs(u)**6*(1-t)**2+(.16 if mat==2 else .06)*abs(u)**8*t
 ts=np.linspace(0,1,8);us=np.linspace(-1,1,13)
 for side in [-1,1]:
  for t0,t1 in zip(ts[:-1],ts[1:]):
   for u0,u1 in zip(us[:-1],us[1:]):
    def pt(t,u):return [(x*(1-t)+h*t)*u,side*y*(1-t),ht(t,u)]
    q=[pt(t0,u0),pt(t0,u1),pt(t1,u1),pt(t1,u0)];n=np.cross(np.subtract(q[1],q[0]),np.subtract(q[2],q[0]));n*=1 if n[2]>0 else -1;face(q,mat,col,[[x*u0,t0*y],[x*u1,t0*y],[x*u1,t1*y],[x*u0,t1*y]],n)
    def pt(t,u):return [side*(x*(1-t)+h*t),y*(1-t)*u,z+rise*t**1.35+(.42 if mat==2 else .13)*(1-t)**2*abs(u)**6+(.16 if mat==2 else .06)*t]
    q=[pt(t0,u0),pt(t0,u1),pt(t1,u1),pt(t1,u0)];n=np.cross(np.subtract(q[1],q[0]),np.subtract(q[2],q[0]));n*=1 if n[2]>0 else -1;face(q,mat,col,[[y*u0,t0*(x-h)],[y*u1,t0*(x-h)],[y*u1,t1*(x-h)],[y*u0,t1*(x-h)]],n)
 # Ridge follows a shallow sweep; segmented ridge tiles stay in material family.
 for t0,t1 in zip(us[:-1],us[1:]):
  hh=z+rise+(.24 if mat==2 else .09)*abs((t0+t1)/2)**8
  box(h*(t0+t1)/2,0,hh-.06,h*(t1-t0)+.02,.18,.20,mat,np.array(col)*.88)
 for side in [-1,1]:
  for t0,t1 in zip(us[:-1],us[1:]):
   hh=ht(0,(t0+t1)/2);box(x*(t0+t1)/2,side*(y-.05),hh-.12,x*(t1-t0)+.015,.13,.15,1)
def body(w,d,h,z,mat,col,hip=.72):
 box(0,0,z,w+.26,d+.26,.22,5);z+=.22;box(0,0,z,w,d,h,0)
 for y in [-d/2-.04,d/2+.04]:
  for x in np.linspace(-w*.46,w*.46,5):box(x,y,z,.16,.14,h,1)
  box(0,y,z+h-.24,w,.14,.22,1);box(0,y,z+.12,w,.13,.16,1);box(0,y,z,w*.16,.11,h*.72,7)
  for x in [-w*.27,w*.27]:box(x,y,z+h*.38,w*.14,.11,h*.29,7)
 for x in [-w/2-.04,w/2+.04]:
  for y in [-d*.44,0,d*.44]:box(x,y,z,.14,.15,h,1)
  box(x,0,z+h-.23,.14,d,.20,1)
 roof(w+.66,d+.66,z+h+.025,h*.72,mat,col,hip)
def transform(center,ang,scale=1):
 global A,T
 t=np.radians(ang);A=scale*np.array([[np.cos(t),-np.sin(t),0],[np.sin(t),np.cos(t),0],[0,0,1]]);T=np.array([*center,0.])
models={'thatch_a':(10,7,5.05),'thatch_b':(11.7,7.3,4.7),'home_a':(10.1,7.5,5.66),'home_b':(10.1,10.1,5.16),'granary':(10.8,9.4,6.02),'market':(13.76,8.6,4.65),'workshop':(11.3,7.4,4.42),'admin':(16,10,7.2)}
for b in m['placements']:
 if not b['id'].startswith('building'):continue
 key=b['asset'];w,d,z=models[key];transform(b['center'],b['angle'],b['uniform_scale']);mat=3 if key.startswith('thatch') else 2;col=palette[mat];h=z*.53
 if key=='admin':col=(153,125,65)
 if key=='granary':col=(80,81,74)
 if key=='workshop':col=(104,96,99)
 if key in ('home_b','thatch_b'):
  old=T.copy();T=old+A@np.array([-w*.12,0,0]);body(w*.70-.7,d*.92-.7,h,0,mat,col,.87 if mat==3 else .68);T=old+A@np.array([w*.35,-d*.15,0]);body(w*.26-.45,d*.48-.6,h*.56,0,mat,col,.85);T=old
 else:body(w-.8,d-.8,h,0,mat,col,.90 if mat==3 else .72)
 if key=='market':
  for x in [-w*.3,w*.3]:face([[x-1.2,d*.35,h*.8],[x+1.2,d*.35,h*.8],[x+1.2,d*.49,h*.55],[x-1.2,d*.49,h*.55]],6,normal=[0,0,1])
 if key=='workshop':box(w*.26,-d*.23,0,1.1,1.1,h+1.1,4,(143,96,65))
# Same gate openings and wall path, rebuilt as continuous mesh.
transform([0,0],0);core=np.array([b['center'] for b in m['placements'] if b['id'].startswith('tower_')]);n=len(core);ds=np.roll(core,-1,axis=0)-core;length=np.linalg.norm(ds,axis=1);ds/=length[:,None];ns=np.stack([ds[:,1],-ds[:,0]],1);mit=np.array([(ns[i-1]+ns[i])/(1+ns[i-1]@ns[i]) for i in range(n)])
def pt(i,t,d,z):
 q=core[i]+ds[i]*t+(mit[i] if abs(t)<1e-7 else mit[(i+1)%n] if abs(t-length[i])<1e-7 else ns[i])*d;return [*q,z]
def strip(i,a,b,d0,d1,z0,z1,mat,normal):face([pt(i,a,d0,z0),pt(i,b,d0,z0),pt(i,b,d1,z1),pt(i,a,d1,z1)],mat,normal=normal)
def wall(i,a,b,z0=0,teeth=True):
 if b-a<.01:return
 for s in [-1,1]:
  strip(i,a,b,s*2.4,s*2.4,z0,z0+.42,5,[*(ns[i]*s),0]);strip(i,a,b,s*2.4,s*1.8,z0+.42,4.65,4,[*(ns[i]*s),.14]);
  if teeth:
   strip(i,a,b,s*1.8,s*1.8,4.65,4.98,5,[*(ns[i]*s),0]);strip(i,a,b,s*1.35,s*1.8,4.98,4.98,5,[0,0,1]);strip(i,a,b,s*1.35,s*1.35,4.65,4.98,5,[*(-ns[i]*s),0]);
   for k in np.arange(a+.4,b-.4,2.0):
    e=min(k+1.04,b);strip(i,k,e,s*1.35,s*1.8,5.65,5.65,5,[0,0,1]);
    for d,sg in [(s*1.35,-1),(s*1.8,1)]:strip(i,k,e,d,d,4.98,5.65,5,[*(ns[i]*s*sg),0]);
    for t,sg in [(k,-1),(e,1)]:face([pt(i,t,s*1.35,4.98),pt(i,t,s*1.8,4.98),pt(i,t,s*1.8,5.65),pt(i,t,s*1.35,5.65)],5,normal=[*(ds[i]*sg),0])
 strip(i,a,b,-1.8,1.8,4.65,4.65,5,[0,0,1])
for i in range(n):
 start=0
 for port in sorted([q for q in m['gate_ports'] if q['edge']==i],key=lambda q:q['station']):
  v=port['station'];h=port['passage_width']/2;wall(i,start,v-h);wall(i,v-h,v+h,3.65,False);start=v+h
 wall(i,start,length[i])
for b in m['placements']:
 if b['id'].startswith('tower_'):
  transform(b['center'],0);box(0,0,0,8,8,.48,5);box(0,0,.48,7.7,7.7,4.17,4);box(0,0,4.65,8,8,.24,5);body(5.6,5.6,2.1,4.89,2,(86,91,87),.46)
 elif b['id'].startswith('gate_'):
  transform(b['center'],b['angle']);body(8.8,4.3,1.75,4.7,2,(86,91,87),.68)
V=np.array(V,np.float32);UV=np.array(UV,np.float32);N=np.array(N,np.float32);C=np.array(C,np.float32);M=np.array(M,np.int32)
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
def buf(r,u,e,k,w,h,o):
 q=np.stack([V@r*k+o[0],-V@u*k+o[1],V@e],-1).astype(np.float32);z=np.full((h,w),-1e8,np.float32);ix=np.full((h,w),-1,np.int32);b=np.zeros((h,w,2),np.float32);raster(q,z,ix,b);return z,ix,b
S=12;SW=2700;SO=np.array([1350,1350]);sz,_,_=buf(LR,LU,L,S,SW,SW,SO);z,ix,b=buf(R,U,E,K,W,H,O);mask=ix>=0;ids=ix[mask];weights=np.column_stack([b[mask],1-b[mask].sum(1)]);world=(V[ids]*weights[:,:,None]).sum(1);tex=(UV[ids]*weights[:,:,None]).sum(1);yy,xx=np.indices((H,W),dtype=np.float32);q=((xx+.5-O[0])/K)[:,:,None]*R-((yy+.5-O[1])/K)[:,:,None]*U;q+=(-q[:,:,2]/E[2])[:,:,None]*E;q[mask]=world
sx=q@LR*S+SO[0];sy=-q@LU*S+SO[1];dep=q@L;vis=np.zeros((H,W),np.float32)
for dy in [-3,0,3]:
 for dx in [-3,0,3]:
  X=np.clip(np.rint(sx+dx-.5).astype(int),0,SW-1);Y=np.clip(np.rint(sy+dy-.5).astype(int),0,SW-1);vis+=(dep+.14>=sz[Y,X])
vis/=9;del q,sx,sy,dep,X,Y
D=np.maximum(0,N[ids]@L);mat=M[ids];base=C[ids].copy();u,v=tex.T;pat=.025*rng.normal(size=len(u))+.045*np.sin(world[:,0]*1.28+world[:,1]*.87)*np.cos(world[:,1]*.67+world[:,2]*2.2)
for i in range(7):
 f=mat==i;uu,vv=u[f],v[f]
 if i==2:pat[f]+=.10*np.cos(2*np.pi*uu/.25)-.055*(np.mod(vv/.42,1)<.11)
 elif i==3:pat[f]+=.065*np.sin(2*np.pi*uu/.12)+.045*np.sin(vv*7+np.sin(uu*5))
 elif i==1:pat[f]+=.05*np.sin(uu*31+np.sin(vv*2))
 elif i==5:pat[f]+=.035*np.sin(uu*6)*np.cos(vv*9)-.065*(np.mod(vv/.48,1)<.08)
 elif i==4:pat[f]+=.035*np.sin(vv*18+np.sin(uu*2))
# Surface detail patches: remove broad lighting gradient from old roof and wall sources.
def patch(path,quad):
 im=np.array(Image.open(path).convert('RGB'));q=np.array(quad,np.float32);mat=cv2.getPerspectiveTransform(q,np.float32([[0,0],[255,0],[255,255],[0,255]]));im=cv2.warpPerspective(im,mat,(256,256)).astype(np.float32);lum=im@np.array([.2126,.7152,.0722]);lo=cv2.GaussianBlur(lum,(0,0),15);return np.clip(lum/np.maximum(lo,20)-1,-.4,.4)
texpatch={2:patch(next(a.work.glob('TW3K_Han_home_a*/usable/home_a/front.png')),[(136,156),(424,186),(429,290),(105,261)]),3:patch(next(a.work.glob('TW3K_Han_thatch_a*/usable/thatch_a/front.png')),[(144,139),(403,167),(426,285),(95,254)])}
for i in (4,5):
 path=a.work/'wall/output'/('earth.png' if i==4 else 'walk.png');im=np.array(Image.open(path).convert('RGB'));h,w=im.shape[:2];texpatch[i]=patch(path,[(2,2),(w-3,2),(w-3,h-3),(2,h-3)])
for i,tx in texpatch.items():
 f=mat==i;scale=49 if i in (2,3) else 30;tx=cv2.GaussianBlur(tx.astype(np.float32),(0,0),2.8);px=np.mod(np.rint(u[f]*scale).astype(int),256);py=np.mod(np.rint(v[f]*scale).astype(int),256);pat[f]=pat[f]*.65+tx[py,px]*.55
base*=np.clip(1+pat,.65,1.25)[:,None]
grass=Image.open(next(a.work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB');ga=np.asarray(grass);inv=np.linalg.inv(np.array([R[:2],-U[:2]])*K);wx=(xx-O[0])*inv[0,0]+(yy-O[1])*inv[0,1];wy=(xx-O[0])*inv[1,0]+(yy-O[1])*inv[1,1];bg=Image.fromarray(cv2.remap(ga,(wx*3+ga.shape[1]/2).astype(np.float32),(wy*3+ga.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)).convert('RGBA');bg.alpha_composite(ground)
ao=np.exp(-distance_transform_edt(~mask)/(K*.38))*.09;ao[mask]=0;bbox=Image.fromarray(np.uint8(mask)*255).getbbox();crop=(bbox[0]-75,bbox[1]-75,bbox[2]+75,bbox[3]+75)
for name,ambient,key in [('soft',.78,.30),('balanced',.59,.51),('dramatic',.40,.72)]:
 lighting=ambient+key*D*vis[mask];rgb=np.clip(base*lighting[:,None]**.65,0,255);ar=np.zeros((H,W,4),np.uint8);ar[mask,:3]=rgb;ar[mask,3]=255;arch=Image.fromarray(ar);alpha=np.clip((1-vis)*key*.56+ao,0,.55);alpha[mask]=0;sh=Image.new('RGBA',(W,H),(40,39,27,0));sh.putalpha(Image.fromarray(np.uint8(alpha*255)));dec=Image.alpha_composite(Image.alpha_composite(ground,sh),arch);dec.save(out/f'{name}_decal.png');detail=bg.copy();detail.alpha_composite(sh);detail.alpha_composite(arch);detail=detail.crop(crop);detail.thumbnail((1450,1250));detail.convert('RGB').save(out/f'{name}.jpg',quality=94)
 shot=Image.open(next(a.work.glob('TW3K_Han_Integration*/reference/Screenshot*'))).convert('RGBA');pp=1.9;small=dec.resize((round(W*pp/K),round(H*pp/K)),Image.Resampling.LANCZOS);shot.alpha_composite(small,(round(350-O[0]*pp/K),round(1365-O[1]*pp/K)));shot.save(out/f'{name}_screen.png');print(name,flush=True)
assert len(m['placements'])==47 and len(V)>1000 and mask.any();assert np.any(vis[mask]<.5) and np.any(vis[mask]>.9)
np.savez_compressed(out/'scene_mesh.npz',triangles=V,normals=N,uv=UV,material=M,albedo=C)
(out/'manifest.json').write_text(json.dumps({'triangles':len(V),'buildings':37,'gates':4,'towers':6,'camera':[60,10,0],'world_light':[-30,15,60],'shadow_map_resolution':[SW,SW],'variants':{'soft':[.78,.30],'balanced':[.59,.51],'dramatic':[.40,.72]},'limitations':['procedural prototype materials plus high-pass roof and wall texture patches; not photorealistic','same compact layout; historic geometry simplified','screenshot offline composite','single directional light and ambient; not path traced']},indent=2));print(len(V),'triangles',flush=True)
