"""Pack the exact native source and add deterministic test-only order drivers.
No Python campaign simulation. Test inputs and expectations are separate.
"""
import argparse,json,pathlib,zipfile
P=pathlib.Path
root=P(__file__).resolve().parents[2]
src=root/"Campaign"
ap=argparse.ArgumentParser();ap.add_argument("--mode",choices=("positive","negative"),required=True);args=ap.parse_args()
files={x.name:x.read_text() for x in sorted(src.iterdir()) if x.suffix in (".ini",".template")}
assert set(files)=={"controller.ini","capital.template","capital_a.ini","capital_b.ini","faction.ini","faction_b.ini","resource_city.ini"}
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
