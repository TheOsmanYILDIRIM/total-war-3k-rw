"""Pack only production campaign source needed for S03. Inject test-only drivers.
Positive and negative use the same independent assertions; negative posts +1 per city.
"""
import argparse, json, pathlib, zipfile
P=pathlib.Path
root=P(__file__).resolve().parents[2]
src=root/"Campaign"
ap=argparse.ArgumentParser()
ap.add_argument("--mode", choices=("positive","negative"), required=True)
ap.add_argument("--turns",type=int,choices=(20,100),default=20)
ap.add_argument("--order",choices=("normal","reverse"),default="normal")
a=ap.parse_args()
long=a.turns==100
assert not (long and a.mode=="negative")

names=["controller.ini","capital.template","capital_a.ini","capital_b.ini","faction.ini","faction_b.ini","resource_city.ini"]
files={n:(src/n).read_text() for n in names}
# Test city C suffers famine. B starts with a deliberately small treasury.
files["resource_city.ini"] += """
[hiddenAction_init]
setUnitMemory: initialized=1, population=1000, food=20, populationCapacity=1200, foodCapacity=100, foodProductionBase=0, publicOrder=60, support=60
"""
files["capital_b.ini"] += """
[hiddenAction_testExempt]
autoTrigger: if memory.initialized == 1 and memory.applied == 0 and memory.taxExempt == 0 and self.customTarget2 != nullUnit and self.customTarget2.readUnitMemory('ready',type='float') == 0
alsoTriggerAction: toggleTaxExempt
"""
files["capital_a.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget2 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and self.customTarget2.readUnitMemory('ready',type='float') == 0 and memory.applied < 20 and memory.pending == 0
alsoTriggerAction: queueUpgrade,cancelUpgrade,cancelUpgrade,queueUpgrade,queueUpgrade
"""
guard="memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and memory.ready == 0 and memory.readyRevision == 0 and numberOfUnitsInTeam(withTag='tw3k_city_initialized') == numberOfUnitsInTeam(withTag='tw3k_city') and numberOfUnitsInTeam(withTag='tw3k_city_ack') == 0 and numberOfUnitsInTeam(withTag='tw3k_faction_ack') == 0 and memory.applied < 20"
files["faction.ini"] += "\n[hiddenAction_testDrive]\nautoTrigger: if "+guard+" and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 1\nalsoTriggerAction: endTurn,endTurn\n"
files["faction_b.ini"] += "\n[hiddenAction_init]\naddResources: tw3k_treasury=50\n[hiddenAction_testDrive]\nautoTrigger: if "+guard+" and self.customTimer(laterThanSeconds=4)\nalsoTriggerAction: endTurn,endTurn\n"
if long:
    # A starts with only enough treasury for one order, C attempts a second.
    files["faction.ini"]=files["faction.ini"].replace("tw3k_treasury=100","tw3k_treasury=10")
    files["faction.ini"]=files["faction.ini"].replace("memory.applied < 20 and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 1", "memory.applied < 100 and numberOfUnitsInTeam(withTag='tw3k_test_low_attempted') == 1 and ((memory.applied < 20 and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 1) or (memory.applied >= 20 and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 0))")
    files["faction_b.ini"]=files["faction_b.ini"].replace("memory.applied < 20 and self.customTimer", "memory.applied < 100 and numberOfUnitsInAllTeams(withTag='tw3k_test_locked_attempted') == 1 and self.customTimer")
    files["capital_b.ini"] += """
[hiddenAction_init]
setUnitMemory: initialized=1, population=1000, food=20, populationCapacity=1200, foodCapacity=100, foodProductionBase=20, publicOrder=60, support=60
"""
    # Instrument *attempts*, not the production effect. Wait for both tests to
    # occur before B releases the ready barrier so a missed attempt cannot pass.
    files["resource_city.ini"]=files["resource_city.ini"].replace("copyFrom: capital.template","copyFrom: capital.template\n@memory probeLow: float\n@memory probeLocked: float")
    files["resource_city.ini"] += """
[hiddenAction_testLowFunds]
autoTrigger: if memory.initialized == 1 and memory.applied == 0 and memory.probeLow == 0 and self.customTarget2 != nullUnit and self.customTarget2.readUnitMemory('ready',type='float') == 0 and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 1 and self.resource(type='tw3k_treasury') < 10
setUnitMemory: probeLow=1
temporarilyAddTags: tw3k_test_low_attempted
alsoTriggerAction: queueUpgrade
[hiddenAction_testLocked]
autoTrigger: if memory.initialized == 1 and memory.probeLocked == 0 and self.customTarget1 != nullUnit and self.customTarget2 != nullUnit and self.customTarget2.readUnitMemory('ready',type='float') == 1 and self.customTarget1.readUnitMemory('phase',type='float') == 0
setUnitMemory: probeLocked=1
temporarilyAddTags: tw3k_test_locked_attempted
alsoTriggerAction: queueUpgrade
"""
if a.mode=="negative":
    old="tw3k_treasury=memory.netIncome,"
    assert files["capital.template"].count(old)==1
    files["capital.template"]=files["capital.template"].replace(old,"tw3k_treasury=memory.netIncome+1,")
with zipfile.ZipFile(root/"s03-test.rwmod","w") as z:
    z.writestr("mod-info.txt","[mod]\ntitle: TW3K_S03_TEST\nminVersion: 1.15\n")
    for n,c in files.items(): z.writestr(n,c)
    for n in ("capital_badge.png","resource_badge.png"): z.write(src/n,n)
spec={"samples":110 if long else 49,"interval_ms":1000,"units":[],"assertions":[]}
def unit(id,type,team,x,y,fields):
    spec["units"].append(dict(id=id,type="tw3k_campaign_"+type,team=team,x=x,y=y,queries=fields))
def expect(id,field,value,op="last_eq"):
    spec["assertions"].append(dict(id=id+"_"+field,unit=id,field=field,op=op,value=value))
unit("controller","controller",0,400,400,{"turn":"memory.turn","phase":"memory.phase"})
expect("controller","turn",a.turns);expect("controller","phase",0)
keys="applied pending pendingRevision development population food publicOrder support foodShortfall foodBalance netIncome totalRevenue totalExpense taxExempt econStage".split()
for id,t,team,x,y,values in [
    ("a","capital_a",0,500,500,dict(development=20,population=1200,food=50,publicOrder=40,foodShortfall=0,foodBalance=1,netIncome=47,totalRevenue=660,totalExpense=100,taxExempt=0)),
    ("b","capital_b",1,800,800,dict(development=0,population=1200,food=50,publicOrder=100,foodShortfall=0,foodBalance=1,netIncome=-4,totalRevenue=0,totalExpense=80,taxExempt=1)),
    ("c","resource_city",0,600,500,dict(development=0,population=660,food=0,publicOrder=0,foodShortfall=10,foodBalance=-10,netIncome=7,totalRevenue=240,totalExpense=100,taxExempt=0,support=0))]:
    fields={k:"memory."+k for k in keys}
    if long:
        if id=="a": values.update(publicOrder=0,foodBalance=0,totalRevenue=4820,totalExpense=500)
        if id=="b": values.update(food=100,foodBalance=8,totalExpense=400)
        if id=="c":
            values.update(population=0,totalRevenue=1200,totalExpense=500,probeLow=1,probeLocked=1)
            del values["taxExempt"];del fields["taxExempt"]
            fields.update(probeLow="memory.probeLow",probeLocked="memory.probeLocked")
    unit(id,t,team,x,y,fields)
    for k,v in dict(applied=a.turns,pending=0,pendingRevision=0,econStage=0,**values).items():expect(id,k,v)
for id,t,team,x,treasury,balance in [("fa","faction",0,450,600,-9),("fb","faction_b",1,750,-30,1)]:
    if long: treasury,balance=(4830,-10) if id=="fa" else (-350,8)
    unit(id,t,team,x,450,{"applied":"memory.applied","ready":"memory.ready","treasury":"self.resource(type='tw3k_treasury')","foodBalance":"self.resource(type='tw3k_food_balance')"})
    for k,v in dict(applied=a.turns,ready=0,treasury=treasury,foodBalance=balance).items():expect(id,k,v)
for u in spec["units"]:expect(u["id"],"hp",1000,"all_eq")
if a.order=="reverse": spec["units"].reverse()
(root/"s03-scenario.json").write_text(json.dumps(spec,indent=2))
