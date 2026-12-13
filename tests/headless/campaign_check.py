"""Cross-sample barrier, conservation and negative-control gate."""
import json,pathlib,sys
r=json.loads(pathlib.Path("evidence/runtime-result.json").read_text())
mode=sys.argv[1];checks={x["id"]:x for x in r["checks"]}
assert r["complete"],"engine observations incomplete"
failed={k for k,v in checks.items() if not v["passed"]}
assert failed==({"a_treasury","b_treasury"} if mode=="negative" else set()),failed
v=lambda k:checks[k]["observed"]
turn=v("controller_turn");a=v("a_applied");b=v("b_applied")
assert all(x in range(21) for x in turn) and all(x<=y for x,y in zip(turn,turn[1:]))
assert all(t<=x<=t+1 and t<=y<=t+1 for t,x,y in zip(turn,a,b)),"commit before both acknowledged"
assert any(t==0 and ar==1 and br==0 and x==0 and y==0 for t,ar,br,x,y in zip(turn,v("a_ready"),v("b_ready"),a,b)),"no observed waiting barrier"
assert all(x==y==0 for x,y,t in zip(a,b,turn) if t==0) or all(x<=1 and y<=1 for x,y,t in zip(a,b,turn) if t==0)
for u in ("a","b"):
 for n,pop,food in zip(v(u+"_applied"),v(u+"_population"),v(u+"_food")):
  if pop==0 and n==0:continue
  assert pop==1000+10*n and food==20+2*n,(u,n,pop,food)
assert turn[-3:]==[20,20,20],"did not reach stable final state"
print("CAMPAIGN VERIFIED",mode,"20 turns", "observed barrier", "independent expected values",sorted(failed))
