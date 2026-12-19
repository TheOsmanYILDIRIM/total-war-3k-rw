#!/usr/bin/env python3
"""Conservative, offline campaign load compiler. No texture or economy changes.
Canonical source stays templated; package output specializes stable type tags,
merges equivalent digit decals and routes panel events by the sending slot.
"""
import argparse, copy, hashlib, json, os, re, shutil, tempfile, zipfile
from pathlib import Path

PRESENT='templates/presentation/settlement.template'
PANEL='templates/ui/city_panel.template'
CARD='templates/ui/slot_card.template'
KINDS=('inn','farm','workshop','support','admin')
SITE=re.compile(r'^units/(cities/|resources/).+\.ini$')
MARK='templates/presentation/settlement_compiled_city.template'

def parse(b):
    d={};section=None
    for raw in b.decode('utf-8-sig').splitlines():
        l=raw.strip()
        if not l or l.startswith(('#',';')):continue
        if l.startswith('[') and l.endswith(']'):
            section=l[1:-1];assert section not in d,section;d[section]={};continue
        k,v=l.split(':',1);assert section is not None and k.strip() not in d[section],l
        d[section][k.strip()]=v.strip()
    return d

def dump(d):
    return ('# Compiled campaign config; generated from shared source\n'+'\n'.join('['+s+']\n'+''.join(f'{k}: {v}\n' for k,v in fields.items()) for s,fields in d.items())).encode()

def select_parts(s,i):
    # i points to the first argument of select(. Preserve nested calls and quotes.
    depth=1; quote=None; start=i; parts=[]; j=i
    while j<len(s):
        c=s[j]
        if quote:
            if c=='\\':j+=2;continue
            if c==quote:quote=None
        elif c in "\"'":quote=c
        elif c=='(':depth+=1
        elif c==')':
            depth-=1
            if depth==0:
                parts.append(s[start:j]);assert len(parts)==3,(s[i:j],parts);return parts,j+1
        elif c==',' and depth==1:
            parts.append(s[start:j]);start=j+1
        j+=1
    raise ValueError('unbalanced select')

def bool_literal(s):
    s=s.strip()
    if re.fullmatch(r'(?:true|false|and|or|not|[()\s])+',s):
        return bool(eval(s.replace('true','True').replace('false','False'),{'__builtins__':{}},{}))
    return None

def fold(s,condition):
    i=0;out=[]
    while True:
        n=s.find('select(',i)
        if n<0:out.append(s[i:]);break
        out.append(s[i:n]);parts,j=select_parts(s,n+7)
        args=[fold(x,condition) for x in parts]
        yes=condition(args[0]);out.append(args[1 if yes else 2].strip() if yes is not None else 'select('+','.join(args)+')');i=j
    return ''.join(out)

def digit_compact(d):
    out={};count=0
    for name,sec in d.items():
        m=re.fullmatch(r'decal_settlementDigit(population|food|treasury)_(\d)_(\d)',name)
        if not m:out[name]=sec;continue
        stat=m[1]
        if (m[2],m[3])!=('1','0'):continue
        val='self.resource(type=\'tw3k_treasury\')' if stat=='treasury' else 'memory.'+stat
        for j in range(5):
            samples=[d[f'decal_settlementDigit{stat}_{n}_{j}'] for n in range(j+1,6)]
            base=samples[0].copy()
            for n,x in zip(range(j+1,6),samples):
                assert {k:v for k,v in x.items() if k not in ('frame','isVisible')}=={k:v for k,v in base.items() if k not in ('frame','isVisible')}
                assert x['frame']==f'int({val} / {10**(n-j-1)}) % 10',x['frame']
                assert x['isVisible']==f'if memory.initialized == 1 and {val} >= {0 if n==1 else 10**(n-1)} and {val} < {10**n}',x['isVisible']
            divisor=str(10**(4-j))
            for n in range(4,j,-1):divisor=f'select({val} < {10**n}, {10**(n-j-1)}, {divisor})'
            base['isVisible']=f'if memory.initialized == 1 and {val} >= {0 if j==0 else 10**j} and {val} < 100000'
            base['frame']=f'int({val} / {divisor}) % 10'
            out[f'decal_settlementDigit{stat}_compact_{j}']=base;count+=1
        # Exactly the same left-aligned positions, digits and visibility ranges.
    assert count==15
    return out

def compile_presentation(files):
    d=parse(files[PRESENT]); compact=digit_compact(d)
    assert len(d)-len(compact)==30
    sites={};legacy=[]
    for n,b in files.items():
        if not n.endswith('.ini'):continue
        if SITE.fullmatch(n):
            leaf=parse(b);m=re.search(r'(?:^|,)tw3k_kind_([a-z_]+)(?:,|$)',leaf['core']['tags']);assert m,n
            sites[n]=m[1]
        elif n.startswith('units/legacy/'):
            leaf=parse(b)
            if 'ROOT:templates/base/capital.template' in leaf['core'].get('copyFrom',''):legacy.append(n)
    assert len(sites)==192 and len(legacy)==3
    # The only mutable tags in campaign code are state tags, never site-kind tags.
    for n,b in files.items():
        if n.endswith(('.ini','.template')):
            assert not re.search(rb'(?m)^temporarily(?:Add|Remove)Tags:.*tw3k_(?:kind_|side_)',b),n
    files[PRESENT]=dump({'core':d['core']})
    kind_counts={}
    def variant(kind):
        q={}
        for name,sec in compact.items():
            if name=='core':continue
            if kind!='legacy':
                if name.startswith('decal_settlementPhysical') and kind!='city':continue
                if name.startswith('decal_resource_'):
                    if not (name.startswith('decal_resource_'+kind+'_')):continue
            v=sec.copy()
            if kind!='legacy':
                # Stable kind tests in select branches can be evaluated at build time.
                # Keep all visibility and gameplay guards unchanged.
                for k in ('xOffsetAbsolute','yOffsetAbsolute','imageScale','frame'):
                    if k not in v:continue
                    val=v[k]
                    val=re.sub(r"self\.tags\(includes='tw3k_(kind_[a-z_]+|side_[ab])'\)",lambda m:'true' if m[1]=='kind_'+kind else 'false',val)
                    v[k]=fold(val,bool_literal)
            q[name]=v
        return q
    for kind in sorted(set(sites.values())|{'legacy'}):
        p=f'templates/presentation/settlement_compiled_{kind}.template'
        assert p not in files
        q=variant(kind);files[p]=dump(q);kind_counts[kind]=len(q)
    for path,kind in list(sites.items())+[(n,'legacy') for n in legacy]:
        leaf=parse(files[path]);links=leaf['core']['copyFrom'];assert 'templates/presentation/settlement_compiled_' not in links
        leaf['core']['copyFrom']='ROOT:templates/presentation/settlement_compiled_'+kind+'.template,'+links
        files[path]=dump(leaf)
    return {'sites':len(sites),'original_decals':len(d)-1,'compiled_decals_by_kind':kind_counts,'digits_before':45,'digits_after':15}

def compile_panel(files):
    d=parse(files[PANEL]);card=parse(files[CARD])
    slot="eventSource.readUnitMemory('uiSlotIndex',type='float')"
    assert 'hiddenAction_hanSlotIdentity' not in card
    card['core']['@memory uiSlotIndex']='float'
    card['hiddenAction_hanSlotIdentity']={'autoTriggerOnEvent':'created','setUnitMemory':'uiSlotIndex=${slotIndex}'}
    for n in range(1,7):
        leaf=parse(files[f'units/ui/slot_{n}.ini'])['core']
        assert leaf['@global slotIndex']==str(n) and leaf['tags']==f'tw3k_ui_card,tw3k_ui_slot_{n}'
    out={};removed=0
    for name,sec in d.items():
        m=re.fullmatch(r'hiddenAction_slot([1-6])_(build|upgrade|demolish)_([a-z]+)',name)
        if not m:out[name]=sec;continue
        idx,op,kind=m.groups()
        if idx!='1':continue
        assert kind in KINDS
        def normalized(x,n):
            x=x.copy();x['autoTriggerOnEvent']=x['autoTriggerOnEvent'].replace(f"_{n}')","_SLOT')")
            x['requireConditional']=x['requireConditional'].replace(f"tw3k_ui_slot_{n}'", "tw3k_ui_slot_SLOT'")
            if op=='build':
                x['requireConditional']=x['requireConditional'].replace(f'>= {n} and (memory.districtSlot_', '>= SLOT and (memory.districtSlot_')
                x['requireConditional']=re.sub(r'(memory\.districtSlot_[a-z]+ != )'+str(n)+r'\b',r'\g<1>SLOT',x['requireConditional'])
                assert x['setUnitMemory']==f'uiRequestedSlot={n}';x['setUnitMemory']='uiRequestedSlot=SLOT'
            else:x['requireConditional']=x['requireConditional'].replace(f'memory.districtSlot_{kind} == {n}',f'memory.districtSlot_{kind} == SLOT')
            return x
        proto=normalized(sec,1)
        for n in range(2,7):assert normalized(d[f'hiddenAction_slot{n}_{op}_{kind}'],n)==proto,(op,kind,n)
        new=proto.copy();new['autoTriggerOnEvent']=new['autoTriggerOnEvent'].replace('_SLOT','')
        new['requireConditional']=new['requireConditional'].replace("eventSource.tags(includes='tw3k_ui_slot_SLOT')",f'({slot} >= 1 and {slot} <= 6)').replace('SLOT',slot)
        if op=='build':new['setUnitMemory']=new['setUnitMemory'].replace('SLOT',slot)
        out[f'hiddenAction_sharedSlot_{op}_{kind}']=new
        key=f'action_{op}_{kind}';assert card[key]['sendMessageWithTags']==f'tw3k_ui_{op}_{kind}_${{slotIndex}}'
        card[key]['sendMessageWithTags']=f'tw3k_ui_{op}_{kind}';removed+=5
    assert removed==75
    files[PANEL]=dump(out);files[CARD]=dump(card)
    return {'handlers_before':90,'handlers_after':15}

def compile_districts(files):
    changes=0
    for kind in KINDS:
        p=f'templates/districts/{kind}.template';d=parse(files[p]);before=copy.deepcopy(d)
        for name,sec in d.items():
            m=re.fullmatch('action_district_'+kind+r'(?:_([2-5]))?',name)
            if not m:continue
            level=int(m[1] or 1)-1;var='memory.district_'+kind
            guard=f'{var} == {level}'
            if guard not in sec.get('requireConditional','') or guard not in sec.get('isActive','') or sec.get('isVisible')!='if '+guard:continue
            def cond(s):
                m=re.fullmatch(re.escape(var)+r'\s*(<|<=|>|>=|==|!=)\s*(\d+)',s.strip())
                if not m:return None
                v=int(m[2]);return {'<':level<v,'<=':level<=v,'>':level>v,'>=':level>=v,'==':level==v,'!=':level!=v}[m[1]]
            for key in ('text','isActive','requireConditional','addResourcesWithLogic','setUnitMemory'):
                if key not in sec:continue
                old=sec[key];new=fold(old,cond);sec[key]=new;changes+=old!=new
            assert guard in sec['isActive'] and guard in sec['requireConditional']
        files[p]=dump(d)
    assert changes>50,changes
    return {'district_fields_folded':changes}

NESTED_PREFIX='templates/types/compiled_bundle_'

def factor_shared_calls(files):
    """Group repeated *ordered* ROOT include lists; preserve effective key order.
    No inlining or new runtime unit types. Verify every unit, not just changed leaves.
    """
    import posixpath
    from collections import defaultdict
    configs={n:parse(b) for n,b in files.items() if n.endswith(('.ini','.template'))}
    def resolve_raw(table,path):
        out={};maxdepth=0
        def visit(n,stack):
            nonlocal maxdepth
            assert n in table and n not in stack,(n,stack)
            depth=len(stack);maxdepth=max(maxdepth,depth);assert depth<=10,(n,depth)
            d=table[n]
            for sec,values in d.items():
                dest=out.setdefault(sec,{})
                for k,v in values.items():
                    if k!='copyFrom':dest.setdefault(k,v)
            for link in reversed(d.get('core',{}).get('copyFrom','').split(',')):
                if not link.strip():continue
                link=link.strip()
                q=link[5:] if link.startswith('ROOT:') else posixpath.normpath(posixpath.join(posixpath.dirname(n),link))
                visit(q,stack+(n,))
        visit(path,())
        return tuple((s,tuple(v.items())) for s,v in out.items()),maxdepth
    units=[n for n in configs if n.endswith('.ini')]
    before={n:resolve_raw(configs,n) for n in units}
    groups=defaultdict(list)
    for n,d in configs.items():
        # Only move absolute includes on concrete leaves. Controller and UI files remain byte-identical.
        if not (SITE.fullmatch(n) or n.startswith('units/legacy/')):continue
        links=tuple(x.strip() for x in d.get('core',{}).get('copyFrom','').split(',') if x.strip())
        if len(links)>1 and all(x.startswith('ROOT:templates/') for x in links):groups[links].append(n)
    changed=0;bundles=0;direct_before=0;direct_after=0
    for links,paths in sorted(groups.items()):
        if len(paths)<2:continue
        kind=re.fullmatch(r'ROOT:templates/presentation/settlement_compiled_([a-z_]+)\.template',links[0])
        if not kind:continue
        name=NESTED_PREFIX+kind[1]+'.template'
        assert name not in files,name
        configs[name]={'core':{'copyFrom':','.join(links)}};files[name]=dump(configs[name]);bundles+=1
        for n in paths:
            configs[n]['core']['copyFrom']='ROOT:'+name
            files[n]=dump(configs[n]);changed+=1;direct_before+=len(links);direct_after+=1
    after={n:resolve_raw(configs,n) for n in units}
    for n in units:assert before[n][0]==after[n][0],('effective config or order changed',n)
    return {'nested_bundles':bundles,'nested_leaves':changed,'leaf_calls_before':direct_before,'leaf_calls_after':direct_after,'effective_units_verified':len(units),'max_depth_before':max(x[1] for x in before.values()),'max_depth_after':max(x[1] for x in after.values())}

# Runtime compiler: prepare faction policy once per turn, one region lookup,
# one active-turn dispatcher per settlement. Keep original stage order.
RUNTIME_MARK='templates/mechanics/han_runtime_marker.template'
GUARD="memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget2 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 1 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and self.customTarget2.readUnitMemory('ready',type='float') == 1 and self.customTarget2.readUnitMemory('readyRevision',type='float') == memory.applied+1"
COUNT="numberOfUnitsInTeam(withTag='tw3k_city')"
CORR=f'min(80,max(0,select({COUNT}<=15,{COUNT}-5,select({COUNT}<=45,2*{COUNT}-20,select({COUNT}<=50,{COUNT}+25,{COUNT}/2+50)))))'
POLICY={
 'taxPercent':('hanTaxPercent',0,'select(memory.appliedTaxLevel==1,80,select(memory.appliedTaxLevel==2,90,select(memory.appliedTaxLevel==4,110,select(memory.appliedTaxLevel==5,120,100))))'),
 'farmPercent':('hanFarmPercent',0,'select(memory.appliedTaxLevel==1,50,select(memory.appliedTaxLevel==2,75,select(memory.appliedTaxLevel==4,125,select(memory.appliedTaxLevel==5,150,100))))'),
 'taxOrderEffect':('hanTaxOrder',25,'select(memory.appliedTaxLevel==1,15,select(memory.appliedTaxLevel==2,6,select(memory.appliedTaxLevel==4,-6,select(memory.appliedTaxLevel==5,-15,0))))')}

def runtime_compile(files):
    import posixpath
    from collections import defaultdict
    assert MARK in files and RUNTIME_MARK not in files
    orig=dict(files)
    cfg={n:parse(b) for n,b in files.items() if n.endswith(('.ini','.template'))}
    def effective(n):
        out={}
        def visit(p,stack):
            assert p not in stack and len(stack)<=10,p
            d=cfg[p]
            for sec,fields in d.items():
                for k,v in fields.items():out.setdefault(sec,{}).setdefault(k,v)
            for link in reversed(d.get('core',{}).get('copyFrom','').split(',')):
                if link.strip():
                    link=link.strip();visit(link[5:] if link.startswith('ROOT:') else posixpath.normpath(posixpath.join(posixpath.dirname(p),link)),stack+(p,))
        visit(n,());return out
    # Collect exact inherited order BEFORE removing triggers. Each group preserves
    # stage order, including the distinct capital/resource order and legacy pilot.
    groups=defaultdict(list)
    for n in cfg:
        if not n.endswith('.ini') or not (SITE.fullmatch(n) or n.startswith('units/legacy/')):continue
        d=effective(n)
        seq=tuple(s for s,f in d.items() if f.get('autoTrigger','').startswith('if '+GUARD+' and '))
        if seq:groups[seq].append(n)
    assert sorted(map(len,groups.values()))==[3,73,119],[(len(v),k) for k,v in groups.items()]
    # Central faction policy is stamped for this exact turn, after phase 1.
    faction='units/factions/faction.ini';f=cfg[faction]
    assert 'hiddenAction_hanPolicySnapshot' not in f
    for key in ['hanPolicyRevision','hanTerritoryCount','hanTaxPercent','hanFarmPercent','hanTaxOrder','hanCorruption']:
        f['core']['@memory '+key]='float'
    f['hiddenAction_hanPolicySnapshot']={
        'autoTrigger':"if memory.ready == 1 and memory.hanPolicyRevision != memory.readyRevision and self.customTarget1 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 1 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and memory.readyRevision == memory.applied+1",
        'setUnitMemory':'hanTerritoryCount='+COUNT+', '+', '.join(name+'='+expr.replace('memory.appliedTaxLevel','memory.taxLevel') for name,_,expr in POLICY.values())+', hanCorruption='+CORR.replace(COUNT,'memory.hanTerritoryCount')+', hanPolicyRevision=memory.readyRevision'}
    # The ready command can prepare the same shared snapshot immediately. The
    # phase-1 auto trigger remains a fallback for older saves already ready.
    f['hiddenAction_hanPolicySnapshot']['requireConditional']='if memory.ready == 1 and memory.hanPolicyRevision != memory.readyRevision'
    ready_actions=0
    for sec,fields in f.items():
        if fields.get('setUnitMemory')=='ready=1, readyRevision=memory.applied+1':
            assert sec in ('action_endTurn','hiddenAction_sandboxReady'),sec
            assert 'alsoTriggerAction' not in fields,sec
            fields['alsoTriggerAction']='hanPolicySnapshot';ready_actions+=1
    assert ready_actions in (1,2),ready_actions
    # Unit references are resolved once per economy snapshot (not permanent,
    # so changed ownership / absent capitals behave exactly as before).
    base=cfg['templates/base/capital.template'];base['core']['@memory hanRegionCapital']='unit'
    snapshot_count=0;corruption_count=0;lookup_count=0;trigger_defs=0
    for n,d in cfg.items():
        if not n.startswith('templates/'):continue
        for sec,fields in d.items():
            cond=fields.get('autoTrigger','')
            if cond.startswith('if '+GUARD+' and '):
                assert 'requireConditional' not in fields,(n,sec)
                # A post action can increment applied during the same dispatch.
                # Recheck revision before each subaction; other shared predicates
                # cannot change during a single synchronous action chain.
                suffix=cond[len('if '+GUARD+' and '):]
                fields.pop('autoTrigger');fields['requireConditional']="if self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and "+suffix
                trigger_defs+=1
            if sec=='hiddenAction_economySnapshot' and 'setUnitMemory' in fields:
                v=fields['setUnitMemory']
                needle="globalSearchForFirstUnit(withTag='tw3k_region_${siteCommandery}',relation='own')"
                if needle in v:
                    assert v.count(needle)==13,(n,v.count(needle))
                    v='hanRegionCapital='+needle+', '+v.replace(needle,'memory.hanRegionCapital');lookup_count+=1
                for key,(name,exempt,expr) in POLICY.items():
                    old=f'{key}=select(memory.taxExempt==1,{exempt},{expr})'
                    assert v.count(old)==1,(n,key)
                    v=v.replace(old,f"{key}=select(memory.taxExempt==1,{exempt},self.customTarget2.readUnitMemory('{name}',type='float'))")
                fields['setUnitMemory']=v;snapshot_count+=1
            if sec=='hiddenAction_economyCalculate' and 'setUnitMemory' in fields:
                v=fields['setUnitMemory']
                if CORR in v:
                    assert v.count(CORR)==1
                    fields['setUnitMemory']=v.replace(CORR,"self.customTarget2.readUnitMemory('hanCorruption',type='float')");corruption_count+=1
    # Trade uses the same faction-owned coefficient. Settlement pilot's original
    # fixed 10% corruption is intentionally not changed.
    trade=f['hiddenAction_foodPlan']['setUnitMemory']
    assert trade.count(CORR)==1
    f['hiddenAction_foodPlan']['setUnitMemory']=trade.replace(CORR,'memory.hanCorruption')
    # Each group uses one dispatcher; attach through existing concrete type
    # template or compiled bundle. Keep all unit IDs and no extra unit spawns.
    groups_report={};total_before=0
    for seq,paths in groups.items():
        label='city' if len(paths)==73 else 'resources' if len(paths)==119 else 'legacy'
        actions=','.join(x[len('hiddenAction_'):] for x in seq)
        new=f'templates/mechanics/han_turn_{label}.template'
        cfg[new]={'hiddenAction_hanTurnDispatch':{
            'autoTrigger':"if "+GUARD+" and self.customTarget2.readUnitMemory('hanPolicyRevision',type='float') == memory.applied+1 and (memory.econStage != 4 or self.customTarget2.readUnitMemory('foodRevision',type='float') == memory.applied+1)",
            'alsoTriggerAction':actions}}
        attached=set()
        for path in paths:
            d=cfg[path];links=d['core']['copyFrom']
            if links.startswith('ROOT:'+NESTED_PREFIX) and ',' not in links:
                target=links[5:]
                if target in attached:continue
                attached.add(target);d=cfg[target];links=d['core']['copyFrom']
            d['core']['copyFrom']='ROOT:'+new+','+links
        total_before+=len(seq)*len(paths);groups_report[label]={'units':len(paths),'old_turn_triggers':len(seq),'new_turn_triggers':1}
    fixed=0
    for name,fields in cfg[CARD].items():
        m=re.fullmatch(r'action_build_([a-z]+)',name)
        if not m:continue
        key=m[1];var=f"parent.readUnitMemory('district_{key}',type='float')"
        assert all(var+' == 0' in fields[k] for k in ('isVisible','isActive','requireConditional')),(name,fields)
        def cond(q):
            hit=re.fullmatch(re.escape(var)+r'\s*(<|<=|>|>=|==|!=)\s*(\d+)',q.strip())
            if not hit:return None
            v=int(hit[2]);return {'<':0<v,'<=':0<=v,'>':0>v,'>=':0>=v,'==':0==v,'!=':0!=v}[hit[1]]
        for k in ('text','isActive','requireConditional','isVisible'):
            old=fields[k];fields[k]=fold(old,cond);fixed+=old!=fields[k]
    assert fixed>=5,fixed
    cfg[RUNTIME_MARK]={'core':{}}
    # Verify dispatcher presence and absence of old automatic turn triggers.
    for seq,paths in groups.items():
        for path in paths:
            d=effective(path)
            assert 'autoTrigger' in d['hiddenAction_hanTurnDispatch']
            assert all('autoTrigger' not in d[s] and 'requireConditional' in d[s] for s in seq),path
    assert lookup_count==16 and corruption_count==17 and snapshot_count==18,(lookup_count,corruption_count,snapshot_count)
    for n,d in cfg.items():
        # Preserve unchanged canonical INIs and exact bytes for Android repair.
        if n not in orig or d!=parse(orig[n]):files[n]=dump(d)
    assert all(files[n]==v for n,v in orig.items() if not n.endswith(('.ini','.template')) or n.startswith('units/controllers/'))
    return {'runtime_groups':groups_report,'idle_turn_checks_before':total_before,'idle_turn_checks_after':sum(map(len,groups.values())),'region_lookup_templates':lookup_count,'region_lookups_per_snapshot_before':13,'region_lookups_per_snapshot_after':1,'faction_policy_snapshots_per_turn':8,'automatic_trigger_defs_removed':trigger_defs,'fixed_slot_fields_folded':fixed}



# No runtime table or per-frame cache: skip irrelevant prefix scans; preserve
# the original ordered proportional allocation for the partial-supply case.
FOOD_FAST_MARK='templates/mechanics/han_food_fast_marker.template'

def food_fast_compile(files):
    assert RUNTIME_MARK in files and FOOD_FAST_MARK not in files
    orig=dict(files);pairs=0;sites=0;fields=0;inline=0;macros=0
    # RW numeric unit context returns 0 for a missing unit; search once rather
    # than search to test null and again to read the exact same unit.
    pattern=re.compile(r"select\((globalSearchForFirstUnit\(withTag='tw3k_region_[a-zA-Z0-9_]+',relation='own'\))==nullUnit,0,\1\.readUnitMemory\('foodNeed',type='float'\)\)")
    def simplify(v,name):
        q,n=pattern.subn(r"\1.readUnitMemory('foodNeed',type='float')",v)
        assert q.count('globalSearchForFirstUnit(')==v.count('globalSearchForFirstUnit(')-n,name
        return q,n
    ration="self.customTarget2.readUnitMemory('foodRation',type='float')"
    need="self.customTarget2.readUnitMemory('foodNeedSnapshot',type='float')"
    def guarded(v):
        return 'select(memory.foodNeed == 0 or '+ration+' == 0 or ('+ration+' == '+need+' and '+need+' <= 4096),0,'+v+')'
    for name,b in orig.items():
        if not SITE.fullmatch(name):continue
        d=parse(b);v=d['core'].get('@global siteFoodprefix')
        if v is not None:
            q,n=simplify(v,name)
            if n:
                d['core']['@global siteFoodprefix']=q;files[name]=dump(d)
            macros+=1
        else:
            # Singleton types (e.g. temple) retain their literal allocation
            # rather than a factored siteFoodprefix macro.
            sec=d['hiddenAction_foodAllocate']
            v=sec['setUnitMemory']
            assert v.startswith('foodPrefix=') and ', foodImport=' in v,name
            p,tail=v[len('foodPrefix='):].split(', foodImport=',1)
            assert '${' not in p,name
            q,n=simplify(p,name)
            sec['setUnitMemory']='foodPrefix='+guarded(q)+', foodImport='+tail
            files[name]=dump(d);inline+=1
        pairs+=n;sites+=1
    # Keep exact old arithmetic when ration is partial. Zero need or zero
    # ration produces zero import regardless of prefix. With full supply
    # and total <=4096, nonnegative integer needs/prefixes imply both
    # integer products <= 2**24, so binary32 multiplication and quotient
    # are exact. No rounding/order change for the current campaign domain.
    ration="self.customTarget2.readUnitMemory('foodRation',type='float')"
    need="self.customTarget2.readUnitMemory('foodNeedSnapshot',type='float')"
    for name,b in orig.items():
        if not name.startswith('templates/') or not name.endswith('.template'):continue
        d=parse(b)
        for section,sec in d.items():
            if section!='hiddenAction_foodAllocate' or 'setUnitMemory' not in sec:continue
            v=sec['setUnitMemory']
            if not v.startswith('foodPrefix=${siteFoodprefix}, '):continue
            prefix=guarded('${siteFoodprefix}')
            sec['setUnitMemory']=v.replace('foodPrefix=${siteFoodprefix}, ','foodPrefix='+prefix+', ',1)
            files[name]=dump(d);fields+=1
    # Prefix is scratch state, not a persisted gameplay output used elsewhere.
    for name,b in files.items():
        if not name.endswith(('.ini','.template')):continue
        for section,sec in parse(b).items():
            if section=='hiddenAction_foodAllocate':continue
            assert all('memory.foodPrefix' not in v and "readUnitMemory('foodPrefix'" not in v for v in sec.values()),(name,section)
    assert sites==192 and macros+inline==sites and inline>0 and pairs>500 and fields==17,(sites,pairs,fields,macros,inline)
    files[FOOD_FAST_MARK]=dump({'core':{}})
    assert all(files[n]==v for n,v in orig.items() if not n.endswith(('.ini','.template')) or n.startswith('units/controllers/'))
    return {'food_prefix_sites':sites,'redundant_food_searches_removed':pairs,'fast_allocate_templates':fields,'inline_allocate_sites':inline,'extra_runtime_memory':0}


def optimize(files):
    assert MARK not in files,'already optimized'
    orig=dict(files);stats={**compile_presentation(files),**compile_panel(files),**compile_districts(files),**factor_shared_calls(files),**runtime_compile(files),**food_fast_compile(files)}
    assert all(files[n]==b for n,b in orig.items() if not n.endswith(('.ini','.template')))
    assert all(files[n]==b for n,b in orig.items() if n.startswith('units/controllers/'))
    stats['changed_files']=sum(files.get(n)!=b for n,b in orig.items());stats['new_files']=len(set(files)-set(orig));return stats

def sha(b):return hashlib.sha256(b).hexdigest()
TARGET=Path('/storage/emulated/0/Rusted warfare mods/units/downloadfile.rwmod')
def patch(target):
    # Verify the recognized canonical layout before touching a user's archive.
    with zipfile.ZipFile(target) as z:
        assert len(z.namelist())==len(set(z.namelist())) and z.testzip() is None,'invalid ZIP'
        orig={i.filename:z.read(i) for i in z.infolist() if not i.is_dir()}
        files=dict(orig)
        if MARK in orig:
            stats=factor_shared_calls(files)
            if RUNTIME_MARK not in files:stats.update(runtime_compile(files))
            if FOOD_FAST_MARK not in files:stats.update(food_fast_compile(files))
            elif not stats['nested_bundles']:print('Zaten optimize edilmis.');return
        else:stats=optimize(files)
        fd,tmpname=tempfile.mkstemp(prefix='.han-load-',suffix='.tmp',dir=target.parent);os.close(fd);tmp=Path(tmpname)
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
                out.comment=z.comment
                for info in z.infolist():
                    if info.is_dir():out.writestr(info,b'');continue
                    out.writestr(info,files[info.filename])
                for n in sorted(set(files)-set(orig)):out.writestr(n,files[n])
            with zipfile.ZipFile(tmp) as out:
                assert out.testzip() is None and {n:out.read(n) for n in out.namelist() if not n.endswith('/')}==files
            backupdir=Path.home()/'.han-mod-backups';backupdir.mkdir(exist_ok=True)
            digest=sha(target.read_bytes());backup=backupdir/(target.name+'.'+digest[:16]+'.bak')
            if not backup.exists():shutil.copy2(target,backup)
            assert sha(backup.read_bytes())==digest
            with zipfile.ZipFile(target) as chk:assert {n:chk.read(n) for n in chk.namelist() if not n.endswith('/')}==orig
            os.replace(tmp,target)
            print('BASARILI:',json.dumps(stats,ensure_ascii=False));print('Yedek:',backup)
        finally:tmp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('target',type=Path,nargs='?',default=TARGET);a=p.parse_args();patch(a.target)
if __name__=='__main__':
    try:main()
    except Exception as e:raise SystemExit('HATA: '+str(e))
