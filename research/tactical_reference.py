"""Independent stochastic 2-D soldier battle. Not a Total War executable.
Only original data tables are shared with the autoresolver. No CP, KPS,
precomputed outcomes, aggregate HP->casualty curve, or pursuit.
"""
import csv,json,hashlib,pathlib,math
import numpy as np
from scipy.spatial import cKDTree
DT=.5
MAX_SECONDS=900
class Tactical:
 def __init__(self,path="evidence"):
  self.path=pathlib.Path(path)
  mf=json.loads((self.path/"manifest.json").read_text())
  assert mf["source_commit"]=="ec51ef441d6645b0e3fff499dee4e0f19ebda477"
  self.mf={r["table"]:r for r in mf["tables"]}
  def table(name,key="key"):
   p=self.path/(name+".tsv")
   assert hashlib.sha256(p.read_bytes()).hexdigest()==self.mf[name]["tsv_sha256"]
   rows=list(csv.DictReader(p.open(),delimiter="\t"))
   assert len(rows)==self.mf[name]["rows"]
   return {r[key]:r for r in rows} if key else rows
  self.main=table("main_units","unit");self.land=table("land_units")
  self.weapon=table("melee_weapons");self.missile=table("missile_weapons")
  self.projectile=table("projectiles");self.armour=table("unit_armour_types")
  self.shield=table("unit_shield_types");self.entity=table("battle_entities")
  self.composed=table("composed_entities");self.templates=table("land_units_templates",None)
  self.cache={}
 def profile(self,key):
  if key in self.cache:return self.cache[key]
  m=self.main[key];l=self.land[m["land_unit"]];cav=l["class"].startswith("cav_")
  if not l["class"].startswith(("inf_","cav_")):raise ValueError("unsupported class")
  if any(float(l[k]) for k in ("damage_mod_all","damage_mod_physical","damage_mod_missile")):raise ValueError("unsupported resistance")
  t=[r for r in self.templates if r["land_unit"]==l["key"]]
  n=sum(int(r["num_composed_entities"])*int(self.composed[r["composed_entity"]]["num_men"]) for r in t)
  hp=sum(float(r["hp_pool"]) for r in t)/n
  if n<2:raise ValueError("single entity")
  w=self.weapon[l["primary_melee_weapon"]];s=self.shield[l["shield"]]
  e=self.entity["3k_main_"+("cavalry" if cav else "infantry")+"_unit_"+m["weight"]]
  p=dict(n=n,hp=hp,cav=cav,depth=int(l["rank_depth"]),speed=float(e["run_speed"]),mass=float(e["mass"]),reach=float(w["weapon_length"]),charge=float(l["charge_bonus"]),reflect="charge_reflector_vs_large" in l["attribute_group"],morale=float(l["morale"]),attack=float(l["melee_attack"]),defence=float(l["melee_defence"])+float(s["shield_defence_value"]),armor=float(self.armour[l["armour"]]["armour_value"])+float(s["shield_armour_value"]),block=float(s["missile_block_chance"])/100,base=float(w["damage"]),ap=float(w["ap_damage"]),bonus_cav=float(w["bonus_v_cavalry"]),bonus_inf=float(w["bonus_v_infantry"]),interval=float(w["melee_attack_interval"])*(1-float(l["melee_attack_interval_reduction_percentage"])/100),range=0.,ammo=0,reload=1.,rbase=0.,rap=0.,accuracy=float(l["accuracy"]),cal_distance=50.,cal_area=1.,skirmish=l["can_skirmish"]=="1")
  if l["primary_missile_weapon"]:
   q=self.projectile[self.missile[l["primary_missile_weapon"]]["default_projectile"]]
   if q["explosion_type"] or int(q["projectile_number"])!=1 or int(q["shots_per_volley"])!=1:raise ValueError("complex projectile")
   p.update(range=float(q["effective_range"]),ammo=int(l["primary_ammo"]),reload=float(q["base_reload_time"])*(1-float(l["reload_time_reduction_percentage"])/100),rbase=float(q["damage"]),rap=float(q["ap_damage"]),cal_distance=float(q["calibration_distance"]),cal_area=float(q["calibration_area"]))
  self.cache[key]=p;return p
 def run(self,scene,seed,dt=DT):
  rng=np.random.default_rng(seed)
  regs=[];coords=[];hp=[];ammo=[];owners=[];sides=[];ps=[]
  for side,label in enumerate(("attacker","defender")):
   rows=sorted(scene[label],key=lambda r:r["id"])
   for k,r in enumerate(rows):
    p=self.profile(r["type_id"]);n=r.get("soldiers",r.get("max_soldiers",p["n"]))
    maximum=r.get("max_soldiers",p["n"]);a=r.get("ammo",p["ammo"])
    assert 0<n<=maximum and 0<=a<=p["ammo"]
    initial=r.get("hp",n*p["hp"])
    assert 0<initial<=n*p["hp"]
    spacing=2.5 if p["cav"] else 1.4 # independent assumed physical footprint
    width=math.ceil(n/max(1,p["depth"]))
    rank=np.arange(n)//width;col=np.arange(n)%width
    direction=1 if side==0 else -1
    # Separate ranks and put missile formations behind their own frontline.
    offset=12 if p["ammo"]>0 and any(self.profile(x["type_id"])["ammo"]==0 for x in rows) else 0
    x=-direction*(scene["initial_distance"]/2+rank*spacing+offset)
    y=(col-(width-1)/2)*spacing+(k-(len(rows)-1)/2)*max(24.,width*spacing+4)
    coords.extend(zip(x,y));hp.extend([initial/n]*n);ammo.extend([a]*n)
    owners.extend([len(regs)]*n);sides.extend([side]*n);ps.extend([p]*n)
    regs.append(dict(id=r["id"],side=label,type_id=r["type_id"],before=n,initial_hp=initial,initial_ammo=a,p=p))
  pos=np.array(coords,dtype=float);hp=np.array(hp);initial_hp=hp.copy()
  ammo=np.array(ammo,dtype=int);owner=np.array(owners);side=np.array(sides);N=len(hp)
  P={k:np.array([p[k] for p in ps]) for k in ps[0]}
  initial_pos=pos.copy();charge=np.zeros(N,bool);routed=np.zeros(len(regs),bool)
  melee_clock=rng.random(N)*P["interval"];ranged_clock=rng.random(N)*P["reload"]
  shots=np.zeros(N,int);hits=np.zeros(N,int);charges=0;reflections=0;melee_hits=0;elapsed=0.
  for tick in range(round(MAX_SECONDS/dt)):
   active=(hp>0)&~routed[owner]
   if not np.any(active&(side==0)) or not np.any(active&(side==1)):break
   damage=np.zeros(N);movement=np.zeros_like(pos);melee_clock-=dt;ranged_clock-=dt
   for s in (0,1):
    own=np.flatnonzero(active&(side==s));opp=np.flatnonzero(active&(side!=s))
    tree=cKDTree(pos[opp]);dist,ii=tree.query(pos[own]);target=opp[ii]
    diff=pos[target]-pos[own];direction=diff/np.maximum(dist[:,None],1e-6)
    reach=P["reach"][own]+np.where(P["cav"][own]|P["cav"][target],1.0,.5)
    close=dist<=reach
    shooting=(ammo[own]>0)&(P["range"][own]>0)&~close
    in_range=shooting&(dist<=P["range"][own])
    # A missile soldier withdraws only if a pursuer is close and slower.
    flee=in_range&P["skirmish"][own]&(dist<18)&(P["speed"][own]>P["speed"][target])
    step=np.minimum(P["speed"][own]*dt,np.maximum(0,dist-reach*.9))
    moving=~close&~in_range
    movement[own[moving]]=direction[moving]*step[moving,None]
    movement[own[flee]]=-direction[flee]*P["speed"][own[flee],None]*dt*.85
    # Local crowd repulsion (same-side); no abstract frontage multipliers.
    if len(own)>1:
     dd,nn=cKDTree(pos[own]).query(pos[own],k=2)
     sep=np.where(P["cav"][own],1.6,.85)
     overlap=np.maximum(0,sep-dd[:,1])
     push=pos[own]-pos[own[nn[:,1]]]
     movement[own]+=push/np.maximum(dd[:,1,None],.01)*np.minimum(overlap,dt)[:,None]
    # Each attack has a real target and independently rolled hit and armor.
    eligible=np.flatnonzero(close&(melee_clock[own]<=0))
    order=eligible[np.argsort(dist[eligible],kind="stable")]
    if len(order):
     # Limit attackers per victim using actual contact, max two at once.
     count={};chosen=[]
     for q in order:
      v=int(target[q]);c=count.get(v,0)
      if c<2:chosen.append(q);count[v]=c+1
     q=np.array(chosen,dtype=int);u=own[q];v=target[q]
     bonus=np.where(P["cav"][v],P["bonus_cav"][u],P["bonus_inf"][u])
     hit=rng.random(len(u))<np.clip((100+P["attack"][u]+bonus-P["defence"][v])/100,0,1)
     roll=rng.uniform(.5,1,len(u));val=hit*((P["base"][u]+bonus)*(1-np.clip(P["armor"][v]*roll/100,0,1))+P["ap"][u])
     np.add.at(damage,v,val);melee_hits+=int(hit.sum());melee_clock[u]+=P["interval"][u];melee_clock[u]=np.maximum(0,melee_clock[u])
     ch=(~charge[u])&P["cav"][u]&(np.linalg.norm(pos[u]-initial_pos[u],axis=1)>4)
     cu=u[ch];cv=v[ch]
     if len(cu):
      charge[cu]=True;ref=P["reflect"][cv]
      # Charge proxy: source charge stat as additional impact; reflection on braced spear.
      impact=P["charge"][cu]
      np.add.at(damage,np.where(ref,cu,cv),impact)
      charges+=len(cu);reflections+=int(ref.sum())
    firing=np.flatnonzero(in_range&~flee&(ranged_clock[own]<=0))
    if len(firing):
     u=own[firing];kk=min(12,len(opp))
     ds,ix=tree.query(pos[u],k=kk)
     if kk==1:ds=ds[:,None];ix=ix[:,None]
     choice=rng.integers(kk,size=len(u));d=ds[np.arange(len(u)),choice];v=opp[ix[np.arange(len(u)),choice]]
     allowed=d<=P["range"][u];u=u[allowed];v=v[allowed];d=d[allowed]
     # Independent geometric spread model: target projected area / spread area.
     # Calibration area interpretation is a proxy, not recovered CA aim code.
     area=np.pi*np.maximum(.5,P["cal_area"][u]*d/np.maximum(1,P["cal_distance"][u]))**2
     hit_prob=np.clip(np.where(P["cav"][v],2.,.65)/area*(1+P["accuracy"][u]/100),.01,.95)
     hit=(rng.random(len(u))<hit_prob)&(rng.random(len(u))>=P["block"][v])
     val=hit*(P["rbase"][u]*(1-np.clip(P["armor"][v]*rng.uniform(.5,1,len(u))/100,0,1))+P["rap"][u])
     np.add.at(damage,v,val);ammo[u]-=1;shots[u]+=1;hits[u]+=hit
     ranged_clock[u]=P["reload"][u]
   pos+=movement;hp=np.maximum(0,hp-damage);elapsed+=dt
   # Independent rout rule: combined headcount and health, relative morale.
   # No fitted threshold or autoresolve retreat formulas.
   for i,r in enumerate(regs):
    ids=owner==i;n=r["before"]
    health=hp[ids].sum()/r["initial_hp"];alive=np.count_nonzero(hp[ids]>0)/n
    threshold=np.clip(.50-r["p"]["morale"]/200,.15,.45)
    if elapsed>=20 and .5*health+.5*alive<threshold:routed[i]=True
  active=(hp>0)&~routed[owner]
  aa=np.any(active&(side==0));bb=np.any(active&(side==1))
  winner="attacker" if aa and not bb else "defender" if bb and not aa else "draw" if not aa and not bb else None
  units=[]
  for i,r in enumerate(regs):
   ids=owner==i;alive=int(np.count_nonzero(hp[ids]>0));n=r["before"]
   units.append({k:r[k] for k in ("id","side","type_id","before")}|dict(after=alive,casualties=n-alive,hp_before=r["initial_hp"],hp_after=float(hp[ids].sum()),shots=int(shots[ids].sum()),hits=int(hits[ids].sum()),ammo_after=int(ammo[ids].sum()),state="destroyed" if alive==0 else "routed" if routed[i] else "active"))
  return dict(winner=winner,seconds=elapsed,units=units,charges=charges,reflections=reflections,melee_hits=melee_hits,seed=seed,dt=dt,max_displacement=float(np.linalg.norm(pos-initial_pos,axis=1).max()))
