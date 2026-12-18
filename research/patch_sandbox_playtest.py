"""Package V65 without its map; repair defeat exclusion and derive selection from artwork."""
import argparse, io, json, math, re, zipfile
from pathlib import Path
from PIL import Image, ImageDraw

def sections(s):
    return {m.group(1):m.group(0) for m in re.finditer(r'(?ms)^\[([^\]\n]+)\].*?(?=^\[|\Z)',s)}

def field(s,k,default=None):
    m=re.search(r'(?m)^'+re.escape(k)+r':\s*(.*)$',s)
    return m[1].strip() if m else default

def put(s,sec,**fields):
    old=sections(s)[sec];new=old.rstrip()+'\n'
    for k,v in fields.items():
        line=f'{k}: {v}'
        new,n=re.subn(r'(?m)^'+re.escape(k)+r':.*$',lambda _:line,new)
        if n==0:new+=line+'\n'
        else:assert n==1,(sec,k)
    return s.replace(old,new+'\n',1)

def radius(files,decal):
    img=Image.open(io.BytesIO(files['Campaign/'+field(decal,'image')])).convert('RGBA')
    fw=field(decal,'frame_width');fh=field(decal,'frame_height')
    if fw and fh:img=img.crop((0,0,int(fw),int(fh)))
    w,h=img.size;scale=float(field(decal,'imageScale','1'));dx=float(field(decal,'xOffsetAbsolute','0'));dy=float(field(decal,'yOffsetAbsolute','0'))
    p=img.getchannel('A').load()
    return max(8,math.ceil(max((math.hypot((x+.5-w/2)*scale+dx,(y+.5-h/2)*scale+dy) for y in range(h) for x in range(w) if p[x,y]>=32),default=0)))

def curve(values):
    v=str(values[-1])
    for i in range(len(values)-2,-1,-1):v=f'select(memory.development<{i+1},{values[i]},{v})'
    return v

def ring(s,expr):
    return s+'\n[decal_playtestSelection]\nlayer: onTop\norder: 90\nalwaysStartDirAtZero: true\nonlyOnNonPreview: true\nonlyWhileAlive: true\nonlyWhenSelectedByAnyPlayer: true\nimage: campaign_selection_ring.png\nimageScale: ('+str(expr)+')/126\n'

def merged(a,b):
    f=lambda x:dict(re.findall(r'(?m)^([A-Za-z][A-Za-z0-9_]*): (.*)$',x))
    return '\n'.join(f'{k}: {v}' for k,v in {**f(a),**f(b)}.items())

def patch(files,test=False):
    files=files.copy();d='Campaign/';read=lambda n:files[d+n].decode();write=lambda n,s:files.__setitem__(d+n,s.encode())
    for n in ('capital.template','faction.ini'):
        # Native defeat exclusion uses canNotBeDirectlyAttacked, NOT canNotBeDamaged.
        s=put(read(n),'core',canNotBeDirectlyAttacked='false',canNotBeDamaged='true',explodeOnDeath='false',hideScorchMark='true')
        if n=='faction.ini':
            s=put(s,'core',isBuilder='true')
            s=put(s,'ai',useAsBuilder='false',useAsAttacker='false') if 'ai' in sections(s) else s+'\n[ai]\nuseAsBuilder: false\nuseAsAttacker: false\n'
        write(n,put(s,'graphics',showSelectionIndicator='false'))
    s=put(read('gate_pass.template'),'core',isUnselectable='false',canNotBeDirectlyAttacked='true',canNotBeDamaged='true',explodeOnDeath='false')
    write('gate_pass.template',put(s,'graphics',showSelectionIndicator='false'))
    write('controller.ini',put(read('controller.ini'),'core',showOnMinimap='false',explodeOnDeath='false'))
    im=Image.new('RGBA',(256,256));ImageDraw.Draw(im).ellipse((2,2,253,253),outline=(240,232,204,210),width=3)
    b=io.BytesIO();im.save(b,format='PNG');files[d+'campaign_selection_ring.png']=b.getvalue()
    base=sections(read('capital.template'));faction=sections(read('faction_presentation.template'));gate=sections(read('gate_pass.template'))
    cache={}
    def rr(decal):
        key=tuple(field(decal,k) for k in ('image','frame_width','frame_height','imageScale','xOffsetAbsolute','yOffsetAbsolute'))
        if key not in cache:cache[key]=radius(files,decal)
        return cache[key]
    fre=max(rr(faction[k]) for k in ('decal_factionBanner','decal_factionEmblem','decal_factionTeamBadge'))
    s=put(read('faction_presentation.template'),'core',radius=fre,displayRadius=fre,uiTargetRadius=fre)
    write('faction_presentation.template',ring(s,fre))
    report=[]
    for path in sorted(files):
        if not path.startswith(d) or not path.endswith('.ini'):continue
        n=path[len(d):];s=read(n);core=sections(s).get('core','');tags=field(core,'tags','');kind=re.search(r'tw3k_kind_([a-z_]+)',tags)
        if not kind:continue
        k=kind[1];own=sections(s)
        if k=='gate_pass':
            values=[rr(merged(gate['decal_gatePhysical'],own.get('decal_gatePhysical','')))];limit=0
        else:
            limit=10 if k=='city' else int(re.search(r'text: Development %\{memory.development\}/(\d+)',s)[1]);values=[]
            for level in range(limit+1):
                if k=='city':names=['decal_settlementPhysical'+str(level)]+(['decal_settlementPhysical10_wei'] if level==10 else [])
                elif k in ('farms','fish','horses','livestock'):names=['decal_resource_'+k+'_'+str(level).zfill(2)]
                else:names=['decal_resource_'+k+'_fixed']
                values.append(max(rr(merged(base[name],own.get(name,''))) for name in names))
        r=max(values);s=put(s,'core',radius=r,displayRadius=r,uiTargetRadius=r);s=ring(s,curve(values))
        if test and k!='gate_pass':
            assignments=f'development={limit}, population=1200, food=100'+(', district_inn=5, district_farm=5, district_workshop=5, district_support=5, district_admin=5' if k=='city' else '')
            s+="\n[hiddenAction_sandboxMax]\nautoTrigger: if memory.initialized == 1 and memory.pending == 0 and not self.tags(includes='tw3k_sandbox_max_applied') and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_max_requested') > 0\nsetUnitMemory: "+assignments+"\ntemporarilyAddTags: tw3k_sandbox_max_applied\n"
        write(n,s);report.append({'id':n[:-4],'kind':k,'hit_radius':r,'visual_radii':values})
    assert len(report)==201,len(report)
    if test:
        s=read('faction.ini');planning="memory.initialized == 1 and memory.ready == 0 and self.customTarget1 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0"
        safe=planning+" and numberOfUnitsInAllTeams(withTag='tw3k_order_reserved') == 0 and numberOfUnitsInAllTeams(withTag='tw3k_faction_ready') == 0 and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_max_requested') == 0 and numberOfUnitsInAllTeams(withTag='tw3k_city_initialized') == 192"
        s+='\n[action_sandboxMax]\ntext: TEST | Max all settlements\ndescription: All 192 settlements and 8 factions; bypasses reform gates and grants funds. Test package only.\nisActive: if '+safe+'\nrequireConditional: if '+safe+'\nbuildSpeed: 0s\nai_isDisabled: true\nallowMultipleInQueue: false\ntemporarilyAddTags: tw3k_sandbox_max_requested\n'
        s+="\n[hiddenAction_sandboxGrant]\nautoTrigger: if memory.initialized == 1 and not self.tags(includes='tw3k_sandbox_funded') and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_max_requested') > 0\naddResources: tw3k_treasury=100000\ntemporarilyAddTags: tw3k_sandbox_funded\n"
        s=put(s,'core',**{'@memory sandboxStepRevision':'float'})
        req=field(sections(s)['action_endTurn'],'requireConditional');assert req.startswith('if ')
        step=planning+" and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_step_requested') == 0 and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_step_applied') == 0 and numberOfUnitsInAllTeams(withTag='tw3k_city_initialized') == 192"
        s+='\n[action_sandboxNextTurn]\ntext: TEST | Advance all factions\nisActive: if '+step+'\nrequireConditional: if '+step+'\nbuildSpeed: 0s\nai_isDisabled: true\nallowMultipleInQueue: false\nsetUnitMemory: sandboxStepRevision=memory.applied+1\ntemporarilyAddTags: tw3k_sandbox_step_requested\n'
        # Global tag includes the requesting faction itself. Each faction performs
        # the canonical end-turn effects once, retaining its latch through resolution.
        end=sections(s)['action_endTurn']
        s+="\n[hiddenAction_sandboxReady]\nautoTrigger: "+req+" and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_step_requested') > 0 and not self.tags(includes='tw3k_sandbox_step_applied')\nsetUnitMemory: "+field(end,'setUnitMemory')+"\naddResourcesWithLogic: "+field(end,'addResourcesWithLogic')+"\ntemporarilyAddTags: "+field(end,'temporarilyAddTags')+",tw3k_sandbox_step_applied\n"
        s+="\n[hiddenAction_sandboxClearStep]\nautoTrigger: if self.tags(includes='tw3k_sandbox_step_requested') and memory.applied >= memory.sandboxStepRevision\ntemporarilyRemoveTags: tw3k_sandbox_step_requested\n"
        s+="\n[hiddenAction_sandboxRearm]\nautoTrigger: if self.tags(includes='tw3k_sandbox_step_applied') and numberOfUnitsInAllTeams(withTag='tw3k_sandbox_step_requested') == 0\ntemporarilyRemoveTags: tw3k_sandbox_step_applied\n"
        write('faction.ini',s)
    files['mod-info.txt']=('[mod]\ntitle: 3K V65 Sandbox8 '+('TEST' if test else 'Campaign')+'\nminVersion: 1.15\n').encode()
    return files,report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.source) as z:
        assert z.testzip() is None;files={n:z.read(n) for n in z.namelist() if not n.endswith('/')};maps={n:b for n,b in files.items() if n.startswith('maps/')};files={n:b for n,b in files.items() if not n.startswith('maps/')}
    for test in (False,True):
        data,report=patch(files,test);out=a.output/('TW3K_V65_TEST_Mapless.rwmod' if test else 'TW3K_V65_Mapless.rwmod')
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for n,b in sorted(data.items()):z.writestr(n,b)
        with zipfile.ZipFile(out) as z:assert z.testzip() is None and not any(n.startswith('maps/') for n in z.namelist())
        print(out.name,out.stat().st_size,len(report),'site hit areas')
    (a.output/'playtest_selection.json').write_text(json.dumps(report,indent=2)+'\n')
    for n,b in maps.items():(a.output/Path(n).name).write_bytes(b)

if __name__=='__main__':main()
