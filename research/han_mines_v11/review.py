"""Produce centered native-size sprite and conservative map-overlay report.
Never overwrite the active game files. Review is not a physical footprint proof."""
from pathlib import Path
from PIL import Image
import numpy as np, json, sys, hashlib, xml.etree.ElementTree as ET, base64,zlib,gzip
repo=Path(sys.argv[1]); work=Path(sys.argv[2]); mine=sys.argv[3]; phase=sys.argv[4]
out=work/'review'/mine/phase;out.mkdir(parents=True,exist_ok=True)
im=Image.open(work/'maden_v11'/'cycles'/mine/(phase+'.png')).convert('RGBA')
assert im.size==(1440,1440),im.size
im=im.resize((360,360),Image.Resampling.LANCZOS)
a=np.array(im);a[a[:,:,3]==0,:3]=0
yy,xx=np.where(a[:,:,3]>=8);assert len(xx)>0
assert xx.min()>0 and yy.min()>0 and xx.max()<359 and yy.max()<359,'Clipped render'
rx=int(max(180-xx.min(),xx.max()+1-180)+2);ry=int(max(180-yy.min(),yy.max()+1-180)+2)
assert rx<=180 and ry<=180
sprite=Image.fromarray(a).crop((180-rx,180-ry,180+rx,180+ry))
name=f'settlement_{mine}_fixed.png';sprite.save(out/name)
# Existing unit coordinates and map layers; check alpha overlay only, including overhangs.
mp=ET.parse(repo/'maps/Three_Kingdoms_V65_Full.tmx').getroot()
W,H=int(mp.attrib['width']),int(mp.attrib['height']);tw,th=int(mp.attrib['tilewidth']),int(mp.attrib['tileheight'])
def layer(name):
 d=mp.find(f"./layer[@name='{name}']/data");assert d is not None,name
 if d.get('encoding')=='base64':
  b=base64.b64decode(d.text or ''); comp=d.get('compression')
  b=zlib.decompress(b) if comp=='zlib' else gzip.decompress(b) if comp=='gzip' else b
  return np.frombuffer(b,dtype='<u4').reshape(H,W)&0x0fffffff
 if d.get('encoding')=='csv':return np.fromstring(d.text,sep=',',dtype=np.uint32).reshape(H,W)&0x0fffffff
 return np.array([int(x.get('gid','0')) for x in d.findall('tile')],dtype=np.uint32).reshape(H,W)&0x0fffffff
water=set()
for ts in mp.findall('tileset'):
 first=int(ts.get('firstgid'))
 for tile in ts.findall('tile'):
  for p in tile.findall('./properties/property'):
   if p.get('name','').lower()=='water' and p.get('value','true').lower() in ('true','1'):water.add(first+int(tile.get('id')))
ground=layer('Ground');roads=layer('Items_roads');bridges=layer('Items_bridges')
cat={x['region_id']:x for x in json.loads((repo/'research/settlements_v47.json').read_text())}
ids=sorted(p.stem for p in (repo/'mod-source/mod/units/resources'/mine).glob('*.ini'))
assert len(ids)=={'iron':9,'copper':6,'jade':2,'salt':6}[mine]
yy,xx=np.where(np.asarray(sprite)[:,:,3]>=128); assert len(xx)
sites=[]
for k in ids:
 s=cat[k];x=float(s['world_x']);y=float(s['world_y']);gx=np.floor((x+xx-rx)/tw).astype(int);gy=np.floor((y+yy-ry)/th).astype(int)
 ok=(gx>=0)&(gx<W)&(gy>=0)&(gy<H);g=ground[gy[ok],gx[ok]]
 sites.append({'id':k,'world_xy':[x,y],'opaque_pixels':len(xx),'outside_map_pixels':int((~ok).sum()),'water_overlay_pixels':int(np.isin(g,list(water)).sum()),'road_overlay_pixels':int((roads[gy[ok],gx[ok]]!=0).sum()),'bridge_overlay_pixels':int((bridges[gy[ok],gx[ok]]!=0).sum())})
old=Image.open(repo/'Campaign'/name)
r={'mine':mine,'phase':phase,'native_size':list(sprite.size),'old_size':list(old.size),'anchor':[rx,ry],'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest(),'water_gids':len(water),'sites':sites,'note':'Opaque screen-overlay intersections are conservative flags, not physical collisions. Nameplate clearance and game tests pending. No game asset overwritten.'}
(out/'review.json').write_text(json.dumps(r,indent=2))
print(json.dumps(r))
