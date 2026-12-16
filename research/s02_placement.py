"""V65 S02 placement audit; terrain GIDs never edited.
Conservative 20px native tile occupancy of visible sprite alpha >= 32.
Coordinates may move in 10px increments; preserve source coordinates and IDs.
No 90-degree sprite rotation: fish variants face east/west by horizontal mirror.
"""
import io, json, math, re
from functools import lru_cache
from scipy.signal import correlate
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt

T=20
CUTOFF=32

def masks(root,decode):
    W,H=int(root.get('width')),int(root.get('height'))
    ls={l.get('name'):np.array(decode(l),dtype=np.uint32).reshape(H,W)&0x0fffffff for l in root.findall('layer')}
    props={}
    for ts in root.findall('tileset'):
        first=int(ts.get('firstgid'))
        for tile in ts.findall('tile'):
            props[first+int(tile.get('id'))]={p.get('name') for p in tile.findall('properties/property') if p.get('value')=='true'}
    size=max(max(props,default=0),max(int(a.max()) for a in ls.values()))+1
    flag=lambda names: np.array([bool(props.get(i,set())&names) for i in range(size)])
    # Ground is the source movement/shore class. Include Items override water.
    wet=flag({'water'})[ls['Ground']]|flag({'water'})[ls['Items']]
    block=flag({'cliff','block-land','block-buildings'})[ls['Ground']]|flag({'cliff','block-land','block-buildings'})[ls['Items']]
    road=(ls['Items_roads']!=0)|(ls['Items_bridges']!=0)
    return wet,block,road,ls

def load_art(sources):
    def image(n):return Image.open(io.BytesIO(sources[n])).convert('RGBA')
    a={'city':[image(n) for n in sorted(sources) if n.startswith('settlement_han_') and n.endswith('.png')]}
    for k in ('farms','livestock','horses','fish'):
        a[k]=[image('settlement_'+k+'_'+l+'.png') for l in ('00','01')]
    # Other types have no physical model yet: 20px placement marker only.
    a['proxy']=[Image.new('RGBA',(20,20),(0,0,0,255))]
    assert len(a['city'])==12
    return a

def offsets(ims,px,py,kind,flip=False,part='full'):
    result=set()
    for im in ims:
        al=np.array(im.getchannel('A'))>=CUTOFF
        y,x=np.where(al)
        # Cutoffs checked against the two accepted fishing PNGs: everything
        # left of pier entrance is settlement/earth, not dock/boat.
        if kind=='fish':
            cutoff={116:82,144:100}[im.width]
            if part=='land':q=x<cutoff;x,y=x[q],y[q]
            elif part=='dock':q=x>=cutoff;x,y=x[q],y[q]
        if flip:x=im.width-1-x
        dx=(x-im.width//2+px)//T;dy=(y-im.height//2+py)//T
        result.update(zip(dx.tolist(),dy.tolist()))
    return sorted(result)

def candidates(x,y,radius):
    # Native tile centers and half-tile offsets. Use exact pixel anchor phases.
    xx,yy=np.meshgrid(np.arange(x-radius,x+radius+1,10),np.arange(y-radius,y+radius+1,10))
    d=(xx-x)**2+(yy-y)**2
    valid=d<=radius**2
    return xx[valid],yy[valid],d[valid]

def tally(arr,cx,cy,off):
    out=np.zeros(len(cx),np.int32)
    H,W=arr.shape
    for dx,dy in off:
        x,y=cx+dx,cy+dy
        ok=(x>=0)&(x<W)&(y>=0)&(y<H)
        out+=np.where(ok,arr[np.clip(y,0,H-1),np.clip(x,0,W-1)],True)
    return out

def points(x,y,off):
    return [(x//T+dx,y//T+dy) for dx,dy in off]

# Reusable per-site art fits: exact PNG dimensions, not an approximate
# imageScale collision box. Compress the growth curve while preserving tiers.
def fit_sizes(ims,kind,cap):
    if cap==1000:return [1.0]*len(ims)
    if kind=='city':
        start=ims[0].width;maxw=max(im.width for im in ims)
        base=min(start,cap*0.64)
        return [(base+(cap-base)*(im.width-start)/(maxw-start))/im.width for im in ims]
    return [cap/100]*len(ims)

def fit_variant(ims,kind,cap,flip):
    result=[];land=[];boats=[]
    for im,scale in zip(ims,fit_sizes(ims,kind,cap)):
        w,h=max(1,round(im.width*scale)),max(1,round(im.height*scale))
        art=im.resize((w,h),Image.Resampling.LANCZOS) if (w,h)!=im.size else im
        if kind=='fish':
            cut={116:82,144:100}[im.width];border=math.ceil(cut*w/im.width)
            a=np.array(art.getchannel('A'));a[:,border:]=0
            landim=Image.fromarray(a)
            bx,by=((106,72) if im.width==116 else (128,63))
            tipx,tipy=((104,56) if im.width==116 else (136,50))
            for xx,yy in ((bx,by),(tipx,tipy)):
                xx=min(w-1,int((xx+.5)*w/im.width));yy=min(h-1,int((yy+.5)*h/im.height))
                boats.append((w-1-xx-w//2 if flip else xx-w//2,yy-h//2))
        else:landim=art.getchannel('A')
        if flip:art=art.transpose(Image.Transpose.FLIP_LEFT_RIGHT);landim=landim.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        result.append(art);land.append(landim)
    return result,land,boats

def footprint(images,px,py):
    points=set()
    for im in images:
        alpha=np.array(im if im.mode=='L' else im.getchannel('A'))
        y,x=np.where(alpha>=CUTOFF)
        points.update(zip(((x-im.width//2+px)//T).tolist(),((y-im.height//2+py)//T).tolist()))
    return sorted(points)

def valid_grid(mask,cx,cy,off):
    # Correlation on only the local candidate bounding box; exact integer
    # overlap is checked independently again after all sites are assigned.
    if not off:return np.ones(len(cx),bool)
    ax,bx=int(cx.min()),int(cx.max());ay,by=int(cy.min()),int(cy.max())
    dx0=min(x for x,y in off);dx1=max(x for x,y in off);dy0=min(y for x,y in off);dy1=max(y for x,y in off)
    x0,x1=ax+dx0,bx+dx1+1;y0,y1=ay+dy0,by+dy1+1
    crop=np.ones((y1-y0,x1-x0),np.float32);h,w=mask.shape
    l,r=max(0,x0),min(w,x1);t,b=max(0,y0),min(h,y1)
    if l<r and t<b:crop[t-y0:b-y0,l-x0:r-x0]=mask[t:b,l:r]
    kernel=np.zeros((dy1-dy0+1,dx1-dx0+1),np.float32)
    for dx,dy in off:kernel[dy-dy0,dx-dx0]=1
    counts=correlate(crop,kernel,mode='valid',method='fft')
    return counts[cy-ay,cx-ax]<0.5

def fit(records,arts,wet,block,road):
    H,W=wet.shape;occupied=np.zeros_like(wet);original=np.zeros_like(wet)
    for r in records:original[r['y']//T,r['x']//T]=True
    rd=distance_transform_edt(~road)*T;wd=distance_transform_edt(~wet)*T
    @lru_cache(None)
    def variant(k,cap,flip):return fit_variant(arts[k],k,cap,flip)
    @lru_cache(None)
    def footprints(k,cap,flip,px,py):
        a,l,b=variant(k,cap,flip)
        return footprint(a,px,py),footprint(l,px,py),[((x+px)//T,(y+py)//T) for x,y in b]
    audit=[]
    order=sorted(records,key=lambda r:(0 if r['kind']=='fish' else 1 if r['kind']=='trade_port' else 2 if r['kind']=='city' else 3,r['id']))
    for r in order:
        x,y=r['x'],r['y'];k=r['kind'] if r['kind'] in arts else 'proxy';original[y//T,x//T]=False
        caps=(1000,420,340,280,220,180,150,120,100) if k=='city' else (1000,90,80,70,60,50) if k!='proxy' else (1000,)
        best=None
        radius=600 if k=='fish' else 400
        for search in (radius,600,1000):
            xx,yy=np.meshgrid(np.arange(x-search,x+search+1,10),np.arange(y-search,y+search+1,10))
            d=(xx-x)**2+(yy-y)**2;v=(d<=search**2)&(xx>=20)&(yy>=20)&(xx<W*T-20)&(yy<H*T-20);X,Y,D=xx[v],yy[v],d[v]
            fullbad=road|occupied|original;landbad=wet|block
            for cap in caps:
                maxdim=max(im.width for im in arts[k]);shrink=0 if cap==1000 else (1-cap/maxdim) if k=='city' else (1-cap/100)
                penalty=(350*shrink)**2
                if best is not None and penalty>best[0]:continue
                for px in (0,10):
                  for py in (0,10):
                    sel=(X%T==px)&(Y%T==py);a,b,dd=X[sel],Y[sel],D[sel]
                    if not len(a):continue
                    cx,cy=a//T,b//T
                    for flip in ((False,True) if k=='fish' else (False,)):
                        f,l,bo=footprints(k,cap,flip,px,py)
                        ok=valid_grid(fullbad,cx,cy,f)&valid_grid(landbad,cx,cy,l)
                        if bo:ok &= valid_grid(~wet,cx,cy,bo)
                        if r['kind']=='trade_port':ok &= wd[cy,cx]<=40
                        if not np.any(ok):continue
                        score=dd.astype(float)+0.10*rd[cy,cx]**2+penalty;score[~ok]=np.inf;i=int(np.argmin(score));item=(float(score[i]),cap!=1000,-cap,int(a[i]),int(b[i]),flip,cap)
                        if best is None or item<best:best=item
            if best is not None:break
        if best is None:raise ValueError('unresolved '+r['id'])
        _,_,_,nx,ny,flip,cap=best
        f,l,bo=footprints(k,cap,flip,nx%T,ny%T)
        for dx,dy in f:occupied[ny//T+dy,nx//T+dx]=True
        r.update(source_x=x,source_y=y,x=nx,y=ny,scale_cap=cap,shore_facing='west' if flip else 'east' if k=='fish' else None,placement_growth_reserved=True)
        oldf,oldl,_=footprints(k,1000,False,x%T,y%T)
        old={key:int(tally(mask,np.array([x//T]),np.array([y//T]),off)[0]) for key,mask,off in (('road',road,oldf),('water',wet,oldl),('blocked',block,oldl))}
        audit.append(dict(id=r['id'],kind=r['kind'],original=[x,y],placed=[nx,ny],scale_cap=cap,shore_facing=r['shore_facing'],shift_px=round(math.hypot(nx-x,ny-y),2),status='ok',growth_reserved=True,old=old,road_distance_px=round(float(rd[ny//T,nx//T]),2),water_distance_px=round(float(wd[ny//T,nx//T]),2),physical_art=k!='proxy'))
    # Exact independent pixel-alpha/tile check on every known tier and
    # all four fishing boat/pier sample points; no Lv0-only fallback.
    occ=np.zeros_like(wet);byid={a['id']:a for a in audit}
    for r in records:
        k=r['kind'] if r['kind'] in arts else 'proxy';x,y=r['x'],r['y'];flip=r['shore_facing']=='west';a=byid[r['id']]
        images,land,boats=variant(k,r['scale_cap'],flip)
        f=footprint(images,x%T,y%T);l=footprint(land,x%T,y%T)
        bo=[((bx+x%T)//T,(by+y%T)//T) for bx,by in boats]
        for key,off,mask,want in (('final_road_tiles',f,road,False),('final_overlap_tiles',f,occ,False),('final_water_land_tiles',l,wet,False),('final_blocked_land_tiles',l,block,False),('final_dock_dry_samples',bo,wet,True)):
            bad=0
            for dx,dy in off:
                tx,ty=x//T+dx,y//T+dy
                bad+=int(not (0<=tx<W and 0<=ty<H) or bool(mask[ty,tx])!=want)
            a[key]=bad
            if bad:raise ValueError('final placement '+str(a))
        if r['kind']=='trade_port' and wd[y//T,x//T]>40:raise ValueError('port shore '+r['id'])
        for dx,dy in f:occ[y//T+dy,x//T+dx]=True
        r['placement_sprite_sizes']=[list(im.size) for im in images] if k!='proxy' else None
        a['sprite_sizes']=r['placement_sprite_sizes']
    return audit,variant,occ

def set_decal(text,section,key,value):
    # Preserve the per-unit nameplate frame override, never duplicate sections.
    header='['+section+']'
    pattern=r'(?m)^'+re.escape(header)+r'\s*$'
    m=re.search(pattern,text)
    if m is None:return text.rstrip()+'\n\n'+header+'\n'+key+': '+str(value)+'\n'
    end=re.search(r'(?m)^\[',text[m.end():]);stop=m.end()+end.start() if end else len(text)
    old=text[m.end():stop];line=key+': '+str(value)
    new,n=re.subn(r'(?m)^'+re.escape(key)+r':.*$',lambda _:line,old)
    if not n:new='\n'+line+old
    return text[:m.end()]+new+text[stop:]

def level_expr(values):
    expr=str(values[-1])
    for i in range(len(values)-2,-1,-1):expr=f'select(memory.development < {i+1}, {values[i]}, {expr})'
    return expr

def apply_fit(r,arts,variant,sources):
    k=r['kind'];cap=r['scale_cap'];flip=r['shore_facing']=='west'
    if k not in arts or k=='proxy' or (cap==1000 and not flip):return
    imgs,_,_=variant(k,cap,flip)
    names=sorted(n for n in sources if n.startswith('settlement_han_') and n.endswith('.png')) if k=='city' else ['settlement_'+k+'_'+v+'.png' for v in ('00','01')]
    sections=['decal_settlementPhysical'+str(i) for i in range(11)]+['decal_settlementPhysical10_wei'] if k=='city' else ['decal_resource_'+k+'_'+v for v in ('00','01')]
    file=r['id']+'.ini';s=sources[file].decode()
    for name,section,img in zip(names,sections,imgs):
        new='s02_fit_'+str(cap)+('_w_' if flip else '_')+name
        if new not in sources:
            buf=io.BytesIO();img.save(buf,format='PNG');sources[new]=buf.getvalue()
        s=set_decal(s,section,'image',new)
    # Keep the existing compact/expanded strip and all digit positions in
    # sync with the actual resized sprite. Only vertical anchor changes.
    if cap!=1000:
        original=arts[k]
        if k=='city':
            base=[62,72,82,92,116,123,133,150,170,190,216]
            delta=[round((original[i].height-imgs[i].height)/2) for i in range(11)]
            normal=[max(18,v-d) for v,d in zip(base,delta)]
        else:normal=[max(18,72-round((o.height-n.height)/2)) for o,n in zip(original,imgs)]
        current=None
        for line in sources['capital.template'].decode().splitlines():
            if line.startswith('['):current=line[1:-1]
            if line.startswith('yOffsetAbsolute:') and current and current.startswith('decal_settlement'):
                # The two number decals are seven pixels above the strip.
                values=[v-7 for v in normal] if '55 + 10' in line else normal
                s=set_decal(s,current,'yOffsetAbsolute',level_expr(values))
    sources[file]=s.encode()

def solve(root,decode,records,sources,out):
    wet,block,road,layers=masks(root,decode)
    arts=load_art(sources)
    audit,variant,occupied=fit(records,arts,wet,block,road)
    for r in records:apply_fit(r,arts,variant,sources)
    (out/'s02_placement_audit.json').write_text(json.dumps(audit,indent=2))
    risk_atlas(root,records,sources,out,audit,arts,wet,block,road,layers,variant)
    (out/'s02_placement_audit.json').write_text(json.dumps(audit,indent=2))
    print('S02_PLACEMENT_PASS',len(audit),'all known physical growth tiers, proxy anchors, zero road/water/block/settlement conflicts')
    print('S02_PLACEMENT_SUMMARY','moved',sum(a['shift_px']>0 for a in audit),'fitted',sum(a['scale_cap']!=1000 for a in audit),'physical',sum(a['physical_art'] for a in audit),'max_shift',max(a['shift_px'] for a in audit))
    print('S02_SHORE_AUDIT',[(a['id'],a['shift_px'],a['shore_facing'],a['water_distance_px']) for a in audit if a['kind'] in ('fish','trade_port')])
    return wet,block,road,occupied

def risk_atlas(root, records, sources, out, audit, arts, wet, block, road, layers, variant):
    """Contact sheet of real V65 tiles and actual centered sprites.
    Show repaired physical models and shoreline placements at their actual
    fitted sizes. Unknown physical art is listed separately, never certified
    clear. This is a static composition, not an engine screenshot.
    """
    from functools import lru_cache
    from PIL import ImageFont
    map_dir=Path(__file__).resolve().parents[1]/'maps'
    tilesets=[]
    for ts in root.findall('tileset'):
        first=int(ts.get('firstgid'))
        image=Image.open(map_dir/ts.find('image').get('source')).convert('RGBA')
        tilesets.append((first,first+int(ts.get('tilecount')),int(ts.get('columns')),image))
    @lru_cache(maxsize=4096)
    def tile(gid):
        for first,end,cols,im in tilesets:
            if first<=gid<end:
                i=gid-first; x,y=(i%cols)*T,(i//cols)*T
                return im.crop((x,y,x+T,y+T))
        raise ValueError('unknown visible tile '+str(gid))
    byid={a['id']:a for a in audit}
    H,W=wet.shape
    # Count all maximum footprints including those that could not be reserved.
    # Keep a separate original occupancy so relocations cannot hide earlier risk.
    def site_footprint(r, original=False):
        a=byid[r['id']]; x,y=a['original' if original else 'placed']
        k=r['kind'] if r['kind'] in arts else 'proxy'
        flip=not original and r.get('shore_facing')=='west'
        ims,land,_=variant(k,1000 if original else r['scale_cap'],flip)
        return x,y,k,flip,footprint(ims,x%T,y%T),footprint(land,x%T,y%T)
    counts=[np.zeros((H,W),np.int16) for _ in range(2)]
    fps={}
    for r in records:
        for i in range(2):
            p=site_footprint(r,i==0);fps[r['id'],i]=p
            for x,y in points(p[0],p[1],p[4]):
                if 0<=x<W and 0<=y<H:counts[i][y,x]+=1
    def direct_risk(p,i):
        x,y,k,flip,f,land=p
        full=points(x,y,f);ground=points(x,y,land)
        def total(mask,pts):
            return int(sum(not(0<=tx<W and 0<=ty<H) or mask[ty,tx] for tx,ty in pts))
        return dict(road=total(road,full),water=total(wet,ground),
                    blocked=total(block,ground),
                    neighbor=int(sum(0<=tx<W and 0<=ty<H and counts[i][ty,tx]>1 for tx,ty in full)))
    selected=[];omitted_safe=[];omitted_unknown=[]
    for r in records:
        a=byid[r['id']];reasons=[]
        a['direct_max_risk']=direct_risk(fps[r['id'],1],1)
        if r['kind'] not in arts:
            a['atlas_reasons']=['NO PHYSICAL ART']
            omitted_unknown.append(r['id'])
            continue
        if a['status']!='ok':reasons.append('UNRESOLVED')
        if not a.get('growth_reserved',False):reasons.append('GROWTH NOT RESERVED')
        if r['kind']=='fish':reasons.append('SHORE VERIFIED')
        if r['scale_cap']!=1000:reasons.append('FITTED '+str(r['scale_cap'])+('px max width' if r['kind']=='city' else '%'))
        reasons.extend(k.upper()+' '+str(v) for k,v in a['direct_max_risk'].items() if v)
        a['atlas_reasons']=reasons
        if reasons:selected.append(r)
        else:omitted_safe.append(r['id'])
    assert len(selected)+len(omitted_safe)+len(omitted_unknown)==len(records)
    selected.sort(key=lambda r:(r['kind']!='fish',r['scale_cap'],r['id']))
    # Fixed world crop across all cards; scale only for display. No labels
    # from the game UI: this atlas examines physical model and terrain only.
    span=max(480,max(max(im.size) for r in records for im in variant(r['kind'] if r['kind'] in arts else 'proxy',r['scale_cap'],r['shore_facing']=='west')[0])+80)
    half=(span+39)//40*20;span=half*2
    panel=300;cardw=panel*2+12;cardh=panel+64;cols=2
    font=ImageFont.load_default()
    def draw_crop(r,maximum):
        x,y,k,flip,_,_=fps[r['id'],1]
        left,top=x-half,y-half
        im=Image.new('RGBA',(span,span),(29,32,35,255))
        for name,arr in layers.items():
            if name=='Units':continue
            for ty in range(max(0,top//T),min(H,(top+span+T-1)//T)):
                for tx in range(max(0,left//T),min(W,(left+span+T-1)//T)):
                    gid=int(arr[ty,tx])
                    if gid:im.alpha_composite(tile(gid),(tx*T-left,ty*T-top))
        for other in records:
            ox,oy,ok,of,_,_=fps[other['id'],1]
            if abs(ox-x)>span or abs(oy-y)>span:continue
            sprites,_,_=variant(ok,other['scale_cap'],of)
            art=max(sprites,key=lambda v:v.width*v.height) if maximum and other['id']==r['id'] else sprites[0]
            if ok=='proxy':
                art=Image.new('RGBA',(20,20),(0,0,0,0))
                ImageDraw.Draw(art).rectangle((0,0,19,19),outline=(255,195,60,255),width=2)
            im.alpha_composite(art,(ox-left-art.width//2,oy-top-art.height//2))
        return im.convert('RGB').resize((panel,panel),Image.Resampling.LANCZOS)
    if any(any(a['direct_max_risk'].values()) for a in audit):raise ValueError('atlas max footprint conflicts')
    sheet=Image.new('RGB',(cols*cardw,max(1,math.ceil(len(selected)/cols))*cardh+44),(25,29,33))
    d=ImageDraw.Draw(sheet)
    d.text((8,6),f'S02 V65 | {len(selected)} fitted or shore / {len(records)} total | {len(omitted_safe)} clear / {len(omitted_unknown)} no art omitted',font=font,fill='white')
    d.text((8,23),'Left: current Lv0 | Right: largest known model | amber square: missing physical art | static TMX composition',font=font,fill=(210,210,210))
    for i,r in enumerate(selected):
        a=byid[r['id']];x=(i%cols)*cardw;y=44+(i//cols)*cardh
        sheet.paste(draw_crop(r,False),(x,y));sheet.paste(draw_crop(r,True),(x+panel+4,y))
        d.text((x+3,y+panel+3),r['id']+' / '+r['kind'],font=font,fill='white')
        d.text((x+3,y+panel+18),f"{a['original']} -> {a['placed']}  {a.get('shore_facing') or ''}",font=font,fill=(210,210,210))
        d.text((x+3,y+panel+33),' | '.join(a['atlas_reasons']),font=font,fill=(255,194,90))
    sheet.save(out/'s02_risk_atlas.png')
    with Image.open(out/'s02_risk_atlas.png') as check:check.verify()
    (out/'s02_risk_atlas_index.json').write_text(json.dumps(dict(total=len(records),selected=[r['id'] for r in selected],omitted_safe=omitted_safe,omitted_unknown_art=omitted_unknown,panel_world_px=span,physical_art_only=True),indent=2))
    print('S02_RISK_ATLAS',len(selected),'review',len(omitted_safe),'clear omitted',len(omitted_unknown),'no art omitted')
