"""Predeclared qualitative expectations, no tuning to autoresolve outputs."""
import json,pathlib,statistics,time
from tactical_reference import Tactical
from delegate_solver_v3 import Solver as V3
from delegate_solver_v2 import Solver as V2
S="3k_main_unit_metal_sabre_militia";J="3k_main_unit_wood_ji_militia";A="3k_main_unit_water_archer_militia";C="3k_main_unit_earth_mounted_sabre_militia"
def row(id,k=S,**kw):return dict(id=id,type_id=k,**kw)
def scene(name,a,b,d=200):return dict(battle_id=name,attacker=a,defender=b,initial_distance=d)
def case(n,a,b,d=200):return scene(n,a,b,d)
CASES=[
 case("mirror",[row("a")],[row("b")]),
 case("2v1",[row("a1"),row("a2")],[row("b")]),
 case("3v1",[row("a1"),row("a2"),row("a3")],[row("b")]),
 case("6v1",[row("a"+str(i)) for i in range(6)],[row("b")]),
 case("half_strength",[row("a",soldiers=80)],[row("b")]),
 case("wounded_same_count",[row("a",hp=48000)],[row("b")]),
 case("ji_sabre",[row("a",J)],[row("b")]),
 case("archer_ji",[row("a",A)],[row("b",J)]),
 case("empty_archer_ji",[row("a",A,ammo=0)],[row("b",J)]),
 case("cavalry_ji",[row("a",C)],[row("b",J)]),
 case("cavalry_sabre",[row("a",C)],[row("b")]),
 case("archers_screen",[row("a1"),row("a2",A)],[row("b1"),row("b2")]),
 case("empty_screen",[row("a1"),row("a2",A,ammo=0)],[row("b1"),row("b2")]),
 case("mixed_3v3",[row("a1",J),row("a2",A),row("a3",C)],[row("b1"),row("b2"),row("b3",A)]),
]
SEEDS=[19,29,47,71,101,131,173,211]
def compact(r,tactical=False):
 us=r["units" if tactical else "regiment_deltas"]
 return dict(winner=r["winner"],soldiers=[sum(u["after"] for u in us if u["side"]==s) for s in ("attacker","defender")],loss=[sum(u["casualties"] for u in us if u["side"]==s) for s in ("attacker","defender")],hp=[sum(u["hp_after"] for u in us if u["side"]==s) for s in ("attacker","defender")],seconds=r["seconds" if tactical else "simulated_time"])
def assert_valid(r,sc):
 before={x["id"]:x for x in sc["attacker"]+sc["defender"]}
 assert len(r["units"])==len(before)
 for u in r["units"]:
  assert u["before"]==u["after"]+u["casualties"]
  assert 0<=u["hp_after"]<=u["hp_before"]+1e-6
  assert 0<=u["hits"]<=u["shots"]
  assert u["shots"]+u["ammo_after"]==u["before"]*before[u["id"]].get("ammo",T.profile(u["type_id"])["ammo"])
 assert r["seconds"]<=900 and r["max_displacement"]>0
 if r["winner"] in ("attacker","defender"):
  assert all(u["state"]!="active" for u in r["units"] if u["side"]!=r["winner"])
def mean(xs):return statistics.mean(xs)
def summarize(rs):
 cs=[compact(r,True) for r in rs]
 return dict(wins={k:sum(c["winner"]==k for c in cs) for k in ("attacker","defender","draw",None)},mean_after=[mean(c["soldiers"][i] for c in cs) for i in (0,1)],min_after=[min(c["soldiers"][i] for c in cs) for i in (0,1)],max_after=[max(c["soldiers"][i] for c in cs) for i in (0,1)],mean_hp=[mean(c["hp"][i] for c in cs) for i in (0,1)],mean_seconds=mean(c["seconds"] for c in cs),shots=mean(sum(u["shots"] for u in r["units"]) for r in rs),reflections=mean(r["reflections"] for r in rs))
if __name__=="__main__":
 T=Tactical();v2=V2();v3=V3();out={};start=time.perf_counter()
 for sc in CASES:
  rs=[T.run(sc,s) for s in SEEDS]
  for r in rs:assert_valid(r,sc)
  a=compact(v3.resolve(sc));b=None
  # v2 disallows distributed wounds, do not invent a v2 result.
  try:b=compact(v2.resolve(sc))
  except ValueError:pass
  ts=summarize(rs);n=[sum(x["before"] for x in rs[0]["units"] if x["side"]==s) for s in ("attacker","defender")]
  e=lambda q:mean(abs(q["soldiers"][i]-ts["mean_after"][i])/n[i] for i in (0,1)) if q else None
  out[sc["battle_id"]]=dict(scenario=sc,tactical=ts,v3=a,v2=b,v3_loss_fraction_error=e(a),v2_loss_fraction_error=e(b),runs=rs)
  print(sc["battle_id"],json.dumps({k:v for k,v in out[sc["battle_id"]].items() if k not in ("scenario","runs")}),flush=True)
 def w(name,side):return out[name]["tactical"]["wins"][side]
 def h(name,i):return out[name]["tactical"]["mean_hp"][i]
 checks={"mirror_no_overwhelming_bias":abs(w("mirror","attacker")-w("mirror","defender"))<=6,"3v1_majority":w("3v1","attacker")>=6,"6v1_majority":w("6v1","attacker")>=6,"half_strength_defender_majority":w("half_strength","defender")>=6,"ammo_increases_enemy_damage":h("archer_ji",1)<h("empty_archer_ji",1),"spear_reduces_cavalry_survival":h("cavalry_ji",0)<h("cavalry_sabre",0),"spear_reflection_exercised":out["cavalry_ji"]["tactical"]["reflections"]>0,"screen_ammo_increases_enemy_damage":h("archers_screen",1)<h("empty_screen",1)}
 # Repeat and timestep sensitivity, not a tuning or acceptance trick.
 repeat=T.run(CASES[1],SEEDS[0]);assert repeat==out["2v1"]["runs"][0]
 convergence={}
 for sc in (CASES[0],CASES[7],CASES[9]):
  rs=[T.run(sc,s,dt=.25) for s in SEEDS[:3]]
  for r in rs:assert_valid(r,sc)
  convergence[sc["battle_id"]]=summarize(rs)
 summary=dict(status="INDEPENDENT_SYNTHETIC_TACTICAL_NOT_ORIGINAL_GAME",seeds=SEEDS,scenarios=len(CASES),tactical_runs=len(CASES)*len(SEEDS),fine_runs=9,checks=checks,mean_loss_fraction_error_v3=mean(x["v3_loss_fraction_error"] for x in out.values()),mean_loss_fraction_error_v2=mean(x["v2_loss_fraction_error"] for x in out.values() if x["v2_loss_fraction_error"] is not None),v3_majority_winner_agreement=sum(x["v3"]["winner"] in ("attacker","defender") and x["tactical"]["wins"][x["v3"]["winner"]]>len(SEEDS)/2 for x in out.values()),unresolved_tactical=sum(r["winner"] is None for x in out.values() for r in x["runs"]),seconds=time.perf_counter()-start,convergence=convergence)
 print("SUMMARY",json.dumps(summary),flush=True)
 pathlib.Path("evidence/tactical-comparison.json").write_text(json.dumps(dict(summary=summary,cases=out),indent=2))
 # Report failures, not silently promote the reference if physics checks fail.
