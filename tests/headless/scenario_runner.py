import probe, pathlib, tempfile, subprocess, shutil, zipfile, json, os, time, re
P=pathlib.Path; E=probe.E
import argparse, math
from fixture import make_fixture
def validate(spec):
 assert isinstance(spec["samples"],int) and 3<=spec["samples"]<=120
 assert isinstance(spec["interval_ms"],int) and 100<=spec["interval_ms"]<=2000
 assert spec["samples"]*spec["interval_ms"]<=50000
 ids=set(); fields={}
 def ident(s):return isinstance(s,str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",s)
 def num(x):return type(x) in (int,float) and math.isfinite(x)
 assert 1<=len(spec["units"])<=32 and 1<=len(spec["assertions"])<=128
 lines=[f'T\t{spec["samples"]}\t{spec["interval_ms"]}']
 for u in spec["units"]:
  n=u["id"];assert ident(n) and ident(u["type"]) and n not in ids
  assert type(u["team"]) is int and u["team"] in (0,1)
  assert all(num(u[k]) and 0<=u[k]<=2000 for k in ("x","y"))
  ids.add(n);fields[n]={"hp","maxHp","x","y"}
  lines.append(f'S\t{n}\t{u["type"]}\t{u["team"]}\t{u["x"]}\t{u["y"]}')
  for k,v in u.get("queries",{}).items():
   assert ident(k) and k not in fields[n] and isinstance(v,str) and 0<len(v)<=512 and not any(c in v for c in "\r\n\t")
   fields[n].add(k);lines.append(f'Q\t{n}\t{k}\t{v}')
  assert len(fields[n])<=20
 seen=set()
 for a in spec["assertions"]:
  assert ident(a["id"]) and a["id"] not in seen;seen.add(a["id"])
  assert a["unit"] in fields and a["field"] in fields[a["unit"]]
  assert a["op"] in ("first_eq","last_eq","all_eq","decrease","increase","loss_multiple")
  if a["op"] not in ("increase","decrease"):assert num(a["value"])
  if a["op"]=="loss_multiple":assert a["value"]>0
 return "\n".join(lines)+"\n"
def evaluate(spec,rows,log):
 expected=spec["samples"]; checks=[]
 ids={u["id"] for u in spec["units"]}
 complete=set(rows)==ids and all(len(v)==expected and len({x[1] for x in v})==1 and all(b[0]>a[0] for a,b in zip(v,v[1:])) for v in rows.values()) and "RWTEST END" in log and "RWTEST ERROR" not in log
 complete=complete and len({tuple(x[0] for x in v) for v in rows.values()})==1
 for a in spec["assertions"]:
  vals=[v[2].get(a["field"]) for v in rows.get(a["unit"],[])]
  ok=False;op=a["op"];target=a.get("value")
  if complete and len(vals)==expected and all(v is not None and math.isfinite(v) for v in vals):
   eq=lambda x,y:math.isclose(x,y,rel_tol=0,abs_tol=1e-5)
   if op=="first_eq":ok=eq(vals[0],target)
   elif op=="last_eq":ok=eq(vals[-1],target)
   elif op=="all_eq":ok=all(eq(v,target) for v in vals)
   elif op=="decrease":ok=vals[-1]<vals[0]
   elif op=="increase":ok=vals[-1]>vals[0]
   elif op=="loss_multiple":ok=all(b<=a and eq((a-b)/target,round((a-b)/target)) for a,b in zip(vals,vals[1:])) and vals[-1]<vals[0]
  checks.append(dict(id=a["id"],passed=ok,observed=vals,expected=a))
 return complete,checks
def main():
 parser=argparse.ArgumentParser();parser.add_argument("--scenario",type=P,default=P(__file__).with_name("scenario.json"));parser.add_argument("--mod",type=P);parser.add_argument("--negative-control",action="store_true");args=parser.parse_args()
 if args.negative_control and args.mod:parser.error("negative control only for built-in fixture")
 spec=json.loads(args.scenario.read_text());tsv=validate(spec);(E/"scenario.json").write_text(json.dumps(spec,indent=2))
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
  if args.mod:shutil.copyfile(args.mod,mods/"runtime.rwmod")
  else:make_fixture(mods/"runtime.rwmod",args.negative_control)
  shutil.copyfile(mods/"runtime.rwmod",E/"runtime.rwmod")
  (dest/"scenario.tsv").write_text(tsv,encoding="utf-8")
  src=P(__file__).with_name("ScenarioProbe.java")
  probe.run("javac","--release","17","-d",str(root),str(src))
  manifest=root/"manifest";manifest.write_text("Premain-Class: ScenarioProbe\n")
  probe.run("jar","cfm",str(dest/"agent.jar"),str(manifest),"-C",str(root),"ScenarioProbe.class")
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
  for i,p in enumerate(sorted(dest.rglob("*.log"))):
   if p.is_file() and not p.is_symlink() and p.stat().st_size<4000000:shutil.copyfile(p,E/("engine-file-"+str(i)+".log"))
  s=log.read_text(errors="replace"); print(s[-60000:])
  rows={}
  for l in s.splitlines():
   m=re.search(r"RWTEST SAMPLE (\d+) ([A-Za-z_][A-Za-z0-9_]*) id=(\d+) (.*)",l)
   if m:rows.setdefault(m[2],[]).append((int(m[1]),m[3],{k:float(v) for k,v in re.findall(r"(\S+)=(-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)",m[4])}))
  complete,checks=evaluate(spec,rows,s)
  failures=[c["id"] for c in checks if not c["passed"]]
  ok=complete and (set(failures)=={"memory_final","resource_final"} if args.negative_control else not failures)
  result=dict(engine="CNKD NEXT 2.3.2",commit=os.environ.get("GITHUB_SHA"),mod_sha256=probe.sha(E/"runtime.rwmod"),scenario_sha256=probe.sha(E/"scenario.json"),sample_counts={k:len(v) for k,v in rows.items()},ticks=sorted({x[0] for v in rows.values() for x in v}),complete=complete,checks=checks,negative_control=args.negative_control,qualification=("EXPECTED_MUTATION_REJECTED" if args.negative_control else "LIVE_BEHAVIOR_OBSERVED") if ok else "INCONCLUSIVE_OR_FAILED",raw_log_sha256=probe.sha(log))
  (E/"runtime-result.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
  if not ok:raise SystemExit(1)
if __name__=="__main__":main()
