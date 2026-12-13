"""Fetch publicly linked mod archives; inspect as data only. Never execute mod contents."""
import concurrent.futures, hashlib, html, json, pathlib, re, subprocess, urllib.request, urllib.parse, zipfile, tempfile
O=pathlib.Path("mod-evidence");O.mkdir(exist_ok=True)
W=pathlib.Path(tempfile.mkdtemp())
LIMIT=30*1024*1024
URLS={
 "betterar_3dm":"https://dl1.wsyhn.com/buding/mod/3DMGAME-TW3KBetterAimod.rar",
 "betterar_3dm_http":"http://dl1.wsyhn.com/buding/mod/3DMGAME-TW3KBetterAimod.rar",
 "betterar_ali_page":"https://patch.ali213.net/showpatch/120929.html",
 "betterar_3dm_page":"https://dl.3dmgame.com/patch/140077.html",
 "betterar_gamersky_page":"https://down.gamersky.com/pc/201906/1189578.shtml",
 "guv_siege_page":"https://modsbase.com/yi2l8swqmlax/3082096401_Guv__x27_s_Siege_Battle_and_Settlement_Defenses_Overhaul_Mod.zip.html",
 "advanced_ar_wh2_page":"https://modsbase.com/i696bzfu4e7k/1954849209_Advanced_Autoresolver.zip.html",
 "190e_changes":"https://190-expanded.com/total_war/data/changes.js"
}
def get(url,limit=LIMIT):
 req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; historical-mod-research/1.0)"})
 with urllib.request.urlopen(req,timeout=15) as response:
  data=response.read(limit+1)
  if len(data)>limit:raise ValueError("download limit exceeded")
  return data,response.geturl(),response.status
def kind(b):
 if b.startswith(b"PK\x03\x04"):return "zip"
 if b.startswith(b"Rar!"):return "rar"
 if b[:4] in [b"PFH0",b"PFH2",b"PFH3",b"PFH4",b"PFH5",b"PFH6"]:return "pack"
 if b.startswith(b"7z\xbc\xaf\x27\x1c"):return "7z"
 return "text_or_other"
def probe(item):
 label,url=item
 r={"label":label,"url":url}
 try:
  b,final,status=get(url);r.update(status=status,final=final,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),kind=kind(b))
  if r["kind"] in ("rar","zip","7z","pack"):
   p=W/(label+"."+r["kind"]);p.write_bytes(b);r["archive"]=str(p)
  elif label=="190e_changes":
   r["keys"]={k:len(re.findall(k,b.decode("utf-8",errors="replace"),re.I)) for k in ["autoresolver","ccp_unit_vs_unit","melee_cp","missile_cp"]}
  elif label.endswith("_page"):
   # Only public direct archive links; no forms, captchas or authentication.
   links=re.findall(r"""(?:href|src)\s*=\s*['"]([^'"]+)['"]""",b.decode("utf-8",errors="replace"),re.I)
   r["direct_candidates"]=[urllib.parse.urljoin(final,html.unescape(x)) for x in links if re.search(r"\.(rar|zip|7z|pack)(?:\?|$)",x,re.I)][:10]
 except Exception as e:r["error"]=str(e)
 return r
def extract_archives(records):
 packs=[]
 for r in records:
  if "archive" not in r:continue
  p=pathlib.Path(r["archive"]);tag=r["label"]
  try:
   if r["kind"]=="pack":packs.append((tag,p));continue
   # List only; extract only regular .pack paths into a controlled temporary folder.
   if r["kind"]=="zip":
    with zipfile.ZipFile(p) as z:
     for i,n in enumerate(z.infolist()):
      if not n.is_dir() and n.filename.lower().endswith(".pack") and n.file_size<=LIMIT:
       b=z.read(n)
       if kind(b)!="pack":continue
       q=W/(tag+"_"+str(i)+".pack");q.write_bytes(b);packs.append((tag,q))
   else:
    out=subprocess.check_output(["7z","l","-slt",str(p)],text=True,timeout=20)
    for i,n in enumerate(re.findall(r"^Path = (.+\.pack)$",out,re.M|re.I)):
     if any(c in n for c in ["\n","\r","*","?"]):continue
     # stream to file, do not materialize archive directory names
     q=W/(tag+"_"+str(i)+".pack")
     with q.open("wb") as f:subprocess.run(["7z","x","-so",str(p),n],stdout=f,check=True,timeout=20)
     if q.stat().st_size<=LIMIT and kind(q.read_bytes()[:4])=="pack":packs.append((tag,q))
  except Exception as e:r["extract_error"]=str(e)
 return packs
def main():
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:records=list(ex.map(probe,URLS.items()))
 candidates=[]
 for r in records:
  for u in r.get("direct_candidates",[]):
   if re.search(r"better|auto|120929|140077|3k",u,re.I):candidates.append((r["label"]+"_direct_"+str(len(candidates)),u))
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:records+=list(ex.map(probe,candidates[:10]))
 packs=extract_archives(records)
 summary={"probes":records,"packs":[{"source":t,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for t,p in packs],"status":"PACKS_ACQUIRED" if packs else "NO_PACK_ACQUIRED"}
 (O/"acquisition.json").write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
 if not packs:return
 # Use the pinned official RPFM release only if data acquisition succeeds.
 url="https://github.com/Frodo45127/rpfm/releases/download/v4.5.4/rpfm-v4.5.4-x86_64-unknown-linux-gnu.tar.zst"
 archive=W/"rpfm.tar.zst"
 subprocess.run(["curl","-fL","--max-time","90","-o",str(archive),url],check=True)
 tools=W/"rpfm";tools.mkdir()
 subprocess.run(["tar","--zstd","-xf",str(archive),"-C",str(tools)],check=True)
 cli=next(p for p in tools.rglob("rpfm_cli") if p.is_file())
 for game,key in [("three_kingdoms","3k"),("warhammer_2","wh2")]:
  schema=W/("schema_"+key+".ron")
  schema.write_bytes(get("https://raw.githubusercontent.com/Frodo45127/rpfm-schemas/ddf1dfa043be55aaafecfe7425bf9d0952c531a6/schema_"+key+".ron")[0])
  for i,(tag,p) in enumerate(packs):
   if ("wh2" in tag)!=(key=="wh2"):continue
   cmd=[str(cli),"--game",game,"pack"]
   listing=subprocess.check_output(cmd+["list","--pack-path",str(p)],text=True,timeout=30)
   (O/(str(i)+"-index.txt")).write_text(listing)
   selected=[x.strip() for x in listing.splitlines() if re.match(r"^db/(autoresolver_|ccp_|campaign_autoresolver_|campaign_variables_tables/|main_units_tables/|land_units_tables/)",x.strip())]
   if selected:
    dest=O/("pack-"+str(i));dest.mkdir()
    subprocess.run(cmd+["extract","--pack-path",str(p),"--tables-as-tsv",str(schema),"--file-path"]+[x+";"+str(dest.resolve()) for x in selected],check=True,timeout=60)
 # Only factual changed values and provenance are published, not mod packs.
 for p in O.rglob("*"):
  if p.is_file() and p.suffix not in (".txt",".tsv",".json"):
   p.unlink()
if __name__=="__main__":main()
