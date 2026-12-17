"""Verify the actual RWX portrait pixels and selection/owner gates."""
from pathlib import Path
import json
from PIL import Image, ImageChops
e=Path('evidence')
roster=json.loads(Path('research/faction_roster_v1.json').read_text())['factions']
atlas=Image.open(Path('Campaign')/'faction_portraits_atlas10_48.png').convert('RGB')
box=(236,76,284,124)
for i,f in enumerate(roster):
    frame=atlas.crop((48*i,0,48*(i+1),48))
    for v in (0,1):
        stem=f"atlas10_{f['unit']}_{v}_"
        idle,own,enemy=[Image.open(e/(stem+s+'.png')).convert('RGB') for s in ('idle','own','enemy')]
        assert ImageChops.difference(idle,enemy).getbbox() is None,(f['id'],v,'enemy portrait leak')
        assert ImageChops.difference(idle.crop(box),Image.new('RGB',(48,48),(32,32,32))).getbbox() is None,(f['id'],'idle portrait')
        diff=ImageChops.difference(own.crop(box),frame)
        err=sum(sum(px) for px in diff.getdata())/(48*48*3)
        assert err<4,(f['id'],v,err)
        assert ImageChops.difference(idle,own).getbbox()==box,(f['id'],v,'portrait bounds')
print('ATLAS10_NATIVE_RENDER_PASS 16 own selections, 16 idle and 16 enemy hidden; correct portraits in both slot permutations')
