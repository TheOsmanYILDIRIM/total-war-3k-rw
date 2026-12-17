"""Five source-backed secondary chains, using the existing primary construction barrier."""
import json,re
from s04_primary_construction import section,field,edit,replace_section,curve

def expr(values,mem):
    return curve(values).replace('memory.development',mem)

def apply_secondary(root,staging,starts,cat,out):
    data=json.loads((root/'research/s04_secondary_buildings.json').read_text())
    kinds=data['kinds']; names=list(kinds)
    p=staging/'Campaign/capital.template';base=p.read_text()
    core=section(base,'core')
    core=core.rstrip()+'\n@memory districtProject: float\n'+''.join('@memory district_'+k+': float\n@memory snap_'+k+': float\n' for k in names)
    base=replace_section(base,'core',core)
    primary=section(base,'hiddenAction_applyUpgrade')
    guard=field(primary,'autoTrigger')
    base=replace_section(base,'hiddenAction_applyUpgrade',edit(primary,'autoTrigger',guard+' and memory.districtProject == 0'))
    base+='\n[hiddenAction_startDistrictCompletion]\nautoTrigger: '+guard+' and memory.districtProject > 0\nsetUnitMemory: econStage=1\n'
    post=section(base,'hiddenAction_economyPost')
    base=replace_section(base,'hiddenAction_economyPost',edit(post,'autoTrigger',field(post,'autoTrigger')+' and not (memory.pending == 1 and memory.districtProject > 0 and memory.buildRemaining == 1 and memory.pendingRevision == memory.applied+1)'))
    # Active district values are frozen per commandery before collection.
    # Completion waits for stage 5 (all faction food/GDP collected), so no
    # county can see next-turn building effects early.
    snapshot=section(base,'hiddenAction_economySnapshot')
    calc=section(base,'hiddenAction_economyCalculate')
    # Keep the original stage-5 guard for district completion; only economy posting waits for completion.
    effects={}
    effect_names={'abs_a':'economy_gdp_abs_peasantry','abs_i':'economy_gdp_abs_industry','abs_c':'economy_gdp_abs_commerce','mod_a':'economy_gdp_mod_peasantry','mod_i':'economy_gdp_mod_industry','mod_c':'economy_gdp_mod_commerce','mod_all':'economy_gdp_mod_all','food':'province_food_abs_farming','foodmod':'province_food_mod'}
    for k,d in kinds.items():
        values={name:[0] for name in effect_names};values['upkeep']=[0]
        for r in d['chain']:
            for name,suffix in effect_names.items():
                matched=[e for e in r['effects'] if e['key']=='3k_main_effect_'+suffix]
                assert len(matched)<=1,(k,r['key'],suffix)
                if matched:
                    scope=matched[0]['scope']
                    assert scope==('building_to_building_own' if name.startswith('abs_') else 'region_to_region_own_unseen_province_pool_view_hidden' if name=='food' else 'region_to_region_own_provincewide_unseen'),(r['key'],name,scope)
                values[name].append(sum(e['value'] for e in matched))
            values['upkeep'].append(r['upkeep'])
        effects[k]=values
    def summed(key):
        return '+'.join(expr(effects[k][key],'memory.snap_'+k) for k in names if any(effects[k][key])) or '0'
    def calculation(value,city):
        for fieldname,abbr,nextfield in [('agriculture','a','industry'),('industry','i','commerce'),('commerce','c','corruption')]:
            pattern=r'(?<=\b)'+fieldname+r'=int\((.*?)\), '+nextfield+'='
            m=re.search(pattern,value);assert m,fieldname
            original=m[1]
            direct=summed('abs_'+abbr) if city else '0'
            mod=summed('mod_'+abbr)+'+'+summed('mod_all')
            v=f'int(({original}+({direct})*memory.workforce*memory.taxPercent/1000000)*(100+{mod})/100)'
            value=value[:m.start()]+fieldname+'='+v+', '+nextfield+'='+value[m.end():]
        m=re.search(r'foodProduced=int\((.*?)\), foodConsumed=',value);assert m
        food=summed('food') if city else '0'
        v=f'int(({m[1]}+({food})*memory.workforce*memory.farmPercent/100000)*(100+{summed("foodmod")})/100)'
        value=value[:m.start()]+'foodProduced='+v+', foodConsumed='+value[m.end():]
        if city:value=value.replace('upkeep=4,','upkeep=4+int(('+summed('upkeep')+')/10),',1)
        return value
    cap=json.loads((root/'research/s04_primary_buildings.json').read_text())['chains']['city']
    capacity=curve([v['slot_points']//2 for v in cap])
    occupancy='+'.join('select(memory.district_'+k+'>0,1,0)' for k in names)
    rows=[]
    for rid,v in sorted(cat.items()):
        if v['kind']=='gate_pass':continue
        city=v['kind']=='city'
        f=staging/'Campaign'/f'{rid}.ini';s=f.read_text()
        q=section(s,'action_queueUpgrade');c=section(s,'action_cancelUpgrade')
        s=replace_section(s,'action_queueUpgrade',edit(q,'setUnitMemory',field(q,'setUnitMemory')+', districtProject=0'))
        g=field(c,'requireConditional')+' and memory.districtProject == 0'
        s=replace_section(s,'action_cancelUpgrade',edit(edit(c,'isActive',g),'requireConditional',g))
        snap=section(s,'hiddenAction_economySnapshot') if '[hiddenAction_economySnapshot]' in s else snapshot
        val=field(snap,'setUnitMemory')
        source="globalSearchForFirstUnit(withTag='tw3k_region_"+v['commandery']+"',relation='own')"
        assignments=[]
        for k in names:
            read='memory.district_'+k if city else f"select({source}==nullUnit,0,{source}.readUnitMemory('district_{k}',type='float'))"
            assignments.append('snap_'+k+'='+read)
        snap='[hiddenAction_economySnapshot]\nsetUnitMemory: '+', '.join(assignments)+', '+val+'\n'
        s=replace_section(s,'hiddenAction_economySnapshot',snap) if '[hiddenAction_economySnapshot]' in s else s+'\n'+snap
        ca=section(s,'hiddenAction_economyCalculate') if '[hiddenAction_economyCalculate]' in s else calc
        ca='[hiddenAction_economyCalculate]\nsetUnitMemory: '+calculation(field(ca,'setUnitMemory'),city)+'\n'
        s=replace_section(s,'hiddenAction_economyCalculate',ca) if '[hiddenAction_economyCalculate]' in s else s+'\n'+ca
        if city:
            tag='tw3k_build_'+rid
            # Reuse all original planning, ready and revision guards; replace only pricing and tier eligibility.
            original=field(q,'requireConditional')
            cut=original.index(' and memory.development < ')
            planning=original[:cut]
            assert 'memory.pending == 0' in planning
            prices=[]
            for i,(k,d) in enumerate(kinds.items(),1):
                chain=d['chain'];mem='memory.district_'+k
                costs=[(x['raw_cost']+9)//10 for x in chain]+[0]
                times=[x['turns'] for x in chain]+[0]
                req=[x['city_tier'] for x in chain]+[99]
                tech=[int(bool(x['technologies'] or x['resource_requirement'])) for x in chain]+[1]
                price=expr(costs,mem);duration=expr(times,mem)
                prices.append(price)
                allowed=planning+f' and {mem} < 5 and memory.development >= {expr(req,mem)} and {expr(tech,mem)} == 0 and ({mem} > 0 or ({occupancy}) < {capacity}) and self.resource(type="tw3k_treasury") >= {price} and numberOfUnitsInTeam(withTag="{tag}") == 0'
                # RW native action icons are static; select exactly one tier-specific action.
                for tier in range(1,6):
                    visibility=f'{mem} == {tier-1}'
                    action_id=f'district_{k}' if tier==1 else f'district_{k}_{tier}'
                    icon=f'secondary_building_{k}_{tier}.png'
                    tier_allowed=allowed+' and '+visibility
                    s+=f'\n[action_{action_id}]\npos: {20+i}\ntext: {d["label"]} %{{{mem}}} -> %{{{mem}+1}} | %{{{price}}} gold | %{{{duration}}} turns\niconImage: {icon}\nisVisible: if {visibility}\nisActive: {tier_allowed}\nrequireConditional: {tier_allowed}\nbuildSpeed: 0s\nallowMultipleInQueue: false\nai_isDisabled: true\naddResourcesWithLogic: tw3k_treasury=-({price})\nsetUnitMemory: pending=1, pendingRevision=memory.applied+1, buildRemaining={duration}, buildCost={price}, districtProject={i}\ntemporarilyAddTags: tw3k_order_reserved,{tag}\n'
                s+=f'\n[action_district_{k}_max]\npos: {20+i}\ntext: {d["label"]} 5/5\niconImage: secondary_building_{k}_5.png\nisVisible: if {mem} == 5\nisActive: false\nrequireConditional: false\ndisplayType: infoOnly\n'
                complete=field(post,'autoTrigger')+f' and memory.pending == 1 and memory.pendingRevision == memory.applied+1 and memory.buildRemaining == 1 and memory.districtProject == {i}'
                s+=f'\n[hiddenAction_finishDistrict_{k}]\nautoTrigger: {complete}\nsetUnitMemory: {mem.split(".")[1]}={mem}+1, pending=0, pendingRevision=0, buildRemaining=0, buildCost=0, districtProject=0\ntemporarilyRemoveTags: tw3k_order_reserved,{tag}\n'
            refund='0'
            for i,price in reversed(list(enumerate(prices,1))):refund=f'select(memory.districtProject=={i},{price},{refund})'
            # Keep project ID until a subsequent queue overwrites it, so the
            # refund expression is stable regardless of native action ordering.
            cancel=field(c,'requireConditional')+' and memory.districtProject > 0'
            s+=f'\n[action_cancelDistrict]\ntext: Cancel secondary construction\nisActive: {cancel}\nrequireConditional: {cancel}\nbuildSpeed: 0s\nallowMultipleInQueue: false\nai_isDisabled: true\naddResourcesWithLogic: tw3k_treasury={refund}\nsetUnitMemory: pending=0, pendingRevision=0, buildRemaining=0, buildCost=0\ntemporarilyRemoveTags: tw3k_order_reserved,{tag}\n'
            old=section(s,'action_slotCapacity')
            s=replace_section(s,'action_slotCapacity',edit(old,'text','Secondary slots %{'+occupancy+'}/%{'+capacity+'}'))
            rows.append(rid)
        f.write_text(s)
    p.write_text(base)
    assert len(rows)==73
    (out/'sandbox8_district_effects.json').write_text(json.dumps(effects,indent=2)+'\n')
    (out/'sandbox8_district_inputs.tsv').write_text(''.join(k+'\t'+str(i)+'\t'+','.join(map(str,[(v['raw_cost']+9)//10,v['turns'],v['city_tier'],int(bool(v['technologies'] or v['resource_requirement']))]+[effects[k][n][i] for n in ['abs_a','abs_i','abs_c','mod_a','mod_i','mod_c','mod_all','food','foodmod','upkeep']]))+'\n' for k,d in kinds.items() for i,v in enumerate(d['chain'],1)))
    print('S04_SECONDARY_CATALOG_PASS',len(kinds),'chains',len(rows),'cities')
