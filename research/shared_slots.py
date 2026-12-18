"""Migrate V65 modular runtime: shared, persistent city slots, not category slots.
Run once against the verified HD runtime. Existing S04 chain levels remain economy authority.
"""
import argparse, copy, io, json, re, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from organize_campaign import parse, dump, resolve, source_files, apply_overlay, overlay_files, validate_source

KINDS=('inn','farm','workshop','support','admin')
TITLES=('Hospitality','Land development','Workshops','Agricultural support','Administration')
CAP=(0,1,2,2,3,4,4,5,6,6,6)
ROOT='ROOT:'
COMMON={'buildSpeed':'0s','allowMultipleInQueue':'false','ai_isDisabled':'true'}

def select(c,a,b):return f'select({c},{a},{b})'
def cap(dev):
    result=str(CAP[-1])
    for i in reversed(range(10)):
        if CAP[i]!=CAP[i+1]:result=select(f'{dev}<{i+1}',CAP[i],result)
    return result

def free(slot,mem):return '('+' and '.join(f'{mem("districtSlot_"+k)} != {slot}' for k in KINDS)+')'
def first_free():
    result='0'
    for i in reversed(range(1,7)):result=select(free(i,lambda n:'memory.'+n),i,result)
    return result

def guard(f): return 'if '+f

def update_assets(files):
    base='assets/ui/panels/'
    for mode,cols,rows in [('compact',2,4),('wide',4,2)]:
        old=Image.open(io.BytesIO(files[base+mode+'.png'])).convert('RGBA')
        w,h=cols*88+18,rows*104+40
        # Rebuild only neutral background, preserve existing title art at its original size.
        im=Image.new('RGBA',(2*w,2*h));d=ImageDraw.Draw(im)
        d.rounded_rectangle((2,2,2*w-3,2*h-3),radius=12,fill=(29,28,24,240),outline='#b6a47a',width=3)
        header=old.crop((0,12,old.width,52));im.alpha_composite(header,((im.width-header.width)//2,12));d.line((16,58,2*w-16,58),fill='#857757',width=2)
        b=io.BytesIO();im.save(b,format='PNG',optimize=True);files[base+mode+'.png']=b.getvalue()
    font=ImageFont.truetype('/usr/share/fonts/truetype/lato/Lato-Bold.ttf',22)
    small=ImageFont.truetype('/usr/share/fonts/truetype/lato/Lato-Regular.ttf',17)
    for kind,title,subtitle in [('empty','+','EMPTY SLOT'),('locked','LOCK','CITY LEVEL'),('pending','', 'IN PROGRESS')]:
        im=Image.new('RGBA',(160,188));d=ImageDraw.Draw(im)
        if kind=='pending':
            d.rounded_rectangle((2,2,157,185),radius=8,outline='#e3a14c',width=5)
            d.rounded_rectangle((8,107,152,139),radius=5,fill='#31291d',outline='#e3a14c',width=2)
            d.text((80,123),subtitle,font=small,fill='#ffe0a6',anchor='mm')
        else:
            col='#ae9f7b' if kind=='empty' else '#615d51'
            d.rounded_rectangle((1,1,158,186),radius=9,fill='#282822' if kind=='empty' else '#22221f',outline=col,width=3)
            d.rounded_rectangle((7,7,152,148),radius=6,fill='#38352b' if kind=='empty' else '#292923',outline=col,width=1)
            d.text((80,76),title,font=font,fill=col,anchor='mm');d.text((80,167),subtitle,font=small,fill=col,anchor='mm')
        b=io.BytesIO();im.save(b,format='PNG',optimize=True);files[base+kind+'.png']=b.getvalue()

def migrate(normal,overlay):
    files=normal.copy(); cfg={p:parse(b) for p,b in files.items() if p.endswith(('.ini','.template'))}
    citypath='templates/types/city.template'; city=cfg[citypath]['core']; panelpath='templates/ui/city_panel.template';oldpanel=cfg[panelpath]
    assert 'attachment_compact_inn' in oldpanel and 'attachment_compact_slot1' not in oldpanel
    mechanics={ 'core':{'@memory uiRequestedSlot':'float','@memory districtPendingSlot':'float'}}
    for k in KINDS:mechanics['core']['@memory districtSlot_'+k]='float'
    # Keep original cost, reform, city-level, commandery reservation and turn checks.
    ffree=first_free();capacity=cap('memory.development')
    for idx,k in enumerate(KINDS,1):
        path=f'templates/districts/{k}.template';d=cfg[path];mem=f'memory.district_{k}';slot=f'memory.districtSlot_{k}'
        for tier in range(1,6):
            n='action_district_'+k+('' if tier==1 else '_'+str(tier));f=d[n]
            if tier==1:
                target=select('memory.uiRequestedSlot>0','memory.uiRequestedSlot',ffree)
                # Parent checks the exact requested slot (including gaps), or picks first free for native fallback.
                allowed=f'(memory.uiRequestedSlot > 0 and memory.uiRequestedSlot <= {capacity} and {free("memory.uiRequestedSlot",lambda n:"memory."+n)})'
                extra=f' and ((memory.uiRequestedSlot == 0 and {ffree} > 0 and {ffree} <= {capacity}) or {allowed})'
            else:target=slot;extra=f' and {slot} > 0 and {slot} <= {capacity}'
            for field in ('isActive','requireConditional'):f[field]+=extra
            f['setUnitMemory']+=f', districtPendingSlot={target}'
        finish=d['hiddenAction_finishDistrict_'+k]
        # Set slot before resetting pendingSlot. Existing chain value remains authoritative for economy.
        finish['setUnitMemory']=f'districtSlot_{k}=memory.districtPendingSlot, '+finish['setUnitMemory']+', districtPendingSlot=0'
        # Reconstruct old-save assignments without moving already assigned chains. Native fallback
        # also works on previous-save states after this one-time repair.
        mechanics['hiddenAction_recoverSlot_'+k]={'autoTrigger':f'if memory.initialized == 1 and memory.pending == 0 and {mem} > 0 and {slot} == 0 and {ffree} > 0 and {ffree} <= {capacity}','setUnitMemory':f'districtSlot_{k}={ffree}'}
        # Demolition consumes the same construction reservation for one turn. No guessed cash reward.
        base=d['action_district_'+k]['requireConditional'].split(' and memory.district_'+k+' < 5',1)[0]
        dem_guard=base+f' and {mem} > 0 and {slot} > 0 and numberOfUnitsInTeam(withTag="tw3k_build_${{siteCommandery}}") == 0'
        d['action_demolish_'+k]={**COMMON,'text':'Demolish '+TITLES[idx-1]+' (1 turn)','isVisible':f'if {mem} > 0','isActive':dem_guard,'requireConditional':dem_guard,'setUnitMemory':f'pending=1, pendingRevision=memory.applied+1, buildRemaining=1, buildCost=0, districtProject={idx+5}, districtPendingSlot={slot}','temporarilyAddTags':'tw3k_order_reserved,tw3k_build_${siteCommandery}'}
        d['hiddenAction_finishDemolition_'+k]={'autoTrigger':finish['autoTrigger'].replace(f'memory.districtProject == {idx}',f'memory.districtProject == {idx+5}'),'setUnitMemory':f'district_{k}=0, districtSlot_{k}=0, pending=0, pendingRevision=0, buildRemaining=0, buildCost=0, districtProject=0, districtPendingSlot=0','temporarilyRemoveTags':finish['temporarilyRemoveTags']}
    cancel=cfg['templates/districts/common.template']['action_cancelDistrict']
    cancel['alsoTriggerAction']='refundDistrictReservation,clearDistrictReservation'
    mechanics['hiddenAction_refundDistrictReservation']={'addResourcesWithLogic':'tw3k_treasury=memory.buildCost'}
    mechanics['hiddenAction_clearDistrictReservation']={'setUnitMemory':cancel.pop('setUnitMemory')+', districtProject=0, districtPendingSlot=0','temporarilyRemoveTags':cancel.pop('temporarilyRemoveTags')}
    cancel.pop('addResourcesWithLogic')
    # Request memory never persists after an attempted action, including rejection.
    mechanics['hiddenAction_clearSlotRequest']={'setUnitMemory':'uiRequestedSlot=0'}
    cfg['templates/districts/slots.template']=mechanics
    city['copyFrom']+=',ROOT:templates/districts/slots.template'
    # Reuse existing art and shared attachment contract. The center stays a fixed card.
    oldcard=cfg['templates/ui/building_card.template'];card={'core':{'copyFrom':'ROOT:templates/ui/attachment.template'}}
    card['global_resource_tw3k_treasury']={'displayName':'Campaign treasury','displayNameShort':'Treasury','displayWhenZero':'true'}
    own={k:v for k,v in oldcard['decal_card'].items() if k in ('layer','alwaysStartDirAtZero','onlyOnNonPreview','onlyWhileAlive','onlyTeam','imageScale','order')}
    def pm(n):return f"parent.readUnitMemory('{n}',type='float')"
    exists='parent != nullUnit';opened=exists+f' and {pm("uiPanel")} > 0'
    slot='${slotIndex}';unlocked=f'{cap(pm("development"))} >= {slot}'
    vacant=free(slot,pm);busy=f'{pm("pending")} == 1 and {pm("districtPendingSlot")} == {slot}'
    def deco(name,img,cond,**extra):card['decal_'+name]={**own,'image':ROOT+'assets/ui/panels/'+img+'.png','isVisible':'if '+exists+' and '+cond,**extra}
    deco('locked','locked',f'not ({unlocked})')
    deco('empty','empty',f'{unlocked} and {vacant} and not ({busy})')
    for idx,k in enumerate(KINDS,1):
        occupied=f'{pm("districtSlot_"+k)} == {slot} and {pm("district_"+k)} > 0'
        queued=f'({busy}) and {pm("districtProject")} == {idx}'
        deco(k,k,f'({occupied}) or ({queued})',frame_width='160',frame_height='188',frame=select(f'{pm("district_"+k)} > 0',pm('district_'+k),1))
        # Wrap disjunction under parent guard; null parent safe.
        card['decal_'+k]['isVisible']='if '+exists+' and (('+occupied+') or ('+queued+'))'
    deco('pending','pending',busy,order='12')
    card['decal_selected']=copy.deepcopy(oldcard['decal_selected']);card['decal_selected']['order']='13'
    def msg(text,tag,visible,active,**extra):return {**COMMON,'text':text,'isVisible':'if '+visible,'isActive':'if '+active,'requireConditional':'if '+active,'sendMessageTo':'parent','sendMessageWithTags':tag,**extra}
    card['action_slotInfo']={'text':'Building slot '+slot,'displayType':'infoOnly'}
    card['action_locked']={'text':'Upgrade city centre to unlock','isVisible':'if '+exists+' and not ('+unlocked+')','displayType':'infoOnly'}
    # Native choice list is shown only on a selected vacant shared slot. Each candidate
    # displays real next tier price/time; parent remains final authority on all conditions.
    for idx,k in enumerate(KINDS,1):
        mem=pm('district_'+k);occup=pm('districtSlot_'+k)+' == '+slot
        empty_vis=f'{opened} and {unlocked} and {vacant} and {mem} == 0'
        up_vis=f'{opened} and {occup} and {mem} > 0 and {mem} < 5'
        # Copy S04 eligibility & prices from canonical parent actions, transform memory refs.
        f=cfg[f'templates/districts/{k}.template']['action_district_'+k]
        txt=re.sub(r'memory\.([a-zA-Z_0-9]+)',lambda m:pm(m[1]),f['text'])
        # All local checks, plus treasury and reform rules, can be evaluated from child. Commandery
        # lock uses the parent site's unique tag; the final parent guard checks it on receipt.
        orig=f['requireConditional'].split(' and numberOfUnitsInTeam',1)[0][3:]
        orig=re.sub(r'memory\.([a-zA-Z_0-9]+)',lambda m:pm(m[1]),orig).replace('self.customTarget','parent.customTarget').replace('self.resource','self.resource')
        common_active=f'{opened} and {orig}'
        card['action_build_'+k]=msg('Build '+TITLES[idx-1]+' | '+txt.split(' | ',1)[1],f'tw3k_ui_build_{k}_'+slot,empty_vis,empty_vis+' and '+common_active,iconImage=f'ROOT:assets/districts/{k}/secondary_building_{k}_1.png')
        card['action_upgrade_'+k]=msg(txt,'tw3k_ui_upgrade_'+k+'_'+slot,up_vis,up_vis+' and '+common_active)
        dem=opened+' and '+occup+' and '+mem+' > 0'
        card['action_demolish_'+k]=msg('Demolish '+TITLES[idx-1]+' (1 turn)','tw3k_ui_demolish_'+k+'_'+slot,dem,dem+' and '+pm('pending')+' == 0',description='Frees the slot next turn; demolition refund not modeled.')
    card['action_cancel']=msg('Cancel construction','tw3k_ui_cancel',opened+' and '+busy,opened+' and '+busy)
    card['action_close']=msg('Close buildings','tw3k_ui_close',opened,opened)
    cfg['templates/ui/slot_card.template']=card
    for k in KINDS:del cfg[f'units/ui/card_{k}.ini'];files.pop(f'units/ui/card_{k}.ini')
    for i in range(1,7):cfg[f'units/ui/slot_{i}.ini']={'core':{'name':f'tw3k_ui_slot_{i}','displayText':f'Building slot {i}','copyFrom':'ROOT:templates/ui/slot_card.template','@global slotIndex':str(i),'tags':f'tw3k_ui_card,tw3k_ui_slot_{i}'}}
    # Rebuild only the panel layout and message bridge. Existing center fallback is unchanged.
    t={'core':oldpanel['core']};guard0=oldpanel['action_openCityCompact']['requireConditional']
    for idx,(mode,cols,rows) in enumerate([('compact',2,4),('wide',4,2)],1):
        children=['background','center']+[f'slot{i}' for i in range(1,7)];slots=[mode+'_'+k for k in children]
        a=copy.deepcopy(oldpanel['action_openCity'+mode.capitalize()]);a['alsoTriggerAction']=','.join('spawn_'+s for s in slots);t['action_openCity'+mode.capitalize()]=a
        h=rows*104+40
        for j,(k,s) in enumerate(zip(children,slots)):
            x=0 if j==0 else ((j-1)%cols-(cols-1)/2)*88;y=255+h/2 if j==0 else 255+37+47+((j-1)//cols)*104
            f=copy.deepcopy(oldpanel['attachment_'+mode+('_background' if j==0 else '_center')]);f['x']=str(x);f['y']=str(-y);t['attachment_'+s]=f
            unit='tw3k_ui_background_'+mode if j==0 else 'tw3k_ui_card_center' if j==1 else 'tw3k_ui_slot_'+str(j-1)
            t['hiddenAction_spawn_'+s]={'attachments_addNewUnits':unit,'attachments_onlyOnSlots':s}
    for n in ('action_closeCityPanel','hiddenAction_closeCityFromCard','hiddenAction_closeCityOnCapture','hiddenAction_cancelCityFromCard','hiddenAction_uiUpgrade_center'):
        t[n]=copy.deepcopy(oldpanel[n]);
        if 'attachments_deleteNumUnits' in t[n]:t[n]['attachments_deleteNumUnits']='8'
    msgguard=oldpanel['hiddenAction_uiUpgrade_center']['requireConditional']
    for i in range(1,7):
        for k in KINDS:
            sender=msgguard+f" and eventSource.tags(includes='tw3k_ui_slot_{i}')"
            build=sender+f' and memory.district_{k} == 0 and {capacity} >= {i} and {free(i,lambda n:"memory."+n)}'
            occupy=sender+f' and memory.districtSlot_{k} == {i} and memory.district_{k} > 0'
            t[f'hiddenAction_slot{i}_build_{k}']={'autoTriggerOnEvent':f"newMessage(withTag='tw3k_ui_build_{k}_{i}')",'requireConditional':build,'setUnitMemory':f'uiRequestedSlot={i}','alsoTriggerAction':f'district_{k},clearSlotRequest'}
            t[f'hiddenAction_slot{i}_upgrade_{k}']={'autoTriggerOnEvent':f"newMessage(withTag='tw3k_ui_upgrade_{k}_{i}')",'requireConditional':occupy,'alsoTriggerAction':','.join(f'district_{k}_{n}' for n in range(2,6))}
            t[f'hiddenAction_slot{i}_demolish_{k}']={'autoTriggerOnEvent':f"newMessage(withTag='tw3k_ui_demolish_{k}_{i}')",'requireConditional':occupy,'alsoTriggerAction':f'demolish_{k}'}
    cfg[panelpath]=t
    for p,d in cfg.items():files[p]=dump(d,'Shared campaign template' if p.endswith('.template') else 'Campaign unit: inherited rules, local data only')
    update_assets(files)
    delta=copy.deepcopy(overlay)
    # Existing TEST patch inserts sandbox/city_max relative to selection; preserve normal links.
    p='templates/sandbox/city_max.template';d=parse(delta[p]);d['hiddenAction_sandboxMax']['setUnitMemory']+=', '+', '.join(f'districtSlot_{k}={i}' for i,k in enumerate(KINDS,1));delta[p]=dump(d,'TEST-only max assignments')
    # Ensure no test files accidentally restore removed category cards.
    assert not any(p.startswith('units/ui/card_') and p!='units/ui/card_center.ini' for p in delta)
    return files,delta

def verify(files,delta):
    for mode,version in [('normal',files),('test',apply_overlay(files,delta))]:
        cfg={p:parse(b) for p,b in version.items() if p.endswith(('.ini','.template'))};names=set();cities=0
        for p in cfg:
            if not p.endswith('.ini'):continue
            e=resolve(cfg,p);name=e['core']['name'];assert name not in names;names.add(name)
            for f in e.values():
                for k,v in f.items():
                    if v.startswith('ROOT:') and v.endswith('.png'):assert v[5:] in version,(p,v)
            if p.startswith('units/cities/'):
                cities+=1;assert all('@memory districtSlot_'+k in e['core'] for k in KINDS)
                assert 'hiddenAction_slot6_build_admin' in e and 'attachment_compact_inn' not in e
                assert all('districtPendingSlot' in e['hiddenAction_finishDistrict_'+k]['setUnitMemory'] for k in KINDS)
                assert all('hiddenAction_finishDemolition_'+k in e for k in KINDS)
                if mode=='test':assert 'districtSlot_admin=5' in e['hiddenAction_sandboxMax']['setUnitMemory']
        assert cities==73 and len(names)==227,(mode,cities,len(names))
        assert all('tw3k_ui_slot_'+str(i) in names for i in range(1,7))
        assert not any('tw3k_ui_card_'+k in names for k in KINDS)
        print('SHARED_SLOT_PACKAGE_PASS',mode,cities,len(names))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();assert a.source.resolve()!=a.output.resolve()
    files,delta=migrate(source_files(a.source/'mod'),source_files(a.source/'test-overlay'));verify(files,delta)
    for folder,data in [('mod',files),('test-overlay',delta)]:
        for p,b in data.items():q=a.output/folder/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
if __name__=='__main__':main()
