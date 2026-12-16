from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import numpy as np, json, io, zipfile, hashlib, math
from scipy.ndimage import distance_transform_edt,gaussian_filter,binary_closing,binary_dilation
P=Path(__file__).resolve().parent.parent; O=Path(__file__).resolve().parent
R=O/'inputs'; N=240; cx=cy=N//2
raw=Image.open(R/'source.png').convert('RGBA'); n=raw.width//2; assert raw.width==raw.height and raw.width%2==0
plans=json.loads((R/'compact_plan.json').read_text())['plans']; frames=json.loads((R/'framing.json').read_text())
grass=np.array(Image.open(R/'grass.png').convert('RGB'),float)
tex=np.array(Image.open(R/'village.png').convert('RGB'),float)
terrain=Image.open(R/'terrain.png').convert('RGBA').crop((0,0,500,380))
A=math.radians(10); E=math.radians(60); right=np.array([math.cos(A),math.sin(A)]); up=np.array([-math.sin(A)*math.sin(E),math.cos(A)*math.sin(E)])
def project(p,x,y):
 v=np.array([x-p['anchor'][0],p['anchor'][1]-y]);return (cx+v@right,cy-v@up)
def rgba(rgb,alpha):
 return Image.fromarray(np.uint8(np.clip(np.dstack((rgb,alpha*255))+.5,0,255)),'RGBA')
def grade(cell,kind):
 a=np.array(cell); rgb=a[:,:,:3].astype(float); al=a[:,:,3].copy(); red=(rgb[:,:,0]>105)&(rgb[:,:,1]<45)&(rgb[:,:,2]<45)&(rgb[:,:,0]>3*np.maximum(rgb[:,:,1],rgb[:,:,2])); yellow=(rgb[:,:,0]>220)&(rgb[:,:,1]>205)&(rgb[:,:,2]<45); bad=red|yellow;al[bad]=0;solid=al>=128
 _,near=distance_transform_edt(~solid,return_indices=True); fringe=(al>=8)&(al<128);rgb[fringe]=rgb[near[0][fringe],near[1][fringe]];al[al<8]=0; red=bad;al[red]=0
 Y=rgb@np.array([.2126,.7152,.0722]); chroma=rgb-Y[:,:,None]; curve=np.interp(Y,[0,25,55,85,115,150,190,230,255],[0,25,53,80,106,134,166,198,222]);w=al.astype(float)/255
 local=gaussian_filter(Y*w,4)/np.maximum(gaussian_filter(w,4),1e-6);curve+=np.clip((Y-local)*.06,-3,3);sat=np.interp(Y,[0,65,115,170,255],[.96,.97,.94,.87,.80]);out=curve[:,:,None]+chroma*sat[:,:,None]+np.clip((Y-95)/95,0,1)[:,:,None]*np.array([-1.8,.8,.6]);
 yy,xx=np.indices(al.shape); lum=out@np.array([.2126,.7152,.0722]); chrom=out-lum[:,:,None]
 if kind=='iron':
  # Preserve the warm portal and furnace: only neutral rocky material in the mountain and ore region.
  reg=(xx<380)&(yy<450); neutral=np.clip((19-(out[:,:,0]-out[:,:,2]))/12,0,1); mask=reg*neutral
  target=(lum*.86+7)[:,:,None]+chrom*.70+np.array([6,4,-4])
 elif kind=='copper':
  reg=(xx<371)&(yy<465); mask=reg.astype(float)
  target=(lum*.87+3)[:,:,None]+chrom*.65+np.array([-1,3,-2])
 elif kind=='jade':
  reg=((xx<625)&(yy<292))|((xx>260)&(xx<440)&(yy>292)&(yy<382)); mask=reg.astype(float)
  target=(lum*.87+3)[:,:,None]+chrom*.72+np.array([5,3,-3])
 else:
  # Pan surfaces and salt heaps only. Keep their identity as light mineral deposits.
  reg=((xx<401)&(yy<485))|((xx>410)&(xx<570)&(yy>290)&(yy<370)); mask=reg*np.clip((lum-75)/55,0,1)
  target=(lum*.73+7)[:,:,None]+chrom*.67+np.array([5,3,-3])
 mask=mask[:,:,None];out=out*(1-mask)+target*mask
 pix=np.dstack((np.clip(out+.5,0,255).astype('uint8'),al));pix[al==0,:3]=0
 assert np.array_equal(al[(a[:,:,3]>=8)&~red],a[:,:,3][(a[:,:,3]>=8)&~red]);return Image.fromarray(pix,'RGBA'),int(((a[:,:,3]>0)&(al==0)).sum())
# exact 1:1 terrain pixel scale; existing verified grass crop is large enough for 180px.
pad_y=(N-grass.shape[0])//2;pad_x=(N-grass.shape[1])//2;g=np.pad(grass,((pad_y,N-grass.shape[0]-pad_y),(pad_x,N-grass.shape[1]-pad_x),(0,0)),mode="reflect"); t=tex[90:90+N,50:50+N]; assert g.shape==t.shape==(N,N,3);mix=.5*g+.5*t
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; f=ImageFont.truetype(font,15);sfont=ImageFont.truetype(font,12)
W,H=300,240; sheet=Image.new('RGB',(2*W+6,2*(H+30)+6),(32,39,34));d=ImageDraw.Draw(sheet); compare=Image.new('RGB',(2*W+6,4*(H+28)+6),(32,39,34));dc=ImageDraw.Draw(compare)
close=Image.new('RGB',(2*W*2+6,2*(H*2+30)+6),(32,39,34));dd=ImageDraw.Draw(close)
cal=Image.new('RGBA',raw.size);records=[]
for i,(p,m) in enumerate(zip(plans,frames)):
 k=p['kind']; assert m['kind']==k; split=n; left=0 if i%2==0 else split; right_edge=split if i%2==0 else raw.width; off=(left,i//2*n);cell=raw.crop((left,off[1],right_edge,off[1]+n));art,removed=grade(cell,k);cal.paste(art,off)
 bbox=art.getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox(); assert bbox
 b=art.crop(bbox); scale=m['world_projected_extent'][0]/b.width; w,h=round(b.width*scale),round(b.height*scale)
 shift=np.array(m['camera_xy_relative_to_plan_anchor']); target=(cx+shift@right,cy-shift@up); xy=(round(target[0]-w/2),round(target[1]-h/2));
 def placed(im):
  a=Image.new('RGBA',(N,N));a.alpha_composite(im.crop(bbox).resize((w,h),Image.Resampling.LANCZOS),xy);return a
 architecture=placed(art);architecture.save(O/(k+'_architecture.png'));orig=placed(cell); al=np.asarray(architecture.getchannel('A'),float)/255
 # Geometry-derived land usage masks, separate from architecture. No generic rectangular ground platform.
 zone=Image.new('L',(N,N));zd=ImageDraw.Draw(zone);rd=Image.new('L',(N,N));rdd=ImageDraw.Draw(rd);core=Image.new('L',(N,N));cd=ImageDraw.Draw(core)
 for z in p['zones']:
  if z['kind']!='pier':zd.polygon([project(p,*v) for v in z['points']],fill=255)
 for path in p['paths']:rdd.line([project(p,*v) for v in path['points']],fill=255,width=round(path['width']),joint='curve')
 for bld in p['buildings']:
  a=math.radians(bld['angle']);c,s=math.cos(a),math.sin(a);pts=[]
  for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]:
   x=dx*bld['w']/2;y=dy*bld['h']/2;pts.append(project(p,bld['x']+c*x-s*y,bld['y']+s*x+c*y))
  cd.polygon(pts,fill=255)
 mask=(np.asarray(core)>0)|(np.asarray(zone)>0)|(np.asarray(rd)>0)|(al>.35);mask=binary_closing(binary_dilation(mask,iterations=3),iterations=4)
 # Deterministic multi-frequency signed-distance erosion of ground edges only.
 rng=np.random.default_rng(70401+i)
 def field(sigma):
  q=gaussian_filter(rng.normal(size=(N,N)),sigma); return np.clip(q/(q.std()+1e-9),-2.2,2.2)
 noise=3.2*field(6)+1.5*field(2.3)+.45*field(.8)
 noise=np.clip(noise,-7,7)
 def soften(t):
  t=np.clip(t,0,1);return t*t*(3-2*t)
 dist=distance_transform_edt(mask)-distance_transform_edt(~mask)
 # Irregular clumps at 12–24 world px, smaller broken edges at 4–8 px.
 # Broad transition, biased inward to avoid a sprawling halo.
 a=soften((dist+7+noise)/19)
 # Soften interior usage masks too; they must not create straight visible seams.
 def usage(im,amp,width):
  m=np.asarray(im)>0
  if not m.any():return np.zeros((N,N))
  sd=distance_transform_edt(m)-distance_transform_edt(~m)
  return soften((sd+width*.5+amp*noise)/width)*a
 zone_alpha=usage(zone,.45,7)
 road_alpha=usage(rd,.20,4)
 # For fishing, use planned land/water boundary only as a preview alignment; never bake water into sprite.
 water=Image.new('L',(N,N));wd=ImageDraw.Draw(water)
 if p['water']:wd.polygon([project(p,*v) for v in p['water']],fill=255)
 land=1-np.asarray(water,dtype=float)/255; a*=land
 rgba(mix,a).save(O/(k+'_ground_mask.png'));base=rgba(mix,a);base.alpha_composite(rgba(t*.7+np.array([117,109,67])*.3,zone_alpha*.28*land));base.alpha_composite(rgba(t*.65+np.array([152,137,92])*.35,road_alpha*.4*land));
 # Small contact shadows following actual AI silhouette, not misregistered old 3D silhouette.
 shadow=gaussian_filter(al,1.15)*.28;shadow=np.pad(shadow[:-1,:-1],((1,0),(1,0)));base.alpha_composite(rgba(np.broadcast_to([36,31,22],(N,N,3)),shadow*land))
 composed=base.copy();composed.alpha_composite(architecture);a2=np.array(composed);a2[(a2[:,:,0]>200)&(a2[:,:,1]<45)&(a2[:,:,2]<45)]=0;a2[a2[:,:,3]==0,:3]=0;composed=Image.fromarray(a2,'RGBA');bb=composed.getbbox();rx=max(cx-bb[0],bb[2]-cx)+2;ry=max(cy-bb[1],bb[3]-cy)+2;assert rx<cx and ry<cy
 sprite=composed.crop((cx-rx,cy-ry,cx+rx,cy+ry));sp=O/(k+'_fixed.png');sprite.save(sp,optimize=True);assert Image.open(sp).mode=='RGBA'
 # Native 1:1 preview. Land from actual RWX crop; fishing water is schematic, in preview only.
 bg=Image.fromarray(np.pad(np.asarray(terrain.crop((30,30,330,270))),((0,0),(0,0),(0,0)),mode="reflect"),"RGBA"); bx=W//2-cx;by=H//2-cy
 if p['water']:
  water_full=Image.new('L',(W,H));wfd=ImageDraw.Draw(water_full);wfd.polygon([(project(p,*v)[0]+bx,project(p,*v)[1]+by) for v in p['water']],fill=255);a=np.array(bg.convert('RGB'),float);luma=a.mean(2);water_rgb=np.clip(np.array([70,106,112])[None,None,:]+(luma-luma.mean())[:,:,None]*.12,0,255);mask=np.array(water_full)>0; rows=np.flatnonzero(mask.any(axis=1)); left=np.array([np.flatnonzero(mask[y])[0] for y in rows]); shore=np.interp(np.arange(H),rows,left); mask=np.arange(W)[None,:]>=shore[:,None];bg.alpha_composite(rgba(water_rgb,mask.astype(float)))
 native=bg.copy();native.alpha_composite(sprite,(W//2-rx,H//2-ry));x=i%2*(W+6);y=i//2*(H+30);sheet.paste(native.convert('RGB'),(x,y+26));d.text((x+6,y+4),p['title']+f' · {w}×{h} px',font=f,fill='white');
 zx=i%2*(W*2+6);zy=i//2*(H*2+30);close.paste(native.resize((W*2,H*2),Image.Resampling.NEAREST).convert('RGB'),(zx,zy+26));dd.text((zx+6,zy+4),p['title']+' · %200',font=f,fill='white')
 for j,arch in enumerate((orig,architecture)):
  tmp=base.copy();tmp.alpha_composite(arch);bgg=bg.copy();bgg.alpha_composite(tmp,(bx,by));xj=j*(W+6);yi=i*(H+28);compare.paste(bgg.convert('RGB'),(xj,yi+25));dc.text((xj+5,yi+3),p['title']+' · '+('Orijinal' if j==0 else 'Renk ayarlı'),font=sfont,fill='white')
 records.append(dict(kind=k,level=None,architecture_size=[w,h],reference_world_width=m['world_projected_extent'][0],sprite_size=list(sprite.size),anchor=[rx,ry],alpha_removed=removed,sha256=hashlib.sha256(sp.read_bytes()).hexdigest(),source_bbox=bbox,source_to_native_scale=scale,projected_height_delta=round(h-m['world_projected_extent'][1],2),shore='schematic preview; align to actual map before integration' if k=='fish' else None));print(records[-1])
cal.save(O/'atlas06_calibrated.png');sheet.save(O/'preview_100.png');sheet.resize((sheet.width//2,sheet.height//2),Image.Resampling.LANCZOS).save(O/'preview_50.png');close.save(O/'preview_200.png');compare.save(O/'before_after.png');(O/'manifest.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
