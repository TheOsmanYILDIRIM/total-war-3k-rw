"""Build the proposed eight-faction V65 ownership fixture from the approved neutral map.
No historical 200 startpos claim; no production terrain, S02 or S03 mutation.
"""
import argparse, base64, gzip, json, math, hashlib
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw
from build_v65_placement_preview import ROOT, BASE, build as build_neutral

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    r=ROOT/'research'
    sc=json.loads((r/'scenario_v65_sandbox8.json').read_text())
    meta=json.loads((r/'settlement_types_v47.json').read_text())['settlements']
    coords={c['region_id']:c for c in json.loads((r/'settlements_v47.json').read_text())}
    roster={f['id']:f for f in json.loads((r/'faction_roster_v1.json').read_text())['factions']}
    records={v['id']:v for v in sc['settlements']}
    assert len(sc['settlements'])==len(records)==len(meta)==201 and set(records)==set(meta)==set(coords)
    assert set(sc['commandery_owners'])=={k for k,v in meta.items() if v['kind']=='city'}
    fids={f['id'] for f in sc['factions']}
    teams={f['id']:f['team'] for f in sc['factions']}
    assert len(fids)==8 and set(teams.values())==set(range(8)) and fids==set(roster)
    assert set(sc['commandery_owners'].values())==fids
    assert sum(x['source_2019'] is None for x in records.values())==24
    for f in sc['factions']:
        assert f['capital']==roster[f['id']]['proposed_capital']
        assert f['unit']==roster[f['id']]['unit']
        assert sc['commandery_owners'][f['capital']]==f['id']
    for k,v in records.items():
        assert v['kind']==meta[k]['kind'] and v['commandery']==meta[k]['commandery']
        assert v['owner']==(None if v['kind']=='gate_pass' else sc['commandery_owners'][v['commandery']])
    counts=Counter(v['owner'] for v in records.values())
    assert counts[None]==9 and sum(counts[f] for f in fids)==192
    assert all(counts[f]>0 for f in fids)
    ctrl=(ROOT/'Campaign/controller_sandbox8.ini').read_text()
    assert 'copyFrom: controller.ini' in ctrl and 'expectedFactions=8, expectedCities=192' in ctrl
    neutral=out/'Three_Kingdoms_V65_Placement_Preview.tmx'
    if not neutral.is_file():build_neutral(out)
    root=ET.parse(neutral).getroot()
    original=ET.parse(BASE).getroot()
    layers=[ET.tostring(x) for x in original.findall('layer')]
    assert [ET.tostring(x) for x in root.findall('layer')]==layers
    group=root.find("./objectgroup[@name='UnitObjects']")
    assert len(group)==201
    width,height=int(root.get('width')),int(root.get('height'))
    def arr(name):
        d=root.find(f"./layer[@name='{name}']/data")
        assert d.get('encoding')=='base64' and d.get('compression')=='gzip'
        return np.frombuffer(gzip.decompress(base64.b64decode(d.text)),dtype='<u4').reshape(height,width)&0x0fffffff
    forbidden=set()
    for ts in root.findall('tileset'):
        for t in ts.findall('tile'):
            if any(p.get('name') in {'water','block-land','cliff','lava','block-all'} and p.get('value','true')=='true' for p in t.findall('properties/property')):
                forbidden.add(int(ts.get('firstgid'))+int(t.get('id')))
    assert forbidden
    ground=arr('Ground')
    clear=(ground!=0)&~np.isin(ground,list(forbidden))
    for layer in root.findall('layer'):
        if layer.get('name') not in ('Ground','Units'):
            d=layer.find('data')
            if d is not None and d.get('encoding')=='base64' and d.get('compression')=='gzip':
                clear &= ~np.isin(arr(layer.get('name')),list(forbidden))
    pos=[(int(c['cell_x']),int(c['cell_y'])) for c in coords.values()]
    expected=[]
    for ob in group:
        rid=ob.get('name');v=records[rid]
        p=ob.find("./properties/property[@name='team']")
        assert p.get('value')=='none'
        slot=-1 if v['owner'] is None else teams[v['owner']]
        p.set('value','none' if slot==-1 else str(slot))
        unit=ob.find("./properties/property[@name='customUnit']").get('value')
        x,y=int(ob.get('x'))+10,int(ob.get('y'))+10
        assert (x,y)==(int(coords[rid]['world_x']),int(coords[rid]['world_y']))
        expected.append((unit,slot,x,y,'gate' if slot==-1 else 'settlement'))
    def place_near(capital):
        c=coords[capital];cx,cy=int(c['cell_x']),int(c['cell_y'])
        choices=[]
        for dy in range(-45,46):
            for dx in range(-45,46):
                dist=dx*dx+dy*dy
                if not 19*19<=dist<=45*45:continue
                x,y=cx+dx,cy+dy
                if not (2<=x<width-2 and 2<=y<height-2):continue
                if not clear[y-1:y+2,x-1:x+2].all():continue
                if min((x-px)**2+(y-py)**2 for px,py in pos)<19*19:continue
                choices.append((dist,abs(dy),dy,dx,x,y))
        assert choices,('no clear controller marker cell',capital)
        *_,x,y=min(choices);pos.append((x,y))
        return x*20+10,y*20+10
    def add(name,unit,slot,x,y,kind):
        ob=ET.SubElement(group,'object',id=str(len(group)+2),name=name,type='unit',x=str(x-10),y=str(y-10),width='20',height='20',rotation='0')
        ps=ET.SubElement(ob,'properties')
        ET.SubElement(ps,'property',name='customUnit',value=unit)
        ET.SubElement(ps,'property',name='team',value=str(slot))
        expected.append((unit,slot,x,y,kind))
    for f in sorted(sc['factions'],key=lambda f:f['team']):
        x,y=place_near(f['capital']);add('faction_'+f['id'],f['unit'],f['team'],x,y,'faction')
    x,y=place_near(sc['factions'][0]['capital'])
    add('campaign_controller','tw3k_campaign_controller_sandbox8',0,x,y,'controller')
    assert len(group)==210 and len({(x,y) for u,s,x,y,k in expected})==210
    assert [ET.tostring(x) for x in root.findall('layer')]==layers
    mapfile=out/'Three_Kingdoms_V65_Sandbox8_Candidate.tmx'
    ET.ElementTree(root).write(mapfile,encoding='utf-8',xml_declaration=True)
    parsed=ET.parse(mapfile).getroot()
    assert [ET.tostring(x) for x in parsed.findall('layer')]==layers
    readback=[]
    for ob in parsed.findall("./objectgroup[@name='UnitObjects']/object"):
        props={p.get('name'):p.get('value') for p in ob.findall('properties/property')}
        readback.append((props['customUnit'],-1 if props['team']=='none' else int(props['team']),int(ob.get('x'))+10,int(ob.get('y'))+10))
    assert readback==[t[:4] for t in expected]
    (out/'sandbox8_expected.tsv').write_text(''.join('\t'.join(map(str,t))+'\n' for t in expected))
    summary={}
    for f in sc['factions']:
        own=[v for v in records.values() if v['owner']==f['id']]
        summary[f['id']]={'team':f['team'],'capital':f['capital'],'cities':sum(v['kind']=='city' for v in own),'resources':sum(v['kind']!='city' for v in own),'food_sites':sum(v['kind'] in ('farms','livestock','fish') for v in own)}
    (out/'sandbox8_summary.json').write_text(json.dumps({'status':sc['status'],'base_sha256':hashlib.sha256(BASE.read_bytes()).hexdigest(),'factions':summary,'visual_neutral_gates':9},indent=2)+'\n')
    # Audit point distribution only, not claimed territorial boundary polygons.
    colors=['#263d64','#8b6245','#647b3f','#295c4b','#33878a','#a85c70','#c0783e','#698db1']
    im=Image.new('RGB',(width,height+65),'#eae1cf')
    d=ImageDraw.Draw(im)
    for k,c in coords.items():
        x,y=int(c['cell_x']),int(c['cell_y']);v=records[k]
        color='#898279' if v['owner'] is None else colors[teams[v['owner']]]
        rr=4 if v['kind']=='city' else 2
        d.ellipse((x-rr,y-rr,x+rr,y+rr),fill=color,outline='#332f2a' if rr==4 else None)
    for i,f in enumerate(sc['factions']):
        c=coords[f['capital']];x,y=int(c['cell_x']),int(c['cell_y'])
        d.rectangle((x-6,y-6,x+6,y+6),outline='#1e1a16',width=2)
        tx=15+(i%4)*220;ty=height+8+(i//4)*25
        d.rectangle((tx,ty,tx+12,ty+12),fill=colors[f['team']])
        d.text((tx+17,ty),f['id']+' '+str(summary[f['id']]['cities'])+'c/'+str(summary[f['id']]['resources'])+'r',fill='#221e19')
    im.save(out/'sandbox8_ownership_points.png')
    print('SANDBOX8_CATALOG_PASS',json.dumps(summary,sort_keys=True),'210 objects; 192 owned, 9 neutral gates, 8 factions, 1 controller')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);build(p.parse_args().output)
