"""Pack the exact native source and add deterministic test-only order drivers.
No Python campaign simulation. Test inputs and expectations are separate.
"""
import argparse,json,pathlib,zipfile
P=pathlib.Path
root=P(__file__).resolve().parents[2]
src=root/"Campaign"
ap=argparse.ArgumentParser();ap.add_argument("--mode",choices=("positive","negative"),required=True);args=ap.parse_args()
files={x.name:x.read_text() for x in sorted(src.iterdir()) if x.suffix in (".ini",".template")}
assert set(files)=={"controller.ini","capital.template","capital_a.ini","capital_b.ini"}
# Test driver uses the real native action sections, not direct writes to economy.
# A commits a development each turn; B commits without development after a 4s delay.
# An attempted second reserve/cancel while ready must have no effect.
files["capital_a.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and memory.applied < 20 and memory.ready == 0 and numberOfUnitsInAllTeams(withTag='tw3k_resolving') == 0
alsoTriggerAction: queueUpgrade,cancelUpgrade,cancelUpgrade,queueUpgrade,queueUpgrade,endTurn,cancelUpgrade,queueUpgrade,endTurn
"""
files["capital_b.ini"] += """
[hiddenAction_testDrive]
autoTrigger: if memory.initialized == 1 and memory.applied < 20 and memory.ready == 0 and self.customTimer(laterThanSeconds=4) and numberOfUnitsInAllTeams(withTag='tw3k_resolving') == 0
alsoTriggerAction: endTurn
"""
if args.mode=="negative":
 assert files["capital.template"].count("treasury=memory.treasury+7")==2
 files["capital.template"]=files["capital.template"].replace("treasury=memory.treasury+7","treasury=memory.treasury+14")
out=root/"campaign-test.rwmod"
with zipfile.ZipFile(out,"w") as z:
 z.writestr("mod-info.txt","[mod]\ntitle: TW3K_CAMPAIGN_PILOT\nminVersion: 1.15\n")
 for name,data in files.items():z.writestr(name,data)
print(out)
