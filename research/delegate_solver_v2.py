"""Physical field-combat reference, 2019 data; NOT calibrated vanilla BCOP.
Preserves v0.1 as a benchmark. All undocumented formulas are approximations.
No arbitrary campaign attacker multiplier in a neutral field engagement.
"""
from dataclasses import dataclass
from collections import defaultdict
from functools import lru_cache
import argparse, json, math, pathlib, statistics
from delegate_rules import Rules

VERSION="2019-reconstructed-0.2.2"
MAX_ROUNDS=600
MAX_REGIMENTS=64
def clip(x,a,b):return min(b,max(a,x))
def f(row,key):return float(row[key])
def integer(x,name,lo,hi):
    if type(x) is not int or not lo<=x<=hi:raise ValueError("invalid "+name)
    return x
def real(x,name,lo,hi):
    if isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError("invalid "+name)
    return float(x)

@dataclass(frozen=True)
class Profile:
    key:str; cls:str; n:int; hp:float; armour:float; shield:float; evasion:float
    attack:float; morale:float; speed:float; charge:float; reflector:bool
    melee_base:float; melee_ap:float; melee_interval:float; anti_cav:float; anti_inf:float
    ranged_base:float; ranged_ap:float; reload:float; radius:float; ammo:int
    accuracy:float; block:float; melee_cp:float; missile_cp:float
    rank_depth:float; mass:float
    @property
    def ranged(self):return self.ammo>0 and self.radius>0 and self.ranged_base+self.ranged_ap>0
    @property
    def cavalry(self):return self.cls.startswith("cav_")

@dataclass
class Unit:
    id:str; side:str; p:Profile; maximum:int; before:int; hp_before:float; hp:float
    ammo_before:int; ammo:float; state:str="active"; charged:bool=False
    melee_damage:float=0.; ranged_damage:float=0.; support_shots:float=0.
    @property
    def maximum_hp(self):return self.maximum*self.p.hp
    @property
    def men(self):return self.hp/self.p.hp
    @property
    def strength(self):return self.hp/self.maximum_hp

class Solver:
    def __init__(self,path="evidence",context_weight=.5):
        self.rules=Rules(path)
        def index(name,key="key"):return {r[key]:r for r in self.rules.table(name)}
        self.land=index("land_units");self.main=index("main_units","unit")
        self.weapons=index("melee_weapons");self.missiles=index("missile_weapons")
        self.projectiles=index("projectiles");self.armour=index("unit_armour_types")
        self.shields=index("unit_shield_types");self.entities=index("battle_entities")
        self.composed=index("composed_entities");self.templates=defaultdict(list)
        for r in self.rules.table("land_units_templates"):self.templates[r["land_unit"]].append(r)
        self.start=index("ccp_starting_values","unit_key")
        self.matrix={(r["attacker"],r["defender"]):r for r in self.rules.table("ccp_unit_vs_unit_deltas")}
        self.close={(r["attacker"],r["defender"]):r for r in self.rules.table("ccp_unit_vs_unit_force_melee_deltas")}
        self.over={(r["attacker"],r["defender"],r["is_ranged_in_melee_result"]):r for r in self.rules.table("ccp_delta_overrides")}
        self.balance={r["key"]:float(r["value"]) for r in self.rules.table("ccp_balance_values")}
        self.context_weight=real(context_weight,"context_weight",0,1)
        self.dt=self.param("battle_timestep")
        self.contact=self.balance["weight_fraction_of_men_in_melee"]
        self.rank_ref=statistics.median([f(r,"rank_depth") for r in self.land.values() if r["class"].startswith("inf_") and f(r,"rank_depth")>0])
        self.morale_ref=statistics.median([f(r,"morale") for r in self.land.values() if r["class"].startswith(("inf_","cav_")) and f(r,"morale")>0])
    def param(self,key):return float(self.rules.p(key))
    @lru_cache(maxsize=None)
    def profile(self,key):
        if key not in self.main or key not in self.start:raise ValueError("unknown unit "+str(key))
        m=self.main[key];l=self.land[m["land_unit"]];cls=l["class"]
        if not cls.startswith(("inf_","cav_")):raise ValueError("unsupported unit class "+cls)
        if any(f(l,k)!=0 for k in ("damage_mod_all","damage_mod_physical","damage_mod_missile")):raise ValueError("unsupported damage resistance "+key)
        n=0;hp=0.
        for t in self.templates[l["key"]]:
            c=self.composed[t["composed_entity"]];size=int(t["num_composed_entities"])
            if any(int(c[k]) for k in ("num_engines","num_animals","num_ships")):raise ValueError("nonstandard entity "+key)
            n+=size*int(c["num_men"]);hp+=f(t,"hp_pool")
        if n<=0 or hp<=0:raise ValueError("missing HP composition "+key)
        w=self.weapons[l["primary_melee_weapon"]];a=self.armour[l["armour"]];s=self.shields[l["shield"]]
        entity="3k_main_"+("cavalry" if cls.startswith("cav_") else "infantry")+"_unit_"+m["weight"]
        speed=f(self.entities[entity],"run_speed") # class/weight proxy, exact source speed for pilot
        interval=f(w,"melee_attack_interval")*(1-f(l,"melee_attack_interval_reduction_percentage")/100)
        if interval<=0:raise ValueError("nonpositive melee interval")
        ranged_base=ranged_ap=radius=ammo=0;reload=1.
        if l["primary_missile_weapon"]:
            mw=self.missiles[l["primary_missile_weapon"]];r=self.projectiles[mw["default_projectile"]]
            if r["explosion_type"] or int(r["projectile_number"])!=1 or int(r["shots_per_volley"])!=1 or mw["use_secondary_ammo_pool"]!="0":raise ValueError("unsupported complex projectile "+key)
            ranged_base=f(r,"damage");ranged_ap=f(r,"ap_damage");radius=f(r,"effective_range")
            reload=f(r,"base_reload_time")*(1-f(l,"reload_time_reduction_percentage")/100)
            ammo=int(l["primary_ammo"])
            if reload<=0:raise ValueError("nonpositive reload")
        return Profile(key,cls,n,hp/n,f(a,"armour_value"),f(s,"shield_armour_value"),f(l,"melee_defence")+f(s,"shield_defence_value"),
            f(l,"melee_attack"),f(l,"morale"),speed,f(l,"charge_bonus"),"charge_reflector_vs_large" in l["attribute_group"],
            f(w,"damage"),f(w,"ap_damage"),interval,f(w,"bonus_v_cavalry"),f(w,"bonus_v_infantry"),
            ranged_base,ranged_ap,reload,radius,ammo,clip(self.balance["balance_best_accuracy"]+f(l,"accuracy")/100,.05,1),
            f(s,"missile_block_chance"),f(m,"melee_cp"),f(m,"missile_cp"),max(1.,f(l,"rank_depth")),f(self.entities[entity],"mass"))
    @lru_cache(maxsize=131072)
    def residual(self,a,b,defending,melee):
        pair=(a,b);mode=melee and pair in self.close
        r=(self.close if mode else self.matrix).get(pair)
        if r is None:raise ValueError("missing directed matchup "+str(pair))
        side="attacker" if defending else "defender"
        delta=f(r,"cp_delta_vs_"+side)
        o=self.over.get((a,b,"1" if mode else "0"))
        if o and f(o,"cp_delta_override_vs_"+side)!=-1:delta=f(o,"cp_delta_override_vs_"+side)
        base=f(self.start[a],"starting_ccp_value")
        if base<=0:raise ValueError("nonpositive CCP")
        return clip((base-delta)/base,.05,1.)
    @lru_cache(maxsize=65536)
    def context(self,a,b,melee):
        # Each active local striker uses its attacking residual relative to
        # its own mirror matchup. The defending residual is retained in the
        # catalogue, not divided into damage: its BCOP meaning is unknown.
        # Physical armour and evasion already model target defence.
        attack=self.residual(a,b,False,melee)/self.residual(a,a,False,melee)
        return clip(attack**self.context_weight,.35,1.5)
    def build(self,r,side):
        if not isinstance(r["id"],str) or not r["id"] or len(r["id"])>128:raise ValueError("invalid regiment id")
        p=self.profile(r["type_id"]);n=integer(r.get("max_soldiers",p.n),"max soldiers",1,10000)
        men=integer(r.get("soldiers",n),"soldiers",1,n)
        hp=real(r.get("hp",men*p.hp),"hp",0,men*p.hp)
        if hp<=0 or hp<=(men-1)*p.hp:raise ValueError("hp inconsistent with soldiers (aggregate health model)")
        ammo=integer(r.get("ammo",p.ammo),"ammo",0,p.ammo)
        return Unit(r["id"],side,p,n,men,hp,hp,ammo,float(ammo))
    def frontage(self,u):
        # Reconstructed formation geometry: shallower ranks expose more fighters.
        return u.men*min(1.,self.contact*self.rank_ref/u.p.rank_depth)
    def melee_rate(self,a,b):
        # Approximate per-contact expected HP/s from source damage, AP, armour,
        # evasion, attack interval, weapon counter and occupied frontage.
        bonus=a.p.anti_cav if b.p.cavalry else a.p.anti_inf
        damage=(a.p.melee_base+bonus)*(1-clip((b.p.armour+b.p.shield)/100,0,1))+a.p.melee_ap
        hit=clip(1-(b.p.evasion-a.p.attack)/100,.05,1)
        engaged=min(self.frontage(a),self.frontage(b)*1.5*clip(math.sqrt(max(1.,b.p.mass)/max(1.,a.p.mass)),.5,2.))
        return max(0.,damage*hit*engaged/a.p.melee_interval*self.context(a.p.key,b.p.key,True))
    def missile_rate(self,a,b):
        # Source reference accuracy + unit accuracy, per-man reload, shield block.
        damage=a.p.ranged_base*(1-clip((b.p.armour+b.p.shield)/100,0,1))+a.p.ranged_ap
        hp_rate=a.men*self.balance["weight_fraction_of_men_firing"]*damage*a.p.accuracy*(1-clip(b.p.block/100,0,1))/a.p.reload*self.context(a.p.key,b.p.key,False)
        return min(hp_rate,self.param("bound_max_ranged_kills_per_second")*b.p.hp)
    def charge_hit(self,a,b):
        if a.charged:return 0.,0.
        a.charged=True
        hit=min(a.men*self.contact,b.men)*a.p.charge
        if a.p.cavalry and b.p.reflector:return 0.,hit
        return hit,0.
    @staticmethod
    def active(us):return [u for u in us if u.state=="active" and u.hp>0]
    @staticmethod
    def front(us):
        # A depleted archer can still join a melee line if no fresh melee unit.
        return [u for u in us if not u.p.ranged or u.ammo<=1e-9] or us
    def step(self,a,b,distance,elapsed):
        dt=self.dt;damage=defaultdict(float);charged_before={u.id:u.charged for u in a+b}
        # Keep round-local accounting until the earliest withdrawal event.
        md=defaultdict(float);rd=defaultdict(float);shots_used=defaultdict(float)
        fronta,frontb=self.front(a),self.front(b)
        engaged=set()
        if distance<=0:
            rates={(u.id,v.id):self.melee_rate(u,v) for own,opp in ((fronta,frontb),(frontb,fronta)) for u in own for v in opp}
            # Symmetric tie breaker; no favouring one campaign side.
            pairs=sorted(((u,v) for u in fronta for v in frontb),key=lambda uv:(-(rates[uv[0].id,uv[1].id]/uv[1].p.hp+rates[uv[1].id,uv[0].id]/uv[0].p.hp),tuple(sorted((uv[0].id,uv[1].id)))))
            extra=defaultdict(int)
            def strike(u,v,scale=1.):
                rate=rates[u.id,v.id];opp=rates[v.id,u.id]
                # Source relative KPS bound; zero opposing rate left uncapped
                # rather than making a harmless target invulnerable.
                if opp>0:rate=min(rate,opp/u.p.hp*v.p.hp*self.param("bound_max_melee_strength_proportion"))
                hit=rate*dt*scale
                charge,reflect=self.charge_hit(u,v)
                damage[v.id]+=hit+charge*scale;damage[u.id]+=reflect*scale
                md[u.id]+=hit+charge*scale;md[v.id]+=reflect*scale
            for u,v in pairs:
                if u.id in engaged or v.id in engaged:continue
                engaged.update((u.id,v.id));strike(u,v);strike(v,u)
            for own,opp in ((fronta,frontb),(frontb,fronta)):
                for u in own:
                    if u.id in engaged:continue
                    allowed=[v for v in opp if extra[v.id]<self.param("max_attackers_damaging_a_single_target_in_excess_melee")]
                    if not allowed:continue
                    v=max(allowed,key=lambda v:(rates[u.id,v.id]/v.p.hp,v.id))
                    extra[v.id]+=1;engaged.add(u.id);strike(u,v,self.param("battle_excess_melee_damage_multiplier"))
                    if extra[v.id]<=self.param("num_excess_melee_units_receiving_casualties_from_target"):strike(v,u,self.param("battle_excess_melee_damage_received_from_target_multiplier"))
        # Archers with a friendly melee screen can fire during contact.
        # Opening volleys use time in range; reserve fire uses the same source reload.
        for own,opp in ((a,b),(b,a)):
            for u in own:
                if u.id in engaged or not u.p.ranged or u.ammo<=0 or distance>u.p.radius:continue
                candidates=[v for v in opp if v.hp>damage[v.id]]
                if not candidates:continue
                v=max(candidates,key=lambda v:(min(v.hp-damage[v.id],self.missile_rate(u,v)*dt)/v.p.hp,v.id))
                shots=min(u.ammo,dt/u.p.reload)
                hit=self.missile_rate(u,v)*shots*u.p.reload
                damage[v.id]+=hit;rd[u.id]+=hit;shots_used[u.id]+=shots
        # Locate the earliest threshold crossing inside the discrete step.
        # This event interpolation avoids integer-step overshoot rewarding
        # a stronger attack with extra survivors. All damage, ammo and movement
        # share the same elapsed fraction; recalculate the next event afresh.
        events=[]
        earliest_allowed=max(0.,(self.param("min_battle_time_before_retreat")-elapsed)/dt)
        if earliest_allowed<=1:
            for own,opp in ((a,b),(b,a)):
                crossing=[]
                for u in own:
                    threshold=u.maximum_hp*clip(self.param("unit_base_retreat_threshold")*self.morale_ref/max(1.,u.p.morale),.05,.5)
                    dealt=damage[u.id]
                    if u.hp<threshold:when=0.
                    elif dealt>0 and u.hp-dealt<threshold:when=(u.hp-threshold)/dealt
                    else:continue
                    crossing.append((max(earliest_allowed,when),u))
                if len(own)*self.param("num_units_multiplier_vs_enemy_to_allow_retreat")>len(opp):
                    events.extend((when,[u]) for when,u in crossing if when<=1)
                elif crossing and len(crossing)==len(own):
                    when=max(when for when,u in crossing)
                    if when<=1:events.append((when,[u for _,u in crossing]))
        fraction=min([1.]+[when for when,_ in events])
        # A zero-time withdrawal is legal for already weakened regiments;
        # the state changes, so the next iteration cannot repeat it.
        withdrawing={u.id for when,us in events if abs(when-fraction)<1e-9 for u in us}
        for u in a+b:
            if fraction<=1e-12:u.charged=charged_before[u.id]
            u.hp=max(0.,u.hp-damage[u.id]*fraction)
            u.melee_damage+=md[u.id]*fraction;u.ranged_damage+=rd[u.id]*fraction
            u.ammo=max(0.,u.ammo-shots_used[u.id]*fraction)
            if distance<=0:u.support_shots+=shots_used[u.id]*fraction
            if u.strength<self.param("unit_wipe_out_threshold"):u.hp=0.;u.state="destroyed"
            elif u.id in withdrawing:u.state="retreated"
        if distance>0:
            # Both sides move; an all-ranged army holds while a target is in range.
            def advance(own):
                if all(u.p.ranged and u.ammo>0 and distance<=u.p.radius for u in own):return 0.
                return min(u.p.speed for u in own)
            distance=max(0.,distance-dt*fraction*(advance(fronta)+advance(frontb)))
        return distance,bool(withdrawing) or any(d*fraction>0 for d in damage.values()),dt*fraction
    def resolve(self,scenario):
        if scenario.get("battle_type","generic_battle")!="generic_battle":raise ValueError("field only")
        bid=scenario["battle_id"]
        if not isinstance(bid,str) or not bid or len(bid)>128:raise ValueError("invalid battle id")
        sides=[]
        for side in ("attacker","defender"):
            rows=scenario[side]
            if not isinstance(rows,list) or not 1<=len(rows)<=MAX_REGIMENTS:raise ValueError("1..64 regiments")
            sides.append(sorted((self.build(r,side) for r in rows),key=lambda u:u.id))
        a,b=sides;units=a+b
        if len({u.id for u in units})!=len(units):raise ValueError("duplicate id")
        for u in a:
            for v in b:
                self.context(u.p.key,v.p.key,True);self.context(v.p.key,u.p.key,True)
        distance=real(scenario.get("initial_distance",200),"distance",0,10000)
        elapsed=0;reason="round_limit";rounds=0
        for _ in range(MAX_ROUNDS):
            aa,bb=self.active(a),self.active(b)
            if not aa or not bb:reason="no_active_regiments";break
            old=distance;distance,progress,used=self.step(aa,bb,distance,elapsed);elapsed+=used;rounds+=1
            if distance==old and not progress:reason="stalemate";break
        aa,bb=self.active(a),self.active(b)
        winner="attacker" if aa and not bb else "defender" if bb and not aa else "draw" if not aa and not bb else None
        if not aa or not bb:reason="no_active_regiments"
        if winner in ("attacker","defender"):
            win,lose=(a,b) if winner=="attacker" else (b,a)
            alive=[u for u in win if u.hp>0];flee=[u for u in lose if u.hp>0]
            if alive and flee:
                speed=max(0.,statistics.mean(u.p.speed for u in alive)-statistics.mean(u.p.speed for u in flee))
                base=(min(self.param("chase_down_speed_comparison_cap"),speed/self.param("chase_down_speed_comparison_divider"))+len(alive)/len(win)*self.param("chase_down_surviver_ratio_multiplier"))*self.param("chase_down_damage_multiplier")
                for group,k in ((alive,"winner"),(flee,"loser")):
                    for u in group:
                        u.hp=max(0.,u.hp-u.maximum_hp*min(self.param("chase_down_maximum_damage_unary"),base*self.param("chase_down_"+k+"_modifier")))
                        if u.strength<self.param("unit_wipe_out_threshold"):u.hp=0.;u.state="destroyed"
            initial=sum(u.hp_before for u in lose);remain=sum(u.hp for u in lose)
            if initial>0 and (initial-remain)/initial>self.param("wipe_out_army_force_unary_lost") or (remain>0 and remain/sum(u.maximum_hp for u in lose)<self.param("alliance_wipe_out_loser_strength_of_max_threshold") and sum(u.hp for u in win)>remain*self.param("alliance_wipe_out_winner_loser_strength_multiple")):
                for u in lose:u.hp=0.;u.state="destroyed"
        result=[]
        for u in units:
            hp=min(u.hp_before,max(0.,u.hp))
            men=min(u.before,max(0,math.ceil(hp/u.p.hp-1e-9)))
            result.append(dict(id=u.id,type_id=u.p.key,side=u.side,max_soldiers=u.maximum,before=u.before,after=men,casualties=u.before-men,
                hp_before=u.hp_before,hp_after=round(hp,6),ammo_before=u.ammo_before,ammo_after=min(u.ammo_before,max(0,math.floor(u.ammo+1e-9))),
                state="destroyed" if men==0 else u.state,melee_damage=round(u.melee_damage,6),ranged_damage=round(u.ranged_damage,6),support_shots=round(u.support_shots,6)))
        return dict(battle_id=bid,resolver_version=VERSION,source_commit="ec51ef441d6645b0e3fff499dee4e0f19ebda477",mode="auto",status="unresolved_"+reason if winner is None else "reconstructed_field_result",apply_allowed=winner is not None,winner=winner,reason=reason,rounds=rounds,simulated_time=elapsed,regiment_deltas=result)
def main():
    p=argparse.ArgumentParser();p.add_argument("scenario");p.add_argument("--data",default="evidence");p.add_argument("--output");a=p.parse_args()
    result=Solver(a.data).resolve(json.loads(pathlib.Path(a.scenario).read_text()))
    s=json.dumps(result,indent=2)
    if a.output:pathlib.Path(a.output).write_text(s)
    else:print(s)
if __name__=="__main__":main()
