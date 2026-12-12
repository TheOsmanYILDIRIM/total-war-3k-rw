"""Three Kingdoms 2019-inspired Delegate reconstruction v0.1.
Original data/predicates are retained; unsupported closed-engine calculations
are explicitly approximated. Reference solver, NOT native RW integration.
Only field battles supported by this version.
"""
import argparse, json, math, pathlib, time
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from delegate_rules import Rules

VERSION="2019-reconstructed-0.1"
MAX_ROUNDS=120  # reconstruction safety bound, not vanilla
MIN_CONTEXT=.05 # reconstruction floor, not vanilla
MAX_UNITS=64

@dataclass
class Regiment:
    id:str
    type_id:str
    side:str
    maximum:int
    initial:int
    men:float
    ammo:float
    ammo_initial:int
    unit_class:str
    melee_cp:float
    missile_cp:float
    range:float
    speed:float
    state:str="active"

class Solver:
    def __init__(self,path="evidence"):
        self.rules=Rules(path)
        def idx(n,keys):
            return {tuple(r[k] for k in keys):r for r in self.rules.table(n)}
        self.start=idx("ccp_starting_values",["unit_key"])
        self.main=idx("main_units",["unit"])
        self.land=idx("land_units",["key"])
        self.base=idx("ccp_unit_vs_unit_deltas",["attacker","defender"])
        self.close=idx("ccp_unit_vs_unit_force_melee_deltas",["attacker","defender"])
        self.over=idx("ccp_delta_overrides",["attacker","defender","is_ranged_in_melee_result"])
        self.balance={r["key"]:float(r["value"]) for r in self.rules.table("ccp_balance_values")}
        self.dt=self.p("battle_timestep")
        self.reference_seconds=60*self.balance["balance_intended_battle_length"]
    def p(self,k):return float(self.rules.p(k))
    @staticmethod
    def finite(x,name,minimum=0,maximum=1e9):
        if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not minimum<=x<=maximum:
            raise ValueError("invalid "+name)
        return float(x)
    def build(self,row,side):
        ident=row["id"];key=row["type_id"]
        if not isinstance(ident,str) or not ident or len(ident)>128 or not isinstance(key,str):raise ValueError("invalid id")
        if (key,) not in self.start or (key,) not in self.main:raise ValueError("missing source unit "+key)
        m=self.main[(key,)];l=self.land[(m["land_unit"],)]
        maximum=row["max_soldiers"];men=row.get("soldiers",maximum)
        if type(maximum) is not int or type(men) is not int or not 0<=men<=maximum<=100000 or maximum<1:raise ValueError("invalid soldiers")
        # Explicit scenario speed/range preferred; optional defaults are model assumptions.
        # Source primary ammo is per entity, not the pooled ammo count.
        cap=int(l["primary_ammo"]);ammo=row.get("ammo",cap)
        if type(ammo) is not int or not 0<=ammo<=cap:raise ValueError("invalid ammo")
        melee=float(m["melee_cp"]);missile=float(m["missile_cp"])
        cls=l["class"]
        default_speed=6 if cls.startswith("cav_") else 3
        speed=self.finite(row.get("speed",default_speed),"speed",.1,100)
        radius=self.finite(row.get("range",self.balance["balance_reference_missile_range"] if cap else 0),"range",0,10000)
        return Regiment(ident,key,side,maximum,men,float(men),float(ammo),ammo,cls,melee,missile,radius,speed,"active" if men else "destroyed")
    @lru_cache(maxsize=65536)
    def context(self,a,b,side,close):
        key=(a,b)
        if key not in self.base:raise ValueError("missing directed matchup "+str(key))
        # Force-melee rows exist only for selected source units; base otherwise.
        use_close=close and key in self.close
        r=(self.close if use_close else self.base)[key]
        field="defender" if side=="attacker" else "attacker"
        delta=float(r["cp_delta_vs_"+field])
        override=self.over.get((a,b,"1" if use_close else "0"))
        if override:
            x=float(override["cp_delta_override_vs_"+field])
            if x!=-1:delta=x
        start=float(self.start[(a,)]["starting_ccp_value"])
        # APPROXIMATION: documented subtraction, then normalize and floor.
        # CCP is not damage, so never subtract it from HP or divide by timestep.
        return max(MIN_CONTEXT,min(1.,(start-delta)/start))
    def rate(self,a,b,ranged):
        cp=a.missile_cp if ranged else a.melee_cp
        target_cp=b.melee_cp+b.missile_cp
        if target_cp<=0:raise ValueError("invalid target CP")
        ctx=self.context(a.type_id,b.type_id,a.side,not ranged)
        # APPROXIMATION: CP ratio, contextual remaining CCP, remaining strength,
        # reference battle length. Express output in expected casualties/second.
        rate=cp/target_cp*ctx*(a.men/a.maximum)*b.maximum/self.reference_seconds
        if ranged:return min(rate,self.p("bound_max_ranged_kills_per_second"))
        return rate
    def active(self,units):return [u for u in units if u.state=="active" and u.men>0]
    def step(self,att,defn,distance):
        a=self.active(att);b=self.active(defn)
        if not a or not b:return False
        damage={u.id:0. for u in a+b}
        ammo_cost={}
        # Opening phase: actual range and ammo matter; both sides close together.
        if distance>0:
            for own,enemy in ((a,b),(b,a)):
                for u in own:
                    if u.ammo<=0 or u.missile_cp<=0 or distance>u.range:continue
                    target=max(enemy,key=lambda v:(self.rate(u,v,True),v.id))
                    # Approximate reference attack rate shots per minute.
                    cost=min(u.ammo,self.balance["balance_reference_attack_rate"]*self.dt/60)
                    if cost<=0:continue
                    damage[target.id]+=self.rate(u,target,True)*self.dt*cost/(self.balance["balance_reference_attack_rate"]*self.dt/60)
                    ammo_cost[u.id]=cost
        else:
            # Deterministic greedy one-to-one matching, strongest combined
            # pair interactions first. Precompute rates for this snapshot.
            rates={(u.id,v.id):self.rate(u,v,False) for own,enemy in ((a,b),(b,a)) for u in own for v in enemy}
            pairs=sorted(((u,v) for u in a for v in b),key=lambda uv:(-(rates[uv[0].id,uv[1].id]+rates[uv[1].id,uv[0].id]),uv[0].id,uv[1].id))
            used=set();extras={}
            def strike(u,v,scale=1.):
                rate=rates[u.id,v.id]
                opposite=rates[v.id,u.id]
                if opposite>0:rate=min(rate,opposite*self.p("bound_max_melee_strength_proportion"))
                damage[v.id]+=rate*self.dt*scale
            for u,v in pairs:
                if u.id in used or v.id in used:continue
                used.update((u.id,v.id));strike(u,v);strike(v,u)
            for own,enemy in ((a,b),(b,a)):
                for u in own:
                    if u.id in used:continue
                    allowed=[v for v in enemy if extras.get(v.id,0)<int(self.p("max_attackers_damaging_a_single_target_in_excess_melee"))]
                    if not allowed:continue
                    v=max(allowed,key=lambda v:(rates[u.id,v.id],v.id))
                    extras[v.id]=extras.get(v.id,0)+1
                    strike(u,v,self.p("battle_excess_melee_damage_multiplier"))
                    if extras[v.id]<=self.p("num_excess_melee_units_receiving_casualties_from_target"):
                        strike(v,u,self.p("battle_excess_melee_damage_received_from_target_multiplier"))
        for u in a+b:
            u.men=max(0.,u.men-damage[u.id]);u.ammo=max(0.,u.ammo-ammo_cost.get(u.id,0.))
            if u.men/u.maximum<self.p("unit_wipe_out_threshold"):u.men=0.;u.state="destroyed"
        return any(x>0 for x in damage.values())
    def resolve(self,scenario):
        if scenario.get("battle_type","generic_battle")!="generic_battle":raise ValueError("v0.1 supports field battles only")
        bid=scenario["battle_id"]
        if not isinstance(bid,str) or not bid or len(bid)>128:raise ValueError("invalid battle_id")
        sides=[]
        for side in ("attacker","defender"):
            rows=scenario[side]
            if not isinstance(rows,list) or not 1<=len(rows)<=MAX_UNITS:raise ValueError("1..64 regiments per side")
            sides.append(sorted([self.build(x,side) for x in rows],key=lambda u:u.id))
        a,b=sides;units=a+b
        if len({u.id for u in units})!=len(units):raise ValueError("duplicate regiment id")
        if not self.active(a) or not self.active(b):raise ValueError("both sides must have living troops")
        for u in self.active(a):
            for v in self.active(b):
                self.context(u.type_id,v.type_id,u.side,False);self.context(v.type_id,u.type_id,v.side,False)
        distance=self.finite(scenario.get("initial_distance",self.balance["balance_reference_missile_range"]),"initial_distance",0,10000)
        elapsed=0.;rounds=0;reason="round_limit"
        for _ in range(MAX_ROUNDS):
            aa,bb=self.active(a),self.active(b)
            if not aa or not bb:reason="no_active_regiments";break
            progressed=self.step(a,b,distance);rounds+=1;elapsed+=self.dt
            if distance>0:
                # Use slowest marching regiment per side; no tactical pathfinding.
                distance=max(0.,distance-(min(u.speed for u in aa)+min(u.speed for u in bb))*self.dt)
            elif not progressed:reason="stalemate";break
            if elapsed>=self.p("min_battle_time_before_retreat"):
                aa,bb=self.active(a),self.active(b)
                for own,enemy in ((aa,bb),(bb,aa)):
                    # Source count predicate, plus model-level collective retreat
                    # when all remaining regiments are below the base threshold.
                    weak=[u for u in own if u.men/u.maximum<self.p("unit_base_retreat_threshold")]
                    if len(own)*self.p("num_units_multiplier_vs_enemy_to_allow_retreat")>len(enemy) or (weak and len(weak)==len(own)):
                        for u in weak:u.state="retreated"
        aa,bb=self.active(a),self.active(b)
        winner="attacker" if aa and not bb else "defender" if bb and not aa else "draw"
        if not aa or not bb:reason="no_active_regiments"
        # Post-battle chase reconstruction, with original cap and side scales.
        # Uses survivor regiment ratio and the speed comparison constants;
        # exact original combination is unknown. No revival of destroyed units.
        if winner!="draw":
            win,lose=(a,b) if winner=="attacker" else (b,a)
            alive=[u for u in win if u.men>0];flee=[u for u in lose if u.men>0]
            if alive and flee:
                speed_adv=max(0.,sum(u.speed for u in alive)/len(alive)-sum(u.speed for u in flee)/len(flee))
                speed_factor=min(self.p("chase_down_speed_comparison_cap"),speed_adv/self.p("chase_down_speed_comparison_divider"))
                ratio=len(alive)/max(1,len(win))
                base= (speed_factor+ratio*self.p("chase_down_surviver_ratio_multiplier"))*self.p("chase_down_damage_multiplier")
                for group,modifier in ((flee,self.p("chase_down_loser_modifier")),(alive,self.p("chase_down_winner_modifier"))):
                    for u in group:
                        u.men=max(0.,u.men-u.maximum*min(self.p("chase_down_maximum_damage_unary"),base*modifier))
                        if u.men/u.maximum<self.p("unit_wipe_out_threshold"):u.men=0.;u.state="destroyed"
            # Source whole-army loss and losing-alliance conditions; strength
            # proxy is soldiers, not exact vanilla mixed HP weighting.
            initial=sum(u.initial for u in lose);remaining=sum(u.men for u in lose)
            if initial and (initial-remaining)/initial>self.p("wipe_out_army_force_unary_lost"):
                for u in lose:u.men=0.;u.state="destroyed"
            elif remaining>0 and remaining/sum(u.maximum for u in lose)<self.p("alliance_wipe_out_loser_strength_of_max_threshold") and sum(u.men for u in win)>remaining*self.p("alliance_wipe_out_winner_loser_strength_multiple"):
                for u in lose:u.men=0.;u.state="destroyed"
        # Keep whole soldiers at the external campaign boundary.
        result=[]
        for u in units:
            final=min(u.initial,max(0,int(u.men+.5)))
            result.append({"id":u.id,"type_id":u.type_id,"side":u.side,"max_soldiers":u.maximum,"before":u.initial,"after":final,"casualties":u.initial-final,"ammo_before":u.ammo_initial,"ammo_after":min(u.ammo_initial,max(0,math.floor(u.ammo))),"state":"destroyed" if final==0 else u.state})
        return {"battle_id":bid,"resolver_version":VERSION,"source_commit":"ec51ef441d6645b0e3fff499dee4e0f19ebda477","mode":"auto","status":"reconstructed_field_result","winner":winner,"reason":reason,"rounds":rounds,"simulated_time":elapsed,"regiment_deltas":result}

def main():
    p=argparse.ArgumentParser();p.add_argument("scenario");p.add_argument("--data",default="evidence");p.add_argument("--output");a=p.parse_args()
    out=Solver(a.data).resolve(json.loads(pathlib.Path(a.scenario).read_text()))
    s=json.dumps(out,indent=2)
    if a.output:pathlib.Path(a.output).write_text(s)
    else:print(s)
if __name__=="__main__":main()
