"""V65 S02 placement audit; terrain GIDs never edited.
Conservative 20px native tile occupancy of visible sprite alpha >= 32.
Coordinates may move in 10px increments; preserve source coordinates and IDs.
No 90-degree sprite rotation: fish variants face east/west by horizontal mirror.
"""
import io, json, math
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

def solve(root,decode,records,sources,out):
    wet,block,road,layers=masks(root,decode)
    H,W=wet.shape
    drybad=wet|block|road
    road_dist=distance_transform_edt(~road)*T
    water_dist=distance_transform_edt(~wet)*T
    arts=load_art(sources)
    occupied=np.zeros_like(wet)
    # Keep other canonical centers clear while relocating; no cross-site overwrite.
    original=np.zeros_like(wet)
    for r in records:original[r['y']//T,r['x']//T]=True
    audit=[]
    order=sorted(records,key=lambda r:(0 if r['kind']=='fish' else 1 if r['kind']=='trade_port' else 2 if r['kind']=='city' else 3,r['id']))
    for r in order:
        x,y=r['x'],r['y'];k=r['kind'];kind=k if k in arts else 'proxy'
        original[y//T,x//T]=False
        ims=arts[kind]
        old_foot=offsets(ims[:1],x%T,y%T,kind)
        old_land=offsets(ims[:1],x%T,y%T,kind,part='land')
        old=dict(road=int(tally(road,np.array([x//T]),np.array([y//T]),old_foot)[0]),water=int(tally(wet,np.array([x//T]),np.array([y//T]),old_land)[0]),blocked=int(tally(block,np.array([x//T]),np.array([y//T]),old_land)[0]))
        radius=600 if k in ('fish','trade_port') else 400
        X,Y,D=candidates(x,y,radius)
        good=(X>=20)&(Y>=20)&(X<W*T-20)&(Y<H*T-20);X,Y,D=X[good],Y[good],D[good]
        best=None
        # Attempt to reserve all known growth sprites before falling back to current
        # level. A failure to reserve growth is explicit in the audit, not hidden.
        for full in (True,False):
            if not full and kind in ('fish','proxy'):break
            use=ims if full else ims[:1]
            for px in (0,10):
              for py in (0,10):
                sel=(X%T==px)&(Y%T==py);xx,yy,dd=X[sel],Y[sel],D[sel];cx,cy=xx//T,yy//T
                for flip in ((False,True) if k=='fish' else (False,)):
                    foot=offsets(use,px,py,kind,flip)
                    land=offsets(use,px,py,kind,flip,'land')
                    ok=(tally(road|occupied|original,cx,cy,foot)==0)&(tally(wet|block,cx,cy,land)==0)
                    if k=='fish':
                        # Both known tiers: require boat center and outer pier in water.
                        # Land/dock can share a transition tile; never require land pixels wet.
                        for im in use:
                            bx,by=((106,72) if im.width==116 else (128,63))
                            tipx,tipy=((104,56) if im.width==116 else (136,50))
                            if flip:bx=im.width-1-bx;tipx=im.width-1-tipx
                            bo=[((bx-im.width//2+px)//T,(by-im.height//2+py)//T),((tipx-im.width//2+px)//T,(tipy-im.height//2+py)//T)]
                            ok &= tally(wet,cx,cy,bo)==len(bo)
                    if k=='trade_port':ok &= water_dist[cy,cx]<=40
                    if not np.any(ok):continue
                    # Prefer minimal move; modest proximity-to-road tie breaker.
                    score=dd.astype(float)+0.1*road_dist[cy,cx]**2
                    score[~ok]=np.inf
                    i=int(np.argmin(score))
                    item=(float(score[i]),int(xx[i]),int(yy[i]),flip,foot,land,full)
                    if best is None or item[:4]<best[:4]:best=item
            if best is not None:break
        if best is None:
            # Keep original id and source anchor. Fail acceptance gate below; do
            # not manufacture a plausible but unverified coastline.
            audit.append(dict(id=r['id'],kind=k,original=[x,y],placed=[x,y],status='unresolved',old=old))
            occupied[y//T,x//T]=True
            continue
        _,nx,ny,flip,foot,land,full=best
        for tx,ty in points(nx,ny,foot):occupied[ty,tx]=True
        r['source_x']=x;r['source_y']=y;r['x']=nx;r['y']=ny
        r['placement_growth_reserved']=full
        if flip:
            file=r['id']+'.ini'
            s=sources[file].decode()
            for lvl in ('00','01'):
                name='s02_fish_w_'+lvl+'.png'
                if name not in sources:
                    im=arts['fish'][int(lvl)].transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                    buf=io.BytesIO();im.save(buf,format='PNG');sources[name]=buf.getvalue()
                s+='\n[decal_resource_fish_'+lvl+']\nimage: '+name+'\n'
            sources[file]=s.encode()
        r['shore_facing']='west' if flip else 'east' if k=='fish' else None
        audit.append(dict(id=r['id'],kind=k,original=[x,y],placed=[nx,ny],shift_px=round(math.hypot(nx-x,ny-y),2),old=old,status='ok',growth_reserved=full,shore_facing=r['shore_facing'],road_distance_px=round(float(road_dist[ny//T,nx//T]),2),water_distance_px=round(float(water_dist[ny//T,nx//T]),2)))
    # Independent final footprint checks over the chosen position & orientation.
    final_occ=np.zeros_like(wet)
    for r in records:
        a=next(a for a in audit if a['id']==r['id'])
        if a['status']!='ok':continue
        x,y=r['x'],r['y'];k=r['kind'];kind=k if k in arts else 'proxy';use=arts[kind] if a['growth_reserved'] else arts[kind][:1]
        flip=r['shore_facing']=='west'
        f=offsets(use,x%T,y%T,kind,flip);l=offsets(use,x%T,y%T,kind,flip,'land')
        cx,cy=np.array([x//T]),np.array([y//T])
        a['final_road_tiles']=int(tally(road,cx,cy,f)[0])
        a['final_water_land_tiles']=int(tally(wet,cx,cy,l)[0])
        a['final_blocked_land_tiles']=int(tally(block,cx,cy,l)[0])
        a['final_overlap_tiles']=int(tally(final_occ,cx,cy,f)[0])
        for tx,ty in points(x,y,f):final_occ[ty,tx]=True
        assert not any(a[z] for z in ('final_road_tiles','final_water_land_tiles','final_blocked_land_tiles','final_overlap_tiles')),a
    risk_atlas(root,records,sources,out,audit,arts,wet,block,road,layers)
    (out/'s02_placement_audit.json').write_text(json.dumps(audit,indent=2))
    unresolved=[(a['id'],a['kind'],a['old']) for a in audit if a['status']!='ok']
    growth=[a['id'] for a in audit if a['status']=='ok' and not a['growth_reserved']]
    print('S02_PLACEMENT_AUDIT',len(audit),'moved',sum(a.get('shift_px',0)>0 for a in audit),'old_road',sum(a['old']['road']>0 for a in audit),'old_water',sum(a['old']['water']>0 for a in audit),'unresolved',unresolved,'growth_unreserved',growth)
    print('S02_SHORE_AUDIT',[(a['id'],a.get('shift_px'),a.get('shore_facing'),a.get('water_distance_px')) for a in audit if a['kind'] in ('fish','trade_port')])
    if unresolved:raise ValueError('Unresolved placement: '+str(unresolved))
    print('S02_PLACEMENT_PASS',len(audit),'current footprints, zero native road/water/block/settlement conflicts')
    return wet,block,road,occupied

def risk_atlas(root, records, sources, out, audit, arts, wet, block, road, layers):
    """Contact sheet of real V65 tiles and actual centered sprites.
    Exclude sites with no direct final growth-footprint conflict, except fish
    shore checks. Unknown physical art is listed separately, never certified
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
    def footprint(r, original=False):
        a=byid[r['id']]; x,y=a['original' if original else 'placed']
        k=r['kind'] if r['kind'] in arts else 'proxy'
        flip=not original and r.get('shore_facing')=='west'
        return x,y,k,flip,offsets(arts[k],x%T,y%T,k,flip),offsets(arts[k],x%T,y%T,k,flip,'land')
    counts=[np.zeros((H,W),np.int16) for _ in range(2)]
    fps={}
    for r in records:
        for i in range(2):
            p=footprint(r,i==0);fps[r['id'],i]=p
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
        if r['kind']=='fish':reasons.append('SHORE')
        reasons.extend(k.upper()+' '+str(v) for k,v in a['direct_max_risk'].items() if v)
        a['atlas_reasons']=reasons
        if reasons:selected.append(r)
        else:omitted_safe.append(r['id'])
    assert len(selected)+len(omitted_safe)+len(omitted_unknown)==len(records)
    selected.sort(key=lambda r:(byid[r['id']]['status']=='ok',byid[r['id']].get('growth_reserved',False),r['kind'],r['id']))
    # Fixed world crop across all cards; scale only for display. No labels
    # from the game UI: this atlas examines physical model and terrain only.
    span=max(480, max(max(im.size) for group in arts.values() for im in group)+80)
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
            sprites=arts[ok]
            art=max(sprites,key=lambda v:v.width*v.height) if maximum and other['id']==r['id'] else sprites[0]
            if of:art=art.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if ok=='proxy':
                art=Image.new('RGBA',(20,20),(0,0,0,0))
                ImageDraw.Draw(art).rectangle((0,0,19,19),outline=(255,195,60,255),width=2)
            im.alpha_composite(art,(ox-left-art.width//2,oy-top-art.height//2))
        return im.convert('RGB').resize((panel,panel),Image.Resampling.LANCZOS)
    sheet=Image.new('RGB',(cols*cardw,max(1,math.ceil(len(selected)/cols))*cardh+44),(25,29,33))
    d=ImageDraw.Draw(sheet)
    d.text((8,6),f'S02 V65 | {len(selected)} review / {len(records)} total | {len(omitted_safe)} clear / {len(omitted_unknown)} no art omitted',font=font,fill='white')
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
