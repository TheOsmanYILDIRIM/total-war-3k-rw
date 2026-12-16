"""S02 native map assembly. No economy simulation or edits to shared templates.
Default is explicitly a two-player technical fixture, NOT historical ownership.
For a real start, supply an explicit complete commandery owner mapping via --owners.
"""
import argparse,base64,collections,gzip,hashlib,json,re,struct,zlib,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from s02_placement import solve as solve_placement

ROOT=Path(__file__).resolve().parents[1]
MAP=ROOT/'maps/Three_Kingdoms_V65_Full.tmx'
def require(ok,message):
    if not ok: raise ValueError(message)
def digest(data): return hashlib.sha256(data).hexdigest()
def decode(layer):
    d=layer.find('data')
    require(d.get('encoding')=='base64' and d.get('compression') in ('gzip','zlib'),'unexpected V65 encoding')
    raw=(gzip.decompress if d.get('compression')=='gzip' else zlib.decompress)(base64.b64decode(d.text))
    return struct.unpack('<'+'I'*(len(raw)//4),raw)
def prop(parent,name,value):
    ET.SubElement(parent,'property',name=name,value=str(value))
def add_unit(group,record,oid):
    # RW native MapObject takes the rectangle centre, not its upper left.
    ob=ET.SubElement(group,'object',id=str(oid),name=record['id'],type='unit',
        x=str(record['x']-10),y=str(record['y']-10),width='20',height='20',rotation='0')
    ps=ET.SubElement(ob,'properties')
    prop(ps,'customUnit',record['unit']);prop(ps,'team',record['team'])
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--owners',type=Path,help='JSON mapping every city/commandery id to consecutive RW team slots (2–8 teams)')
    args=ap.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
    catalog=json.loads((ROOT/'research/settlement_types_v47.json').read_text())['settlements']
    rows=json.loads((ROOT/'research/settlements_v47.json').read_text())
    coords={r['region_id']:r for r in rows}
    require(len(rows)==len(coords)==len(catalog)==201 and coords.keys()==catalog.keys(),'catalog/coordinate mismatch')
    require(len({(r['world_x'],r['world_y']) for r in rows})==201,'duplicate coordinates')
    caps=sorted(k for k,v in catalog.items() if v['kind']=='city')
    gates=sorted(k for k,v in catalog.items() if v['kind']=='gate_pass')
    named=sorted(set(catalog)-set(gates))
    require((len(caps),len(named),len(gates))==(73,192,9),'unexpected inventory')
    root=ET.parse(MAP).getroot()
    W,H=int(root.get('width')),int(root.get('height'))
    require((W,H,root.get('tilewidth'),root.get('tileheight'))==(892,702,'20','20'),'unexpected V65 geometry')
    layers=root.findall('layer')
    units=next(l for l in layers if l.get('name').lower()=='units')
    require(not any(decode(units)),'source map already contains units; refusing duplicate spawn')
    ground=decode(next(l for l in layers if l.get('name').lower()=='ground'))
    require(len(ground)==W*H and all(ground),'invalid ground')
    for k,r in coords.items():
        x,y=r['world_x'],r['world_y']
        require(x==r['cell_x']*20+10 and y==r['cell_y']*20+10 and 0<=x<W*20 and 0<=y<H*20,'invalid anchor '+k)
        # JSON exports integral world coordinates as floats; normalize only after exact validation.
        require(x==int(x) and y==int(y),'nonintegral native anchor '+k)
        r['world_x'],r['world_y']=int(x),int(y)
    if args.owners:
        owners=json.loads(args.owners.read_text())
        require(set(owners)==set(caps),'owner input must cover every commandery exactly')
        require(all(type(v) is int and 0<=v<8 for v in owners.values()),'invalid team slot')
        policy='explicit_user_supplied'
    else:
        # Stable balanced test partition by capital X. No historical claims.
        ordered=sorted(caps,key=lambda k:(coords[k]['world_x'],k))
        owners={k:int(i>=len(ordered)//2) for i,k in enumerate(ordered)}
        policy='technical_fixture_not_historical'
    teams=sorted(set(owners.values()))
    require(2<=len(teams)<=8 and teams==list(range(len(teams))),'teams must be contiguous slots 0..N-1')
    sources={p.name:p.read_bytes() for p in sorted((ROOT/'Campaign').iterdir()) if p.is_file() and p.suffix in ('.ini','.template','.png')}
    records=[]
    for k in named:
        v,r=catalog[k],coords[k];parent=v['commandery']
        require(parent in owners,'invalid commandery '+k)
        require(v['kind']!='city' or parent==k,'capital not self-parent '+k)
        file=k+'.ini';s=sources[file].decode()
        require('name: tw3k_campaign_'+k+'\n' in s and 'copyFrom: capital.template' in s,'native unit mismatch '+k)
        tag='tw3k_commandery_'+parent
        s,n=re.subn(r'^tags: ([^\n]+)$',lambda m:m[0]+','+tag,s,count=1,flags=re.M)
        require(n==1,'missing tags '+k);sources[file]=s.encode()
        records.append(dict(id=k,unit='tw3k_campaign_'+k,kind=v['kind'],commandery=parent,tag=tag,team=owners[parent],x=r['world_x'],y=r['world_y'],initial_development=0))
    require(len({r['unit'] for r in records})==len(records),'duplicate unit identity')
    wet,blocked,roads,reserved=solve_placement(root,decode,records,sources,out)
    # Dedicated scenario controller and selectable faction control; do not change shared economy.
    controller=sources['controller.ini'].decode().replace('name: tw3k_campaign_controller\n','name: tw3k_s02_controller\n').replace('expectedFactions=2, expectedCities=3',f'expectedFactions={len(teams)}, expectedCities={len(named)}')
    require('expectedCities=192' in controller,'controller contract changed')
    sources['s02_controller.ini']=controller.encode()
    faction=sources['faction.ini'].decode().replace('name: tw3k_campaign_faction\n','name: tw3k_s02_faction\n').replace('image: SHARED:blank.png','image: capital_badge.png')
    sources['s02_faction.ini']=faction.encode()
    occupied={(r['x'],r['y']) for r in records}|{(coords[k]['world_x'],coords[k]['world_y']) for k in gates}
    def nearby(k):
        x,y=coords[k]['world_x'],coords[k]['world_y']
        for d in (120,140,160,180,200,220,240,260,280):
            for dx,dy in ((d,0),(-d,0),(0,d),(0,-d)):
                p=x+dx,y+dy
                if p not in occupied and 20<p[0]<W*20-20 and 20<p[1]<H*20-20 and not (wet|blocked|roads|reserved)[p[1]//20,p[0]//20]:
                    occupied.add(p);return p
        raise ValueError('no free control anchor '+k)
    for t in teams:
        # Place the visible control next to a real capital of that team.
        k=min((k for k in caps if owners[k]==t),key=lambda k:((coords[k]['world_x']-W*10)**2+(coords[k]['world_y']-H*10)**2,k))
        x,y=nearby(k);records.append(dict(id='faction_'+str(t),unit='tw3k_s02_faction',kind='faction',team=t,x=x,y=y))
    x,y=nearby(caps[0]);records.append(dict(id='controller',unit='tw3k_s02_controller',kind='controller',team=0,x=x,y=y))
    group=ET.SubElement(root,'objectgroup',name='UnitObjects')
    for i,r in enumerate(records,2):add_unit(group,r,i)
    # Embed original PNG bytes so the standalone TMX resolves in a mod and a direct stream.
    tiles=[]
    for ts in root.findall('tileset'):
        im=ts.find('image');path=MAP.parent/im.get('source')
        data=path.read_bytes()
        ps=ts.find('properties')
        if ps is None:
            ps=ET.Element('properties');ts.insert(0,ps)
        require(not any(p.get('name')=='embedded_png' for p in ps),'unexpected pre-embedded atlas')
        prop(ps,'embedded_png',base64.b64encode(data).decode())
        tiles.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(data)))
    map_path=out/'Three_Kingdoms_S02.tmx'
    ET.ElementTree(root).write(map_path,encoding='utf-8',xml_declaration=True)
    # Round-trip checks: all original layer values and source tile properties remain intact.
    check=ET.parse(map_path).getroot()
    require([(l.get('name'),l.find('data').text) for l in check.findall('layer')]==[(l.get('name'),l.find('data').text) for l in layers],'terrain layer changed')
    require(len(check.find("objectgroup[@name='UnitObjects']"))==len(records),'spawn count mismatch')
    metadata=dict(schema=1,ownership_policy=policy,source_map_sha256=digest(MAP.read_bytes()),
      map_sha256=digest(map_path.read_bytes()),tilesets=tiles,teams=teams,settlements=192,capital_count=73,
      gates=[dict(id=k,name=catalog[k]['name'],x=coords[k]['world_x'],y=coords[k]['world_y'],status='deferred_gate_mechanics') for k in gates],
      records=records,initial_development_policy='existing native default zero; technical test, not historical tier',
      commandery_owners=owners)
    (out/'s02_manifest.json').write_text(json.dumps(metadata,indent=2,sort_keys=True))
    (out/'s02_spawn.tsv').write_text(''.join(f"{r['id']}\t{r['unit']}\t{r['team']}\t{r['x']}\t{r['y']}\t{r.get('tag','-')}\n" for r in records))
    mod=out/'Three_Kingdoms_S02.rwmod'
    with zipfile.ZipFile(mod,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('mod-info.txt','[mod]\ntitle: 3K S02 Technical Scenario\nminVersion: 1.15\n')
        for name,data in sources.items():z.writestr('Campaign/'+name,data)
        z.write(map_path,'maps/'+map_path.name)
    with zipfile.ZipFile(mod) as z:require(z.testzip() is None,'package CRC error')
    print('S02_MAP_PACK_PASS',len(records),len(named),len(gates),collections.Counter(r['team'] for r in records if r['kind'] not in ('faction','controller')),policy)
if __name__=='__main__':main()
