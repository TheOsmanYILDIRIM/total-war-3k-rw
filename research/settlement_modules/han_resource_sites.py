"""Han resource-settlement 3D library. Same V3 geometry, scale and Cycles art direction.
All existing visual slots: 4 six-stage chains, 14 fixed county types, 1 neutral pass.
Procedural preview candidates, not a historical reconstruction or an active mod install.
"""
import argparse, hashlib, json, math, random, shutil
from pathlib import Path
import numpy as np
from PIL import Image
from shapely.geometry import box
from han_city_tiers import load_library, ground

ROOT=Path(__file__).resolve().parent
CHAINS=('farms','livestock','horses','fish')
FIXED=('lumber','tea','spice','silk','iron','copper','jade','salt','tools','craftsmen_armour','craftsmen_weapon','craftsmen_mounts','temple','trade_port','gate_pass')
SLOTS=[(k,i) for k in CHAINS for i in range(6)]+[(k,0) for k in FIXED]
# Derived palette variants; shared source normal maps and world UV units, no new AI sprites.
EXTRA={
 'crop_leaf':('thatch',(88,113,55),.91,2.0),
 'crop_gold':('thatch',(168,137,65),.94,2.0),
 'leaf_dark':('thatch',(63,88,49),.96,2.0),
 'water':('stone',(68,105,111),.30,4.0),
 'salt_white':('stone',(191,184,157),.89,3.0),
 'iron_ore':('stone',(91,81,70),.91,3.0),
 'copper_ore':('stone',(105,126,92),.90,3.0),
 'jade_ore':('stone',(81,124,100),.77,3.0),
 'animal_hide':('timber',(116,85,59),.91,2.0),
 'animal_light':('plaster',(178,159,129),.94,2.0),
 'silk_red':('cloth',(147,70,52),.85,2.0),
}
def asset_id(kind,level):
    return f'{kind}_{level:02d}' if kind in CHAINS else f'{kind}_fixed'

def make_palette(inputs,out):
    for channel in ('albedo','normals'):
        (out/channel).mkdir()
        for src in (inputs/channel).glob('*.png'):
            shutil.copy2(src,out/channel/src.name)
    for name,(base,rgb,rough,repeat) in EXTRA.items():
        im=np.asarray(Image.open(inputs/'albedo'/f'{base}.png').convert('RGB'),np.float32)
        y=im@np.array([.2126,.7152,.0722],np.float32)
        gain=np.clip(1+(y-np.median(y))/255*.58,.72,1.26)
        if name=='water':gain=1+(gain-1)*.22
        Image.fromarray(np.uint8(np.clip(gain[:,:,None]*np.array(rgb),0,255))).save(out/'albedo'/f'{name}.png')
        if name=='water':
            Image.new('RGB',(im.shape[1],im.shape[0]),(128,128,255)).save(out/'normals'/f'{name}.png')
        else:shutil.copy2(inputs/'normals'/f'{base}.png',out/'normals'/f'{name}.png')

def build(kind,lv,ns):
    assert (kind,lv) in SLOTS
    lib=ns['library']; Mesh=ns['Mesh']; m=Mesh(); roof=ns['roof'];rng=random.Random(3421+SLOTS.index((kind,lv))*73)
    mi={n:i+12 for i,n in enumerate(EXTRA)}
    ns['REPEAT']=np.r_[ns['REPEAT'][:12],[v[3] for v in EXTRA.values()]]
    # The Mesh functions retain the globals of the loaded V3 module.
    assert Mesh.face.__globals__ is ns
    fields=[];roads=[];courts=[];lights=[];features=[];buildings=[]
    w,d=(37+lv*5.8,30+lv*4.4) if kind in CHAINS else (49.,36.)
    if kind=='gate_pass':w,d=42.,27.
    def mark(n):features.append(n)
    def b(x,y,z,ww,dd,h,mat):m.box(x,y,z,ww,dd,h,mat)
    def put(name,x,y,s=1,angle=0,lamp=True):
        q=lib[name];m.append(q,(x,y,0),angle,s);v=q.arrays()[0];a=math.radians(angle);R=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
        xy=v[:,:,:2].reshape(-1,2)@R.T*s+[x,y];bounds=[*xy.min(0),*xy.max(0)]
        buildings.append({'asset':name,'center':[x,y],'angle':angle,'scale':s,'bounds':bounds})
        if lamp:
            front=np.array([0,np.ptp(v,axis=(0,1))[1]*s/2+.45])@R.T+[x,y];lights.append({'position':[float(front[0]),float(front[1]),1.5*s],'power':.7,'radius':3.8})
    def poly(x0,y0,x1,y1):
        return [[x0,y0],[x1,y0],[x1,y1],[x0,y1]]
    def road(a,b,width=2.4):
        roads.append({'points':[a,b],'width':width,'kind':'lane'})
    def rail(x0,y0,x1,y1,h=1.05,opening=0):
        dx=x1-x0;dy=y1-y0;ln=math.hypot(dx,dy);n=max(1,math.ceil(ln/2.5))
        for t in np.linspace(0,1,n+1):
            x=x0+t*dx;y=y0+t*dy
            if opening and abs(t-.5)*ln<opening/2:continue
            b(x,y,0,.19,.19,h+.13,1)
        for a,c in zip(np.linspace(0,1,n+1)[:-1],np.linspace(0,1,n+1)[1:]):
            if opening and abs((a+c)/2-.5)*ln<opening/2+.4:continue
            for z in (.35,h*.78):
                ns['beam'](m,[x0+a*dx,y0+a*dy,z],[x0+c*dx,y0+c*dy,z],.13,.16,1)
    def fence(x,y,ww,dd):
        rail(x-ww/2,y-dd/2,x+ww/2,y-dd/2)
        rail(x-ww/2,y+dd/2,x+ww/2,y+dd/2,opening=3.5)
        rail(x-ww/2,y-dd/2,x-ww/2,y+dd/2);rail(x+ww/2,y-dd/2,x+ww/2,y+dd/2)
    def ellipsoid(x,y,z,rx,ry,rz,mat,n=8):
        def p(t,a):return [x+rx*math.sin(t)*math.cos(a),y+ry*math.sin(t)*math.sin(a),z+rz*math.cos(t)]
        for t,tt in zip(np.linspace(0,math.pi,6)[:-1],np.linspace(0,math.pi,6)[1:]):
            for a,aa in zip(np.linspace(0,2*math.pi,n+1)[:-1],np.linspace(0,2*math.pi,n+1)[1:]):
                q=[p(t,a),p(tt,a),p(tt,aa),p(t,aa)]
                m.face(q,mat,np.mean(q,axis=0)-[x,y,z])
    def cylinder(p,q,r,mat,n=10,r2=None):
        p=np.array(p,float);q=np.array(q,float);axis=q-p;axis/=np.linalg.norm(axis)
        v=np.cross(axis,[0,0,1] if abs(axis[2])<.95 else [1,0,0]);v/=np.linalg.norm(v);u=np.cross(axis,v)
        ring=lambda c,rr:[c+rr*(v*math.cos(i*2*math.pi/n)+u*math.sin(i*2*math.pi/n)) for i in range(n)]
        a=ring(p,r);bb=ring(q,r if r2 is None else r2)
        m.face(a,mat,-axis);m.face(bb,mat,axis)
        for i in range(n):j=(i+1)%n;m.face([a[i],a[j],bb[j],bb[i]],mat,(a[i]+a[j])/2-p)
    def tree(x,y,s=1,plantation=False):
        if plantation:
            cylinder([x,y,0],[x,y,.85*s],.10*s,1,6)
            for dx,dy in ((-.38,0),(.3,-.27),(.18,.32)):
                ellipsoid(x+dx*s,y+dy*s,.65*s,.58*s,.46*s,.44*s,mi['crop_leaf'],6)
        else:
            cylinder([x,y,0],[x,y,3.25*s],.19*s,1,7,r2=.11*s)
            for dx,dy,z in ((-.6,.2,2.8),(.5,.4,3.2),(.1,-.6,3.3),(0,0,4.1)):
                ellipsoid(x+dx*s,y+dy*s,z*s,1.35*s,1.13*s,1.15*s,mi['leaf_dark'],8)
    def crop_plot(x0,y0,x1,y1,mode='grain'):
        fields.append(poly(x0,y0,x1,y1));mark('planted_'+mode)
        if mode=='grain':
            for x in np.arange(x0+.5,x1-.3,1.28):
                b(x,(y0+y1)/2,.01,.57,y1-y0-.45,.14,4)
                for y in np.arange(y0+.6,y1-.3,1.05):
                    zz=.42+rng.random()*.22
                    for off in (-.16,.17):
                        m.face([[x-.15+off,y-.11,.12],[x+.15+off,y-.11,.12],[x+off,y+.08,zz]],mi['crop_gold' if lv>=2 else 'crop_leaf'],[0,-1,0])
                        m.face([[x+off,y-.17,.12],[x+off,y+.17,.12],[x+off,y,zz]],mi['crop_gold' if lv>=2 else 'crop_leaf'],[1,0,0])
        else:
            for x in np.arange(x0+1.1,x1-.7,2.5 if mode=='tea' else 3.3):
                for y in np.arange(y0+1.1,y1-.7,2.4 if mode=='tea' else 3.2):
                    tree(x,y,.75 if mode=='tea' else .9,mode!='mulberry')
    def pen_animal(x,y,horse=False,i=0):
        col=mi['animal_light' if i%3==0 else 'animal_hide']
        L=1.28 if horse else 1.04;h=1.12 if horse else .80
        ellipsoid(x,y,h+.31,L,.43,.42,col)
        for xx in (-.65,.66):
            for yy in (-.29,.29):cylinder([x+xx,y+yy,.012],[x+xx*.96,y+yy,h+.1],.09,col,6,r2=.13)
        cylinder([x+.67,y,h+.35],[x+L+.18,y,h+.93 if horse else h+.46],.27,col,7,r2=.19)
        ellipsoid(x+L+.28,y,h+.80 if horse else h+.41,.38,.23,.25,col,7)
        if horse:
            b(x+.85,y,h+.51,.22,.13,.63,7)
        else:
            for sy in (-1,1):cylinder([x+L+.15,y+sy*.14,h+.55],[x+L+.18,y+sy*.43,h+.83],.08,5,5,r2=.025)
        ns['beam'](m,[x-L*.85,y,h+.35],[x-L-.28,y+.1,h*.52],.10,.11,7)
    def water(x,y,ww,dd):
        b(x,y,.015,ww,dd,.065,mi['water']);mark('water_basin')
    def dock(x,y,ww,dd):
        for xx in (x-ww/2+.25,x+ww/2-.25):
            for yy in np.arange(y-dd/2+.35,y+dd/2,.95):b(xx,yy,0,.22,.22,.54,1)
        for yy in np.arange(y-dd/2+.18,y+dd/2,.36):b(x,yy,.45,ww,.33,.14,8)
    def boat(x,y,s=1,sail=False):
        points=np.array([[-3.2,0],[-2.2,-.84],[1.9,-.86],[3.5,0],[1.9,.86],[-2.2,.84]])*s
        top=np.c_[points+[x,y],np.full(6,.64*s+.10)]
        low=top.copy();low[:,:2]=(low[:,:2]-[x,y])*.68+[x,y];low[:,2]=.14
        for i in range(6):j=(i+1)%6;m.face([low[i],low[j],top[j],top[i]],8)
        m.face(top,7,[0,0,1]);b(x,y,.64*s,3.4*s,1.22*s,.12,8)
        if sail:
            cylinder([x,y,.7*s],[x,y,4.6*s],.10*s,1,8)
            m.face([[x,y-.12*s,1.4*s],[x+2.3*s,y-.12*s,1.7*s],[x+1.8*s,y-.12*s,4.1*s],[x,y-.12*s,4.4*s]],6)
            m.face([[x,y-.11*s,4.4*s],[x+1.8*s,y-.11*s,4.1*s],[x+2.3*s,y-.11*s,1.7*s],[x,y-.11*s,1.4*s]],6)
        else:
            for xx in (x-.95*s,x+.8*s):b(xx,y,.75*s,.65*s,.7*s,.25*s,1)
    def stack(x,y,mat=8,n=3):
        for i in range(n):b(x,y,.38*i,1.32,1.03,.34,mat)
    def rock(x,y,z,s,mat=5):
        ellipsoid(x,y,z+.8*s,1.2*s,.8*s,.8*s,mat,7)
    def shed(x,y,ww,dd,mat=3):
        for xx in (-1,1):
            for yy in (-1,1):b(x+xx*(ww/2-.35),y+yy*(dd/2-.35),0,.25,.25,2.35,1)
        roof(m,x,y,ww,dd,2.45,.95,mat,hip=.32,lift=.06)
    # Agricultural chains: grow actual cultivated/animal area and facilities rather than scale the same bitmap.
    if kind=='farms':
        put('thatch_a',-w*.29,-d*.33,.72 if lv<2 else .88)
        put('granary',w*.25,-d*.32,.65+.06*lv)
        if lv>=3:put('home_a',0,-d*.32,.68)
        if lv>=5:put('admin',w*.32,d*.32,.58)
        for i in range(2+(lv>=2)+(lv>=4)):
            x0=-w/2+2+i*(w-4)/(2+(lv>=2)+(lv>=4));x1=x0+(w-4)/(2+(lv>=2)+(lv>=4))-1.7
            crop_plot(x0,-d*.12,x1,d*.36 if lv<5 else d*.23)
        road([-w/2,-d*.17],[w/2,-d*.17],2.6)
        for x in (-w*.32,w*.31):stack(x,-d*.17,3,2)
        mark('grain_storage')
    elif kind in ('livestock','horses'):
        horse=kind=='horses';put('thatch_b',-w*.30,-d*.32,.74)
        shed(w*.26,-d*.31,9+lv*.8,5.4,2 if horse and lv>=2 else 3)
        if lv>=3:put('granary',0,-d*.32,.64)
        nw=1+(lv>=2)+(lv>=4)
        for i in range(nw):
            xx=-w/2+2+(i+.5)*(w-4)/nw;ww=(w-4)/nw-1.4
            fence(xx,d*.13,ww,d*.48)
            for j in range(3+lv):
                x=xx+(-.33+(j%3)*.33)*ww;y=d*.13+(-.29+(j//3)*.24)*d*.48
                pen_animal(x,y,horse,j)
            b(xx,d*.13-d*.19,0,min(3.8,ww*.55),.62,.48,8)
        road([-w/2,-d*.17],[w/2,-d*.17]);mark('horse_paddock' if horse else 'livestock_enclosure')
    elif kind in ('fish','trade_port'):
        trade=kind=='trade_port'
        water(0,d*.20,w-3,d*.51)
        put('market' if trade else 'thatch_a',-w*.29,-d*.30,.9 if trade else .7)
        put('granary',w*.29,-d*.30,.86 if trade else .64+.045*lv)
        if trade or lv>=3:put('home_b',0,-d*.31,.65)
        dock(0,-d*.055,w-4,3.4)
        for i,x in enumerate(np.linspace(-w*.31,w*.31,2+(trade or lv>=2))):
            dock(float(x),d*.065,2.2,d*.25)
            boat(float(x)+2.4,d*.25,.83 if trade else .54+.045*lv,trade or lv>=4)
        if trade:
            for x in (-w*.35,-w*.22,w*.18,w*.31):stack(x,-d*.10,8,3)
            mark('cargo_wharf')
        else:
            for x in (-w*.28,0,w*.28):
                for y in (-d*.10,-d*.06):b(x,y,.54,2,.65,.08,6)
            mark('fishing_boats_and_drying_racks')
        road([-w/2,-d*.16],[w/2,-d*.16])
    elif kind in ('tea','spice','silk'):
        put('home_a',-w*.31,-d*.32,.83);put('workshop' if kind=='silk' else 'granary',w*.24,-d*.31,.88)
        for x0,x1 in ((-w/2+2,-1.4),(1.4,w/2-2)):crop_plot(x0,-d*.11,x1,d*.42,'mulberry' if kind=='silk' else kind)
        road([0,-d*.18],[0,d*.46],2.6)
        if kind=='silk':
            for x in (-4,0,4):b(x,-d*.13,.18,2.8,.9,.66,8);b(x,-d*.13,.87,2.2,.7,.10,mi['silk_red'])
            mark('silk_reeling_and_mulberry')
        elif kind=='spice':
            for x in (-5,0,5):b(x,-d*.16,.08,3.4,1.5,.24,8);b(x,-d*.16,.34,3.1,1.2,.10,11)
            mark('spice_drying_trays')
        else:mark('tea_processing_and_rows')
    elif kind=='lumber':
        put('workshop',-w*.30,-d*.30,.89);put('thatch_b',w*.28,-d*.32,.82)
        for x in np.arange(-w*.42,w*.43,5.6):
            for y in (d*.16,d*.34):tree(x+rng.uniform(-.6,.6),y,.75+rng.random()*.27)
        for x in (-w*.26,0,w*.25):
            for j in range(4):cylinder([x-3,-d*.035+j*.7,.4],[x+3,-d*.035+j*.7,.4],.31,1,9)
        road([-w/2,d*.08],[w/2,d*.08]);mark('timber_yard')
    elif kind in ('iron','copper','jade'):
        ore=mi[kind+'_ore'];put('workshop',-w*.28,d*.28,.90);put('thatch_a',w*.28,d*.30,.75)
        # Rock cut with ascending terraces, dark shaft entrance and timber supports.
        for i in range(4):
            yy=-d*.34+i*2.6;ww=w*.79-i*3.8
            b(0,yy,0,ww,4.6,3.7-i*.63,5)
            for j,x in enumerate(np.linspace(-ww*.44,ww*.44,7)):
                rock(float(x),yy-1.1,2.5-i*.53,.7+rng.random()*.52,ore if (i+j)%4==0 else 5)
        b(0,-d*.13,0,5.8,.9,3.2,7)
        for x in (-3,3):b(x,-d*.10,0,.43,.63,3.5,1)
        b(0,-d*.10,3.3,6.5,.65,.5,1)
        for i in range(7):rock(-w*.28+i*1.6,d*.03,0,.7+rng.random()*.3,ore)
        road([0,-d*.06],[0,d*.46],3.4);mark('terraced_mine_and_ore_stockpile')
    elif kind=='salt':
        put('granary',-w*.28,-d*.32,.83);put('thatch_a',w*.28,-d*.32,.8)
        for i,x in enumerate((-w*.26,w*.26)):
            for j,y in enumerate((0,d*.26)):
                ww=w*.43;dd=d*.20;water(x,y,ww,dd)
                if (i+j)%2:b(x,y,.09,ww-.5,dd-.5,.06,mi['salt_white'])
                for xx in (-1,1):b(x+xx*ww/2,y,0,.42,dd,.25,4)
                for yy in (-1,1):b(x,y+yy*dd/2,0,ww,.42,.25,4)
        road([0,-d*.16],[0,d*.46],2.4);mark('salt_evaporation_pans')
    elif kind in ('tools','craftsmen_armour','craftsmen_weapon','craftsmen_mounts'):
        put('workshop',-w*.27,-d*.30,1.05);put('home_b',w*.30,-d*.31,.9)
        shed(w*.22,d*.24,12,7,2)
        for i,x in enumerate((-w*.32,-w*.16,0)):
            b(x,d*.18,0,4.1,1.4,1.05,8)
            if kind=='craftsmen_mounts':
                for y in (d*.12,d*.24):pen_animal(x,y+2,True,i)
            elif kind=='craftsmen_armour':
                for dx in (-1.15,.3,1.3):
                    b(x+dx,d*.18,1.05,.14,.17,1.2,1);b(x+dx,d*.18,1.5,.68,.32,.66,5)
            elif kind=='craftsmen_weapon':
                for dx in np.linspace(-1.4,1.4,5):
                    cylinder([x+dx,d*.18,1.05],[x+dx,d*.18,3.1],.065,1,6);b(x+dx,d*.18,3.0,.15,.10,.48,5)
            else:
                for dx in (-1.2,-.2,.8):b(x+dx,d*.18,1.05,.7,.26,.14,5)
        if kind!='craftsmen_mounts':
            cylinder([w*.36,-d*.05,0],[w*.36,-d*.05,1.65],1.15,11,10,r2=.8)
            rock(w*.36,-d*.05,1.4,.45,7)
        road([-w/2,-d*.04],[w/2,-d*.04],3);mark(kind+'_production_yard')
    elif kind=='temple':
        put('ritual_court',0,-1,1.10)
        for x in (-w*.38,w*.38):
            for y in (-d*.33,d*.31):tree(x,y,.85)
        road([0,d*.48],[0,d*.34],4.0);mark('ritual_precinct')
    elif kind=='gate_pass':
        opening=7.;side=(w-6-opening)/2
        for sign in (-1,1):
            xx=sign*(opening/2+side/2)
            b(xx,0,0,side,5,.48,5);b(xx,0,.48,side-.25,4.6,4.25,4);b(xx,0,4.73,side,5,.38,5)
            b(sign*(w/2-5.5),0,0,7.2,7.2,5.2,4);m.append(lib['tower_house'],(sign*(w/2-5.5),0,5.2),0,.85)
        b(0,0,3.75,opening,4.6,1.36,4);m.append(lib['gate_house'],(0,0,5.11),0,1.0)
        for x in (-opening/2-.35,opening/2+.35):lights.append({'position':[x,2.8,2.5],'power':.8,'radius':3.8})
        road([0,-d/2],[0,d/2],opening-.6);mark('open_defensive_pass')
    V,UV,N,M=m.arrays()
    # Fit only the terrain canvas to the physical scene, never independently scale assets.
    lo=V.min((0,1));hi=V.max((0,1));w=max(w,2*max(abs(lo[0]),abs(hi[0]))+2);d=max(d,2*max(abs(lo[1]),abs(hi[1]))+2)
    assert len(V)>200 and np.isfinite(V).all() and np.isfinite(UV).all()
    assert np.max(abs(np.linalg.norm(N,axis=1)-1))<1e-5
    assert np.min(np.linalg.norm(np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]),axis=1))>1e-8
    assert min(M)>=0 and max(M)<12+len(EXTRA) and abs(lo[2])<.001,(kind,lv,lo.tolist(),int(min(M)),int(max(M)))
    assert lights and features
    if kind=='gate_pass':
        # No solid triangles inside lower central opening; roof above is allowed.
        assert not np.any((np.abs(V[:,:,0]).max(1)<3.35)&(V[:,:,2].max(1)<3.7))
    footprint=poly(-w/2+1,-d/2+1,w/2-1,d/2-1)
    plan={'id':lv,'resource_kind':kind,'asset_id':asset_id(kind,lv),'width':float(w),'height':float(d),'core':[],'fields':fields,'courts':courts,'roads':roads,'placements':[{'footprint':footprint}], 'buildings':buildings,'features':sorted(set(features)),'camera':[60,10,0],'ground_mix':[.5,.5],'layout_version':'resource-v1','triangles':len(V),'bounds':[lo.tolist(),hi.tolist()]}
    return plan,(V,UV,N,M),lights

def prepare(inputs,out,kind,level):
    assert not out.exists()
    work=inputs/'inputs/work';ns=load_library(ROOT/'build_models_v3.py',work)
    plan,(V,UV,N,M),lights=build(kind,level,ns)
    (out/'inputs/compact').mkdir(parents=True);(out/'mesh').mkdir();(out/'audit').mkdir()
    (out/'inputs/work').symlink_to(work.resolve(),target_is_directory=True)
    make_palette(inputs,out)
    grass=np.asarray(Image.open(next(work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'))
    warm=np.asarray(Image.open(ROOT/'warm_terrain.webp').convert('RGB'))
    g,_,pivot=ground(plan,grass,warm,8)
    # Cycles uses the same camera target, source 8 px/world unit and export 2 px/world unit.
    plan.update(canvas=list(g.size),pivot=pivot.tolist(),extra_materials={k:{'base':v[0],'roughness':v[2]} for k,v in EXTRA.items()})
    g.save(out/'inputs/compact/ground.png')
    np.savez_compressed(out/'mesh/scene_mesh.npz',triangles=V,uv=UV,normals=N,material=M)
    (out/'inputs/compact/render_manifest.json').write_text(json.dumps(plan,indent=2))
    (out/'audit/daynight_manifest.json').write_text(json.dumps({'lights':lights},indent=2))
    print('HAN_RESOURCE_MESH_PASS',plan['asset_id'],len(V),g.size,plan['features'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path);p.add_argument('--kind',choices=CHAINS+FIXED);p.add_argument('--validate-all',action='store_true');p.add_argument('--level',type=int,default=0);a=p.parse_args()
    if a.validate_all:
        ns=load_library(ROOT/'build_models_v3.py',a.inputs.resolve()/'inputs/work')
        for k,i in SLOTS:
            pl,arrays,lights=build(k,i,ns);print('HAN_RESOURCE_PREFLIGHT_PASS',pl['asset_id'],pl['triangles'],flush=True)
    else:
        assert a.out and a.kind
        prepare(a.inputs.resolve(),a.out.resolve(),a.kind,a.level)
