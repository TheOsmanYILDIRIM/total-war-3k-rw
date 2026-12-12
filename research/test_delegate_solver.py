import unittest,json,time,random,pathlib,copy
from delegate_solver import Solver,MAX_ROUNDS
S="3k_main_unit_metal_sabre_militia"
J="3k_main_unit_wood_ji_militia"
A="3k_main_unit_water_archer_militia"
C="3k_main_unit_earth_mounted_sabre_militia"
def row(id,kind=S,n=160,**kw):
 return dict(id=id,type_id=kind,max_soldiers=n,**kw)
def scene(a,b,d=0,id="test"):return dict(battle_id=id,attacker=a,defender=b,initial_distance=d)
def total(r,side):return sum(u["after"] for u in r["regiment_deltas"] if u["side"]==side)
class TestSolver(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.s=Solver()
 def valid(self,r):
  self.assertIn(r["winner"],("attacker","defender","draw"))
  self.assertLessEqual(r["rounds"],MAX_ROUNDS)
  for u in r["regiment_deltas"]:
   self.assertLessEqual(0,u["after"]);self.assertLessEqual(u["after"],u["before"])
   self.assertEqual(u["after"]+u["casualties"],u["before"])
   self.assertLessEqual(0,u["ammo_after"]);self.assertLessEqual(u["ammo_after"],u["ammo_before"])
 def test_determinism_and_order(self):
  s=scene([row("a"),row("b",J)],[row("c",C,40),row("d",A)],150)
  x=self.s.resolve(s);self.valid(x)
  self.assertEqual(x,self.s.resolve(s))
  s["attacker"].reverse();s["defender"].reverse()
  self.assertEqual(x,self.s.resolve(s))
 def test_unequal_armies(self):
  r=self.s.resolve(scene([row("a"+str(i)) for i in range(6)],[row("d")]))
  self.valid(r);self.assertEqual(r["winner"],"attacker")
  self.assertGreater(total(r,"attacker"),total(r,"defender"))
 def test_reverse_unequal(self):
  r=self.s.resolve(scene([row("a")],[row("d"+str(i)) for i in range(6)]))
  self.valid(r);self.assertEqual(r["winner"],"defender")
 def test_wounded_army(self):
  full=self.s.resolve(scene([row("a")],[row("d")]))
  hurt=self.s.resolve(scene([row("a",soldiers=32)],[row("d")]))
  self.valid(hurt);self.assertLessEqual(total(hurt,"attacker"),total(full,"attacker"))
  self.assertGreaterEqual(total(hurt,"defender"),total(full,"defender"))
 def test_archer_opening(self):
  yes=self.s.resolve(scene([row("a",A)],[row("d",J)],150))
  no=self.s.resolve(scene([row("a",A,ammo=0)],[row("d",J)],150))
  self.valid(yes);self.valid(no)
  self.assertLess(total(yes,"defender"),total(no,"defender"))
  self.assertLess(yes["regiment_deltas"][0]["ammo_after"],19)
  self.assertEqual(no["regiment_deltas"][0]["ammo_after"],0)
 def test_context_spear_counter(self):
  # From 2019 data: cavalry attacking Ji militia loses substantially more
  # contextual CP than cavalry attacking sword militia.
  self.assertLess(self.s.context(C,J,"attacker",True),self.s.context(C,S,"attacker",True))
  j=self.s.resolve(scene([row("a",C,40)],[row("d",J)]))
  s=self.s.resolve(scene([row("a",C,40)],[row("d",S)]))
  self.valid(j);self.valid(s)
  self.assertLessEqual(total(j,"attacker"),total(s,"attacker"))
 def test_missing_pair(self):
  with self.assertRaises(ValueError):
   self.s.resolve(scene([row("a","3k_main_general_earth_cao_cao",41)],[row("d","3k_main_hero_earth_cao_cao",1)]))
 def test_bad_input(self):
  for s in [scene([row("a",soldiers=161)],[row("d")]),scene([row("a")],[row("a")]),scene([row("a",ammo=1)],[row("d")]),scene([row("a",speed=-1)],[row("d")])]:
   with self.assertRaises(ValueError):self.s.resolve(s)
  s=scene([row("a")],[row("d")]);s["battle_type"]="settlement_generic_land"
  with self.assertRaises(ValueError):self.s.resolve(s)
 def test_mutation(self):
  # Distinct force-melee and base lookup are exercised using known archer pair.
  self.assertNotEqual(self.s.context(A,S,"attacker",True),self.s.context(A,S,"attacker",False))
 def test_invariants_random(self):
  rng=random.Random(2019)
  for i in range(60):
   a,b=[[row(f"{side}{k}",t,n,soldiers=rng.randint(1,n)) for k in range(rng.randint(1,5)) for t in [rng.choice([S,J,A,C])] for n in [40 if t==C else 160]] for side in ("a","d")]
   self.valid(self.s.resolve(scene(a,b,rng.choice([0,150]),str(i))))
def benchmark():
 s=Solver();cases={}
 for name,a,b,d in [("even",[row("a")],[row("d")],0),("six_vs_one",[row("a"+str(i)) for i in range(6)],[row("d")],0),("archer_vs_ji",[row("a",A)],[row("d",J)],150),("archer_empty",[row("a",A,ammo=0)],[row("d",J)],150),("cavalry_vs_ji",[row("a",C,40)],[row("d",J)],0),("cavalry_vs_sabre",[row("a",C,40)],[row("d",S)],0)]:
  cases[name]=s.resolve(scene(a,b,d,name))
 big=scene([row("a"+str(i),[S,J,A,C][i%4],40 if i%4==3 else 160) for i in range(18)],[row("d"+str(i),[S,J,A,C][i%4],40 if i%4==3 else 160) for i in range(18)],150,"army")
 start=time.perf_counter()
 for i in range(100):r=s.resolve(big)
 elapsed=time.perf_counter()-start
 evidence=dict(status="REFERENCE_SOLVER_TESTED_NOT_VANILLA_PARITY",cases=cases,benchmark={"battles":100,"regiments_per_side":18,"elapsed_seconds":elapsed,"last_result":r})
 pathlib.Path("evidence/solver-results.json").write_text(json.dumps(evidence,indent=2))
 print(json.dumps({"cases":{k:{"winner":v["winner"],"rounds":v["rounds"],"attacker_after":total(v,"attacker"),"defender_after":total(v,"defender")} for k,v in cases.items()},"benchmark_seconds":elapsed},indent=2))
if __name__=="__main__":
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestSolver))
 if not result.wasSuccessful():raise SystemExit(1)
 benchmark()
