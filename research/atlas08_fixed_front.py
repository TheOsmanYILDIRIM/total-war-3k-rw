"""Rebuild Atlas 8 port decals from the approved fixed-view source, using integer translations only.
No projected artwork rotation, mirror, resampling or camera roll. The actual map is not edited.
The stored visual-water mask is derived from the exact RWX terrain crop and verified by the probe.
"""
from pathlib import Path
import base64, zlib, hashlib
import numpy as np
from PIL import Image
from scipy.ndimage import label, distance_transform_edt, binary_dilation
N=340; C=170; A=120
PARTS=('land','dock','boat1','boat2')
def sha256(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def tile_mask(rows):
    return np.repeat(np.repeat(np.array([[(int(v,16)>>i)&1 for i in range(17)] for v in rows.split(',')],bool),20,0),20,1)
def visual_water(terrain,rows):
    rgb=np.array(terrain.convert('RGB'))[140:480,180:520].astype(int)
    assert rgb.shape==(N,N,3)
    return ((rgb[:,:,2]>rgb[:,:,0]+5)&(rgb[:,:,1]>rgb[:,:,0]+5))&binary_dilation(tile_mask(rows),iterations=12)
def stored_water(rec):
    b=zlib.decompress(base64.b64decode(rec['visual_water_mask_zlib_b64']))
    assert len(b)==N*N//8
    return np.unpackbits(np.frombuffer(b,dtype=np.uint8)).reshape(N,N).astype(bool)
def split_source(path):
    arch=np.array(Image.open(path).convert('RGBA')); assert arch.shape==(240,240,4)
    al=arch[:,:,3]; lab,n=label(al>=220); assert n==8
    seeds={'land':[(90,85),(155,100),(80,110),(96,124),(146,132)],'dock':[(115,138)],'boat1':[(88,155)],'boat2':[(137,162)]}
    seed=np.zeros_like(lab)
    for i,name in enumerate(PARTS,1):
        for x,y in seeds[name]:
            v=lab[y,x]; assert v>0 and not np.any((lab==v)&(seed!=0)),(name,x,y)
            seed[lab==v]=i
    _,idx=distance_transform_edt(seed==0,return_indices=True)
    assignment=seed[idx[0],idx[1]]; parts={}
    for i,name in enumerate(PARTS,1):
        b=arch.copy(); b[assignment!=i]=0; b[al==0]=0; parts[name]=b
    assert np.array_equal(np.sum(np.stack(list(parts.values())),axis=0).astype('uint8'),np.where(al[:,:,None]>0,arch,0))
    return parts

def translated_points(part,shift,threshold):
    y,x=np.where(part[:,:,3]>threshold)
    xx=x+C-A+int(shift[0]); yy=y+C-A+int(shift[1])
    assert min(xx)>=0 and max(xx)<N and min(yy)>=0 and max(yy)<N
    return yy,xx

def build_port(rec,parts,base,water):
    assert rec['angle']==0 and rec['dx']==rec['dy']==0 and set(rec['parts'])==set(PARTS)
    tile=tile_mask(rec['water_rows']); canvas=Image.new('RGBA',(N,N))
    base=base.copy(); base[base[:,:,3]==0,:3]=0
    dist=distance_transform_edt(~(parts['land'][:,:,3]>0)); factor=np.clip((32-dist)/12,0,1); factor=factor*factor*(3-2*factor)
    base[:,:,3]=np.round(base[:,:,3]*factor).astype('uint8');base[base[:,:,3]==0,:3]=0
    lx,ly=rec['parts']['land'];canvas.alpha_composite(Image.fromarray(base),(C-A+lx,C-A+ly))
    b=np.array(canvas);dist=distance_transform_edt(~(water|tile));fade=np.clip(dist/4,0,1);fade=fade*fade*(3-2*fade)
    b[:,:,3]=np.round(b[:,:,3]*fade).astype('uint8');b[b[:,:,3]==0,:3]=0
    assert not b[:,:,3][water|tile].any(), 'ground on water'
    canvas=Image.fromarray(b); occupied=np.zeros((N,N),np.uint8); water_fractions={}
    for name in PARTS:
        shift=rec['parts'][name]; assert all(isinstance(v,int) for v in shift)
        y,x=translated_points(parts[name],shift,127);occupied[y,x]+=1
        y,x=translated_points(parts[name],shift,100);water_fractions[name]=float(water[y,x].mean())
        canvas.alpha_composite(Image.fromarray(parts[name]),(C-A+shift[0],C-A+shift[1]))
    assert occupied.max()==1, 'overlapping opaque source objects'
    assert water_fractions['land']==0 and water_fractions['boat1']==water_fractions['boat2']==1, water_fractions
    assert 0.1<water_fractions['dock']<.9,water_fractions
    final=np.array(canvas);final[final[:,:,3]==0,:3]=0
    # Opaque objects have priority over antialiased fringes of adjacent pieces.
    for name in PARTS:
        sy,sx=np.where(parts[name][:,:,3]==255);dx,dy=rec['parts'][name]
        final[sy+C-A+dy,sx+C-A+dx]=parts[name][sy,sx]
    # Each fully opaque architectural pixel survives byte-identically. No filtering or rotation.
    for name in PARTS:
        sy,sx=np.where(parts[name][:,:,3]==255);dx,dy=rec['parts'][name]
        yy,xx=sy+C-A+dy,sx+C-A+dx
        assert np.array_equal(final[yy,xx],parts[name][sy,sx]),(rec['id'],name,'source opaque pixels changed')
    # Remove only residual chroma-key red fringe from the approved alpha extraction.
    matte=(final[:,:,3]>0)&(final[:,:,0]>200)&(final[:,:,1]<45)&(final[:,:,2]<45)
    assert not np.any(matte&(final[:,:,3]>=128)), "opaque red architecture must not be removed"
    final[matte]=0
    bb=Image.fromarray(final).getbbox();rx=max(C-bb[0],bb[2]-C)+2;ry=max(C-bb[1],bb[3]-C)+2
    assert rx<C and ry<C
    return Image.fromarray(final).crop((C-rx,C-ry,C+rx,C+ry)),water_fractions
