"""Pack the exact native source and add deterministic test-only order drivers.
No Python campaign simulation. Test inputs and expectations are separate.
"""
import argparse,json,pathlib,zipfile
P=pathlib.Path
root=P(__file__).resolve().parents[2]
src=root/"Campaign"
ap=argparse.ArgumentParser();ap.add_argument("--mode",choices=("positive","negative"),required=True);ap.add_argument("--factions",type=int,choices=(2,4,8),default=2);args=ap.parse_args()
files={x.name:x.read_text() for x in sorted(src.iterdir()) if x.suffix in (".ini",".template")}
assert set(files)=={"controller.ini","capital.template","capital_a.ini","capital_b.ini","faction.ini","faction_b.ini","resource_city.ini","controller_4.ini","controller_8.ini"}
# Real actions on independent city and faction records. B waits; C tries an order during lock.
files["capital_a.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget2 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and self.customTarget2.readUnitMemory('ready',type='float') == 0 and memory.applied < 20 and memory.pending == 0
alsoTriggerAction: queueUpgrade,cancelUpgrade,cancelUpgrade,queueUpgrade,queueUpgrade
"""
files["faction.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and memory.ready == 0 and memory.readyRevision == 0 and numberOfUnitsInTeam(withTag='tw3k_faction') == 1 and numberOfUnitsInTeam(withTag='tw3k_city') > 0 and numberOfUnitsInTeam(withTag='tw3k_city_initialized') == numberOfUnitsInTeam(withTag='tw3k_city') and numberOfUnitsInTeam(withTag='tw3k_city_ack') == 0 and numberOfUnitsInTeam(withTag='tw3k_faction_ack') == 0 and memory.applied < 20 and numberOfUnitsInTeam(withTag='tw3k_order_reserved') == 1
alsoTriggerAction: endTurn,endTurn
"""
# Override inherited test driver on faction B; no city upgrade required.
files["faction_b.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and self.customTarget1 != nullUnit and self.customTarget1.readUnitMemory('phase',type='float') == 0 and self.customTarget1.readUnitMemory('turn',type='float') == memory.applied and memory.ready == 0 and memory.readyRevision == 0 and numberOfUnitsInTeam(withTag='tw3k_faction') == 1 and numberOfUnitsInTeam(withTag='tw3k_city') > 0 and numberOfUnitsInTeam(withTag='tw3k_city_initialized') == numberOfUnitsInTeam(withTag='tw3k_city') and numberOfUnitsInTeam(withTag='tw3k_city_ack') == 0 and numberOfUnitsInTeam(withTag='tw3k_faction_ack') == 0 and memory.applied < 20 and self.customTimer(laterThanSeconds=4)
alsoTriggerAction: endTurn,endTurn
"""
files["resource_city.ini"] += """
[hiddenAction_testLocked]
autoTrigger: if memory.initialized == 1 and self.customTarget2 != nullUnit and self.customTarget2.readUnitMemory('ready',type='float') == 1 and self.customTarget1.readUnitMemory('phase',type='float') == 0
alsoTriggerAction: queueUpgrade
"""
if args.mode=="negative":
 assert files["capital.template"].count("treasury=memory.treasury+7")==2
 files["capital.template"]=files["capital.template"].replace("treasury=memory.treasury+7","treasury=memory.treasury+14")
out=root/"campaign-test.rwmod"
with zipfile.ZipFile(out,"w") as z:
 z.writestr("mod-info.txt","[mod]\\ntitle: TW3K_CAMPAIGN_PILOT\\nminVersion: 1.15\\n".replace("\\n","\n"))
 for name,data in files.items():z.writestr(name,data)
print(out)

# Generate explicit fixture scenario, never used by the game runtime.
spec=json.loads((P(__file__).with_name("campaign_scenario.json")).read_text())
n=args.factions
count=n+n//2
ctrl=spec["units"][0]
if n!=2:ctrl["type"]="tw3k_campaign_controller_"+str(n)
ctrl["queries"].update(expectedFactions="memory.expectedFactions",expectedCities="memory.expectedCities")
cities=[dict(id="a",type="tw3k_campaign_capital_a",team=0,x=500,y=500,queries=dict(spec["units"][1]["queries"]))]
for i in range(1,n):
 cities.append(dict(id="b" if i==1 else "city"+str(i),type="tw3k_campaign_capital_b",team=i,x=500+(i%4)*220,y=500+(i//4)*300,queries=dict(spec["units"][1]["queries"])))
for i in range(0,n,2):
 cities.append(dict(id="c" if i==0 else "resource"+str(i),type="tw3k_campaign_resource_city",team=i,x=550+(i%4)*220,y=600+(i//4)*300,queries=dict(spec["units"][1]["queries"])))
factions=[dict(id="fa" if i==0 else "fb" if i==1 else "faction"+str(i),type="tw3k_campaign_faction" if i==0 else "tw3k_campaign_faction_b",team=i,x=450+(i%4)*220,y=450+(i//4)*300,queries=dict(spec["units"][4]["queries"])) for i in range(n)]
spec["units"]=[ctrl]+cities+factions
spec["assertions"]=[]
def add(u,k,v,op="last_eq",id=None):
 spec["assertions"].append(dict(id=id or u+"_"+k,unit=u,field=k,op=op,value=v))
add("controller","turn",20)
add("controller","phase",0)
add("controller","turn",0,"first_eq","initial_turn")
add("controller","expectedFactions",n)
add("controller","expectedCities",count)
for u in cities:
 a=u["id"]=="a"
 for k,v in dict(applied=20,pending=0,pendingRevision=0,treasury=40 if a else 240,population=1200,food=60,development=20 if a else 0).items():add(u["id"],k,v)
for u in factions:
 for k,v in dict(applied=20,ready=0,readyRevision=0,initialized=1).items():add(u["id"],k,v)
for u in spec["units"]:add(u["id"],"hp",1000,"all_eq")
assert len(cities)==count and len(spec["assertions"])<=160
(root/"campaign-generated.json").write_text(json.dumps(spec,indent=2))
