"""Verify all resource candidates, produce common game-scale four-phase contact sheets."""
import hashlib,json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np
CHAINS=('farms','livestock','horses','fish')
FIXED=('lumber','tea','spice','silk','iron','copper','jade','salt','tools','craftsmen_armour','craftsmen_weapon','craftsmen_mounts','temple','trade_port','gate_pass')
PHASES=('morning','noon','evening','night')
root,out=map(Path,sys.argv[1:]);out.mkdir()
slots=[(k,i) for k in CHAINS for i in range(6)]+[(k,0) for k in FIXED]
assert len(slots)==39
rows=[];assets=set();mesh_hashes=set()
for kind,i in slots:
    p=root/f'han-resource-{kind}-{i}'
    m=json.loads((p/'manifest.json').read_text());layout=json.loads((p/'layout.json').read_text())
    assert m['resource_kind']==kind and m['tier_id']==i and m['asset_id']==layout['asset_id']
    assert m['source_commit']==__import__('os').environ['GITHUB_SHA'] and m['validated'] and m['lighting_profile']=='han-readable-v2'
    assert m['samples']==64 and m['resolution_percent']==50 and m['export_percent']==25 and m['camera']==[60,10,0]
    assert all(abs(a-2)<.03 for a in m['pixels_per_world_unit'])
    assert hashlib.sha256((p/'scene_mesh.npz').read_bytes()).hexdigest()==m['mesh_sha256']
    with np.load(p/'scene_mesh.npz') as z:
        v=z['triangles'];assert len(v)==m['triangles'] and np.isfinite(v).all()
    assert m['asset_id'] not in assets and m['mesh_sha256'] not in mesh_hashes
    assets.add(m['asset_id']);mesh_hashes.add(m['mesh_sha256'])
    assert len(set(m['outputs'].values()))==4
    for phase in PHASES:
        f=p/(phase+'.png');assert hashlib.sha256(f.read_bytes()).hexdigest()==m['outputs'][f.name]
        with Image.open(f) as im:
            assert im.mode=='RGBA' and list(im.size)==m['canvas'] and im.getbbox()
            alpha=im.getchannel('A');assert alpha.getextrema()==(0,255)
    rows.append((p,m,layout))
    print('HAN_RESOURCE_REVIEW_PASS',m['asset_id'],m['triangles'],m['canvas'])
W=max(m['canvas'][0] for _,m,_ in rows)+20;H=max(m['canvas'][1] for _,m,_ in rows)+34
bg={'morning':(107,110,76),'noon':(113,120,80),'evening':(91,80,61),'night':(40,51,61)}
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',13)
for start in range(0,len(rows),10):
    batch=rows[start:start+10];sheet=Image.new('RGB',(W*4,H*len(batch)),(33,35,32));d=ImageDraw.Draw(sheet)
    for j,(p,m,layout) in enumerate(batch):
        for x,phase in enumerate(PHASES):
            tile=Image.new('RGBA',(W-2,H-23),(*bg[phase],255));im=Image.open(p/(phase+'.png')).convert('RGBA')
            pos=((tile.width-im.width)//2,(tile.height-im.height)//2);tile.alpha_composite(im,pos)
            sheet.paste(tile.convert('RGB'),(x*W+1,j*H+22));d.text((x*W+7,j*H+3),m['asset_id']+' / '+phase,font=font,fill=(235,232,218))
    sheet.save(out/f'resources_{start//10+1:02d}.png',optimize=True)
(out/'manifest.json').write_text(json.dumps({'source_commit':__import__('os').environ['GITHUB_SHA'],'variants':len(rows),'phases':list(PHASES),'sprites':4*len(rows),'assets':[m for _,m,_ in rows]},indent=2))
print('HAN_RESOURCE_LIBRARY_PASS',len(rows),len(rows)*4,flush=True)
