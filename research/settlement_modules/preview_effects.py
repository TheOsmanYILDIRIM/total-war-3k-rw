from pathlib import Path
import argparse, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
p=argparse.ArgumentParser();p.add_argument('--render',type=Path,required=True);p.add_argument('--work',type=Path,required=True);a=p.parse_args();o=a.render;rs=Image.Resampling.LANCZOS
meta=json.loads((o/'manifest.json').read_text());w,h=meta['canvas'];pivot=np.array(meta['pivot']);arch=Image.open(o/'night/architecture.png');bb=arch.getbbox();crop=(bb[0]-90,bb[1]-90,bb[2]+90,bb[3]+90)
# Shared pivot; select a thatch roof from the actual rasterized model by its visible position in the approved city.
# Coordinates are preview placement, not gameplay damage anchors. Use compact world projection.
anchor=np.array([pivot[0]+55,pivot[1]+160]);# overridden by actual thatch roof pixel detection below
# Select golden-brown roof component in noon architecture, based on material mask if present, otherwise color.
noon=np.array(Image.open(o/'noon/architecture.png'));from scipy.ndimage import label,find_objects
mask=(noon[:,:,0]>noon[:,:,2]*1.40)&(noon[:,:,1]>noon[:,:,2]*1.16)&(noon[:,:,0]>95)&(noon[:,:,3]>240)
lab,n=label(mask);candidates=[]
for i,sl in enumerate(find_objects(lab),1):
 if sl is None:continue
 y,x=sl;area=np.sum(lab[sl]==i);ww=x.stop-x.start;hh=y.stop-y.start
 if 600<area<10000 and 25<ww<100 and 20<hh<80 and y.start>pivot[1] and x.start>pivot[0]-100:
  candidates.append((area,x.start+ww*.5,y.start+hh*.45))
if candidates:_,ax,ay=max(candidates);anchor=np.array([ax,ay]);
print('fire anchor',anchor)
# Native 8 px per unit. Independent transparent flame and smoke atlases, looping 12 frames.
Sx,Sy=144,192;X,Y=np.meshgrid(np.arange(Sx)-Sx/2,np.arange(Sy));height=Sy-20-Y;frames=12
rng=np.random.default_rng(811);noise=gaussian_filter(rng.normal(size=(Sy,Sx)),2);noise/=max(noise.std(),1e-5)
flames=[];smokes=[]
for i in range(frames):
 t=2*np.pi*i/frames;f=np.zeros((Sy,Sx),float)
 for j in range(6):
  cx=(j-2.5)*6;peak=29+15*(.5+.5*np.sin(t+j*1.6))+j%3*5;z=np.maximum(height,0)/peak;center=cx+np.sin(z*4+t+j)*4+z*4;rad=(9.5-j%2*2)*np.maximum(0,1-z)**.65+1.5
  body=np.exp(-((X-center)/rad)**2*1.9)*np.clip((1-z)*4,0,1)*(height>=0)*np.clip(height/3,0,1);f=np.maximum(f,body)
 f=np.clip(f*(.94+.12*np.roll(noise,i*2,axis=0)),0,1);rgba=np.zeros((Sy,Sx,4),np.uint8);rgba[:,:,0]=255;rgba[:,:,1]=np.uint8(np.clip(45+205*f,0,255));rgba[:,:,2]=np.uint8(np.clip(8+158*f**3,0,255));rgba[:,:,3]=np.uint8(np.clip(f*255,0,255));flames.append(Image.fromarray(rgba))
 dens=np.zeros_like(f)
 for j in range(8):
  z=27+j*13+3*np.sin(t+j*.7);cx=z*.27+8*np.sin(t+j*.9);rad=9+j*2.4;dens+=np.exp(-((X-cx)/(rad*1.1))**2-((height-z)/(rad*.83))**2)*(.32*(1-j/11))
 dens*=np.clip((height-15)/16,0,1)*np.clip((Sy-19-height)/25,0,1);dens=np.clip(dens*(.85+.20*np.roll(noise,i*3,axis=1)),0,.64);ar=np.zeros_like(rgba);ar[:,:,:3]=np.uint8(np.clip(58+32*np.maximum(noise,0),40,98))[:,:,None];ar[:,:,3]=np.uint8(dens*255);smokes.append(Image.fromarray(ar))
fx=o/'effects';fx.mkdir(exist_ok=True);flame_atlas=Image.new('RGBA',(Sx*4,Sy*3));smoke_atlas=flame_atlas.copy()
for i,(f,s) in enumerate(zip(flames,smokes)):
 pos=(i%4*Sx,i//4*Sy);flame_atlas.paste(f,pos);smoke_atlas.paste(s,pos)
flame_atlas.save(fx/'flame_atlas.png');smoke_atlas.save(fx/'smoke_atlas.png');
# Alpha-blended warm fire glow, a preview overlay, not a new ray-traced light.
yy,xx=np.indices((h,w),dtype=np.float32);d2=((xx-anchor[0])/43)**2+((yy-anchor[1])/32)**2;glow=np.zeros((h,w,4),np.uint8);glow[:,:,:3]=[255,111,25];glow[:,:,3]=np.uint8(102*np.exp(-d2*1.6));glow=Image.fromarray(glow);glow.save(fx/'fire_glow.png')
# Recover terrain background exactly as prior render: use already composited night detail crop.
night=Image.open(o/'night/detail.jpg').convert('RGBA');nw,nh=night.size;ox,oy=crop[:2];# actual night detail crop is same bounds
base=night.copy();fp=(round(anchor[0]-Sx/2-ox),round(anchor[1]-(Sy-20)-oy));fireframes=[]
for i in range(frames):
 c=base.copy();g=glow.crop(crop);g.putalpha(g.getchannel('A').point(lambda a:round(a*(.82+.16*np.sin(i*2*np.pi/frames)))));c.alpha_composite(g);c.alpha_composite(smokes[i],fp);c.alpha_composite(flames[i],fp);c.thumbnail((960,720),rs);fireframes.append(c.convert('RGB'))
fireframes[0].save(o/'fire_preview.jpg',quality=94);fireframes[0].save(o/'fire_animation.gif',save_all=True,append_images=fireframes[1:],duration=100,loop=0,disposal=2)
# Same game-scale screenshot region side by side. Detail montage same bounding framing, resized only for display.
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',25);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
names=[('morning','Sabah'),('noon','Öğle'),('evening','Akşam'),('night','Gece')];board=Image.new('RGB',(1200,900),(25,29,31));draw=ImageDraw.Draw(board);game=Image.new('RGB',(1000,740),(25,29,31));gd=ImageDraw.Draw(game)
for i,(key,title) in enumerate(names):
 x=i%2*600;y=i//2*450;im=Image.open(o/key/'detail.jpg');im.thumbnail((600,410),rs);board.paste(im,(x+(600-im.width)//2,y+34));draw.text((x+14,y+4),title,font=font,fill='white');xx0=i%2*500;yy0=i//2*370;game.paste(Image.open(o/key/'game_scale.jpg'),(xx0,yy0+34));gd.text((xx0+12,yy0+5),title,font=font,fill='white')
board.save(o/'daynight_comparison.jpg',quality=95);game.save(o/'game_scale_comparison.jpg',quality=95)
# Preview time transition, crossfade between baked keyframes, not simulated continuous solar motion.
ims=[Image.open(o/key/'game_scale.jpg').convert('RGB') for key,_ in names];gif=[]
for i in range(4):
 for j in range(12):gif.append(Image.blend(ims[i],ims[(i+1)%4],j/12))
gif[0].save(o/'daynight_cycle.gif',save_all=True,append_images=gif[1:],duration=140,loop=0,disposal=2)
(fx/'manifest.json').write_text(json.dumps({'frame_size':[Sx,Sy],'frame_count':frames,'columns':4,'rows':3,'duration_ms':100,'pivot':[Sx/2,Sy-20],'city_canvas_anchor':anchor.tolist(),'note':'procedural flame/smoke; local glow is 2D approximation, preview anchor only'},indent=2))
assert all(Image.open(o/k/'architecture.png').size==(w,h) for k,_ in names);assert all(Image.open(o/k/'shadow.png').size==(w,h) for k,_ in names);assert len({(o/k/'shadow.png').read_bytes() for k,_ in names})==4
print('verified 4 phase layers and 12 frame atlases')
