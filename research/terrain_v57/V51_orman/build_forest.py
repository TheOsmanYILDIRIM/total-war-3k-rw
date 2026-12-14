from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage as nd
import numpy as np, zipfile, io, json, sys
ROOT=Path(__file__).resolve().parent
SRC=Path(sys.argv[1]) if len(sys.argv)>1 else (ROOT/'forest_source.png' if (ROOT/'forest_source.png').exists() else ROOT.parent/'Orman Tepesi Sprite Atlası.png')
GRASS=Path(sys.argv[2]) if len(sys.argv)>2 else (ROOT/'grass_source.png' if (ROOT/'grass_source.png').exists() else ROOT.parent/'V48_coast.zip')
N=60; PH=4; PERIOD=N*PH; STEP=10; PAD=17
im=Image.open(SRC).convert('RGBA'); A=np.asarray(im,dtype=np.float32)/255
# Keep source foliage and its original lighting. Remove the neutral opaque ground footprint.
r,g,b,a=A.transpose(2,0,1); core=(a>.36)&(g-b>.085)&(g>r*.95)
core=nd.binary_fill_holes(nd.binary_closing(core,iterations=3))
lab,num=nd.label(core); sizes=np.bincount(lab.ravel()); good=(sizes>=600);good[0]=False;core=good[lab]
# Close foliage pinholes, softly retain the original alpha on the silhouette.
soft=nd.gaussian_filter(nd.binary_dilation(core,iterations=2).astype(np.float32),1.4)
A[:,:,3]*=soft
# Use the original full groups as well as the individual sparse crowns.
parts=[]
for iy in range(4):
 for ix in range(4):
  x0=round(ix*im.width/4);x1=round((ix+1)*im.width/4);y0=round(iy*im.height/4);y1=round((iy+1)*im.height/4)
  q=np.uint8(np.clip(A[y0:y1,x0:x1]*255+.5,0,255));s=Image.fromarray(q);box=s.getbbox();parts.append(s.crop(box))
def scaled(s,size):
 return s.resize((max(1,round(s.width*size/max(s.size))),max(1,round(s.height*size/max(s.size)))),Image.Resampling.LANCZOS)
# Stable periodic lattice: phase diversity without uncontrolled atlas growth.
rng=np.random.default_rng(18451); points={}; crowns={}; edgeparts=[]
for idx in range(8):
 q=np.array(parts[idx]); l,n=nd.label(q[:,:,3]>100); count=np.bincount(l.ravel()); count[0]=0
 for c in np.argsort(count)[-3:]:
  if count[c]<500:continue
  m=nd.binary_dilation(l==c,iterations=4); a=q.copy();a[:,:,3]*=m; imc=Image.fromarray(a);edgeparts.append(imc.crop(imc.getbbox()))
for j in range(PERIOD//STEP):
 for i in range(PERIOD//STEP):
  # Large original cluster silhouettes. No painted or generated canopy texture.
  idx=int(rng.choice([9,10,11,12,13,14,15,15])); size=int(rng.integers(25,30)); s=scaled(parts[idx],size)
  points[i,j]=(int(rng.integers(-3,4)),int(rng.integers(-3,4)),float(rng.uniform(.12,.88)),s,scaled(edgeparts[int(rng.integers(len(edgeparts)))],int(rng.integers(12,22))))
for j in range(PERIOD//STEP):
 for i in range(PERIOD//STEP):
  if rng.random()<.48:
   crowns[i,j]=(int(rng.integers(-4,5)),int(rng.integers(-4,5)),float(rng.uniform(.28,.9)),scaled(edgeparts[int(rng.integers(len(edgeparts)))],int(rng.integers(13,24))))
def sample(k,x,y):
 # The 17 px shared collar exceeds the largest 15 px sprite half extent + test halo.
 u=np.clip((x-PAD)/(N-2*PAD),0,1);v=np.clip((y-PAD)/(N-2*PAD),0,1)
 return (1-u)*(1-v)*(k&1)+u*(1-v)*((k>>1)&1)+u*v*((k>>2)&1)+(1-u)*v*((k>>3)&1)
def candidates(ox,oy):
 p=[]
 for j in range((oy-20)//STEP,(oy+N+20)//STEP+1):
  for i in range((ox-20)//STEP,(ox+N+20)//STEP+1):
   dx,dy,t,s,edge=points[i%(PERIOD//STEP),j%(PERIOD//STEP)];x=i*STEP+5+dx;y=j*STEP+5+dy
   p.append((0,y,x,t,s,edge))
   c=crowns.get((i%(PERIOD//STEP),j%(PERIOD//STEP)))
   if c:
    dx,dy,t,s=c; p.append((1,j*STEP+5+dy,i*STEP+5+dx,t,s,s))
 return sorted(p,key=lambda p:(p[0],p[1],p[2]))
def render(k,ix,iy,halo=0):
 ox=ix*N;oy=iy*N;out=Image.new('RGBA',(N+2*halo,N+2*halo))
 for layer,y,x,t,s,edge in candidates(ox,oy):
  d=sample(k,x-ox,y-oy)
  if d<t:continue
  if d<.8:s=edge
  out.alpha_composite(s,(x-ox-s.width//2+halo,y-oy-s.height//2+halo))
 return out
# Source grass exactly as used by V50, for the preview only; output forest is transparent.
if GRASS.suffix.lower()=='.zip':
 with zipfile.ZipFile(GRASS) as z:
  g=Image.open(io.BytesIO(z.read(next(n for n in z.namelist() if n.startswith('Dikişsiz Mottolu'))))).convert('RGB')
else:g=Image.open(GRASS).convert('RGB')
G=np.array(g.resize((480,480),Image.Resampling.LANCZOS),dtype=np.float32)
for axis in (0,1):
 q=G if axis==0 else G.transpose(1,0,2)
 for i in range(12):
  f=.5*(1-i/12)**2;l=q[i].copy();r=q[-1-i].copy();q[i]=l*(1-f)+r*f;q[-1-i]=r*(1-f)+l*f
G=np.uint8(G+.5)
def grass(ix,iy):return Image.fromarray(G[np.ix_((np.arange(N)+iy*N)%480,(np.arange(N)+ix*N)%480)]).convert('RGBA')
# Atlas layout: pattern blocks (4x4); each block has the 4x4 spatial phases.
atlas=Image.new('RGBA',(N*PH*4,N*PH*4)); macros={}; halos={};coverage=[]
for k in range(16):
 for iy in range(PH):
  for ix in range(PH):
   h=render(k,ix,iy,2);m=h.crop((2,2,62,62));macros[k,ix,iy]=m;halos[k,ix,iy]=np.array(h);atlas.paste(m,((k%4*PH+ix)*N,(k//4*PH+iy)*N))
   if k==15:coverage.append(float((np.array(m)[:,:,3]>=128).mean()))
# Two independently rendered adjacent macros overlap by 4 pixels in validation.
# Compare the actual RGBA overlap; do not force equal adjacent pixel rows or smear seams.
checks=0
for (k,ix,iy),h in halos.items():
 for j in range(16):
  if ((k>>1)&1)==(j&1) and ((k>>2)&1)==((j>>3)&1):
   assert np.array_equal(h[:,-4:],halos[j,(ix+1)%PH,iy][:,:4]),('east',k,j,ix,iy);checks+=1
  if ((k>>3)&1)==(j&1) and ((k>>2)&1)==((j>>1)&1):
   assert np.array_equal(h[-4:,:],halos[j,ix,(iy+1)%PH][:4,:]),('south',k,j,ix,iy);checks+=1
atlas.save(ROOT/'orman_atlas_20px.png')
# Native 16-state reference (with grass) and transparent sample variants.
sheet=Image.new('RGBA',(240,240));transparent=Image.new('RGBA',(240,240))
for k in range(16):
 ix=k%4;iy=k//4;m=macros[k,ix,iy];t=grass(ix,iy);t.alpha_composite(m);sheet.paste(t,(ix*N,iy*N));transparent.paste(m,(ix*N,iy*N))
sheet.convert('RGB').save(ROOT/'orman_16_gecis.png');transparent.save(ROOT/'orman_16_seffaf.png')
# Representative forest mass with irregular edges, openings, isolated stands, narrow links.
H,W=14,22;Y,X=np.mgrid[:H+1,:W+1];
f=((X-6)/5.5)**2+((Y-6)/4.7)**2 < 1+.20*np.sin(X*1.2+Y*.7)+.12*np.cos(Y*1.4)
f|=(((X-15)/5.0)**2+((Y-8.5)/4.6)**2<1+.20*np.sin(Y*1.2))
f|=((abs(Y-6.8-.6*np.sin(X))<.8)&(X>8)&(X<14))
f&=~(((X-6)/1.5)**2+((Y-6)/1.5)**2<1)
f|=((X==19)&(Y==2))|((X==2)&(Y==12))
ks=f[:-1,:-1].astype('u1')+2*f[:-1,1:]+4*f[1:,1:]+8*f[1:,:-1]
preview=Image.new('RGBA',(W*N,H*N))
for y in range(H):
 for x in range(W):
  t=grass(x,y);t.alpha_composite(macros[int(ks[y,x]),x%PH,y%PH]);preview.paste(t,(x*N,y*N))
preview.convert('RGB').save(ROOT/'orman_test.png')
# Native tile exact roundtrip.
aa=np.array(atlas); hh,ww=aa.shape[:2];tiles=aa.reshape(hh//20,20,ww//20,20,4).transpose(0,2,1,3,4);assert np.array_equal(tiles.transpose(0,2,1,3,4).reshape(aa.shape),aa)
report={'tile_px':20,'macro_px':60,'pattern_count':16,'phases_per_pattern':16,'macros':256,'atlas_px':[ww,hh],'tile_slots':hh*ww//400,'unique_rgba_tiles':len(set(t.tobytes() for t in tiles.reshape(-1,20,20,4))),'compatible_overlap_tests':checks,'min_full_canopy_alpha128':min(coverage),'mean_full_canopy_alpha128':float(np.mean(coverage)),'preview_px':list(preview.size),'source':'original forest atlas, no recoloring or generated foliage'}
(ROOT/'report.json').write_text(json.dumps(report,indent=2));print(report)

# Compact native tile dictionary and exact macro-to-tile mapping (zero-based ids).
lookup={}; unique=[]; mappings={}
for (k,ix,iy),m in macros.items():
 ar=np.array(m); ids=[]
 for yy in range(3):
  row=[]
  for xx in range(3):
   t=ar[yy*20:yy*20+20,xx*20:xx*20+20].copy(); key=t.tobytes()
   if key not in lookup:lookup[key]=len(unique);unique.append(t)
   row.append(lookup[key])
  ids.append(row)
 mappings[f'{k}:{ix}:{iy}']=ids
 assert np.array_equal(ar,np.concatenate([np.concatenate([unique[i] for i in row],axis=1) for row in ids],axis=0))
cols=40; rows=(len(unique)+cols-1)//cols; compact=Image.new('RGBA',(cols*20,rows*20))
for i,t in enumerate(unique):compact.paste(Image.fromarray(t),(i%cols*20,i//cols*20))
compact.save(ROOT/'orman_atlas_kompakt.png')
(ROOT/'orman_makro_esleme.json').write_text(json.dumps({'tile_px':20,'macro_px':60,'phase_period_macros':PH,'corner_bits':{'NW':1,'NE':2,'SE':4,'SW':8},'key':'mask:macro_x_mod_4:macro_y_mod_4','tile_ids':'zero-based; add firstgid for TMX','columns':cols,'tile_count':len(unique),'macros':mappings},indent=2))
