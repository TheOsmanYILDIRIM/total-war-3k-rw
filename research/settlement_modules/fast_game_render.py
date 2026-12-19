"""Compact three-pass Cycles runtime export, content-addressed cache and comparison.
The reference compositor remains available; no approximation of lighting is introduced.
"""
import argparse, hashlib, json, os, shutil, time
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PHASES=('morning','noon','evening','night')
PROFILE='runtime-fast-v1'
SAMPLES=32
RESOLUTION=50
EXPORT=25
# All transitive procedural scene and texture dependencies, including archived inputs.
SOURCES=('han_cycles_render.py','fast_game_render.py','prepare_scene.py',
         'prepare_city_tier.py','han_city_tiers.py','build_models_v3.py','upgrade.py',
         'han_prepare_textures.py','han_prepare_normals.py','han_material_calibrate.py',
         'requirements-cycles.txt','warm_terrain.webp')

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def cache_key(tier):
    assert 0<=tier<=11
    paths=[ROOT/n for n in SOURCES]+sorted((ROOT/'han_inputs').glob('part-*.bin'))
    assert len(paths)==len(SOURCES)+7
    payload={'profile':PROFILE,'tier':tier,'samples':SAMPLES,'resolution':RESOLUTION,
             'export':EXPORT,'python':'3.11','runner':'ubuntu-24.04-x64',
             'files':{p.relative_to(ROOT).as_posix():sha(p) for p in paths}}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def validate_bundle(root,tier,commit=None):
    from PIL import Image
    root=Path(root);m=json.loads((root/'manifest.json').read_text())
    assert m['validated'] is True and m['render_profile']==PROFILE and m['tier_id']==tier
    assert m['lighting_profile']=='han-readable-v2' and m['cache_key']==cache_key(tier)
    assert m['samples']==SAMPLES and m['resolution_percent']==RESOLUTION and m['export_percent']==EXPORT
    assert not m['separate_shadows'] and m['camera']==[60,10,0]
    assert m['phases']==list(PHASES) and m['draw_order']==['city_with_shadow']
    assert m['triangles']>0 and len(m['mesh_sha256'])==64
    assert m['canvas']==[max(1,round(x*EXPORT/100)) for x in m['source_canvas']]
    assert all(abs(m['pivot'][i]-m['source_pivot'][i]*m['canvas'][i]/m['source_canvas'][i])<1e-8 for i in range(2))
    assert set(m['outputs'])=={p+'.png' for p in PHASES}
    assert {p.name for p in root.iterdir()}==set(m['outputs'])|{'manifest.json'}
    assert m['render_pass_count']==12 and len(set(m['shadow_hashes'].values()))==4
    assert set(m['shadow_hashes'])==set(PHASES)
    assert m['lantern_counts']['night']>0 and all(m['lantern_counts'][p]==0 for p in PHASES[:-1])
    assert len(set(m['outputs'].values()))==4
    for name,h in m['outputs'].items():
        f=root/name;assert sha(f)==h,f
        with Image.open(f) as im:
            assert im.mode=='RGBA' and list(im.size)==m['canvas'] and im.getbbox()
            assert im.getchannel('A').getextrema()==(0,255)
        with Image.open(f) as im:im.verify()
    assert isinstance(m['source_commit'],str) and m['source_commit']
    if commit is not None:assert m.get('build_commit')==commit
    return m

def pack(raw,inputs,out,tier):
    from PIL import Image
    t=time.perf_counter(); raw=Path(raw); inputs=Path(inputs);out=Path(out)
    rows=[json.loads((raw/p/'manifest.json').read_text()) for p in PHASES]
    a=rows[0];W,H=a['canvas'];size=[max(1,round(x*EXPORT/100)) for x in (W,H)]
    ground=Image.open(inputs/'inputs/compact/ground.png').convert('RGBA')
    assert ground.size==(W,H)
    mask=ground.getchannel('A')
    names={'architecture','ground_with_occlusion','shadow_catcher'}
    out.mkdir(parents=True,exist_ok=False)
    for p,m in zip(PHASES,rows):
        assert m['phase']==p and m['tier_id']==tier and m['engine']=='CYCLES'
        assert m['render_profile']==PROFILE and m['samples']==SAMPLES and m['resolution_percent']==RESOLUTION
        assert set(m['passes'])==names
        for k in ('mesh_sha256','camera','canvas','pivot','triangles','source_commit','materials','lighting_profile','view_transform','look','blender'):
            assert m[k]==a[k],k
        assert m['lantern_count']>0 if p=='night' else m['lantern_count']==0
        def load(name):
            f=raw/p/(name+'.png');assert sha(f)==m['passes'][name]['sha256']
            with Image.open(f) as im:
                assert im.size==(W*RESOLUTION//100,H*RESOLUTION//100) and im.mode=='RGBA',(name,im.size)
                return im.resize((W,H),Image.Resampling.LANCZOS)
        arch=load('architecture');lit=load('ground_with_occlusion');shadow=load('shadow_catcher')
        assert arch.getchannel('A').getextrema()==(0,255)
        assert lit.getchannel('A').getextrema()[0]>=250
        assert shadow.getchannel('A').getextrema()[0]==0 and shadow.getchannel('A').getextrema()[1]>0
        lit.putalpha(mask)
        # Exactly the original game-decal compositing and downsampling order.
        image=Image.alpha_composite(Image.alpha_composite(shadow,lit),arch)
        image.resize(tuple(size),Image.Resampling.LANCZOS).save(out/(p+'.png'),optimize=True)
    assert len({tuple(m['plan_light']) for m in rows})==4
    timing=json.loads((raw/'timing.json').read_text());assert timing['pass_count']==12
    result={k:a[k] for k in ('tier_id','source_commit','mesh_sha256','camera','triangles','samples','resolution_percent','lighting_profile','blender')}
    result.update(render_profile=PROFILE,cache_key=cache_key(tier),export_percent=EXPORT,separate_shadows=False,
                  canvas=size,pivot=[a['pivot'][i]*size[i]/a['canvas'][i] for i in range(2)],
                  source_canvas=a['canvas'],source_pivot=a['pivot'],
                  pixels_per_world_unit=[8*size[i]/a['canvas'][i] for i in range(2)],
                  phases=list(PHASES),draw_order=['city_with_shadow'],
                  terrain_gain_by_phase={m['phase']:m['terrain_gain'] for m in rows},
                  outputs={p+'.png':sha(out/(p+'.png')) for p in PHASES},
                  shadow_hashes={m['phase']:m['passes']['shadow_catcher']['sha256'] for m in rows},
                  lantern_counts={m['phase']:m['lantern_count'] for m in rows},
                  render_pass_count=12,timing={**timing,'pack_seconds':time.perf_counter()-t},validated=True)
    (out/'manifest.json').write_text(json.dumps(result,indent=2))
    validate_bundle(out,tier)

def stage(cache,out,tier,commit):
    m=validate_bundle(cache,tier)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for name in m['outputs']:shutil.copyfile(Path(cache)/name,out/name)
    # Cache provenance is immutable. A separate build_commit says who reused it.
    m['build_commit']=commit
    (out/'manifest.json').write_text(json.dumps(m,indent=2))
    validate_bundle(out,tier,commit)

def compare(reference,candidate,tier,out):
    import numpy as np
    from PIL import Image
    reference=Path(reference);candidate=Path(candidate)
    m=validate_bundle(candidate,tier)
    ref=json.loads((reference/'manifest.json').read_text())
    assert ref['validated'] and ref['samples']==64 and ref['tier_id']==tier
    for k in ('camera','canvas','pivot','source_canvas','source_pivot','triangles','lighting_profile','export_percent','resolution_percent'):
        assert m[k]==ref[k],k
    rows={}
    board=Image.new('RGB',(m['canvas'][0]*2,m['canvas'][1]*4),(93,106,77))
    for n,p in enumerate(PHASES):
        name=p+'.png';assert sha(reference/name)==ref['outputs'][name]
        old=Image.open(reference/name).convert('RGBA');new=Image.open(candidate/name).convert('RGBA')
        a=np.asarray(old,dtype=np.float32);b=np.asarray(new,dtype=np.float32)
        mask=np.maximum(a[:,:,3],b[:,:,3])>32;assert mask.any()
        # Compare alpha and visible premultiplied RGB over the same background.
        def premul(x):return x[:,:,:3]*x[:,:,3:4]/255
        err=np.abs(premul(a)-premul(b))[mask]
        rows[p]={'rgb_mae':float(err.mean()),'rgb_p95':float(np.percentile(err,95)),
                 'alpha_mae':float(np.abs(a[:,:,3]-b[:,:,3])[mask].mean())}
        for i,im in enumerate((old,new)):board.paste(im,(i*im.width,n*im.height),im)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    board.save(out/'comparison.jpg',quality=95)
    passed=all(v['rgb_mae']<=6 and v['rgb_p95']<=25 and v['alpha_mae']<=3 for v in rows.values())
    (out/'benchmark.json').write_text(json.dumps({'tier':tier,'reference_samples':64,'candidate_samples':32,'reference_passes':17,'candidate_passes':12,'phase_metrics':rows,'within_image_error_budget':passed,'timing':m['timing'],'note':'Image thresholds are a regression screen, not artistic approval.'},indent=2))
    assert passed,rows
    print('HAN_FAST_QUALITY_PASS',tier,rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('key','validate','pack','stage','compare'):
        q=s.add_parser(cmd);q.add_argument('--tier',type=int,required=True)
        if cmd in ('validate','stage'):q.add_argument('--cache',type=Path,required=True)
        if cmd=='pack':q.add_argument('--raw',type=Path,required=True);q.add_argument('--inputs',type=Path,required=True)
        if cmd in ('pack','stage','compare'):q.add_argument('--out',type=Path,required=True)
        if cmd=='stage':q.add_argument('--commit',required=True)
        if cmd=='compare':q.add_argument('--reference',type=Path,required=True);q.add_argument('--candidate',type=Path,required=True)
    a=p.parse_args()
    if a.cmd=='key':print(cache_key(a.tier))
    elif a.cmd=='validate':validate_bundle(a.cache,a.tier)
    elif a.cmd=='pack':pack(a.raw,a.inputs,a.out,a.tier)
    elif a.cmd=='stage':stage(a.cache,a.out,a.tier,a.commit)
    else:compare(a.reference,a.candidate,a.tier,a.out)
