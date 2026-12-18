'''Prepare generated OpenGL +Y normal map, preserving grid and avoiding color-space conversion.''' 
import argparse,json
from pathlib import Path
import numpy as np,cv2
from PIL import Image
MAT=['plaster','timber','roof_tile','thatch','rammed_earth','stone','cloth','dark_wood','wood_plank','roof_ridge','red_timber','furnace_clay']
STRENGTH=[.57,.60,.65,.63,.52,.78,.25,.58,.60,.60,.48,.52]
def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-7)
def prepare(src,albedo,out):
 out.mkdir(parents=True,exist_ok=True);im=np.asarray(Image.open(src).convert('RGB'),np.float32);a=np.asarray(Image.open(albedo).convert('RGB'),np.float32);h,w=im.shape[:2];assert im.shape==a.shape and w%4==h%3==0 and w//4==h//3;s=w//4;report=[];atlas=np.zeros(im.shape,np.uint8)
 for i,name in enumerate(MAT):
  y=i//4*s;x=i%4*s;n=im[y:y+s,x:x+s]/127.5-1;rgb=a[y:y+s,x:x+s]/255;lum=rgb@np.array([.2126,.7152,.0722]);edge=cv2.GaussianBlur(np.hypot(cv2.Sobel(lum,cv2.CV_64F,1,0),cv2.Sobel(lum,cv2.CV_64F,0,1)),(0,0),2);slope=cv2.GaussianBlur(np.linalg.norm(n[:,:,:2],axis=2),(0,0),2);shift,response=cv2.phaseCorrelate(edge.astype('float32'),slope.astype('float32'));corr=float(np.corrcoef(edge.ravel(),slope.ravel())[0,1]);rawlen=np.linalg.norm(n,axis=2);rawbad=float(np.mean(n[:,:,2]<=0));
  # Small reliable translation only, never invent spatial correspondence.
  applied=(0.,0.)
  if response>.15 and corr>.3 and np.linalg.norm(shift)<4:
   n=cv2.warpAffine(n,np.float32([[1,0,-shift[0]],[0,1,-shift[1]]]),(s,s),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP);applied=shift
  # Reconstruct positive hemisphere from biased XY. Normalize after seam correction.
  xy=unit(n)[:,:,:2];xy-=np.median(xy,axis=(0,1));xy*=STRENGTH[i];cap=np.linalg.norm(xy,axis=2,keepdims=True);xy*=np.minimum(1,.72/np.maximum(cap,1e-8));k=round(s*.025)
  for axis in (0,1):
   v=np.swapaxes(xy,axis,0);delta=(v[-1].copy()-v[0].copy())*.5
   for j in range(k):
    f=(1-j/k)**2;v[j]+=delta*f;v[-1-j]-=delta*f
  z=np.sqrt(np.maximum(1-np.sum(xy*xy,axis=2),.01));v=unit(np.dstack([xy,z]));enc=np.uint8(np.clip(np.rint((v+1)*127.5),0,255));dec=enc.astype(np.float32)/127.5-1;assert np.min(dec[:,:,2])>0;assert np.max(abs(np.linalg.norm(dec,axis=2)-1))<.008;assert np.array_equal(enc[0],enc[-1]) and np.array_equal(enc[:,0],enc[:,-1]);Image.fromarray(enc).save(out/(name+'.png'));atlas[y:y+s,x:x+s]=enc;report.append(dict(material=name,raw_nonpositive_z=rawbad,raw_unit_length_error_mean=float(np.mean(abs(rawlen-1))),edge_correlation=corr,phase_response=float(response),estimated_shift=list(shift),applied_shift=list(applied),strength=STRENGTH[i],encoded_unit_error_max=float(np.max(abs(np.linalg.norm(dec,axis=2)-1))),alignment_note='approximate edge comparison, not physical validation'))
 Image.fromarray(atlas).save(out/'normal_atlas_corrected.png');(out/'audit.json').write_text(json.dumps(report,indent=2));print('Prepared',len(report),'normal maps',s,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('atlas',type=Path);p.add_argument('albedo',type=Path);p.add_argument('out',type=Path);a=p.parse_args();prepare(a.atlas,a.albedo,a.out)
