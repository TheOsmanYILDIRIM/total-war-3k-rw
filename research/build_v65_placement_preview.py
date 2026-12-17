"""Generate a neutral technical placement preview from the approved V65 map.

Never interpret neutral preview markers as campaign ownership. The canonical terrain
map, source catalog, settlement development and turn mechanics are not modified.
The preview embeds the existing tilesets for native Rusted Warfare map portability.
"""
import argparse, base64, gzip, hashlib, json, re, struct
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'maps/Three_Kingdoms_V65_Full.tmx'
def build(out):
    out.mkdir(parents=True,exist_ok=True)
    original=BASE.read_bytes()
    root=ET.fromstring(original)
    assert (root.get('width'),root.get('height'),root.get('tilewidth'),root.get('tileheight'))==('892','702','20','20')
    assert root.get('orientation')=='orthogonal'
    coords=json.loads((ROOT/'research/settlements_v47.json').read_text())
    meta=json.loads((ROOT/'research/settlement_types_v47.json').read_text())['settlements']
    assert len(coords)==len(meta)==201 and {c['region_id'] for c in coords}==set(meta)
    assert len({c['region_id'] for c in coords})==201
    assert len({(c['world_x'],c['world_y']) for c in coords})==201
    units=root.find("./layer[@name='Units']/data")
    assert units.get('compression')=='gzip'
    assert not any(gzip.decompress(base64.b64decode(units.text)))
    assert not root.findall("./objectgroup[@name='UnitObjects']")
    layer_before=[ET.tostring(x) for x in root.findall('layer')]
    # Native engine resolves embedded_png directly, retaining exact GIDs and tile properties.
    for ts in root.findall('tileset'):
        im=ts.find('image')
        src=BASE.parent/im.get('source')
        assert src.is_file()
        prop=ts.find('properties')
        if prop is None:
            prop=ET.Element('properties')
            ts.insert(0,prop)
        assert prop.find("./property[@name='embedded_png']") is None
        ET.SubElement(prop,'property',name='embedded_png',value=base64.b64encode(src.read_bytes()).decode())
    group=ET.SubElement(root,'objectgroup',name='UnitObjects')
    manifest=[]
    for oid,c in enumerate(sorted(coords,key=lambda a:a['region_id']),2):
        rid=c['region_id'];v=meta[rid];x,y=c['world_x'],c['world_y']
        assert re.fullmatch(r'3k_[a-z0-9_]+',rid)
        assert x==20*c['cell_x']+10 and y==20*c['cell_y']+10
        assert x==int(x) and y==int(y)
        x,y=int(x),int(y)
        assert 0<x<892*20 and 0<y<702*20
        unit='tw3k_campaign_'+rid
        ini=(ROOT/'Campaign'/f'{rid}.ini').read_text()
        assert re.search(r'^name:\s*'+re.escape(unit)+r'\s*$',ini,re.M)
        assert 'tw3k_kind_'+v['kind'] in ini
        assert ('copyFrom: gate_pass.template' if v['kind']=='gate_pass' else 'copyFrom: capital.template') in ini
        # RW map objects spawn at rectangle center. Use native 20px tile rectangle.
        ob=ET.SubElement(group,'object',id=str(oid),name=rid,type='unit',x=str(x-10),y=str(y-10),width='20',height='20',rotation='0')
        ps=ET.SubElement(ob,'properties')
        ET.SubElement(ps,'property',name='customUnit',value=unit)
        ET.SubElement(ps,'property',name='team',value='none')
        manifest.append(dict(region=rid,unit=unit,kind=v['kind'],x=x,y=y,owner=None))
    counts=Counter(a['kind'] for a in manifest)
    assert counts['city']==73 and counts['gate_pass']==9 and sum(counts.values())==201
    assert [ET.tostring(x) for x in root.findall('layer')]==layer_before
    assert BASE.read_bytes()==original
    outmap=out/'Three_Kingdoms_V65_Placement_Preview.tmx'
    ET.ElementTree(root).write(outmap,encoding='utf-8',xml_declaration=True)
    parsed=ET.parse(outmap).getroot()
    objects=parsed.findall("./objectgroup[@name='UnitObjects']/object")
    assert len(objects)==201
    for ob,a in zip(objects,manifest):
        assert ob.get('name')==a['region']
        assert int(ob.get('x'))+10==a['x'] and int(ob.get('y'))+10==a['y']
        assert ob.find("./properties/property[@name='customUnit']").get('value')==a['unit']
        assert ob.find("./properties/property[@name='team']").get('value')=='none'
    (out/'placement_expected.tsv').write_text(''.join(f"{a['unit']}\t{a['x']}\t{a['y']}\n" for a in manifest))
    (out/'placement_manifest.json').write_text(json.dumps({'mode':'technical_neutral_preview_not_playable_scenario','base_sha256':hashlib.sha256(original).hexdigest(),'counts':dict(sorted(counts.items())),'records':manifest},indent=2)+'\n')
    print('V65_PLACEMENT_CATALOG_PASS',len(manifest),dict(counts))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);build(p.parse_args().output)
