import probe, pathlib, tempfile, subprocess, shutil, zipfile, json, os, time, re
P=pathlib.Path; E=probe.E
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
def main():
 with tempfile.TemporaryDirectory(prefix="rw-runtime-") as tmp:
  root=P(tmp); archive=root/"release.zip"; dest=root/"release";dest.mkdir()
  probe.run("curl","--fail","--location","--retry","2","--max-time","120","-o",str(archive),probe.URL)
  assert probe.sha(archive)==probe.ZIP_SHA
  with zipfile.ZipFile(archive) as z:
   for f in z.infolist():assert not P(f.filename).is_absolute() and ".." not in P(f.filename).parts
   z.extractall(dest)
  assert probe.sha(dest/"Server-All.jar")==probe.JAR_SHA
  cfg=dest/"data/ServerConfig.json"; data=json.loads(cfg.read_text(encoding="utf-8-sig"));data["common"]["autoUpList"]=False;data["gameplay"].update(enableAI=True,startMinPlayerSize=0,manualStartCountdownSeconds=0,modsLoadErrorPrint=True)
  cfg.write_text(json.dumps(data),encoding="utf-8")
  shutil.rmtree(dest/"data/plugins",ignore_errors=True)
  mods=dest/"data/mods";mods.mkdir(exist_ok=True,parents=True)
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
  with zipfile.ZipFile(mods/"runtime.rwmod","w") as z:
   z.writestr("mod-info.txt","[mod]\ntitle: RW_RUNTIME_PROBE\nminVersion: 1.15\n")
   for n,u in {"attacker":attacker,"target":unit("rw_runtime_target",1000),"control":unit("rw_runtime_control",1000),"logic":unit("rw_runtime_logic",311)+"\n[hiddenAction_probe]\nautoTrigger: if self.hp > 300\nsetUnitStats: hp=137\n","false":unit("rw_runtime_false",311)+"\n[hiddenAction_probe]\nautoTrigger: if self.hp < 300\nsetUnitStats: hp=137\n"}.items():z.writestr(n+".ini",u)
  shutil.copyfile(mods/"runtime.rwmod",E/"runtime.rwmod")
  src=P(__file__).with_name("RuntimeProbe.java")
  probe.run("javac","--release","17","-d",str(root),str(src))
  manifest=root/"manifest";manifest.write_text("Premain-Class: RuntimeProbe\n")
  probe.run("jar","cfm",str(dest/"agent.jar"),str(manifest),"-C",str(root),"RuntimeProbe.class")
  probe.run("docker","pull",probe.IMAGE)
  log=E/"runtime.log";cname="rw-runtime-behaviour"
  cmd=["docker","run","--rm","--name",cname,"-i","--network","none","--cap-drop","ALL","--security-opt","no-new-privileges","--memory","2g","--cpus","2","--user",f"{os.getuid()}:{os.getgid()}","-e","HOME=/tmp","-e","JAVA_TOOL_OPTIONS=-javaagent:/work/agent.jar","-e","JAVA_OPTS=-Dfile.encoding=UTF-8 -Xms128m -Xmx1024m","-v",f"{dest}:/work","-w","/work",probe.IMAGE,"sh","./start.sh"]
  with log.open("wb") as out:
   proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT)
   def send(s):
    proc.stdin.write((s+"\n").encode());proc.stdin.flush()
   try:
    for i in range(60):
     time.sleep(1)
     if proc.poll()!=None:break
     if "服务器已启动" in log.read_text(errors="replace"):break
    send("mods");(dest/"probe-go").touch()
    for i in range(35):
     time.sleep(1)
     if (dest/"probe-ai-ready").exists():break
     if proc.poll()!=None:break
    send("players");send("startmode diagnose")
    for i in range(75):
     time.sleep(1)
     s=log.read_text(errors="replace")
     if "RWTEST END" in s or "RWTEST ERROR" in s or proc.poll()!=None:break
    if proc.poll()==None:send("gametime");send("exit")
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired:pass
   finally:
    subprocess.run(["docker","rm","-f",cname],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if proc.poll()==None:proc.kill();proc.wait()
  s=log.read_text(errors="replace"); print(s[-60000:])
  rows={}
  for l in s.splitlines():
   m=re.search(r"RWTEST SAMPLE (\d+) (rw_runtime_\w+) id=(\d+) (.*)",l)
   if m:rows.setdefault(m[2],[]).append((int(m[1]),m[3],{k:float(v) for k,v in re.findall(r"(\S+)=(-?\d+(?:\.\d+)?(?:E[+-]?\d+)?)",m[4])}))
  # Identify a *single* state field that changes with real attack hits of 17,
  # and independently discriminates true/false LogicBoolean actions.
  names=["rw_runtime_"+n for n in ["attacker","target","control","logic","false"]]
  complete=all(n in rows and len(rows[n])>=3 for n in names)
  candidates=[]; ticks=[]
  if complete:
   ticks=[v[0] for r in rows.values() for v in r]; keys=set.intersection(*(set(v[2]) for n in names for v in rows[n]))
   for k in sorted(keys):
    t=[v[2][k] for v in rows[names[1]]]; c=[v[2][k] for v in rows[names[2]]]; a=[v[2][k] for v in rows[names[0]]]; logic=[v[2][k] for v in rows[names[3]]]; false=[v[2][k] for v in rows[names[4]]]
    if k=="hp" and all(x==1000 for x in c+a) and t[0]==1000 and t[-1]<t[0] and all(x<=1000 and x>=0 and abs((1000-x)/17-round((1000-x)/17))<1e-5 for x in t) and logic[0]==311 and logic[-1]==137 and all(x==311 for x in false):
     candidates.append(dict(field=k,target=t,control=c,attacker=a,logic=logic,false=false))
  ok=len(candidates)==1 and max(ticks)>min(ticks) and "RWTEST END" in s and "RWTEST ERROR" not in s
  result=dict(engine="CNKD NEXT 2.3.2",commit=os.environ.get("GITHUB_SHA"),sample_counts={k:len(v) for k,v in rows.items()},ticks=[min(ticks),max(ticks)] if ticks else [],state_candidates=candidates,qualification="LIVE_BEHAVIOR_OBSERVED" if ok else "INCONCLUSIVE",raw_log_sha256=probe.sha(log))
  (E/"runtime-result.json").write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))
  if not ok:raise SystemExit(1)
if __name__=="__main__":main()
