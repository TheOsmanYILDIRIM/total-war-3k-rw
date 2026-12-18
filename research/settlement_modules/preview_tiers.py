"""Fast actual-mesh noon preview, not Cycles. Common camera and fixed scale."""
import argparse, math, json
from pathlib import Path
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from numba import njit
from han_city_tiers import load_library,plan,mesh,ground,SPECS

@njit(cache=True)
def raster(pts,z,ix,bar,full):
    H,W=z.shape
    for i in range(len(pts)):
        a,b,c=pts[i];x0=max(0,int(np.floor(min(a[0],b[0],c[0]))));x1=min(W-1,int(np.ceil(max(a[0],b[0],c[0]))));y0=max(0,int(np.floor(min(a[1],b[1],c[1]))));y1=min(H-1,int(np.ceil(max(a[1],b[1],c[1]))));den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-8:continue
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den;v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;t=1-u-v
                if min(u,v,t)<-1e-5:continue
                d=u*a[2]+v*b[2]+t*c[2]
                if d>z[y,x]:
                    z[y,x]=d
                    if full:ix[y,x]=i;bar[y,x,0]=u;bar[y,x,1]=v

def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
def lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb(x):return np.where(x<=.0031308,x*12.92,1.055*np.maximum(x,0)**(1/2.4)-.055)
def render(V,UV,N,M,ground,bg,O,tex,profiles,ppu):
    W,H=ground.size;az,el=np.radians([10,60]);E=np.float32([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]);R=np.float32([np.cos(az),-np.sin(az),0]);U=np.float32([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az),np.cos(el)]);L=unit(np.float32([-48,30,58]));LR=unit(np.cross([0,0,1],L)).astype(np.float32);LU=np.cross(L,LR)
    def buf(r,u,e,k,w,h,o,full):
        pts=np.stack([V@r*k+o[0],-V@u*k+o[1],V@e],-1).astype(np.float32);z=np.full((h,w),-1e6,np.float32);ix=np.full((h,w),-1,np.int32) if full else np.empty((1,1),np.int32);bar=np.zeros((h,w,2),np.float32) if full else np.empty((1,1,2),np.float32);raster(pts,z,ix,bar,full);return z,ix,bar
    _,ix,bar=buf(R,U,E,ppu,W,H,O,True);mask=ix>=0;ids=ix[mask];weights=np.column_stack([bar[mask],1-bar[mask].sum(1)]);world=(V[ids]*weights[:,:,None]).sum(1);normal=N[ids];mat=M[ids];UV=UV*np.array([x[0] for x in profiles],np.float32)[M,None,:];uv=(UV[ids]*weights[:,:,None]).sum(1);del ix,bar,weights
    # Physically directed shadow map, common noon illumination; simplified sky and contact vs production Cycles.
    k=ppu*1.2;bounds=np.stack([V.reshape(-1,3)@LR,-V.reshape(-1,3)@LU],1);low=bounds.min(0)-5;hi=bounds.max(0)+5;sw,sh=np.ceil((hi-low)*k).astype(int);sm,_,_=buf(LR,LU,L,k,sw,sh,-low*k,False);del bounds
    yy,xx=np.indices((H,W),dtype=np.float32);q=((xx+.5-O[0])/ppu)[:,:,None]*R-((yy+.5-O[1])/ppu)[:,:,None]*U;q+=(-q[:,:,2]/E[2])[:,:,None]*E;q[mask]=world;del xx,yy
    sx=q@LR*k-low[0]*k-.5;sy=-q@LU*k-low[1]*k-.5;dep=q@L;vis=np.zeros((H,W),np.float32)
    for dx,dy in [(0,0),(-1,-1),(1,1),(-1,1),(1,-1)]:
        x=np.rint(sx+dx).astype(int);y=np.rint(sy+dy).astype(int);valid=(x>=0)&(x<sw)&(y>=0)&(y<sh);vis+=(~valid)|(dep+.15>=sm[np.clip(y,0,sh-1),np.clip(x,0,sw-1)])
    vis/=5;del q,sx,sy,dep,sm
    base=np.zeros((len(ids),3),np.float32);bump=normal.copy()
    # Approximate mip from world units per UV repeat; same albedo/normal UV calibration.
    for i,(al,nm) in enumerate(tex):
        f=mat==i;fi=ids[f]
        if not len(fi):continue
        v1=V[fi,1]-V[fi,0];v2=V[fi,2]-V[fi,0];t1=UV[fi,1]-UV[fi,0];t2=UV[fi,2]-UV[fi,0];det=t1[:,0]*t2[:,1]-t1[:,1]*t2[:,0];det=np.where(abs(det)>1e-8,det,1e-8);T=(v1*t2[:,1,None]-v2*t1[:,1,None])/det[:,None];B=(v2*t1[:,0,None]-v1*t2[:,0,None])/det[:,None]
        # Sample filtered texture data with periodic wrap.
        freq=max(1,int(round(8*ppu/4)));tx=np.dstack([lin(al),nm]);tx=np.stack([cv2.resize(tx[:,:,c],(freq,freq),interpolation=cv2.INTER_AREA) for c in range(6)],-1);uu=uv[f];x=(np.mod(uu[:,0],1)*freq-.5).astype(np.float32);y=(np.mod(1-uu[:,1],1)*freq-.5).astype(np.float32)
        # cv2 remap dimension limit: vectorized bilinear instead.
        ix=np.floor(x).astype(int);iy=np.floor(y).astype(int);fx=(x-ix)[:,None];fy=(y-iy)[:,None];v=(tx[iy%freq,ix%freq]*(1-fx)+tx[iy%freq,(ix+1)%freq]*fx)*(1-fy)+(tx[(iy+1)%freq,ix%freq]*(1-fx)+tx[(iy+1)%freq,(ix+1)%freq]*fx)*fy
        base[f]=v[:,:3];n=normal[f];T=T-n*(T*n).sum(1,keepdims=True);ok=np.linalg.norm(T,axis=1)>1e-6;T=unit(T);B=np.cross(n,T)*np.where((np.cross(n,T)*B).sum(1)>=0,1,-1)[:,None];loc=unit(v[:,3:]);loc[:,:2]*=profiles[i][1];loc=unit(loc);bump[f]=np.where(ok[:,None],unit(T*loc[:,0,None]+B*loc[:,1,None]+n*loc[:,2,None]),n)
    D=np.maximum(0,bump@L);hemi=.5+.5*np.clip(normal[:,2],-1,1);rgb=np.clip(srgb(base*((.14+.46*hemi)[:,None]*[.92,1,1.10]+(1.55*D*vis[mask])[:,None]*[1.06,1,.89])),0,1);ar=np.zeros((H,W,4),np.uint8);ar[mask,:3]=np.rint(rgb*255);ar[mask,3]=255;arch=Image.fromarray(ar);s=np.zeros((H,W,4),np.uint8);s[:,:,:3]=[36,35,26];s[:,:,3]=np.uint8((1-vis)*.38*255);s[mask,3]=0;sh=Image.fromarray(s);dec=Image.alpha_composite(Image.alpha_composite(ground,sh),arch);im=Image.alpha_composite(bg.convert('RGBA'),dec);bb=dec.getbbox();return im.crop(bb).convert('RGB'),len(V)

def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--warm',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    ns=load_library(a.source,a.inputs/'inputs/work');sys_path=str(a.source.parent);import sys;sys.path.insert(0,sys_path);from han_material_calibrate import PROFILES
    grass=np.asarray(Image.open(next((a.inputs/'inputs/work').glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'));warm=np.asarray(Image.open(a.warm).convert('RGB'));tex=[]
    for k in PROFILES:tex.append((np.asarray(Image.open(a.inputs/'albedo'/f'{k}.png').convert('RGB'),np.float32)/255,unit(np.asarray(Image.open(a.inputs/'normals'/f'{k}.png').convert('RGB'),np.float32)/127.5-1)))
    records=[];images=[];ppu=4
    for i in range(12):
        pl=plan(i,ns['library']);V,UV,N,M=mesh(pl,ns);g,bg,O=ground(pl,grass,warm,ppu);im,n=render(V,UV,N,M,g,bg,O,tex,list(PROFILES.values()),ppu);im.save(a.out/f'tier_{i:02}.jpg',quality=95);images.append(im);records.append({'id':i,'name':pl['name'],'buildings':pl['count'],'outside':pl['outside'],'gates':len(pl['gate_ports']),'towers':sum(x['id'].startswith('tower') for x in pl['placements']),'triangles':n,'width':pl['width'],'height':pl['height']});print(records[-1],flush=True);del V,UV,N,M,g,bg
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',24);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17);W,H=600,470;sheet=Image.new('RGB',(W*3,H*4),(32,36,32));dr=ImageDraw.Draw(sheet)
    # Same world scale across all 12: use fixed reduction, never normalize each city's apparent size.
    scale=min((W-20)/max(im.width for im in images),(H-65)/max(im.height for im in images));
    for i,(im,m) in enumerate(zip(images,records)):
        x=i%3*W;y=i//3*H;dr.text((x+12,y+8),f"Lv{SPECS[i][0]} · {m['name']}",font=font,fill='white');dr.text((x+12,y+38),f"{m['buildings']} yapı · {m['gates']} kapı · {m['towers']} burç",font=small,fill=(191,198,183));im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS);sheet.paste(im,(x+(W-im.width)//2,y+65+(H-65-im.height)//2))
    sheet.save(a.out/'all_tiers.jpg',quality=94);(a.out/'mesh_audit.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
