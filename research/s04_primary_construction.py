"""Source-backed primary construction for the optional S04 sandbox package.
Secondary building placement, repairs and demolition are not implemented here.
"""
import json,re
from pathlib import Path

def section(text,name):
    matches=list(re.finditer(r'(?ms)^\['+re.escape(name)+r'\][^\n]*\n.*?(?=^\[|\Z)',text))
    assert len(matches)==1,(name,len(matches))
    return matches[0].group(0)

def field(text,key):
    match=re.search(r'(?m)^'+re.escape(key)+r': (.*)$',text)
    assert match,key
    return match.group(1)

def edit(text,key,value):
    result,n=re.subn(r'(?m)^'+re.escape(key)+r': .*$',lambda m:key+': '+value,text)
    assert n==1,(key,n)
    return result

def replace_section(text,name,value):
    return text.replace(section(text,name),value.rstrip()+'\n\n',1)

def curve(values):
    v=str(values[-1])
    for i in range(len(values)-2,-1,-1):
        v=f'select(memory.development<{i+1},{values[i]},{v})'
    return v

def apply_s04(root,staging,starts,cat,out):
    data=json.loads((root/'research/s04_primary_buildings.json').read_text())
    chains=data['chains']
    assert data['rules']['secondary_slot_points_per_slot']==2
    assert data['rules']['simultaneous_projects_per_commandery']==1
    p=staging/'Campaign/capital.template'
    base=p.read_text()
    core=section(base,'core')
    core=core.replace('@memory pending: float','@memory pending: float\n@memory buildRemaining: float\n@memory buildCost: float')
    base=replace_section(base,'core',core)
    queue=section(base,'action_queueUpgrade')
    cancel=section(base,'action_cancelUpgrade')
    apply=section(base,'hiddenAction_applyUpgrade')
    guard=field(apply,'autoTrigger')
    assert field(apply,'setUnitMemory')=='econStage=1, pending=0, pendingRevision=0, development=memory.development+1'
    # Generic progress and completion actions. Every owned settlement gets a
    # unique commandery reservation tag on queue, cancel and completion.
    progress=edit(apply,'autoTrigger',guard+' and memory.buildRemaining > 1')
    progress=edit(progress,'setUnitMemory','econStage=1, pendingRevision=memory.applied+2, buildRemaining=memory.buildRemaining-1')
    progress=re.sub(r'(?m)^temporarilyRemoveTags: .*\n','',progress)
    complete=edit(apply,'autoTrigger',guard+' and memory.buildRemaining == 1')
    complete=edit(complete,'setUnitMemory','econStage=1, pending=0, pendingRevision=0, development=memory.development+1, buildRemaining=0, buildCost=0')
    base=replace_section(base,'hiddenAction_applyUpgrade',complete+progress.replace('[hiddenAction_applyUpgrade]','[hiddenAction_progressConstruction]',1))
    # The generic unit is never in this scenario. Fail closed on missing per-site config.
    for name in ('action_queueUpgrade','action_cancelUpgrade'):
        old=section(base,name)
        new=edit(edit(old,'isActive','false'),'requireConditional','false')
        # Remove legacy fixed debit/refund from inherited actions, not just their guards.
        new,n=re.subn(r'(?m)^addResources: .*\n','',new)
        assert n==1,(name,n)
        base=replace_section(base,name,new)
    p.write_text(base)
    rows=[]
    for rid,v in sorted(cat.items()):
        if v['kind']=='gate_pass':continue
        kind=v['kind'];chain=chains[kind];start=starts[rid]['development']
        assert 0<=start<len(chain),(rid,start,len(chain))
        # Values index the CURRENT runtime tier and refer to its next tier.
        targets=chain[1:]+[chain[-1]]
        costs=[(x['raw_cost']+9)//10 for x in targets]
        turns=[x['turns'] for x in targets]
        tech=[int(bool(x['technologies'] or x['resource_requirement'])) for x in targets]
        maxlevel=len(chain)-1
        tag='tw3k_build_'+v['commandery']
        allowed=f'memory.development < {maxlevel} and {curve(tech)} == 0'
        cost,duration=curve(costs),curve(turns)
        q=queue
        g=field(q,'requireConditional').replace("memory.development < 10 and self.resource(type='tw3k_treasury') >= 10",f"{allowed} and self.resource(type='tw3k_treasury') >= {cost} and numberOfUnitsInTeam(withTag='{tag}') == 0")
        assert g!=field(q,'requireConditional')
        q=edit(edit(q,'isActive',g),'requireConditional',g)
        q=edit(q,'text','Upgrade %{memory.development+1} | %{'+cost+'} gold | %{'+duration+'} turns')
        q=edit(q,'setUnitMemory','pending=1, pendingRevision=memory.applied+1, buildRemaining='+duration+', buildCost='+cost)
        q=edit(q,'temporarilyAddTags','tw3k_order_reserved,'+tag)
        q=q.replace('addResources: tw3k_treasury=-10','addResourcesWithLogic: tw3k_treasury=-('+cost+')')
        assert 'tw3k_treasury=-10' not in q
        q+='\n'
        c=edit(cancel,'setUnitMemory','pending=0, pendingRevision=0, buildRemaining=0, buildCost=0')
        c=edit(c,'temporarilyRemoveTags','tw3k_order_reserved,'+tag)
        # Tier remains unchanged until completion, so this exactly refunds the
        # snapshotted price, independent of action execution order.
        c=c.replace('addResources: tw3k_treasury=10','addResourcesWithLogic: tw3k_treasury='+cost)
        f=staging/'Campaign'/f'{rid}.ini'
        s=f.read_text()
        s=replace_section(s,'action_queueUpgrade',q) if '[action_queueUpgrade]' in s else s+'\n'+q
        assert '[action_cancelUpgrade]' not in s and '[hiddenAction_applyUpgrade]' not in s
        s+='\n'+c+'\n[hiddenAction_applyUpgrade]\ntemporarilyRemoveTags: tw3k_order_reserved,'+tag+'\n'
        s+='\n[action_constructionStatus]\npos: 11\ntext: Construction %{memory.buildRemaining} turns | Reserved %{memory.buildCost}\ndisplayType: infoOnly\n'
        # Exact source unlock points, converted to capacity. Occupancy is not
        # yet tracked; never describe capacity as available/empty slots.
        slots=[x['slot_points']//2 for x in chain]
        if kind=='city':
            s+='\n[action_slotCapacity]\npos: 12\ntext: Secondary slot capacity %{'+curve(slots)+'}\ndisplayType: infoOnly\n'
        s=s.replace('Campaign economy: S03 pilot','Campaign economy: S04 primary construction')
        f.write_text(s)
        rows.append((rid,kind,start,maxlevel,','.join(map(str,costs)),','.join(map(str,turns)),','.join(map(str,tech)),','.join(map(str,slots)),v['commandery']))
    assert len(rows)==192
    (out/'sandbox8_construction.tsv').write_text(''.join('\t'.join(map(str,r))+'\n' for r in rows))
    print('S04_PRIMARY_CATALOG_PASS',len(chains),'chains',len(rows),'sites; 1 project per commandery; source-derived slot capacity')
