"""Read public reverse-engineering metadata and probe official historical Steam depot.
No credentials, no access bypass, no execution or publication of game binaries.
"""
import csv, hashlib, json, os, pathlib, re, subprocess, sys, tempfile, urllib.request, zipfile, xml.etree.ElementTree as ET
from collections import defaultdict
OUT=pathlib.Path("bcop-evidence");OUT.mkdir(exist_ok=True)
SOURCE="ec51ef441d6645b0e3fff499dee4e0f19ebda477"
RE="8761f8cf7e1d4e5baf11f1450f2d0c76e5be28b6"
def fetch(url,sha=None):
    with urllib.request.urlopen(url,timeout=25) as r:b=r.read(32*1024*1024+1)
    if len(b)>32*1024*1024:raise ValueError("oversized input")
    if sha and hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()!=sha:raise ValueError("source blob mismatch")
    return b
def write(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n")
def public_index():
    base="https://raw.githubusercontent.com/Xilous/warhammer3repo/"+RE+"/re/"
    specs={"ar_indices.json":"63b729d38a820e4521606df49b22d94ca4319178","ar_consumers.json":"52445143cd31d6b97d61fc664956e64213742404","cv_globals.json":"54dc73e9912951629bb0f92222f93d6b046ef2da","cv_consumers.json":"e675cae012e0c5f1b7b99b4874b5142ff06345d2"}
    evidence={};meta={}
    for name,sha in specs.items():
        b=fetch(base+name,sha);evidence[name]=json.loads(b);meta[name]={"git_blob":sha,"sha256":hashlib.sha256(b).hexdigest()}
    b=fetch("https://raw.githubusercontent.com/ZadesSC/tt3k_dw9_dave/"+SOURCE+"/db/campaign_variables.xml")
    meta["campaign_variables.xml"]={"sha256":hashlib.sha256(b).hexdigest()}
    rows={x.findtext("variable_key"):{"value":x.findtext("value"),"description":x.findtext("description")} for x in ET.fromstring(b).findall("campaign_variables") if (x.findtext("variable_key") or "").startswith("autoresolver_")}
    indices=evidence["ar_indices.json"];consumers=evidence["ar_consumers.json"]
    globals_=defaultdict(list);refs=defaultdict(set)
    for address,name in evidence["cv_globals.json"].items():globals_[name].append(address)
    for function,items in consumers.items():
        for address,name in items:
            refs[name].add((function,address))
    common=set(rows)&set(indices.values())
    assert len(rows)==85 and len(indices)==83 and len(consumers)==200
    result=[]
    for key in sorted(common):
        result.append({"variable":key,"3k_2019_value":rows[key]["value"],"wh3_index":[i for i,n in indices.items() if n==key],"wh3_globals":globals_[key],"wh3_function_references":[{"function":fn,"address":addr} for fn,addr in sorted(refs[key])]})
    assert all(r["wh3_index"] for r in result)
    with (OUT/"shared-variables.tsv").open("w",newline="") as f:
        w=csv.writer(f,delimiter="\t");w.writerow(["variable","3k_2019_value","wh3_index","wh3_globals","wh3_function_references"])
        for r in result:w.writerow([r["variable"],r["3k_2019_value"],",".join(r["wh3_index"]),",".join(r["wh3_globals"]),";".join(x["function"]+":"+x["address"] for x in r["wh3_function_references"])])
    summary={"status":"PUBLIC_RE_METADATA_ONLY_NOT_3K_DISASSEMBLY","3k_source":SOURCE,"wh3_source":RE,"inputs":meta,"3k_variables":len(rows),"wh3_indices":len(indices),"wh3_consumer_functions":len(consumers),"shared":len(common),"shared_with_references":sum(bool(r["wh3_function_references"]) for r in result),"shared_distinct_consumer_functions":len({x["function"] for r in result for x in r["wh3_function_references"]}),"3k_only":sorted(set(rows)-set(indices.values())),"wh3_only":sorted(set(indices.values())-set(rows)),"selected":[r for r in result if any(k in r["variable"] for k in ("timestep","missile_range_modifier","bound_max","excess_melee_damage","damage_transfer_enabled","retreat_threshold"))]}
    write("public-index.json",summary);print(json.dumps(summary,indent=2))
def probe():
    # SteamDB 12 June 2019 build 3897321, exe_win manifest 402946098285822602.
    meta={"app":779340,"depot":779341,"manifest":"402946098285822602","date":"2019-06-12","build":3897321,"source":"https://steamdb.info/patchnotes/3897321/","status":"NOT_ACQUIRED"}
    try:
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);z=p/"dd.zip"
            url="https://github.com/SteamRE/DepotDownloader/releases/download/DepotDownloader_3.4.0/DepotDownloader-linux-x64.zip"
            subprocess.run(["curl","--fail","--location","--max-time","35","--output",str(z),url],check=True)
            meta["tool_sha256"]=hashlib.sha256(z.read_bytes()).hexdigest()
            with zipfile.ZipFile(z) as f:
                for item in f.infolist():
                    if pathlib.PurePosixPath(item.filename).is_absolute() or ".." in pathlib.PurePosixPath(item.filename).parts:raise ValueError("unsafe archive")
                f.extractall(p/"tool")
            cli=p/"tool"/"DepotDownloader";cli.chmod(0o755)
            target=p/"filelist.txt";target.write_text("Three_Kingdoms.exe\n")
            command=[str(cli),"-app","779340","-depot","779341","-manifest",meta["manifest"],"-os","windows","-filelist",str(target),"-dir",str(p/"depot")]
            try:
                proc=subprocess.run(command,capture_output=True,text=True,timeout=65)
                meta["exit_code"]=proc.returncode;log=proc.stdout+"\n"+proc.stderr
            except subprocess.TimeoutExpired as exc:
                meta["timeout"]=65;log=(exc.stdout or b"").decode("utf-8",errors="replace")+"\n"+(exc.stderr or b"").decode("utf-8",errors="replace")
            (OUT/"steam-probe.log").write_text(log)
            exe=p/"depot"/"Three_Kingdoms.exe"
            if exe.is_file() and meta.get("exit_code")==0:
                # First-pass file and string analysis only; never execute it.
                data=exe.read_bytes()
                if data[:2]!=b"MZ":raise ValueError("not PE")
                meta.update(status="ACQUIRED_PE_FIRST_PASS",bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
                matches=[]
                for m in re.finditer(rb"[ -~]{5,}",data):
                    v=m.group().decode("ascii")
                    if re.search(r"autoresolv|battle.combat.outcome|\bBCOP\b|SIM_BASED",v,re.I):
                        matches.append({"file_offset":m.start(),"text":v[:220]})
                write("pe-string-index.json",matches)
                meta["string_matches"]=len(matches)
            else:meta["detail"]="Official anonymous access did not yield a verified executable; see log"
    except Exception as e:meta["error"]=str(e)
    write("steam-probe.json",meta);print(json.dumps(meta,indent=2))
if __name__=="__main__":
    public_index()
    probe()
