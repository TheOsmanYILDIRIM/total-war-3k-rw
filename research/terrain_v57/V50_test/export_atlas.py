"""Export all 16 V50 macro patterns at every exact 480px material phase."""
from pathlib import Path
import json
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parent
ctx={'__file__':str(ROOT/'build_preview.py')}
exec((ROOT/'build_preview.py').read_text().split('# Make a separate compact')[0],ctx)
N=60; T=20; phases=ctx['PER']//N
unique={}; tiles=[]; mapping={}
for k in range(16):
 for y in range(phases):
  for x in range(phases):
   m=ctx['tile'](k,x,y); ids=[]
   for j in range(3):
    for i in range(3):
     t=m[j*T:(j+1)*T,i*T:(i+1)*T]; key=t.tobytes()
     if key not in unique: unique[key]=len(tiles);tiles.append(t.copy())
     ids.append(unique[key])
   recovered=np.block([[tiles[ids[j*3+i]].transpose(2,0,1) for i in range(3)] for j in range(3)]).transpose(1,2,0)
   assert np.array_equal(m,recovered)
   mapping[f'{k}:{x}:{y}']=ids
cols=64; atlas=Image.new('RGB',(cols*T,((len(tiles)+cols-1)//cols)*T))
for i,t in enumerate(tiles):atlas.paste(Image.fromarray(t),(i%cols*T,i//cols*T))
atlas.save(ROOT/'V50_native_atlas.png')
(ROOT/'V50_native_mapping.json').write_text(json.dumps({'key':'pattern:phaseX:phaseY','tile_px':T,'macro_px':N,'phase_count':phases,'columns':cols,'unique_tiles':len(tiles),'macros':mapping},indent=2))
print('V50',len(mapping),'macros',len(tiles),'unique native tiles',atlas.size)
