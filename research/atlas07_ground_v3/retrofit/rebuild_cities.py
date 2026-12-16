from pathlib import Path
import numpy as np,json,hashlib
from PIL import Image
from scipy.ndimage import distance_transform_edt,gaussian_filter
P=Path(__file__).parent; R=P/'city_inputs'; D=P/'updated/cities';D.mkdir(parents=True,exist_ok=True); B=P/'baseline/cities';B.mkdir(parents=True,exist_ok=True)
M=R/'han_settlement_3d_v2';G=np.array(Image.open(R/'han_single_sprite/grass_source.png').convert('RGB'),float);tex=np.array(Image.open(P/'shared/village.png').convert('RGB'),float)
expected=['017daf911429ab556467ace78e29cbc72bc23412','2533a5ea3ff9e345316532303a630dfa880ed177','90578f094ae5617a6ac9e58537faf6bacdc90f46','2bd924ca5a272ca3f607a1826fc79415dd4e98f0','3ba206b1992be6576abf80220313e7bfa72114d0','30a2e949ad7e4c5daa6b32511e5515b898946bc6','ecdd5bf05801599cbdc630b533039919556c37b0','38cdd828d4bb50b44c1244ac693ae45a09c9eb6e','113444d76ceb9b7fe19d329b405845d8419ddd9a','c4227682d4fe2d608e5805d94de2427260d067ab','203651350e2a03e3828b9e043c2e01fc18750297','3157eb1685d66a6d88c7db658967e9a6530265b0']
def sha(p):b=p.read_bytes();return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def refl(v,N):v=np.mod(v,2*N);return np.where(v<N,v,2*N-1-v)
def rgba(rgb,al):return Image.fromarray(np.uint8(np.clip(np.dstack([rgb,al*255])+.5,0,255)),'RGBA')
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
records=[]
for a,meta in enumerate(json.loads((M/'metadata.json').read_text())['atlases']):
 W=H=round(1024/meta['pixels_per_world_unit']);cx=W//2;cy=H//2
 art=Image.open([R/'中国古代聚落建筑图集.webp',R/'han_atlas02_calibrated/atlas_02_calibrated.png',P/'city810/atlas_03_calibrated.png'][a]).convert('RGBA');n=art.width//2
 core,roads,fields,shadow=[Image.open(M/f'atlas_{a+1:02d}_{s}.png') for s in ('core_mask','road_mask','field_mask','shadow')]
 grass=G[np.ix_(refl(np.arange(H)+(G.shape[0]-H)//2,G.shape[0]),refl(np.arange(W)+(G.shape[1]-W)//2,G.shape[1]))]
 for i,c in enumerate(meta['cells']):
  j=a*4+i;k=f'han_{j:02d}' if j!=11 else 'han_10_wei';box=(i%2*1024,i//2*1024,(i%2+1)*1024,(i//2+1)*1024);cell=art.crop((i%2*n,i//2*n,(i%2+1)*n,(i//2+1)*n));p=np.array(cell);p[p[:,:,3]<8,3]=0;cell=Image.fromarray(p);ys,xs=np.where(p[:,:,3]>127);bb=c['bbox_px'];dx=round(((bb[0]+bb[2])/2/1024-(xs.min()+xs.max())/2/n)*W);dy=round(((bb[1]+bb[3])/2/1024-(ys.min()+ys.max())/2/n)*H)
  architecture=Image.new('RGBA',(W,H));architecture.alpha_composite(cell.resize((W,H),Image.Resampling.LANCZOS),(dx,dy));architecture.save(D/(k+'_architecture.png'))
  def proj(m):return np.array(m.crop(box).resize((W,H),Image.Resampling.LANCZOS),float)/255
  cm,rm,fm=map(proj,[core,roads,fields]);mask=cm>.5;dist=distance_transform_edt(mask)-distance_transform_edt(~mask)
  sh=shadow.crop(box).resize((W,H),Image.Resampling.LANCZOS);sh.putalpha(sh.getchannel('A').point(lambda x:round(x*.55)))
  def output(patch,m,old=False):
   base=rgba(grass*.5+patch*.5,m);yy,xx=np.mgrid[:H,:W];field=np.clip(patch*.65+np.array([116,109,62])*.35+np.sin((xx*.96+yy*.17)*2*np.pi/5)[:,:,None]*5,0,255)
   if old:fa=fm*.48;ra=rm*.50
   else:
    def usage(u,amp,width):
     mask=u>.5
     if not mask.any(): return np.zeros_like(u)
     sd=distance_transform_edt(mask)-distance_transform_edt(~mask);return smooth((sd+width*.5+amp*noise)/width)*m
    fa=usage(fm,.45,7)*.48;ra=usage(rm,.20,4)*.50
   base.alpha_composite(rgba(field,fa));base.alpha_composite(rgba(patch*.55+np.array([156,139,94])*.45,ra));base.alpha_composite(sh);base.alpha_composite(architecture);p=np.array(base);p[p[:,:,3]==0,:3]=0;layer=Image.fromarray(p);b=layer.getbbox();rx=max(cx-b[0],b[2]-cx)+2;ry=max(cy-b[1],b[3]-cy)+2;assert rx<=cx and ry<=cy,(k,b,W,H);return layer.crop((cx-rx,cy-ry,cx+rx,cy+ry))
  name=['village' if i<3 else 'town','town' if i==0 else 'city','city' if i<2 else 'capital'][a];oldtex=np.array(Image.open(R/'settlement_ground_test'/f'{name}_seamless.png').convert('RGB'),float);oldpatch=oldtex[np.ix_((np.arange(H)+90)%480,(np.arange(W)+50)%480)]
  rng=np.random.default_rng([2026,2030,2034][a]+i);noise=gaussian_filter(rng.normal(size=(H,W)),4);noise*=1.5/(noise.std()+1e-9);m=smooth((dist+8+noise)/15);old=output(oldpatch,m,True);op=B/(k+'.png');old.save(op,optimize=True);match=sha(op)==expected[j];print(k,'baseline',match,old.size,flush=True)
  # Preserve city development material hierarchy, but use the approved lower-left soil for the common ground.
  rng=np.random.default_rng(70401+i);field=lambda s: (lambda q:np.clip(q/(q.std()+1e-9),-2.2,2.2))(gaussian_filter(rng.normal(size=(H,W)),s));noise=np.clip(3.2*field(6)+1.5*field(2.3)+.45*field(.8),-7,7)
  mask=mask|(fm>.5)|(rm>.5);dist=distance_transform_edt(mask)-distance_transform_edt(~mask);m=smooth((dist+7+noise)/19);patch=tex[np.ix_(refl(np.arange(H)+90,480),refl(np.arange(W)+50,480))];rgba(grass*.5+patch*.5,m).save(D/(k+'_ground_mask.png'));new=output(patch,m);npth=D/(k+'.png');new.save(npth,optimize=True);print('new',new.size,flush=True);records.append(dict(kind=k,level=None,sprite_size=list(new.size),sha256=hashlib.sha256(npth.read_bytes()).hexdigest(),old_gitsha=expected[j],baseline_match=match,old_size=list(old.size)))
(D/'manifest.json').write_text(json.dumps(records,indent=2))
