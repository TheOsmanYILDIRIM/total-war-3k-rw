# Han Lv4 preview. Source ZIPs are preserved externally; no game asset writes.
# Usage: python han_lv4_review.py --sources /path/to/zip-directory --out /path/to/review
import argparse, tempfile, zipfile, hashlib
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sources',type=Path,required=True)
parser.add_argument('--out',type=Path,required=True)
args=parser.parse_args();OUT=args.out.resolve();OUT.mkdir(parents=True,exist_ok=True)
workspace=tempfile.TemporaryDirectory(prefix='han_lv4_');ROOT=Path(workspace.name)
keys=['Defenses','Integration','granary','home_a','home_b','landmarks','market','thatch_a','thatch_b','workshop']
archives=[next(args.sources.glob('TW3K_Han_'+key+'_*.zip')) for key in keys]+[next(args.sources.glob('TW3K_Atlas01_06_Zemin_V3.zip'))]
for path in archives:
 with zipfile.ZipFile(path) as z:z.extractall(ROOT/path.stem)
with zipfile.ZipFile(next(ROOT.glob('TW3K_Han_Defenses*/defense/Han_Wall_Continuous_V2_sources.zip'))) as z:z.extractall(ROOT/'wall')

"""Lv4-only extraction of research/settlement_plan_han.py, blob 22e3a775e0e87001368a19daebc7fcdbbc465e38. Random call order preserved."""
import math, random, json
from shapely.geometry import Polygon, box, LineString, Point
from shapely.affinity import rotate
from shapely.ops import unary_union
from pathlib import Path

def make_plan():
 i=lv=4;name='Büyük kasaba';w,h,target=232,174,37
 r=random.Random(8017+i*171);roads=[];buildings=[];occupied=[];courts=[];gates=[];towers=[]
 x=w/2;y=h/2;extent=box(-x,-y,x,y)
 def road(p,width,kind='lane'):roads.append(dict(points=p,width=width,kind=kind))
 a=x*.73;b=y*.76;skew=r.uniform(-.10,.10);l=-a;rr=a;top=-b;bot=b
 pts=[(l+7,top+4),(rr-10,top-3),(rr+3,bot*.36),(rr-7,bot),(l-5,bot-6),(l-3,top*.20)]
 core=Polygon(pts);ax=-a*.16;ay=b*.14
 road([(ax,-y),(ax,y)],6,'main');road([(-x,ay),(x,ay)],6,'main')
 road([(l+12,ay),(l+12,-b*.45),(ax,-b*.45)],4.5)
 road([(ax,b*.56),(a*.49,b*.56),(a*.49,ay)],4.5)
 road([(ax,b*.91),(ax+12,b+12),(ax+27,y*.94)],4)
 road([(a*.98,ay),(a+12,ay-14),(x*.96,ay-18)],4)
 rp=unary_union([LineString(q['points']).buffer(q['width']/2,cap_style=2,join_style=2) for q in roads]);forbidden=rp.buffer(.8)
 wb=core.boundary.buffer(3.2/2,join_style=2);wall=wb.difference(rp.buffer(1));forbidden=forbidden.union(wb.buffer(3.0))
 for q in roads:
  cross=LineString(q['points']).intersection(core.boundary)
  for g in getattr(cross,'geoms',[cross]):
   if g.geom_type=='Point':
    if any(math.hypot(g.x-t['x'],g.y-t['y'])<max(q['width'],t['width'])+2 for t in gates):continue
    angle=0 if min(abs(g.y-bot),abs(g.y-top))<min(abs(g.x-l),abs(g.x-rr)) else 90
    gates.append(dict(x=g.x,y=g.y,width=q['width'],angle=angle))
 for px,py in list(core.exterior.coords)[:-1]:towers.append(dict(x=px,y=py,w=8,h=8))
 def geom(x,y,bw,bh,ang=0):return rotate(box(x-bw/2,y-bh/2,x+bw/2,y+bh/2),ang,origin=(x,y))
 def add(kind,x,y,bw,bh,ang=0,zone=None,compound=False):
  p=geom(x,y,bw,bh,ang)
  if not extent.buffer(-1).covers(p) or forbidden.intersects(p) or any(p.buffer(.65).intersects(q) for q in occupied):return False
  if zone is not None and not zone.covers(p):return False
  buildings.append(dict(kind=kind,x=round(x,3),y=round(y,3),w=bw,h=bh,angle=ang,polygon=list(p.exterior.coords),outside=not core.covers(p)))
  occupied.append(p);return True
 def landmark(kind,px,py,bw,bh,zone=None):
  offsets=[(0,0)]+[(rad*math.cos(t*math.pi/4),rad*math.sin(t*math.pi/4)) for rad in range(4,65,4) for t in range(8)]
  for dx,dy in offsets:
   if add(kind,px+dx,py+dy,bw,bh,0,zone):return True
  return False
 inner=core.buffer(-4);outer=extent.difference(core.buffer(4))
 def compound(cx,cy,bw,bh,kind,zone,ang=0):
  p=geom(cx,cy,bw,bh,ang)
  if not zone.covers(p) or forbidden.intersects(p) or any(p.buffer(.6).intersects(q) for q in occupied):return False
  local=[(0,-bh*.31,bw*.85,bh*.25),(-bw*.34,bh*.12,bw*.22,bh*.45),(bw*.34,bh*.12,bw*.22,bh*.45)]
  for dx,dy,ww,hh in local:
   ar=math.radians(ang);xx=cx+dx*math.cos(ar)-dy*math.sin(ar);yy=cy+dx*math.sin(ar)+dy*math.cos(ar)
   add(kind,xx,yy,ww,hh,ang,zone)
  occupied.append(p);courts.append(p);return True
 landmark('granary',-x*.34,-y*.25,15,9,inner);landmark('market',x*.18,y*.32,20,12,inner);landmark('admin',a*.27,-b*.18,23,14,inner)
 landmark('workshop',a+9,ay+17,13,10,outer);landmark('market',ax+18,b+10,20,11,outer)
 for k in range(6):
  zone=inner if k%4!=3 else outer
  for _ in range(180):
   xx=r.uniform(-x,x);yy=r.uniform(-y,y)
   if compound(xx,yy,r.uniform(18,25),r.uniform(16,21),'home',zone,r.choice([0,0,0,90])):break
 out_target=round(target*.24)
 def fill(zone,n,out=False):
  for _ in range(12000):
   if (sum(b['outside'] for b in buildings) if out else sum(not b['outside'] for b in buildings))>=n:break
   xx=r.uniform(-x,x);yy=r.uniform(-y,y);pt=Point(xx,yy)
   if not zone.covers(pt):continue
   d=rp.distance(pt)
   if out and (d>22 or (d>12 and r.random()<.65)):continue
   if not out and d>22 and r.random()<.65:continue
   ang=r.choice([-17,-10,-5,0,5,12,18]) if out else r.choice([0,0,0,0,90,90,5,-5])
   kind='thatch' if r.random()<(max(.04,.83-lv*.14) if not out else .46) else 'home'
   bw,bh=r.choice([(13,9),(14,10),(15,10),(16,11),(12,9)])
   add(kind,xx,yy,bw,bh,ang,zone)
 fill(outer,out_target,True);fill(inner,target-out_target)
 if len(buildings)<target:fill(outer,target-sum(not b['outside'] for b in buildings),True)
 if len(buildings)<target:fill(inner,target-sum(b['outside'] for b in buildings))
 assert (len(buildings),sum(b['outside'] for b in buildings),len(gates),len(towers))==(37,9,4,6)
 bp=[Polygon(b['polygon']) for b in buildings];assert all(not a.intersects(b) for k,a in enumerate(bp) for b in bp[k+1:]);assert all(not forbidden.intersects(a) for a in bp)
 return dict(width=w,height=h,core=core,extent=extent,roads=roads,road_geometry=rp,buildings=buildings,towers=towers,gates=gates,courts=courts,wall=wall)

from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np, json,zipfile,cv2

DIRECTIONS=['front','right','rear','left']
def folder(key):return next(ROOT.glob(f'TW3K_Han_{key}_Sources*'))
def clean(f):
 im=Image.open(f).convert('RGBA');a=np.array(im);n,l,stats,_=cv2.connectedComponentsWithStats((a[:,:,3]>12).astype('uint8'),8);keep=np.zeros(n,bool);keep[1:]=stats[1:,cv2.CC_STAT_AREA]>=max(3,int(a.shape[0]*a.shape[1]*.000025));a[~keep[l],3]=0;a[a[:,:,3]==0,:3]=0;im=Image.fromarray(a);return im.crop(im.getbbox())
def all_assets():
 for k in ['thatch_a','thatch_b','home_a','home_b','granary','market','workshop']:
  p=folder(k);ref=next((p/'reference').glob('*.png'));dest=(p/'usable'/k) if (p/'usable').exists() else p/'git'/k;meta=json.loads((dest/'camera.json' if (dest/'camera.json').exists() else p/'reference'/'camera.json').read_text());yield k,ref,meta,[(s,dest/(s+'.png')) for s in DIRECTIONS]
 p=folder('landmarks');names=['admin','barracks','ritual','palace'];ref=p/'reference/atlas.png';m=[json.loads((p/'git'/n/'camera.json').read_text()) for n in names];yield 'landmarks',ref,{'models':[q['models'][0] for q in m],'cell_size':m[0]['cell_size'],'pixels_per_model_unit':m[0]['pixels_per_model_unit']},[(n,p/'git'/n/'front.png') for n in names]
 p=folder('Defenses') if False else next(ROOT.glob('TW3K_Han_Defenses*'))
 for index,k in [(12,'straight'),(13,'corner'),(14,'gates')]:
  z=next((p/'defense').glob(f'Han_{index}_*sprites.zip'));dest=ROOT/k;dest.mkdir(exist_ok=True);zipfile.ZipFile(z).extractall(dest);m=json.loads((dest/'camera.json').read_text());names=m.get('cell_order') or [q['name'] for q in m['models']];yield k,next((p/'defense').glob(f'Han_{index}_*Grid_Ref.png')),m,[(n,dest/(n+'.png')) for n in names]
def audit():
 records=[];panels=[]
 for k,rf,meta,items in all_assets():
  ref=Image.open(rf).convert('RGB');cw,ch=meta['cell_size'];assert ref.width==cw*2 and ref.height==ch*2,(k,ref.size,cw,ch)
  for i,(name,f) in enumerate(items):
   cell=ref.crop(((i%2)*cw,(i//2)*ch,(i%2+1)*cw,(i//2+1)*ch));a=np.array(cell,dtype=np.int16);# colored geometry, omit achromatic cast shadow
   chroma=a.max(2)-a.min(2);mask=(chroma>32)&(a.max(2)>75); yy,xx=np.where(mask)
   if 'bounds_before_crop' in meta:
    b=meta['bounds_before_crop'][i];c=meta['crop'];bb=[b[0]-c[0],b[1]-c[1],b[2]-c[0],b[3]-c[1]]
   else:bb=[int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)]
   im=clean(f);rw,rh=bb[2]-bb[0],bb[3]-bb[1];ratio=(im.height/im.width)/(rh/rw);error=100*(ratio-1);status='review' if abs(error)>15 else 'within_bbox_tolerance';rec=dict(group=k,view=name,source=str(f.relative_to(ROOT)),sprite_size=list(im.size),reference_bbox=bb,reference_units=[rw/meta['pixels_per_model_unit'],rh/meta['pixels_per_model_unit']],height_width_error_pct=round(error,2),bbox_status=status,lighting='unverified_baked',camera='silhouette_only_not_verified');records.append(rec)
   # identical projected width normalization for side by side comparison
   panel=Image.new('RGB',(370,205),(191,193,194));d=ImageDraw.Draw(panel);d.text((5,3),f'{k} / {name}  {error:+.0f}%',fill=(160,30,20) if status=='review' else (24,44,30));refcrop=cell.crop(tuple(bb));refcrop.thumbnail((174,165));panel.paste(refcrop,(5+(174-refcrop.width)//2,26+(165-refcrop.height)//2));sprite=im.copy();sprite.thumbnail((174,165));panel.paste(sprite,(190+(174-sprite.width)//2,26+(165-sprite.height)//2),sprite);panels.append(panel)
 assert len(records)==44,len(records);(OUT/'sprite_audit.json').write_text(json.dumps(records,indent=2));
 for page in range(3):
  batch=panels[page*16:(page+1)*16];sheet=Image.new('RGB',(1480,205*((len(batch)+3)//4)),(191,193,194))
  for i,p in enumerate(batch):sheet.paste(p,((i%4)*370,(i//4)*205))
  sheet.save(OUT/f'audit_{page+1}.jpg',quality=94)
 print('review',[(r['group'],r['view'],r['height_width_error_pct']) for r in records if r['bbox_status']=='review']);return records

audit()
"""Offline review render. No live mod assets are changed. Python + Pillow + OpenCV + Shapely."""
import math,json,random
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from scipy.ndimage import distance_transform_edt,gaussian_filter
from shapely.geometry import Polygon,Point,LineString
from shapely.ops import unary_union
def compact_plan(old):
 from shapely.affinity import scale as scale_geometry
 from collections import Counter
 core=scale_geometry(old['core'],xfact=.70,yfact=.60,origin=(0,0)); extent=box(-88,-57,88,57)
 ax=old['roads'][0]['points'][0][0]*.70; ay=0.0
 roads=[]
 def road(points,width,kind='lane'):roads.append(dict(points=points,width=width,kind=kind))
 road([(ax,-57),(ax,57)],5.5,'main');road([(-88,ay),(88,ay)],5.5,'main')
 for y in (-20,18):
  ln=core.buffer(-5.5).intersection(LineString([(-100,y),(100,y)]));x0,_,x1,_=ln.bounds
  road([(x0,y),(x1,y)],2.8)
 rp=unary_union([LineString(q['points']).buffer(q['width']/2,cap_style=2,join_style=2) for q in roads]);wb=core.boundary.buffer(2.4,join_style=2)
 gates=[]
 for q in roads[:2]:
  for g in LineString(q['points']).intersection(core.boundary).geoms:gates.append(dict(x=g.x,y=g.y,width=q['width'],angle=0 if q is roads[0] else 90))
 towers=[dict(x=x,y=y,w=8,h=8) for x,y in list(core.exterior.coords)[:-1]]
 obstacles=unary_union([wb.buffer(2),rp.buffer(.55),*[box(t['x']-4.6,t['y']-4.6,t['x']+4.6,t['y']+4.6) for t in towers]])
 buildings=[]; occupied=[]; rng=random.Random(412)
 def add(kind,x,y,w,h,angle,zone):
  p=rotate(box(x-w/2,y-h/2,x+w/2,y+h/2),angle,origin=(x,y))
  if not zone.covers(p) or obstacles.intersects(p) or any(p.buffer(.85).intersects(o) for o in occupied):return False
  buildings.append(dict(kind=kind,x=x,y=y,w=w,h=h,angle=angle,polygon=list(p.exterior.coords),outside=not core.covers(p)));occupied.append(p);return True
 inner=core.buffer(-4.8);outer=extent.buffer(-1).difference(core.buffer(5))
 rows=[(-27,'left',['home','home','thatch','home']),(-27,'right',['home','home','home','thatch']),(-10,'left',['granary','home','home']),(-10,'right',['admin','home','home']),(10,'left',['home','thatch','home','home']),(10,'right',['market','home','home']),(27,'left',['home','home','home','home']),(27,'right',['home','thatch','home'])]
 for y,side,kinds in rows:
  sizes={'admin':(22,13.4),'market':(18,11),'granary':(13,10)}
  dims=[sizes.get(k,(rng.uniform(9.8,11.3),rng.uniform(7.8,9.3))) for k in kinds];maxh=max(h for w,h in dims);found=False
  for dy in [0,-1,1,-2,2,-3,3,-4,4,-5,5,-6,6]:
   cy=y+dy; intervals=[]
   for yy in (cy-maxh/2-.3,cy+maxh/2+.3):
    line=inner.intersection(LineString([(-100,yy),(100,yy)]));intervals.append((line.bounds[0],line.bounds[2]))
   if not all(math.isfinite(v) for t in intervals for v in t):continue
   lo=max(t[0] for t in intervals)+.2;hi=min(t[1] for t in intervals)-.2
   if side=='left':hi=min(hi,ax-3.4)
   else:lo=max(lo,ax+3.4)
   gap=1.6;available=hi-lo-gap*(len(kinds)-1);total=sum(w for w,h in dims);f=min(1,available/total)
   if f<.73:continue
   scaled=[(w*f,h*f) for w,h in dims];run=sum(w for w,h in scaled)+gap*(len(kinds)-1);left=lo+(hi-lo-run)*(.88 if side=='left' else .12);proposal=[]
   for k,(w,h) in zip(kinds,scaled):
    x=left+w/2;left+=w+gap;yy=cy+(.22 if len(proposal)%2 else -.22);p=box(x-w/2,yy-h/2,x+w/2,yy+h/2);proposal.append((k,x,yy,w,h,p))
   if all(inner.covers(p) and not obstacles.intersects(p) and not any(p.buffer(.85).intersects(o) for o in occupied) for k,x,yy,w,h,p in proposal):
    for k,x,yy,w,h,p in proposal:assert add(k,x,yy,w,h,0,inner)
    found=True;break
  assert found,(y,side,kinds,lo,hi,f)
 for kind,x,y,w,h in [('home',ax-10,-51,10,8),('home',ax-22,-51,10,8),('thatch',ax+11,-51,10,8),('market',ax+15,51,17,10),('home',ax-11,51,10,8),('home',ax-23,51,10,8),('workshop',74,ay-10,12,9),('home',74,ay+10,10,8),('home',74,ay+21,10,8)]:assert add(kind,x,y,w,h,0,outer),(kind,x,y)
 assert Counter((b['kind'],b['outside']) for b in buildings)==Counter((b['kind'],b['outside']) for b in old['buildings'])
 assert (len(buildings),sum(b['outside'] for b in buildings),len(gates),len(towers))==(37,9,4,6)
 print('compact core area',core.area,'previous',old['core'].area,'coverage',sum(p.area for p,b in zip(occupied,buildings) if not b['outside'])/core.area,flush=True)
 return dict(width=176,height=114,core=core,extent=extent,roads=roads,road_geometry=rp,buildings=buildings,towers=towers,gates=gates,courts=[],wall=wb.difference(rp.buffer(1)))

P=compact_plan(make_plan());K=8;W,H=2240,1840;O=np.array([W/2,H/2+30]);az,el=np.radians([10,60]);eye=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);right=np.array([np.cos(az),-np.sin(az),0]);up=np.array([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)])
def proj(p):
 a=np.asarray(p,float);return np.stack([a@right,-a@up],-1)*K+O
def pts3(p,z=0):return np.column_stack([np.asarray(p)[:,:2],np.full(len(p),z)])
def poly_mask(g):
 m=Image.new('L',(W,H));d=ImageDraw.Draw(m)
 def sub(t):
  if t.is_empty:return
  if t.geom_type=='Polygon':
   d.polygon([tuple(v) for v in proj(pts3(t.exterior.coords))],fill=255)
   for h in t.interiors:d.polygon([tuple(v) for v in proj(pts3(h.coords))],fill=0)
  else:
   for v in t.geoms:sub(v)
 sub(g);return m

def smooth(x):x=np.clip(x,0,1);return x*x*(3-2*x)
def texture_sample(im,scale):
 # Tile by reflected sampling in world plane (not screen plane).
 a=np.array(im.convert('RGB'));yy,xx=np.indices((H,W),dtype=np.float32);inv=np.linalg.inv(np.array([right[:2],-up[:2]])*K);wx=(xx-O[0])*inv[0,0]+(yy-O[1])*inv[0,1];wy=(xx-O[0])*inv[1,0]+(yy-O[1])*inv[1,1];return cv2.remap(a,(wx*scale+a.shape[1]/2).astype(np.float32),(wy*scale+a.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
refdir=next(ROOT.glob('TW3K_Han_Integration*'))/'reference';terrain=next(ROOT.glob('TW3K_Atlas01_06*'))
grass=Image.open(terrain/'shared/grass.png');atlas=Image.open(next(refdir.glob('Köy*')));n=atlas.width//2;soil=atlas.crop((n+4,4,atlas.width-4,n-4));g=texture_sample(grass,3);s=texture_sample(soil,3);rgb=(g.astype(np.float32)+s.astype(np.float32))*.5
suburbs=[Polygon(b['polygon']).buffer(5.5) for b in P['buildings'] if b['outside']];region=unary_union([P['core'],P['road_geometry'].buffer(2.5),*suburbs]).buffer(3).buffer(-1.5)
m=np.array(poly_mask(region))>0;dist=distance_transform_edt(m)-distance_transform_edt(~m);rng=np.random.default_rng(824);noise=gaussian_filter(rng.normal(size=(H,W)).astype(np.float32),K*2);noise*=K*1.5/max(noise.std(),1e-5);a=smooth((dist+K*5+noise)/(K*10))
road=np.asarray(poly_mask(P['road_geometry']).filter(ImageFilter.GaussianBlur(K*.65)),float)/255;court=np.asarray(poly_mask(unary_union(P['courts'])).filter(ImageFilter.GaussianBlur(K*.85)),float)/255
# Roads and courtyards remain within the same warm material family. No solid fill.
rgb=rgb*(1-.65*road[:,:,None]-.25*court[:,:,None])+s.astype(float)*(.65*road[:,:,None]+.25*court[:,:,None]);rgb=np.clip(rgb+road[:,:,None]*np.array([14,12,5])+court[:,:,None]*np.array([5,4,2]),0,255)
base=Image.fromarray(np.uint8(np.dstack([rgb,a*255])),'RGBA');base.save(OUT/'ground.png')
# Global wall / sprite depth buffers.
color=np.zeros((H,W,4),np.uint8);depth=np.full((H,W),-1e9,np.float32)
textures={k:np.array(Image.open(ROOT/'wall/output'/f'{k}.png').convert('RGB')) for k in ['earth','base','walk','tooth_side','tooth_top','rail']}
contact=Image.new('L',(W,H));cast=Image.new('L',(W,H));cd=ImageDraw.Draw(contact);sd=ImageDraw.Draw(cast)
light=np.array([-30,-15,60.]);# plan y = -world y
shadow_delta=-light[:2]/light[2]
def shadow_poly(p,height):
 p=np.asarray(p,float);cd.polygon([tuple(v) for v in proj(pts3(p))],fill=255);q=Polygon(p);r=Polygon(p+shadow_delta*height);hull=unary_union([q,r]).convex_hull;sd.polygon([tuple(v) for v in proj(pts3(hull.exterior.coords))],fill=255)

def face(p,key,repeat_len=None,normal=None):
 p=np.asarray(p,float);q=proj(p);lo=np.maximum(np.floor(q.min(0)).astype(int)-1,0);hi=np.minimum(np.ceil(q.max(0)).astype(int)+2,[W,H]);ww,hh=hi-lo
 if ww<=0 or hh<=0:return
 dst=np.float32(q-lo);n=np.cross(p[1]-p[0],p[2]-p[0]);norm=np.linalg.norm(n)
 if norm<1e-8:return
 n=n/norm if normal is None else np.asarray(normal,float)
 # Quad textures keep a fixed physical texel scale; sampling existing continuous-wall V2 material.
 t=textures[key];length=np.linalg.norm(p[1]-p[0]);rep=max(1,round(length/(repeat_len or (12 if key in ('earth','base','walk') else 1.5))))
 if rep>1:t=np.tile(t,(1,rep,1))
 th,tw=t.shape[:2];tr=cv2.getPerspectiveTransform(np.float32([[0,0],[tw-1,0],[tw-1,th-1],[0,th-1]]),dst);rgb=cv2.warpPerspective(t,tr,(ww,hh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
 # Use the same world key; material textures contain baked shading, keep correction restrained.
 if n[2]<.75:shade=.81+.19*max(0,float(n@light/np.linalg.norm(light)))
 else:shade=1.02
 rgb=np.uint8(np.clip(rgb.astype(np.float32)*shade,0,255));mask=np.zeros((hh,ww),np.uint8);cv2.fillConvexPoly(mask,np.round(dst*16).astype(np.int32),255,shift=4)
 c=np.linalg.lstsq(np.column_stack((dst,np.ones(4))),p@eye,rcond=None)[0];yy,xx=np.indices((hh,ww),dtype=np.float32);z=c[0]*xx+c[1]*yy+c[2];v=depth[lo[1]:hi[1],lo[0]:hi[0]];take=(mask>0)&(z>=v-1e-5);o=color[lo[1]:hi[1],lo[0]:hi[0]];o[take,:3]=rgb[take];o[take,3]=255;v[take]=z[take]

# Canonical polygon, shared miter vertices, continuous section scaled uniformly by 1.5.
core=np.asarray(P['core'].exterior.coords[:-1]);n=len(core);dirs=np.roll(core,-1,axis=0)-core;lens=np.linalg.norm(dirs,axis=1);dirs/=lens[:,None];normals=np.stack([dirs[:,1],-dirs[:,0]],1);miters=[]
for i in range(n):
 n0,n1=normals[(i-1)%n],normals[i];miters.append((n0+n1)/(1+n0@n1))
miters=np.asarray(miters)
B=.48;Z=4.65;C=.24;R=.51;M=.90;BW=4.8;TW=3.6
# Gate center on exact canonical edge. Gate asset width is 11.8; leave overlap into each pier.
ports=[];gatecuts={i:[] for i in range(n)}
for gate in P['gates']:
 q=np.array([gate['x'],gate['y']]);i=min(range(n),key=lambda j:LineString([core[j],core[(j+1)%n]]).distance(Point(q)));v=float((q-core[i])@dirs[i]);half=5.9;gatecuts[i].append((v-half,v+half));road_dir=np.array([0,1]) if gate['angle']==0 else np.array([1,0]);opening=gate['width']/abs(normals[i]@road_dir)+.35;ports.append({'edge':i,'center':q.tolist(),'port_world':[list(core[i]+dirs[i]*(v-half)),list(core[i]+dirs[i]*(v+half))],'gate_section_width':2*half,'passage_width':opening,'road_width':gate['width'],'edge_angle':math.degrees(math.atan2(dirs[i,1],dirs[i,0])),'station':v})

def point(i,t,offset,z):
 if abs(t)<1e-8:q=core[i]+miters[i]*offset
 elif abs(t-lens[i])<1e-8:q=core[(i+1)%n]+miters[(i+1)%n]*offset
 else:q=core[i]+dirs[i]*t+normals[i]*offset
 return [q[0],q[1],z]
def strip(i,a,b,d0,d1,z0,z1,key,side=1):
 face([point(i,a,d1,z1),point(i,b,d1,z1),point(i,b,d0,z0),point(i,a,d0,z0)],key,normal=[normals[i,0]*side,normals[i,1]*side,0] if z0!=z1 else [0,0,1])
def top(i,a,b,d0,d1,z,key):strip(i,a,b,d0,d1,z,z,key)
for i in range(n):
 spans=[];start=0
 for aa,bb in sorted(gatecuts[i]):
  spans.append((start,aa));start=bb
 spans.append((start,lens[i]))
 for a0,b0 in spans:
  if b0-a0<.01:continue
  # 12-unit texture sections share edge vertices and avoid huge stretched strips.
  cuts=np.linspace(a0,b0,max(1,math.ceil((b0-a0)/15))+1)
  for a,b in zip(cuts[:-1],cuts[1:]):
   for sign in (-1,1):
    strip(i,a,b,sign*BW/2,sign*BW/2,0,B,'base',sign);strip(i,a,b,sign*BW/2,sign*TW/2,B,Z,'earth',sign);strip(i,a,b,sign*TW/2,sign*(TW+.15)/2,Z,Z+C,'base',sign)
   top(i,a,b,-(TW+.15)/2,(TW+.15)/2,Z+C,'walk')
   for side in [-1,1]:
    ra=max(a,4.1);rb=min(b,lens[i]-4.1)
    if rb<=ra:continue
    d0=side*(TW/2-.51);d1=side*TW/2;strip(i,ra,rb,d0,d0,Z+C,Z+C+R,'rail',-side);strip(i,ra,rb,d1,d1,Z+C,Z+C+R,'rail',side);top(i,ra,rb,d0,d1,Z+C+R,'rail')
  pitch=2.25;count=max(1,round((b0-a0)/pitch));
  for t in np.linspace(a0+pitch/2,b0-pitch/2,count):
   aa=max(a0,t-.65,4.1);bb=min(b0,t+.65,lens[i]-4.1)
   if bb-aa<.15:continue
   for side in [-1,1]:
    d0=side*(TW/2-.51);d1=side*TW/2;z0=Z+C+R;z1=z0+M;strip(i,aa,bb,d0,d0,z0,z1,'tooth_side',-side);strip(i,aa,bb,d1,d1,z0,z1,'tooth_side',side);top(i,aa,bb,d0,d1,z1,'tooth_top')
    for t0,sg in [(aa,-1),(bb,1)]:face([point(i,t0,d0,z1),point(i,t0,d1,z1),point(i,t0,d1,z0),point(i,t0,d0,z0)],'tooth_side',normal=[*(dirs[i]*sg),0])
  shadow_poly([point(i,a0,-BW/2,0)[:2],point(i,b0,-BW/2,0)[:2],point(i,b0,BW/2,0)[:2],point(i,a0,BW/2,0)[:2]],Z+C+R+M)
 # Gate masonry is made of the SAME cross-section, at the SAME station as the wall.
 for port in [p for p in ports if p['edge']==i]:
  v=port['station'];p0=v-port['gate_section_width']/2;p1=v-port['passage_width']/2;p2=v+port['passage_width']/2;p3=v+port['gate_section_width']/2
  assert p0<p1<p2<p3
  for a,b in [(p0,p1),(p2,p3)]:
   for sign in (-1,1):
    strip(i,a,b,sign*BW/2,sign*BW/2,0,B,'base',sign);strip(i,a,b,sign*BW/2,sign*TW/2,B,Z,'earth',sign);strip(i,a,b,sign*TW/2,sign*(TW+.15)/2,Z,Z+C,'base',sign)
   top(i,a,b,-(TW+.15)/2,(TW+.15)/2,Z+C,'walk')
   shadow_poly([point(i,a,-BW/2,0)[:2],point(i,b,-BW/2,0)[:2],point(i,b,BW/2,0)[:2],point(i,a,BW/2,0)[:2]],Z)
  for t,sg in [(p1,1),(p2,-1)]:
   face([point(i,t,-TW/2,Z),point(i,t,TW/2,Z),point(i,t,BW/2,B),point(i,t,-BW/2,B)],'earth',normal=[*(dirs[i]*sg),0]);face([point(i,t,-BW/2,B),point(i,t,BW/2,B),point(i,t,BW/2,0),point(i,t,-BW/2,0)],'base',normal=[*(dirs[i]*sg),0])
  # Lintel spans the six-unit road opening; no masonry exists below it.
  for sign in (-1,1):
   strip(i,p1,p2,sign*TW/2,sign*TW/2,Z-1,Z,'earth',sign);strip(i,p1,p2,sign*TW/2,sign*(TW+.15)/2,Z,Z+C,'base',sign)
  top(i,p1,p2,-(TW+.15)/2,(TW+.15)/2,Z+C,'walk')
  port['section_shared']=True;port['clear_opening_height']=Z-1;port['ground_opening_world']=[point(i,p1,0,0),point(i,p2,0,0)]
# Corner/lookout bases share the same height, materials and depth buffer as walls.
def tower_ring(cx,cy,w,z):return np.array([[cx-w/2,cy-w/2,z],[cx+w/2,cy-w/2,z],[cx+w/2,cy+w/2,z],[cx-w/2,cy+w/2,z]])
for t in P['towers']:
 x,y=t['x'],t['y'];w=t['w'];topw=w-.65;levels=[(w,0),(w,B),(topw,Z),(topw+.2,Z+C)];rings=[tower_ring(x,y,ww,z) for ww,z in levels]
 for j,key in enumerate(['base','earth','base']):
  lo,hi=rings[j:j+2]
  for k in range(4):
   l=(k+1)%4;v=lo[l,:2]-lo[k,:2];v=np.array([v[1],-v[0]])/np.linalg.norm(v);face([hi[k],hi[l],lo[l],lo[k]],key,normal=[*v,0])
 face(rings[-1],'walk',normal=[0,0,1]);shadow_poly(rings[0][:,:2],Z+C)
Image.fromarray(color).save(OUT/'wall_geometry.png')

# Assets retain exact aspect ratio. Footprint extents taken from technical source geometry.
# Coordinates here are envelope dimensions (roof/steps included), in source model units.
models={'thatch_a':(10,7,5.05),'thatch_b':(11.7,7.3,4.7),'home_a':(10.1,7.5,5.66),'home_b':(10.1,10.1,5.16),'granary':(10.8,9.4,6.02),'market':(13.76,8.6,4.65),'workshop':(11.3,7.4,4.42),'admin':(16,10,7.2),'gate_x':(11.8,4.8,8.6),'gate_y':(11.8,4.8,8.6),'tower_large':(8.5,8.5,10.5)}
records=json.loads((OUT/'sprite_audit.json').read_text());lookup={(r['group'],r['view']):r for r in records};placements=[]
def rot(a):t=math.radians(a);return np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]])
def rectangle(w,h,angle,center):return np.array([[-w/2,-h/2],[w/2,-h/2],[w/2,h/2],[-w/2,h/2]])@rot(angle).T+center

def sprite(key,view,center,angle,scale,tag,slot=None):
 grp='landmarks' if key=='admin' else 'gates' if key.startswith(('gate','tower')) else key;name=key if grp in ('landmarks','gates') else view;r=lookup[(grp,name)];src=clean(ROOT/r['source']);w0,h0,z0=models[key];refw,refh=r['reference_units'];width=max(1,round(refw*scale*K));height=max(1,round(width*src.height/src.width));im=np.array(src.resize((width,height),Image.Resampling.LANCZOS));center=np.array(center,float);fp=rectangle(w0*scale,h0*scale,angle,center);ground=proj(pts3(fp));anchor=proj([*center,0]);
 # Align the actual ground-contact extremum to the technical footprint's projected bottom.
 # The asymmetric technical silhouette center is used where the reference supplies a common anchor.
 mx=(ground[:,0].max()+ground[:,0].min())/2
 x=int(round(mx-width/2));y=int(round(ground[:,1].max()-height));
 # Depth proxy: intersect each orthographic viewing ray with the oriented footprint + height prism.
 # Exact wall surfaces use their own Z; sprites cannot supply actual per-pixel 3D depth.
 xa=max(x,0);ya=max(y,0);xb=min(x+width,W);yb=min(y+height,H)
 if xa>=xb or ya>=yb:raise ValueError('sprite out of canvas')
 pix=im[ya-y:yb-y,xa-x:xb-x];yy,xx=np.indices(pix.shape[:2],dtype=np.float32);u=(xx+xa-O[0])/K;v=-(yy+ya-O[1])/K;q=u[:,:,None]*right+v[:,:,None]*up;local=(q[:,:,:2]-center)@rot(angle);ld=eye[:2]@rot(angle);dlo=np.full(u.shape,-1e6);dhi=np.full(u.shape,1e6)
 for axis,half in enumerate([w0*scale/2,h0*scale/2]):
  if abs(ld[axis])>1e-9:
   t0=(-half-local[:,:,axis])/ld[axis];t1=(half-local[:,:,axis])/ld[axis];dlo=np.maximum(dlo,np.minimum(t0,t1));dhi=np.minimum(dhi,np.maximum(t0,t1))
 d0=-q[:,:,2]/eye[2];d1=(z0*scale-q[:,:,2])/eye[2];dlo=np.maximum(dlo,d0);dhi=np.minimum(dhi,d1);fallback=center@eye[:2]+z0*scale*.35;z=np.where(dlo<=dhi,dhi,fallback);dep=depth[ya:yb,xa:xb];dst=color[ya:yb,xa:xb];take=(pix[:,:,3]>2)&(z>=dep-.0001);aa=pix[:,:,3].astype(float)/255.;da=dst[:,:,3].astype(float)/255;outa=aa+da*(1-aa);mix=(pix[:,:,:3]*aa[:,:,None]+dst[:,:,:3]*da[:,:,None]*(1-aa[:,:,None]))/np.maximum(outa[:,:,None],1e-8);dst[take,:3]=np.uint8(np.clip(mix[take],0,255));dst[take,3]=np.uint8(np.clip(outa[take]*255,0,255));dep[take&(pix[:,:,3]>128)]=z[take&(pix[:,:,3]>128)]
 if key.startswith('gate'):
  for sign in [-1,1]:
   offset=np.array([sign*(w0*scale/2-1.8*scale),0])@rot(angle).T;shadow_poly(rectangle(3.6*scale,h0*scale,angle,center+offset),z0*scale)
 else:shadow_poly(fp,z0*scale)
 placements.append(dict(id=tag,asset=key,view=view,center=center.tolist(),angle=angle,uniform_scale=scale,pixel_size=[width,height],source_size=list(src.size),ratio_error=abs(width/height-src.width/src.height),ground_footprint=fp.tolist(),bbox_camera_error_pct=r['height_width_error_pct'],slot=slot))

# Buildings: nearest discrete cardinal direction; account for long narrow compound wings.
# Choose the closest footprint aspect (and preserve actual plan rectangle). No XY stretch.
for i,b in enumerate(P['buildings']):
 candidates=['home_a','home_b'] if b['kind']=='home' else ['thatch_a','thatch_b'] if b['kind']=='thatch' else [b['kind']];opts=[]
 for key in candidates:
  w,h,z=models[key];angles=[0] if key=='admin' else [0,90,180,270]
  for angle in angles:
   # Cardinal orientation closest to plan local axis, permitting 90-degree turn for narrow side buildings.
   delta=math.radians(angle-b['angle']);pw=abs(math.cos(delta))*w+abs(math.sin(delta))*h;ph=abs(math.sin(delta))*w+abs(math.cos(delta))*h;sc=min(b['w']/pw,b['h']/ph)*.97
   view=['front','right','rear','left'][angle//90];rec=lookup[('landmarks','admin') if key=='admin' else (key,view)];penalty=abs(rec['height_width_error_pct'])*.0015
   # favor efficient slot use, but keep some variation where equivalent.
   score=(sc*sc*w*h)/(b['w']*b['h'])-penalty + .026*random.Random(6100+i*31+angle+len(key)*100).random();opts.append((score,key,view,angle,sc))
 _,key,view,angle,sc=max(opts);sprite(key,view,[b['x'],b['y']],angle,sc,f'building_{i:02d}',{'w':b['w'],'h':b['h'],'angle':b['angle'],'outside':b['outside']})
 # Geometric guarantee that fitted footprint is contained within its canonical rectangle.
 assert Polygon(b['polygon']).buffer(.005).covers(Polygon(placements[-1]['ground_footprint'])),i
# Extract only the roofed lookout/gatehouse. Masonry is generated above, so the
# AI sprite never determines the gate ports or physical wall/tower connections.
roof_masks={
 'gate_x':[(85,0),(535,0),(535,130),(515,175),(505,230),(480,262),(469,299),(92,269),(84,251),(59,218),(60,182),(82,125)],
 'gate_y':[(69,0),(325,0),(325,94),(300,300),(254,398),(250,436),(229,447),(24,428),(18,409),(0,389),(7,340),(50,130)],
 'tower_large':[(105,0),(455,0),(455,114),(442,158),(420,258),(394,352),(392,408),(52,382),(36,366),(27,313),(57,228),(80,126)]}
roof_specs={'gate_x':(9.1,5.5,7.4,4.0,8.84),'gate_y':(9.1,5.5,7.4,4.0,8.84),'tower_large':(7.0,7.0,5.85,5.85,10.55)}
def roof_sprite(key,center,angle,scale,tag):
 src=Image.open(ROOT/'gates'/f'{key}.png').convert('RGBA');mask=Image.new('L',src.size);ImageDraw.Draw(mask).polygon(roof_masks[key],fill=255);mask=mask.filter(ImageFilter.GaussianBlur(.65));src.putalpha(ImageChops.multiply(src.getchannel('A'),mask));src=src.crop(src.getbbox());src.save(OUT/f'{key}_roof_extract.png');w,d,fw,fd,zmax=roof_specs[key];center=np.array(center);zbase=Z+C+.05;roof=rectangle(w*scale,d*scale,angle,center);fp=rectangle(fw*scale,fd*scale,angle,center);bounds=proj(pts3(roof,zbase));ground=proj(pts3(fp,zbase));width=round(bounds[:,0].ptp()) if False else round(np.ptp(bounds[:,0]));height=round(width*src.height/src.width);im=np.array(src.resize((width,height),Image.Resampling.LANCZOS));x=int(round((bounds[:,0].max()+bounds[:,0].min())/2-width/2));y=int(round(ground[:,1].max()-height));xa=max(x,0);ya=max(y,0);xb=min(x+width,W);yb=min(y+height,H);pix=im[ya-y:yb-y,xa-x:xb-x];yy,xx=np.indices(pix.shape[:2],dtype=np.float32);u=(xx+xa-O[0])/K;v=-(yy+ya-O[1])/K;q=u[:,:,None]*right+v[:,:,None]*up;loc=(q[:,:,:2]-center)@rot(angle);ld=eye[:2]@rot(angle);lo=np.full(u.shape,-1e6);hi=np.full(u.shape,1e6)
 for j,half in enumerate([w*scale/2,d*scale/2]):
  if abs(ld[j])>1e-9:
   t0=(-half-loc[:,:,j])/ld[j];t1=(half-loc[:,:,j])/ld[j];lo=np.maximum(lo,np.minimum(t0,t1));hi=np.minimum(hi,np.maximum(t0,t1))
 lo=np.maximum(lo,(zbase-q[:,:,2])/eye[2]);hi=np.minimum(hi,(zmax-q[:,:,2])/eye[2]);z=np.where(lo<=hi,hi,center@eye[:2]+zbase*eye[2]+(zmax-zbase)*.35);dst=color[ya:yb,xa:xb];dep=depth[ya:yb,xa:xb];take=(pix[:,:,3]>2)&(z>=dep-.001);aa=pix[:,:,3].astype(float)/255;da=dst[:,:,3].astype(float)/255;outa=aa+da*(1-aa);mix=(pix[:,:,:3]*aa[:,:,None]+dst[:,:,:3]*da[:,:,None]*(1-aa[:,:,None]))/np.maximum(outa[:,:,None],1e-8);dst[take,:3]=np.uint8(np.clip(mix[take],0,255));dst[take,3]=np.uint8(np.clip(outa[take]*255,0,255));dep[take&(pix[:,:,3]>128)]=z[take&(pix[:,:,3]>128)]
 # Roof casts, but no ground contact from elevated roof itself.
 hull=unary_union([Polygon(roof+shadow_delta*zbase),Polygon(roof+shadow_delta*zmax)]).convex_hull;sd.polygon([tuple(v) for v in proj(pts3(hull.exterior.coords))],fill=255)
 placements.append(dict(id=tag,asset=key,view='roof_only',center=center.tolist(),angle=angle,uniform_scale=scale,pixel_size=[width,height],source_size=list(src.size),ratio_error=abs(width/height-src.width/src.height),ground_footprint=fp.tolist(),base='common_3d_wall_geometry',roof_floor_z=zbase))
for i,t in enumerate(P['towers']):roof_sprite('tower_large',[t['x'],t['y']],0,8/8.5,f'tower_{i}')
for i,g in enumerate(P['gates']):roof_sprite('gate_x' if g['angle']==0 else 'gate_y',[g['x'],g['y']],g['angle'],1,f'gate_{i}')
# Contact and casts combined via max; never accumulate opacity across adjacent assets.
ca=np.array(contact.filter(ImageFilter.GaussianBlur(K*.36)),np.float32)/255*.22;sa=np.array(cast.filter(ImageFilter.GaussianBlur(K*.75)),np.float32)/255*.15;alpha=np.uint8(np.maximum(ca,sa)*255);shadow=Image.new('RGBA',(W,H),(32,31,22,0));shadow.putalpha(Image.fromarray(alpha));shadow.save(OUT/'shadow.png');arch=Image.fromarray(color);arch.save(OUT/'architecture.png');decal=Image.alpha_composite(Image.alpha_composite(base,shadow),arch);ar=np.array(decal);ar[ar[:,:,3]==0,:3]=0;decal=Image.fromarray(ar);decal.save(OUT/'lv4_decal.png',optimize=True)
# Actual captured RW frame, new city composited in unused terrain below existing city.
shot=Image.open(next(refdir.glob('Screenshot*'))).convert('RGBA');screen_ppu=1.9;small=decal.resize((round(W*screen_ppu/K),round(H*screen_ppu/K)),Image.Resampling.LANCZOS);cx,cy=350,1365;pos=(round(cx-O[0]*screen_ppu/K),round(cy-O[1]*screen_ppu/K));shot.alpha_composite(small,pos);shot.save(OUT/'lv4_on_screen.png');
# Detail on the exact same grass texture, with crop based on actual nontransparent extent.
detail=Image.fromarray(texture_sample(grass,3),'RGB').convert('RGBA');detail.alpha_composite(decal);bbox=decal.getbbox();detail=detail.crop((max(0,bbox[0]-24),max(0,bbox[1]-24),min(W,bbox[2]+24),min(H,bbox[3]+24)));detail.thumbnail((1450,1250));detail.convert('RGB').save(OUT/'lv4_detail.jpg',quality=96)
vec=np.array([*shadow_delta,0.]);svec=np.array([vec@right,-vec@up]);ang=math.degrees(math.atan2(svec[1],svec[0]));assert abs(ang-32.7)<.2,ang
manifest=dict(layout_variant='compact streets, same counts; 70% width and 60% height wall footprint',plan_blob='22e3a775e0e87001368a19daebc7fcdbbc465e38',count=len(P['buildings']),outside=sum(b['outside'] for b in P['buildings']),gates=len(P['gates']),towers=len(P['towers']),camera=[60,10,0],world_light=[-30,15,60],shadow_screen_angle_deg=ang,shadow_alpha_max=int(alpha.max()),wall_section_scale=1.5,ground_mix=[.5,.5],screen_ppu_assumed=screen_ppu,gate_ports=ports,placements=placements,limitations=['AI sprite self-lighting is baked and unverified','AI ground contact/depth is an envelope approximation','Cardinal views approximate non-cardinal plan angles; no bitmap rotation','Gatehouse and lookout upper sprite anchors approximate; all masonry ports and clear openings are shared physical geometry','Screenshot is offline compositing, not a running game capture of the new decal'])
(OUT/'render_manifest.json').write_text(json.dumps(manifest,indent=2));print('completed',len(placements),'shadow angle',ang,'alpha',alpha.max(),'bbox',bbox,'screen pos',pos)

workspace.cleanup()
