from pathlib import Path
from PIL import Image
from scipy import ndimage as nd
import numpy as np, json
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
# Reuse the V50 exact test ground and its original coast geometry.
c={'__file__':str(BASE/'V50_test/build_preview.py')}
exec((BASE/'V50_test/build_preview.py').read_text().split('# Make a separate compact')[0],c)
# Reuse the exact V51 source sprite preparation, phases and painter order.
f={'__file__':str(BASE/'V51_orman/build_forest.py')}
import sys
old=sys.argv;sys.argv=[str(BASE/'V51_orman/build_forest.py')]
exec((BASE/'V51_orman/build_forest.py').read_text().split('# Atlas layout:')[0],f)
sys.argv=old
orig_sample=f['sample'];levels=np.array([0,.28,.55,1.0]);N=60;H=c['H'];W=c['WW'];X=c['X'];Y=c['Y'];land=c['land']
def sample(k,x,y):
 if isinstance(k,int):return orig_sample(k,x,y)
 u=np.clip((x-f['PAD'])/(N-2*f['PAD']),0,1);v=np.clip((y-f['PAD'])/(N-2*f['PAD']),0,1)
 a,b,d,e=levels[list(k)];return (1-u)*(1-v)*a+u*(1-v)*b+u*v*d+(1-u)*v*e
f['sample']=sample
# Irregular large woodland masses, with natural meadows and some satellite stands.
# Density is assigned to shared vertices, never separately per tile.
q1=1-np.sqrt(((X-6.0)/7.3)**2+((Y-2.5)/4.4)**2)+.10*np.sin(X*1.0+Y*.9)+.07*np.cos(Y*1.9)
q2=1-np.sqrt(((X-11.5)/6.5)**2+((Y-14.8)/5.3)**2)+.13*np.sin(X*.85-Y*.8)+.06*np.cos(Y*2)
q3=1-np.sqrt(((X-16.5)/3.3)**2+((Y-3.6)/3.6)**2)
q4=1-np.sqrt(((X-2.5)/2.8)**2+((Y-14.0)/3.0)**2)
q=np.maximum.reduce([q1,q2,q3,q4]);q-=.65*np.exp(-((X-7.8)**2+(Y-2.5)**2)/2.1)
# Buffer whole crowns from the coast. No clipped trees, no water overlay.
clear=nd.distance_transform_edt(land);allow=land&(clear>=1.5)
D=np.digitize(q,[-.08,.18,.43]).astype('u1');D[~allow]=0
B=(q>=.18).astype('u1')*3;B[~allow]=0
base=Image.open(BASE/'V50_test/V50_doseme_testi.png').convert('RGBA');assert base.size==(W*N,H*N)
# Confirm existing dense and empty binary macros are unchanged by the new renderer.
atlas=Image.open(BASE/'V51_orman/orman_atlas_20px.png').convert('RGBA')
for k in range(16):
 for y in range(4):
  for x in range(4):
   a=tuple(3*((k>>i)&1) for i in range(4));m=f['render'](a,x,y);xx=(k%4*4+x)*N;yy=(k//4*4+y)*N
   assert m.tobytes()==atlas.crop((xx,yy,xx+N,yy+N)).tobytes(),(k,x,y)
# Render from finite reusable macro keys: corner density levels and 4x4 phase.
def scene(d):
 out=base.copy();ov=Image.new('RGBA',base.size);cache={};keys={};checks=0
 for y in range(H):
  for x in range(W):
   a=tuple(int(v) for v in (d[y,x],d[y,x+1],d[y+1,x+1],d[y+1,x]));key=(a,x%4,y%4);keys[x,y]=key
   if key not in cache:cache[key]=f['render'](a,x%4,y%4,2)
   m=cache[key].crop((2,2,62,62));ov.paste(m,(x*N,y*N))
 for (x,y),key in keys.items():
  a=np.array(cache[key]);
  if x+1<W:assert np.array_equal(a[:,-4:],np.array(cache[keys[x+1,y]])[:,:4]);checks+=1
  if y+1<H:assert np.array_equal(a[-4:,:],np.array(cache[keys[x,y+1]])[:4,:]);checks+=1
 out.alpha_composite(ov)
 # All occupied pixels must lie on the land side of the original V50 coast mask.
 alpha=np.asarray(ov)[:,:,3];water=np.block([[c['S'][int(c['K'][y,x])]<=0 for x in range(W)] for y in range(H)])
 spill=int(((alpha>0)&water).sum());assert spill==0,spill
 return out.convert('RGB'),cache,checks,ov
before,_,_,_=scene(B);after,cache,checks,ov=scene(D)
after.save(ROOT/'V52_karisik_harita.png');before.save(ROOT/'V52_sert_gecis.png')
# Same camera, native resolution comparison of a representative edge.
box=(40,0,920,480);comp=Image.new('RGB',(880,960));comp.paste(before.crop(box),(0,0));comp.paste(after.crop(box),(0,480));comp.save(ROOT/'V52_karsilastirma.png')
# Export used forest macros only, preserving exact native tile data.
unique={};mapping={};tiles=[]
for key,h in cache.items():
 m=np.asarray(h.crop((2,2,62,62)));ids=[]
 for y in range(3):
  for x in range(3):
   t=m[y*20:y*20+20,x*20:x*20+20];b=t.tobytes()
   if b not in unique:unique[b]=len(tiles);tiles.append(t.copy())
   ids.append(unique[b])
 reconstructed=np.concatenate([np.concatenate([tiles[i] for i in ids[y:y+3]],axis=1) for y in (0,3,6)],axis=0);assert np.array_equal(m,reconstructed)
 mapping[':'.join(map(str,(*key[0],key[1],key[2])))]=ids
cols=40;native=Image.new('RGBA',(cols*20,((len(tiles)+cols-1)//cols)*20))
for i,t in enumerate(tiles):native.paste(Image.fromarray(t),(i%cols*20,i//cols*20))
native.save(ROOT/'V52_orman_gecis_atlasi.png');(ROOT/'V52_esleme.json').write_text(json.dumps({'levels':levels.tolist(),'key':'NW:NE:SE:SW:phaseX:phaseY','ids':'zero based, row major','columns':cols,'macros':mapping},indent=2))
print({'macros':len(cache),'unique_tiles':len(tiles),'checks':checks,'old_macros_exact':256,'water_overlap':0,'size':after.size,'levels':np.bincount(D.ravel()).tolist()})
