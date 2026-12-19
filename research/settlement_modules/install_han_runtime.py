"""Install the approved Cycles runtime only after all 12 tier artifacts are verified.
The render pipeline remains source-only; output atlases are actual game assets.
"""
import argparse, hashlib, json, math
from pathlib import Path
from PIL import Image
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from organize_campaign import parse, dump, source_files, apply_overlay, resolve

PHASES=('noon','evening','night','morning')
SECONDS=45
TEST_SECONDS=10
CITY_FRAME="int(select(self.customTarget1 == nullUnit, 0, self.customTarget1.timeAlive) / ${hanPhaseSeconds}) % 4"
CLOCK="int(self.timeAlive / ${hanPhaseSeconds}) % 4"
def sha(b): return hashlib.sha256(b).hexdigest()

def install(tiers, source, commit, report):
    template=source/'templates/presentation/settlement.template'
    controller=source/'units/controllers/controller.ini'
    td=parse(template.read_bytes()); cd=parse(controller.read_bytes())
    td.setdefault('core',{})['@global hanPhaseSeconds']=str(SECONDS)
    cd['core']['@global hanPhaseSeconds']=str(SECONDS)
    specs=[]; staged=[]
    for i in range(12):
        root=tiers/f'han-tier-{i}'; m=json.loads((root/'manifest.json').read_text())
        assert m['validated'] is True and m['tier_id']==i and m['lighting_profile']=='han-readable-v2',m
        if m.get('render_profile')=='runtime-fast-v1':
            from fast_game_render import validate_bundle
            validate_bundle(root,i,commit)
        else:
            assert m['source_commit']==commit and m['samples']==64
        assert not m['separate_shadows'] and m['export_percent']==25
        assert set(m['outputs'])=={p+'.png' for p in PHASES}
        ims=[]
        for p in PHASES:
            f=root/(p+'.png'); assert sha(f.read_bytes())==m['outputs'][f.name],f
            im=Image.open(f); im.load(); assert im.mode=='RGBA' and list(im.size)==m['canvas'] and im.getbbox(),f
            ims.append(im)
        # Common crop, exact same frame geometry and pivot in every phase.
        boxes=[im.getbbox() for im in ims]
        W,H=ims[0].size; x0=max(0,min(b[0] for b in boxes)-2); y0=max(0,min(b[1] for b in boxes)-2)
        x1=min(W,max(b[2] for b in boxes)+2); y1=min(H,max(b[3] for b in boxes)+2)
        fw=2*math.ceil((x1-x0)/2); fh=2*math.ceil((y1-y0)/2)
        atlas=Image.new('RGBA',(2*fw,2*fh)); assert max(atlas.size)<=4096,(i,atlas.size)
        for n,im in enumerate(ims):
            crop=im.crop((x0,y0,x1,y1)); pos=((n%2)*fw,(n//2)*fh); atlas.paste(crop,pos)
            assert atlas.crop((pos[0],pos[1],pos[0]+crop.width,pos[1]+crop.height)).tobytes()==crop.tobytes()
        suffix='10_wei' if i==11 else f'{i:02d}'
        sec='decal_settlementPhysical'+('10_wei' if i==11 else str(i))
        d=td[sec]; assert d['image'].endswith(f'settlement_han_{suffix}.png')
        dest=source/d['image'].removeprefix('ROOT:'); assert dest.is_file()
        old=Image.open(dest).size
        px,py=m['pivot']; scale=.5
        ox=(x0+fw/2-px)*scale; oy=(y0+fh/2-py)*scale
        d.update(imageScale=str(scale),frame_width=str(fw),frame_height=str(fh),frame=CITY_FRAME,
                 xOffsetAbsolute=f'{ox:.4f}',yOffsetAbsolute=f'{oy:.4f}')
        specs.append(dict(tier=i,old_canvas=old,frame=[fw,fh],atlas=list(atlas.size),world_size=[fw*scale,fh*scale],offset=[ox,oy],mesh=m['mesh_sha256'],triangles=m['triangles'],source_commit=commit))
        staged.append((dest,atlas))
    assert len(staged)==12
    # A single existing controller clock, no new units, no action, no per-tile computation.
    # Transparent 2px body with expanded graphics bounds keeps the single map-wide decal
    # from being culled when the camera moves far away. Physical radius stays unchanged.
    assert cd['core']['radius']=='16'
    cd['graphics'].update(image='ROOT:assets/ui/han_terrain_anchor.png',imageScale='20000',drawLayer='bottom',showHealthBar='false',showEnergyBar='false',showQueueBar='false',showSelectionIndicator='false')
    colors=((1,'evening',(74,45,33,255),.23),(2,'night',(20,35,66,255),.52),(3,'morning',(170,132,91,255),.08))
    for frame,name,rgba,alpha in colors:
        sec='decal_hanTerrain'+name.title()
        # Replace only our own generated phase section on a later rebuild.
        cd[sec]={'layer':'shadow','alwaysStartDirAtZero':'true','alwaysStartHeightAtZero':'true','onlyOnNonPreview':'true','onlyWhileAlive':'true','teamColors':'false','image':f'ROOT:assets/ui/han_terrain_{name}.png','imageScale':'40000','alpha':str(alpha),'isVisible':f'if ({CLOCK}) == {frame}'}
    for dest,atlas in staged: atlas.save(dest,optimize=True)
    for _,name,rgba,_ in colors: Image.new('RGBA',(1,1),rgba).save(source/f'assets/ui/han_terrain_{name}.png')
    Image.new('RGBA',(2,2),(0,0,0,0)).save(source/'assets/ui/han_terrain_anchor.png')
    template.write_bytes(dump(td,'Shared campaign template; Han atlas frame uses controller simulation time'))
    controller.write_bytes(dump(cd,'Existing campaign controller; one visible terrain tint, no clock trigger'))
    # TEST differs only by the shared static phase length; normal stays at 45s.
    overlay=source.parent/'test-overlay'
    assert overlay.is_dir()
    for f in (template,controller):
        patch=overlay/f.relative_to(source)
        patch.parent.mkdir(parents=True,exist_ok=True)
        raw=parse(patch.read_bytes()) if patch.exists() else {}
        raw.setdefault('core',{})['@global hanPhaseSeconds']=str(TEST_SECONDS)
        patch.write_bytes(dump(raw,'TEST-only day/night phase interval'))
    normal=source_files(source)
    for files,seconds in ((normal,SECONDS),(apply_overlay(normal,source_files(overlay)),TEST_SECONDS)):
        configs={k:parse(v) for k,v in files.items() if k.endswith(('.ini','.template'))}
        city=resolve(configs,'units/cities/3k_main_chenjun_capital.ini')
        ctrl=resolve(configs,'units/controllers/controller_sandbox8.ini')
        for i in range(12):
            key='decal_settlementPhysical'+('10_wei' if i==11 else str(i))
            assert city[key]['frame']==CITY_FRAME.replace('${hanPhaseSeconds}',str(seconds)),(seconds,key)
        for frame,name,_,_ in colors:
            assert ctrl['decal_hanTerrain'+name.title()]['isVisible']==f"if ({CLOCK.replace('${hanPhaseSeconds}',str(seconds))}) == {frame}",(seconds,name)
    report.write_text(json.dumps({'source_commit':commit,'phase_order':PHASES,'seconds_per_phase':SECONDS,'test_seconds_per_phase':TEST_SECONDS,'tiers':specs,'atlas_rgba_bytes':sum(x['atlas'][0]*x['atlas'][1]*4 for x in specs),'terrain':{'world_width':17840,'world_height':14040,'overlay_size':40000,'one_visible_overlay':True,'extra_units':0,'extra_auto_triggers':0,'limitation':'Device GPU cost and fog/culling outside tested campaign not certified'}},indent=2))
    print('HAN_RUNTIME_INSTALL_PASS 12 verified atlases, single existing controller')
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--tiers',type=Path,required=True);a.add_argument('--source',type=Path,required=True);a.add_argument('--commit',required=True);a.add_argument('--report',type=Path,required=True);v=a.parse_args();install(v.tiers,v.source,v.commit,v.report)
