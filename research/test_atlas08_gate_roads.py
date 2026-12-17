"""Verify local V65 road edits, original network seams, fixed-camera architecture and visible corridor.
This is a visual road-network test, not Rusted Warfare navigation/collision certification.
"""
from pathlib import Path
import base64,gzip,zlib,hashlib,json,math,struct
import numpy as np
from PIL import Image
from scipy.ndimage import label,distance_transform_edt

P=Path('Campaign');R=Path('research')
PORTS=dict(zip(range(10159,10189),['WE','NS','WE','WE','NS','NS','NE','NE','ES','ES','SW','SW','WN','WN','NE','ES','SW','WN','NEW','ESN','SWE','WNS','NEW','ESN','SWE','WNS','N','E','S','W']))
DIRS=[(1,0,'E','W'),(-1,0,'W','E'),(0,1,'S','N'),(0,-1,'N','S')]
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def arr_layer(root,name):
    d=root.find(f"./layer[@name='{name}']/data");assert d.get('compression')=='gzip' and d.get('encoding')=='base64'
    return gzip.decompress(base64.b64decode(d.text))
def crc(b):return f'{zlib.crc32(b)&0xffffffff:08x}'
def edge(a,d):
    return a[:,-1] if d=='E' else a[:,0] if d=='W' else a[-1,:] if d=='S' else a[0,:]

def verify_gate_roads(root,records,source):
    p=json.loads((R/'atlas08_gate_roads.json').read_text());recmap={r['id']:r for r in records};routes=p['routes'];assert len(routes)==8 and len({r['id'] for r in routes})==8
    w,h=int(root.get('width')),int(root.get('height'));assert (w,h)==(892,702)
    assert root.get('tilewidth')==root.get('tileheight')=='20'
    roads=np.frombuffer(arr_layer(root,'Items_roads'),dtype='<u4').reshape(h,w)
    ground=np.frombuffer(arr_layer(root,'Ground'),dtype='<u4').reshape(h,w);bridges=np.frombuffer(arr_layer(root,'Items_bridges'),dtype='<u4').reshape(h,w)
    assert set(p['baseline_layer_crc32'])=={l.get('name') for l in root.findall('layer')}
    for name,old in p['baseline_layer_crc32'].items():
        if name!='Items_roads':assert crc(arr_layer(root,name))==old,(name,'non-road layer changed')
    base=roads.copy();seen=set();first=p['firstgid'];count=p['tilecount'];cols=p['columns']
    ts=root.find(f"./tileset[@firstgid='{first}']");assert ts is not None and int(ts.get('tilecount'))==count and int(ts.get('columns'))==cols
    ap=Path(p['map']).parent/ts.find('image').get('source');assert hashfile(ap)==p['atlas_sha256']
    atlas=np.array(Image.open(ap).convert('RGBA'));assert atlas.shape==(p['height'],p['width'],4)
    used=set();expected_new=set();water=set();blocked=set();cliff=set();sets=[]
    for t in root.findall('tileset'):
        f=int(t.get('firstgid'));sets.append((f,t))
        for tile in t.findall('tile'):
            ps={a.get('name'):a.get('value') for a in tile.findall('properties/property')};gid=f+int(tile.get('id'))
            if ps.get('water')=='true':water.add(gid)
            if ps.get('block-land')=='true':blocked.add(gid)
            if ps.get('cliff')=='true':cliff.add(gid)
    for r in routes:
        tx,ty=r['tile'];assert r['tile']==recmap[r['id']]['tile']
        for x,y,old,new in r['cells']:
            assert (x,y) not in seen and abs(x-tx)<=8 and abs(y-ty)<=8;seen.add((x,y))
            assert roads[y,x]==new and old!=new and (old==0 or old in PORTS),(r['id'],x,y,old,new)
            base[y,x]=old
            if new:assert first<=new<first+count;used.add(new);expected_new.add((x,y))
    assert crc(base.astype('<u4').tobytes())==p['baseline_layer_crc32']['Items_roads'],'patch changes unrelated road cells'
    assert used==set(range(first,first+count))
    assert set(zip(*np.where(roads>=first)[::-1]))==expected_new
    archpath=R/'atlas08_gate_architecture.png';assert hashfile(archpath)==p['source_architecture_sha256'];arch=np.array(Image.open(archpath).convert('RGBA'))[60:180,40:200,3]
    original=np.asarray(source);assert original.shape==(120,160,4) and arch.shape==(120,160)
    # Read actual V65 source road tile edges, not just approximate mapping.
    native_cache={};img_cache={}
    def native(gid):
        if gid not in native_cache:
            f,t=max((q for q in sets if q[0]<=gid),key=lambda q:q[0]);im=t.find('image');path=Path(p['map']).parent/im.get('source')
            if path not in img_cache:img_cache[path]=np.array(Image.open(path).convert('RGBA'))
            idx=gid-f;c=int(t.get('columns'));native_cache[gid]=img_cache[path][idx//c*20:(idx//c+1)*20,idx%c*20:(idx%c+1)*20]
        return native_cache[gid]
    out={}
    for r in routes:
        rid=r['id'];rec=recmap[rid];tx,ty=r['tile'];dx,dy=r['dx'],r['dy'];assert rec['angle']==0 and (rec['dx'],rec['dy'])==(dx,dy)
        assert rec['asset']==r['asset'] and rec['sha256']==r['sha256'] and rec['size']==[160,120]
        deleted={(x,y) for x,y in r['deleted']};anchor={tuple(x) for x in r['anchors']};assert len(anchor)==2
        old_patch={(x-tx+8,y-ty+8):old for x,y,old,new in r['cells'] if old}
        assert set(old_patch)==deleted
        old_links=set();new_links=set();new_mask=np.zeros((340,340,4),np.uint8)
        # Removed terminal chains/segment may expose exactly two original network ports.
        for (x,y),gid in old_patch.items():
            for vx,vy,d,op in DIRS:
                q=(x+vx,y+vy)
                if q in deleted or not(0<=q[0]<17 and 0<=q[1]<17):continue
                other=int(base[ty+q[1]-8,tx+q[0]-8]);
                if d in PORTS[gid] and other in PORTS and op in PORTS[other]:old_links.add(q)
        assert old_links==anchor,(rid,'old network links',old_links,anchor)
        modified={(x-tx+8,y-ty+8):new for x,y,old,new in r['cells']}
        for (x,y),gid in modified.items():
            if not gid:continue
            k=gid-first;t=atlas[k//cols*20:(k//cols+1)*20,k%cols*20:(k%cols+1)*20];assert t[:,:,3].any()
            new_mask[y*20:(y+1)*20,x*20:(x+1)*20]=t
            g=int(ground[ty+y-8,tx+x-8])&0x0fffffff
            assert g not in water|blocked and bridges[ty+y-8,tx+x-8]==0,(rid,'road over water/block-land/bridge')
            for vx,vy,d,op in DIRS:
                q=(x+vx,y+vy)
                if q in modified or not(0<=q[0]<17 and 0<=q[1]<17):continue
                other=int(roads[ty+q[1]-8,tx+q[0]-8]);
                if other not in PORTS:continue
                oldedge=edge(native(other),op);newedge=edge(t,d)
                both=(oldedge[:,3]>=128)&(newedge[:,3]>=128)
                if both.any():
                    assert op in PORTS[other] and both.sum()==4,(rid,q,'seam width',both.sum())
                    assert np.array_equal(oldedge[both],newedge[both]),(rid,q,'seam material mismatch')
                    new_links.add(q)
        assert new_links==anchor,(rid,'new network links',new_links,anchor)
        a=new_mask[:,:,3];core=a>=128;assert label(core,structure=np.ones((3,3),int))[1]==1
        assert int(core.sum())==r['route_pixels']
        # Independently verify the actual central approach rather than tile-level coverage.
        dist=distance_transform_edt(~core);gx,gy=170+dx,170+dy
        for v in range(-18,19):
            qx=round(gx-.2*v);qy=gy+v;assert dist[qy,qx]<=2,(rid,'central corridor disconnected',v,dist[qy,qx])
        water_mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(rec['visual_water_mask_zlib_b64'])),dtype=np.uint8)).reshape(340,340).astype(bool)
        assert not np.any((a>0)&water_mask),(rid,'visual water crossed')
        crop=a[gy-60:gy+60,gx-80:gx+80];assert not np.any((crop>0)&(arch>0)),(rid,'road overlaps architecture')
        expected=original.copy();cut=(crop>0)&(arch==0);expected[cut]=0
        derived=np.array(Image.open(P/r['asset']).convert('RGBA'));assert hashfile(P/r['asset'])==r['sha256'] and np.array_equal(derived,expected)
        assert np.array_equal(derived[arch>0],original[arch>0]);assert int(np.any(derived!=original,axis=2).sum())==r['ground_pixels_changed']
        out[rid]={'mask':new_mask,'cut':cut,'core':crop>=128,'dx':dx,'dy':dy}
    print('ATLAS08_GATE_ROAD_NETWORK_PASS',len(out),len(seen),'changed cells; unchanged other layers; 2 exact native seams/site; zero architecture changes')
    return out

def verify_rendered_route(route,terrain,actual):
    mask=route['mask'];core=mask[:,:,3]==255;rgb=np.asarray(terrain)[140:480,180:520,:3]
    assert core.any();err=np.abs(rgb.astype(int)-mask[:,:,:3].astype(int))[core]
    assert float(err.mean())<3,('route not drawn on terrain',float(err.mean()))
    x,y=350+route['dx']-80,310+route['dy']-60
    a=np.asarray(actual)[y:y+120,x:x+160,:3];b=np.asarray(terrain)[y:y+120,x:x+160,:3]
    assert route['core'].any();assert np.array_equal(a[route['cut']],b[route['cut']]),'road is obscured by gate ground'
