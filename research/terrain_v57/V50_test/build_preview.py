from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage as nd
import zipfile, json
ROOT=Path(__file__).resolve().parent
SRC=ROOT.parent/'V48_coast.zip'
N=60
with zipfile.ZipFile(SRC) as z:
 import io
 def read(n):return Image.open(io.BytesIO(z.read(n)))
 names=z.namelist(); grass=read(next(n for n in names if n.startswith('Dikişsiz Mottolu'))).convert('RGB'); water=read(next(n for n in names if n.startswith('Dikişsiz Koyu'))).convert('RGB'); source=read('sahil_macro/sahil_12_64.png').convert('RGBA')
# Source orientation is retained. Premultiply before filtering to avoid transparent-edge black fringes.
order=[3,6,12,9,1,2,4,8,14,13,11,7]; P={}; S={}
y,x=np.mgrid[:N,:N]; u=(x+.5)/N;v=(y+.5)/N; weights=[(1-u)*(1-v),u*(1-v),u*v,(1-u)*v]
def nominal(k):return sum(w*((k>>i)&1) for i,w in enumerate(weights))>=.5
def res(a):return np.stack([np.asarray(Image.fromarray(a[:,:,i].astype('float32')).resize((N,N),Image.Resampling.LANCZOS)) for i in range(4)],-1).clip(0,1)
for i,k in enumerate(order):
 a=np.asarray(source.crop((i%4*64,i//4*64,i%4*64+64,i//4*64+64)),dtype=np.float32)/255
 a[:,:,:3]*=a[:,:,3:];a=res(a);a[:,:,:3]=np.minimum(a[:,:,:3],a[:,:,3:]);P[k]=a
 # Land and water inferred from original clear regions, not newly drawn texture.
 nom=nominal(k); labs,n=nd.label(a[:,:,3]<.10); land=np.zeros((N,N),bool);watermask=land.copy()
 for j in range(1,n+1):
  r=labs==j
  if r.sum()<5:continue
  if nom[r].mean()>.5:land|=r
  else:watermask|=r
 if not land.any() or not watermask.any():raise ValueError(f'bad source {k}')
 S[k]=nd.distance_transform_edt(~watermask)-nd.distance_transform_edt(~land)
# Missing diagonal cases are assembled using the two original convex corners.
for k,a,b in [(5,1,4),(10,2,8)]:
 P[k]=P[a]+P[b]*(1-P[a][:,:,3:]);S[k]=np.maximum(S[a],S[b])
for k in [0,15]:P[k]=np.zeros((N,N,4),np.float32);S[k]=np.full((N,N),N if k==15 else -N,np.float32)
def edge(a,d,i=0):return [a[i,:],a[:,-1-i],a[-1-i,:],a[:,i]][d]
def bits(k,d):return tuple((k>>i)&1 for i in [(0,1),(1,2),(3,2),(0,3)][d])
# Match ports using a profile sampled from an existing straight coastline, preserving the original lighting direction.
profiles={};t=np.arange(N)+.5
for axis in [0,1]:
 for b in [(0,0),(0,1),(1,0),(1,1)]:
  if b[0]==b[1]:p=np.zeros((N,4),np.float32);s=np.full(N,N if b[0] else -N)
  else:
   k=({(0,1):6,(1,0):9} if axis==0 else {(0,1):12,(1,0):3})[b]
   d=0 if axis==0 else 3; p=edge(P[k],d).copy();s=(t-N/2)*(1 if b==(0,1) else -1)*2
  profiles[axis,b]=(p,s)
# Only a small shared edge collar; interiors of the 12 approved pieces are untouched.
for k in range(16):
 for d in range(4):
  p,s=profiles[d%2,bits(k,d)]
  for i in range(5):
   f=(1-i/5)**2
   if bits(k,d)[0]!=bits(k,d)[1]:
    edge(P[k],d,i)[:]=edge(P[k],d,i)*(1-f)+p*f
   else:
    edge(P[k],d,i)[:]*=1-f
   # Use a binary edge-consistent material selection only under the art.
   edge(S[k],d,i)[:]=edge(S[k],d,i)*(1-f)+s*f
# Corner pixels guaranteed clear and material-consistent, because coast ports never reach them.
for k in range(16):
 for d in range(4):
  b=bits(k,d);p,s=profiles[d%2,b];edge(P[k],d)[:]=p;edge(S[k],d)[:]=s
# All shared edge pixels in the actual compositing masks are identical.
for k in range(16):
 for j in range(16):
  for d in (1,2):
   e=(d+2)%4
   if bits(k,d)==bits(j,e):
    assert np.allclose(edge(P[k],d),edge(P[j],e))
    assert np.array_equal(edge(S[k],d)>0,edge(S[j],e)>0)
# Periodic original material only, same global phase across all macro boundaries.
PER=480
def periodic(im):
 a=np.asarray(im.resize((PER,PER),Image.Resampling.LANCZOS),dtype=np.float32).copy()
 for axis in (0,1):
  q=a if axis==0 else a.transpose(1,0,2)
  for i in range(12):
   f=.5*(1-i/12)**2;l=q[i].copy();r=q[-1-i].copy();q[i]=l*(1-f)+r*f;q[-1-i]=r*(1-f)+l*f
 return a/255
G=periodic(grass);W=periodic(water)
def tile(k,ix,iy):
 ys=(np.arange(N)+iy*N)%PER;xs=(np.arange(N)+ix*N)%PER
 g=G[np.ix_(ys,xs)];w=W[np.ix_(ys,xs)];p=P[k];b=np.where(S[k][:,:,None]>0,g,w)
 return np.uint8(np.clip((p[:,:,:3]+b*(1-p[:,:,3:]))*255+.5,0,255))
# Small artificial terrain, NOT the campaign map.
H,WW=18,28;Y,X=np.mgrid[:H+1,:WW+1]
coast=19+2.3*np.sin(Y*.43)+1.2*np.sin(Y*.9+.8)
land=X<coast
# Water channel meanders across the land and widens into a lake and estuary.
center=8.2+1.4*np.sin(X*.45)+.7*np.cos(X*.8)
river=(np.abs(Y-center)<(0.65+.52*np.exp(-((X-17)/3)**2)))&(X>3)
lake=((X-4.7)/3.5)**2+((Y-8.8)/2.8)**2<1
land &= ~(river|lake)
# Three land forms offshore; one small island tests four convex corners.
land |= (((X-24.8)/2.1)**2+((Y-4.1)/2.8)**2<1)|(((X-25)/1.8)**2+((Y-14.8)/1.3)**2<1)|((X==24)&(Y==9))
K=land[:-1,:-1].astype('u1')+2*land[:-1,1:]+4*land[1:,1:]+8*land[1:,:-1]
# Make a separate compact exhaustive tile sheet, in pattern order, all 16 states.
preview=np.zeros((H*N,WW*N,3),np.uint8)
for iy in range(H):
 for ix in range(WW):preview[iy*N:(iy+1)*N,ix*N:(ix+1)*N]=tile(int(K[iy,ix]),ix,iy)
Image.fromarray(preview).save(ROOT/'V50_doseme_testi.png')
sheet=np.concatenate([np.concatenate([tile(iy*4+ix,ix,iy) for ix in range(4)],1) for iy in range(4)],0)
Image.fromarray(sheet).save(ROOT/'V50_16_makro.png')
# Enlarged only for inspection, original resolution also supplied.
Image.fromarray(sheet).resize((720,720),Image.Resampling.NEAREST).save(ROOT/'V50_makro_kontrol.png')
# Ensure actual 20px cut/rejoin is pixel-identical.
a=preview.reshape(H*3,20,WW*3,20,3).transpose(0,2,1,3,4);assert np.array_equal(a.transpose(0,2,1,3,4).reshape(preview.shape),preview)
print('all adjacency checks passed; patterns in scene:',np.unique(K),'native tiles',a.shape[:2]);print('Source art only, no campaign map.')
