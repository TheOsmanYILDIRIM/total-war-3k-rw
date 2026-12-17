"""Extract approved Atlas 9 without changing its faction color palette."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from scipy.ndimage import label, binary_dilation
from PIL import Image
IDS=['cao_cao','yuan_shao','liu_bei','sun_clan','liu_biao','ma_teng','yi_province','shi_xie']
def build(src,out):
    out.mkdir(parents=True,exist_ok=True)
    arr=np.array(Image.open(src).convert('RGBA')); h,w=arr.shape[:2]
    banners=Image.new('RGBA',(56*8,96));emblems=Image.new('RGBA',(32*8,32)); records=[]
    for i,id in enumerate(IDS):
        row,col=divmod(i,4); cell=arr[round(row*h/2):round((row+1)*h/2),round(col*w/4):round((col+1)*w/4)].copy()
        labels,n=label(cell[:,:,3]>32); counts=np.bincount(labels.ravel()); idx=sorted(np.argsort(counts[1:])[-2:]+1,key=lambda k:np.where(labels==k)[1].mean()); assert counts[idx[0]]>50000 and counts[idx[1]]>12000
        rec={'id':id,'frame':i}
        for k,kind,frame,sheet in zip(idx,['banner','emblem'],[(56,96),(32,32)],[banners,emblems]):
            core=labels==k; support=binary_dilation(core,iterations=2); a=cell.copy();a[~support]=0
            # Source solid pixels are typically alpha 253; restore opaque interiors, remove nearly invisible matte.
            a[:,:,3]=np.minimum(255,np.rint(a[:,:,3].astype(float)*255/253)).astype('uint8'); a[a[:,:,3]<12]=0
            r,g,b=a[:,:,:3].astype(int).transpose(2,0,1); fringe=(r>200)&((g<80)&(b<80)|(g>180)&(b<60)); a[fringe&(a[:,:,3]<64)]=0
            a[a[:,:,3]==0]=0
            im=Image.fromarray(a);im=im.crop(im.getbbox()); im.thumbnail((frame[0]-2,frame[1]-2),Image.Resampling.LANCZOS)
            canvas=Image.new('RGBA',frame);canvas.paste(im,((frame[0]-im.width)//2,(frame[1]-im.height)//2)); z=np.array(canvas); z[z[:,:,3]==0]=0; canvas=Image.fromarray(z)
            sheet.paste(canvas,(i*frame[0],0));canvas.save(out/f'faction_{id}_{kind}.png');rec[kind]={'size':list(frame),'bbox':list(canvas.getbbox())}
        records.append(rec)
    manifest={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'source_size':[w,h],'records':records,'sheets':{}}
    for name,im in [('faction_banners_atlas09.png',banners),('faction_emblems_atlas09.png',emblems)]:
        im.save(out/name);manifest['sheets'][name]={'size':list(im.size),'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest()}
    (out/'atlas09_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    prev=Image.new('RGB',(8*100,180),(57,66,48))
    for i in range(8):
        for sheet,fw,fh,y in [(banners,56,96,12),(emblems,32,32,120)]:
            a=sheet.crop((i*fw,0,(i+1)*fw,fh));prev.paste(a,(i*100+(100-fw)//2,y),a)
    prev.save(out/'preview.png')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);a=p.parse_args();build(a.source,a.output)
