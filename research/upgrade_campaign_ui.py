"""One-time migration of tested modular runtime to HD labels, tight hit areas and decal panel.
The city remains the simulation authority; spawned UI attachments only forward native actions.
"""
import argparse, collections, io, json, math, re, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from organize_campaign import parse, dump, resolve, source_files, overlay_files, apply_overlay

FONTDIR=Path('/usr/share/fonts/truetype/lato')
KINDS=('center','inn','farm','workshop','support','admin')
TITLES=('City centre','Hospitality','Land development','Workshops','Agricultural support','Administration')
PALETTE=('#c4bba3','#497b9b','#78944f','#8d749a','#78944f','#bd9347')

def font(size,bold=True):return ImageFont.truetype(str(FONTDIR/('Lato-Bold.ttf' if bold else 'Lato-Regular.ttf')),size)
def text_fit(draw,xy,text,size,width,fill,anchor='lt',bold=True,stroke=0,stroke_fill=None):
    f=font(size,bold)
    while f.getlength(text)>width and size>8:size-=1;f=font(size,bold)
    draw.text(xy,text,font=f,fill=fill,anchor=anchor,stroke_width=stroke,stroke_fill=stroke_fill)

def png_bytes(im):
    b=io.BytesIO();im.save(b,format='PNG',optimize=True);return b.getvalue()
def image(files,p):return Image.open(io.BytesIO(files[p])).convert('RGBA')
def rgba_resize(im,size):return im.convert('RGBa').resize(size,Image.Resampling.LANCZOS).convert('RGBA')
def grid_resize(im,fw,fh,factor=2):
    assert im.width%fw==0 and im.height%fh==0,(im.size,fw,fh)
    dst=Image.new('RGBA',(im.width*factor,im.height*factor))
    for y in range(0,im.height,fh):
        for x in range(0,im.width,fw):dst.paste(rgba_resize(im.crop((x,y,x+fw,y+fh)),(fw*factor,fh*factor)),(x*factor,y*factor))
    return dst

def hd_labels(files,configs):
    base='assets/ui/'
    names={}
    for p,d in configs.items():
        if not p.endswith('.ini') or '/cities/' not in p and '/resources/' not in p:continue
        full=resolve(configs,p);f=full['decal_settlementName']['frame'];
        assert f.isdigit(),(p,f)
        name=full['core']['displayText'];desc=full['core']['displayDescription'];match=re.search(r'Commandery centre: ([^\\]+)',desc)
        assert match,p
        names[int(f)]=(name.upper(),'CAPITAL' if '/cities/' in p else match[1].strip().upper())
    old=image(files,base+'settlement_names.png');fw,fh=94,22;cols=old.width//fw;rows=old.height//fh
    assert len(names)==192 and old.size==(cols*fw,rows*fh)
    # Keep any legacy pilot frames by upsampling; regenerate every active map label from data.
    dst=grid_resize(old,fw,fh);draw=ImageDraw.Draw(dst)
    for idx,(name,sub) in names.items():
        x,y=idx%cols*fw*2,idx//cols*fh*2
        draw.rectangle((x,y,x+fw*2-1,y+fh*2-1),fill=(0,0,0,0))
        text_fit(draw,(x+8,y+2),name,26,fw*2-12,(35,31,26,255))
        text_fit(draw,(x+8,y+25),sub,16,fw*2-12,(114,101,82,255),bold=False)
    files[base+'settlement_names.png']=png_bytes(dst)
    digits=Image.new('RGBA',(120,20));draw=ImageDraw.Draw(digits)
    for i in range(10):text_fit(draw,(i*12+6,10),str(i),18,12,(35,31,26,255),anchor='mm',bold=False)
    files[base+'settlement_digits.png']=png_bytes(digits)
    tiers=Image.new('RGBA',(352,24));draw=ImageDraw.Draw(tiers)
    for i in range(11):text_fit(draw,(i*32+16,12),str(i),21,29,(248,232,177,255),anchor='mm',stroke=1,stroke_fill=(33,30,24,255))
    files[base+'settlement_tier_numbers.png']=png_bytes(tiers)
    # Retain the approved painted icon artwork; resample each frame separately to avoid atlas bleed.
    frames={'settlement_icons.png':(24,24),'settlement_names.png':(94,22),'settlement_digits.png':(6,10),'settlement_tier_numbers.png':(16,12)}
    assets=set(frames)|{'settlement_team_badge.png','capital_badge.png','resource_badge.png','settlement_plate.png','settlement_plate_compact.png','settlement_plate_expanded.png'}
    for nm in assets-{'settlement_names.png','settlement_digits.png','settlement_tier_numbers.png'}:
        old=image(files,base+nm)
        if nm in frames:new=grid_resize(old,*frames[nm])
        else:new=rgba_resize(old,(old.width*2,old.height*2))
        files[base+nm]=png_bytes(new)
    # Handle overrides of image and scale too, not merely the base nameplate sections.
    for p,d in configs.items():
        for s,f in d.items():
            if not s.startswith('decal_'):continue
            path=f.get('image','');nm=path.rsplit('/',1)[-1]
            if nm not in assets:continue
            scale=f.get('imageScale','1');f['imageScale']=str(float(scale)/2) if re.fullmatch(r'[0-9.]+',scale) else '('+scale+')/2'
            for key in ('frame_width','frame_height'):
                if key in f:f[key]=str(int(f[key])*2)
    return sorted(assets)

def tight_radius(files,f):
    p=f['image'];assert p.startswith('ROOT:'),p
    im=image(files,p[5:]);fw=f.get('frame_width');fh=f.get('frame_height')
    if fw and fh:im=im.crop((0,0,int(fw),int(fh)))
    a=np.asarray(im)[:,:,3];ys,xs=np.where(a>=96);assert len(xs)>0,p
    sc=float(f.get('imageScale','1'));dx=float(f.get('xOffsetAbsolute','0'));dy=float(f.get('yOffsetAbsolute','0'))
    dist=np.hypot((xs+.5-im.width/2)*sc+dx,(ys+.5-im.height/2)*sc+dy)
    return max(12,int(math.ceil(np.quantile(dist,.85))))

def curve(values):
    s=str(values[-1])
    for i in range(len(values)-2,-1,-1):s=f'select(memory.development<{i+1},{values[i]},{s})'
    return '('+s+')/126'

def selection(files,configs):
    records=[];groups=collections.defaultdict(list);cache={}
    def rr(f):
        key=tuple(f.get(k) for k in ('image','frame_width','frame_height','imageScale','xOffsetAbsolute','yOffsetAbsolute'))
        if key not in cache:cache[key]=tight_radius(files,f)
        return cache[key]
    # Measure using the original physical decals, not the HD labels.
    for p,d in list(configs.items()):
        if not p.endswith('.ini') or not any('/'+x+'/' in p for x in ('cities','resources','gates','factions')):continue
        e=resolve(configs,p);core=e['core'];m=re.search(r'tw3k_kind_([a-z_]+)',core.get('tags',''))
        if not m:
            if not p.startswith('units/factions/faction_') or 'decal_factionBanner' not in e:continue
            kind='faction';values=[max(rr(e[s]) for s in ('decal_factionBanner','decal_factionEmblem','decal_factionTeamBadge'))];initial=0
        else:
            kind=m[1];initial=0
            if kind=='gate_pass':values=[rr(e['decal_gatePhysical'])]
            else:
                initial=int(re.search(r'\bdevelopment=(\d+)',e['hiddenAction_init']['setUnitMemory'])[1]);limit=10 if kind=='city' else int(re.search(r'/([0-9]+)',e['action_statusDevelopment']['text'])[1]);values=[]
                for i in range(limit+1):
                    if kind=='city':ss=['decal_settlementPhysical'+str(i)]+(['decal_settlementPhysical10_wei'] if i==10 else [])
                    elif kind in ('farms','fish','horses','livestock'):ss=[f'decal_resource_{kind}_{i:02}']
                    else:ss=[f'decal_resource_{kind}_fixed']
                    values.append(max(rr(e[s]) for s in ss))
        old=int(core['radius']);radius=values[min(initial,len(values)-1)]
        assert radius<old,(p,radius,old)
        for key in ('radius','displayRadius','uiTargetRadius'):d['core'][key]=str(radius)
        d.setdefault('decal_playtestSelection',{})['imageScale']=curve(values)
        records.append({'unit':core['name'],'kind':kind,'initial':initial,'old_radius':old,'radius':radius,'visual_radii':values})
        # Common ring expressions belong to type templates; differing local oriented sprites remain overrides.
        parent=d['core'].get('copyFrom','')
        if parent.startswith('ROOT:') and ',' not in parent:groups[parent[5:]].append((p,d,curve(values)))
    assert len(records)==209,len(records)
    for parent,rows in groups.items():
        if len(rows)<2:continue
        vals={r[2] for r in rows}
        # Shared radius fields use one per-site parameter, not three duplicate literals.
        for p,d,v in rows:
            d['core']['@global siteHitRadius']=d['core'].pop('radius');d['core'].pop('displayRadius');d['core'].pop('uiTargetRadius')
        # A few unplaced legacy pilot units also inherit the base; provide a safe default.
        configs[parent]['core']['@global siteHitRadius']=str(min(int(d['core']['@global siteHitRadius']) for _,d,_ in rows))
        for k in ('radius','displayRadius','uiTargetRadius'):configs[parent]['core'][k]='${siteHitRadius}'
        if len(vals)==1:
            configs[parent].setdefault('decal_playtestSelection',{})['imageScale']=rows[0][2]
            for p,d,v in rows:
                d['decal_playtestSelection'].pop('imageScale')
                if not d['decal_playtestSelection']:del d['decal_playtestSelection']
    return records

def card_art(files):
    base='assets/ui/panels/';W,H=160,188
    for kind,title,col in zip(KINDS,TITLES,PALETTE):
        maximum=10 if kind=='center' else 5
        atlas=Image.new('RGBA',(W*(maximum+1),H))
        for lvl in range(maximum+1):
            tile=Image.new('RGBA',(W,H));d=ImageDraw.Draw(tile)
            d.rounded_rectangle((1,1,W-2,H-2),radius=9,fill='#282822',outline=col,width=3)
            d.rounded_rectangle((7,7,W-8,H-40),radius=6,fill='#403c30',outline='#625b49',width=1)
            path=f'assets/settlements/han/settlement_han_{lvl:02}.png' if kind=='center' else f'assets/districts/{kind}/secondary_building_{kind}_{max(1,lvl)}.png'
            im=image(files,path);bbox=im.getbbox();im=im.crop(bbox);s=min(140/im.width,126/im.height);im=rgba_resize(im,(max(1,round(im.width*s)),max(1,round(im.height*s))))
            if lvl==0 and kind!='center':im.putalpha(im.getchannel('A').point(lambda x:int(x*.35)))
            tile.alpha_composite(im,((W-im.width)//2,11+(132-im.height)//2))
            d.rounded_rectangle((8,8,39,37),radius=5,fill='#201e18',outline=col,width=2)
            text_fit(d,(24,22),str(lvl),21,27,'#f5e7ca',anchor='mm')
            if lvl==0 and kind!='center':text_fit(d,(W//2,132),'EMPTY',17,134,'#d9d2c3',anchor='mm')
            text_fit(d,(W//2,H-21),title,17,144,'#f1eadc',anchor='mm')
            atlas.alpha_composite(tile,(W*lvl,0))
        files[base+kind+'.png']=png_bytes(atlas)
    sel=Image.new('RGBA',(W,H));ImageDraw.Draw(sel).rounded_rectangle((2,2,W-3,H-3),radius=8,outline='#f0dfab',width=5);files[base+'selected.png']=png_bytes(sel)
    for mode,cols,rows in [('compact',2,3),('wide',3,2)]:
        w,h=cols*88+18,rows*104+40
        panel=Image.new('RGBA',(w*2,h*2));d=ImageDraw.Draw(panel)
        d.rounded_rectangle((2,2,w*2-3,h*2-3),radius=12,fill=(29,28,24,240),outline='#b6a47a',width=3)
        d.line((16,58,w*2-16,58),fill='#857757',width=2)
        text_fit(d,(w,30),'COMMANDERY • BUILDINGS',21,w*2-24,'#e7d9b9',anchor='mm')
        files[base+mode+'.png']=png_bytes(panel)
    return (W,H)

def panel_config(configs):
    own={'layer':'beforeUI','alwaysStartDirAtZero':'true','onlyOnNonPreview':'true','onlyWhileAlive':'true','onlyTeam':'own'}
    c={'class':'CustomUnitMetadata','price':'0','maxHp':'100','mass':'1','radius':'36','displayRadius':'36','showInEditor':'false','showOnMinimap':'false','showOnMinimapToEnemies':'false','disableAllUnitCollisions':'true','canNotBeDirectlyAttacked':'true','canNotBeDamaged':'true','isUnselectable':'false','isUnselectableAsTarget':'true','explodeOnDeath':'false','tags':'tw3k_ui_card'}
    g={'image':'SHARED:blank.png','showHealthBar':'false','showEnergyBar':'false','showQueueBar':'false','showSelectionIndicator':'false','isVisibleToEnemies':'false'}
    base={'core':c,'graphics':g,'attack':{'canAttack':'false'},'movement':{'movementType':'NONE','moveSpeed':'0'}}
    configs['templates/ui/attachment.template']=base
    card={'core':{'copyFrom':'ROOT:templates/ui/attachment.template'},'decal_card':{**own,'image':'${cardAtlas}','frame_width':'160','frame_height':'188','frame':"parent.readUnitMemory('${cardMemory}',type='float')",'imageScale':'0.5','order':'10','isVisible':'if parent != nullUnit'},'decal_selected':{**own,'image':'ROOT:assets/ui/panels/selected.png','imageScale':'0.5','order':'11','onlyWhenSelectedByOwnPlayer':'true'}}
    condition="if parent != nullUnit and parent.readUnitMemory('uiPanel',type='float') > 0"
    active=condition+" and parent.readUnitMemory('pending',type='float') == 0 and parent.readUnitMemory('${cardMemory}',type='float') < ${cardMax}"
    def action(text,tag,guard=condition,**other):return {'text':text,'buildSpeed':'0s','allowMultipleInQueue':'false','ai_isDisabled':'true','isActive':guard,'requireConditional':guard,'sendMessageTo':'parent','sendMessageWithTags':tag,**other}
    card['action_status']={'text':"${cardTitle} | Level %{parent.readUnitMemory('${cardMemory}',type='float')} / ${cardMax}",'displayType':'infoOnly'}
    card['action_upgrade']=action('Request construction','tw3k_ui_upgrade_${cardKind}',active,description='The city checks the actual cost, reforms, available slots and turn before accepting.');card['action_cancel']=action('Cancel construction','tw3k_ui_cancel',condition+" and parent.readUnitMemory('pending',type='float') == 1");card['action_close']=action('Close buildings','tw3k_ui_close')
    configs['templates/ui/building_card.template']=card
    for k,title in zip(KINDS,TITLES):
        configs[f'units/ui/card_{k}.ini']={'core':{'name':'tw3k_ui_card_'+k,'displayText':title,'copyFrom':'ROOT:templates/ui/building_card.template','@global cardTitle':title,'@global cardKind':k,'@global cardMemory':'development' if k=='center' else 'district_'+k,'@global cardMax':'10' if k=='center' else '5','@global cardAtlas':'ROOT:assets/ui/panels/'+k+'.png'}}
    configs['templates/ui/panel_background.template']={'core':{'copyFrom':'ROOT:templates/ui/attachment.template','isUnselectable':'true','radius':'1','displayRadius':'1','tags':'tw3k_ui_background'},'decal_board':{**own,'image':'${panelAtlas}','imageScale':'0.5','order':'0','isVisible':'if parent != nullUnit'}}
    for mode in ('compact','wide'):
        configs[f'units/ui/background_{mode}.ini']={'core':{'name':'tw3k_ui_background_'+mode,'copyFrom':'ROOT:templates/ui/panel_background.template','@global panelAtlas':'ROOT:assets/ui/panels/'+mode+'.png'}}
    t={'core':{'@memory uiPanel':'float'}}
    common={'buildSpeed':'0s','allowMultipleInQueue':'false','ai_isDisabled':'true'}
    gate="if memory.initialized == 1 and memory.uiPanel == 0 and numberOfUnitsInTeam(withTag='tw3k_ui_card') == 0"
    for i,(mode,cols,rows) in enumerate((('compact',2,3),('wide',3,2)),1):
        children=['background']+list(KINDS);slots=[mode+'_'+k for k in children]
        t['action_openCity'+mode.capitalize()]={**common,'pos':str(40+i),'text':'Buildings ('+mode+')','isVisible':'if memory.uiPanel == 0','isActive':gate,'requireConditional':gate,'setBodyRotation':'-90','setUnitMemory':'uiPanel='+str(i),'alsoTriggerAction':','.join('spawn_'+s for s in slots)}
        # Menu board begins below even the biggest city art / label. World-space, not a screen-fixed HUD.
        top=255;w,h=cols*88+18,rows*104+40
        for j,(k,s) in enumerate(zip(children,slots)):
            x=0 if j==0 else ((j-1)%cols-(cols-1)/2)*88
            y=top+h/2 if j==0 else top+37+47+((j-1)//cols)*104
            t['attachment_'+s]={'x':str(x),'y':str(-y),'isUnselectable':'true' if j==0 else 'false','isVisible':'true','canAttack':'false','canBeAttackedAndDamaged':'false','deattachIfWantingToMove':'false','keepAliveWhenParentDies':'false','rotateWithParent':'false'}
            t['hiddenAction_spawn_'+s]={'attachments_addNewUnits':'tw3k_ui_background_'+mode if j==0 else 'tw3k_ui_card_'+k,'attachments_onlyOnSlots':s}
    close={'setUnitMemory':'uiPanel=0','attachments_deleteNumUnits':'7'}
    t['action_closeCityPanel']={**common,'pos':'43','text':'Close buildings','isVisible':'if memory.uiPanel > 0','requireConditional':'if memory.uiPanel > 0',**close}
    msgguard="if memory.uiPanel > 0 and eventSource != nullUnit and eventSource.parent == self and eventSource.tags(includes='tw3k_ui_card')"
    t['hiddenAction_closeCityFromCard']={'autoTriggerOnEvent':"newMessage(withTag='tw3k_ui_close')",'requireConditional':msgguard,**close}
    t['hiddenAction_closeCityOnCapture']={'autoTriggerOnEvent':'teamChanged',**close}
    t['hiddenAction_cancelCityFromCard']={'autoTriggerOnEvent':"newMessage(withTag='tw3k_ui_cancel')",'requireConditional':msgguard,'alsoTriggerAction':'cancelUpgrade,cancelDistrict'}
    for k in KINDS:
        actions='queueUpgrade' if k=='center' else ','.join('district_'+k+('' if n==1 else '_'+str(n)) for n in range(1,6))
        t['hiddenAction_uiUpgrade_'+k]={'autoTriggerOnEvent':"newMessage(withTag='tw3k_ui_upgrade_"+k+"')",'requireConditional':msgguard,'alsoTriggerAction':actions}
    configs['templates/ui/city_panel.template']=t
    city=configs['templates/types/city.template']['core'];city['copyFrom']+=',ROOT:templates/ui/city_panel.template'

def migrate(source,output):
    normal=source_files(source/'mod');overlay=source_files(source/'test-overlay')
    # Accept original full replacements or already reduced patches.
    test=apply_overlay(normal,overlay);delta=overlay_files(normal,test)
    cfg={p:parse(b) for p,b in normal.items() if p.endswith(('.ini','.template'))}
    original=source_files(source/'mod');old={p:parse(b) for p,b in original.items() if p.endswith(('.ini','.template'))}
    radius_report=selection(normal,cfg);assets=hd_labels(normal,cfg);card_art(normal);panel_config(cfg)
    # City TEST overlay must add only its own include rather than replace the new panel include.
    patch='templates/types/city.template';d=parse(delta[patch]);core=d['core'];original_links=old[patch]['core']['copyFrom'].split(',')
    old_test=parse(test[patch])['core']['copyFrom'].split(',');added=[p for p in old_test if p not in original_links];assert added==['ROOT:templates/sandbox/city_max.template'],added
    # Insert TEST max directly before selection and keep all normal dependencies.
    core.pop('copyFrom',None);core['@insertCopyFromBefore']='ROOT:templates/sandbox/city_max.template|ROOT:templates/presentation/city_selection.template';delta[patch]=dump(d,'TEST-only additions; merged at packaging time')
    for p,d in cfg.items():normal[p]=dump(d,'Shared campaign template' if p.endswith('.template') else 'Campaign unit: inherited rules, local data only')
    for folder,files in [('mod',normal),('test-overlay',delta)]:
        for p,b in files.items():q=output/folder/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
    return {'selection':radius_report,'hd_assets':assets,'normal_units':sum(p.endswith('.ini') for p in normal),'test_patch_bytes':sum(len(b) for b in delta.values())}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();assert a.source.resolve()!=a.output.resolve();result=migrate(a.source,a.output);(a.output/'ui_migration_report.json').write_text(json.dumps(result,indent=2)+'\n');print('CAMPAIGN_UI_MIGRATION_PASS',len(result['selection']),result['normal_units'],len(result['hd_assets']),result['test_patch_bytes'])
