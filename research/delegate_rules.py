"""2019 Delegate rule primitives from the pinned Assembly Kit.
NOT a complete autoresolver. Never turn CCP deltas into KPS without evidence.
Input fractions are normalized by the caller; no assumptions about the engine's
health/soldier weighting. Decimal retains the exported decimal coefficients."""
import csv, hashlib, json, pathlib
from decimal import Decimal

D=Decimal
SOURCE="ec51ef441d6645b0e3fff499dee4e0f19ebda477"

def numeric(value):
    if isinstance(value,bool) or isinstance(value,float):
        raise ValueError("use exact decimal, integer or string")
    n=D(value)
    if not n.is_finite() or n<0:
        raise ValueError("expected finite nonnegative number")
    return n

def fraction(value):
    n=numeric(value)
    if n>1:raise ValueError("expected fraction in [0,1]")
    return n

def count(value):
    if type(value) is not int or value<0:raise ValueError("nonnegative integer required")
    return value

class Rules:
    def __init__(self, path):
        self.path=pathlib.Path(path)
        manifest=json.loads((self.path/"manifest.json").read_text())
        if manifest["source_commit"]!=SOURCE:raise ValueError("wrong source version")
        self.manifest={t["table"]:t for t in manifest["tables"]}
        self.params={r["variable_key"]:D(r["value"]) for r in self.table("campaign_variables")}
        if len(self.params)!=85 or not all(v.is_finite() for v in self.params.values()):
            raise ValueError("parameter catalog invalid")
        self.battle_types={r["key"] for r in self.table("autoresolver_battle_types")}
        self.players={r["key"]:r for r in self.table("autoresolver_player_types")}
        self.lookups=self.table("autoresolver_modifier_group_lookups")
        self.groups={}
        for row in self.table("autoresolver_modifier_group_to_modifiers"):
            self.groups.setdefault(row["group"],[]).append(row)
        self.targets={r["key"]:r for r in self.table("autoresolver_modifier_targets")}
    def table(self,name):
        p=self.path/(name+".tsv")
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=self.manifest[name]["tsv_sha256"]:
            raise ValueError("table checksum mismatch: "+name)
        with p.open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f,delimiter="\t"))
        if len(rows)!=self.manifest[name]["rows"]:raise ValueError("row count mismatch")
        return rows
    def p(self,key):
        return self.params["autoresolver_"+key]
    # Independent predicates: runtime evaluation order and overrides not recovered.
    def base_retreat_threshold_crossed(self,strength):
        return fraction(strength)<self.p("unit_base_retreat_threshold")
    def unit_wipeout(self,strength):
        return fraction(strength)<self.p("unit_wipe_out_threshold")
    def army_wipeout(self,lost_fraction):
        return fraction(lost_fraction)>self.p("wipe_out_army_force_unary_lost")
    def alliance_wipeout(self,winner_strength,loser_strength,loser_max):
        w,l,m=map(numeric,(winner_strength,loser_strength,loser_max))
        if m==0 or l>m:raise ValueError("invalid losing alliance strength")
        if l==0:return None  # ratio undefined; do not invent vanilla zero handling
        return l<m*self.p("alliance_wipe_out_loser_strength_of_max_threshold") and w>l*self.p("alliance_wipe_out_winner_loser_strength_multiple")
    def retreat_count_condition(self,own,enemy):
        return count(own)*self.p("num_units_multiplier_vs_enemy_to_allow_retreat")>count(enemy)
    def retreat_time_condition(self,elapsed):
        return numeric(elapsed)>=self.p("min_battle_time_before_retreat")
    def reinforcement_time_condition(self,elapsed):
        return numeric(elapsed)>=self.p("battle_reinforcement_time")
    def ranged_kps_cap(self,kps):
        return min(numeric(kps),self.p("bound_max_ranged_kills_per_second"))
    def melee_kps_cap(self,kps,opponent_kps):
        return min(numeric(kps),numeric(opponent_kps)*self.p("bound_max_melee_strength_proportion"))
    def ammo_per_second_cap(self,ammo_rate,full_size):
        return min(numeric(ammo_rate),count(full_size)*self.p("bound_max_ammo_per_second_mod_unit_size"))
    def excess_melee_scales(self,flanked=False):
        if type(flanked) is not bool:raise ValueError("bool required")
        cap="max_attackers_damaging_a_flanked_single_target_in_excess_melee" if flanked else "max_attackers_damaging_a_single_target_in_excess_melee"
        return {"dealt_scale":self.p("battle_excess_melee_damage_multiplier"),
                "received_scale":self.p("battle_excess_melee_damage_received_from_target_multiplier"),
                "attackers_cap":int(self.p(cap)),
                "receivers_cap":int(self.p("num_excess_melee_units_receiving_casualties_from_target"))}
    def chase_damage_cap(self,damage,full_health):
        return min(numeric(damage),numeric(full_health)*self.p("chase_down_maximum_damage_unary"))
    def tower_damage_base(self,level):
        if type(level) is not int or not 1<=level<=4:raise ValueError("tower level 1..4 required")
        return self.p("battle_tower_base_kps")*self.p(f"battle_tower_level_{level}_damage_multiplier")
    def kpc_class(self,kills,casualties):
        k,c=map(numeric,(kills,casualties))
        if c==0:return None
        if k>c*self.p("winner_kpd_major_win_threshold"):return "above_major"
        if k<c*self.p("winner_kpd_minor_win_threshold"):return "below_minor"
        return "between_thresholds"
    def modifier_rows(self,*,battle_key,side,own_human,enemy_human,own_difficulty="",enemy_difficulty="",unit_class="",enemy_class=""):
        """Return applicable source rows, not stacked factors.
        Exact battle key supplied by caller (battle type precedence unknown)."""
        if battle_key not in self.battle_types:raise ValueError("unknown battle type")
        if side not in ("attacker","defender") or type(own_human) is not bool or type(enemy_human) is not bool:raise ValueError("invalid side")
        for d in (own_difficulty,enemy_difficulty):
            if d not in ("","easy","normal","hard","very_hard","legendary"):raise ValueError("invalid difficulty")
        def player_matches(p):
            if p["if_player_is_"+side]!="1":return False
            return all(not p[k] or p[k]==v for k,v in (
                ("player_is_human",str(own_human).lower()),("enemy_player_is_human",str(enemy_human).lower()),
                ("player_campaign_difficulty",own_difficulty),("enemy_player_campaign_difficulty",enemy_difficulty)))
        result=[]
        for link in self.lookups:
            if link["battle_type"]!=battle_key or not player_matches(self.players[link["player_type"]]):continue
            for row in self.groups[link["modifier_group_applied"]]:
                t=self.targets[row["modifier_target"]]
                if t["target_unit_class"] and t["target_unit_class"]!=unit_class:continue
                if t["vs_unit_class"] and t["vs_unit_class"]!=enemy_class:continue
                result.append({"lookup_id":link["id"],"modifier_id":row["id"],"group":row["group"],"player_type":link["player_type"],"mechanic":link["modifier_value_multiplier_mechanic"],"bonus":row["modifier_bonus"],"target":row["modifier_target"],"value":row["value"]})
        return sorted(result,key=lambda r:(r["lookup_id"],r["modifier_id"]))
