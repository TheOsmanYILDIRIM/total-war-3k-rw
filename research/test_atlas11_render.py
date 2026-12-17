"""Check ready-state marker, existing portrait/flag preservation and negative cases."""
from pathlib import Path
import json
from PIL import Image,ImageChops
e=Path('evidence')
roster=json.loads(Path('research/faction_roster_v1.json').read_text())['factions']
icon=Image.open('Campaign/settlement_icons.png').convert('RGBA').crop((0,48,24,72))
expected=Image.new('RGBA',(12,12),(32,32,32,255))
expected.alpha_composite(icon.resize((12,12),Image.Resampling.BILINEAR))
box=(254,130,266,142)
for f in roster:
    for v in (0,1):
        base=f"{f['unit']}_{v}_"
        def scene(atlas,state):
            return Image.open(e/f'atlas{atlas}_{base}{state}.png').convert('RGB')
        idle,own=scene(10,'idle'),scene(10,'own')
        ready=scene(11,'ready')
        for state,control in [('enemy',idle),('idle',idle),('uninitialized',own),('cleared',own)]:
            assert ImageChops.difference(scene(11,state),control).getbbox() is None,(f['id'],v,state)
        delta=ImageChops.difference(own,ready).getbbox()
        assert delta and box[0]<=delta[0]<delta[2]<=box[2] and box[1]<=delta[1]<delta[3]<=box[3],(f['id'],v,delta)
        d=ImageChops.difference(ready.crop(box),expected.convert('RGB'))
        assert sum(sum(px) for px in d.getdata())/(12*12*3)<15,(f['id'],v)
print('ATLAS11_NATIVE_RENDER_PASS 16 ready markers, 64 negative cases; unchanged base art')
