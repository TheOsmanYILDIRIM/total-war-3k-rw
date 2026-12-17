from PIL import Image
from pathlib import Path
import sys,json,hashlib
src=Path(sys.argv[1]); out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
im=Image.open(src).convert('RGB'); assert im.width==2*im.height; cell=im.width/4
ids=['cao_cao','yuan_shao','liu_bei','sun_clan','liu_biao','ma_teng','yi_province','shi_xie']
# Remove original panel dividers, preserve the approved painting and background.
boxes=[(round(x*cell)+6,round(y*cell)+6,round((x+1)*cell)-6,round((y+1)*cell)-6) for y in range(2) for x in range(4)]
manifest={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'records':[{'id':i,'frame':n,'crop':b} for n,(i,b) in enumerate(zip(ids,boxes))],'sheets':{}}
for size in (48,128,256):
 sheet=Image.new('RGBA',(size*8,size))
 for n,b in enumerate(boxes):sheet.paste(im.crop(b).resize((size,size),Image.Resampling.LANCZOS).convert('RGBA'),(n*size,0))
 name=f'faction_portraits_atlas10_{size}.png';p=out/name;sheet.save(p,optimize=True);manifest['sheets'][name]={'size':list(sheet.size),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(out/'atlas10_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
preview=Image.new('RGB',(512,304),(30,30,30)); sheet=Image.open(out/'faction_portraits_atlas10_128.png');small=Image.open(out/'faction_portraits_atlas10_48.png')
for i in range(8):
 x=i%4*128;y=i//4*152;preview.paste(sheet.crop((128*i,0,128*(i+1),128)),(x,y));preview.paste(small.crop((48*i,0,48*(i+1),48)).resize((24,24)),(x+52,y+128))
preview.save(out/'preview.png')
