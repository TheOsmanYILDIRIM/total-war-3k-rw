"""Compile flat campaign inputs to ordered RW copyFrom templates and small site definitions.
No gameplay changes. Compare every effective config, including section order and asset bytes.
"""
import argparse, collections, hashlib, json, posixpath as P, re, zipfile
from pathlib import Path

PREFIX = 'Campaign/'

def parse(data):
    result={}; section=None
    for line in data.decode('utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith(('#',';')): continue
        if line.startswith('[') and line.endswith(']'):
            section=result.setdefault(line[1:-1],{}); continue
        assert section is not None and ':' in line, line
        key,val=line.split(':',1); section[key.strip()]=val.strip()
    return result

def dump(d,comment=''):
    return ((f'# {comment}\n' if comment else '')+'\n'.join('['+s+']\n'+''.join(f'{k}: {v}\n' for k,v in f.items()) for s,f in d.items())).encode()

def asset_path(n):
    if n.startswith('secondary_building_'):return 'assets/districts/'+n.split('_')[2]+'/'+n
    if n.startswith('faction_'):return 'assets/factions/'+n
    if re.match(r'settlement_(han|farms|horses|fish|livestock)_',n):return 'assets/settlements/'+n.split('_')[1]+'/'+n
    if n.endswith('_roadground.png') or n=='settlement_gate_pass_fixed.png':return 'assets/settlements/gates/'+n
    if n.endswith('_atlas08.png'):return 'assets/settlements/oriented/'+n
    if n.endswith('_fixed.png'):return 'assets/settlements/resources/'+n
    return 'assets/ui/'+n

def kind(d):
    m=re.search(r'tw3k_kind_([a-z_]+)',d['core'].get('tags',''))
    return m[1] if m else None

def config_path(n,d):
    if n.endswith('.template'):return 'templates/base/'+n
    if n.startswith('3k_'):
        k=kind(d); assert k,n
        return ('units/cities/' if k=='city' else 'units/gates/' if k=='gate_pass' else 'units/resources/'+k+'/')+n
    if n.startswith('faction'):return 'units/factions/'+n
    if n.startswith('controller'):return 'units/controllers/'+n
    return 'units/legacy/'+n

def resolve(configs,path):
    out={}
    def merge(p,depth):
        assert depth<=10,(p,depth)
        src=configs[p]
        for sec,fields in src.items():
            target=out.setdefault(sec,{})
            for k,v in fields.items():target.setdefault(k,v)
        for link in reversed(src.get('core',{}).get('copyFrom','').split(',')):
            if not link:continue
            link=link.strip(); q=link[5:] if link.startswith('ROOT:') else P.normpath(P.join(P.dirname(p),link)); merge(q,depth+1)
    merge(path,0)
    globals_={k[8:]:v for f in out.values() for k,v in f.items() if k.startswith('@global ')}
    def expand(v):
        def sub(m):
            key=m[1]
            if '.' in key:
                s,k=key.split('.',1);value=out[s][k]
            else:value=globals_[key]
            assert '${' not in value,('chained static variable',key)
            return value
        return re.sub(r'\$\{([^}]+)\}',sub,v)
    return {s:{k:expand(v) for k,v in f.items() if k!='copyFrom' and not k.startswith('@global ')} for s,f in out.items()}

def factor(rows,out,group):
    # Keep identical local section order; copyFrom appends missing sections in source order.
    # Core metadata stays in the small leaf. Other variable values become named globals.
    paths=list(rows); ds=list(rows.values()); prototype=ds[0]
    template={s:{} for s in prototype}; leaves=[{'core':{}} for _ in ds]
    variables={}; used=set(k[8:] for d in ds for f in d.values() for k in f if k.startswith('@global '))
    cmd=[]
    for d in ds:
        matches=set(re.findall(r'tw3k_build_(3k_[a-z0-9_]+)',str(d)))
        assert len(matches)<=1,matches
        cmd.append(next(iter(matches),'') )
    def var(name,values):
        vector=tuple(values)
        if vector in variables:return '${'+variables[vector]+'}'
        assert all('${' not in v and '\n' not in v for v in values),(name,values[0][:120])
        base='site'+''.join(x.capitalize() for x in re.findall('[A-Za-z0-9]+',name)); n=base;i=2
        while n in used:n=base+str(i);i+=1
        used.add(n);variables[vector]=n
        if len(set(values))==1:template['core']['@global '+n]=values[0]
        else:
            for leaf,v in zip(leaves,values):leaf['core']['@global '+n]=v
        return '${'+n+'}'
    # The base nameplate reads ${decal_settlementName.frame}; RW disallows
    # chained static references. Retain this literal and preceding local
    # sections in each leaf, maintaining the original section order.
    if 'decal_settlementName' in prototype:
        for sec in prototype:
            if sec=='core':continue
            for leaf,d in zip(leaves,ds):leaf[sec]=d[sec].copy()
            if sec=='decal_settlementName':break
    # Preserve common keys, extract only values that really vary.
    for sec,fields in prototype.items():
        if sec!='core' and sec in leaves[0]:
            del template[sec];continue
        for k,v in fields.items():
            values=[d[sec][k] for d in ds]
            if len(set(values))==1:template[sec][k]=v;continue
            if sec=='core':
                for leaf,val in zip(leaves,values):leaf['core'][k]=val
                continue
            normalized=values
            if all(cmd) and (any('tw3k_build_'+c in val for c,val in zip(cmd,values)) or sec=='hiddenAction_economySnapshot'):
                normalized=[val.replace('tw3k_build_'+c,'tw3k_build_@COMMANDERY@').replace('tw3k_region_'+c,"tw3k_region_@COMMANDERY@") for c,val in zip(cmd,values)]
                if len(set(normalized))==1:
                    template[sec][k]=normalized[0].replace('@COMMANDERY@',var('commandery',cmd));continue
            # Keep long common formula outside the site data, only prefix varies.
            if sec=='hiddenAction_foodAllocate' and k=='setUnitMemory':
                chunks=[v.split(', foodImport=',1) for v in values]
                if all(len(c)==2 and c[0].startswith('foodPrefix=') for c in chunks) and len({c[1] for c in chunks})==1:
                    template[sec][k]='foodPrefix='+var('foodPrefix',[c[0][11:] for c in chunks])+', foodImport='+chunks[0][1];continue
            if sec=='hiddenAction_foodCollect' and k=='addResourcesWithLogic':
                matches=[re.search(r'tw3k_food_need_(\d+)=',v) for v in values]
                if all(matches):
                    norm=[re.sub(r'tw3k_food_need_\d+=','tw3k_food_need_@BUCKET@=',v) for v in values]
                    if len(set(norm))==1:
                        template[sec][k]=norm[0].replace('@BUCKET@',var('foodBucket',[m[1] for m in matches]));continue
            if sec=='hiddenAction_init' and k=='setUnitMemory':
                matches=[re.search(r'\bdevelopment=(\d+)\b',v) for v in values]
                if all(matches):
                    norm=[re.sub(r'\bdevelopment=\d+\b','development=@LEVEL@',v) for v in values]
                    if len(set(norm))==1:
                        template[sec][k]=norm[0].replace('@LEVEL@',var('initialLevel',[m[1] for m in matches]));continue
            template[sec][k]=var({'decal_settlementName':'nameFrame','decal_playtestSelection':'selectionScale'}.get(sec,sec+'_'+k),values)
    t='templates/types/'+group+'.template';out[t]=template
    for path,leaf in zip(paths,leaves):
        leaf['core']['copyFrom']='ROOT:'+t
        out[path]=leaf

def split_components(configs):
    # copyFrom is loaded right-to-left. Keep contiguous section order.
    def split(path,category):
        d=configs[path];groups=[];first={}
        for sec,f in d.items():
            label=category(sec)
            if label is None:
                assert not groups,(path,sec);first[sec]=f;continue
            if not groups or groups[-1][0]!=label:groups.append((label,{}))
            groups[-1][1][sec]=f
        links=[];seen=collections.Counter()
        for label,sections in groups:
            seen[label]+=1
            part='templates/'+label+('' if seen[label]==1 else '_'+str(seen[label]))+'.template'
            assert part not in configs,part
            configs[part]=sections;links.append('ROOT:'+part)
        parent=first['core'].get('copyFrom','')
        first['core']['copyFrom']=','.join(([parent] if parent else [])+list(reversed(links)))
        configs[path]=first
    def settlement(sec):
        if sec in ('core','graphics'):return None
        if sec.startswith('decal_'):return 'presentation/settlement'
        return 'mechanics/settlement'
    split('templates/base/capital.template',settlement)
    def city(sec):
        if sec=='core':return None
        m=re.match(r'(?:action_district_|hiddenAction_finishDistrict_)(inn|farm|workshop|support|admin)(?:_|$)',sec)
        if m:return 'districts/'+m[1]
        if sec=='action_cancelDistrict':return 'districts/common'
        if sec=='decal_playtestSelection':return 'presentation/city_selection'
        if sec=='hiddenAction_sandboxMax':return 'sandbox/city_max'
        return 'mechanics/city'
    split('templates/types/city.template',city)

def organize(files):
    old={p:parse(b) for p,b in files.items() if p.endswith(('.ini','.template'))}
    assert all(p.startswith(PREFIX) for p in old)
    moves={p:config_path(P.basename(p),d) for p,d in old.items()}
    moves.update({p:asset_path(P.basename(p)) for p in files if p.endswith('.png')})
    assert len(set(moves.values()))==len(moves)
    new={};groups=collections.defaultdict(dict)
    for p,d in old.items():
        d={s:f.copy() for s,f in d.items()}
        for f in d.values():
            for k,v in list(f.items()):
                if k=='copyFrom':f[k]=','.join('ROOT:'+moves[P.join(P.dirname(p),x.strip())] for x in v.split(','))
                elif v.endswith('.png') and not v.startswith('SHARED:'):
                    f[k]='ROOT:'+moves[P.join(P.dirname(p),v)]
        path=moves[p]
        if P.basename(p).startswith('3k_') or re.match(r'faction_(cao_cao|liu_bei|liu_biao|ma_teng|shi_xie|sun_clan|yi_province|yuan_shao)\.ini$',P.basename(p)):
            group=kind(d) or 'faction_identity'
            shape=tuple((s,tuple(f)) for s,f in d.items())
            groups[(group,shape)][path]=d
        else:new[path]=d
    seen=collections.Counter()
    for (group,shape),rows in groups.items():
        seen[group]+=1
        if len(rows)>1:factor(rows,new,group+('' if seen[group]==1 else '_'+str(seen[group])))
        else:new.update(rows)
    split_components(new)
    # Semantic equality check covers every inherited leaf, not just active map objects.
    # ROOT paths are rewritten to original asset names before comparing.
    inverse={v:k for k,v in moves.items()}; checked=0
    for p in old:
        if not p.endswith('.ini'):continue
        a=resolve(old,p);b=resolve(new,moves[p]);assert list(a)==list(b),(p,'section order',list(a),list(b))
        for sec,f in b.items():
            for k,v in f.items():
                if v.startswith('ROOT:') and v[5:] in inverse and v.endswith('.png'):f[k]=P.basename(inverse[v[5:]])
        assert a==b,(p,'effective config mismatch',[(s,k,v,b.get(s,{}).get(k)) for s,f in a.items() for k,v in f.items() if b.get(s,{}).get(k)!=v][:2])
        checked+=1
    result={moves[p]:b for p,b in files.items() if p.endswith('.png')}
    result.update({p:dump(d,'Shared campaign template' if p.endswith('.template') else 'Campaign unit: inherited rules, local data only') for p,d in new.items()})
    result['mod-info.txt']=files['mod-info.txt']
    before=sum(len(files[p]) for p in old);after=sum(len(b) for p,b in result.items() if p.endswith(('.ini','.template')))
    stats={'units':checked,'templates':sum(p.endswith('.template') for p in result),'before_ini_bytes':before,'after_ini_bytes':after,'reduction_percent':round(100*(1-after/before),2),'assets':sum(p.endswith('.png') for p in result)}
    assert checked==218 and after<before*.15,stats
    return result,stats

NAMES={'normal':'TW3K_V65_Mapless.rwmod','test':'TW3K_V65_TEST_Mapless.rwmod'}
def write_package(path,files):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for p,b in sorted(files.items()):
            item=zipfile.ZipInfo(p,date_time=(2020,1,1,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED;z.writestr(item,b)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None and set(z.namelist())==set(files)
    assert not any(p.endswith('.tmx') for p in files)

def source_files(directory):
    return {p.relative_to(directory).as_posix():p.read_bytes() for p in directory.rglob('*') if p.is_file()}

def overlay_files(normal,test):
    """Store only TEST additions/overrides, never full copies of common rules."""
    delta={}
    assert set(normal)<=set(test)
    for path,data in test.items():
        if normal.get(path)==data:continue
        if path not in normal or not path.endswith(('.ini','.template')):
            delta[path]=data;continue
        old,new=parse(normal[path]),parse(data)
        assert all(sec in new and set(f)<=set(new[sec]) for sec,f in old.items()),path
        patch={}
        for sec,f in new.items():
            for k,v in f.items():
                prior=old.get(sec,{}).get(k)
                if prior==v:continue
                if k=='copyFrom' and prior and v.endswith(','+prior):
                    patch.setdefault(sec,{})['@prependCopyFrom']=v[:-len(prior)-1]
                else:patch.setdefault(sec,{})[k]=v
        delta[path]=dump(patch,'TEST-only additions; merged at packaging time')
    assert apply_overlay(normal,delta)==test
    return delta

def apply_overlay(normal,overlay):
    result=normal.copy()
    for path,data in overlay.items():
        if path not in normal or not path.endswith(('.ini','.template')):
            result[path]=data;continue
        base=parse(normal[path]);patch=parse(data)
        for sec,f in patch.items():
            target=base.setdefault(sec,{})
            for k,v in f.items():
                if k=='@prependCopyFrom':
                    assert 'copyFrom' in target,path
                    target['copyFrom']=v+','+target['copyFrom']
                elif k=='@insertCopyFromBefore':
                    insert,before=v.split('|',1);links=target['copyFrom'].split(',');assert before in links and insert not in links,path
                    links.insert(links.index(before),insert);target['copyFrom']=','.join(links)
                else:target[k]=v
        result[path]=dump(base,'Shared campaign template' if path.endswith('.template') else 'Campaign unit: inherited rules, local data only')
    return result

def validate_source(files):
    configs={p:parse(b) for p,b in files.items() if p.endswith(('.ini','.template'))}
    names=set()
    for path in configs:
        if not path.endswith('.ini'):continue
        effective=resolve(configs,path)
        name=effective['core']['name'];assert name not in names,name;names.add(name)
        for f in effective.values():
            for k,v in f.items():
                if v.startswith('ROOT:') and v.endswith('.png'):assert v[5:] in files,(path,v)
    assert len(names) in (218,226,227),len(names)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('directory',type=Path);ap.add_argument('--pack-source',type=Path);ap.add_argument('--no-load-optimize',action='store_true',help='Produce reference package for load benchmark');a=ap.parse_args()
    a.directory.mkdir(parents=True,exist_ok=True);stats={};versions={}
    if a.pack_source:
        normal=source_files(a.pack_source/'mod');overlay=source_files(a.pack_source/'test-overlay')
        assert normal and overlay and not any(p.endswith('.png') for p in overlay)
        versions={'normal':normal,'test':apply_overlay(normal,overlay)}
    else:
        for mode,n in NAMES.items():
            p=a.directory/n
            with zipfile.ZipFile(p) as z:assert z.testzip() is None;data={n:z.read(n) for n in z.namelist() if not n.endswith('/')}
            versions[mode],stats[mode]=organize(data)
        source=a.directory/'source'
        for sub,version in [('mod',versions['normal']),('test-overlay',overlay_files(versions['normal'],versions['test']))]:
            for path,b in version.items():
                dest=source/sub/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
    for mode,version in versions.items():
        # Preserve canonical source; compile only the distributed package.
        if a.pack_source and not a.no_load_optimize and b'@global hanPhaseSeconds:' in version.get('templates/presentation/settlement.template',b''):
            from settlement_modules.han_optimize_load import optimize, MARK
            if MARK not in version:stats.setdefault(mode,{})['load_compiler']=optimize(version)
        validate_source(version)
        p=a.directory/NAMES[mode];write_package(p,version)
        stats.setdefault(mode,{})['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
        print('MOD_LAYOUT_PASS',mode,stats[mode])
    (a.directory/'layout_report.json').write_text(json.dumps(stats,indent=2)+'\n')
if __name__=='__main__':main()
