'''Advanced offline Han lighting. Existing mesh, UV and material IDs unchanged.''' 
import argparse, json, hashlib, math
from pathlib import Path
import numpy as np, cv2
from PIL import Image
from numba import njit
from han_material_calibrate import PROFILES, calibrate
p=argparse.ArgumentParser();p.add_argument('--mesh',type=Path,required=True);p.add_argument('--textures',type=Path,required=True);p.add_argument('--compact',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--sun-height',type=float,default=60);p.add_argument('--sun-x',type=float,default=-30);p.add_argument('--sun-y',type=float,default=-15,help='plan Y (south positive)');p.add_argument('--preset',choices=['original','balanced'],default='balanced');p.add_argument('--normals',type=Path,required=True);p.add_argument('--normal-strength',type=float,default=1.0);p.add_argument('--phase-group',choices=['day','dusk'],required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
MAT=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay']
m=np.load(a.mesh);V=m['triangles'];UV=calibrate(m['uv'],m['material'],MAT);N=m['normals'];M=m['material'];assert len(V)>321866 and np.isfinite(V).all()
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
az,el=np.radians([10,60]);E=np.float32([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.float32([np.cos(az),-np.sin(az),0]);U=np.float32([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=unit(np.float32([a.sun_x,a.sun_y,a.sun_height]));K=12 if a.phase_group=='day' else 8;W,H=(2250,1728) if K==12 else (1500,1152);O=np.float32([W/2,H/2])
@njit(cache=True)
def raster(pts,z,idx,bar,full):
 h,w=z.shape
 for i in range(len(pts)):
  a,b,c=pts[i];x0=max(0,int(np.floor(min(a[0],b[0],c[0]))));x1=min(w-1,int(np.ceil(max(a[0],b[0],c[0]))));y0=max(0,int(np.floor(min(a[1],b[1],c[1]))));y1=min(h-1,int(np.ceil(max(a[1],b[1],c[1]))));den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
  if abs(den)<1e-9:continue
  for y in range(y0,y1+1):
   for x in range(x0,x1+1):
    u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den;v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;t=1-u-v
    if min(u,v,t)<-1e-5:continue
    d=u*a[2]+v*b[2]+t*c[2]
    if d>z[y,x]:
     z[y,x]=d
     if full:idx[y,x]=i;bar[y,x,0]=u;bar[y,x,1]=v

def buf(r,u,e,k,w,h,o,full=False):
 q=np.stack([V@r*k+o[0],-V@u*k+o[1],V@e],-1).astype(np.float32);z=np.full((h,w),-1e6,np.float32);ix=np.full((h,w),-1,np.int32) if full else np.empty((1,1),np.int32);b=np.zeros((h,w,2),np.float32) if full else np.empty((1,1,2),np.float32);raster(q,z,ix,b,full);return z,ix,b
z,ix,b=buf(R,U,E,K,W,H,O,True);mask=ix>=0;ids=ix[mask];weights=np.column_stack([b[mask],1-b[mask].sum(1)]);world=(V[ids]*weights[:,:,None]).sum(1);tex=(UV[ids]*weights[:,:,None]).sum(1);normal=N[ids];mat=M[ids];del z,ix,b,weights
yy,xx=np.indices((H,W),dtype=np.float32);q=((xx+.5-O[0])/K)[:,:,None]*R-((yy+.5-O[1])/K)[:,:,None]*U;q+=(-q[:,:,2]/E[2])[:,:,None]*E;q[mask]=world;del xx,yy
# mipmapped linear albedo and inferred micro-relief, not measured normal maps
scr=np.stack([V@R*K,-V@U*K],-1);e1=scr[:,1]-scr[:,0];e2=scr[:,2]-scr[:,0];t1=UV[:,1]-UV[:,0];t2=UV[:,2]-UV[:,0];d=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0];d=np.where(abs(d)>1e-8,d,1e-8);dx=(t1*e2[:,1,None]-t2*e1[:,1,None])/d[:,None];dy=(t2*e1[:,0,None]-t1*e2[:,0,None])/d[:,None];d=t1[:,0]*t2[:,1]-t1[:,1]*t2[:,0];d=np.where(abs(d)>1e-8,d,1e-8);v1=V[:,1]-V[:,0];v2=V[:,2]-V[:,0];tu=(v1*t2[:,1,None]-v2*t1[:,1,None])/d[:,None];tv=(v2*t1[:,0,None]-v1*t2[:,0,None])/d[:,None]
def lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb(x):return np.where(x<=.0031308,x*12.92,1.055*np.maximum(x,0)**(1/2.4)-.055)
def sample(tx,uv):
 h,w=tx.shape[:2];x=np.mod(uv[:,0],1)*w-.5;y=np.mod(1-uv[:,1],1)*h-.5;ix=np.floor(x).astype(int);iy=np.floor(y).astype(int);fx=(x-ix)[:,None];fy=(y-iy)[:,None];return (tx[iy%h,ix%w]*(1-fx)+tx[iy%h,(ix+1)%w]*fx)*(1-fy)+(tx[(iy+1)%h,ix%w]*(1-fx)+tx[(iy+1)%h,(ix+1)%w]*fx)*fy
base=np.zeros((len(ids),3),np.float32);bump=normal.copy();relief=[.018,.021,.035,.025,.022,.035,.005,.018,.018,.026,.016,.026];rough=np.array([.85,.76,.68,.96,.92,.88,.94,.78,.78,.62,.74,.90],np.float32)
for i,name in enumerate(MAT):
 f=mat==i;fid=ids[f];uv=tex[f];im=np.asarray(Image.open(a.textures/(name+'.png')).convert('RGB'),np.float32)/255;h,w=im.shape[:2];nm=np.asarray(Image.open(a.normals/(name+'.png')).convert('RGB'),np.float32)/127.5-1;assert nm.shape==im.shape;tx=np.dstack([lin(im),unit(nm)]).astype(np.float32);mips=[tx]
 while min(mips[-1].shape[:2])>1:
  h0,w0=mips[-1].shape[:2];mips.append(np.stack([cv2.resize(mips[-1][:,:,c],(max(1,w0//2),max(1,h0//2)),interpolation=cv2.INTER_AREA) for c in range(6)],-1))
 rho=np.maximum(np.linalg.norm(dx[fid]*[w,h],axis=1),np.linalg.norm(dy[fid]*[w,h],axis=1));lod=np.clip(np.log2(np.maximum(rho,1)),0,len(mips)-1);lo=np.floor(lod).astype(int);mix=lod-lo;res=np.zeros((len(uv),6),np.float32)
 for j,mt in enumerate(mips):
  f0=lo==j;f1=(lo+1==j)&(mix>0)
  if f0.any():res[f0]+=sample(mt,uv[f0])*(1-mix[f0,None])
  if f1.any():res[f1]+=sample(mt,uv[f1])*mix[f1,None]
 base[f]=res[:,:3];nn=normal[f];T=tu[fid];B=tv[fid];T=T-nn*(T*nn).sum(1,keepdims=True);valid=np.linalg.norm(T,axis=1)>1e-5;T=unit(T);cross=np.cross(nn,T);hand=np.where((cross*B).sum(1)>=0,1.,-1.);B=cross*hand[:,None];local=unit(res[:,3:]);local[:,:2]*=a.normal_strength*PROFILES[name][1];local=unit(local);mapped=unit(T*local[:,0,None]+B*local[:,1,None]+nn*local[:,2,None]);bump[f]=np.where(valid[:,None],mapped,nn);print('material',name,flush=True)
# evaluate directional occlusion, and near-contact distance in same shadow map
@njit(cache=True)
def vis_sample(sm,sx,sy,dep,bias):
 h,w=sm.shape;H,W=dep.shape;vis=np.ones((H,W),np.float32);local=np.ones((H,W),np.float32)
 for y in range(H):
  for x in range(W):
   ix=int(round(sx[y,x]));iy=int(round(sy[y,x]));vv=0.;aa=0.
   for dx,dy in ((0,0),(-1,-1),(-1,1),(1,-1),(1,1)):
    X=ix+dx;Y=iy+dy
    if X<0 or X>=w or Y<0 or Y>=h:vv+=1;aa+=1;continue
    delta=sm[Y,X]-dep[y,x]-bias[y,x]
    if delta<=0:vv+=1;aa+=1
    else:aa+=1-math.exp(-delta/2.2)
   vis[y,x]=vv/5;local[y,x]=aa/5
 return vis,local

def visibility(l,scale):
 l=unit(np.float32(l));r=unit(np.cross(np.float32([0,0,1]),l));u=np.cross(l,r);pv=V.reshape(-1,3);bounds=np.stack([pv@r,-pv@u],-1);low=bounds.min(0)-3;high=bounds.max(0)+3;size=np.ceil((high-low)*scale).astype(int);sm,_,_=buf(r,u,l,scale,int(size[0]),int(size[1]),-low*scale);sx=q@r*scale-low[0]*scale-.5;sy=-q@u*scale-low[1]*scale-.5;dep=q@l;bias=np.full((H,W),.035,np.float32);bias[mask]=.045+.075*(1-np.maximum(0,normal@l));return vis_sample(sm,sx,sy,dep,bias)
sky=np.zeros(len(ids),np.float32);skyw=np.zeros(len(ids),np.float32);ao=np.zeros((H,W),np.float32);skyground=np.zeros((H,W),np.float32);groundw=0
for j in range(12):
 zz=.32 if j<8 else .79;ang=(j if j<8 else (j-8)*2+.5)*math.pi/4;ll=np.float32([math.cos(ang)*math.sqrt(1-zz*zz),math.sin(ang)*math.sqrt(1-zz*zz),zz]);v,local=visibility(ll,11 if K==12 else 6);ww=np.maximum(0,normal@ll);sky+=v[mask]*ww;skyw+=ww;skyground+=v*zz;groundw+=zz;ao+=local/12;print('sky',j,flush=True)
sky/=np.maximum(skyw,.001);skyground/=groundw
from PIL import ImageDraw,ImageFont
from scipy.ndimage import label,find_objects
old=Image.open(a.compact/'ground.png').convert('RGBA');ow,oh=old.size;oo=np.array([ow/2,oh/2+30]);size=(round(W*8/K),round(H*8/K));pos=tuple(np.rint(oo-O*8/K).astype(int));rs=Image.Resampling.LANCZOS

def rgba(rgb):
 ar=np.zeros((H,W,4),np.uint8);ar[mask,:3]=np.rint(np.clip(rgb,0,1)*255).astype(np.uint8);ar[mask,3]=255;return Image.fromarray(ar)
def layer(im):
 v=Image.new('RGBA',(ow,oh));v.alpha_composite(im.resize(size,rs),pos);return v
def tint(im,gain):
 ar=np.array(im.convert('RGBA'));ar[:,:,:3]=np.uint8(np.rint(np.clip(srgb(lin(ar[:,:,:3].astype(np.float32)/255)*gain),0,1)*255));return Image.fromarray(ar)
g=np.asarray(Image.open(next(a.work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'));yy,xx=np.indices((oh,ow),dtype=np.float32);inv=np.linalg.inv(np.array([R[:2],-U[:2]])*8);wx=(xx-oo[0])*inv[0,0]+(yy-oo[1])*inv[0,1];wy=(xx-oo[0])*inv[1,0]+(yy-oo[1])*inv[1,1];bg=Image.fromarray(cv2.remap(g,(wx*3+g.shape[1]/2).astype(np.float32),(wy*3+g.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)).convert('RGBA');del xx,yy,wx,wy
shot=Image.open(next(a.work.glob('TW3K_Han_Integration*/reference/Screenshot*'))).convert('RGBA');pp=1.9;smallsize=(round(ow*pp/8),round(oh*pp/8));screenpos=(round(350-oo[0]*pp/8),round(1365-oo[1]*pp/8));sc=(100,1185,600,1515)
hem=.5+.5*np.clip(normal[:,2],-1,1);amb=sky*(.60+.40*ao[mask]);rr=rough[mat]**2;rr2=rr**2;ndv=np.maximum(.02,bump@E)
phases=[('morning',[55,15,26],[.17,.32,1.22],[.95,1,1.1],[1.15,.91,.66],[.99,.86,.69],.44),('noon',[-48,30,58],[.14,.46,1.55],[.92,1,1.10],[1.06,1,.89],[1.,1.,1.],.38),('evening',[-60,-18,22],[.15,.28,1.10],[.92,.96,1.18],[1.22,.73,.40],[.83,.56,.40],.48),('night',[20,-35,55],[.032,.11,.12],[.46,.67,1.20],[.58,.78,1.25],[.11,.19,.36],.20)]
# Visible dark wood patches are candidate windows, not semantic window IDs.
fac=np.zeros((H,W),bool);fac[mask]=(mat==7)&(abs(normal[:,2])<.35)&(world[:,2]>.65);labs,nlab=label(fac);lookup=np.full((H,W),-1,np.int32);lookup[mask]=np.arange(len(ids));emit=np.zeros(len(ids),np.float32);lights=[]
for idx,sl in enumerate(find_objects(labs),1):
 if sl is None:continue
 sy,sx=sl;hh=sy.stop-sy.start;ww=sx.stop-sx.start
 if hh<(3 if K==12 else 2) or ww<(3 if K==12 else 2) or hh>36 or ww>48:continue
 ys,xs=np.where(labs[sl]==idx);fi=lookup[ys+sy.start,xs+sx.start]
 if not (12 if K==12 else 5)<=len(fi)<=450:continue
 p=world[fi].mean(0);n=unit(normal[fi].mean(0))
 if p[2]>7.3 or p[2]<.85:continue
 if lights and min(np.linalg.norm(p-np.array(z['position'])) for z in lights)<2.3:continue
 if len(lights)>=38:break
 sel=fi[(world[fi,2]>np.quantile(world[fi,2],.30)) & (abs(xs-np.median(xs))<=max(1,ww*.37))];emit[sel]=.9
 lights.append({'position':(p+n*.35).tolist(),'radius':3.8,'power':.9})
print('facade lights',len(lights),flush=True)
# Local world-space lighting; no ray occlusion for these point sources.
def point_field(sources):
 surf=np.zeros((len(ids),3),np.float32);ground=np.zeros((H,W,3),np.float32);color=np.array([1.,.39,.09],np.float32)
 for src in sources:
  p=np.array(src['position'],np.float32);r=src['radius'];power=src['power'];delta=p-world;dist=np.linalg.norm(delta,axis=1);f=np.where(dist<r)[0];l=delta[f]/np.maximum(dist[f,None],.01);fall=np.maximum(0,1-dist[f]/r)**2*power/(.5+dist[f]**2*.18);surf[f]+=fall[:,None]*np.maximum(0,(bump[f]*l).sum(1))[:,None]*color
  pc=np.array([p@R*K+O[0],-p@U*K+O[1]]);rad=int((r+p[2])*K);x0=max(0,int(pc[0]-rad));x1=min(W,int(pc[0]+rad));y0=max(0,int(pc[1]-rad));y1=min(H,int(pc[1]+rad));delta=p-q[y0:y1,x0:x1];dd=np.linalg.norm(delta,axis=-1);fall=np.maximum(0,1-dd/r)**2*power/(.5+dd**2*.18)*np.maximum(0,delta[:,:,2]/np.maximum(dd,.01));ground[y0:y1,x0:x1]+=fall[:,:,None]*color
 return surf,ground
mf=json.loads((a.compact/'render_manifest.json').read_text())
for port in mf['gate_ports']:
 c=np.array(port['center']);ang=np.radians(port['edge_angle']);d=np.array([np.cos(ang),np.sin(ang)]);n=np.array([-d[1],d[0]])
 for s in [-1,1]:
  p=c+d*s*(port['passage_width']/2+.45)+n*2.5;lights.append({'position':[float(p[0]),float(p[1]),2.1],'radius':4.6,'power':1.0})
local_surf,local_ground=point_field(lights)
def ground_light(ground,field):
 ar=np.array(ground);lp=layer(Image.fromarray(np.uint8(np.clip(srgb(field),0,1)*255)).convert('RGBA'));add=lin(np.array(lp)[:,:,:3]/255.);ar[:,:,:3]=np.uint8(np.clip(srgb(lin(ar[:,:,:3]/255.)+add*.28),0,1)*255);return Image.fromarray(ar)
def shadow(alpha,night):
 sh=Image.new('RGBA',(W,H),(12,19,33,0) if night else (36,35,26,0));sh.putalpha(Image.fromarray(np.uint8(np.rint(alpha*255))));return layer(sh)
def compose(g,s,arch):return Image.alpha_composite(Image.alpha_composite(g,s),arch)
for name,light,weights,skycol,suncol,gain,sh_strength in (phases[:2] if K==12 else phases[2:]):
 L=unit(np.array(light,np.float32));lr=unit(np.cross([0,0,1],L));lu=np.cross(L,lr);sun=np.zeros((H,W),np.float32)
 for x,y in [(0,0),(.048,0),(-.048,0),(0,.048),(0,-.048)]:
  v,_=visibility(L+x*lr+y*lu,18 if K==12 else 9);sun+=v/5
 D=np.maximum(0,bump@L);half=unit(L+E);ndh=np.maximum(0,bump@half);ggx=rr2/(np.pi*np.maximum((ndh**2*(rr2-1)+1)**2,1e-5));spec=np.minimum(.065,.04*ggx*D/(4*np.maximum(.16,ndv)))*sun[mask]*(.15 if name=='night' else 1)
 ambient,sky_strength,sun_strength=weights;illum=(ambient+sky_strength*amb*hem)[:,None]*np.array(skycol)+(sun_strength*D*sun[mask])[:,None]*np.array(suncol);rgb_lin=base*illum+spec[:,None]*np.array(suncol)
 ar=layer(rgba(srgb(rgb_lin)));alpha=np.clip(sh_strength*(1-sun)+.13*(1-skyground)+.15*(1-ao),0,.64);alpha[mask]=0;sh=shadow(alpha,name=='night');ground=tint(old,np.array(gain));background=tint(bg,np.array(gain));dec=compose(ground,sh,ar);d=a.out/name;d.mkdir(exist_ok=True);ar.save(d/'architecture.png');sh.save(d/'shadow.png');ground.save(d/'ground.png');dec.save(d/'decal_unlit.png')
 if name=='night':
  night_rgb=rgb_lin.copy();night_ground=ground.copy();night_shadow=sh.copy();night_bg=background.copy();lit=rgb_lin+base*local_surf+emit[:,None]*np.array([1.,.40,.09]);litarch=layer(rgba(srgb(lit)));litground=ground_light(ground,local_ground);litground.save(d/'ground_lit.png');litarch.save(d/'architecture_lit.png');dec=compose(litground,sh,litarch);night_dec=dec.copy();night_lit=lit.copy()
  em=np.zeros((H,W,4),np.uint8);em[mask,:3]=[255,178,70];em[mask,3]=np.uint8(emit*255);layer(Image.fromarray(em)).save(d/'emission.png')
 dec.save(d/'decal.png');bb=ar.getbbox();crop=(bb[0]-90,bb[1]-90,bb[2]+90,bb[3]+90);Image.alpha_composite(background,dec).crop(crop).convert('RGB').save(d/'detail.jpg',quality=95);screen=tint(shot.crop(sc),np.array(gain));screen.alpha_composite(dec.resize(smallsize,rs),(screenpos[0]-sc[0],screenpos[1]-sc[1]));screen.convert('RGB').save(d/'game_scale.jpg',quality=95);print(name,'rendered',flush=True)
(a.out/('manifest.json' if K==8 else 'manifest_day.json')).write_text(json.dumps({'mesh_sha256':hashlib.sha256(a.mesh.read_bytes()).hexdigest(),'phases':phases,'lights':lights,'phase_sampling':{'morning_noon':{'ppu':12,'sun_map_scale':18,'sky_map_scale':11},'evening_night':{'ppu':8,'sun_map_scale':9,'sky_map_scale':6}},'canvas':[ow,oh],'pivot':oo.tolist(),'limitations':['offline render, no RW test','local lights use approximate unoccluded point lighting','window locations inferred from visible dark wood patches']},indent=2))
