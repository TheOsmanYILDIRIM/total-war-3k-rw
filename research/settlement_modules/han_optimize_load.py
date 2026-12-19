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

def optimize(files):
    assert MARK not in files,'already optimized'
    orig=dict(files);stats={**compile_presentation(files),**compile_panel(files),**compile_districts(files),**factor_shared_calls(files)}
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
            if not stats['nested_bundles']:print('Zaten optimize edilmis.');return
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
