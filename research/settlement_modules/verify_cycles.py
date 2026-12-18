"""Check phase provenance and assemble visual review; no fire effects or game writes."""
import argparse, hashlib, json
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
PHASES=['morning','noon','evening','night']
def main(root):
    rows=[json.loads((root/p/'manifest.json').read_text()) for p in PHASES]
    assert [m['phase'] for m in rows]==PHASES and all(m['engine']=='CYCLES' for m in rows)
    for k in ('mesh_sha256','camera','canvas','pivot','samples','resolution_percent','source_commit','triangles','materials'):
        assert all(m[k]==rows[0][k] for m in rows),k
    assert all(m.get('tier_id')==rows[0].get('tier_id') for m in rows)
    assert len({tuple(m['plan_light']) for m in rows})==4
    assert len({m['outputs']['shadow.png'] for m in rows})==4
    assert rows[-1]['lantern_count']>0 and all(m['lantern_count']==0 for m in rows[:-1])
    assert rows[-1]['outputs']['architecture.png']!=rows[-1]['outputs']['architecture_unlit.png']
    for p,m in zip(PHASES,rows):
        for n,h in m['outputs'].items():
            f=root/p/n;assert hashlib.sha256(f.read_bytes()).hexdigest()==h,(p,n)
            with Image.open(f) as im:
                im.verify()
                if n.endswith('.png'):assert im.size==tuple(m['canvas']) and im.mode=='RGBA',(p,n)
    ims=[Image.open(root/p/'detail.jpg').convert('RGB') for p in PHASES];sheet=Image.new('RGB',(1600,1200),(26,28,31));d=ImageDraw.Draw(sheet)
    for i,(p,im) in enumerate(zip(PHASES,ims)):
        im.thumbnail((790,555));x=i%2*800;y=i//2*600;sheet.paste(im,(x+(800-im.width)//2,y+30+(555-im.height)//2));d.text((x+16,y+10),p.upper(),fill='white')
    sheet.save(root/'daynight_comparison.jpg',quality=95)
    (root/'render_manifest.json').write_text(json.dumps({'phases':rows,'validated':True},indent=2))
    print('All four Cycles phases verified',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
