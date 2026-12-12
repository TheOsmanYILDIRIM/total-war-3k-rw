#!/usr/bin/env python3
"""Qualification only: acceptance/rejection by external engine, never simulated."""
import concurrent.futures, hashlib, json, os, pathlib, re, shutil, subprocess, tempfile, time, zipfile
P=pathlib.Path
E=P("evidence").resolve(); E.mkdir(exist_ok=True)
URL="https://github.com/YiChex/CNKD-NEXT-RW-HPS/releases/download/2.3.2/CNKD.NEXT.2.3.2.zip"
ZIP_SHA="bed26984bcc30e8defe3a95e564dbdc1e57a8213f9873c0a13de520cab9d6b74"
JAR_SHA="92950c42de90e4aced56a12a9975f3098d689e7d1e75b14a0aeec9ad93e85007"
IMAGE="eclipse-temurin:17-jre"
UNIT="""[core]
name: rw_probe_unit
displayText: RW probe
class: CustomUnitMetadata
copyFrom: base.template
price: 100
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

[hiddenAction_probe]
autoTrigger: if self.hp > 0
setUnitStats: hp=100
"""
def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def case(root, name, unit):
    dest=root/name
    shutil.copytree(root/"release",dest)
    mods=dest/"data/mods"; mods.mkdir(parents=True, exist_ok=True)
    cfg=dest/"data/ServerConfig.json"
    data=json.loads(cfg.read_text(encoding="utf-8-sig"))
    data["common"]["autoUpList"]=False
    cfg.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    # Never enable external identity reporting. Network is also disabled.
    plugins=dest/"data/plugins"
    if plugins.is_dir():
        shutil.rmtree(plugins)
    if unit is not None:
        with zipfile.ZipFile(mods/"rw_probe.rwmod","w") as z:
            z.writestr("mod-info.txt","[mod]\ntitle: RW_PROBE_IDENTICAL\nminVersion: 1.15\n")
            z.writestr("probe.ini",unit)
            z.writestr("base.template","[core]\nmaxHp: "+("NOT_A_NUMBER" if name=="bad_hp" else "100")+"\n")
        shutil.copyfile(mods/"rw_probe.rwmod",E/("rw_probe_"+name+".rwmod"))
    log=E/(name+".log")
    cname="rw-qualification-"+name
    cmd=["docker","run","--rm","--name",cname,"-i","--network","none","--cap-drop","ALL","--security-opt","no-new-privileges","--memory","2g","--cpus","1","--user",f"{os.getuid()}:{os.getgid()}","-e","HOME=/tmp","-e","JAVA_OPTS=-Dfile.encoding=UTF-8 -Xms128m -Xmx1024m","-v",f"{dest}:/work","-w","/work",IMAGE,"sh","./start.sh"]
    sent=False; ready=False
    with log.open("wb") as out:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                time.sleep(1)
                if proc.poll() is not None: break
                s=log.read_text(errors="replace")
                if "服务器已启动" in s or re.search(r"Server started|server startup complete",s,re.I):
                    ready=True; break
            if proc.poll() is None:
                proc.stdin.write(b"version\nstartmode bootcheck\nmods\nmods status\n");proc.stdin.flush();sent=True
                time.sleep(8)
                if proc.poll() is None:
                    proc.stdin.write(b"exit\n");proc.stdin.flush()
            try: proc.wait(timeout=10)
            except subprocess.TimeoutExpired: pass
        finally:
            subprocess.run(["docker","rm","-f",cname],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if proc.poll() is None: proc.kill();proc.wait()
    s=log.read_text(errors="replace")
    # Preserve runtime logs in addition to console logs.
    file_logs=[]
    for p in sorted(dest.rglob("*.log")):
        if not p.is_file() or p.is_symlink() or p.stat().st_size>4_000_000: continue
        rel=str(p.relative_to(dest)); safe=re.sub(r"[^A-Za-z0-9_.-]","_",rel)
        shutil.copyfile(p,E/(name+"-"+safe)); file_logs.append(p.read_text(errors="replace"))
    diagnostics=s+"\n"+"\n".join(file_logs)
    clean=re.sub(r"\x1b\[[0-9;]*m","",s)
    registered=bool(re.search(r"ID:\s*\d+\s+名字:\s*RW_PROBE_IDENTICAL\s*$",clean,re.M))
    loaded_counts=re.findall(r"模组加载完成:\s*(\d+)\s*个",clean)
    archive_counts=re.findall(r"modMaps.archivesScanned=(\d+)",clean)
    # ModManage.loadOnGameThread reads registered units, not the map scanner.
    relevant=[l for l in s.splitlines() if re.search(r"RW_PROBE|rw_probe|probe\.ini|maxHp|NOT_A_NUMBER|unit|mod|exception|error|错误|模组",l,re.I)]
    print("\nCASE",name,"ready",ready,"commands_sent",sent,"exit",proc.returncode,flush=True)
    print("\n".join(relevant[-100:]),flush=True)
    return dict(case=name,ready=ready,commands_sent=sent,returncode=proc.returncode,log_sha256=sha(log),registered=registered,loaded_counts=[int(x) for x in loaded_counts],archives_scanned=[int(x) for x in archive_counts],parser_error=bool(re.search(r"NOT_A_NUMBER|(?:maxHp|probe\.ini).{0,160}(?:error|invalid|exception|failed|parse|错误)|(?:error|invalid|exception|failed|parse|错误).{0,160}(?:maxHp|probe\.ini)",diagnostics,re.I)),tail=relevant[-50:])
def main():
    with tempfile.TemporaryDirectory(prefix="rw-probe-") as tmp:
        root=P(tmp); archive=root/"release.zip"
        run("curl","--fail","--location","--retry","2","--max-time","120","-o",str(archive),URL)
        assert sha(archive)==ZIP_SHA,"release checksum mismatch"
        dest=root/"release"; dest.mkdir()
        with zipfile.ZipFile(archive) as z:
            for f in z.infolist():
                assert not P(f.filename).is_absolute() and ".." not in P(f.filename).parts,"unsafe zip"
            z.extractall(dest)
        assert sha(dest/"Server-All.jar")==JAR_SHA,"jar checksum mismatch"
        run("docker","pull",IMAGE)
        image_id=subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",IMAGE],text=True).strip()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures=[pool.submit(case,root,n,u) for n,u in [("baseline",None),("valid",UNIT),("bad_hp",UNIT),("bad_logic",UNIT.replace("self.hp > 0","self.rwProbeMissingFunction()")),("bad_copy",UNIT.replace("copyFrom: base.template","copyFrom: absent.template"))]]
            rows=[f.result() for f in futures]
        b,v,*bad=rows
        def count(r,n):
            return bool(r["loaded_counts"]) and all(x==n for x in r["loaded_counts"])
        def scanned(r,n):
            return bool(r["archives_scanned"]) and all(x==n for x in r["archives_scanned"])
        differential=(all(r["ready"] and r["commands_sent"] and r["returncode"]==0 for r in rows)
                      and count(b,0) and not b["registered"] and scanned(b,0)
                      and count(v,1) and v["registered"] and scanned(v,1)
                      and all(count(r,0) and not r["registered"] and scanned(r,1) for r in bad))
        diagnostics_complete=all(r["parser_error"] for r in bad) and not v["parser_error"] and not b["parser_error"]
        result=dict(engine="CNKD NEXT 2.3.2",archive_sha256=ZIP_SHA,jar_sha256=JAR_SHA,image_id=image_id,commit=os.environ.get("GITHUB_SHA"),cases=rows,qualification="UNIT_REGISTRATION_DIFFERENTIAL_OBSERVED" if differential else "INCONCLUSIVE",parser_diagnostic_status="OBSERVED" if diagnostics_complete else "INCOMPLETE",simulation="NOT_RUN")
        (E/"result.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
        print(json.dumps(result,indent=2,ensure_ascii=False))
        if not differential: raise SystemExit(1)
if __name__=="__main__":main()
