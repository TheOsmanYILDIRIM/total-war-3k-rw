import zipfile
BASE="""[core]
name: NAME
displayText: NAME
class: CustomUnitMetadata
price: 100
maxHp: HP
mass: 100
radius: 10

[graphics]
total_frames: 1
image: SHARED:blank.png

[attack]
canAttack: false

[movement]
movementType: LAND
moveSpeed: 0
"""
def unit(name,hp):return BASE.replace("NAME",name).replace("HP",str(hp))
def make_fixture(out,mutate=False):
  attacker=unit("rw_runtime_attacker",1000).replace("canAttack: false","canAttack: true\ncanAttackFlyingUnits: false\ncanAttackLandUnits: true\ncanAttackUnderwaterUnits: false\nmaxAttackRange: 150\nshootDelay: 30")+"""
[turret_1]
x: 0
y: 0
projectile: 1
[projectile_1]
directDamage: 17
life: 60
speed: 8
instant: true
"""
  counter=unit("rw_runtime_counter",100).replace("price: 100","price: 100\n@memory counter: float")+"\n[resource_probe_stock]\ndisplayName: Probe stock\n[hiddenAction_count]\nautoTrigger: if memory.counter < 3\nsetUnitMemory: counter=memory.counter+1\naddResources: probe_stock=7\n"
  if mutate:counter=counter.replace("counter+1","counter+2")
  with zipfile.ZipFile(out,"w") as z:
   z.writestr("mod-info.txt","[mod]\ntitle: RW_RUNTIME_PROBE\nminVersion: 1.15\n")
   for n,u in {"attacker":attacker,"target":unit("rw_runtime_target",1000),"control":unit("rw_runtime_control",1000),"logic":unit("rw_runtime_logic",311)+"\n[hiddenAction_probe]\nautoTrigger: if self.hp > 300\nsetUnitStats: hp=137\n","counter":counter,"false":unit("rw_runtime_false",311)+"\n[hiddenAction_probe]\nautoTrigger: if self.hp < 300\nsetUnitStats: hp=137\n"}.items():z.writestr(n+".ini",u)
