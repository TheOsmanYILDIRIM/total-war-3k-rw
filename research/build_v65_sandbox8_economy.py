"""Build a separate V65 economy candidate package; preserve main's approved terrain and art.
Economy compiler derived from pinned S03 full-map composer (3343e6ec67d5f6e68f2b5f9c520b69a9f7ab8cc5).
S03 sources are read-only. All generated INIs live in an isolated staging directory.
"""
import argparse,json,re,subprocess,sys,zipfile,shutil,tempfile,hashlib
from pathlib import Path
from collections import Counter
from build_v65_sandbox8 import build as build_map
ROOT=Path(__file__).resolve().parents[1]
PIN='3343e6ec67d5f6e68f2b5f9c520b69a9f7ab8cc5'
ap=argparse.ArgumentParser()
ap.add_argument('--s03',required=True,type=Path)
ap.add_argument('--output',required=True,type=Path)
ap.add_argument('--construction',action='store_true')
ap.add_argument('--secondary',action='store_true')
a=ap.parse_args()
if a.secondary:a.construction=True
source=a.s03.resolve()
assert subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()==PIN
assert not subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True).strip()
out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
build_map(out)
sc=json.loads((ROOT/'research/scenario_v65_sandbox8.json').read_text())
initial={r['id']:r for r in sc['settlements']}
starts={}
BUILDING_STEMS={
'city':('3k_city',),'farms':('3k_resource_wood_farms_',),'livestock':('3k_resource_wood_livestock',),
'horses':('3k_resource_fire_northern_horses',),'fish':('3k_resource_wood_fish',),
'trade_port':('3k_resource_water_trading_port',),'iron':('3k_resource_fire_iron',),
'copper':('3k_resource_metal_copper',),'lumber':('3k_resource_wood_lumber_',),
'spice':('3k_resource_water_spice',),'tools':('3k_resource_metal_tools',),'jade':('3k_resource_metal_jade',),
'craftsmen_armour':('3k_resource_metal_craftsmen_armour',),'tea':('3k_resource_wood_tea',),
'salt':('3k_resource_water_salt',),'silk':('3k_resource_water_silk',),
'temple':('3k_ytr_resource_earth_temple_yellow_turban',),
'craftsmen_weapon':('3k_resource_metal_craftsmen_weapon',),'craftsmen_mounts':('3k_resource_metal_craftsmen_animal',)}
tmp=tempfile.TemporaryDirectory(prefix='v65-economy-')
s02=Path(tmp.name)
shutil.copytree(ROOT/'Campaign',s02/'Campaign')
(s02/'research').mkdir()
shutil.copy2(ROOT/'research/settlement_types_v47.json',s02/'research')
def replace(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def sections(s):
    return {m.group(1):m.group(0) for m in re.finditer(r'(?ms)^\[([^\]\n]+)\].*?(?=^\[|\Z)',s)}
economy=(source/'Campaign/capital.template').read_text()
visual=(s02/'Campaign/capital.template').read_text()
decals='\n'.join(v for k,v in sections(visual).items() if k.startswith('decal_'))
assert len(sections(decals))>50 and 'decal_settlementPhysical10_wei' in decals
# Existing visual UI shows the faction-wide native resource, not stale local funds.
decals=decals.replace('memory.treasury',"self.resource(type='tw3k_treasury')")
economy=replace(economy,'@memory development: float','@memory development: float\n@memory settlementwei: float\n'+'\n'.join(x for x in visual.splitlines() if x.startswith('@global ')))
economy=replace(economy,sections(economy)['decal_settlementBadge'],decals+'\n')
economy=replace(economy,'Commandery-wide scope depends on S02.','Applies to this commandery and all its resource settlements.')
(s02/'Campaign/capital.template').write_text(economy)
(s02/'Campaign/faction.ini').write_text((source/'Campaign/faction.ini').read_text())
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
faction=(source/'Campaign/faction.ini').read_text()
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
    # Explicit source-derived initial tiers: only matching building chains are accepted.
    rec=initial[k]
    raw=(rec['source_2019'] or {}).get('primary_building')
    kind=v['kind']
    stems=BUILDING_STEMS.get(kind,())
    match=re.fullmatch(r'(.+)_(\d+)',raw or '')
    limit=10 if kind=='city' else len(SOURCE_PROFILES[kind])-1
    exact=bool(match and any(match[1].startswith(stem) for stem in stems))
    level=min(limit,int(match[2])) if exact else 0
    reason='matched_2019_building_tier' if exact else 'missing_or_different_chain_fallback_zero'
    if exact and int(match[2])>limit:reason='matched_2019_tier_clamped_to_supported_chain'
    # S04 aligns the resource profile index (0 = source tier 1) with the
    # source suffix before costing upgrades. Preserve the legacy S03 package.
    if a.construction and exact and kind!='city':
        source_level=int(match[2])
        level=max(0,min(limit,source_level-1))
        reason='matched_2019_resource_tier_index' if source_level>0 and source_level<=limit+1 else 'source_resource_zero_or_out_of_range_fallback'
    init=sections(economy)['hiddenAction_init']
    init_value=re.search(r'(?m)^setUnitMemory: (.*)$',init).group(1)
    s+='\n[hiddenAction_init]\nsetUnitMemory: '+init_value+', development='+str(level)+'\n'
    p.write_text(s)
    starts[k]={'kind':kind,'owner':rec['owner'],'development':level,'reason':reason,'source_building':raw,'population':1000,'food':20}

# Per-faction initial treasury from 2019 source, money scale /10 as in S03.
for f in sc['factions']:
    raw=f['source_treasury'];assert type(raw) is int and raw>=0 and raw%10==0
    p=s02/'Campaign'/('faction_'+f['id']+'.ini')
    s=p.read_text()
    assert '[hiddenAction_init]' not in s
    p.write_text(s+'\n[hiddenAction_init]\naddResources: tw3k_treasury='+str(raw//10)+'\n')
# Two-party agreements remain disabled in eight-way scenarios; no misleading button.
p=s02/'Campaign/faction_presentation.template'
s=p.read_text()
s+='\n[action_toggleTrade]\nisVisible: false\nisActive: false\nrequireConditional: false\n'
p.write_text(s)
assert len(starts)==192 and set(starts)=={k for k,v in cat.items() if v['kind']!='gate_pass'}
(out/'sandbox8_economy_start.json').write_text(json.dumps({'source_commit':PIN,'status':'candidate_not_balance_certified','settlements':starts,'factions':{f['id']:{'team':f['team'],'treasury':f['source_treasury']//10} for f in sc['factions']},'tier_reasons':dict(Counter(v['reason'] for v in starts.values()))},indent=2)+'\n')
# Independent input rows for actual engine observations. Profile values are source inputs, not calculated outcomes.
(out/'sandbox8_economy_inputs.tsv').write_text(''.join(k+'\t'+str(v['development'])+'\t'+v['kind']+'\t'+','.join(str(n) for row in SOURCE_PROFILES.get(v['kind'],[[0]*7]) for n in row)+'\n' for k,v in sorted(starts.items())))
(out/'sandbox8_economy_factions.tsv').write_text(''.join(f"{f['unit']}\t{f['team']}\t{f['source_treasury']//10}\n" for f in sc['factions']))
if a.construction:
    from s04_primary_construction import apply_s04
    apply_s04(ROOT,s02,starts,cat,out)
    if a.secondary:
        from s04_secondary_construction import apply_secondary
        apply_secondary(ROOT,s02,starts,cat,out)
mapfile=out/'Three_Kingdoms_V65_Sandbox8_Candidate.tmx'
mod=out/('Three_Kingdoms_V65_Sandbox8_Districts.rwmod' if a.secondary else 'Three_Kingdoms_V65_Sandbox8_Construction.rwmod' if a.construction else 'Three_Kingdoms_V65_Sandbox8_Economy.rwmod')
with zipfile.ZipFile(mod,'w',compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr('mod-info.txt','[mod]\ntitle: 3K V65 Sandbox8 Economy Candidate\nminVersion: 1.15\n')
    for p in sorted((s02/'Campaign').iterdir()):
        if p.is_file() and p.suffix in ('.ini','.template','.png'):z.write(p,'Campaign/'+p.name)
    z.write(mapfile,'maps/'+mapfile.name)
with zipfile.ZipFile(mod) as z:assert z.testzip() is None
print('SANDBOX8_ECONOMY_PACK_PASS',len(starts),dict(Counter(v['reason'] for v in starts.values())),hashlib.sha256(mod.read_bytes()).hexdigest())
