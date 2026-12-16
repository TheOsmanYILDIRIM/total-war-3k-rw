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
        long[] expectedTreasury={90,100};
        Random shuffle=new Random(330192);
        int comparisons=0;
        for(int t=1;t<=20;t++){
          // Remove exemption after 10 turns: verify recovery and no stale county policy.
          if(t==11){action(city,"toggleTaxExempt");check(value(city,"taxExempt")==0,"remove exemption");}
          boolean exemptionOn=t<=10;
          Collections.shuffle(all,shuffle);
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
            if(exempt)check(value(c,"taxPercent")==0&&value(c,"foodProduced")==0&&value(c,"netIncome")==-4,"exemption flows "+s.id);
            check(value(c,"population")>=0&&value(c,"population")<=value(c,"populationCapacity"),"population cap");
            check(value(c,"food")>=0&&value(c,"food")<=value(c,"foodCapacity"),"food cap");
            check(value(c,"publicOrder")>=-100&&value(c,"publicOrder")<=100,"order cap");
            int[] m=model.get(s.id);
            int policy=s.team==0?ta:tb;
            int tax=exempt?0:taxes[policy],farm=exempt?0:farms[policy],order=exempt?25:orders[policy];
            int workers=Math.min(m[0],1000),dev=m[4]+(t==1&&s.id.equals(parent.id)?1:0);
            int agr=5*workers*tax/100000,ind=3*workers*tax/100000,com=(4+2*dev)*workers*tax/100000;
            int gross=agr+ind+com,cor=gross/10,expense=cor+4;
            int produced=12*workers*farm/100000,consumed=(m[0]+99)/100;
            int flow=produced-consumed,shortfall=Math.max(0,-(m[1]+flow));
            int pop=Math.max(0,Math.min(1200,m[0]+(shortfall>0?-20:m[0]>0&&m[2]>=25?10:0)));
            int support=Math.max(0,Math.min(100,m[3]+(shortfall>0?-5:m[2]>=50?1:-1)));
            int publicOrder=Math.max(-100,Math.min(100,m[2]+order-1-(shortfall>0?10:0)));
            int stock=Math.max(0,Math.min(100,m[1]+flow));
            String[] fields={"taxPercent","farmPercent","taxOrderEffect","workforce","agriculture","industry","commerce","corruption","upkeep","netIncome","foodProduced","foodConsumed","foodShortfall","foodBalance","population","food","support","publicOrder","development","totalRevenue","totalExpense"};
            int[] expect={tax,farm,order,workers,agr,ind,com,cor,4,gross-expense,produced,consumed,shortfall,flow,pop,stock,support,publicOrder,dev,m[5]+gross,m[6]+expense};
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
        System.out.println("S03_ORACLE_PASS "+comparisons+" independent native field comparisons; shuffled turn order; exemption recovery");
        Files.writeString(out.resolve("s03-full-map-ledger.csv"),report.toString());
        System.out.println("S03_FULL_MAP_PASS 20 turns, 192 settlement ACKs each, shared treasury, food, five taxes, commandery exemption, locked orders");
'''+probe[stop:]
# Python triple-quoted source above includes escaped Java newline literals.
probe=probe.replace('\\\\n','\\n')
(out/'S03FullMapProbe.java').write_text(probe)
print('S03_COMPOSE_PASS',manifest['settlements'],'settlements')
