"""Validate actual engine samples against independent expected economics and acknowledgement order."""
import json,pathlib,sys
r=json.loads(pathlib.Path("evidence/runtime-result.json").read_text())
spec=json.loads(pathlib.Path("campaign-generated.json").read_text())
mode=sys.argv[1];checks={x["id"]:x for x in r["checks"]}
cities=[u for u in spec["units"] if "treasury" in u["queries"]]
factions=[u for u in spec["units"] if "readyRevision" in u["queries"]]
assert r["complete"],"engine observations incomplete"
failed={k for k,v in checks.items() if not v["passed"]}
assert failed==({u["id"]+"_treasury" for u in cities} if mode=="negative" else set()),failed
v=lambda k:checks[k]["observed"]
turn=v("controller_turn")
assert all(x in range(21) for x in turn) and all(x<=y for x,y in zip(turn,turn[1:]))
for u in cities+factions:
 assert all(t<=x<=t+1 for t,x in zip(turn,v(u["id"]+"_applied"))),(u["id"],"ack barrier")
for f in factions:
 for u in cities:
  if f["team"]==u["team"]:
   assert all(x<=y for x,y in zip(v(f["id"]+"_applied"),v(u["id"]+"_applied"))),(f["id"],u["id"],"faction ack before city")
assert any(t==0 and ar==1 and br==0 and all(v(u["id"]+"_applied")[i]==0 for u in cities) for i,(t,ar,br) in enumerate(zip(turn,v("fa_ready"),v("fb_ready")))),"no observed waiting barrier"
for u in cities:
 name=u["id"]
 for n,pop,food in zip(v(name+"_applied"),v(name+"_population"),v(name+"_food")):
  if pop==0 and n==0:continue
  assert pop==1000+10*n and food==20+2*n,(name,n,pop,food)
assert turn[-3:]==[20,20,20],"did not reach stable final state"
print("CAMPAIGN VERIFIED",mode,"20 turns",len(factions),"factions",len(cities),"cities",sorted(failed))
