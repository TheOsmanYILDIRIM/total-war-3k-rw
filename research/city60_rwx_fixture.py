"""Create a small native TMX fixture from actual V65 terrain, without changing campaign files."""
from pathlib import Path
from PIL import Image
import array, base64, bisect, gzip, hashlib, io, json, struct, sys, xml.etree.ElementTree as ET, zlib
from functools import lru_cache
out=Path(sys.argv[1]); mod=Path(sys.argv[2]); out.mkdir(exist_ok=True,parents=True)
p=Path('maps/Three_Kingdoms_V65_Full.tmx')
root=ET.parse(p).getroot()
w,h=int(root.get('width')),int(root.get('height'))
assert (w,h)==(892,702) and root.get('tilewidth')=='20'
sets=[]
for ts in root.findall('tileset'):
    im=Image.open(p.parent/ts.find('image').get('source')).convert('RGBA')
    sets.append((int(ts.get('firstgid')),im,int(ts.get('columns'))))
starts=[s[0] for s in sets]
@lru_cache(maxsize=2000)
def tile(raw):
    gid=raw&0x0fffffff
    first,im,cols=sets[bisect.bisect_right(starts,gid)-1]
    i=gid-first; x=i%cols*20; y=i//cols*20
    t=im.crop((x,y,x+20,y+20))
    if raw&0x20000000:t=t.transpose(Image.Transpose.TRANSPOSE)
    if raw&0x80000000:t=t.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if raw&0x40000000:t=t.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return t
layers=[]
for el in root.findall('layer'):
    name=el.get('name')
    print('source layer',name)
    if name.lower() in ('units','items','pathingoverride','set','set-disabled'):continue
    d=el.find('data')
    if d.get('encoding')=='csv': vals=[int(x.strip()) for x in d.text.split(',') if x.strip()]
    else:
        b=base64.b64decode(d.text)
        b=gzip.decompress(b) if d.get('compression')=='gzip' else zlib.decompress(b) if d.get('compression')=='zlib' else b
        vals=struct.unpack('<'+'I'*(w*h),b)
    assert len(vals)==w*h
    layers.append((name,vals))
assert layers and layers[0][0].lower()=='ground'
r=next(x for x in json.loads(Path('research/settlements_v47.json').read_text()) if x['region_id']=='3k_main_chenjun_capital')
cw,ch=25,19
x0,y0=r['cell_x']-cw//2,r['cell_y']-ch//2
assert x0>=0 and y0>=0 and x0+cw<=w and y0+ch<=h
atlas=Image.new('RGBA',(500,380)); ids=[]; seen={}
for y in range(ch):
    for x in range(cw):
        j=(y0+y)*w+x0+x
        im=Image.new('RGBA',(20,20))
        for _,vals in layers:
            if vals[j]&0x0fffffff:im.alpha_composite(tile(vals[j]))
        key=im.tobytes()
        if key not in seen:
            k=len(seen);seen[key]=k+1;atlas.paste(im,(k%cw*20,k//cw*20))
        ids.append(seen[key])
buf=io.BytesIO();atlas.save(buf,format='PNG')
m=ET.Element('map',version='1.0',orientation='orthogonal',width=str(cw),height=str(ch),tilewidth='20',tileheight='20')
ts=ET.SubElement(m,'tileset',firstgid='1',name='v65_crop',tilewidth='20',tileheight='20',tilecount=str(cw*ch),columns=str(cw))
ps=ET.SubElement(ts,'properties');ET.SubElement(ps,'property',name='embedded_png',value=base64.b64encode(buf.getvalue()).decode())
ET.SubElement(ts,'image',source='v65_crop.png',width='500',height='380')
for name,values in [('Ground',ids),('Items',[0]*(cw*ch))]:
    layer=ET.SubElement(m,'layer',name=name,width=str(cw),height=str(ch))
    data=ET.SubElement(layer,'data',encoding='base64',compression='zlib')
    data.text=base64.b64encode(zlib.compress(struct.pack('<'+'I'*len(values),*values))).decode()
ET.ElementTree(m).write(out/'city60.tmx',encoding='utf-8',xml_declaration=True)
b=base64.b64decode(Path('research/city60-test.b64').read_text())
assert hashlib.sha256(b).hexdigest()=='33ad15b212f502bc4f1096e9d7b6894a0f49b37078686dabf3615aff3ad345e1'
(mod/'city60.png').write_bytes(b)
im=Image.open(io.BytesIO(b));assert im.size==(80,66)
src=(mod/'3k_main_chenjun_capital.ini').read_text()
for size in (60,80,100):
    variant=src.replace('name: tw3k_campaign_3k_main_chenjun_capital','name: tw3k_city60_'+str(size))
    variant+='\n[decal_city60Test]\nlayer: onTop\nalwaysStartDirAtZero: true\nonlyOnNonPreview: true\nimage: city60.png\nimageScale: '+str(size/80)+'\nyOffsetAbsolute: -14\norder: 0\n'
    (mod/('city60_'+str(size)+'.ini')).write_text(variant)
print('CROP',x0,y0,cw,ch,'unique terrain tiles',len(seen),'sprite bytes',len(b))
