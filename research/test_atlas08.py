"""Atlas 8 tests: actual V65 tile masks, native image bindings, ground-only clipping and RWX pixels.
Tile water/road classes are a coarse placement proxy, not Android or physical collision proof.
"""
import base64,gzip,hashlib,json,math,struct,sys,xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image,ImageChops

p=Path('Campaign')
manifest=json.loads(Path('research/atlas08_placement.json').read_text())
records=manifest['records']
meta=json.loads(Path('research/settlement_types_v47.json').read_text())['settlements']
coords={x['region_id']:x for x in json.loads(Path('research/settlements_v47.json').read_text())}
assert len(records)==18 and len({r['id'] for r in records})==18
assert {r['id'] for r in records}=={k for k,v in meta.items() if v['kind'] in ('trade_port','gate_pass')}
assert sum(r['kind']=='trade_port' for r in records)==9
assert sum(r['kind']=='gate_pass' for r in records)==9

canonical={'trade_port':((148,128),'6fb320415c4ccbc49cc7b6b279367ce3a0118c0f161762d5802fe6b12e9b0c5f'),
           'temple':((144,128),'ef02ca44f61ad622f617be69192d9576caab3affbed7536abc56d4094a6aad2b'),
           'gate_pass':((160,120),'51dbe0a855f4d78346fcae8b6805e07d47aa3f28bc02bd1a4fe60697f249805e')}
def checked_image(path,size,sha):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==sha,path
    im=Image.open(path); im.load()
    assert im.mode=='RGBA' and im.size==tuple(size),path
    assert not any(a==0 and (r or g or b) for r,g,b,a in im.getdata()),path
    assert not any(a>0 and r>200 and g<45 and b<45 for r,g,b,a in im.getdata()),path
    return im
source={k:checked_image(p/f'settlement_{k}_fixed.png',size,sha) for k,(size,sha) in canonical.items()}
template=(p/'capital.template').read_text()
assert template.count('[decal_resource_trade_port_fixed]')==template.count('[decal_resource_temple_fixed]')==1
assert "image: settlement_temple_fixed.png" in template and "tw3k_kind_temple" in (p/'3k_main_penchang_resource_1.ini').read_text()
gate_template=(p/'gate_pass.template').read_text()
assert gate_template.count('[decal_gatePhysical]')==1 and 'disableAllUnitCollisions: true' in gate_template
assert 'isUnselectable: true' in gate_template and '[hiddenAction_' not in gate_template

root=ET.parse(manifest['map']).getroot()
mw,mh=int(root.get('width')),int(root.get('height'))
assert root.get('tilewidth')==root.get('tileheight')=='20'
def layer(name):
    d=root.find(f"./layer[@name='{name}']/data")
    assert d.get('compression')=='gzip' and d.get('encoding')=='base64'
    raw=gzip.decompress(base64.b64decode(d.text)); assert len(raw)==mw*mh*4
    return struct.unpack(f'<{mw*mh}I',raw)
ground,roads,bridges=(layer(n) for n in ('Ground','Items_roads','Items_bridges'))
water_ids=set()
for ts in root.findall('tileset'):
    for tile in ts.findall('tile'):
        prop=tile.find("./properties/property[@name='water']")
        if prop is not None and prop.get('value')=='true':
            water_ids.add(int(ts.get('firstgid'))+int(tile.get('id')))
assert water_ids
def tilewater(x,y):return (ground[y*mw+x]&0x0fffffff) in water_ids
def tileroad(x,y):return bool(roads[y*mw+x] or bridges[y*mw+x])
def rows_for(x,y,predicate):
    return ','.join(format(sum(1<<i for i in range(17) if predicate(x+i-8,y+j-8)),'x') for j in range(17))
def mask(rows,x,y):
    # coordinates relative to center of catalog tile, half-open 20 px tiles
    i=math.floor((x+170)/20);j=math.floor((y+170)/20)
    assert 0<=i<17 and 0<=j<17
    return bool((int(rows.split(',')[j],16)>>i)&1)
def orient(rec,x,y):
    a=math.radians(10); e=math.radians(60)
    px=x*math.cos(a)-y*math.sin(a);py=(x*math.sin(a)+y*math.cos(a))*math.sin(e)
    b=math.radians(rec['angle'])
    return px*math.cos(b)-py*math.sin(b)+rec['dx'],px*math.sin(b)+py*math.cos(b)+rec['dy']
def cleaned_rotation(im,angle):
    rotated=im.rotate(-angle,resample=Image.Resampling.BICUBIC,expand=True)
    rotated.putdata([(0,0,0,0) if a==0 or (r>200 and g<45 and b<45) else (r,g,b,a) for r,g,b,a in rotated.getdata()])
    return rotated
arch=Image.open('research/atlas08_port_architecture.png').convert('RGBA')
assert arch.size==(240,240)
arch=arch.crop((46,56,194,184))
images={}
for rec in records:
    rid,k=rec['id'],rec['kind']; x,y=rec['tile']; dx,dy=rec['dx'],rec['dy']
    c=coords[rid];assert (c['world_x'],c['world_y'])==(20*x+10,20*y+10),(rid,c)
    assert meta[rid]['kind']==k and 0<=rec['angle']<360 and abs(dx)<=45 and abs(dy)<=45
    assert rec['water_rows']==rows_for(x,y,tilewater),(rid,'V65 water mask changed')
    assert rec['road_rows']==rows_for(x,y,tileroad),(rid,'V65 road mask changed')
    im=images[rid]=checked_image(p/rec['asset'],rec['size'],rec['sha256'])
    w,h=im.size;assert w%2==h%2==0
    alpha=im.getchannel('A')
    assert not alpha.crop((0,0,w,1)).getbbox() and not alpha.crop((0,h-1,w,h)).getbbox()
    assert not alpha.crop((0,0,1,h)).getbbox() and not alpha.crop((w-1,0,w,h)).getbbox()
    s=(p/f'{rid}.ini').read_text()
    assert f'name: tw3k_campaign_{rid}\n' in s and f'image: {rec["asset"]}\n' in s
    assert f'xOffsetAbsolute: {dx}\n' in s and f'yOffsetAbsolute: {dy}\n' in s
    if k=='trade_port':
        assert 'copyFrom: capital.template' in s and 'tw3k_kind_trade_port' in s
        assert f'@global atlas8LabelX: {dx}\n' in s
        assert f'@global atlas8LabelOffset: {rec["label_y"]}\n' in s
        assert f'@global atlas8DetailOffset: {rec["label_y"]-7}\n' in s
        assert rec['label_y']-13>=dy+h//2+6
        # No dirt, shadows or ground transition are left on actual water-class cells.
        rotarch=cleaned_rotation(arch,rec['angle'])
        assert rotarch.size==im.size
        clipped=0; original=cleaned_rotation(source[k],rec['angle'])
        water_rows=rec['water_rows']
        for yy in range(h):
            for xx in range(w):
                if mask(water_rows,xx-w//2+dx,yy-h//2+dy):
                    assert im.getpixel((xx,yy))==rotarch.getpixel((xx,yy)),(rid,xx,yy,'ground on water')
                    clipped+=im.getpixel((xx,yy))!=original.getpixel((xx,yy))
        assert clipped==rec['ground_water_pixels_removed'] and clipped>0,(rid,clipped)
        # Independently re-sample the two canonical projected boat footprints.
        for bx,by,bw,bh in [(95,146,11,25),(145,147,12,26)]:
            nx=max(3,round(bw/4)+1);ny=max(3,round(bh/4)+1)
            for i in range(nx):
                for j in range(ny):
                    qx=bx-120-bw/2+bw*i/(nx-1);qy=by-100-bh/2+bh*j/(ny-1)
                    assert mask(water_rows,*orient(rec,qx,qy)),(rid,'boat footprint not on water')
    else:
        assert 'copyFrom: gate_pass.template' in s and 'tw3k_city' not in s
        assert cleaned_rotation(source[k],rec['angle']).tobytes()==im.tobytes(),(rid,'gate source changed beyond orientation')
        cover=sum(mask(rec['road_rows'],*orient(rec,0,y)) for y in range(-52,56,4))/len(range(-52,56,4))
        assert cover>=.75 and abs(cover-rec['metrics']['road_tile_corridor_coverage'])<.00002,(rid,cover)
print('ATLAS08_ALIGNMENT_PASS',len(records),'actual V65 water/road neighborhoods, all source hashes and bindings')

if len(sys.argv)>1:
    evidence=Path(sys.argv[1]);errors={}
    def scene(stem,suffix):return Image.open(evidence/f'{stem}_{suffix}.png').convert('RGB')
    for rec in records:
        rid=rec['id'];stem='atlas08_'+rid;terrain=scene(stem,'terrain');actual=scene(stem,'0')
        assert terrain.size==actual.size==(700,620)
        src=images[rid];w,h=src.size;x=350+rec['dx']-w//2;y=310+rec['dy']-h//2
        region=(x,y,x+w,y+h)
        expect=terrain.convert('RGBA');expect.alpha_composite(src,(x,y));expect=expect.convert('RGB')
        delta=ImageChops.difference(actual.crop(region),expect.crop(region))
        err=sum(sum(px) for px in delta.getdata())/(w*h*3)
        assert err<4,(rid,err)
        support=src.getchannel('A').point(lambda a:255 if a==0 else 0)
        d=ImageChops.difference(actual.crop(region),terrain.crop(region))
        assert not any(max(px)>2 and m for px,m in zip(d.getdata(),support.getdata())),(rid,'outside sprite alpha')
        if rec['kind']=='gate_pass':
            full=ImageChops.difference(actual,expect)
            assert sum(sum(px) for px in full.getdata())/(700*620*3)<1,(rid,'unexpected UI/art')
            assert ImageChops.difference(actual,scene(stem,'team')).getbbox() is None,(rid,'gate team/selection changed art')
        else:
            ly=310+rec['label_y'];lx=350+rec['dx']
            label_box=(lx-70,ly-13,lx+70,ly+13);assert ly-13>=y+h+6
            assert ImageChops.difference(actual.crop(label_box),terrain.crop(label_box)).getbbox(),(rid,'nameplate missing')
            art_box=(0,0,700,ly-13)
            assert ImageChops.difference(actual,scene(stem,'10')).getbbox() is None,(rid,'level changed fixed art')
            assert ImageChops.difference(actual,scene(stem,'enemy')).getbbox() is None,(rid,'enemy sees owner-only details')
            capture=scene(stem,'capture');own=scene(stem,'own')
            assert ImageChops.difference(actual.crop(art_box),capture.crop(art_box)).getbbox() is None,(rid,'capture changed art')
            assert ImageChops.difference(actual,capture).getbbox() and ImageChops.difference(actual,own).getbbox(),(rid,'badge/detail missing')
        errors[rid]=round(err,3)
    print('ATLAS08_SITE_PIXEL_PASS',errors)
