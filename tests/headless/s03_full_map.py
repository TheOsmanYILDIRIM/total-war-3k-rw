"""Compose the verified S03 economy with the pinned S02 full-map assets.
All changes are made in a disposable checkout. Neither source branch is mutated.
"""
import argparse,json,re,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser()
ap.add_argument('--s02',type=Path,required=True)
ap.add_argument('--output',type=Path,required=True)
a=ap.parse_args();s02=a.s02.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def sections(s):
    return {m.group(1):m.group(0) for m in re.finditer(r'(?ms)^\[([^\]\n]+)\].*?(?=^\[|\Z)',s)}
economy=(ROOT/'Campaign/capital.template').read_text()
visual=(s02/'Campaign/capital.template').read_text()
decals='\n'.join(v for k,v in sections(visual).items() if k.startswith('decal_'))
assert len(sections(decals))>50 and 'decal_settlementPhysical10_wei' in decals
# Existing visual UI shows the faction-wide native resource, not stale local funds.
decals=decals.replace('memory.treasury',"self.resource(type='tw3k_treasury')")
economy=replace(economy,'@memory development: float','@memory development: float\n@memory settlementwei: float')
economy=replace(economy,sections(economy)['decal_settlementBadge'],decals+'\n')
economy=replace(economy,'Commandery-wide scope depends on S02.','Applies to this commandery and all its resource settlements.')
(s02/'Campaign/capital.template').write_text(economy)
(s02/'Campaign/faction.ini').write_text((ROOT/'Campaign/faction.ini').read_text())
# The capital is the single tax policy owner. Children copy its policy once
# per turn, before the native calculation; there is no per-frame map scan.
cat=json.loads((s02/'research/settlement_types_v47.json').read_text())['settlements']
# July 15/23 2019 Assembly Kit, commit ec51ef441d6645b0e3fff499dee4e0f19ebda477.
# building_levels 226165c6ea5adbec51bc2cc3e59d2a59a988c1b6; building_effects_junction c34231ca3a3932c0b0e513ea6636c9b7ac042c0b.
# Raw columns: peasantry, industry, commerce, silk, spice, food, upkeep.
# Grain/pine fallback; iron artisans/tools industry default branches.
SOURCE_PROFILES = {"farms":[[0,0,0,0,0,2,20],[0,0,0,0,0,4,40],[0,0,0,0,0,6,60],[0,0,0,0,0,8,90],[0,0,0,0,0,10,110]],"livestock":[[60,0,0,0,0,1,0],[80,0,0,0,0,2,0],[100,0,0,0,0,3,0],[120,0,0,0,0,4,0],[140,0,0,0,0,5,0]],"horses":[[0,0,0,0,0,0,10],[0,0,0,0,0,0,20],[0,0,0,0,0,0,30],[0,0,0,0,0,0,30],[0,0,0,0,0,0,40]],"fish":[[0,0,0,0,0,2,20],[0,0,0,0,0,4,40],[0,0,0,0,0,5,50],[0,0,0,0,0,6,60],[0,0,0,0,0,8,80]],"trade_port":[[0,0,80,0,0,0,0],[0,0,110,0,0,0,0],[0,0,140,0,0,0,0],[0,0,170,0,0,0,0],[0,0,200,0,0,0,0]],"iron":[[0,100,0,0,0,0,0],[0,200,0,0,0,0,0],[0,300,0,0,0,0,0],[0,400,0,0,0,0,0],[0,500,0,0,0,0,0]],"copper":[[0,100,0,0,0,0,0],[0,200,0,0,0,0,0],[0,300,0,0,0,0,0],[0,400,0,0,0,0,0],[0,500,0,0,0,0,0]],"lumber":[[40,0,0,0,0,0,0],[70,0,0,0,0,0,0],[100,0,0,0,0,0,0],[130,0,0,0,0,0,0],[160,0,0,0,0,0,0]],"spice":[[0,0,0,0,75,0,0],[0,0,0,0,125,0,0],[0,0,0,0,175,0,0],[0,0,0,0,225,0,0],[0,0,0,0,250,0,0]],"tools":[[0,100,0,0,0,0,0],[0,200,0,0,0,0,0],[0,300,0,0,0,0,0],[0,400,0,0,0,0,0],[0,500,0,0,0,0,0]],"jade":[[0,50,50,0,0,0,0],[0,100,80,0,0,0,0],[0,150,110,0,0,0,0],[0,200,140,0,0,0,0],[0,250,170,0,0,0,0]],"craftsmen_armour":[[0,0,0,0,0,0,20],[0,0,0,0,0,0,60],[0,0,0,0,0,0,100]],"tea":[[0,0,70,0,0,0,0],[0,0,100,0,0,0,0],[0,0,130,0,0,0,0],[0,0,160,0,0,0,0],[0,0,200,0,0,0,0]],"salt":[[0,100,0,0,0,0,0],[0,200,0,0,0,0,0],[0,300,0,0,0,0,0],[0,400,0,0,0,0,0],[0,550,0,0,0,0,0]],"silk":[[0,0,0,75,0,0,0],[0,0,0,125,0,0,0],[0,0,0,175,0,0,0],[0,0,0,225,0,0,0],[0,0,0,250,0,0,0]],"temple":[[0,0,0,0,0,0,0]],"craftsmen_weapon":[[0,0,0,0,0,0,20],[0,0,0,0,0,0,60],[0,0,0,0,0,0,100]],"craftsmen_mounts":[[0,0,0,0,0,0,20],[0,0,0,0,0,0,60],[0,0,0,0,0,0,100]]}
assert set(SOURCE_PROFILES)=={v['kind'] for v in cat.values()}-{'city','gate_pass'}
# Transitional subsistence retained until pooled food. Money /10, food unscaled.
# Silk/spice grouped with commerce pending trade. Development 0 = source tier 1.
def curve(values):
    expr=str(values[-1])
    for i in range(len(values)-2,-1,-1):
        expr=f'select(memory.development<{i+1},{values[i]},{expr})'
    return expr
calc=sections(economy)['hiddenAction_economyCalculate']
calc_value=re.search(r'(?m)^setUnitMemory: (.*)$',calc).group(1)
def specialized(kind):
    p=SOURCE_PROFILES[kind]
    a,i,c,food,upkeep=[curve(v) for v in ([r[0] for r in p],[r[1] for r in p],[sum(r[2:5]) for r in p],[r[5] for r in p],[r[6] for r in p])]
    v=calc_value
    v=replace(v,'5*memory.workforce*memory.taxPercent/100000',f'(50+{a})*memory.workforce*memory.taxPercent/1000000')
    v=replace(v,'3*memory.workforce*memory.taxPercent/100000',f'(30+{i})*memory.workforce*memory.taxPercent/1000000')
    v=replace(v,'(4+2*memory.development)*memory.workforce*memory.taxPercent/100000',f'(40+20*memory.development+{c})*memory.workforce*memory.taxPercent/1000000')
    v=replace(v,'upkeep=4,',f'upkeep=4+int({upkeep}/10),')
    v=replace(v,'memory.foodProductionBase*memory.workforce*memory.farmPercent/100000',f'(memory.foodProductionBase+{food})*memory.workforce*memory.farmPercent/100000')
    return v
snap=sections(economy)['hiddenAction_economySnapshot']
snap_value=re.search(r'(?m)^setUnitMemory: (.*)$',snap).group(1)
for k,v in cat.items():
    if v['kind']=='gate_pass':continue
    p=s02/'Campaign'/f'{k}.ini'
    s=p.read_text().replace('Campaign economy: S02 pilot','Campaign economy: S03 pilot')
    if v['kind']!='city':
        parent=v['commandery']
        assert cat[parent]['kind']=='city'
        expr=f"globalSearchForFirstUnit(withTag='tw3k_region_{parent}',relation='own').readUnitMemory('taxExempt',type='float')"
        s+=f'\n[hiddenAction_economySnapshot]\nsetUnitMemory: taxExempt={expr}, {snap_value}\n'
        s+=f'\n[hiddenAction_economyCalculate]\nsetUnitMemory: {specialized(v["kind"])}\n'
        s+='\n[action_toggleTaxExempt]\nisVisible: false\nisActive: false\nrequireConditional: false\n'
    p.write_text(s)
subprocess.run([sys.executable,str(s02/'research/s02_campaign.py'),'--output',str(out)],check=True)
mod=out/'Three_Kingdoms_S02.rwmod'
target=out/'Three_Kingdoms_S03.rwmod'
with zipfile.ZipFile(mod) as src,zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for n in src.namelist():
        data=src.read(n)
        if n=='mod-info.txt':data=data.replace(b'3K S02 Technical Scenario',b'3K S03 Integrated Scenario')
        z.writestr(n,data)
with zipfile.ZipFile(target) as z:assert z.testzip() is None
mod.unlink()
manifest=json.loads((out/'s02_manifest.json').read_text())
assert manifest['settlements']==192 and manifest['capital_count']==73
(out/'s03-source-profiles.json').write_text(json.dumps(dict(commit='ec51ef441d6645b0e3fff499dee4e0f19ebda477',columns=['peasantry','industry','commerce','silk','spice','food','upkeep'],profiles=SOURCE_PROFILES),indent=2))
(out/'s03-source-profiles.tsv').write_text(''.join(k+chr(9)+v['kind']+chr(9)+','.join(str(n) for row in SOURCE_PROFILES.get(v['kind'],[[0]*7]) for n in row)+chr(10) for k,v in cat.items() if v['kind']!='gate_pass'))
# Independent turn observations use the genuine native action engine. Add
# read-only observation fields to the extracted test copy, not shipping INIs.
probe=(s02/'research/S02CampaignProbe.java').read_text().replace('S02CampaignProbe','S03FullMapProbe').replace('3K S02 Technical Scenario','3K S03 Integrated Scenario')
start=probe.index('        float original=value(city,"development");')
stop=probe.index('\n      }\n      System.exit(0);',start)
probe=probe[:start]+'''        // Select a real commandery with at least one county.
        Map<String,List<Spawn>> groups=new LinkedHashMap<>();
        for(Spawn s:spec)if(!s.tag.equals("-"))groups.computeIfAbsent(s.tag,k->new ArrayList<>()).add(s);
        var group=groups.values().stream().filter(g->g.size()>1&&g.get(0).team==0).findFirst().orElseThrow();
        Spawn parent=group.stream().filter(s->s.tag.equals("tw3k_commandery_"+s.id)).findFirst().orElseThrow();
        city=found.get(parent.id);float original=value(city,"development");
        action(city,"toggleTaxExempt");check(value(city,"taxExempt")==1,"capital exemption");
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==100&&value(b,"auditTreasury")==100,"initial shared treasury");
        action(city,"queueUpgrade");check(value(city,"pending")==1,"reserve");
        action(city,"cancelUpgrade");action(city,"cancelUpgrade");
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==100,"refund exactly once");
        action(city,"queueUpgrade");action(city,"queueUpgrade");
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==90,"shared reservation once");
        long[] balance={90,100};StringBuilder report=new StringBuilder("turn,team,treasury,foodBalance,netIncome\\\\n");
        // Independent integer reference: never derives expected income or food
        // from the native calculated fields. Keep state for every settlement.
        Map<String,int[]> model=new LinkedHashMap<>();
        for(Spawn s:spec)if(!s.tag.equals("-"))model.put(s.id,new int[]{1000,20,60,60,0,0,0});
        int[] taxes={80,90,100,110,120},farms={50,75,100,125,150},orders={15,6,0,-6,-15};
        Map<String,int[]> profiles=new HashMap<>();
        Map<String,String> kinds=new HashMap<>();
        for(String line:Files.readAllLines(out.resolve("s03-source-profiles.tsv"))){
          String[] parts=line.split(String.valueOf((char)9));
          profiles.put(parts[0],Arrays.stream(parts[2].split(",")).mapToInt(Integer::parseInt).toArray());
          kinds.put(parts[0],parts[1]);
        }
        check(profiles.size()==192&&new HashSet<>(kinds.values()).size()==19,"source profile coverage");
        Set<String> upgrades=new HashSet<>();
        long[] expectedTreasury={90,100};
        Random shuffle=new Random(330192);
        int comparisons=0;
        for(int t=1;t<=20;t++){
          // Remove exemption after 10 turns: verify recovery and no stale county policy.
          if(t==11){action(city,"toggleTaxExempt");check(value(city,"taxExempt")==0,"remove exemption");}
          boolean exemptionOn=t<=10;
          Collections.shuffle(all,shuffle);
          if(t==3){
            Set<String> covered=new HashSet<>();
            for(Spawn s:spec)if(!s.tag.equals("-")&&!kinds.get(s.id).equals("city")&&covered.add(kinds.get(s.id))){
              CustomUnit u=found.get(s.id);action(u,"queueUpgrade");
              check(value(u,"pending")==1,"specialized upgrade "+s.id);
              upgrades.add(s.id);balance[s.team]-=10;expectedTreasury[s.team]-=10;
            }
            check(covered.size()==18,"upgrade type coverage");
          }
          // Exercise each native tax level in opposing order.
          String[] policies={"taxMinimal","taxLow","taxNormal","taxHigh","taxExtortionate"};
          int ta=(t-1)%5,tb=4-ta;
          action(a,policies[ta]);action(b,policies[tb]);
          check(value(a,"taxLevel")==ta+1&&value(b,"taxLevel")==tb+1,"tax action");
          action(a,"endTurn");for(int i=0;i<5;i++)round(all);
          check(value(ctrl,"turn")==t-1&&value(ctrl,"phase")==0,"ready barrier");
          action(a,policies[(ta+1)%5]);check(value(a,"taxLevel")==ta+1,"locked tax");
          action(city,"cancelUpgrade");action(city,"toggleTaxExempt");
          check(value(city,"taxExempt")== (exemptionOn?1:0),"locked exemption");
          if(t==1)check(value(city,"pending")==1,"locked upgrade");
          action(b,"endTurn");
          for(int i=0;i<40;i++)round(all);
          check(value(ctrl,"turn")==t&&value(ctrl,"phase")==0,"turn "+t);
          long[] net={0,0},food={0,0};
          for(Spawn s:spec){
            if(s.tag.equals("-"))continue;
            CustomUnit c=found.get(s.id);
            check(value(c,"applied")==t&&value(c,"econStage")==0,"ACK "+s.id);
            boolean exempt=exemptionOn&&s.tag.equals(parent.tag);
            check(value(c,"taxExempt")== (exempt?1:0),"commandery scope "+s.id);
            check(value(c,"appliedTaxLevel")== (s.team==0?ta+1:tb+1),"tax snapshot "+s.id);
            if(exempt)check(value(c,"taxPercent")==0&&value(c,"foodProduced")==0&&value(c,"netIncome")==-value(c,"upkeep"),"exemption flows "+s.id);
            check(value(c,"population")>=0&&value(c,"population")<=value(c,"populationCapacity"),"population cap");
            check(value(c,"food")>=0&&value(c,"food")<=value(c,"foodCapacity"),"food cap");
            check(value(c,"publicOrder")>=-100&&value(c,"publicOrder")<=100,"order cap");
            int[] m=model.get(s.id);
            int policy=s.team==0?ta:tb;
            int tax=exempt?0:taxes[policy],farm=exempt?0:farms[policy],order=exempt?25:orders[policy];
            int workers=Math.min(m[0],1000),dev=m[4]+((t==1&&s.id.equals(parent.id))||(t==3&&upgrades.contains(s.id))?1:0);
            int[] profile=profiles.get(s.id);
            int offset=7*Math.min(dev,profile.length/7-1);
            int agr=(50+profile[offset])*workers*tax/1000000;
            int ind=(30+profile[offset+1])*workers*tax/1000000;
            int com=(40+20*dev+profile[offset+2]+profile[offset+3]+profile[offset+4])*workers*tax/1000000;
            int upkeep=4+profile[offset+6]/10,gross=agr+ind+com,cor=gross/10,expense=cor+upkeep;
            int produced=(12+profile[offset+5])*workers*farm/100000,consumed=(m[0]+99)/100;
            int flow=produced-consumed,shortfall=Math.max(0,-(m[1]+flow));
            int pop=Math.max(0,Math.min(1200,m[0]+(shortfall>0?-20:m[0]>0&&m[2]>=25?10:0)));
            int support=Math.max(0,Math.min(100,m[3]+(shortfall>0?-5:m[2]>=50?1:-1)));
            int publicOrder=Math.max(-100,Math.min(100,m[2]+order-1-(shortfall>0?10:0)));
            int stock=Math.max(0,Math.min(100,m[1]+flow));
            String[] fields={"taxPercent","farmPercent","taxOrderEffect","workforce","agriculture","industry","commerce","corruption","upkeep","netIncome","foodProduced","foodConsumed","foodShortfall","foodBalance","population","food","support","publicOrder","development","totalRevenue","totalExpense"};
            int[] expect={tax,farm,order,workers,agr,ind,com,cor,upkeep,gross-expense,produced,consumed,shortfall,flow,pop,stock,support,publicOrder,dev,m[5]+gross,m[6]+expense};
            for(int i=0;i<fields.length;i++){
              check(value(c,fields[i])==expect[i],"oracle "+t+" "+s.id+" "+fields[i]+" actual="+value(c,fields[i])+" expected="+expect[i]);comparisons++;
            }
            model.put(s.id,new int[]{pop,stock,publicOrder,support,dev,m[5]+gross,m[6]+expense});
            expectedTreasury[s.team]+=gross-expense;
            net[s.team]+=(long)value(c,"netIncome");food[s.team]+=(long)value(c,"foodBalance");
          }
          for(int team=0;team<2;team++){
            balance[team]+=net[team];CustomUnit f=team==0?a:b;
            check(value(f,"auditTreasury")==balance[team],"treasury reconciliation "+t+"/"+team+" actual="+value(f,"auditTreasury")+" expected="+balance[team]);
            check(value(f,"auditFood")==food[team],"food reconciliation "+t+"/"+team);
            check(value(f,"auditTreasury")==expectedTreasury[team],"independent faction oracle "+t+"/"+team);
            report.append(t+","+team+","+balance[team]+","+food[team]+","+net[team]+"\\\\n");
          }
          check(value(city,"development")==original+1&&value(city,"pending")==0,"upgrade only once");
          for(int i=0;i<5;i++)round(all);
          check(value(ctrl,"turn")==t&&value(a,"auditTreasury")==balance[0]&&value(b,"auditTreasury")==balance[1],"duplicate post");
        }
        check(comparisons==20*192*21,"oracle coverage");
        System.out.println("S03_ORACLE_PASS "+comparisons+" independent native field comparisons; 18 specialized upgrades; shuffled turn order; exemption recovery");
        Files.writeString(out.resolve("s03-full-map-ledger.csv"),report.toString());
        System.out.println("S03_FULL_MAP_PASS 20 turns, 192 settlement ACKs each, shared treasury, food, five taxes, commandery exemption, locked orders");
'''+probe[stop:]
# Python triple-quoted source above includes escaped Java newline literals.
probe=probe.replace('\\\\n','\\n')
(out/'S03FullMapProbe.java').write_text(probe)
print('S03_COMPOSE_PASS',manifest['settlements'],'settlements')
