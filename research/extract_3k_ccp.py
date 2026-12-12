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
FILES.update({
  "TWaD_ccp_delta_overrides": "6d5d1b8bf5b276d4c201445f710a1f799aaf0eee",
  "TWaD_ccp_unit_vs_unit_deltas": "598ca768bcf6bd21ea6127ae3ae7d3aa692e6818",
  "TWaD_land_units": "7f60749f0b8ded98f3f8ba0278be0c99e28b47f6",
  "TWaD_main_units": "270d65f4c71c42692d59168f607d7bd833f417d7",
  "TWaD_unit_abilities": "4d77079b7e640fcefad4f91c96edecf0c449b006",
  "autoresolver_battle_types": "ce32c98a5b55c3c265184781d825ef4148f80db9",
  "autoresolver_difficulty_level_enums": "ebb9ce8a29ee7717c44acf2de92c003fae3d5e75",
  "autoresolver_modifier_bonus_types": "fb88ba3fa8c9a7cc7493f536a37f5de84211908e",
  "autoresolver_modifier_group_keys": "43e679aad153b954669a8d7231d3b747c5b184f8",
  "autoresolver_modifier_group_lookups": "9d258cffea8cccb6d6951bd817ce9528c0c6d0ee",
  "autoresolver_modifier_group_to_modifiers": "b80bc77ad1e73e245f77b368227330f19966e54a",
  "autoresolver_modifier_multiplier_mechanic_enums": "a58d2a0b6be0f06f319b36f5c4028999ab10bc59",
  "autoresolver_modifier_targets": "f48eee14cf861b67d209fa3a9f8298fd8c9361e5",
  "autoresolver_optional_bool_enums": "7d0b112de06d78b335b6a903747f3edb18e2fee4",
  "autoresolver_player_types": "fa272b38e94dd08d717de8c7d186885b35bef9a6",
  "campaign_autoresolver_skirmish_effectiveness_relative_to_speeds": "f8bcb282392935f6244bf3a865669ce28dd9d110",
  "combat_potentials_adjustment_types": "03c093d956151aa60408aa665b6522e0a100e1d6",
  "combat_potentials_adjustments_for_banners_junctions": "3ad41016f77a4c484683cb2926dd11ef77b5274a",
  "combat_potentials_types": "6ce7eaab861ff57fa5f36e6fb9a189a29d298756",
  "land_units_to_unit_abilites_junctions": "e6d67cb1d0487cd3e2fb4a7fd94863e66e647fb2",
  "unit_stats_land_experience_bonuses": "5a405f0d33605e901cd6dec5eb8f409aea5babbf"
})
FILES.update({
  "battle_entities": "3ddcc05b3419cf87885d50a923c7cc89b36a8d75",
  "composed_entities": "5c33da1b60e495d1eaf2a393e0999766cd6083a3",
  "land_units_templates": "fafc1ca9dafab05826d6f0baf201172eb191c7d9",
  "melee_weapons": "ab0780db49f286a313a708c1d6b3c9442e7e2855",
  "missile_weapons": "9eb6495406c1c64a8fc3d2b8770c9dc6b9cb6b8a",
  "projectiles": "cd347613e80a63fa2e3b4a344bff4c86d3323c4b",
  "unit_armour_types": "31a5f350a90457daa256e158b8f256f855bd4b51",
  "unit_shield_types": "67121363df143a561085e6bdee4f863abb8ae9f1"
})
OUT=pathlib.Path("evidence");OUT.mkdir(exist_ok=True)
def fetch(item):
 name,sha=item
 with urllib.request.urlopen(SRC+name+".xml",timeout=90) as f:data=f.read(50000001)
 assert len(data)<=50000000
 actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
 assert actual==sha,(name,actual,sha)
 root=ET.fromstring(data)
 if name.startswith("TWaD_"):
  rows=[{v.tag:v.text or "" for v in c if v.tag in ("name","field_type","primary_key","field_description","default_value","column_source_column","column_source_table")} for c in root if c.tag=="field"]
 else:rows=[{v.tag:v.text or "" for v in c} for c in root if c.tag==name]
 if name=="campaign_variables":rows=[r for r in rows if r.get("variable_key","").startswith("autoresolver_")]
 if name=="land_units":
  keys=set("key category class soldier num_men morale armour accuracy reload melee_attack melee_defence charge_bonus primary_ammo secondary_ammo primary_melee_weapon primary_missile_weapon shield rank_depth attribute_group can_skirmish damage_mod_all damage_mod_physical damage_mod_missile melee_attack_interval_reduction_percentage reload_time_reduction_percentage".split())
  rows=[{k:v for k,v in r.items() if k in keys} for r in rows]
 if name=="main_units":
  keys=set("unit land_unit num_men num_mounts num_engines multiplayer_cost recruitment_cost upkeep_cost melee_cp missile_cp min_health_fraction spawning_health_fraction mount weight caste".split())
  rows=[{k:v for k,v in r.items() if k in keys} for r in rows]
 if name=="unit_abilities":rows=[{k:v for k,v in r.items() if k=="key" or "cp" in k.lower()} for r in rows]
 fields={
 "battle_entities":"key run_speed walk_speed charge_speed mass",
 "composed_entities":"key num_men num_mounts num_engines num_animals num_ships",
 "land_units_templates":"land_unit composed_entity hp_pool num_composed_entities scale_num_composed_entities",
 "melee_weapons":"key damage ap_damage bonus_v_cavalry bonus_v_infantry bonus_v_large melee_attack_interval weapon_length splash_attack_max_attacks splash_attack_power_multiplier",
 "missile_weapons":"key default_projectile use_secondary_ammo_pool",
 "projectiles":"key damage ap_damage base_reload_time bonus_v_cavalry bonus_v_infantry bonus_v_large effective_range minimum_range projectile_number shots_per_volley explosion_type calibration_distance calibration_area",
 "unit_armour_types":"key armour_value",
 "unit_shield_types":"key shield_armour_value shield_defence_value missile_block_chance"
 }
 if name in fields:
  keys=set(fields[name].split());rows=[{k:v for k,v in r.items() if k in keys} for r in rows]
 rows=[{k:v for k,v in r.items() if not any(x in k.lower() for x in ("tooltip","localised","localized","comment")) and ("description" not in k.lower() or name.startswith("TWaD_") or name in ("campaign_variables","ccp_balance_values","autoresolver_modifier_bonus_types"))} for r in rows]
 cols=sorted(set().union(*(r.keys() for r in rows))) if rows else []
 if name in ("campaigns_campaign_variables_junctions","combat_potentials_adjustments_for_banners_junctions") and not rows:
  assert not any(c.tag==name for c in root)
  cols=[]  # empty source table; no invented schema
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
