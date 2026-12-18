'''Split a strict 4x3 equal-cell albedo atlas, no hidden crop or rescaling.''' 
import argparse,json
from pathlib import Path
from PIL import Image
p=argparse.ArgumentParser();p.add_argument('atlas',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
names=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay'];im=Image.open(a.atlas).convert('RGB');w,h=im.size
if w%4 or h%3 or w//4!=h//3:raise SystemExit('Atlas must be exact 4:3 with 4 columns, 3 rows and square cells.')
s=w//4;a.output.mkdir(parents=True,exist_ok=True)
for i,name in enumerate(names):
 x=i%4*s;y=i//4*s;im.crop((x,y,x+s,y+s)).save(a.output/(name+'.png'))
print(json.dumps({'size':s,'materials':names}))
