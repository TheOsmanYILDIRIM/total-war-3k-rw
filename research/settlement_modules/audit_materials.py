from pathlib import Path
import argparse,json,hashlib
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
from han_material_calibrate import PROFILES
p=argparse.ArgumentParser();p.add_argument('--textures',type=Path,required=True);p.add_argument('--normals',type=Path,required=True);p.add_argument('--old',type=Path,required=True);p.add_argument('--new',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
names=list(PROFILES);repeat=[3,2,2,2,4,3,2,2,2,1,2,2];labels=['Sıva','Taşıyıcı ahşap','Kiremit','Saman','Sıkıştırılmış toprak','Taş','Kumaş','Koyu ahşap','Tahta','Mahya','Kırmızı ahşap','Fırın kili']
# All material swatches: actual same UV sampling, linear-light diffuse and same light vector.
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
def lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb(x):return np.where(x<=.0031308,x*12.92,1.055*np.maximum(x,0)**(1/2.4)-.055)
L=unit(np.array([-48.,30.,58.]));font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',19);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
board=Image.new('RGB',(1000,6*210),(34,35,32));d=ImageDraw.Draw(board);records=[]
# 8x8 world units, sample at 8 and 24 px/u; show enlarged native pixel images.
for i,name in enumerate(names):
 im=np.array(Image.open(a.textures/(name+'.png')),np.float32)/255;nm=unit(np.array(Image.open(a.normals/(name+'.png')),np.float32)/127.5-1);tex=np.dstack([lin(im),nm]);s=im.shape[0];scale,strength=PROFILES[name];record={'material':name,'uv_frequency_xy':scale,'normal_multiplier':strength,'old_repeat_units':[repeat[i]]*2,'new_repeat_units':(repeat[i]/np.array(scale)).tolist()}
 xx=i%2*500;yy=i//2*210;d.text((xx+10,yy+5),labels[i],font=font,fill='white')
 for j,(sc,ns) in enumerate([((1,1),1),(scale,strength)]):
  ppu=24;sz=192;Y,X=np.indices((sz,sz),dtype=np.float32);uvx=X/ppu*sc[0]/repeat[i];uvy=-Y/ppu*sc[1]/repeat[i];lod=max(0,np.log2(max(s*np.array(sc)/repeat[i]/ppu)));mt=tex
  for _ in range(int(lod)):mt=np.stack([cv2.resize(mt[:,:,c],(max(1,mt.shape[1]//2),max(1,mt.shape[0]//2)),interpolation=cv2.INTER_AREA) for c in range(6)],-1)
  q=cv2.remap(mt,(np.mod(uvx,1)*mt.shape[1]-.5).astype('float32'),(np.mod(1-uvy,1)*mt.shape[0]-.5).astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP);n=unit(q[:,:,3:]);n[:,:,:2]*=ns;n=unit(n);rgb=np.uint8(np.clip(srgb(q[:,:,:3]*(.38+1.55*np.maximum(0,n@L))[:,:,None]),0,1)*255);tile=Image.fromarray(rgb).resize((172,172),Image.Resampling.LANCZOS);board.paste(tile,(xx+10+j*236,yy+30));d.text((xx+185+j*236,yy+36),'Önce' if j==0 else 'Yeni',font=small,fill='white');record['before' if j==0 else 'after']={'swatch_luma_std':float((rgb@np.array([.2126,.7152,.0722])).std()),'mip_level_estimate':float(lod)}
 records.append(record)
board.save(a.out/'material_comparison.jpg',quality=95)
# Pixel-identical shadow and silhouette evidence. Actual visible counts at full render resolution.
old=np.array(Image.open(a.old/'architecture.png'));new=np.array(Image.open(a.new/'architecture.png'));mid=np.array(Image.open(a.new/'material_ids.png'));checks={n:(a.old/n).read_bytes()==(a.new/n).read_bytes() for n in ['shadow.png','sun_visibility.png','sky_visibility.png','contact_visibility.png']};assert all(checks.values());assert np.array_equal(old[:,:,3],new[:,:,3]);
for i,r in enumerate(records):r['visible_city_pixels']=int((mid==i).sum())
(a.out/'audit.json').write_text(json.dumps({'materials':records,'unchanged_visibility':checks,'unchanged_alpha':True,'mesh_sha256':json.loads((a.new/'manifest.json').read_text())['mesh_sha256'],'limitations':['Swatches are lit flat test surfaces, not scene crops.','UV and relief scale values are visual tuning, not measured historical material sizes.','Generated normal-map registration remains approximate.']},indent=2))
