"""2019-data / later-Warscape structural reconstruction. NOT original 3K BCOP.
Separate pair forecasts, line simulation and outcome. Unsupported features fail closed.
"""
from dataclasses import dataclass
from collections import defaultdict
import argparse,json,math,pathlib,statistics
from delegate_solver_v2 import Solver as Data,clip,integer,real

VERSION="2019-bcop-architecture-0.3.1"
MAX_STEPS=200
EPS=1e-8
@dataclass
class Regiment:
    id:str;side:str;p:object;maximum:int;before:int;initial_hp:float;hp:float
    ammo_before:int;ammo:float;break_fraction:float
    state:str="active";charged:bool=False;fired:float=0.;melee:float=0.;missile:float=0.
    @property
    def full_hp(self):return self.maximum*self.p.hp
    @property
    def men(self):
        return self.before*(1-clip(1-self.hp/self.initial_hp,0,1)**1.5)
    @property
    def cp(self):
        return (self.p.melee_cp+self.p.missile_cp*(self.ammo>EPS))*self.hp/self.full_hp
    @property
    def ranged(self):return self.p.ranged and self.ammo>EPS
@dataclass(frozen=True)
class Forecast:
    duration:float;hp_per_sec:float;kps:float;shots_per_sec:float=0.
    @property
    def shot_damage(self):return self.hp_per_sec/self.shots_per_sec if self.shots_per_sec>0 else 0.

def armour_damage(base,ap,armour):
    # WH3 report uses a uniform half-to-full armour roll; expected reduction.
    # Integrate clipping analytically rather than applying a mean after clipping.
    lo=max(0.,armour*.5);hi=max(lo,armour)
    if hi==lo:reduction=clip(lo,0,100)
    elif lo>=100:reduction=100.
    elif hi<=100:reduction=(lo+hi)/2
    else:reduction=((100**2-lo**2)/2+100*(hi-100))/(hi-lo)
    return max(0.,base*(1-reduction/100)+ap)

def casualties(count,damage,hp):
    return count*clip(damage/hp,0,1)**1.5 if hp>0 else count

class Solver(Data):
    def __init__(self,path="evidence"):
        super().__init__(path,context_weight=0)
        self.skirmish=sorted((float(r["relative_speed_skirmisher_to_other"]),float(r["proportional_effectiveness_skirmisher_to_other"])) for r in self.rules.table("campaign_autoresolver_skirmish_effectiveness_relative_to_speeds"))
        # 2019 _kv_rules.xml anchors (see provenance); source use by 2019 BCOP unverified.
        self.hit_base=100.;self.hit_min=0.;self.hit_max=100.;self.hit_coefficient=1.
    def build(self,r,side):
        p=self.profile(r["type_id"])
        if not isinstance(r["id"],str) or not r["id"] or len(r["id"])>128:raise ValueError("regiment id")
        if set(r)-{"id","type_id","max_soldiers","soldiers","hp","ammo"}:raise ValueError("unsupported regiment fields")
        n=integer(r.get("max_soldiers",p.n),"max soldiers",1,10000)
        men=integer(r.get("soldiers",n),"soldiers",1,n)
        hp=real(r.get("hp",men*p.hp),"HP",EPS,men*p.hp)
        ammo=integer(r.get("ammo",p.ammo),"ammo",0,p.ammo)
        # Missing 3K morale-band constants: sqrt(relative leadership) times
        # damage budget inferred from source retreat threshold. Not a vanilla formula.
        br=clip((1-self.param("unit_base_retreat_threshold"))*math.sqrt(max(1,p.morale)/self.morale_ref),.05,1.)
        return Regiment(r["id"],side,p,n,men,hp,hp,ammo,float(ammo),br)
    def melee_raw(self,a,b):
        # Use formation depth and entity mass as radius proxy; the exact 3K
        # radius/formation adapter and splash/charge conditions remain unknown.
        pa,pb=a.p,b.p
        ra,rb=math.sqrt(max(1,pa.mass)),math.sqrt(max(1,pb.mass))
        wa=ra*(2*pa.rank_depth+a.before/pa.rank_depth)
        wb=rb*(2*pb.rank_depth+b.before/pb.rank_depth)
        engaged=min(a.before,min(wa,wb)/ra)
        bonus=pa.anti_cav if pb.cavalry else pa.anti_inf
        hit=clip(self.hit_base+self.hit_coefficient*(pa.attack+bonus-pb.evasion),self.hit_min,self.hit_max)/100
        damage=armour_damage(pa.melee_base+bonus,pa.melee_ap,pb.armour+pb.shield)*hit
        # WH3 uses one expected attack per duel timestep. 3K interval usage is
        # unknown; use source weapon interval as reconstruction choice.
        return engaged*min(damage,b.initial_hp/b.before)/pa.melee_interval
    def melee_pair(self,a,b):
        x,y=self.melee_raw(a,b),self.melee_raw(b,a)
        tx=b.initial_hp*b.break_fraction/x if x>EPS else math.inf
        ty=a.initial_hp*a.break_fraction/y if y>EPS else math.inf
        t=min(tx,ty)
        if not math.isfinite(t):return Forecast(0,0,0),Forecast(0,0,0)
        t=max(EPS,t)
        kx=casualties(b.before,x*t,b.initial_hp)/t
        ky=casualties(a.before,y*t,a.initial_hp)/t
        cap=self.param("bound_max_melee_strength_proportion")
        # Documented KPS cap, not a CP multiplier. Zero-opponent case unresolved;
        # allow damage from nonzero striker rather than invulnerability.
        sx=min(1,cap*ky/kx) if kx>EPS and ky>EPS else 1
        sy=min(1,cap*kx/ky) if kx>EPS and ky>EPS else 1
        return Forecast(t,x*sx,kx*sx),Forecast(t,y*sy,ky*sy)
    def ranged_pair(self,a,b):
        if not a.p.ranged or a.ammo_before<=0:return Forecast(0,0,0)
        # WH3 inverse-square form at the source BCOP range multiplier;
        # missing accuracy adapter is approximated by existing profile accuracy.
        d=max(.01,a.p.radius*self.param("battle_missile_range_modifier_used_in_ranged_combat"))
        hit=clip(a.p.accuracy*(a.p.radius/d)**2,.01,1)*(1-clip(b.p.block/100,0,1))
        shot=min(b.initial_hp/b.before,armour_damage(a.p.ranged_base,a.p.ranged_ap,b.p.armour+b.p.shield)*hit)
        if shot<=EPS:return Forecast(0,0,0)
        rate=min(a.before/a.p.reload,self.param("bound_max_ammo_per_second_mod_unit_size")*a.maximum)
        shots=min(a.ammo_before*a.before,math.ceil(b.initial_hp*b.break_fraction/shot))
        t=shots/rate
        k=casualties(b.before,shots*shot,b.initial_hp)/t
        scale=min(1,self.param("bound_max_ranged_kills_per_second")/k) if k>EPS else 1
        return Forecast(t,shot*rate*scale,k*scale,rate)
    def skirmish_fraction(self,ratio):
        if ratio<=self.skirmish[0][0]:return self.skirmish[0][1]
        for (a,x),(b,y) in zip(self.skirmish,self.skirmish[1:]):
            if ratio<=b:return x+(y-x)*(ratio-a)/(b-a)
        return self.skirmish[-1][1]
    def can_skirmish(self,u):
        l=self.land[self.main[u.p.key]["land_unit"]]
        return u.ranged and l["can_skirmish"].lower() in ("1","true")
    @staticmethod
    def front(us):
        return [u for u in us if not u.ranged] or us
    @staticmethod
    def active(us):return [u for u in us if u.state=="active" and u.hp>EPS]
    def precompute(self,a,b):
        m={};r={}
        for u in a:
            for v in b:
                m[u.id,v.id],m[v.id,u.id]=self.melee_pair(u,v)
                r[u.id,v.id]=self.ranged_pair(u,v);r[v.id,u.id]=self.ranged_pair(v,u)
        return m,r
    def step(self,a,b,m,r,gap,elapsed,dt):
        fa,fb=self.front(a),self.front(b)
        def velocity(front):
            if all(u.ranged and gap<=u.p.radius for u in front):return 0.
            return min(u.p.speed for u in front)
        v=velocity(fa)+velocity(fb);newgap=max(0.,gap-v*dt)
        contact_time=max(0.,dt-gap/v) if v>EPS else (dt if gap<=EPS else 0.)
        contact_time=min(dt,contact_time)
        damage=defaultdict(float);md=defaultdict(float);rd=defaultdict(float);shots=defaultdict(float);engaged=set()
        def hp_rate(u,f):return f.hp_per_sec*clip(u.men/u.before,0,1)
        def shoot(u,w,t):
            f=r[u.id,w.id]
            if t<=EPS or not u.ranged or f.shots_per_sec<=EPS:return
            n=min(max(0.,u.ammo*u.before-shots[u.id]),f.shots_per_sec*u.men/u.before*t)
            val=n*f.shot_damage;shots[u.id]+=n;damage[w.id]+=val;rd[u.id]+=val
        def strike(u,w,t,scale=1.):
            val=hp_rate(u,m[u.id,w.id])*t*scale
            damage[w.id]+=val;md[u.id]+=val
        def charge(u,w):
            if u.charged:return
            u.charged=True
            # Charge impact proxy: measured speed/mass ratio, source charge stat;
            # charge-reflect attribute prevents double damage on attacker and defender.
            if not u.p.cavalry:return
            val=min(u.men,w.men)*u.p.charge*math.sqrt(u.p.mass/max(1.,w.p.mass))
            victim=u if w.p.reflector else w
            damage[victim.id]+=val
        if contact_time>EPS:
            def quality(pair):
                u,w=pair;x=m[u.id,w.id].kps;y=m[w.id,u.id].kps
                # Symmetric highest favorable exchange; deterministic unit-ID tie.
                return (-max((x+EPS)/(y+EPS),(y+EPS)/(x+EPS)),tuple(sorted((u.id,w.id))))
            pairs=sorted(((u,w) for u in fa for w in fb),key=quality)
            extra=defaultdict(int)
            for u,w in pairs:
                if u.id in engaged or w.id in engaged:continue
                engaged.update((u.id,w.id))
                t=contact_time
                sk= u if self.can_skirmish(u) and not self.can_skirmish(w) else w if self.can_skirmish(w) and not self.can_skirmish(u) else None
                if sk:
                    other=w if sk is u else u
                    st=min(t*self.skirmish_fraction(sk.p.speed/max(EPS,other.p.speed)),sk.p.radius/max(EPS,other.p.speed))
                    shoot(sk,other,st);t-=st
                if t>EPS:
                    charge(u,w);charge(w,u);strike(u,w,t);strike(w,u,t)
            # Excess attack limits independently of retreat and target retaliation.
            for own,opp in ((fa,fb),(fb,fa)):
                for u in own:
                    if u.id in engaged:continue
                    allowed=[w for w in opp if extra[w.id]<self.param("max_attackers_damaging_a_single_target_in_excess_melee")]
                    if not allowed:continue
                    w=max(allowed,key=lambda w:(m[u.id,w.id].kps,-w.cp,w.id))
                    extra[w.id]+=1;engaged.add(u.id)
                    strike(u,w,contact_time,self.param("battle_excess_melee_damage_multiplier"))
                    if extra[w.id]<=self.param("num_excess_melee_units_receiving_casualties_from_target"):
                        strike(w,u,contact_time,self.param("battle_excess_melee_damage_received_from_target_multiplier"))
        # Fire during approach, and reserve fire from behind the friendly line.
        # 0.75-range group spacing comes from later-engine RE; 3K applicability unknown.
        for own,opp,front,oppfront in ((a,b,fa,fb),(b,a,fb,fa)):
            assigned=set()
            for u in own:
                if not u.ranged:continue
                offset=0 if u in front else .75*u.p.radius
                reach=max(0.,u.p.radius-offset)
                available=dt if gap<=reach else max(0.,dt-(gap-reach)/v) if v>EPS else 0.
                if u.id in engaged:available=max(0.,available-contact_time)
                cand=[w for w in oppfront if w.id not in assigned] or oppfront
                w=min(cand,key=lambda w:(r[w.id,u.id].kps,-w.cp,w.id))
                assigned.add(w.id);shoot(u,w,available)
        # Apply accumulated damage simultaneously. Interpolate first morale-break
        # crossing to avoid overshoot artifacts. No fabricated damage for no-contact.
        fraction=1.
        for u in a+b:
            threshold=u.initial_hp*(1-u.break_fraction)
            if damage[u.id]>EPS and u.hp>threshold and u.hp-damage[u.id]<threshold:
                fraction=min(fraction,(u.hp-threshold)/damage[u.id])
        # Charge is a one-off event; restore on zero-length step only.
        elapsed2=elapsed+dt*fraction
        for u in a+b:
            u.hp=max(0.,u.hp-damage[u.id]*fraction)
            u.ammo=max(0.,u.ammo-shots[u.id]*fraction/u.before)
            u.fired+=shots[u.id]*fraction;u.melee+=md[u.id]*fraction;u.missile+=rd[u.id]*fraction
            if u.hp<=EPS or u.men<.5:u.hp=0.;u.state="destroyed"
            elif u.hp<=u.initial_hp*(1-u.break_fraction)+EPS:u.state="routed"
        if elapsed2>=self.param("min_battle_time_before_retreat"):
            for own,opp in ((a,b),(b,a)):
                aa,bb=self.active(own),self.active(opp)
                if len(aa)*self.param("num_units_multiplier_vs_enemy_to_allow_retreat")>len(bb):
                    for u in aa:
                        if u.men/u.maximum<self.param("unit_base_retreat_threshold"):u.state="retreated"
        return max(0.,gap-v*dt*fraction),dt*fraction,any(x*fraction>EPS for x in damage.values())
    def transfer(self,us):
        if not self.param("damage_transfer_enabled"):return 0.
        # Approximate source-described post-battle equalisation. Conservation
        # in absolute HP; never revive a destroyed regiment or exceed initial HP.
        alive=[u for u in us if u.hp>EPS]
        if len(alive)<2:return 0.
        average=sum(u.initial_hp-u.hp for u in alive)/sum(u.initial_hp for u in alive)
        ranked=sorted(alive,key=lambda u:(-((u.initial_hp-u.hp)/u.initial_hp),u.id))
        n=max(1,int(len(alive)*self.param("damage_transfer_proportion_of_alliance")))
        src=ranked[:n];dst=ranked[n:];total=0.
        for u in src:
            need=max(0.,u.initial_hp*(1-average)-u.hp)
            for w in reversed(dst):
                available=max(0.,w.hp-max(w.full_hp*self.param("damage_transfer_min_health_remaining"),w.initial_hp*(1-average)))
                amount=min(need,available)
                u.hp+=amount;w.hp-=amount;need-=amount;total+=amount
                if need<=EPS:break
        return total
    def resolve(self,scenario):
        if set(scenario)-{"battle_id","attacker","defender","initial_distance","battle_type"}:raise ValueError("unsupported scenario fields")
        if scenario.get("battle_type","generic_battle")!="generic_battle":raise ValueError("field only")
        bid=scenario["battle_id"]
        if not isinstance(bid,str) or not bid:raise ValueError("battle id")
        sides=[]
        for side in ("attacker","defender"):
            rs=scenario[side]
            if not isinstance(rs,list) or not 1<=len(rs)<=64:raise ValueError("1..64 regiments")
            sides.append(sorted([self.build(x,side) for x in rs],key=lambda u:u.id))
        a,b=sides;units=a+b
        if len({u.id for u in units})!=len(units):raise ValueError("duplicate id")
        m,r=self.precompute(a,b)
        gap=real(scenario.get("initial_distance",200),"distance",0,10000);elapsed=0.;rounds=0;reason="round_limit"
        for i in range(MAX_STEPS):
            aa,bb=self.active(a),self.active(b)
            if not aa or not bb:break
            old=gap
            gap,used,progress=self.step(aa,bb,m,r,gap,elapsed,self.dt*(4 if i>=150 else 1))
            elapsed+=used;rounds+=1
            if old==gap and not progress:reason="stalemate";break
        aa,bb=self.active(a),self.active(b)
        winner="attacker" if aa and not bb else "defender" if bb and not aa else "draw" if not aa and not bb else None
        if winner is not None:reason="no_active_regiments"
        transfer=0.
        if winner in ("attacker","defender"):
            win,lose=(a,b) if winner=="attacker" else (b,a)
            transfer=self.transfer(lose)+self.transfer(win)
            ws=self.active(win)
            if ws:
                speed=statistics.mean(u.p.speed for u in ws)
                for group,label in ((win,"winner"),(lose,"loser")):
                    for u in group:
                        if u.state not in ("routed","retreated") or u.hp<=EPS:continue
                        amount=(clip((speed-u.p.speed)/self.param("chase_down_speed_comparison_divider"),0,self.param("chase_down_speed_comparison_cap"))+u.men/u.maximum*self.param("chase_down_surviver_ratio_multiplier"))*self.param("chase_down_"+label+"_modifier")*self.param("chase_down_damage_multiplier")
                        u.hp=max(0.,u.hp-u.full_hp*min(amount,self.param("chase_down_maximum_damage_unary")))
            for u in units:
                if u.men/u.maximum<self.param("unit_wipe_out_threshold") or u.men<.5:u.hp=0.;u.state="destroyed"
            l=sum(u.men for u in lose);w=sum(u.men for u in win)
            if 1-l/sum(u.before for u in lose)>self.param("wipe_out_army_force_unary_lost") or (l<sum(u.maximum for u in lose)*self.param("alliance_wipe_out_loser_strength_of_max_threshold") and w>l*self.param("alliance_wipe_out_winner_loser_strength_multiple")):
                for u in lose:u.hp=0.;u.state="destroyed"
        result=[]
        for u in units:
            n=min(u.before,max(0,math.ceil(u.men-EPS))) if u.hp>EPS else 0
            result.append(dict(id=u.id,side=u.side,type_id=u.p.key,max_soldiers=u.maximum,before=u.before,after=n,casualties=u.before-n,hp_before=u.initial_hp,hp_after=round(u.hp,6),hp_per_entity_after=round(u.hp/n,6) if n else 0,ammo_before=u.ammo_before,ammo_after=max(0,math.floor(u.ammo+EPS)),state=u.state if n else "destroyed",shots=round(u.fired,6),melee_damage=round(u.melee,6),ranged_damage=round(u.missile,6)))
        return dict(battle_id=bid,resolver_version=VERSION,winner=winner,reason=reason,rounds=rounds,simulated_time=elapsed,regiment_deltas=result,post_transfer_hp=transfer,pair_forecasts=len(m)+len(r),simulation_resolved=winner is not None,apply_allowed=False,calibrated_vanilla=False,mode="auto",status="research_only")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("scenario");p.add_argument("--data",default="evidence");args=p.parse_args()
    print(json.dumps(Solver(args.data).resolve(json.loads(pathlib.Path(args.scenario).read_text())),indent=2))
