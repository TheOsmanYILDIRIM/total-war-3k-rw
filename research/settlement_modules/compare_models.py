"""Inspect all exported assets with common close-up orthographic camera, same scale per pair."""
import argparse, json, math
from pathlib import Path
from types import SimpleNamespace
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from numba import njit
from scipy.ndimage import distance_transform_edt
p=argparse.ArgumentParser();p.add_argument('--old',type=Path,required=True);p.add_argument('--new',type=Path,required=True);p.add_argument('--textures',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
MAT=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay'];PAL=np.zeros((12,3));textures={i:np.asarray(Image.open(a.textures/(k+'.png')).convert('RGB'),np.float32) for i,k in enumerate(MAT)}
s=(Path(__file__).parent/'build_models_v3.py').read_text();exec(s[s.index('@njit(cache=True)'):s.index('az,el=np.radians')].replace('@njit(cache=True)','@njit(cache=False)'));exec(s[s.index('def render(mesh,'):s.index('W,H=Image.open(a.compact')])
az,el=np.radians([24,36]);E=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.array([np.cos(az),-np.sin(az),0]);U=np.array([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=np.array([-48.,30,58]);L/=np.linalg.norm(L);LR=np.cross([0,0,1],L);LR/=np.linalg.norm(LR);LU=np.cross(L,LR)
class Obj:
 def __init__(self,p):
  v=[];uv=[];n=[];f=[];t=[];nn=[];mm=[];mi=0
  for line in p.open():
   fields=line.split()
   if not fields:continue
   k=fields[0]
   if k=='v':v.append([float(x) for x in fields[1:]])
   elif k=='vt':uv.append([float(x) for x in fields[1:]])
   elif k=='vn':n.append([float(x) for x in fields[1:]])
   elif k=='usemtl':mi=MAT.index(fields[1])
   elif k=='f':
    ix=np.array([[int(x)-1 for x in y.split('/')] for y in fields[1:]])
    f.append(ix[:,0]);t.append(ix[:,1]);nn.append(ix[0,2]);mm.append(mi)
  self.V=np.array(v,np.float32)[f];self.UV=np.array(uv,np.float32)[t];self.N=np.array(n,np.float32)[nn];self.M=np.array(mm,np.int32)
  assert np.isfinite(self.V).all() and np.isfinite(self.UV).all() and np.isfinite(self.N).all();assert np.min(np.linalg.norm(np.cross(self.V[:,1]-self.V[:,0],self.V[:,2]-self.V[:,0]),axis=1))>0
 def arrays(self):return self.V,self.UV,self.N,self.M
keys=['thatch_a','thatch_b','home_a','home_b','granary','market','workshop','admin','barracks','ritual','palace','gate_house','tower_house','wall_straight_15','gate_complete','tower_complete','lv4_defenses']
labels=['Hasır ev A','Hasır ev B','Kiremitli konut A','Avlulu konut B','Tahıl ambarı','Pazar','Atölye','Yönetim binası','Kışla','Tapınak','Saray','Kapı üst yapısı','Burç üst yapısı','Düz sur','Tam kapı','Tam burç','Bütün sur sistemi']
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17);records=[]
for j,(key,label) in enumerate(zip(keys,labels)):
 old,new=[Obj(d/(key+'.obj')) for d in (a.old,a.new)];vs=np.concatenate([old.V.reshape(-1,3),new.V.reshape(-1,3)]);pr=np.stack([vs@R,-vs@U],1);low=pr.min(0);high=pr.max(0);extent=np.ptp(pr,axis=0);w,h=560,390;k=min((w-96)/extent[0],(h-100)/extent[1]);o=np.array([w/2,h/2-4])-k*(low+high)/2;ss=max(500,int(np.ptp(vs,axis=0).max()*min(k*1.3,50)*2.2));sc=min(k*1.3,50)
 # centered camera projection; shadow map encloses whole object including city-wide defense.
 for i,m in enumerate([old,new]):
  ar,sh=render(m,w,h,k,o,ss,sc);tile=Image.new('RGBA',(w,h),(205,202,192,255));tile.alpha_composite(sh);tile.alpha_composite(ar);tile.convert('RGB').save(a.out/f'{key}_{i}.jpg',quality=95)
 records.append({'model':key,'old_triangles':len(old.V),'new_triangles':len(new.V),'old_size':np.ptp(old.V,axis=(0,1)).tolist(),'new_size':np.ptp(new.V,axis=(0,1)).tolist(),'uv_finite':True,'preview_scale':float(k)})
 print(key,len(old.V),len(new.V),flush=True)
for page in range(5):
 batch=keys[page*4:(page+1)*4];sheet=Image.new('RGB',(1120,48+len(batch)*420),(195,191,181));d=ImageDraw.Draw(sheet);d.text((20,12),'Önceki model · V2',font=font,fill=(45,42,36));d.text((580,12),'Detaylandırılmış · V3',font=font,fill=(45,42,36));
 for i,key in enumerate(batch):
  y=48+i*420;d.text((18,y+3),labels[page*4+i],font=small,fill=(45,42,36))
  for c in range(2):sheet.paste(Image.open(a.out/f'{key}_{c}.jpg'),(c*560,y+29))
 sheet.save(a.out/f'comparison_{page+1}.jpg',quality=94)
(a.out/'model_audit.json').write_text(json.dumps(records,indent=2))
