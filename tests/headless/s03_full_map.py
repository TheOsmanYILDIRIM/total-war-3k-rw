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
# Direct silk/spice income remains in base commerce; faction bonus paid separately.
# July 23 2019 effect scope own_factionwide_silk/spice, exact tier percentages.
TRADE_MODIFIERS=[15,25,40,50,65]
# Development 0 = source tier 1.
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
def trade_fields(kind):
    p=SOURCE_PROFILES.get(kind,[[0]*7])
    silk=curve([r[3] for r in p])
    spice=curve([r[4] for r in p])
    return ', tradeSilk=int('+silk+'*memory.workforce*memory.taxPercent/100000), tradeSpice=int('+spice+'*memory.workforce*memory.taxPercent/100000), tradeSilkMod='+curve(TRADE_MODIFIERS if kind=='silk' else [0])+', tradeSpiceMod='+curve(TRADE_MODIFIERS if kind=='spice' else [0])
TRADE_KEYS=['tw3k_trade_silk','tw3k_trade_spice','tw3k_trade_silkmod','tw3k_trade_spicemod','tw3k_trade_gdp']
TRADE_COLLECT=', '+', '.join(k+'=memory.'+v for k,v in zip(TRADE_KEYS,['tradeSilk','tradeSpice','tradeSilkMod','tradeSpiceMod','tradeGDP']))
# Food transfer: exact faction-wide allocation using prefix differences.
# 24 counters (8 sites each), plus at most 7 fixed-ID reads per settlement.
# Stable lexical site order, not native trigger or creation order.
named=sorted(k for k,v in cat.items() if v['kind']!='gate_pass')
assert len(named)==192
groups=[named[i:i+8] for i in range(0,len(named),8)]
group_resources=[f'tw3k_food_need_{i}' for i in range(len(groups))]
def resource(name):
    return f"self.resource(type='{name}')"
def split_food(value):
    pre,post=value.split(', population=',1)
    post='population='+post
    pre+=', tradeGDP=memory.agriculture+memory.industry+memory.commerce, foodNeed=memory.foodShortfall, foodExport=max(0,(memory.food+memory.foodProduced)-memory.foodConsumed), foodImport=0, econStage=3'
    # After exporting all positive local stock, any import is consumed immediately.
    # Food is held centrally, so there is no residual local stock or hidden overflow.
    post=re.sub(r', food=.*?, econStage=', ', food=0, econStage=',post)
    post=replace(post,'econStage=3','econStage=5')
    return pre,post
guard=re.search(r'(?m)^autoTrigger: (.*)$',calc).group(1)
def stage(n):return replace(guard,'memory.econStage == 2',f'memory.econStage == {n}')
_,finish=split_food(calc_value)
def allocation(prefix):
    n="self.customTarget2.readUnitMemory('foodNeedSnapshot',type='float')"
    a="self.customTarget2.readUnitMemory('foodRation',type='float')"
    # Clamp denominator to one even on zero-demand turns.
    return f'foodPrefix={prefix}, foodImport=int((memory.foodPrefix+memory.foodNeed)*{a}/max(1,{n}))-int(memory.foodPrefix*{a}/max(1,{n})), foodShortfall=memory.foodNeed-memory.foodImport, '+finish
economy=replace(economy,'@memory settlementwei: float','@memory settlementwei: float\n@memory foodNeed: float\n@memory foodExport: float\n@memory foodImport: float\n@memory foodPrefix: float')
economy=replace(economy,'@memory foodPrefix: float','@memory foodPrefix: float\n@memory tradeGDP: float\n@memory tradeSilk: float\n@memory tradeSpice: float\n@memory tradeSilkMod: float\n@memory tradeSpiceMod: float')
economy=replace(economy,calc_value,split_food(calc_value)[0]+trade_fields('city'))
post=sections(economy)['hiddenAction_economyPost']
economy=replace(economy,post,post.replace('memory.econStage == 3','memory.econStage == 5').replace('tw3k_food_balance=memory.foodDelta','tw3k_food_balance=memory.foodDelta, tw3k_food_pool=-memory.foodImport').replace('temporarilyAddTags: tw3k_city_ack','temporarilyAddTags: tw3k_city_ack\ntemporarilyRemoveTags: tw3k_food_prepared'))
economy+='\n[hiddenAction_foodCollect]\nautoTrigger: '+stage(3)+'\naddResourcesWithLogic: tw3k_food_pool=memory.foodExport, tw3k_food_need=memory.foodNeed, '+group_resources[0]+'=memory.foodNeed'+TRADE_COLLECT+'\nsetUnitMemory: econStage=4\ntemporarilyAddTags: tw3k_food_prepared\n'
economy+="\n[hiddenAction_foodAllocate]\nautoTrigger: "+stage(4)+" and self.customTarget2.readUnitMemory('foodRevision',type='float') == memory.applied+1\nsetUnitMemory: "+allocation('0')+'\n'
economy+='\n[action_foodTransfer]\npos: 10\ntext: Food imported %{memory.foodImport} | Exported %{memory.foodExport}\ndescription: Last completed turn; all unused food enters the faction reserve before allocation.\ndisplayType: infoOnly\n'
(s02/'Campaign/capital.template').write_text(economy)
faction=(ROOT/'Campaign/faction.ini').read_text()
faction=replace(faction,'@memory taxLevel: float','@memory taxLevel: float\n@memory foodRevision: float\n@memory foodClosedRevision: float\n@memory foodNeedSnapshot: float\n@memory foodRation: float\n@memory foodSupplySnapshot: float\n@memory foodPoolEnd: float\n@memory foodOverflow: float')
reset=['tw3k_food_need']+group_resources+TRADE_KEYS
faction=replace(faction,'setUnitMemory: ready=1, readyRevision=memory.applied+1','setUnitMemory: ready=1, readyRevision=memory.applied+1\naddResourcesWithLogic: '+', '.join(k+'=-'+resource(k) for k in reset))
ack=sections(faction)['hiddenAction_ack']
ack_guard=re.search(r'(?m)^autoTrigger: (.*)$',ack).group(1)
all_ack="numberOfUnitsInTeam(withTag='tw3k_city_ack') == numberOfUnitsInTeam(withTag='tw3k_city')"
plan_guard=replace(ack_guard,all_ack,"numberOfUnitsInTeam(withTag='tw3k_food_prepared') == numberOfUnitsInTeam(withTag='tw3k_city')")
faction=replace(faction,ack,ack.replace(all_ack,all_ack+' and memory.foodClosedRevision == memory.applied+1 and memory.tradeRevision == memory.applied+1').replace('addResourcesWithLogic: tw3k_treasury=','addResourcesWithLogic: tw3k_food_pool=-memory.foodOverflow, tw3k_treasury='))
faction+='\n[hiddenAction_foodPlan]\nautoTrigger: '+plan_guard+' and memory.foodRevision != memory.applied+1\nsetUnitMemory: foodSupplySnapshot='+resource('tw3k_food_pool')+', foodNeedSnapshot='+resource('tw3k_food_need')+', foodRation=min(memory.foodSupplySnapshot,memory.foodNeedSnapshot), foodRevision=memory.applied+1\n'
cap="100*numberOfUnitsInTeam(withTag='tw3k_city')"
faction+='\n[hiddenAction_foodClose]\nautoTrigger: '+ack_guard+' and memory.foodClosedRevision != memory.applied+1\nsetUnitMemory: foodPoolEnd=min('+resource('tw3k_food_pool')+','+cap+'), foodOverflow=max(0,'+resource('tw3k_food_pool')+'-'+cap+'), foodClosedRevision=memory.applied+1\n'
faction+='\n[global_resource_tw3k_food_pool]\ndisplayName: Faction food reserve\ndisplayNameShort: Food reserve\ndisplayWhenZero: true\n'
for key in reset:faction+='\n[global_resource_'+key+']\ndisplayName: Internal food demand\nhidden: true\n'
faction+='\n[action_foodReserve]\ntext: Food reserve %{self.resource(type="tw3k_food_pool")}\ndescription: Shared faction reserve; all unused local food is pooled, capacity 100 per settlement. Last unmet demand is total demand minus distributed food.\ndisplayType: infoOnly\n'
# Trade is resolved on the same faction barrier as food. Offers are locked once ready.
# Raw source modifiers are additive. Pilot route share = 5% of combined taxable GDP
# (source trade_route_value_combined_gdp_proportion=10, split equally as adaptation).
# Bilateral agreement only in the current two-faction scenario; no route claims for >2.
trade_mem=['tradeOffer','tradeCalcRevision','tradeRevision','tradeSilkRaw','tradeSpiceRaw','tradeSilkPercent','tradeSpicePercent','tradeBonus','tradeCorruption','tradeGDP','tradeActive','tradeRoute','tradeIncome','tradeTotal']
faction=replace(faction,'@memory foodOverflow: float','@memory foodOverflow: float'+''.join('\n@memory '+k+': float' for k in trade_mem))
ready_guard=re.search(r'(?m)^requireConditional: (.*)$',sections(faction)['action_endTurn']).group(1)
faction+='\n[action_toggleTrade]\ntext: Trade offer %{memory.tradeOffer} (0/1)\ndescription: Both factions must consent. Pilot bilateral route; change applies next turn.\nisActive: '+ready_guard+'\nrequireConditional: '+ready_guard+'\nbuildSpeed: 0s\nallowMultipleInQueue: false\nai_isDisabled: true\nsetUnitMemory: tradeOffer=1-memory.tradeOffer\n'
faction+='\n[action_tradeStatus]\ntext: Trade %{memory.tradeIncome} | Route %{memory.tradeRoute} | Silk/spice bonus %{memory.tradeBonus}\ndisplayType: infoOnly\n'
plan=sections(faction)['hiddenAction_foodPlan']
plan=plan.replace('foodRevision=memory.applied+1','tradeSilkRaw='+resource(TRADE_KEYS[0])+', tradeSpiceRaw='+resource(TRADE_KEYS[1])+', tradeSilkPercent='+resource(TRADE_KEYS[2])+', tradeSpicePercent='+resource(TRADE_KEYS[3])+', tradeBonus=int((memory.tradeSilkRaw*memory.tradeSilkPercent+memory.tradeSpiceRaw*memory.tradeSpicePercent)/1000), tradeCorruption=int(memory.tradeBonus/10), tradeGDP='+resource(TRADE_KEYS[4])+'+memory.tradeBonus, foodRevision=memory.applied+1\ntemporarilyAddTags: tw3k_trade_snapshot')
faction=replace(faction,sections(faction)['hiddenAction_foodPlan'],plan)
# Snapshot tag persists until global controller leaves resolution, even if one faction ACKs first.
clear=sections(faction)['hiddenAction_clearAck']
faction=replace(faction,clear,clear.replace('temporarilyRemoveTags: tw3k_faction_ack','temporarilyRemoveTags: tw3k_faction_ack,tw3k_trade_snapshot'))
enemy="globalSearchForFirstUnit(withTag='tw3k_faction',relation='enemy')"
trade_guard=plan_guard.split(" and numberOfUnitsInTeam(withTag='tw3k_food_prepared')")[0]
# Use phase/ready/revision guard from ACK, without requiring prepared tags that can disappear.
trade_guard=ack_guard.split(" and numberOfUnitsInTeam(withTag='tw3k_city_ack')")[0]
trade_guard+=" and memory.foodRevision == memory.applied+1 and memory.tradeRevision != memory.applied+1 and numberOfUnitsInAllTeams(withTag='tw3k_trade_snapshot') == numberOfUnitsInAllTeams(withTag='tw3k_faction')"
consent=f"numberOfUnitsInAllTeams(withTag='tw3k_faction')==2 and {enemy}!=nullUnit and memory.tradeOffer==1 and {enemy}.readUnitMemory('tradeOffer',type='float')==1"
peer_gdp=f"{enemy}.readUnitMemory('tradeGDP',type='float')"
faction+='\n[hiddenAction_tradeCalculate]\nautoTrigger: '+trade_guard+' and memory.tradeCalcRevision != memory.applied+1\nsetUnitMemory: tradeActive=select('+consent+',1,0), tradeRoute=select(memory.tradeActive==1,int((memory.tradeGDP+'+peer_gdp+')/20),0), tradeIncome=(memory.tradeBonus-memory.tradeCorruption)+memory.tradeRoute, tradeCalcRevision=memory.applied+1\n'
faction+='\n[hiddenAction_tradePost]\nautoTrigger: '+trade_guard+' and memory.tradeCalcRevision == memory.applied+1\naddResourcesWithLogic: tw3k_treasury=memory.tradeIncome\nsetUnitMemory: tradeTotal=memory.tradeTotal+memory.tradeIncome, tradeRevision=memory.applied+1\n'
(s02/'Campaign/faction.ini').write_text(faction)
# Native parser resolves resource identifiers within each unit's own config at load time.
for key,value in sections(faction).items():
    if (key.startswith('global_resource_tw3k_food_') and key!='global_resource_tw3k_food_balance') or key.startswith('global_resource_tw3k_trade_'):economy+='\n'+value
(s02/'Campaign/capital.template').write_text(economy)
snap=sections(economy)['hiddenAction_economySnapshot']
snap_value=re.search(r'(?m)^setUnitMemory: (.*)$',snap).group(1)
for k,v in cat.items():
    if v['kind']=='gate_pass':continue
    p=s02/'Campaign'/f'{k}.ini'
    s=p.read_text().replace('Campaign economy: S02 pilot','Campaign economy: S03 pilot')
    if v['kind']!='city':
        # Resource development cannot exceed its actual source chain (temples: no upgrade).
        limit=len(SOURCE_PROFILES[v['kind']])-1
        queue=sections(economy)['action_queueUpgrade']
        s+='\n'+queue.replace('memory.development < 10',f'memory.development < {limit}')
        s+='\n[action_statusDevelopment]\ntext: Development %{memory.development}/'+str(limit)+'\n'
        parent=v['commandery']
        assert cat[parent]['kind']=='city'
        expr=f"globalSearchForFirstUnit(withTag='tw3k_region_{parent}',relation='own').readUnitMemory('taxExempt',type='float')"
        s+=f'\n[hiddenAction_economySnapshot]\nsetUnitMemory: taxExempt={expr}, {snap_value}\n'
        s+=f'\n[hiddenAction_economyCalculate]\nsetUnitMemory: {split_food(specialized(v["kind"]))[0]+trade_fields(v["kind"])}\n'
        s+='\n[action_toggleTaxExempt]\nisVisible: false\nisActive: false\nrequireConditional: false\n'
    ix=named.index(k);bucket=ix//8
    prior=groups[bucket][:ix%8]
    terms=[resource(n) for n in group_resources[:bucket]]
    for previous in prior:
        search=f"globalSearchForFirstUnit(withTag='tw3k_region_{previous}',relation='own')"
        terms.append(f"select({search}==nullUnit,0,{search}.readUnitMemory('foodNeed',type='float'))")
    prefix='+'.join(terms) or '0'
    s+='\n[hiddenAction_foodCollect]\naddResourcesWithLogic: tw3k_food_pool=memory.foodExport, tw3k_food_need=memory.foodNeed, '+group_resources[bucket]+'=memory.foodNeed'+TRADE_COLLECT+'\n'
    s+='\n[hiddenAction_foodAllocate]\nsetUnitMemory: '+allocation(prefix)+'\n'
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
        boolean baseline=Boolean.getBoolean("s03.baseline");
        int turns=Integer.getInteger("s03.turns",20);
        if(!baseline){action(city,"toggleTaxExempt");check(value(city,"taxExempt")==1,"capital exemption");}
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==100&&value(b,"auditTreasury")==100,"initial shared treasury");
        SettlementNameplateProbe.seed(city,"development",10);
        action(city,"queueUpgrade");check(value(city,"pending")==0,"development cap capital");
        SettlementNameplateProbe.seed(city,"development",0);
        action(city,"queueUpgrade");check(value(city,"pending")==1,"reserve");
        action(city,"cancelUpgrade");action(city,"cancelUpgrade");
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==100,"refund exactly once");
        action(city,"queueUpgrade");action(city,"queueUpgrade");
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditTreasury")==90,"shared reservation once");
        long[] balance={90,100};StringBuilder report=new StringBuilder("turn,team,treasury,foodBalance,netIncome,foodReserve,foodImports,unmetFood,overflow,tradeBonus,tradeRoute,tradeIncome,tradeActive\\\\n");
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
        List<Spawn> ordered=new ArrayList<>(spec.stream().filter(s->!s.tag.equals("-")).toList());
        ordered.sort(Comparator.comparing(Spawn::id));
        long[] expectedTreasury={90,100};
        long[] pool={100,100*ordered.stream().filter(s->s.team==1).count()-1};
        long[] capacities={100*ordered.stream().filter(s->s.team==0).count(),100*ordered.stream().filter(s->s.team==1).count()};
        // At maximum level, a real queue action must reserve neither funds nor an order.
        for(Spawn sp:ordered){
          if(sp.id.equals(parent.id))continue;
          CustomUnit u=found.get(sp.id);
          int limit=kinds.get(sp.id).equals("city")?10:profiles.get(sp.id).length/7-1;
          SettlementNameplateProbe.seed(u,"development",limit);
          action(u,"queueUpgrade");
          check(value(u,"pending")==0,"development cap "+sp.id);
          SettlementNameplateProbe.seed(u,"development",0);
        }
        // Restore the intentionally reserved capital order, untouched by cap attempts.
        for(int i=0;i<5;i++)round(all);
        // Test-only scarcity and overflow seeds. Shipping defaults unchanged.
        if(!baseline){
          for(Spawn s:ordered)if(s.team==0){SettlementNameplateProbe.seed(found.get(s.id),"food",0);model.get(s.id)[1]=0;}
          action(a,"testSeedFood");action(b,"testSeedFull");
        }else{pool[0]=0;pool[1]=0;}
        for(int i=0;i<5;i++)round(all);
        check(value(a,"auditPool")==pool[0]&&value(b,"auditPool")==pool[1],"seed food");
        int partialTurns=0,fullTurns=0,dryTurns=0,overflowTurns=0,imports=0;
        Random shuffle=new Random(Long.getLong("s03.shuffle",330192L));
        boolean reverseReady=Boolean.getBoolean("s03.reverseReady");
        int[] offers={0,0};long[] tradeTotals={0,0};int openTurns=0,unilateralTurns=0,closedTurns=0;
        String[] rosterNames={"Sabre","Ji","Archer","Cavalry","Noble","Governor","Minister"};
        String[] rosterFields={"sabreCount","jiCount","archerCount","cavalryCount","nobleCount","governorCount","ministerCount"};
        int[] recruitPrice={75,75,41,100,0,0,0};
        int[][] roster=new int[2][7];
        long[] recruitTotal={0,0},staffTotal={0,0};
        // Insufficient funds and release of an empty ledger cannot mutate it.
        action(a,"registerCavalry");action(a,"releaseSabre");
        check(value(a,"cavalryCount")==0&&value(a,"sabreCount")==0&&value(a,"recruitmentTotal")==0,"staff insufficient funds / empty release");
        int comparisons=0;
        StringBuilder raw=new StringBuilder("turn,team,id,kind,population,publicOrder,support,food,foodProduced,foodConsumed,foodNeed,foodImport,foodExport,foodShortfall,development,netIncome,totalRevenue,totalExpense"+(char)10);
        StringBuilder factionEvents=new StringBuilder("turn,team,treasury,foodReserve,foodBalance,foodShortfall,starving,population,minOrder,minSupport,tradeIncome,armyUpkeep,characterSalary,recruitmentTotal,staffTotal,sabre,ji,archer,cavalry,noble,governor,minister"+(char)10);
        for(int t=1;t<=turns;t++){
          // Remove exemption after 10 turns: verify recovery and no stale county policy.
          if(!baseline&&t==11){action(city,"toggleTaxExempt");check(value(city,"taxExempt")==0,"remove exemption");}
          boolean exemptionOn=!baseline&&t<=10;
          Collections.shuffle(all,shuffle);
          if(t==3){
            Set<String> covered=new HashSet<>();
            for(Spawn s:spec)if(!s.tag.equals("-")&&!kinds.get(s.id).equals("city")&&covered.add(kinds.get(s.id))){
              CustomUnit u=found.get(s.id);action(u,"queueUpgrade");
              if(profiles.get(s.id).length==7){check(value(u,"pending")==0,"zero-tier resource blocked");continue;}
              check(value(u,"pending")==1,"specialized upgrade "+s.id);
              upgrades.add(s.id);balance[s.team]-=10;expectedTreasury[s.team]-=10;
            }
            check(covered.size()==18,"upgrade type coverage");
          }
          // Exercise each native tax level in opposing order.
          String[] policies={"taxMinimal","taxLow","taxNormal","taxHigh","taxExtortionate"};
          int ta=baseline||t>20?2:(t-1)%5,tb=baseline||t>20?2:4-ta;
          action(a,policies[ta]);action(b,policies[tb]);
          check(value(a,"taxLevel")==ta+1&&value(b,"taxLevel")==tb+1,"tax action");
          if(t==2||t==13||t==16){action(a,"toggleTrade");offers[0]=1-offers[0];}
          if(t==3||t==6||t==9||t==18){action(b,"toggleTrade");offers[1]=1-offers[1];}
          check(value(a,"tradeOffer")==offers[0]&&value(b,"tradeOffer")==offers[1],"trade offer action");
          // Exercise paid roster changes in real native actions, not injected expenses.
          // One 18-regiment financial roster by turn 5; expand on turn 21 in 100-turn runs.
          int[] desired=t==2?new int[]{1,1,1,1,1,1,1}:t==5?new int[]{6,6,4,2,2,1,1}:t==10?new int[]{6,6,4,1,2,0,1}:t==21?new int[]{12,12,8,4,4,2,1}:t==51?new int[]{6,6,4,2,2,1,1}:null;
          if(desired!=null)for(int team=0;team<2;team++){
            CustomUnit payer=team==0?a:b;
            for(int k=0;k<7;k++){
              while(roster[team][k]>desired[k]){
                action(payer,"release"+rosterNames[k]);roster[team][k]--;
                check(value(payer,rosterFields[k])==roster[team][k],"staff release "+k);
              }
              while(roster[team][k]<desired[k]){
                if(balance[team]<recruitPrice[k]){action(payer,"register"+rosterNames[k]);check(value(payer,rosterFields[k])==roster[team][k],"staff insufficient treasury "+k);break;}
                action(payer,"register"+rosterNames[k]);roster[team][k]++;
                check(value(payer,rosterFields[k])==roster[team][k],"staff registration "+k);
                balance[team]-=recruitPrice[k];expectedTreasury[team]-=recruitPrice[k];recruitTotal[team]+=recruitPrice[k];
              }
            }
            check(value(payer,"recruitmentTotal")==recruitTotal[team],"recruitment ledger");
          }
          CustomUnit lead=reverseReady?b:a, follower=reverseReady?a:b;
          action(lead,"endTurn");for(int i=0;i<5;i++)round(all);
          check(value(ctrl,"turn")==t-1&&value(ctrl,"phase")==0,"ready barrier");
          int leadTeam=reverseReady?1:0;
          action(lead,"registerArcher");action(lead,"releaseSabre");action(lead,"registerNoble");
          for(int k=0;k<7;k++)check(value(lead,rosterFields[k])==roster[leadTeam][k],"locked staff roster");
          action(lead,"toggleTrade");
          check(value(lead,"tradeOffer")==offers[reverseReady?1:0],"locked trade offer");
          int leadTax=reverseReady?tb:ta;
          action(lead,policies[(leadTax+1)%5]);check(value(lead,"taxLevel")==leadTax+1,"locked tax");
          if(!reverseReady){action(city,"cancelUpgrade");action(city,"toggleTaxExempt");}
          check(value(city,"taxExempt")== (exemptionOn?1:0),"locked exemption");
          if(t==1)check(value(city,"pending")==1,"locked upgrade");
          long[] supply=pool.clone(),needTotal={0,0},oldLocal={0,0},producedTotal={0,0},consumedTotal={0,0};
          Map<String,int[]> foodPlan=new LinkedHashMap<>();
          for(Spawn s:ordered){
            int[] m=model.get(s.id);
            int policy=s.team==0?ta:tb;
            boolean exempt=exemptionOn&&s.tag.equals(parent.tag);
            int dev=m[4]+((t==1&&s.id.equals(parent.id))||(t==3&&upgrades.contains(s.id))?1:0);
            int[] profile=profiles.get(s.id);int offset=7*Math.min(dev,profile.length/7-1);
            int produced=(12+profile[offset+5])*Math.min(m[0],1000)*(exempt?0:farms[policy])/100000,consumed=(m[0]+99)/100;
            int flow=produced-consumed,need=Math.max(0,-(m[1]+flow)),export=Math.max(0,m[1]+flow);
            foodPlan.put(s.id,new int[]{need,export,0,0});
            supply[s.team]+=export;needTotal[s.team]+=need;oldLocal[s.team]+=m[1];producedTotal[s.team]+=produced;consumedTotal[s.team]+=consumed;
          }
          long[] ration={Math.min(supply[0],needTotal[0]),Math.min(supply[1],needTotal[1])},prefix={0,0};
          for(int team=0;team<2;team++){
            if(needTotal[team]>0&&ration[team]==0)dryTurns++;
            else if(ration[team]>0&&ration[team]<needTotal[team])partialTurns++;
            else if(needTotal[team]>0&&ration[team]==needTotal[team])fullTurns++;
          }
          for(Spawn s:ordered){
            int[] q=foodPlan.get(s.id);int team=s.team;
            long denominator=Math.max(1,needTotal[team]);
            q[3]=(int)prefix[team];
            q[2]=(int)(((prefix[team]+q[0])*ration[team])/denominator-(prefix[team]*ration[team])/denominator);
            prefix[team]+=q[0];imports+=q[2];
          }
          action(follower,"endTurn");
          for(int i=0;i<40;i++)round(all);
          check(value(ctrl,"turn")==t&&value(ctrl,"phase")==0,"turn "+t);
          long[] net={0,0},food={0,0},newLocal={0,0},unmet={0,0},importTotal={0,0},actualProduced={0,0},actualConsumed={0,0};
          Map<String,List<Float>> idleState=new HashMap<>();
          long[] actualPopulation={0,0},starving={0,0},minOrder={100,100},minSupport={100,100};
          long[] silkRaw={0,0},spiceRaw={0,0},silkPercent={0,0},spicePercent={0,0},gdp={0,0};
          int[] modifiers={15,25,40,50,65};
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
            int sr=profile[offset+3]*workers*tax/100000,pr=profile[offset+4]*workers*tax/100000;
            int sm=kinds.get(s.id).equals("silk")?modifiers[Math.min(dev,4)]:0,pm=kinds.get(s.id).equals("spice")?modifiers[Math.min(dev,4)]:0;
            silkRaw[s.team]+=sr;spiceRaw[s.team]+=pr;silkPercent[s.team]+=sm;spicePercent[s.team]+=pm;gdp[s.team]+=gross;
            int produced=(12+profile[offset+5])*workers*farm/100000,consumed=(m[0]+99)/100;
            int flow=produced-consumed;int[] q=foodPlan.get(s.id);int shortfall=q[0]-q[2];
            int pop=Math.max(0,Math.min(1200,m[0]+(shortfall>0?-Math.min(20,Math.max(0,m[0]-100)):m[2]>=25?10:0)));
            int support=Math.max(0,Math.min(100,m[3]+(shortfall>0?-5:m[2]>=50?1:-1)));
            int publicOrder=Math.max(-100,Math.min(100,m[2]+order+(shortfall>0?-10:Math.max(-2,Math.min(2,60-m[2])))));
            int stock=Math.max(0,Math.min(100,m[1]+flow-q[1]+q[2]));
            String[] fields={"taxPercent","farmPercent","taxOrderEffect","workforce","agriculture","industry","commerce","corruption","upkeep","netIncome","foodProduced","foodConsumed","foodShortfall","foodBalance","population","food","support","publicOrder","development","totalRevenue","totalExpense","foodNeed","foodExport","foodImport","foodPrefix","tradeSilk","tradeSpice","tradeSilkMod","tradeSpiceMod","tradeGDP"};
            int[] expect={tax,farm,order,workers,agr,ind,com,cor,upkeep,gross-expense,produced,consumed,shortfall,flow,pop,stock,support,publicOrder,dev,m[5]+gross,m[6]+expense,q[0],q[1],q[2],q[3],sr,pr,sm,pm,gross};
            for(int i=0;i<fields.length;i++){
              check(value(c,fields[i])==expect[i],"oracle "+t+" "+s.id+" "+fields[i]+" actual="+value(c,fields[i])+" expected="+expect[i]);comparisons++;
            }
            model.put(s.id,new int[]{pop,stock,publicOrder,support,dev,m[5]+gross,m[6]+expense});
            expectedTreasury[s.team]+=gross-expense;
            newLocal[s.team]+=(long)value(c,"food");unmet[s.team]+=(long)value(c,"foodShortfall");importTotal[s.team]+=(long)value(c,"foodImport");
            actualProduced[s.team]+=(long)value(c,"foodProduced");actualConsumed[s.team]+=(long)value(c,"foodConsumed");
            check(value(c,"foodImport")>=0&&value(c,"foodImport")<=value(c,"foodNeed"),"import bounds "+s.id);
            check(value(c,"foodExport")>=0&&!(value(c,"foodExport")>0&&value(c,"foodImport")>0),"transfer bounds "+s.id);
            List<Float> frozen=new ArrayList<>();for(String field:List.of("applied","development","food","population","publicOrder","support","totalRevenue","totalExpense","foodImport","foodExport"))frozen.add(value(c,field));idleState.put(s.id,frozen);
            raw.append(t+","+s.team+","+s.id+","+kinds.get(s.id));
            for(String field:List.of("population","publicOrder","support","food","foodProduced","foodConsumed","foodNeed","foodImport","foodExport","foodShortfall","development","netIncome","totalRevenue","totalExpense"))raw.append(","+(long)value(c,field));
            raw.append((char)10);
            actualPopulation[s.team]+=(long)value(c,"population");
            if(value(c,"foodShortfall")>0)starving[s.team]++;
            minOrder[s.team]=Math.min(minOrder[s.team],(long)value(c,"publicOrder"));minSupport[s.team]=Math.min(minSupport[s.team],(long)value(c,"support"));
            net[s.team]+=(long)value(c,"netIncome");food[s.team]+=(long)value(c,"foodBalance");
          }
          long[] bonus={(silkRaw[0]*silkPercent[0]+spiceRaw[0]*spicePercent[0])/1000,(silkRaw[1]*silkPercent[1]+spiceRaw[1]*spicePercent[1])/1000};
          boolean active=offers[0]==1&&offers[1]==1;
          if(active)openTurns++;else if(offers[0]!=offers[1])unilateralTurns++;else closedTurns++;
          long route=active?(gdp[0]+gdp[1]+bonus[0]+bonus[1])/20:0;
          for(int team=0;team<2;team++){
            CustomUnit f=team==0?a:b;
            long income=bonus[team]-bonus[team]/10+route;
            tradeTotals[team]+=income;
            check(value(f,"tradeSilkRaw")==silkRaw[team]&&value(f,"tradeSpiceRaw")==spiceRaw[team],"trade base");
            check(value(f,"tradeSilkPercent")==silkPercent[team]&&value(f,"tradeSpicePercent")==spicePercent[team],"trade source modifier");
            check(value(f,"tradeBonus")==bonus[team]&&value(f,"tradeCorruption")==bonus[team]/10,"trade bonus");
            check(value(f,"tradeGDP")==gdp[team]+bonus[team],"trade GDP");
            check(value(f,"tradeActive")== (active?1:0)&&value(f,"tradeRoute")==route,"trade consent or route");
            check(value(f,"tradeIncome")==income&&value(f,"tradeTotal")==tradeTotals[team]&&value(f,"tradeRevision")==t,"trade posting "+t+"/"+team+" income="+value(f,"tradeIncome")+"/"+income+" total="+value(f,"tradeTotal")+"/"+tradeTotals[team]+" revision="+value(f,"tradeRevision"));
            long army=(160L*roster[team][0]+160L*roster[team][1]+85L*roster[team][2]+130L*roster[team][3]+9)/10;
            long salary=10L*roster[team][4]+20L*roster[team][5]+35L*roster[team][6];
            staffTotal[team]+=army+salary;
            check(value(f,"armyUpkeep")==army&&value(f,"characterSalary")==salary&&value(f,"staffExpense")==army+salary,"staff expense");
            check(value(f,"staffTotal")==staffTotal[team]&&value(f,"recruitmentTotal")==recruitTotal[team],"staff cumulative ledger");
            expectedTreasury[team]+=income-army-salary;
            balance[team]+=net[team]+income-army-salary;
            check(value(f,"auditTreasury")==balance[team],"treasury reconciliation "+t+"/"+team+" actual="+value(f,"auditTreasury")+" expected="+balance[team]);
            check(value(f,"auditFood")==food[team],"food reconciliation "+t+"/"+team);
            check(value(f,"auditTreasury")==expectedTreasury[team],"independent faction oracle "+t+"/"+team);
            check(importTotal[team]==ration[team],"exact work-conserving allocation");
            check(value(f,"foodSupplySnapshot")==supply[team]&&value(f,"foodNeedSnapshot")==needTotal[team]&&value(f,"foodRation")==ration[team],"faction food snapshot");
            long overflow=Math.max(0,supply[team]-ration[team]-capacities[team]);
            if(overflow>0)overflowTurns++;
            long next=supply[team]-ration[team]-overflow;
            check(value(f,"auditPool")==next&&value(f,"foodPoolEnd")==next&&value(f,"foodOverflow")==overflow,"reserve cap and overflow");
            check(pool[team]+oldLocal[team]+actualProduced[team]-actualConsumed[team]+unmet[team]-(long)value(f,"foodOverflow")==(long)value(f,"auditPool")+newLocal[team],"food conservation "+t+"/"+team);
            check(unmet[team]==0||value(f,"auditPool")==0,"stranded reserve during famine");
            check(newLocal[team]==0,"stranded local food");
            factionEvents.append(t+","+team+","+(long)value(f,"auditTreasury")+","+(long)value(f,"auditPool")+","+(long)value(f,"auditFood")+","+unmet[team]+","+starving[team]+","+actualPopulation[team]+","+minOrder[team]+","+minSupport[team]+","+(long)value(f,"tradeIncome")+","+(long)value(f,"armyUpkeep")+","+(long)value(f,"characterSalary")+","+(long)value(f,"recruitmentTotal")+","+(long)value(f,"staffTotal"));
            for(String k:rosterFields)factionEvents.append(","+(long)value(f,k));factionEvents.append((char)10);
            pool[team]=next;
            report.append(t+","+team+","+balance[team]+","+food[team]+","+net[team]+","+pool[team]+","+importTotal[team]+","+unmet[team]+","+overflow+","+bonus[team]+","+route+","+income+","+(active?1:0)+"\\\\n");
          }
          check(value(city,"development")==original+1&&value(city,"pending")==0,"upgrade only once");
          for(int i=0;i<5;i++)round(all);
          check(value(ctrl,"turn")==t&&value(a,"auditTreasury")==balance[0]&&value(b,"auditTreasury")==balance[1]&&value(a,"auditPool")==pool[0]&&value(b,"auditPool")==pool[1],"duplicate post");
          for(Spawn s:ordered){List<Float> after=new ArrayList<>();for(String field:List.of("applied","development","food","population","publicOrder","support","totalRevenue","totalExpense","foodImport","foodExport"))after.add(value(found.get(s.id),field));check(after.equals(idleState.get(s.id)),"idle state changed "+s.id); }
        }
        check(comparisons==turns*192*30,"oracle coverage");
        check(openTurns>0&&unilateralTurns>0&&closedTurns>0&&tradeTotals[0]>0&&tradeTotals[1]>0,"trade branch coverage");
        check(staffTotal[0]>0&&staffTotal[1]>0&&recruitTotal[0]>0&&recruitTotal[1]>0,"staff coverage");
        System.out.println("S03_STAFF_PASS upkeepSalary="+Arrays.toString(staffTotal)+" recruitment="+Arrays.toString(recruitTotal));
        System.out.println("S03_TRADE_PASS open="+openTurns+" unilateral="+unilateralTurns+" closed="+closedTurns+" total="+Arrays.toString(tradeTotals));
        if(!baseline)check(partialTurns>0&&fullTurns>0&&dryTurns>0&&overflowTurns>0&&imports>0,"food branch coverage");
        System.out.println("S03_FOOD_POOL_PASS imports="+imports+" partial="+partialTurns+" full="+fullTurns+" dry="+dryTurns+" overflow="+overflowTurns);
        System.out.println("S03_ORACLE_PASS "+comparisons+" independent native field comparisons; 17 specialized upgrades + blocked temple; exact faction food allocation; shuffled turn order; exemption recovery");
        Files.writeString(out.resolve("s03-settlement-events.csv"),raw.toString());
        Files.writeString(out.resolve("s03-faction-events.csv"),factionEvents.toString());
        Files.writeString(out.resolve("s03-full-map-ledger.csv"),report.toString());
        System.out.println("S03_FULL_MAP_PASS "+turns+" turns, 192 settlement ACKs each, shared treasury, food, five taxes, commandery exemption, locked orders");
'''+probe[stop:]
# Python triple-quoted source above includes escaped Java newline literals.
probe=probe.replace('\\\\n','\\n')
(out/'S03FullMapProbe.java').write_text(probe)
print('S03_COMPOSE_PASS',manifest['settlements'],'settlements')
