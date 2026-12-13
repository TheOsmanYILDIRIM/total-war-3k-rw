"""Validate real engine samples; fixture expectations independent of INI implementation."""
import json,pathlib,sys
r=json.loads(pathlib.Path("evidence/runtime-result.json").read_text())
mode=sys.argv[1];checks={x["id"]:x for x in r["checks"]}
assert r["complete"],"engine observations incomplete"
failed={k for k,v in checks.items() if not v["passed"]}
assert failed==({"a_treasury","b_treasury","c_treasury"} if mode=="negative" else set()),failed
v=lambda k:checks[k]["observed"]
turn=v("controller_turn")
assert all(x in range(21) for x in turn) and all(x<=y for x,y in zip(turn,turn[1:]))
for u in ("a","b","c","fa","fb"):
 assert all(t<=x<=t+1 for t,x in zip(turn,v(u+"_applied"))),(u,"ack barrier")
for f, cities in (("fa",("a","c")),("fb",("b",))):
 for u in cities:
  assert all(x<=y for x,y in zip(v(f+"_applied"),v(u+"_applied"))),(f,u,"faction ack before city")
assert any(t==0 and ar==1 and br==0 and a==b==c==0 for t,ar,br,a,b,c in zip(turn,v("fa_ready"),v("fb_ready"),v("a_applied"),v("b_applied"),v("c_applied"))),"no observed waiting barrier"
for u in ("a","b","c"):
 for n,pop,food in zip(v(u+"_applied"),v(u+"_population"),v(u+"_food")):
  if pop==0 and n==0:continue
  assert pop==1000+10*n and food==20+2*n,(u,n,pop,food)
assert turn[-3:]==[20,20,20],"did not reach stable final state"
print("CAMPAIGN VERIFIED",mode,"20 turns, 2 factions, 3 cities",sorted(failed))
