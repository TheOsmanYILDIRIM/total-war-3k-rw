'''Split supplied exact-grid atlas; modest luminance compression and periodic edge matching.'''
from pathlib import Path
from PIL import Image
import numpy as np, argparse, json
p=argparse.ArgumentParser();p.add_argument('atlas',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
names=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay'];im=Image.open(a.atlas).convert('RGB');w,h=im.size;assert w%4==h%3==0 and w//4==h//3;s=w//4
# preserve hue and average material tone; limit baked microcontrast, particularly for relief-rich materials
strength=[.82,.84,.65,.71,.78,.72,.88,.85,.84,.72,.85,.81];stats=[]
for i,name in enumerate(names):
 x=i%4*s;y=i//4*s;ar=np.asarray(im.crop((x,y,x+s,y+s)),np.float32);lum=ar@np.array([.2126,.7152,.0722]);avg=lum.mean();target=avg+(lum-avg)*strength[i];ar*=target[:,:,None]/np.maximum(lum[:,:,None],1)
 # only narrow edge zones are blended to matching opposite edges, interior unchanged
 n=round(s*.035)
 for axis in (0,1):
  v=np.swapaxes(ar,axis,0);d=(v[-1].copy()-v[0].copy())*.5
  for j in range(n):
   weight=(1-j/n)**2;v[j]+=d*weight;v[-1-j]-=d*weight
 ar=np.uint8(np.clip(np.rint(ar),0,255));Image.fromarray(ar).save(a.out/(name+'.png'));stats.append({'name':name,'size':s,'luminance_contrast_factor':strength[i],'edge_feather_px':n})
(a.out/'preparation.json').write_text(json.dumps(stats,indent=2))
