"""Public historical Assembly Kit factual stats; no raw game files redistributed."""
import concurrent.futures,csv,hashlib,json,pathlib,urllib.request,xml.etree.ElementTree as ET
SRC="https://raw.githubusercontent.com/ZadesSC/tt3k_dw9_dave/ec51ef441d6645b0e3fff499dee4e0f19ebda477/db/"
FILES={
  "campaign_variables": "ec408f2bee60d74529f4984b020b9ded721cfa2b",
  "campaigns_campaign_variables_junctions": "3eda86c36b090ebbed8a2f1c05859445ff54cb1a",
  "ccp_balance_values": "e0730a83625005918b4dadc7198c04090862b825",
  "ccp_benchmark_units": "57a8f364dc2542d468f4e3956d0eb91229f0a692",
  "ccp_campaign_ground_types_to_ground_type_modifier_junctions": "1fe40b04a734c920262e64229544dba7dc3d89f7",
  "ccp_delta_overrides": "c1166e09046ac07d7348e017e9189a0a8c1fa7ec",
  "ccp_situation_deltas": "c09aede30c498c1db1c79f4964603248989c4626",
  "ccp_situational_deltas": "c865682d9ea075afd0f7800ce99e09fd200784d7",
  "ccp_starting_values": "8da4e7fb1d63e707b26cdd2b4ae3029f28783e3e",
  "ccp_unit_vs_unit_deltas": "e27f041b906b5f985afb662687cdda8d76c48476",
  "ccp_unit_vs_unit_force_melee_deltas": "716da4de57326c393767cbfecc0e49739355085f",
  "ccp_units_to_benchmark_units_junctions": "6ddd12ece0f4c684bdf04f77dd335ee298272722",
  "land_units": "cf8d0c745658dda1a9cefa4cdb903b8c9753c948",
  "main_units": "1b5e06107ee569d61ac8f42e0b512a6173bcd0f7",
  "unit_abilities": "e7e1337ff4b75c48c8d94dca9f4e09860715b6ea"
}
OUT=pathlib.Path("evidence");OUT.mkdir(exist_ok=True)
def fetch(item):
 name,sha=item
 with urllib.request.urlopen(SRC+name+".xml",timeout=90) as f:data=f.read(50000001)
 assert len(data)<=50000000
 actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
 assert actual==sha,(name,actual,sha)
 root=ET.fromstring(data)
 rows=[{v.tag:v.text or "" for v in c} for c in root if c.tag==name]
 if name=="campaign_variables":rows=[r for r in rows if r.get("variable_key","").startswith("autoresolver_")]
 if name=="land_units":
  keys=set("key melee_cp missile_cp category class soldier num_men morale armour accuracy reload melee_attack melee_defence charge_bonus ammo primary_melee_weapon primary_missile_weapon".split())
  rows=[{k:v for k,v in r.items() if k in keys} for r in rows]
 if name=="main_units":
  keys=set("unit land_unit num_men num_mounts num_engines multiplayer_cost recruitment_cost upkeep_cost".split())
  rows=[{k:v for k,v in r.items() if k in keys} for r in rows]
 if name=="unit_abilities":rows=[{k:v for k,v in r.items() if k=="key" or "cp" in k.lower()} for r in rows]
 rows=[{k:v for k,v in r.items() if not any(x in k.lower() for x in ("description","tooltip","localised","localized","comment"))} for r in rows]
 cols=sorted(set().union(*(r.keys() for r in rows))) if rows else []
 if name=="campaigns_campaign_variables_junctions" and not rows:
  assert not any(c.tag==name for c in root)
  cols=["campaign","variable","value"]
 else:assert rows and cols,(name,"no data")
 path=OUT/(name+".tsv")
 with path.open("w",encoding="utf-8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=cols,delimiter="\t");w.writeheader();w.writerows(rows)
 return dict(table=name,source_url=SRC+name+".xml",git_blob_sha1=actual,source_sha256=hashlib.sha256(data).hexdigest(),export_time=root.attrib.get("export_time"),revision=root.attrib.get("revision"),rows=len(rows),columns=cols,tsv_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),examples=rows[:2])
def main():
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:results=list(ex.map(fetch,FILES.items()))
 result=dict(status="HISTORICAL_PUBLIC_SNAPSHOT_EXTRACTED",source_commit="ec51ef441d6645b0e3fff499dee4e0f19ebda477",vanilla_claim="source README identifies master as vanilla; official origin and latest game parity unverified",tables=results)
 (OUT/"manifest.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=="__main__":main()
