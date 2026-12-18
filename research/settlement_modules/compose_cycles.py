"""Compose real Cycles passes into a shared-pivot decal and independent RGBA layers."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from PIL import Image


def overlay(base, target):
    """Minimal straight-alpha RGB layer that reconstructs target over opaque base."""
    b=np.asarray(base,dtype=np.float32)/255; t=np.asarray(target,dtype=np.float32)/255; delta=t-b
    alpha=np.maximum(np.max(np.maximum(delta,0)/np.maximum(1-b,1e-6),axis=-1),np.max(np.maximum(-delta,0)/np.maximum(b,1e-6),axis=-1))
    alpha=np.clip(alpha,0,1);rgb=np.clip(b+delta/np.maximum(alpha[:,:,None],1e-6),0,1)
    rgb[alpha<1e-6]=0
    return Image.fromarray(np.rint(np.dstack([rgb,alpha])*255).astype(np.uint8),'RGBA')


def compose(root, inputs):
    meta=json.loads((root/'manifest.json').read_text());W,H=meta['canvas'];source=Image.open(inputs/'inputs/compact/ground.png').convert('RGBA');assert source.size==(W,H)
    rs=Image.Resampling.LANCZOS
    def load(name):
        with Image.open(root/(name+'.png')) as im:
            assert im.size==(W*meta['resolution_percent']//100,H*meta['resolution_percent']//100),(name,im.size)
            return im.convert('RGBA').resize((W,H),rs)
    arch=load('architecture');base=load('ground_baseline');lit=load('ground_with_occlusion');catcher=load('shadow_catcher')
    mask=source.getchannel('A');assert max(arch.getchannel('A').getextrema())==255 and arch.getchannel('A').getextrema()[0]==0
    assert base.getchannel('A').getextrema()[0]>=250 and lit.getchannel('A').getextrema()[0]>=250
    assert catcher.getchannel('A').getextrema()[0]==0 and catcher.getchannel('A').getextrema()[1]>0
    # Baseline terrain and actual physically lit terrain are retained separately.
    ground=base.copy();ground.putalpha(mask);ground.save(root/'ground.png')
    ground_lit=lit.copy();ground_lit.putalpha(mask);ground_lit.save(root/'ground_lit.png')
    # Shadow receiver is independently reusable; actual ground lighting includes bounce and local lamp spill.
    catcher.save(root/'shadow.png');shadow_effect=overlay(base.convert('RGB'),lit.convert('RGB'));shadow_effect.save(root/'ground_lighting_delta.png')
    # External terrain receives catcher; within the existing city footprint use actual lit ground.
    decal=Image.alpha_composite(Image.alpha_composite(catcher,ground_lit),arch);decal.save(root/'decal.png')
    arch.save(root/'architecture.png')
    if (root/'architecture_unlit.png').exists():
        unlit=load('architecture_unlit');unlit.save(root/'architecture_unlit.png')
        em=overlay(unlit.convert('RGB'),arch.convert('RGB'));e=np.asarray(em).copy();a0=np.asarray(unlit.getchannel('A'));a1=np.asarray(arch.getchannel('A'));e[:,:,3]=np.minimum(e[:,:,3],np.minimum(a0,a1));e[(a0==0)&(a1>0)]=np.asarray(arch)[(a0==0)&(a1>0)];Image.fromarray(e).save(root/'emission_delta.png')
    # Game preview on real grass source, no screenshot/UI dependency.
    grass=np.asarray(Image.open(next((inputs/'inputs/work').glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'))
    yy,xx=np.indices((H,W));r=np.radians(10);R=np.array([np.cos(r),np.sin(r)]);U=np.array([-np.sin(r),np.cos(r)])*np.sin(np.radians(60));xy=np.linalg.inv(np.stack([R,-U])*8)@np.stack([xx-meta['pivot'][0],yy-meta['pivot'][1]]).reshape(2,-1);x,y=xy.reshape(2,H,W);bg=grass[np.mod(np.floor(y*3).astype(int),grass.shape[0]),np.mod(np.floor(x*3).astype(int),grass.shape[1])].astype(np.float32)/255
    gain=np.array(meta['terrain_gain']);b=np.where(bg<=.04045,bg/12.92,((bg+.055)/1.055)**2.4)*gain;rgb=np.where(b<=.0031308,b*12.92,1.055*np.maximum(b,0)**(1/2.4)-.055);background=Image.fromarray(np.uint8(np.clip(rgb*255,0,255))).convert('RGBA');preview=Image.alpha_composite(background,decal);bb=arch.getbbox();crop=(max(0,bb[0]-80),max(0,bb[1]-80),min(W,bb[2]+80),min(H,bb[3]+80));preview.crop(crop).convert('RGB').save(root/'detail.jpg',quality=95)
    preview.resize((round(W*1.9/8),round(H*1.9/8)),rs).convert('RGB').save(root/'game_scale.jpg',quality=95)
    files=['architecture.png','ground.png','ground_lit.png','shadow.png','ground_lighting_delta.png','decal.png','detail.jpg','game_scale.jpg']
    if (root/'emission_delta.png').exists():files+=['architecture_unlit.png','emission_delta.png']
    meta['outputs']={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files};meta['architecture_bbox']=list(bb);meta['limitations']=['Offline render, not a live game test','Light positions inherited from approximate facade candidates','Ground catcher is a separate compositing layer; color depends on terrain']
    (root/'manifest.json').write_text(json.dumps(meta,indent=2));print('Verified phase layers',meta['phase'],bb,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--render',type=Path,required=True);p.add_argument('--inputs',type=Path,required=True);a=p.parse_args();compose(a.render,a.inputs)
