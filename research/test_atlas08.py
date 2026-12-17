"""Atlas 8 fixed-camera regression and V65 placement evidence.
Eight local road routes are verified against exact V65 terrain cells and original gate architecture.
Only visual road art and ground transparency change; navigation/pathing is not certified.
"""
from pathlib import Path
from PIL import Image,ImageChops
import base64,gzip,hashlib,json,math,struct,sys,xml.etree.ElementTree as ET
import numpy as np
from atlas08_fixed_front import build_port,split_source,stored_water,visual_water,tile_mask
from test_atlas08_gate_roads import verify_gate_roads,verify_rendered_route
p=Path('Campaign'); research=Path('research')
manifest=json.loads((research/'atlas08_placement.json').read_text());records=manifest['records']
meta=json.loads((research/'settlement_types_v47.json').read_text())['settlements']
coords={x['region_id']:x for x in json.loads((research/'settlements_v47.json').read_text())}
assert len(records)==18 and len({r['id'] for r in records})==18
assert {r['id'] for r in records}=={k for k,v in meta.items() if v['kind'] in ('trade_port','gate_pass')}
assert sum(r['kind']=='trade_port' for r in records)==9 and sum(r['kind']=='gate_pass' for r in records)==9
canonical={'trade_port':((148,128),'6fb320415c4ccbc49cc7b6b279367ce3a0118c0f161762d5802fe6b12e9b0c5f'),'temple':((144,128),'ef02ca44f61ad622f617be69192d9576caab3affbed7536abc56d4094a6aad2b'),'gate_pass':((160,120),'51dbe0a855f4d78346fcae8b6805e07d47aa3f28bc02bd1a4fe60697f249805e')}
def checked_image(path,size,sha):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==sha,path
    im=Image.open(path);im.load();assert im.mode=='RGBA' and im.size==tuple(size),path
    a=np.asarray(im);assert not np.any((a[:,:,3]==0)&np.any(a[:,:,:3]!=0,axis=2)),path
    assert not np.any((a[:,:,3]>0)&(a[:,:,0]>200)&(a[:,:,1]<45)&(a[:,:,2]<45)),path
    return im
source={k:checked_image(p/f'settlement_{k}_fixed.png',size,sha) for k,(size,sha) in canonical.items()}
archpath=research/'atlas08_port_architecture.png';basepath=research/'atlas08_port_base.png'
assert hashlib.sha256(archpath.read_bytes()).hexdigest()==manifest['port_architecture_sha256']
assert hashlib.sha256(basepath.read_bytes()).hexdigest()==manifest['port_base_sha256']
parts=split_source(archpath);base=np.array(Image.open(basepath).convert('RGBA'))
template=(p/'capital.template').read_text();assert template.count('[decal_resource_trade_port_fixed]')==template.count('[decal_resource_temple_fixed]')==1
assert 'image: settlement_temple_fixed.png' in template and 'tw3k_kind_temple' in (p/'3k_main_penchang_resource_1.ini').read_text()
gate_template=(p/'gate_pass.template').read_text();assert gate_template.count('[decal_gatePhysical]')==1 and 'disableAllUnitCollisions: true' in gate_template and 'isUnselectable: true' in gate_template and '[hiddenAction_' not in gate_template
for kind in ('trade_port','temple'):
    section=template.split(f'[decal_resource_{kind}_fixed]\n',1)[1].split('\n[',1)[0]
    assert 'alwaysStartDirAtZero: true' in section and 'dirOffset:' not in section and 'imageScale: 1' in section
assert 'alwaysStartDirAtZero: true' in gate_template and 'dirOffset:' not in gate_template and 'imageScale: 1' in gate_template
root=ET.parse(manifest['map']).getroot();mw,mh=int(root.get('width')),int(root.get('height'))
assert root.get('tilewidth')==root.get('tileheight')=='20'
def layer(name):
    d=root.find(f"./layer[@name='{name}']/data");assert d.get('compression')=='gzip' and d.get('encoding')=='base64'
    raw=gzip.decompress(base64.b64decode(d.text));assert len(raw)==mw*mh*4;return struct.unpack(f'<{mw*mh}I',raw)
ground,roads,bridges=(layer(n) for n in ('Ground','Items_roads','Items_bridges'))
water_ids=set()
for ts in root.findall('tileset'):
    for tile in ts.findall('tile'):
        prop=tile.find("./properties/property[@name='water']")
        if prop is not None and prop.get('value')=='true':water_ids.add(int(ts.get('firstgid'))+int(tile.get('id')))
assert water_ids
def tilewater(x,y):return (ground[y*mw+x]&0x0fffffff) in water_ids
def tileroad(x,y):return bool(roads[y*mw+x] or bridges[y*mw+x])
def rows_for(x,y,predicate):return ','.join(format(sum(1<<i for i in range(17) if predicate(x+i-8,y+j-8)),'x') for j in range(17))
local_routes=verify_gate_roads(root,records,source['gate_pass'])
images={};review=[];water_checks={};gate_coverage={}
for rec in records:
    rid,k=rec['id'],rec['kind'];x,y=rec['tile'];dx,dy=rec['dx'],rec['dy'];c=coords[rid]
    assert (c['world_x'],c['world_y'])==(20*x+10,20*y+10) and meta[rid]['kind']==k
    assert rec['angle']==0 and abs(dx)<=35 and abs(dy)<=35
    assert rec['water_rows']==rows_for(x,y,tilewater) and rec['road_rows']==rows_for(x,y,tileroad),(rid,'V65 neighborhood changed')
    im=images[rid]=checked_image(p/rec['asset'],rec['size'],rec['sha256']);w,h=im.size;assert w%2==h%2==0
    alpha=im.getchannel('A');assert not alpha.crop((0,0,w,1)).getbbox() and not alpha.crop((0,h-1,w,h)).getbbox() and not alpha.crop((0,0,1,h)).getbbox() and not alpha.crop((w-1,0,w,h)).getbbox()
    s=(p/f'{rid}.ini').read_text();assert f'name: tw3k_campaign_{rid}\n' in s and f'image: {rec["asset"]}\n' in s and 'dirOffset:' not in s
    assert f'xOffsetAbsolute: {dx}\n' in s and f'yOffsetAbsolute: {dy}\n' in s
    if k=='trade_port':
        assert 'copyFrom: capital.template' in s and 'tw3k_kind_trade_port' in s
        assert f'@global atlas8LabelX: {dx}\n' in s and f'@global atlas8LabelOffset: {rec["label_y"]}\n' in s and f'@global atlas8DetailOffset: {rec["label_y"]-7}\n' in s
        assert rec['label_y']-13>=dy+h//2+6
        rebuilt,metrics=build_port(rec,parts,base,stored_water(rec));assert rebuilt.size==im.size and rebuilt.tobytes()==im.tobytes(),(rid,'fixed-view source reproduction')
        water_checks[rid]=metrics
    else:
        assert 'copyFrom: gate_pass.template' in s and 'tw3k_city' not in s
        if rid in local_routes:
            assert rec['road_route_mode']=='local_pixel_route' and not rec['requires_local_road_review']
        else:
            assert rec['asset']=='settlement_gate_pass_fixed.png' and im.tobytes()==source[k].tobytes(),(rid,'gate pixels changed')
        # Preserve actual road metrics as an explicit open design constraint. A rotating bitmap is not an acceptable way to pass it.
        a=math.radians(10);e=math.radians(60);road=tile_mask(rec['road_rows'])
        q=[(math.floor(-v*math.sin(a)+dx+170),math.floor(v*math.cos(a)*math.sin(e)+dy+170)) for v in range(-52,56,4)]
        coverage=sum(bool(road[yy,xx]) for xx,yy in q)/len(q)
        assert abs(coverage-rec['road_corridor_coverage'])<.00002,(rid,coverage)
        if rid not in local_routes:
            assert rec['requires_local_road_review']==(coverage<.75)
            if coverage<.75:review.append(rid)
        gate_coverage[rid]=round(coverage,5)
        water=stored_water(rec)|tile_mask(rec['water_rows']);x0=170+dx-w//2;y0=170+dy-h//2
        assert not (np.asarray(alpha)>0)[water[y0:y0+h,x0:x0+w]].any(),(rid,'gate over water')
assert not list(p.glob('settlement_3k_dlc06_*_pass_atlas08.png')), 'obsolete rotated gate textures still present'
print('ATLAS08_FIXED_CAMERA_PASS',len(records),'nine ports fixed-facing; gate architecture unchanged; eight local roadground derivatives')
print('ATLAS08_PORT_WATER_PASS',water_checks)
assert not review,review
print('ATLAS08_GATE_ROAD_ALIGNMENT_PASS',len(local_routes),'pixel-connected local routes; Jiameng original',gate_coverage)
if len(sys.argv)>1:
    evidence=Path(sys.argv[1]);errors={}
    def scene(stem,suffix):return Image.open(evidence/f'{stem}_{suffix}.png').convert('RGB')
    for rec in records:
        rid=rec['id'];stem='atlas08_'+rid;terrain=scene(stem,'terrain');actual=scene(stem,'0');assert terrain.size==actual.size==(700,620)
        assert np.array_equal(visual_water(terrain,rec['water_rows']),stored_water(rec)),(rid,'actual terrain visual-water mask changed')
        src=images[rid];w,h=src.size;x=350+rec['dx']-w//2;y=310+rec['dy']-h//2;region=(x,y,x+w,y+h)
        expected=terrain.convert('RGBA');expected.alpha_composite(src,(x,y));expected=expected.convert('RGB')
        delta=ImageChops.difference(actual.crop(region),expected.crop(region));err=sum(sum(px) for px in delta.getdata())/(w*h*3);assert err<4,(rid,err)
        support=src.getchannel('A').point(lambda a:255 if a==0 else 0);d=ImageChops.difference(actual.crop(region),terrain.crop(region))
        assert not any(max(px)>2 and m for px,m in zip(d.getdata(),support.getdata())),(rid,'outside sprite alpha')
        if rec['kind']=='gate_pass':
            full=ImageChops.difference(actual,expected);assert sum(sum(px) for px in full.getdata())/(700*620*3)<1,(rid,'unexpected UI/art')
            assert ImageChops.difference(actual,scene(stem,'team')).getbbox() is None,(rid,'gate team/selection changed art')
            if rid in local_routes:verify_rendered_route(local_routes[rid],terrain,actual)
        else:
            ly=310+rec['label_y'];lx=350+rec['dx'];label_box=(lx-70,ly-13,lx+70,ly+13);assert ly-13>=y+h+6
            assert ImageChops.difference(actual.crop(label_box),terrain.crop(label_box)).getbbox(),(rid,'nameplate missing')
            art_box=(0,0,700,ly-13)
            assert ImageChops.difference(actual,scene(stem,'10')).getbbox() is None,(rid,'level changed fixed art')
            assert ImageChops.difference(actual,scene(stem,'enemy')).getbbox() is None,(rid,'enemy sees owner-only details')
            capture=scene(stem,'capture');own=scene(stem,'own')
            assert ImageChops.difference(actual.crop(art_box),capture.crop(art_box)).getbbox() is None,(rid,'capture changed art')
            assert ImageChops.difference(actual,capture).getbbox() and ImageChops.difference(actual,own).getbbox(),(rid,'badge/detail missing')
        errors[rid]=round(err,3)
    print('ATLAS08_SITE_PIXEL_PASS',errors)
