import json, pathlib, sys
r=json.loads(pathlib.Path("evidence/runtime-result.json").read_text())
assert r["complete"],"incomplete live engine samples"
c={x["id"]:x for x in r["checks"]}
failed={k for k,v in c.items() if not v["passed"]}
assert failed==({"fa_treasury","fb_treasury"} if sys.argv[1]=="negative" else set()),failed
v=lambda k:c[k]["observed"]
turn=v("controller_turn")
assert turn[-3:]==[20,20,20]
assert all(a<=b for a,b in zip(turn,turn[1:]))
for id in ("a","b","c","fa","fb"):
    assert all(t<=x<=t+1 for t,x in zip(turn,v(id+"_applied")))
for f,city in (("fa","a"),("fa","c"),("fb","b")):
    assert all(x<=y for x,y in zip(v(f+"_applied"),v(city+"_applied")))
print("S03 LIVE OBSERVATIONS VERIFIED",sys.argv[1],sorted(failed))
