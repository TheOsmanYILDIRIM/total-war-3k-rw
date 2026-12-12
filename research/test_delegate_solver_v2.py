"""Independent source anchors, metamorphic and scenario regressions."""
import unittest,random,json,time,pathlib,copy,statistics,itertools
from delegate_solver_v2 import Solver,MAX_ROUNDS
from delegate_solver import Solver as Old
S="3k_main_unit_metal_sabre_militia";J="3k_main_unit_wood_ji_militia";A="3k_main_unit_water_archer_militia";C="3k_main_unit_earth_mounted_sabre_militia"
TYPES=[S,J,A,C]
def row(id,kind=S,**kw):return dict(id=id,type_id=kind,**kw)
def scene(a,b,d=0,id="test"):return dict(battle_id=id,attacker=a,defender=b,initial_distance=d)
def total(r,side,field="after"):return sum(u[field] for u in r["regiment_deltas"] if u["side"]==side)
def compact(r):return dict(winner=r["winner"],rounds=r["rounds"],after=[total(r,x) for x in ("attacker","defender")],hp=[total(r,x,"hp_after") for x in ("attacker","defender")] if "hp_after" in r["regiment_deltas"][0] else None)
def flip(s):
 t=copy.deepcopy(s);t["attacker"],t["defender"]=t["defender"],t["attacker"];return t
class Test(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.s=Solver()
 def valid(self,r):
  self.assertLessEqual(r["rounds"],MAX_ROUNDS)
  for u in r["regiment_deltas"]:
   self.assertEqual(u["after"]+u["casualties"],u["before"])
   self.assertTrue(0<=u["hp_after"]<=u["hp_before"]+1e-5)
   self.assertTrue(0<=u["after"]<=u["before"])
   self.assertTrue(0<=u["ammo_after"]<=u["ammo_before"])
   self.assertEqual(u["after"]==0,u["state"]=="destroyed")
  self.assertEqual(r["apply_allowed"],r["winner"] is not None)
  if r["winner"] is None:self.assertIn(r["reason"],("round_limit","stalemate"))
  if r["winner"] in ("attacker","defender"):
   other="defender" if r["winner"]=="attacker" else "attacker"
   self.assertFalse(any(u["side"]==other and u["state"]=="active" for u in r["regiment_deltas"]))
 def test_source_anchors(self):
  s,j,a,c=[self.s.profile(k) for k in TYPES]
  self.assertEqual([(u.n,u.hp) for u in (s,j,a,c)],[(160,600),(160,600),(160,337.5),(40,1680)])
  self.assertEqual((s.melee_base,s.melee_ap,s.melee_interval,s.armour,s.shield,s.evasion,s.block),(23,6,2,20,2,38,50))
  self.assertEqual((j.melee_base,j.melee_ap,j.anti_cav,j.melee_interval,j.reflector),(25,25,5,3,True))
  self.assertEqual((a.ranged_base,a.ranged_ap,a.radius,a.ammo,a.reload),(25,20,200,19,5))
  self.assertEqual((c.block,c.speed),(65,6.5))
 def test_all_16_mirror_pairs(self):
  for a,b in itertools.product(TYPES,repeat=2):
   s=scene([row("a",a)],[row("b",b)],200)
   x=self.s.resolve(s);y=self.s.resolve(flip(s));self.valid(x);self.valid(y)
   for u,v in zip(sorted(x["regiment_deltas"],key=lambda u:u["id"]),sorted(y["regiment_deltas"],key=lambda u:u["id"])):
    self.assertEqual(u["hp_after"],v["hp_after"])
   if a==b:self.assertEqual(total(x,"attacker"),total(x,"defender"))
 def test_frontage_and_timeout(self):
  from unittest.mock import patch
  a=self.s.build(row("a",S),"attacker");c=self.s.build(row("c",C),"defender")
  self.assertGreater(self.s.frontage(c)/c.men,self.s.frontage(a)/a.men)
  with patch("delegate_solver_v2.MAX_ROUNDS",1):
   r=self.s.resolve(scene([row("a")],[row("d")],200))
   self.assertIsNone(r["winner"]);self.assertFalse(r["apply_allowed"]);self.assertEqual(r["reason"],"round_limit")
 def test_damage_and_shield(self):
  s=self.s.build(row("s",S),"attacker");j=self.s.build(row("j",J),"defender");a=self.s.build(row("a",A),"attacker")
  self.assertGreater(self.s.missile_rate(a,j),self.s.missile_rate(a,s))
  self.assertGreater(s.p.hp,a.p.hp)
 def test_cavalry_counter(self):
  c=self.s.build(row("c",C),"attacker");j=self.s.build(row("j",J),"defender")
  self.assertLess(self.s.context(C,J,True),self.s.context(C,S,True))
  hit,reflect=self.s.charge_hit(c,j);self.assertEqual(hit,0);self.assertGreater(reflect,0)
  c2=self.s.build(row("c",C),"attacker");s=self.s.build(row("s"),"defender")
  hit,reflect=self.s.charge_hit(c2,s);self.assertGreater(hit,0);self.assertEqual(reflect,0)
  rj=self.s.resolve(scene([row("a",C)],[row("b",J)]));rs=self.s.resolve(scene([row("a",C)],[row("b",S)]))
  self.assertLessEqual(total(rj,"attacker","hp_after"),total(rs,"attacker","hp_after"))
  self.assertGreaterEqual(total(rj,"defender","hp_after"),total(rs,"defender","hp_after"))
 def test_archer_support_after_contact(self):
  full=self.s.resolve(scene([row("a"),row("r",A)],[row("d"),row("e")],200))
  empty=self.s.resolve(scene([row("a"),row("r",A,ammo=0)],[row("d"),row("e")],200))
  r=next(u for u in full["regiment_deltas"] if u["id"]=="r")
  self.assertGreater(r["support_shots"],0);self.assertGreater(r["ranged_damage"],0);self.assertLess(r["ammo_after"],19)
  self.assertLess(total(full,"defender","hp_after"),total(empty,"defender","hp_after"))
 def test_strength_ladder(self):
  results=[]
  for n in (1,2,3,4,6,12,18):
   r=self.s.resolve(scene([row("a"+str(i)) for i in range(n)],[row("d")]))
   self.valid(r);results.append(total(r,"defender","hp_after"))
   if n>=3:self.assertEqual(r["winner"],"attacker")
  self.assertEqual(results,sorted(results,reverse=True))
 def test_wounded_ladder(self):
  results=[]
  for n in (40,80,120,160):
   r=self.s.resolve(scene([row("a",soldiers=n)],[row("d")]))
   self.valid(r);results.append(total(r,"defender","hp_after"))
  self.assertEqual(results,sorted(results,reverse=True))
 def test_actual_hp_not_just_count(self):
  s=self.s.build(row("s",C),"attacker");j=self.s.build(row("j",J),"defender")
  self.assertAlmostEqual(s.hp,67200);self.assertAlmostEqual(j.hp,96000)
  self.assertGreater(s.p.hp,j.p.hp)
 def test_repeat_and_reorder(self):
  s=scene([row("x",J),row("z",A),row("y",C)],[row("a"),row("b",A)],150)
  r=self.s.resolve(s)
  s["attacker"].reverse();s["defender"].reverse();self.assertEqual(r,self.s.resolve(s))
 def test_invalid(self):
  for s in (scene([row("a",soldiers=161)],[row("b")]),scene([row("a",hp=1)],[row("b")]),scene([row("a",ammo=100)],[row("b")]),scene([row("a")],[row("a")]),scene([row("a","3k_main_hero_earth_cao_cao")],[row("b")])):
   with self.assertRaises(ValueError):self.s.resolve(s)
 def test_source_context_effect(self):
  # Negative-control: removing the directional correction changes a matchup.
  other=Solver(context_weight=0)
  s=scene([row("a",C)],[row("b",J)])
  self.assertNotEqual(self.s.resolve(s),other.resolve(s))
 def test_seeded_random_1200(self):
  rng=random.Random(2019)
  for i in range(1200):
   a,b=[[row(side+str(j),k,soldiers=rng.randint(max(1,self.s.profile(k).n//4),self.s.profile(k).n),ammo=rng.randint(0,self.s.profile(k).ammo)) for j in range(rng.randint(1,8)) for k in [rng.choice(TYPES)]] for side in ("a","d")]
   s=scene(a,b,rng.choice([0,100,200,300]),str(i));r=self.s.resolve(s);self.valid(r)
   if i%10==0:
    rr=self.s.resolve(flip(s));self.valid(rr)
    x={u["id"]:u["hp_after"] for u in r["regiment_deltas"]};y={u["id"]:u["hp_after"] for u in rr["regiment_deltas"]}
    for key in x:self.assertAlmostEqual(x[key],y[key],places=4)
def report():
 s=Solver();old=Old();cases={}
 def convert(v):
  x=copy.deepcopy(v)
  for u in x["attacker"]+x["defender"]:u.setdefault("max_soldiers",s.profile(u["type_id"]).n)
  return x
 for name,a,b,d in [
 ("sabre_mirror",[row("a")],[row("d")],0),("sabre_6v1",[row("a"+str(i)) for i in range(6)],[row("d")],0),
 ("archer_ji",[row("a",A)],[row("d",J)],200),("archer_empty",[row("a",A,ammo=0)],[row("d",J)],200),
 ("cav_ji",[row("a",C)],[row("d",J)],0),("cav_sabre",[row("a",C)],[row("d",S)],0),
 ("mixed_screen",[row("a"),row("r",A)],[row("d"),row("e")],200),("mixed_empty",[row("a"),row("r",A,ammo=0)],[row("d"),row("e")],200)]:
  sc=scene(a,b,d,name);cases[name]={"v01":compact(old.resolve(convert(sc))),"v02":compact(s.resolve(sc)),"details":s.resolve(sc)}
 # Secondary manual battle checks: not training data and not Delegate validation.
 observations=json.loads(pathlib.Path("research/external_observations.json").read_text())
 external=[]
 for case in observations["manual"]["cases"]:
  a,b=case["a"],case["b"]
  try:
   pa,pb=s.profile(a),s.profile(b)
   distance=pa.radius if "azure_dragons" in a else pb.radius if "azure_dragons" in b else 0
   r=s.resolve(scene([row("a",a)],[row("d",b)],distance,"manual_secondary"))
   win=a if r["winner"]=="attacker" else b if r["winner"]=="defender" else r["winner"]
   external.append(dict(case,model=compact(r),model_winner=win,direction_match=win==case["winner"],assumed_max=[pa.n,pb.n],assumed_distance=distance))
  except (ValueError,KeyError) as e:external.append(dict(case,unsupported=str(e)))
 # Widen coverage beyond four pilot units: all eligible original profiles; 
 # no silent skipping of unsupported units. Pair samples use known matrix.
 eligible=[];unsupported={}
 for k in sorted(s.start):
  try:s.profile(k);eligible.append(k)
  except (KeyError,ValueError) as e:unsupported[k]=str(e)
 rng=random.Random(2027);pairs=[(a,b) for a in eligible for b in eligible if (a,b) in s.matrix and (b,a) in s.matrix and (a,a) in s.matrix and (b,b) in s.matrix]
 count=0;fails=[];draws=0;reasons={};outliers=[];matrix_outcomes={}
 for a,b in pairs:
  try:
   r=s.resolve(scene([row("a",a)],[row("d",b)],200))
   for u in r["regiment_deltas"]:
    assert 0<=u["after"]<=u["before"] and 0<=u["hp_after"]<=u["hp_before"]+1e-5
   draws+=r["winner"]=="draw";count+=1
   reasons[r["reason"]]=reasons.get(r["reason"],0)+1
   if r["reason"]!="no_active_regiments" and len(outliers)<30:outliers.append({"a":a,"b":b,**compact(r),"reason":r["reason"]})
   matrix_outcomes[a+"|"+b]={"winner":r["winner"],"reason":r["reason"],"a":r["regiment_deltas"][0]["after"],"b":r["regiment_deltas"][1]["after"]}
  except Exception as e:fails.append([a,b,str(e)])
 assert not fails,fails[:10]
 big=scene([row("a"+str(i),TYPES[i%4]) for i in range(18)],[row("d"+str(i),TYPES[(i+1)%4]) for i in range(18)],200,"big")
 start=time.perf_counter()
 for _ in range(100):s.resolve(big)
 duration=time.perf_counter()-start
 result=dict(status="PHYSICAL_RECONSTRUCTION_NOT_VANILLA_CALIBRATED",cases=cases,original_outcome_cases=0,partial_delegate_observations=len(observations["delegate"]),manual_secondary_checks=external,eligible_types=len(eligible),excluded_types=unsupported,random_pilot_battles=1200,mirrored_pilot_battles=120,wide_pair_battles=count,wide_pair_draws=draws,wide_failures=fails,wide_pair_reasons=reasons,wide_outliers=outliers,benchmark={"battles":100,"regiments_per_side":18,"seconds":duration})
 pathlib.Path("evidence/solver-v2-results.json").write_text(json.dumps(result,indent=2))
 pathlib.Path("evidence/solver-v2-matrix.json").write_text(json.dumps(matrix_outcomes,separators=(",",":")))
 assert count==len(pairs)
 print(json.dumps({**{k:v for k,v in result.items() if k not in ("cases","excluded_types")},"cases":{k:{i:v[i] for i in ("v01","v02")} for k,v in cases.items()}},indent=2))
if __name__=="__main__":
 r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Test))
 if not r.wasSuccessful():raise SystemExit(1)
 report()
