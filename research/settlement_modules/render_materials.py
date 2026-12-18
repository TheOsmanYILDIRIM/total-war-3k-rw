'''Advanced offline Han lighting. Existing mesh, UV and material IDs unchanged.''' 
import argparse, json, hashlib, math
from pathlib import Path
import numpy as np, cv2
from PIL import Image
from numba import njit
from han_material_calibrate import PROFILES, calibrate
p=argparse.ArgumentParser();p.add_argument('--mesh',type=Path,required=True);p.add_argument('--textures',type=Path,required=True);p.add_argument('--compact',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--sun-height',type=float,default=60);p.add_argument('--sun-x',type=float,default=-30);p.add_argument('--sun-y',type=float,default=-15,help='plan Y (south positive)');p.add_argument('--preset',choices=['original','balanced'],default='balanced');p.add_argument('--normals',type=Path,required=True);p.add_argument('--normal-strength',type=float,default=1.0);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
MAT=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay']
m=np.load(a.mesh);V=m['triangles'];UV=calibrate(m['uv'],m['material'],MAT);N=m['normals'];M=m['material'];assert len(V)>321866 and np.isfinite(V).all()
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
az,el=np.radians([10,60]);E=np.float32([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.float32([np.cos(az),-np.sin(az),0]);U=np.float32([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=unit(np.float32([a.sun_x,a.sun_y,a.sun_height]));K=12;W,H=2250,1728;O=np.float32([1125,864])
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
lr=unit(np.cross([0,0,1],L));lu=np.cross(L,lr);sun=np.zeros((H,W),np.float32)
for i,(x,y) in enumerate([(0,0),(.048,0),(-.048,0),(0,.048),(0,-.048)]):v,_=visibility(L+x*lr+y*lu,18);sun+=v/5;print('sun',i,flush=True)
sky=np.zeros(len(ids),np.float32);skyw=np.zeros(len(ids),np.float32);ao=np.zeros((H,W),np.float32);skyground=np.zeros((H,W),np.float32);groundw=0
for j in range(12):
 zz=.32 if j<8 else .79;ang=(j if j<8 else (j-8)*2+.5)*math.pi/4;ll=np.float32([math.cos(ang)*math.sqrt(1-zz*zz),math.sin(ang)*math.sqrt(1-zz*zz),zz]);v,local=visibility(ll,11);ww=np.maximum(0,normal@ll);sky+=v[mask]*ww;skyw+=ww;skyground+=v*zz;groundw+=zz;ao+=local/12;print('sky',j,flush=True)
sky/=np.maximum(skyw,.001);skyground/=groundw;del q
mid=np.full((H,W),255,np.uint8);mid[mask]=mat;Image.fromarray(mid).save(a.out/'material_ids.png');D=np.maximum(0,bump@L);hem=.5+.5*np.clip(normal[:,2],-1,1);half=unit(L+E);ndh=np.maximum(0,bump@half);ndv=np.maximum(.02,bump@E);rr=rough[mat]**2;rr2=rr**2;ggx=rr2/(np.pi*np.maximum((ndh**2*(rr2-1)+1)**2,1e-5));spec=np.minimum(.065,.04*ggx*D/(4*np.maximum(.16,ndv)))*sun[mask];amb=sky*(.60+.40*ao[mask]);ambient,sky_strength,sun_strength,shadow_strength,ground_sky,contact_strength=(.095,.43,1.35,.49,.15,.12) if a.preset=='original' else (.14,.46,1.55,.38,.13,.15);illum=(ambient+sky_strength*amb*hem)[:,None]*np.float32([.92,1,1.10])+(sun_strength*D*sun[mask])[:,None]*np.float32([1.06,1,.89]);rgb=np.clip(srgb(base*illum+spec[:,None]*np.float32([1,.96,.88])),0,1)
ar=np.zeros((H,W,4),np.uint8);ar[mask,:3]=np.rint(rgb*255).astype(np.uint8);ar[mask,3]=255;arch=Image.fromarray(ar);alpha=np.clip(shadow_strength*(1-sun)+ground_sky*(1-skyground)+contact_strength*(1-ao),0,.64);alpha[mask]=0;sh=Image.new('RGBA',(W,H),(36,35,26,0));sh.putalpha(Image.fromarray(np.uint8(np.rint(alpha*255))))
old=Image.open(a.compact/'ground.png').convert('RGBA');ow,oh=old.size;oo=np.array([ow/2,oh/2+30]);size=(round(W*8/K),round(H*8/K));pos=tuple(np.rint(oo-O*8/K).astype(int));layer=Image.new('RGBA',old.size);layer.alpha_composite(sh.resize(size,Image.Resampling.LANCZOS),pos);archlayer=Image.new('RGBA',old.size);archlayer.alpha_composite(arch.resize(size,Image.Resampling.LANCZOS),pos);dec=Image.alpha_composite(Image.alpha_composite(old,layer),archlayer);dec.save(a.out/'lv4_decal.png');archlayer.save(a.out/'architecture.png');layer.save(a.out/'shadow.png')
g=np.asarray(Image.open(next(a.work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'));yy,xx=np.indices((oh,ow),dtype=np.float32);inv=np.linalg.inv(np.array([R[:2],-U[:2]])*8);wx=(xx-oo[0])*inv[0,0]+(yy-oo[1])*inv[0,1];wy=(xx-oo[0])*inv[1,0]+(yy-oo[1])*inv[1,1];bg=Image.fromarray(cv2.remap(g,(wx*3+g.shape[1]/2).astype(np.float32),(wy*3+g.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)).convert('RGBA');bg.alpha_composite(dec);bb=archlayer.getbbox();crop=(bb[0]-70,bb[1]-70,bb[2]+70,bb[3]+70);bg.crop(crop).convert('RGB').save(a.out/'lv4_detail.jpg',quality=96)
shot=Image.open(next(a.work.glob('TW3K_Han_Integration*/reference/Screenshot*'))).convert('RGBA');pp=1.9;small=dec.resize((round(ow*pp/8),round(oh*pp/8)),Image.Resampling.LANCZOS);shot.alpha_composite(small,(round(350-oo[0]*pp/8),round(1365-oo[1]*pp/8)));shot.save(a.out/'lv4_on_screen.png')
for name,val in [('sun_visibility',sun),('sky_visibility',skyground),('contact_visibility',ao)]:Image.fromarray(np.uint8(np.clip(val,0,1)*255)).save(a.out/(name+'.png'))
assert len(ids)>50000 and sun[mask].min()<.1 and sun[mask].max()>.9 and np.isfinite(rgb).all()
(a.out/'manifest.json').write_text(json.dumps({'mesh_sha256':hashlib.sha256(a.mesh.read_bytes()).hexdigest(),'triangles':len(V),'camera':[60,10,0],'world_light':[a.sun_x,-a.sun_y,a.sun_height],'preset':a.preset,'sun_samples':5,'sky_directions':12,'near_occlusion_radius':2.2,'render_ppu':K,'export_ppu':8,'materials':MAT,'normal_strength':a.normal_strength,'material_profiles':PROFILES,'normal_convention':'OpenGL +Y, linear data, handed tangent frame','lighting':'linear RGB; directional sky visibility; supplied normalized OpenGL tangent normals and rough dielectric highlights','limitations':['not path traced; generated normals approximate material alignment','ground shadow RGBA approximation','offline screenshot composite']},indent=2));print('DONE',bb,flush=True)
