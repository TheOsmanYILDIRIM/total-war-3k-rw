import unittest,random,math,itertools,json,pathlib,time,copy
from delegate_solver_v3 import Solver,casualties,armour_damage
from test_delegate_solver_v2 import S,J,A,C,row,scene,flip,total,TYPES
class Test(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.s=Solver()
 def valid(self,r):
  self.assertFalse(r["apply_allowed"]);self.assertFalse(r["calibrated_vanilla"])
  for u in r["regiment_deltas"]:
   self.assertEqual(u["before"],u["after"]+u["casualties"])
   self.assertTrue(0<=u["hp_after"]<=u["hp_before"]+1e-5)
   self.assertTrue(0<=u["ammo_after"]<=u["ammo_before"])
   self.assertEqual(u["after"]==0,u["state"]=="destroyed")
   self.assertEqual(u["after"]==0,u["hp_after"]==0)
   self.assertLessEqual(u["hp_per_entity_after"],self.s.profile(u["type_id"]).hp+1e-5)
 def test_math(self):
  self.assertAlmostEqual(casualties(160,48000,96000),56.5685424949)
  self.assertEqual(armour_damage(100,20,40),90)
  self.assertEqual(armour_damage(100,20,200),20)
 def test_independent_hp(self):
  u=self.s.build(row("a",S,hp=48000),"attacker")
  self.assertEqual(u.men,160);self.assertEqual(u.hp,48000)
  u.hp=24000;self.assertAlmostEqual(u.men,103.4314575051)
 def test_pair_matrix_and_mirror(self):
  for a,b in itertools.product(TYPES,repeat=2):
   x=scene([row("a",a)],[row("d",b)],200)
   u=self.s.resolve(x);v=self.s.resolve(flip(x));self.valid(u);self.valid(v)
   self.assertEqual(u["pair_forecasts"],4)
   self.assertEqual({q["id"]:q["hp_after"] for q in u["regiment_deltas"]},{q["id"]:q["hp_after"] for q in v["regiment_deltas"]})
 def test_cp_not_damage(self):
  from dataclasses import replace
  a=self.s.build(row("a",S),"attacker");b=self.s.build(row("b",J),"defender")
  x=self.s.melee_pair(a,b);a.p=replace(a.p,melee_cp=999999)
  self.assertEqual(x,self.s.melee_pair(a,b))
 def test_transfer(self):
  a,b,c=[self.s.build(row(x,S),"attacker") for x in ("a","b","c")]
  a.hp*=.2;b.hp*=.6
  before=sum(u.hp for u in (a,b,c));moved=self.s.transfer([a,b,c])
  self.assertGreater(moved,0);self.assertAlmostEqual(before,sum(u.hp for u in (a,b,c)))
  self.assertGreater(a.hp,a.initial_hp*.2)
 def test_skirmish(self):
  self.assertAlmostEqual(self.s.skirmish_fraction(1.1),.29)
  self.assertEqual(self.s.skirmish_fraction(3),.9)
 def test_ranged_ammo_and_strength(self):
  a=self.s.resolve(scene([row("a",A)],[row("b",J)],200))
  b=self.s.resolve(scene([row("a",A,ammo=0)],[row("b",J)],200))
  self.assertGreater(a["regiment_deltas"][0]["shots"],0)
  self.assertEqual(b["regiment_deltas"][0]["shots"],0)
  self.assertLess(total(a,"defender","hp_after"),total(b,"defender","hp_after"))
  for n in (3,6,18):
   r=self.s.resolve(scene([row("a"+str(i),S) for i in range(n)],[row("b",S)],0))
   self.assertEqual(r["winner"],"attacker")
 def test_near_zero_mirror_terminates(self):
  for k in ("3k_main_unit_earth_jian_cavalry_captain","3k_main_unit_wood_imperial_defenders","3k_ytr_unit_water_archery_masters"):
   r=self.s.resolve(scene([row("a",k)],[row("b",k)],200))
   self.valid(r);self.assertEqual(r["winner"],"draw");self.assertEqual(r["reason"],"no_active_regiments")
 def test_invalid(self):
  for s in (scene([row("a",S,hp=1000000)],[row("b")]),scene([row("a")],[row("a")]),scene([row("a","3k_main_hero_earth_cao_cao")],[row("b")])):
   with self.assertRaises(ValueError):self.s.resolve(s)
 def test_random(self):
  rng=random.Random(2019)
  for i in range(600):
   a,b=[[row(side+str(j),k,soldiers=rng.randint(1,self.s.profile(k).n),ammo=rng.randint(0,self.s.profile(k).ammo)) for j in range(rng.randint(1,8)) for k in [rng.choice(TYPES)]] for side in ("a","b")]
   sc=scene(a,b,rng.choice([0,100,200,300]));r=self.s.resolve(sc);self.valid(r)
   if i%10==0:
    f=self.s.resolve(flip(sc));self.assertEqual({u["id"]:u["hp_after"] for u in r["regiment_deltas"]},{u["id"]:u["hp_after"] for u in f["regiment_deltas"]})
def report():
 s=Solver();types=[];excluded={}
 for k in sorted(s.start):
  try:s.profile(k);types.append(k)
  except (ValueError,KeyError) as e:excluded[k]=str(e)
 matrix={};reasons={};mirror_mismatch=0
 for i,a in enumerate(types):
  for b in types[i:]:
   sc=scene([row("a",a)],[row("b",b)],200);r=s.resolve(sc);f=s.resolve(flip(sc))
   reasons[r["reason"]]=reasons.get(r["reason"],0)+1
   if {u["id"]:u["hp_after"] for u in r["regiment_deltas"]}!={u["id"]:u["hp_after"] for u in f["regiment_deltas"]}:mirror_mismatch+=1
   matrix[a+"|"+b]={"winner":r["winner"],"reason":r["reason"],"after":[u["after"] for u in r["regiment_deltas"]],"hp":[u["hp_after"] for u in r["regiment_deltas"]]}
 assert not mirror_mismatch,mirror_mismatch
 cases={}
 for name,a,b,d in [("mirror",[row("a",S)],[row("b",S)],0),("six",[row("a"+str(i),S) for i in range(6)],[row("b",S)],0),("archer",[row("a",A)],[row("b",J)],200),("empty",[row("a",A,ammo=0)],[row("b",J)],200),("cav_ji",[row("a",C)],[row("b",J)],0),("cav_sabre",[row("a",C)],[row("b",S)],0)]:
  cases[name]=s.resolve(scene(a,b,d))
 ext=[]
 for q in json.loads(pathlib.Path("research/external_observations.json").read_text())["manual"]["cases"]:
  try:
   a,b=q["a"],q["b"];pa,pb=s.profile(a),s.profile(b)
   r=s.resolve(scene([row("a",a)],[row("b",b)],pa.radius if "azure_dragons" in a else pb.radius if "azure_dragons" in b else 0))
   win=a if r["winner"]=="attacker" else b if r["winner"]=="defender" else r["winner"]
   ext.append(dict(q,predicted=win,match=win==q["winner"],after=[u["after"] for u in r["regiment_deltas"]]))
  except (ValueError,KeyError) as e:ext.append(dict(q,unsupported=str(e)))
 big=scene([row("a"+str(i),TYPES[i%4]) for i in range(18)],[row("b"+str(i),TYPES[(i+1)%4]) for i in range(18)],200)
 t=time.perf_counter()
 for _ in range(100):s.resolve(big)
 out=dict(status="RESEARCH_ONLY_NOT_VANILLA_CALIBRATED",eligible=len(types),excluded=excluded,unordered_cases=len(matrix),ordered_simulations=2*len(matrix),mirror_mismatch=mirror_mismatch,reasons=reasons,random_cases=600,random_flips=60,original_delegate_calibration_cases=0,manual_secondary=ext,cases=cases,benchmark_100_seconds=time.perf_counter()-t)
 pathlib.Path("evidence/solver-v3-results.json").write_text(json.dumps(out,indent=2));pathlib.Path("evidence/solver-v3-matrix.json").write_text(json.dumps(matrix))
 print(json.dumps({k:v for k,v in out.items() if k not in ("excluded","cases")},indent=2))
 print("PILOT",json.dumps({k:[v["winner"],[u["after"] for u in v["regiment_deltas"]]] for k,v in cases.items()}))
if __name__=="__main__":
 r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Test))
 if not r.wasSuccessful():raise SystemExit(1)
 report()
