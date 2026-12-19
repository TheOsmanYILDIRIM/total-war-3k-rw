"""Verify Cycles intermediates, then export only runtime RGBA sprites and pivot metadata."""
import argparse, hashlib, json
from pathlib import Path
from PIL import Image
PHASES=('morning','noon','evening','night')

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def pack_phase(root,out,percent=25,separate=False):
    if percent not in (25,50):raise ValueError('Export percent must be 25 or 50')
    m=json.loads((root/'manifest.json').read_text());p=m['phase'];assert p in PHASES and m['engine']=='CYCLES'
    assert m['resolution_percent']>=percent
    canvas=tuple(m['canvas']); required={'architecture.png','ground.png','ground_lit.png','shadow.png','ground_lighting_delta.png','decal.png','detail.jpg','game_scale.jpg'}
    if p=='night':required|={'architecture_unlit.png','emission_delta.png'}
    assert required<=m['outputs'].keys()
    for n,h in m['outputs'].items():
        f=root/n;assert sha(f)==h,(p,n)
        with Image.open(f) as im:
            assert n.endswith('.jpg') or (im.size==canvas and im.mode=='RGBA'),(p,n)
            im.verify()
    assert m['lantern_count']>0 if p=='night' else m['lantern_count']==0
    if p=='night':assert m['outputs']['architecture.png']!=m['outputs']['architecture_unlit.png']
    out.mkdir(parents=True,exist_ok=False)
    size=tuple(max(1,round(x*percent/100)) for x in canvas)
    def load(name):
        with Image.open(root/name) as im:return im.convert('RGBA')
    def save(im,name):
        im.resize(size,Image.Resampling.LANCZOS).save(out/name,optimize=True)
    if separate:
        save(Image.alpha_composite(load('ground_lit.png'),load('architecture.png')),p+'.png')
        save(load('shadow.png'),p+'_shadow.png')
    else:save(load('decal.png'),p+'.png')
    files={f.name:sha(f) for f in sorted(out.glob('*.png'))}
    m.update(export_canvas=list(size),export_pivot=[m['pivot'][i]*size[i]/canvas[i] for i in range(2)],export_percent=percent,separate_shadows=separate,export_outputs=files)
    (out/'phase.json').write_text(json.dumps(m,indent=2))

def assemble(root,out):
    rows=[json.loads((root/p/'phase.json').read_text()) for p in PHASES]
    assert [m['phase'] for m in rows]==list(PHASES) and all(m['engine']=='CYCLES' for m in rows)
    for k in ('mesh_sha256','camera','canvas','pivot','samples','resolution_percent','source_commit','triangles','materials','tier_id','resource_kind','asset_id','lighting_profile','view_transform','look','export_canvas','export_pivot','export_percent','separate_shadows'):
        assert all(m.get(k)==rows[0].get(k) for m in rows),k
    assert len({tuple(m['plan_light']) for m in rows})==4
    assert len({m['outputs']['shadow.png'] for m in rows})==4
    assert rows[-1]['lantern_count']>0 and all(m['lantern_count']==0 for m in rows[:-1])
    assert rows[-1]['outputs']['architecture.png']!=rows[-1]['outputs']['architecture_unlit.png']
    out.mkdir(parents=True,exist_ok=False);files={}
    for p,m in zip(PHASES,rows):
        names={p+'.png'}|({p+'_shadow.png'} if m['separate_shadows'] else set());assert set(m['export_outputs'])==names
        for n,h in m['export_outputs'].items():
            f=root/p/n;assert sha(f)==h
            with Image.open(f) as im:
                assert im.size==tuple(m['export_canvas']) and im.mode=='RGBA';im.verify()
            (out/n).write_bytes(f.read_bytes());files[n]=h
    m=rows[0]; result={k:m[k] for k in ('tier_id','source_commit','mesh_sha256','camera','triangles','samples','resolution_percent','export_percent','separate_shadows')}
    result.update(resource_kind=m.get('resource_kind'),asset_id=m.get('asset_id'),lighting_profile=m.get('lighting_profile','legacy'),terrain_gain_by_phase={r['phase']:r['terrain_gain'] for r in rows},canvas=m['export_canvas'],pivot=m['export_pivot'],source_canvas=m['canvas'],source_pivot=m['pivot'],pixels_per_world_unit=[8*m['export_canvas'][i]/m['canvas'][i] for i in range(2)],phases=list(PHASES),draw_order=['shadow','city'] if m['separate_shadows'] else ['city_with_shadow'],outputs=files,validated=True)
    (out/'manifest.json').write_text(json.dumps(result,indent=2));print(f'Validated compact export: {len(files)} PNG, {result["canvas"]}, tier {result["tier_id"]}',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True);a=s.add_parser('phase');a.add_argument('root',type=Path);a.add_argument('out',type=Path);a.add_argument('--percent',type=int,default=25);a.add_argument('--separate-shadows',action='store_true');b=s.add_parser('assemble');b.add_argument('root',type=Path);b.add_argument('out',type=Path);v=p.parse_args()
    if v.cmd=='phase':pack_phase(v.root,v.out,v.percent,v.separate_shadows)
    else:assemble(v.root,v.out)
