"""Check native faction identity definitions and build two eight-team map fixtures.
These are identity/slot tests, not a playable scenario or historical ownership.
"""
import json, re, sys
from pathlib import Path
import xml.etree.ElementTree as ET

out=Path(sys.argv[1])
roster=json.loads(Path('research/faction_roster_v1.json').read_text())
factions=roster['factions']
cities=json.loads(Path('research/settlement_types_v47.json').read_text())['settlements']
assert roster['status']=='candidate_identity_roster_not_approved_scenario'
assert len(factions)==8
for key in ('id','unit','identity_tag','source_faction_key','source_startpos_id','proposed_capital','default_test_slot'):
    assert len({f[key] for f in factions})==8,key
assert {f['default_test_slot'] for f in factions}==set(range(8))
base=Path('Campaign/faction.ini').read_text()
assert '[action_endTurn]' in base and '[hiddenAction_ack]' in base
for f in factions:
    assert cities[f['proposed_capital']]['kind']=='city'
    text=Path('Campaign',f"faction_{f['id']}.ini").read_text()
    assert text.split('[core]')[1].split('[decal_factionBanner]')[0].strip().splitlines()==[
        'copyFrom: faction_presentation.template','name: '+f['unit'],'displayText: '+f['display_name'],
        'displayDescription: Campaign faction - '+f['proposed_region'],
        'tags: tw3k_faction,'+f['identity_tag']]
# Validate asset dimensions, all frames and immutable content hashes.
import hashlib
from PIL import Image
manifest=json.loads(Path('research/atlas09_manifest.json').read_text())
assert [r['id'] for r in manifest['records']]==[f['id'] for f in factions]
for name,info in manifest['sheets'].items():
    p=Path('Campaign')/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==info['sha256']
    im=Image.open(p);assert im.mode=='RGBA' and im.size==tuple(info['size'])
    assert all((a!=0 or (r,g,b)==(0,0,0)) for r,g,b,a in im.getdata())
    fw=im.width//8
    frames=[im.crop((i*fw,0,(i+1)*fw,im.height)) for i in range(8)]
    assert len({f.tobytes() for f in frames})==8
    assert all(f.getbbox() and f.getchannel('A').getextrema()==(0,255) for f in frames)
# Independently resolve the shared presentation plus the three frame overrides.
import configparser
shared=Path('Campaign/faction_presentation.template').read_text()
def resolved_art(f):
    base=configparser.ConfigParser(interpolation=None,strict=True);base.optionxform=str
    base.read_string(shared)
    own=configparser.ConfigParser(interpolation=None,strict=True);own.optionxform=str
    own.read_string(Path('Campaign',f"faction_{f['id']}.ini").read_text())
    assert own['core']['copyFrom']=='faction_presentation.template'
    assert base['core']['copyFrom']=='faction.ini'
    assert set(own.sections())=={'core','decal_factionBanner','decal_factionEmblem','decal_factionPortrait'}
    for name in own.sections():
        if name!='core':
            assert set(own[name])=={'frame'}
            base[name].update(own[name])
    return '\n'.join('['+n+']\n'+'\n'.join(k+': '+v for k,v in base[n].items())+'\n' for n in base.sections())
for i,f in enumerate(factions):
    s=resolved_art(f)
    assert f['art']['atlas_frame']==i
    for key in ('Banner','Emblem'):
        section=s.split('[decal_faction'+key+']')[1].split('[decal_')[0]
        assert f'frame: {i}\n' in section and 'teamColors: false' in section
    assert 'teamColors: true' in s.split('[decal_factionTeamBadge]')[1]
print('ATLAS09_ASSET_PASS',16)
m10=json.loads(Path('research/atlas10_manifest.json').read_text())
assert [rec['id'] for rec in m10['records']]==[f['id'] for f in factions]
name=m10['runtime_sheet']; p=Path('Campaign')/name
assert hashlib.sha256(p.read_bytes()).hexdigest()==m10['sheets'][name]['sha256']
im=Image.open(p); assert im.mode=='RGBA' and im.size==(384,48)
assert im.getchannel('A').getextrema()==(255,255)
assert len({im.crop((i*48,0,(i+1)*48,48)).tobytes() for i in range(8)})==8
for i,f in enumerate(factions):
    assert f['art']['portrait']==name and f['art']['portrait_frame']==i
    s=resolved_art(f).split('[decal_factionPortrait]')[1].split('[decal_')[0]
    for expected in (f'frame: {i}',f'image: {name}','onlyTeam: own','onlyWhenSelectedByOwnPlayer: true','teamColors: false','frame_width: 48','frame_height: 48'):
        assert expected in s.splitlines(),(f['id'],expected)
print('ATLAS10_ASSET_PASS 8 approved portraits')

for variant in (0,1):
    root=ET.parse(out/'han_terrain.tmx').getroot()
    assert not root.findall("./objectgroup[@name='UnitObjects']")
    group=ET.SubElement(root,'objectgroup',name='UnitObjects')
    expected=[]
    for i,f in enumerate(factions):
        slot=f['default_test_slot'] if variant==0 else 7-f['default_test_slot']
        x,y=80+80*(i%4),80+100*(i//4)
        obj=ET.SubElement(group,'object',id=str(i+1),name=f['id'],type='unit',x=str(x-10),y=str(y-10),width='20',height='20')
        props=ET.SubElement(obj,'properties')
        ET.SubElement(props,'property',name='customUnit',value=f['unit'])
        ET.SubElement(props,'property',name='team',value=str(slot))
        expected.append(f"{f['unit']}\t{f['identity_tag']}\t{slot}\t{x}\t{y}\n")
    ET.ElementTree(root).write(out/f'faction_identity_{variant}.tmx',encoding='utf-8',xml_declaration=True)
    (out/f'faction_identity_{variant}.tsv').write_text(''.join(expected))
print('FACTION_ROSTER_CATALOG_PASS',len(factions),'8 unique source lineages and candidate capitals; 2 slot permutations')
