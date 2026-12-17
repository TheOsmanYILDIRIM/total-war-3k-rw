"""Validate the real packaged action/asset mapping, not a mock renderer."""
import hashlib,json,re,struct,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'research/atlas12_manifest.json').read_text())
start=json.loads(Path(sys.argv[2]).read_text())['settlements']
def sections(text):
    return {m.group(1):m.group(0) for m in re.finditer(r'(?ms)^\[([^\]\n]+)\].*?(?=^\[|\Z)',text)}
def fields(section):
    return dict(re.findall(r'(?m)^([A-Za-z][A-Za-z0-9_]*): (.*)$',section))
def blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\x00'+data).hexdigest()
assets={(a['kind'],a['tier']):a for a in manifest['assets']}
kinds=('inn','farm','workshop','support','admin')
assert set(assets)=={(k,t) for k in kinds for t in range(1,6)}
with zipfile.ZipFile(sys.argv[1]) as z:
    assert z.testzip() is None
    for a in assets.values():
        data=z.read(a['path'])
        assert data==(ROOT/a['path']).read_bytes()
        assert blob(data)==a['git_blob_sha']
        assert data[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',data[16:24])==(128,128)
        assert data[25]==6, (a['path'],'expected RGBA')
    cities=0
    for rid,site in start.items():
        action=sections(z.read('Campaign/'+rid+'.ini').decode())
        district={k:v for k,v in action.items() if k.startswith('action_district_')}
        if site['kind']!='city':
            assert not district,rid
            continue
        cities+=1
        assert len(district)==30,(rid,len(district))
        for k in kinds:
            for t in range(1,6):
                name='action_district_'+k+('' if t==1 else '_'+str(t))
                f=fields(district[name])
                expected='memory.district_'+k+' == '+str(t-1)
                assert f['isVisible']=='if '+expected
                assert f['requireConditional'].endswith(' and '+expected)
                assert f['isActive']==f['requireConditional']
                assert f['iconImage']==Path(assets[k,t]['path']).name
                assert f['addResourcesWithLogic'].startswith('tw3k_treasury=-(')
                assert 'pending=1' in f['setUnitMemory']
            f=fields(district['action_district_'+k+'_max'])
            assert f['iconImage']==Path(assets[k,5]['path']).name
            assert f['isVisible']=='if memory.district_'+k+' == 5'
            assert f['requireConditional']==f['isActive']=='false'
            assert f['displayType']=='infoOnly'
            assert not ({'addResources','addResourcesWithLogic','setUnitMemory'} & f.keys())
    assert cities==73,cities
print('ATLAS12_PACKAGE_ACTION_PASS 25 exact RGBA assets, 73 cities, 2190 tier/max actions')
