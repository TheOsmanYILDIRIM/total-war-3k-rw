"""Deterministic compact Han/Wei settlement layouts and V3 mesh assembly.
Visual candidates only; original game settlement IDs/counts and active assets are untouched.
"""
import argparse, json, math, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import box, Polygon, LineString, Point
from shapely.affinity import rotate
from shapely.ops import unary_union
from shapely.prepared import prep

SPECS=[(0,'Mezra',88,64,5),(1,'Küçük köy',116,86,10),(2,'Büyük köy',150,110,18),(3,'Kasaba',188,142,26),(4,'Büyük kasaba',232,174,37),(5,'Küçük şehir',275,205,53),(6,'Şehir',320,242,75),(7,'Büyük şehir',360,275,98),(8,'Metropol',405,310,128),(9,'Büyük metropol',455,350,166),(10,'Başkent Han',505,390,218),(10,'Başkent Wei',505,390,218)]
KEYS=['thatch_a','thatch_b','home_a','home_b','granary','market','workshop','admin','barracks','ritual','palace','gate_house','tower_house','garrison_court','military_court','palace_court','imperial_court','government_court','ritual_court']

def load_library(source,work):
    # Use the same checked-in geometry functions, not a second model implementation.
    old=sys.argv;sys.argv=[str(source),'--compact',str(work),'--work',str(work),'--out',str(work.parent/'_scratch')]
    try:
        ns={'__file__':str(source),'__name__':'han_geometry_library'}
        sys.path.insert(0,str(source.parent))
        code=source.read_text().split('manifest=json.loads((a.compact',1)[0]
        exec(compile(code,str(source),'exec'),ns)
    finally:sys.argv=old;sys.path.pop(0)
    add_civic_models(ns)
    return ns

def add_civic_models(ns):
    """Courtyard precincts built out of the V3 geometry library; front faces +Y."""
    lib=ns['library'];Mesh=ns['Mesh']
    def compound(key,w,d,main,ms,wing,ws,wall_h,military=False):
        m=Mesh();x=w/2;y=d/2;opening=4.2 if military else 5.2
        for xx in (-x+.38,x-.38):
            m.box(xx,0,0,.65,d,.22,5);m.box(xx,0,.22,.48,d,wall_h,4);m.box(xx,0,.22+wall_h,.76,d,.19,9)
        for xx,yy,ww in [(0,-y+.38,w),(-((x+opening/2)/2),y-.38,x-opening/2),((x+opening/2)/2,y-.38,x-opening/2)]:
            m.box(xx,yy,0,ww,.65,.22,5);m.box(xx,yy,.22,ww,.48,wall_h,4);m.box(xx,yy,.22+wall_h,ww,.76,.19,9)
        m.box(0,0,0,w-1.5,d-1.5,.075,4 if military else 5)
        m.box(0,y*.28,.076,opening,d*.57,.045,5)
        md=np.ptp(lib[main].arrays()[0],axis=(0,1))[1]*ms
        m.append(lib[main],(0,-y+1+md/2,.08),0,ms)
        ww,wd=np.ptp(lib[wing].arrays()[0],axis=(0,1))[:2]*ws
        wing_y=max(y*.27,-y+1+md+ww/2+.55)
        assert wing_y+ww/2<y-.8,(key,wing_y,ww,y)
        for sign in (-1,1):m.append(lib[wing],(sign*(x-1-wd/2),wing_y,.08),90*sign,ws)
        # Roofed gate with a continuous unobstructed opening underneath.
        for xx in (-opening/2-.18,opening/2+.18):m.box(xx,y-.55,0,.46,.60,2.25,1 if military else 10)
        m.append(lib['gate_house'],(0,y-.55,2.25),0,.65 if military else .78)
        for sign in (-1,1):
            xx=sign*opening*.85
            if military:
                for yy in (0,2.2):
                    for dx in (-.7,.7):m.box(xx+dx,yy,.08,.19,.23,1.55,1)
                    m.box(xx,yy,1.33,1.6,.18,.18,1)
            else:
                yy=max(1.6,-y+1+md+1)
                m.box(xx,yy,.08,.85,.85,.22,5);m.box(xx,yy,.30,.32,.32,1.05,5);m.box(xx,yy,1.35,.66,.66,.25,5)
        v=np.asarray(m.tri);lo=v.min((0,1));hi=v.max((0,1));offset=np.r_[(lo[:2]+hi[:2])/2,lo[2]];m.tri=list(v-offset)
        m.lanterns=[(np.array([xx,y-.94,1.85])-offset).tolist() for xx in (-opening/2-.18,opening/2+.18)]
        lib[key]=m
    compound('garrison_court',29,25,'barracks',1.,'home_a',.78,1.8,True)
    compound('military_court',37,30,'barracks',1.20,'barracks',.80,2.25,True)
    compound('palace_court',39,34,'palace',1.24,'admin',.73,2.5)
    compound('imperial_court',49,43,'palace',1.55,'ritual',.90,3.)
    compound('government_court',30,25,'admin',1.10,'home_a',.78,1.8)
    compound('ritual_court',29,26,'ritual',1.10,'home_a',.70,1.7)

def plan(idx,lib):
    lv,name,w0,h0,target=SPECS[idx];rng=random.Random(6319+idx*137)
    growth=1.12 if lv>=7 else 1.0
    w,h=round(w0*.70*growth,1),round(h0*.65*growth,1);x,y=w/2,h/2
    extent=box(-x,-y,x,y);roads=[];placements=[];occupied=[];fields=[];courts=[];blocks=[];ports=[];tower_points=[];precincts=[]
    def road(points,width,kind):
        ls=LineString(points);assert ls.length>0;roads.append({'points':[list(p) for p in points],'width':width,'kind':kind});return ls
    if lv<3:
        main=[(-x+2,y*.16),(-x*.53,y*.06),(-x*.10,-y*.11),(x*.38,y*.10),(x-2,y*.22)]
        road(main,4.2 if lv==0 else 4.8,'main')
        if lv>=1:road([main[2],(-x*.12,-y*.54),(-x*.30,-y+3)],3.0,'lane')
        if lv>=2:road([main[3],(x*.52,-y*.48),(x*.72,-y+3)],3.0,'lane');road([main[1],(-x*.42,y*.60),(-x*.35,y-3)],2.8,'lane')
        core=None;inside=extent.buffer(-2);outside=None
    else:
        a=x*(.67 if lv==3 else .73 if lv==4 else .68);b=y*(.65 if lv==3 else .68 if lv==4 else .66)
        # Rectilinear but not identical plans. Capitals differ in ceremonial axes.
        ax=(-.16*a if idx!=11 else 0.0);ay=(.08*b if idx!=11 else .25*b)
        # Main roads always reach actual gates; secondary interior streets stop before the walls.
        main_x=[ax] if lv<7 else ([-a*.39,a*.31] if idx!=11 else [-a*.48,0,a*.48])
        main_y=[ay] if lv<8 else [-b*.34,b*.38]
        # Rectangular rammed-earth enclosures; keep actual gate axes and wall corners consistent.
        points=[(-a,-b),(a,-b),(a,b),(-a,b)]
        core=Polygon(points);inside=core.buffer(-6.1);outside=extent.buffer(-2).difference(core.buffer(6.1))
        for xx in main_x:road([(xx,-y+1),(xx,y-1)],5.5 if lv<7 else 6.5,'main')
        for yy in main_y:road([(-x+1,yy),(x-1,yy)],5.5 if lv<7 else 6.5,'main')
        # Street intervals derived from usable block depth rather than arbitrary building scattering.
        def split(lo,hi,mains,spacing):
            q=[lo]+sorted(mains)+[hi];out=[]
            for u,v in zip(q,q[1:]):
                n=max(1,round((v-u)/spacing));out += [u+(v-u)*j/n for j in range(1,n)]
            return out
        lx=split(-a+6,a-6,main_x,29 if lv<8 else 32)
        ly=split(-b+6,b-6,main_y,19 if lv<8 else 23)
        for xx in lx:road([(xx,-b+6),(xx,b-6)],2.8,'lane')
        for yy in ly:road([(-a+6,yy),(a-6,yy)],2.8,'lane')
        # Connect the ends of secondary streets to a perimeter circulation lane.
        if lv>=3:
            road([(-a+6,-b+6),(a-6,-b+6),(a-6,b-6),(-a+6,b-6),(-a+6,-b+6)],2.8,'lane')
        # Short branch roads run along exterior approach districts, not a uniform halo.
        for xx in main_x:
            for sg in (-1,1):
                yy=sg*(b+5.5);end=min(x-3,xx+max(18,x*.55));road([(xx,yy),(end,yy)],2.8,'suburb')
        if lv>=3:
            for yy in main_y:
                for sg in (-1,1):
                    xx=sg*(a+5.5);end=min(y-3,yy+max(18,y*.55));road([(xx,yy),(xx,end)],2.8,'suburb')
        # Gate positions are exact intersections of arterial centre-lines with walls.
        for rd in roads:
            if rd['kind']!='main':continue
            g=LineString(rd['points']).intersection(core.boundary)
            for p in getattr(g,'geoms',[g]):
                if p.geom_type!='Point':continue
                ports.append({'center':[p.x,p.y],'road_width':rd['width'],'passage_width':rd['width']+.6})
        # Extra towers on long wall spans, avoiding gate openings and short chamfer edges.
        for i,(u,v) in enumerate(zip(points,points[1:]+points[:1])):
            u=np.array(u);v=np.array(v);length=np.linalg.norm(v-u)
            # A chamfer is a corner transition, not two adjacent towers: use only start of long sides.
            tower_points.append(u.tolist())
            if lv>=6 and length>60:
                for t in np.linspace(0,1,math.ceil(length/58)+1)[1:-1]:
                    p=u+(v-u)*t
                    if all(np.linalg.norm(p-np.array(g['center']))>12 for g in ports):tower_points.append(p.tolist())
        for g in ports:
            p=np.array(g['center']);found=False
            for i,(u,v) in enumerate(zip(tower_points,tower_points[1:]+tower_points[:1])):
                u=np.array(u);v=np.array(v);d=v-u;ln=np.linalg.norm(d);d/=ln;t=float((p-u)@d)
                if abs(d[0]*(p-u)[1]-d[1]*(p-u)[0])<1e-5 and 0<t<ln:
                    assert min(t,ln-t)>g['passage_width']/2+4,(idx,g,t,ln)
                    g.update(edge=i,station=t,edge_angle=math.degrees(math.atan2(d[1],d[0])));found=True;break
            assert found,(idx,g)
        xs=sorted([-a+6,*main_x,*lx,a-6]);ys=sorted([-b+6,*main_y,*ly,b-6])
        for j,(y0,y1) in enumerate(zip(ys,ys[1:])):
            for i,(x0,x1) in enumerate(zip(xs,xs[1:])):
                p=box(x0,y0,x1,y1);blocks.append((i,j,p))
    if lv>=5:
        sizes0={k:np.ptp(lib[k].arrays()[0],axis=(0,1))[:2] for k in KEYS}
        arteries=unary_union([LineString(r['points']).buffer(r['width']/2+1,cap_style=2) for r in roads if r['kind']=='main'])
        specs=[]
        if lv>=8:
            specs.append(('imperial_court' if lv==10 else 'palace_court','palace',(0,-b*.62) if idx==11 else (-a*.46,b*.42)))
            if idx==10:specs.append(('palace_court','palace',(a*.48,b*.46)))
        specs.append(('military_court' if lv>=7 else 'garrison_court','military',(-a*.62,-b*.58)))
        if lv>=9:specs.append(('military_court','military',(a*.63,-b*.52)))
        if lv>=6:specs.append(('government_court','administration',(a*.38,-b*.20)))
        if lv>=8:specs.append(('ritual_court','ritual',(a*.62,b*.55)))
        for asset,role,pref in specs:
            candidates=[]
            for angle in (0,90,180,270):
                ww,hh=sizes0[asset][::1 if angle%180==0 else -1]
                xx,yy=np.meshgrid(np.arange(-a+ww/2+8,a-ww/2-7,2),np.arange(-b+hh/2+8,b-hh/2-7,2));xx=xx.ravel();yy=yy.ravel()
                ok=(abs(xx)+ww/2+1.6<a-6.1)&(abs(yy)+hh/2+1.6<b-6.1)
                pad=(5.5 if lv<7 else 6.5)/2+1.8
                for line in main_x:ok &= abs(xx-line)>ww/2+pad
                for line in main_y:ok &= abs(yy-line)>hh/2+pad
                for _,_,_,q,_ in precincts:
                    lo,bot,hi,top=q.bounds
                    ok &= (xx+ww/2+4<lo)|(xx-ww/2-4>hi)|(yy+hh/2+4<bot)|(yy-hh/2-4>top)
                xx,yy=xx[ok],yy[ok]
                if not len(xx):continue
                t=math.radians(angle);front=np.array([-math.sin(t),math.cos(t)]);ex=xx+front[0]*sizes0[asset][1]/2;ey=yy+front[1]*sizes0[asset][1]/2
                dist=np.minimum(np.min(abs(ex[:,None]-np.array(main_x)),axis=1),np.min(abs(ey[:,None]-np.array(main_y)),axis=1))
                score=np.hypot(xx-pref[0],yy-pref[1])+.6*dist
                for j in np.argsort(score)[:5]:
                    cx,cy=float(xx[j]),float(yy[j]);q=box(cx-ww/2,cy-hh/2,cx+ww/2,cy+hh/2)
                    if inside.covers(q.buffer(1.6)) and not arteries.intersects(q.buffer(.8)) and all(q.distance(v[3])>=4 for v in precincts):candidates.append((float(score[j]),cx,cy,angle,q))
            assert candidates,(idx,asset,'no precinct')
            _,cx,cy,ang,q=min(candidates,key=lambda c:c[0]);precincts.append((asset,(cx,cy),ang,q,role))
        cuts=unary_union([q.buffer(2.,join_style=2) for _,_,_,q,_ in precincts]);new=[]
        for rd in roads:
            if rd['kind']!='lane':new.append(rd);continue
            g=LineString(rd['points']).difference(cuts)
            for seg in getattr(g,'geoms',[g]):
                if seg.geom_type=='LineString' and seg.length>1:new.append(dict(rd,points=list(seg.coords)))
        roads=new
        from shapely.ops import nearest_points
        for asset,c,ang,q,role in precincts:
            t=math.radians(ang);front=np.array([-math.sin(t),math.cos(t)]);door=np.array(c)+front*(sizes0[asset][1]/2+1.6)
            options=[]
            for rd in roads:
                line=LineString(rd['points']);pt=nearest_points(Point(door),line)[1];link=LineString([door,pt]);area=link.buffer(1.3,cap_style=2)
                if link.length>.05 and not any(area.intersects(z) for _,_,_,z,_ in precincts):options.append((link.length,link))
            assert options,(idx,asset,'access')
            _,link=min(options,key=lambda p:p[0]);road(list(link.coords),1.4,'court_access')
    rp=unary_union([LineString(r['points']).buffer(r['width']/2,cap_style=2,join_style=2) for r in roads]);forbidden=rp.buffer(.45)
    if core is not None:
        forbidden=forbidden.union(core.boundary.buffer(3.1)).union(unary_union([box(px-4.35,py-4.35,px+4.35,py+4.35) for px,py in tower_points]))
        # Gatehouse canopy reservation is wider than the road itself.
        for g in ports:
            px,py=g['center'];forbidden=forbidden.union(rotate(box(px-5.5,py-3.1,px+5.5,py+3.1),g['edge_angle'],origin=(px,py)))
    forbidden_prepared=prep(forbidden);zone_prepared={id(inside):prep(inside)}
    if outside is not None:zone_prepared[id(outside)]=prep(outside)
    obounds=np.zeros((target,4));
    sizes={k:np.ptp(lib[k].arrays()[0],axis=(0,1))[:2] for k in KEYS}
    def put(asset,c,angle,scale,zone,role,block=None):
        c=np.array(c);ww,hh=sizes[asset]*scale;px,py=c;poly=rotate(box(px-ww/2,py-hh/2,px+ww/2,py+hh/2),angle,origin=tuple(c))
        if not zone_prepared[id(zone)].covers(poly) or forbidden_prepared.intersects(poly):return False
        mnx,mny,mxx,mxy=poly.bounds;ob=obounds[:len(occupied)];near=np.flatnonzero((ob[:,0]<mxx+.45)&(ob[:,2]>mnx-.45)&(ob[:,1]<mxy+.45)&(ob[:,3]>mny-.45))
        if any(poly.distance(occupied[i])<.45 for i in near):return False
        placements.append({'id':f'building_{len(placements):03d}','asset':asset,'center':c.tolist(),'angle':angle,'scale':scale,'role':role,'block':block,'outside':bool(core is not None and not core.covers(poly)),'slot':{'w':float(ww),'h':float(hh),'angle':angle,'outside':bool(core is not None and not core.covers(poly))},'footprint':list(poly.exterior.coords)})
        obounds[len(occupied)]=poly.bounds;occupied.append(poly);return True
    # Candidate frontage locations on both sides of actual roads; entrances face the lane.
    def frontage(zone,urban):
        candidates=[]
        for rd in roads:
            for u,v in zip(rd['points'],rd['points'][1:]):
                u,v=np.array(u),np.array(v);d=v-u;ln=np.linalg.norm(d);d/=ln;n=np.array([-d[1],d[0]])
                for t in np.arange(3.8,ln-2.8,3.0):
                    for side in (-1,1):
                        p=u+d*t;angle=math.degrees(math.atan2(d[1],d[0]))+(180 if side<0 else 0)
                        # Library front is +Y in plan coordinates after its Y reflection.
                        # For a building on +n side, front must face -n (rotation +180).
                        angle=(angle+180)%360
                        c=p+n*side*(rd['width']/2+4.2)
                        if zone.covers(Point(c)):candidates.append((c,angle,rd['kind']))
        return candidates
    ins=frontage(inside,lv>=3);outs=frontage(outside,False) if outside is not None else []
    # Larger civic buildings occupy selected blocks, not a scattering of oversized houses.
    def civic(asset,zone,role,preferred=None,scale=.92):
        cand=ins if zone is inside else outs
        # Try actual frontage and block interiors, retaining a courtyard where feasible.
        opts=[]
        for c,angle,kind in cand:
            opts.append((c,angle))
        if zone is inside:
            for i,j,p in blocks:
                cx,cy=p.centroid.coords[0];opts.extend([(np.array([cx,cy]),q) for q in (0,180,90,270)])
        if preferred is None:preferred=(0,0)
        opts.sort(key=lambda v:np.linalg.norm(v[0]-preferred))
        for sc in (scale,scale*.90,scale*.80):
            for c,ang in opts:
                if put(asset,c,ang,sc,zone,role):return True
        return False
    for asset,c,ang,q,role in precincts:
        assert put(asset,c,ang,1.,inside,role),(idx,asset,'reserved footprint')
        courts.append(q)
    civic_specs=[]
    if lv>=1:civic_specs.append(('granary',inside,'storage',(-x*.30,-y*.28),.83))
    if lv>=2:civic_specs.append(('market',inside,'commerce',(x*.22,y*.16),.9))
    if 3<=lv<6:civic_specs.append(('admin',inside,'administration',(a*.25,-b*.18),.9))
    if lv>=4:civic_specs.extend([('workshop',outside,'industry',(a*.65,b+10),.8),('market',outside,'commerce',(ax,b+10),.8)])
    if lv>=5:civic_specs.extend([('granary',inside,'storage',(a*.58,b*.28),.86)])
    if lv>=6:civic_specs.extend([('workshop',outside,'industry',(-a-9,ay),.85)])
    if lv>=8:civic_specs.extend([('market',inside,'commerce',(a*.56,-b*.36),1.),('workshop',inside,'industry',(a*.65,-b*.65),.88)])
    if lv>=9:civic_specs.extend([('market',inside,'commerce',(-a*.55,b*.1),1.),('granary',inside,'storage',(-a*.6,-b*.52),.9)])
    if 6<=lv<8:civic_specs.append(('ritual',inside,'ritual',(-a*.44,b*.32),.91))
    for asset,zone,role,pref,sc in civic_specs:
        assert civic(asset,zone,role,pref,sc),(idx,asset,role)
    # Distribute residences among active frontage blocks, then densify selected streets.
    outside_target=0 if lv<3 else round(target*(.24 if lv<6 else .20))
    def fill(zone,cand,n,isout):
        # Prefer houses in contiguous runs: candidate distances to civic/previous houses then random local variation.
        rng.shuffle(cand)
        # Fill street fronts as runs within districts, rather than interleaving isolated lots.
        groups={}
        for c,ang,kind in cand:groups.setdefault((int((c[0]+x)//27),int((c[1]+y)//24)),[]).append((c,ang,kind))
        ks=list(groups);rng.shuffle(ks);ordered=[]
        for k in ks:
            group=groups[k];group.sort(key=lambda t:(round(t[1]/90)%4,round(t[0][1]/6),t[0][0]));ordered.extend(group)
        def count():return sum(p['outside']==isout for p in placements)
        for sc0 in (1.02,.92,.82,.72,.62):
            for c,ang,kind in ordered:
                if count()>=n:return
                thatch=(.93 if lv<2 else .68 if lv==2 else .34 if lv<5 else .10) if not isout else .60
                asset=rng.choice(['thatch_a','thatch_b'] if rng.random()<thatch else ['home_a','home_b'])
                # Only mild variation in footprint: no skyscraper-sized ordinary houses.
                sc=sc0*rng.uniform(.94,1.05);ang+=rng.choice([-5,0,0,4]) if lv<3 else 0
                put(asset,c,ang,sc,zone,'residential')
        if count()<n:
            # Fill remaining frontages at adapted setback; no disconnected random infill.
            for rd in roads:
                for u,v in zip(rd['points'],rd['points'][1:]):
                    u,v=np.array(u),np.array(v);d=v-u;ln=np.linalg.norm(d);d/=ln;nn=np.array([-d[1],d[0]])
                    for t in np.arange(3,ln-2,2):
                        for side in (-1,1):
                            if count()>=n:return
                            c=u+d*t+nn*side*(rd['width']/2+3.6);ang=math.degrees(math.atan2(d[1],d[0]))+(180 if side>0 else 0)
                            put('thatch_a' if lv<3 or isout else 'home_a',c,ang,.62,zone,'residential')
        assert count()==n,(idx,isout,count(),n)
    if outside is not None:fill(outside,outs,outside_target,True)
    fill(inside,ins,target-outside_target,False)
    if lv<3:
        # Field plots are adjacent to village, never in the road or under roofs.
        for _ in range(500):
            if len(fields)>=lv+2:break
            c=(rng.uniform(-x+6,x-6),rng.uniform(-y+5,y-5));ww=rng.uniform(8,15);hh=rng.uniform(6,11);p=rotate(box(c[0]-ww/2,c[1]-hh/2,c[0]+ww/2,c[1]+hh/2),rng.choice([-8,0,8]),origin=c)
            if extent.buffer(-1).covers(p) and not forbidden.intersects(p) and all(p.distance(q)>.7 for q in occupied+fields):fields.append(p)
    assert len(placements)==target and all(occupied[i].distance(q)>=.44 for i,p in enumerate(occupied) for q in occupied[i+1:])
    assert all(not rp.intersects(p) for p in occupied)
    if core is not None:assert all(p.distance(core.boundary)>5.9 for p in occupied)
    # Palace court is reserved; garden/fields are not counted as buildings.
    for i,p in enumerate(tower_points):placements.append({'id':f'tower_{i:02d}','center':p})
    return {'id':idx,'level':lv,'name':name,'width':w,'height':h,'target':target,'count':target,'outside':outside_target,'roads':roads,'placements':placements,'gate_ports':ports,'core':list(core.exterior.coords) if core is not None else [],'fields':[list(p.exterior.coords) for p in fields],'courts':[list(p.exterior.coords) for p in courts if p.geom_type=='Polygon'],'wall_height_scale':.76 if lv==3 else 1 if lv<=6 else 1.12,'camera':[60,10,0],'ground_mix':[.5,.5]}


def mesh(plan,ns):
    lib=ns['library'];chunks=[]
    for b in plan['placements']:
        if not b['id'].startswith('building'):continue
        v,uv,n,m=lib[b['asset']].arrays();t=math.radians(b['angle']);R=np.float32([[math.cos(t),-math.sin(t),0],[math.sin(t),math.cos(t),0],[0,0,1]])
        chunks.append((v@R.T*b['scale']+np.float32([*b['center'],0]),uv,n@R.T,m))
    if plan['core']:
        v,uv,n,m=ns['walls'](plan,lib).arrays();z=plan['wall_height_scale'];v[:,:,2]*=z;n[:,2]/=z;n/=np.linalg.norm(n,axis=1,keepdims=True);chunks.append((v,uv,n,m))
    V,UV,N,M=[np.concatenate([c[i] for c in chunks],axis=0) for i in range(4)]
    assert np.isfinite(V).all() and np.isfinite(UV).all() and np.max(abs(np.linalg.norm(N,axis=1)-1))<1e-5
    assert np.min(np.linalg.norm(np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]),axis=1))>1e-8
    return V,UV,N,M


def ground(plan,grass,warm,ppu=8):
    # Same orthographic map projection as V3. Terrain extends beyond buildings with a feathered edge.
    import cv2
    az,el=np.radians([10,60]);R=np.array([np.cos(az),-np.sin(az)]);U=np.array([-np.sin(el)*np.sin(az),-np.sin(el)*np.cos(az)])
    W=int(math.ceil((plan['width']+plan['height']*.2+44)*ppu/2)*2);H=int(math.ceil((plan['height']+plan['width']*.2+44)*ppu/2)*2);O=np.array([W/2,H/2+30*ppu/8]);Y,X=np.indices((H,W),dtype=np.float32);inv=np.linalg.inv(np.stack([R,-U])*ppu);wx=(X-O[0])*inv[0,0]+(Y-O[1])*inv[0,1];wy=(X-O[0])*inv[1,0]+(Y-O[1])*inv[1,1]
    def tex(im):return cv2.remap(im,(wx*3+im.shape[1]/2).astype(np.float32),(wy*3+im.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    base=tex(grass);soil=tex(warm);mix=(base.astype(np.float32)*.5+soil.astype(np.float32)*.5);mask=Image.new('L',(W,H));d=ImageDraw.Draw(mask)
    def xy(p):return tuple(np.rint(np.array([np.dot(p,R),-np.dot(p,U)])*ppu+O).astype(int))
    for r in plan['roads']:d.line([xy(p) for p in r['points']],fill=255,width=max(1,round(r['width']*ppu*.91)),joint='curve')
    road=np.asarray(mask,dtype=np.float32)/255
    # Compacted dusty streets: retain sampled texture, increase lightness and reduce chroma.
    dust=soil.astype(np.float32);dust=dust*.42+np.array([163,143,112],np.float32)*.58
    mix=mix*(1-road[:,:,None]*.88)+dust*road[:,:,None]*.88
    for p in plan['fields']:
        m=Image.new('L',(W,H));ImageDraw.Draw(m).polygon([xy(q) for q in p],fill=255);f=np.asarray(m)>0;rows=(.88+.12*np.cos(wy*3.2));mix[f]=np.clip(mix[f]*np.array([.84,1.04,.72])*rows[f,None],0,255)
    for p in plan['courts']:
        m=Image.new('L',(W,H));ImageDraw.Draw(m).polygon([xy(q) for q in p],fill=255);f=np.asarray(m)>0;mix[f]=mix[f]*.35+soil[f]*.65
    # Fade footprint to existing grass, not rectangular backdrop.
    land=Image.new('L',(W,H));d=ImageDraw.Draw(land)
    if plan['core']:d.polygon([xy(q) for q in plan['core']],fill=255)
    for b in plan['placements']:
        if 'footprint' in b:d.polygon([xy(q) for q in b['footprint']],fill=255)
    for p in plan['fields']:d.polygon([xy(q) for q in p],fill=255)
    for r in plan['roads']:d.line([xy(p) for p in r['points']],fill=255,width=max(1,round(r['width']*ppu)),joint='curve')
    land=np.asarray(land);dist=cv2.distanceTransform(255-land,cv2.DIST_L2,3);alpha=np.clip(1-(dist-ppu*2)/(ppu*5),0,1);alpha=alpha*alpha*(3-2*alpha)
    return Image.fromarray(np.uint8(np.dstack([np.clip(mix,0,255),alpha*255]))),Image.fromarray(base),O


def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--source',type=Path,default=Path(__file__).with_name('build_models_v3.py'));p.add_argument('--tier',default='all');p.add_argument('--warm',type=Path);p.add_argument('--plans-only',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    work=a.inputs/'inputs/work';ns=load_library(a.source,work);lib=ns['library'];grass=np.asarray(Image.open(next(work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'))
    # Use the approved warm terrain atlas crop.
    warm=np.asarray(Image.open(a.warm or Path(__file__).with_name('warm_terrain.webp')).convert('RGB'))
    ids=range(12) if a.tier=='all' else [int(a.tier)];report=[]
    for i in ids:
        pl=plan(i,lib);d=a.out/f'tier_{i:02d}';d.mkdir(exist_ok=True);(d/'render_manifest.json').write_text(json.dumps(pl,ensure_ascii=False,indent=2))
        if not a.plans_only:
            g,bg,pivot=ground(pl,grass,warm);g.save(d/'ground.png');pl['canvas']=list(g.size);pl['pivot']=pivot.tolist();(d/'render_manifest.json').write_text(json.dumps(pl,ensure_ascii=False,indent=2));
            V,UV,N,M=mesh(pl,ns);np.savez_compressed(d/'scene_mesh.npz',triangles=V,uv=UV,normals=N,material=M);pl['triangles']=len(V)
        report.append({k:pl[k] for k in ('id','level','name','width','height','count','outside')});report[-1].update(gates=len(pl['gate_ports']),towers=sum(p['id'].startswith('tower') for p in pl['placements']),triangles=pl.get('triangles'))
        print('tier',i,report[-1],flush=True)
    (a.out/'tiers.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
