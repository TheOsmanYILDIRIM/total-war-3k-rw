"""Verified table lookup and coverage. No battle algorithm is claimed.
Run after extract_3k_ccp.py. All numeric values come from the pinned snapshot."""
import csv,hashlib,json,math,pathlib,collections
from decimal import Decimal
E=pathlib.Path("evidence")
PILOT=["3k_main_unit_metal_sabre_militia","3k_main_unit_wood_ji_militia","3k_main_unit_water_archer_militia","3k_main_unit_earth_mounted_sabre_militia","3k_main_general_earth_cao_cao","3k_main_hero_earth_cao_cao"]
def table(n):
 with (E/(n+".tsv")).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f,delimiter="\t"))
def index(rows,keys):
 out={}
 for r in rows:
  k=tuple(r[x] for x in keys)
  if k in out:raise ValueError(("duplicate",keys,k))
  out[k]=r
 return out
def number(s):
 v=Decimal(s)
 if not v.is_finite():raise ValueError("nonfinite "+s)
 return v
class Catalog:
 def __init__(self):
  self.start=index(table("ccp_starting_values"),["unit_key"])
  self.base=index(table("ccp_unit_vs_unit_deltas"),["attacker","defender"])
  self.melee=index(table("ccp_unit_vs_unit_force_melee_deltas"),["attacker","defender"])
  self.over=index(table("ccp_delta_overrides"),["attacker","defender","is_ranged_in_melee_result"])
  self.main=index(table("main_units"),["unit"])
 def pair(self,a,b,force_melee=False):
  mode="1" if force_melee else "0"
  r=(self.melee if force_melee else self.base).get((a,b))
  if r is None:raise KeyError(("missing matchup",a,b,mode))
  o=self.over.get((a,b,mode))
  result={}
  for side in ("attacker","defender"):
   raw=number(r["cp_delta_vs_"+side])
   ov=number(o["cp_delta_override_vs_"+side]) if o else Decimal(-1)
   result[side]={"base":str(raw),"override":None if ov==-1 else str(ov),"effective":str(raw if ov==-1 else ov)}
  return result
def main():
 m=json.loads((E/"manifest.json").read_text())
 for t in m["tables"]:
  assert hashlib.sha256((E/(t["table"]+".tsv")).read_bytes()).hexdigest()==t["tsv_sha256"]
  assert len(table(t["table"]))==t["rows"]
 c=Catalog(); assert len(c.start)==272 and len(c.base)==68984 and len(c.melee)==28710 and len(c.over)==576
 keys={k[0] for k in c.start};assert len(table("campaign_variables"))==85
 for a,b in c.base:
  assert a in keys and b in keys
  assert (b,a) in c.base
 for a,b in c.melee:assert a in keys and b in keys
 assert all((k,) in c.main for k in PILOT)
 for k in PILOT:
  for f in ("melee_cp","missile_cp"):assert number(c.main[(k,)][f])>=0
 # Independent source anchors from historical XML, plus override behavior.
 assert number(c.start[(PILOT[4],)]["starting_ccp_value"])==Decimal("274.51202392578125")
 assert c.pair(PILOT[4],PILOT[4])["defender"]["effective"]=="185.88587951660156"
 a="3k_main_unit_water_defenders_of_earth";b=PILOT[4]
 v=c.pair(a,b);assert v["attacker"]["effective"]=="806.996618" and v["defender"]["override"] is None
 try:c.pair("missing",b)
 except KeyError:pass
 else:raise AssertionError("missing matchup silently substituted")
 pil=[]
 for a in PILOT:
  for b in PILOT:
   if (a,b) in c.base:pil.append({"attacker":a,"defender":b,"base":c.pair(a,b),"force_melee":c.pair(a,b,True) if (a,b) in c.melee else None})
 result={"status":"DATA_LOOKUP_VERIFIED","algorithm_status":"NOT_RECONSTRUCTED","source_commit":m["source_commit"],"total_tables":len(m["tables"]),"total_rows":sum(t["rows"] for t in m["tables"]),"matrix":{"base":len(c.base),"force_melee":len(c.melee),"possible":len(keys)**2,"missing_base":len(keys)**2-len(c.base),"override_rows":len(c.over)},"pilot_units":[{"id":k,"starting_ccp":c.start[(k,)]["starting_ccp_value"],"melee_cp":c.main[(k,)]["melee_cp"],"missile_cp":c.main[(k,)]["missile_cp"]} for k in PILOT],"pilot_matchups":pil,"unmatched_override_count":sum((a,b) not in (c.melee if mode=="1" else c.base) for a,b,mode in c.over)}
 (E/"catalog-audit.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=="__main__":main()
