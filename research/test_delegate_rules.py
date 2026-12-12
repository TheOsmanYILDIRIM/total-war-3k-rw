"""Tests use independently read source values; not an original engine test."""
import unittest,json, pathlib
from decimal import Decimal as D
from delegate_rules import Rules
class SourceRules(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.r=Rules("evidence")
 def test_parameters(self):
  r=self.r
  self.assertEqual(r.p("battle_timestep"),D(10))
  self.assertEqual(r.p("duel_base_chance"),D(".5"))
  self.assertEqual(r.p("duel_max_limit"),D(6))
  self.assertEqual(r.p("duel_refuse_variable"),D(150))
  self.assertEqual([r.p("battle_result_accuracy_"+s+"_prediction_variation") for s in ("very_low","low","moderate","high","very_high")],[D(0)]*5)
 def test_retreat_boundary(self):
  r=self.r
  self.assertTrue(r.base_retreat_threshold_crossed(".2"))
  self.assertFalse(r.base_retreat_threshold_crossed(".200000002980232"))
  self.assertFalse(r.base_retreat_threshold_crossed(".21"))
  self.assertFalse(r.retreat_time_condition(29))
  self.assertTrue(r.retreat_time_condition(30))
 def test_count_condition(self):
  r=self.r
  self.assertFalse(r.retreat_count_condition(4,3))
  self.assertTrue(r.retreat_count_condition(5,3))
  self.assertFalse(r.retreat_count_condition(3,3))
 def test_reinforcement_boundary(self):
  self.assertFalse(self.r.reinforcement_time_condition(59))
  self.assertTrue(self.r.reinforcement_time_condition(60))
 def test_unit_wipeout_boundary(self):
  self.assertTrue(self.r.unit_wipeout(".0499"))
  self.assertFalse(self.r.unit_wipeout(".05"))
  self.assertFalse(self.r.unit_wipeout("1"))
 def test_army_wipeout_boundary(self):
  self.assertTrue(self.r.army_wipeout(".951"))
  self.assertFalse(self.r.army_wipeout(".95"))
  self.assertFalse(self.r.army_wipeout(".949"))
 def test_alliance_two_conditions(self):
  r=self.r
  self.assertTrue(r.alliance_wipeout(21,4,100))
  self.assertFalse(r.alliance_wipeout(20,4,100))
  self.assertFalse(r.alliance_wipeout(100,5,100))
  self.assertIsNone(r.alliance_wipeout(100,0,100))
 def test_kps_bounds(self):
  r=self.r
  self.assertEqual(r.ranged_kps_cap(21),20)
  self.assertEqual(r.ranged_kps_cap(19),19)
  self.assertEqual(r.melee_kps_cap(120,2),100)
  self.assertEqual(r.melee_kps_cap(80,2),80)
  self.assertEqual(r.ammo_per_second_cap(301,100),300)
 def test_excess_melee(self):
  for flag in (True,False):
   self.assertEqual(self.r.excess_melee_scales(flag),dict(dealt_scale=D(".4"),received_scale=D(".2"),attackers_cap=2,receivers_cap=5))
 def test_chase_cap(self):
  self.assertEqual(self.r.chase_damage_cap(30,100),20)
  self.assertEqual(self.r.chase_damage_cap(10,100),10)
 def test_tower_base(self):
  self.assertEqual([self.r.tower_damage_base(i) for i in range(1,5)],[D("1"),D("1.1"),D("1.2"),D("1.3")])
 def test_kpc(self):
  self.assertEqual(self.r.kpc_class(301,100),"above_major")
  self.assertEqual(self.r.kpc_class(300,100),"between_thresholds")
  self.assertEqual(self.r.kpc_class(29,100),"below_minor")
  self.assertIsNone(self.r.kpc_class(100,0))
 def get(self,battle,side,human=False,enemy=False,cls="inf_spr",difficulty=""):
  return self.r.modifier_rows(battle_key=battle,side=side,own_human=human,enemy_human=enemy,own_difficulty=difficulty,unit_class=cls)
 def test_ai_field_battle(self):
  rows=self.get("generic_battle","attacker")
  self.assertEqual({(x["bonus"],x["value"]) for x in rows},{("unit_melee_kps_multiplier","1"),("unit_missile_kps_multiplier","1")})
  self.assertEqual({x["player_type"] for x in rows},{"any"})
 def test_ambush_side_selection(self):
  a=self.get("ambush_generic","attacker");d=self.get("ambush_generic","defender")
  self.assertIn(("3k_ambush_kps_multiplier_bonus","0.1"),{(x["group"],x["value"]) for x in a})
  self.assertNotIn("3k_ambush_kps_multiplier_bonus",{x["group"] for x in d})
  self.assertIn(("unit_retreat_mod","0"),{(x["bonus"],x["value"]) for x in d})
  self.assertIn(("unit_missile_kps_multiplier","-0.2"),{(x["bonus"],x["value"]) for x in d})
 def test_siege_class_target(self):
  art=self.get("settlement_generic_land","attacker",cls="art_siege");inf=self.get("settlement_generic_land","attacker")
  self.assertIn(("3k_siege_artillery_multiplier_bonus","0.5"),{(x["group"],x["value"]) for x in art})
  self.assertNotIn("3k_siege_artillery_multiplier_bonus",{x["group"] for x in inf})
  d=self.get("settlement_generic_land","defender")
  self.assertIn("3k_siege_major_kps_multiplier_bonus",{x["group"] for x in d})
 def test_human_ai_difficulty(self):
  h=self.get("generic_battle","attacker",human=True,difficulty="hard")
  self.assertIn("human_vs_ai_hard",{x["player_type"] for x in h})
  self.assertNotIn("human_vs_ai_easy",{x["player_type"] for x in h})
  self.assertEqual({x["value"] for x in h if x["player_type"]=="human_vs_ai_hard"},{"0"})
 def test_invalid_inputs(self):
  for x in ("NaN","-1","1.01",True,0.2):
   with self.subTest(x=x):
    with self.assertRaises(ValueError):self.r.unit_wipeout(x)
  with self.assertRaises(ValueError):self.r.retreat_count_condition(-1,0)
  with self.assertRaises(ValueError):self.r.alliance_wipeout(1,2,1)
  with self.assertRaises(ValueError):self.get("unknown","attacker")
  with self.assertRaises(ValueError):self.r.tower_damage_base(5)
 def test_mutation_detects_boundary(self):
  # Same real table; deliberately alter in-memory parameter only.
  r=Rules("evidence");r.params["autoresolver_unit_wipe_out_threshold"]=D(".06")
  self.assertTrue(r.unit_wipeout(".05"))
  self.assertFalse(self.r.unit_wipeout(".05"))
if __name__=="__main__":unittest.main(verbosity=2)
