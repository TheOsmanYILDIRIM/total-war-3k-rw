from pathlib import Path
from PIL import Image
import numpy as np, json, sys
from scipy import ndimage as nd
ROOT=Path(__file__).resolve().parent; BASE=ROOT.parent
SRC=Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'16_lı Dağ ve Kaya Atlası.png'
source=Image.open(SRC).convert('RGBA'); a=np.array(source); W0,H0=source.size
# Source cells are 313/314 pixels, not the requested 512. Keep each whole mass.
parts=[]; touched=[]; removed=0
for j in range(4):
 for i in range(4):
  x0,x1=round(i*W0/4),round((i+1)*W0/4);y0,y1=round(j*H0/4),round((j+1)*H0/4)
  b=a[y0:y1,x0:x1].copy(); h,w=b.shape[:2];r,g,bl,al=b.transpose(2,0,1).astype(float)
  # Remove bright chroma-key fringe artifacts, only near the silhouette.
  edge=nd.distance_transform_edt(al>128)<5
  bad=edge & (al>0) & (((r>190)&(g>165)&(bl<65))|((r>180)&(g<65)&(bl<75)))
  removed+=int(bad.sum()); b[bad,3]=0
  # Several source objects touch a cell boundary. Feather only the cut edge.
  # No synthetic reconstruction of cliffs or foliage.
  f=np.ones((h,w)); hit=[]
  for side,vec in [('left',al[:,0]),('right',al[:,-1]),('top',al[0,:]),('bottom',al[-1,:])]:
   if (vec>24).any():
    hit.append(side)
    for d in range(7):
     t=(d/7)**.75
     if side=='left':f[:,d]*=t
     elif side=='right':f[:,-1-d]*=t
     elif side=='top':f[d,:]*=t
     else:f[-1-d,:]*=t
  b[:,:,3]=np.rint(b[:,:,3]*f).astype('u1');b[b[:,:,3]==0,:3]=0
  # Keep original proportions and directional lighting. Center on padded native tile canvas.
  p=Image.fromarray(b);p=p.crop(p.getbbox());parts.append(p);touched.append(hit)
# Match foliage against the accepted V51 atlas, not a generic green tint.
ref=np.array(Image.open(BASE/'V51_orman/orman_atlas_kompakt.png').convert('RGBA'),dtype=float)
r,g,b,a0=ref.transpose(2,0,1); fm=(a0>200)&(g-b>22)&(g>r*.95)
ref_q=np.percentile(ref[fm,:3],[10,50,90],axis=0)
old=np.array(Image.open(BASE/'V53_dag/dag_native_atlas.png').convert('RGBA'),dtype=float)
r,g,b,a0=old.transpose(2,0,1); fm=(a0>200)&(g-b>22)&(g>r*.95)
old_q=np.percentile(old[fm,:3],[10,50,90],axis=0)
def smooth(a):
 a=np.clip(a,0,1);return a*a*(3-2*a)
def foliage_weight(rgb):
 r,g,b=rgb.transpose(2,0,1)
 return smooth((g-b-12)/22)*smooth((.10*r+5-(r-g))/12)*smooth((165-r)/45)
def grade(p):
 b=np.asarray(p,dtype=float).copy(); rgb=b[:,:,:3]; w=foliage_weight(rgb)
 # Smooth, channelwise monotone mapping; conserve fine texture and rock geometry.
 f=np.empty_like(rgb)
 for k in range(3):
  q=old_q[:,k]; t=ref_q[:,k]; f[:,:,k]=np.interp(rgb[:,:,k],[0,*q,255],[0,*t,255])
 # Rock contrast/brightness: slightly warmer shadows, restrained pale highlights.
 rock=(rgb-118)*1.10+np.array([111,106,91]);
 b[:,:,:3]=np.clip(rock*(1-w[:,:,None])+f*w[:,:,None],0,255)
 return Image.fromarray(np.uint8(b+.5),'RGBA')
parts=[grade(p) for p in parts]
# Premultiplied resize in Pillow (RGBA uses premultiplied interpolation internally).
def sprite(idx,size):
 p=parts[idx]; limit=size-4; z=limit/max(p.size)
 p=p.resize((max(1,round(p.width*z)),max(1,round(p.height*z))),Image.Resampling.LANCZOS)
 canvas=Image.new('RGBA',(size,size));canvas.alpha_composite(p,((size-p.width)//2,(size-p.height)//2))
 # Erode the gray footprint, rather than feathering the whole mountain uniformly.
 q=np.array(canvas,dtype=float);rgb=q[:,:,:3];alpha=q[:,:,3]/255; r,g,b=rgb.transpose(2,0,1)
 dist=nd.distance_transform_edt(alpha>.23)
 yy,xx=np.mgrid[:size,:size]; rng=np.random.default_rng(3100+idx*103+size)
 noise=nd.gaussian_filter(rng.normal(size=(size,size)),sigma=2.2);noise/=max(noise.std(),1e-6)
 # Larger erosion on muted foothills; minimal erosion of bare cliff faces.
 rock=smooth((r-g-4)/12)*smooth((r-95)/50)*smooth((b-54)/45)
 width=(4.8+size/60*.85)*(1-.65*rock)
 edge=smooth((dist-(.75+.5*np.clip(noise,-1.5,1.5)))/width)
 q[:,:,3]=255*alpha*edge
 out=np.uint8(np.clip(q+.5,0,255));out[out[:,:,3]==0,:3]=0
 return Image.fromarray(out,'RGBA')
sizes=[40,60,80,100,120,140,160,180,200]
# Only models useful at larger scales receive extra variants; keep old sprites byte-identical.
extra={4:[140],5:[140,160],6:[140,160],7:[140,160,180],8:[140,160],9:[140,160],10:[140,160,180],11:[140,160,180,200],12:[140],13:[140,160],15:[140,160,180],0:[40],14:[40]}
models={(i,s):sprite(i,s) for i in range(16) for s in sorted(set([60,80,100,120]+extra.get(i,[])))}
# Compact atlas and exact model->20px mapping. Preserve transparent empty tiles as id 0.
tiles=[np.zeros((20,20,4),'u1')];lut={tiles[0].tobytes():0}; mapping={}
for (i,s),p in models.items():
 b=np.array(p); ids=[]
 for y in range(0,s,20):
  for x in range(0,s,20):
   t=b[y:y+20,x:x+20].copy();t[t[:,:,3]==0,:3]=0;k=t.tobytes()
   if k not in lut:lut[k]=len(tiles);tiles.append(t)
   ids.append(lut[k])
 n=s//20; rebuilt=np.concatenate([np.concatenate([tiles[t] for t in ids[y*n:(y+1)*n]],axis=1) for y in range(n)],axis=0)
 b[b[:,:,3]==0,:3]=0; assert np.array_equal(rebuilt,b)
 mapping[f'{i}:{s}']={'width':n,'height':n,'ids':ids}
cols=40; atlas=Image.new('RGBA',(cols*20,((len(tiles)+cols-1)//cols)*20))
for i,t in enumerate(tiles):atlas.paste(Image.fromarray(t),(i%cols*20,i//cols*20))
atlas.save(ROOT/'dag_native_atlas.png')
# Reuse exact approved V50 mask calculation (no modification to prior files).
c={'__file__':str(BASE/'V50_test/build_preview.py')};exec((BASE/'V50_test/build_preview.py').read_text().split('# Make a separate compact')[0],c)
water=np.block([[c['S'][int(c['K'][y,x])]<=0 for x in range(c['WW'])] for y in range(c['H'])]); safe=nd.distance_transform_edt(~water)>=3
base=Image.open(BASE/'V52_karisim/V52_karisik_harita.png').convert('RGBA'); W,H=base.size; assert safe.shape==(H,W)
# Curated macro formations for the test. Positions on the actual 20px engine grid.
# Positions are centers, adjusted only for whole-sprite fit; families remain geographically coherent.
clusters=[
 ('granite',[(140,100,4,80),(200,80,7,100),(260,100,5,100),(320,80,6,120),(380,120,7,100),(420,160,4,100),(360,160,6,100),(300,160,5,120),(240,140,4,100),(200,200,14,80),(300,220,14,80),(380,220,12,80),(460,220,14,60),(100,160,14,60)]),
 ('karst',[(900,80,0,100),(960,100,2,120),(1020,80,3,100),(1100,120,1,100),(920,160,1,100),(980,160,3,120),(1040,180,2,120),(1120,200,0,80),(860,220,0,60),(940,220,14,80),(1000,240,1,80),(1080,260,14,80),(980,300,0,60)]),
 ('peaks',[(580,720,8,100),(640,700,9,120),(700,680,11,120),(760,720,10,120),(820,760,11,120),(760,780,9,100),(700,780,10,120),(640,800,8,120),(560,840,14,80),(620,860,10,100),(700,860,11,120),(760,900,8,100),(840,860,14,80),(900,840,14,60),(700,960,14,80),(500,800,12,80)]),
 ('plateau',[(100,820,12,100),(160,820,13,120),(220,860,15,120),(180,900,14,80),(100,960,12,80),(260,940,15,100),(320,900,14,60)]),
 ('island',[(1460,220,3,100),(1500,280,1,80),(1420,280,0,80),(1480,340,14,60)])]
# Select only a few dominant formations; leave their neighbors and karst at prior scale.
changes={('granite',320,80):160,('granite',300,160):160,('granite',380,120):140,('granite',100,160):40,('peaks',700,680):200,('peaks',760,720):160,('peaks',820,760):160,('peaks',700,780):180,('peaks',700,860):160,('peaks',900,840):40,('plateau',160,820):160,('plateau',220,860):160,('plateau',320,900):40}
clusters=[(group,[(cx,cy,i,changes.get((group,cx,cy),s)) for cx,cy,i,s in items]) for group,items in clusters]
placements=[]; rejected=[]
for group,items in clusters:
 for cx,cy,i,s in items:
  p=models[i,s]; al=np.array(p)[:,:,3]>0
  options=sorted([(dx,dy) for dy in range(-40,41,20) for dx in range(-40,41,20)],key=lambda d:d[0]**2+d[1]**2)
  for dx,dy in options:
   x=round((cx-s/2)/20)*20+dx;y=round((cy-s/2)/20)*20+dy
   if x<0 or y<0 or x+s>W or y+s>H:continue
   if np.any(al&~safe[y:y+s,x:x+s]):continue
   placements.append({'family':group,'model':i,'size':s,'x':x,'y':y});break
  else:rejected.append((group,cx,cy,i,s))
# Painter order (north to south). Tile layer allocation only where opaque/partial tiles overlap.
placements.sort(key=lambda p:(p['y']+p['size']*.75,p['x']))
max_layer=np.full((H//20,W//20),-1,dtype=int); grids=[]; direct=base.copy(); overlay=Image.new('RGBA',base.size)
for p in placements:
 i,s,x,y=[p[k] for k in ('model','size','x','y')]; im=models[i,s];n=s//20; ids=np.array(mapping[f'{i}:{s}']['ids']).reshape(n,n); xx=x//20;yy=y//20; mask=ids>0
 layer=1+max_layer[yy:yy+n,xx:xx+n][mask].max();p['layer']=int(layer)
 while len(grids)<=layer:grids.append(np.zeros_like(max_layer))
 v=grids[layer][yy:yy+n,xx:xx+n];assert not np.any(v[mask]);v[mask]=ids[mask]; max_layer[yy:yy+n,xx:xx+n][mask]=layer
 direct.alpha_composite(im,(x,y));overlay.alpha_composite(im,(x,y))
# Independent native tile reconstruction using only atlas, ids, and layer order.
reconstructed=base.copy()
for grid in grids:
 layer=Image.new('RGBA',base.size)
 for y,x in zip(*np.nonzero(grid)):
  idx=int(grid[y,x]);tile=atlas.crop((idx%cols*20,idx//cols*20,idx%cols*20+20,idx//cols*20+20));layer.paste(tile,(x*20,y*20))
 reconstructed.alpha_composite(layer)
assert np.array_equal(np.asarray(direct),np.asarray(reconstructed))
spill=int(((np.array(overlay)[:,:,3]>0)&water).sum());assert spill==0
reconstructed.convert('RGB').save(ROOT/'V57_karma_harita.png')
# Same native scene in a tighter crop; no artificial upscaling.
reconstructed.crop((440,600,1000,1040)).convert('RGB').save(ROOT/'V57_dag_yakin.png')
# All 16 sprites on exact approved grass, at 80px, with no special changes to the base texture.
G=(c['G']*255+.5).astype('u1'); sheet=Image.fromarray(np.tile(G,(1,1,1))[:400,:400]).convert('RGBA')
for i in range(16):sheet.alpha_composite(models[i,80],(i%4*100+10,i//4*100+10))
sheet.convert('RGB').save(ROOT/'V57_16_model.png');sheet.resize((800,800),Image.Resampling.NEAREST).convert('RGB').save(ROOT/'V57_16_model_buyuk.png')
report={'foliage_reference_quantiles':ref_q.tolist(),'original_mountain_foliage_quantiles':old_q.tolist(),'source_px':list(source.size),'source_models':16,'sizes_px':sizes,'native_tile_px':20,'model_variants':len(models),'unique_tiles_including_empty':len(tiles),'placement_count':len(placements),'rejected':rejected,'layers':len(grids),'water_overlap_px':spill,'native_roundtrip_exact':True,'source_edge_feather_cells':touched,'chroma_fringe_pixels_removed':removed,'preview_px':[W,H]}
(ROOT/'dag_esleme.json').write_text(json.dumps({'columns':cols,'tile_px':20,'tile_ids':'zero-based, 0 transparent','models':mapping,'placements':placements,'preview_layers':[g.tolist() for g in grids]},indent=2))
(ROOT/'report.json').write_text(json.dumps(report,indent=2));print(report)
# Flatten only the mountain overlay, not approved grass/forest/water. This is a
# one-layer pilot alternative, not the final whole-map allocation strategy.
flat=np.array(overlay); flat[flat[:,:,3]==0,:3]=0
ft=[np.zeros((20,20,4),'u1')];flut={ft[0].tobytes():0};fg=np.zeros((H//20,W//20),'i4')
for yy in range(H//20):
 for xx in range(W//20):
  t=flat[yy*20:(yy+1)*20,xx*20:(xx+1)*20].copy();k=t.tobytes()
  if k not in flut:flut[k]=len(ft);ft.append(t)
  fg[yy,xx]=flut[k]
fa=Image.new('RGBA',(cols*20,((len(ft)+cols-1)//cols)*20))
for i,t in enumerate(ft):fa.paste(Image.fromarray(t),(i%cols*20,i//cols*20))
fr=Image.new('RGBA',base.size)
for yy,xx in zip(*np.nonzero(fg)):
 i=int(fg[yy,xx]);fr.paste(fa.crop((i%cols*20,i//cols*20,i%cols*20+20,i//cols*20+20)),(xx*20,yy*20))
assert np.array_equal(np.array(fr),flat)
fa.save(ROOT/'dag_tek_katman_atlas.png');(ROOT/'dag_tek_katman_esleme.json').write_text(json.dumps({'columns':cols,'tile_px':20,'ids':fg.tolist()},indent=2))
flat_scene=base.copy();flat_scene.alpha_composite(fr);delta=np.abs(np.asarray(flat_scene).astype(int)-np.asarray(direct).astype(int))
report.update({'pilot_flattened_tiles_including_empty':len(ft),'pilot_flattened_layers':1,'pilot_flattened_roundtrip_exact':True,'flat_vs_layered_rgb_max_difference':int(delta[:,:,:3].max()),'flat_vs_layered_rgb_mean_difference':float(delta[:,:,:3].mean())})
(ROOT/'report.json').write_text(json.dumps(report,indent=2));print(report)
