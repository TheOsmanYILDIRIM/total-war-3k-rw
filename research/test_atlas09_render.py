"""Verify engine rendered faction art against the actual atlas, independent of team."""
from pathlib import Path
import json
from PIL import Image,ImageChops
e=Path('evidence'); p=Path('Campaign')
roster=json.loads(Path('research/faction_roster_v1.json').read_text())['factions']
b=Image.open(p/'faction_banners_atlas09.png');m=Image.open(p/'faction_emblems_atlas09.png')
for i,f in enumerate(roster):
    scenes=[Image.open(e/f"atlas09_{f['unit']}_{v}.png").convert('RGB') for v in range(2)]
    # Exact fixture positions; transparent images composited against the same native background.
    expected=Image.new('RGBA',(360,300),(32,32,32,255))
    expected.alpha_composite(b.crop((56*i,0,56*(i+1),96)),(134,52))
    expected.alpha_composite(m.crop((32*i,0,32*(i+1),32)),(191,84))
    box=(130,48,227,118)
    for im in scenes:
        delta=ImageChops.difference(im.crop(box),expected.convert('RGB').crop(box))
        err=sum(sum(x) for x in delta.getdata())/(delta.width*delta.height*3)
        assert err<4,(f['id'],err)
    assert ImageChops.difference(scenes[0].crop(box),scenes[1].crop(box)).getbbox() is None,f['id']
    badge=(199,120,215,137)
    assert ImageChops.difference(scenes[0].crop(badge),scenes[1].crop(badge)).getbbox(),(f['id'],'native team badge did not change')
print('ATLAS09_NATIVE_RENDER_PASS 8 identities unchanged; 8 native team badges changed')
