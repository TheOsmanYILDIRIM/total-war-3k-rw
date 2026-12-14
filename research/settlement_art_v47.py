#!/usr/bin/env python3
"""S00 visual candidate. Preserve V47; no gameplay units, owners or terrain edits."""
import argparse
import base64
import collections
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zlib
from PIL import Image, ImageDraw, ImageFilter

KINDS = {
    "city":73,"gate_pass":9,"farms":25,"livestock":11,"lumber":16,
    "iron":9,"copper":6,"spice":3,"tools":8,"fish":8,"jade":2,
    "trade_port":9,"craftsmen_armour":2,"tea":3,"salt":6,"horses":4,
    "silk":3,"temple":1,"craftsmen_weapon":2,"craftsmen_mounts":1,
}
PINNED = "8763779635d2812a61a1cf0f16799e5a7ef0e35a31b44533059bb9b7327ae31c"
LAYER = "Items_art_settlements"
T = 20
MASK = 0x0fffffff
def require(ok, msg):
    if not ok:
        raise ValueError(msg)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def props(node):
    return {p.get("name"):p.get("value",p.text or "") for p in node.findall("properties/property")}
def add_prop(node,name,value):
    p=node.find("properties")
    if p is None:
        p=ET.Element("properties")
        node.insert(0,p)
    ET.SubElement(p,"property",name=name,value=value)
def decode(layer,n):
    d=layer.find("data")
    require(d is not None,"missing tile data")
    if d.get("encoding")=="csv":
        v=[int(x.strip()) for x in d.text.split(",") if x.strip()]
    else:
        require(d.get("encoding")=="base64","unsupported encoding")
        raw=base64.b64decode(d.text)
        comp=d.get("compression")
        raw=gzip.decompress(raw) if comp=="gzip" else zlib.decompress(raw) if comp=="zlib" else raw
        require(comp in (None,"","gzip","zlib"),"unsupported compression")
        require(len(raw)==n*4,"bad layer bytes")
        v=list(struct.unpack("<%dI"%n,raw))
    require(len(v)==n,"bad layer size")
    return v
def encode(v):
    return base64.b64encode(gzip.compress(struct.pack("<%dI"%len(v),*v),mtime=0)).decode()
def model(kind):
    """Original restrained 60px overhead miniatures; no game artwork copied."""
    s=3
    im=Image.new("RGBA",(60*s,60*s)); d=ImageDraw.Draw(im)
    def poly(points,c):
        d.polygon([(round(x*s),round(y*s)) for x,y in points],fill=c)
    def rect(x,y,w,h,c):
        d.rectangle((x*s,y*s,(x+w)*s-1,(y+h)*s-1),fill=c)
    def oval(x,y,w,h,c):
        d.ellipse((x*s,y*s,(x+w)*s-1,(y+h)*s-1),fill=c)
    def line(points,c,width=1):
        d.line([(round(x*s),round(y*s)) for x,y in points],fill=c,width=max(1,round(width*s)))
    def house(x,y,w=12,h=9,roof=(93,96,91)):
        rect(x+2,y+4,w,h+2,(26,27,19,72))
        rect(x+1,y+3,w-2,h,(174,148,111))
        rect(x+1,y+h-1,w-2,3,(111,91,69))
        for xx in range(x+2,x+w-2,3):rect(xx,y+h-2,1,2,(135,113,86))
        poly([(x-1,y+4),(x+2,y-1),(x+w-2,y-1),(x+w+1,y+4),(x+w-1,y+7),(x+1,y+7)],roof)
        poly([(x-1,y+4),(x+2,y-1),(x+w-2,y-1),(x+w+1,y+4)],tuple(min(255,v+23) for v in roof))
        line([(x+1,y+4),(x+w-1,y+4)],(54,53,47),0.8)
        for xx in range(x+3,x+w-2,2):
            line([(xx,y+1),(xx,y+3.8)],tuple(max(0,v-12) for v in roof),0.42)
            line([(xx,y+4.8),(xx,y+6)],tuple(max(0,v-18) for v in roof),0.42)
        line([(x+2,y-0.5),(x+w-2,y-0.5)],tuple(min(255,v+40) for v in roof),0.6)
        rect(x+w//2-1,y+h-1,2,3,(65,51,37))
    def plot(x,y,w,h,c):
        poly([(x,y+3),(x+w-4,y),(x+w,y+h-3),(x+4,y+h)],(135,111,76,205))
        for off in range(3,w-3,3):
            dark=tuple(max(0,v-22) for v in c)
            light=tuple(min(255,v+12) for v in c)
            line([(x+off,y+3),(x+off+2,y+h-4)],dark,2.1)
            for yy in range(y+4,y+h-3,2):
                xx=x+off+(yy-y)*2/h
                line([(xx-0.4,yy),(xx+0.7,yy+1)],light,1.1)
    def tree(x,y,c):
        oval(x+1,y+2,8,7,(25,34,20,90))
        oval(x,y,8,7,tuple(max(0,v-12) for v in c))
        for dx,dy in ((0,2),(2,0),(4,2),(2,3)):
            oval(x+dx,y+dy,4,4,c)
        oval(x+1,y,3,2,tuple(min(255,v+20) for v in c))
    def wall(x,y,w,h):
        rect(x+2,y+3,w,h,(37,35,25,72))
        rect(x,y,w,h,(113,106,91))
        rect(x,y,w,2,(190,177,150))
        for i in range(x+2,x+w-2,5):
            rect(i,y-1,2,2,(166,155,131))
    if kind=="city":
        oval(5,9,51,47,(36,31,20,65))
        rect(9,12,42,38,(149,128,95))
        wall(8,11,44,5);wall(8,44,44,6)
        wall(8,16,5,28);wall(47,16,5,28)
        for x,y in [(7,9),(44,9),(7,41),(44,41)]:
            house(x,y,9,7,(79,91,89))
        house(21,17,18,13,(107,81,72))
        house(15,31,12,9);house(33,30,12,9)
        house(14,21,6,6,(99,92,77));house(40,21,6,6,(99,92,77))
        rect(28,44,5,6,(51,42,32));line([(30,33),(30,44)],(191,167,119),3)
    elif kind=="gate_pass":
        wall(6,24,48,11)
        house(8,15,14,13,(85,88,84))
        house(39,15,14,13,(85,88,84))
        house(23,20,14,10,(112,81,68))
        rect(25,29,10,7,(43,37,29))
    elif kind in ("farms","tea","spice","silk"):
        colors={"farms":(189,163,83),"tea":(90,119,66),"spice":(146,115,76),"silk":(116,145,79)}
        plot(7,10,22,20,colors[kind]);plot(32,8,21,23,colors[kind]);plot(11,33,20,17,colors[kind])
        house(34,35,15,11,(111,86,69))
        if kind in ("tea","silk"):
            for x,y in [(8,15),(16,22),(38,12),(43,22),(13,38),(21,42)]:
                tree(x,y,colors[kind])
    elif kind in ("livestock","horses","craftsmen_mounts"):
        rect(8,14,43,30,(122,133,81,180))
        line([(8,14),(50,14),(50,43),(8,43),(8,14)],(132,99,63),2)
        for x,y in [(14,20),(30,25),(21,35),(40,34)]:
            c=(135,87,51) if kind=="horses" else (207,190,148)
            oval(x,y,6,3,c);rect(x+4,y-1,2,3,c);rect(x+1,y+2,1,3,(73,59,42))
        house(31,8,16,10)
        if kind=="craftsmen_mounts":house(7,8,12,9,(125,92,68))
    elif kind=="lumber":
        for x,y in [(7,11),(18,7),(31,11),(42,18),(9,29),(18,38),(44,35)]:
            tree(x,y,(65,100,59))
        for x,y in [(23,25),(24,29),(25,33)]:
            line([(x,y),(x+14,y)],(112,79,48),3)
            oval(x+12,y-1,3,3,(201,162,108))
        house(31,40,15,9)
    elif kind in ("iron","copper","jade","salt"):
        ore={"iron":(105,113,112),"copper":(160,112,72),"jade":(100,151,116),"salt":(203,196,168)}[kind]
        poly([(6,32),(13,13),(32,9),(48,22),(54,40),(31,47),(10,43)],(118,112,96))
        for x,y in [(12,26),(22,15),(37,23),(27,33),(43,35)]:
            poly([(x,y+8),(x+2,y),(x+8,y-3),(x+12,y+5),(x+8,y+9)],ore)
            poly([(x+2,y),(x+8,y-3),(x+10,y+1)],tuple(min(255,v+28) for v in ore))
        if kind=="salt":
            for y in (13,23,33):
                rect(8,y,22,7,(184,190,167));rect(10,y+1,18,4,(221,219,198))
        house(13,40,13,9)
        rect(36,44,11,5,(130,87,46))
    elif kind in ("fish","trade_port"):
        # Land-side docks: no fictional water tile or change to navigation.
        house(10,15,16,12);house(30,19,18,12,(109,83,70))
        for i in range(3):
            rect(14+i*12,35,8,12,(142,112,73))
            for y in range(36,46,3):line([(14+i*12,y),(21+i*12,y)],(87,68,44))
        if kind=="fish":
            for x,y in [(11,32),(27,35),(42,32)]:oval(x,y,6,3,(137,157,153))
        else:
            for x,y in [(9,32),(31,33),(42,37)]:rect(x,y,5,4,(175,136,80))
    elif kind=="temple":
        rect(11,13,38,36,(150,137,111))
        house(18,13,24,17,(117,74,62))
        house(14,34,12,9);house(34,34,12,9)
        rect(28,33,4,13,(205,185,143))
        for x in (12,42):tree(x,17,(76,113,67))
    else:
        # Industrial/craft villages: distinct workshop material, not a UI icon.
        tint={"tools":(116,118,110),"craftsmen_armour":(86,102,118),"craftsmen_weapon":(128,78,61)}[kind]
        house(10,13,19,13,tint);house(33,13,17,13)
        house(12,34,14,10);rect(32,34,16,11,(131,100,68))
        for x in range(34,47,4):rect(x,36,2,6,tint)
        oval(23,27,6,5,(76,67,53));oval(25,28,3,2,(191,114,53))
    # Material grain, light and soft contact shadow matched to the muted V47 terrain.
    # Deterministic per-kind pixels; no runtime cost and no external art dependency.
    im=im.resize((60,60),Image.Resampling.LANCZOS)
    grain=im.load()
    for yy in range(60):
        for xx in range(60):
            rr,gg,bb,aa=grain[xx,yy]
            if aa==0:continue
            jitter=((xx*73+yy*151+(xx*yy*13))%19)-9
            light=round(5-(xx+yy)/12)
            grain[xx,yy]=(max(0,min(255,rr+jitter+light)),max(0,min(255,gg+jitter+light)),max(0,min(255,bb+jitter+light)),aa)
    mask=Image.new("L",(60,60))
    mask.paste(im.getchannel("A"),(2,2))
    mask=mask.filter(ImageFilter.GaussianBlur(1.1)).point(lambda a:round(a*.30))
    shadow=Image.new("RGBA",(60,60),(37,35,23,0));shadow.putalpha(mask)
    shadow.alpha_composite(im)
    # Avoid any transparent tile border bleeding at the atlas edge.
    shadow.putpixel((0,0),(0,0,0,0))
    return shadow
def catalog_rows(slots,cat,w,h):
    require(len(slots)==201 and len(cat)==201,"expected 201 source slots")
    require(len({s["region_id"] for s in slots})==201,"duplicate region")
    require(set(cat)=={s["region_id"] for s in slots},"region join mismatch")
    require(collections.Counter(v["kind"] for v in cat.values())==KINDS,"source type counts changed")
    coords=set()
    for s in slots:
        x,y=s["cell_x"],s["cell_y"]
        require(isinstance(x,int) and isinstance(y,int) and 0<=x<w and 0<=y<h,"invalid slot")
        require((s["world_x"],s["world_y"])==(x*T+10,y*T+10),"coordinate disagreement")
        require((x,y) not in coords,"duplicate coordinates")
        coords.add((x,y))
    return sorted(slots,key=lambda s:(cat[s["region_id"]]["kind"]!="city",s["region_id"]))
def main():
    p=argparse.ArgumentParser()
    p.add_argument("map",type=Path);p.add_argument("slots",type=Path);p.add_argument("catalog",type=Path)
    p.add_argument("out",type=Path);a=p.parse_args()
    original=a.map.read_bytes()
    require(sha(original)==PINNED,"not approved V47")
    root=ET.fromstring(original);w,h=int(root.get("width")),int(root.get("height"));n=w*h
    require((w,h,int(root.get("tilewidth")),int(root.get("tileheight")))==(892,702,20,20),"wrong map dimensions")
    require(root.get("orientation")=="orthogonal","wrong orientation")
    baseline=[(el.get("name"),ET.tostring(el)) for el in root.findall("layer")]
    layers={el.get("name"):decode(el,n) for el in root.findall("layer")}
    require(len(layers)==len(baseline) and "Ground" in layers and "Items" in layers and "Units" in layers and LAYER not in layers,"layer contract")
    old_sets=[ET.tostring(el) for el in root.findall("tileset")]
    old_groups=[ET.tostring(el) for el in root.findall("objectgroup")]
    forbidden=set();outside=set();all_flags={}
    max_gid=0
    for ts in root.findall("tileset"):
        require(ts.get("source") is None,"external tileset unsupported for candidate")
        first=int(ts.get("firstgid"))
        image=ts.find("image")
        require(image is not None,"missing tileset image")
        cols=int(ts.get("columns") or int(image.get("width"))//T)
        count=int(ts.get("tilecount") or (cols*(int(image.get("height"))//T)))
        max_gid=max(max_gid,first+count-1)
        for tile in ts.findall("tile"):
            gid=first+int(tile.get("id"));flags=props(tile);all_flags[gid]=flags
            keys={k.lower() for k in flags}
            if keys & {"water","cliff","block-land","block-buildings","lava","cliff-soft"}:
                forbidden.add(gid)
            if {"cliff","block-land","block-buildings"}<=keys:outside.add(gid)
    slots=json.loads(a.slots.read_text());cat=json.loads(a.catalog.read_text())["settlements"]
    rows=catalog_rows(slots,cat,w,h)
    motifs={k:model(k) for k in sorted(KINDS)}
    for k,im in motifs.items():require(im.getbbox() is not None,"empty motif "+k)
    # Read terrain and all pre-existing overlays, never erase existing layers.
    ground=layers["Ground"];new=[0]*n;used=set();tile_ids={};tiles=[];placements=[]
    occupied_layers=[v for k,v in layers.items() if k!="Ground"]
    def available(x,y):
        if not(0<=x<w and 0<=y<h):return False
        i=y*w+x;g=ground[i]&MASK
        if not g or g in forbidden or any((v[i]&MASK) in forbidden for v in occupied_layers):return False
        if layers["Units"][i] or i in used:return False
        return True
    def tile_id(im):
        key=im.tobytes()
        if key not in tile_ids:
            tile_ids[key]=len(tiles);tiles.append(im.copy())
        return max_gid+1+tile_ids[key]
    for row in rows:
        rid=row["region_id"];kind=cat[rid]["kind"];x,y=row["cell_x"],row["cell_y"]
        chosen=None
        # Centered 3x3; a whole 2x2 model can straddle the source anchor by half
        # a tile without relocating its gameplay coordinate; centered 1x1 is last resort.
        for side,ox,oy in ((3,x-1,y-1),(2,x-1,y-1),(2,x,y-1),(2,x-1,y),(2,x,y),(1,x,y)):
            im=motifs[kind].resize((T*side,T*side),Image.Resampling.LANCZOS)
            pieces=[]
            for dy in range(side):
                for dx in range(side):
                    tile=im.crop((dx*T,dy*T,(dx+1)*T,(dy+1)*T))
                    if tile.getbbox():pieces.append((ox+dx,oy+dy,tile))
            if pieces and all(available(px,py) for px,py,_ in pieces):
                chosen=(side,pieces);break
        rec={"region_id":rid,"kind":kind,"name":cat[rid]["name"],"cell_x":x,"cell_y":y,"world_x":row["world_x"],"world_y":row["world_y"],"side":0}
        if chosen:
            side,pieces=chosen;rec["side"]=side;rec["tiles"]=[]
            rec["visual_origin"]=[min(px for px,_,_ in pieces),min(py for _,py,_ in pieces)]
            for px,py,tile in pieces:
                i=py*w+px;used.add(i);gid=tile_id(tile);new[i]=gid
                rec["tiles"].append([px,py,gid])
        else:rec["reason"]="source anchor blocked or occupied; no relocation/terrain edits"
        placements.append(rec)
    require(tiles,"no placements")
    cols=min(32,len(tiles));rows_atlas=(len(tiles)+cols-1)//cols
    atlas=Image.new("RGBA",(cols*T,rows_atlas*T))
    for i,tile in enumerate(tiles):atlas.paste(tile,((i%cols)*T,(i//cols)*T))
    buf=io.BytesIO();atlas.save(buf,format="PNG",optimize=True);png=buf.getvalue()
    ts=ET.Element("tileset",firstgid=str(max_gid+1),name="tw3k_settlement_art",tilewidth="20",tileheight="20",tilecount=str(len(tiles)),columns=str(cols))
    add_prop(ts,"embedded_png",base64.b64encode(png).decode())
    ET.SubElement(ts,"image",source="tw3k_settlement_art.png",width=str(atlas.width),height=str(atlas.height))
    root.insert(max(i for i,el in enumerate(root) if el.tag=="tileset")+1,ts)
    layer=ET.Element("layer",name=LAYER,width=str(w),height=str(h))
    ET.SubElement(layer,"data",encoding="base64",compression="gzip").text=encode(new)
    # Existing V47 visual layers follow the Items_art naming convention.
    root.insert(max(i for i,el in enumerate(root) if el.tag=="layer")+1,layer)
    reg=sum(len({g&MASK for g in v if g&MASK}) for v in layers.values())+len(set(new)-{0})
    require(reg<32766,"RW 1.15 conservative tile registration budget exceeded")
    a.out.mkdir(parents=True,exist_ok=True)
    target=a.out/"Three_Kingdoms_V47_settlement_art_candidate.tmx"
    ET.ElementTree(root).write(target,encoding="utf-8",xml_declaration=True)
    # Independent readback: existing layer XML, atlas, trigger groups, no new GIDs on obstacles.
    loaded=ET.parse(target).getroot()
    require([(e.get("name"),ET.tostring(e)) for e in loaded.findall("layer") if e.get("name")!=LAYER]==baseline,"baseline layer changed")
    require([ET.tostring(e) for e in loaded.findall("tileset")[:-1]]==old_sets,"baseline tileset changed")
    require([ET.tostring(e) for e in loaded.findall("objectgroup")]==old_groups,"trigger change")
    actual=decode(next(e for e in loaded.findall("layer") if e.get("name")==LAYER),n)
    require(actual==new and sum(bool(g) for g in actual)==len(used),"overlay roundtrip")
    png2=base64.b64decode(props(loaded.findall("tileset")[-1])["embedded_png"])
    restored=Image.open(io.BytesIO(png2)).convert("RGBA")
    require(restored.tobytes()==atlas.tobytes(),"embedded atlas roundtrip")
    for rec in placements:
        for px,py,gid in rec.get("tiles",[]):
            i=py*w+px
            require(ground[i]&MASK not in forbidden and not layers["Units"][i] and actual[i]==gid,"blocked/occupied placement")
        require(rec["side"] in (0,1,2,3),"invalid footprint")
        if rec["side"]:
            require(any(px==rec["cell_x"] and py==rec["cell_y"] for px,py,_ in rec["tiles"]),"model does not cover anchor")
    require(a.map.read_bytes()==original,"source map modified")
    sheet=Image.new("RGB",(5*144,4*118),(147,153,105))
    d=ImageDraw.Draw(sheet)
    for i,k in enumerate(sorted(motifs)):
        x=(i%5)*144;y=(i//5)*118
        tile=motifs[k].resize((90,90),Image.Resampling.NEAREST)
        sheet.paste(tile,(x+27,y+3),tile)
        d.text((x+4,y+97),k,fill=(30,35,27))
    sheet.save(a.out/"settlement_models.png")
    atlas.save(a.out/"tw3k_settlement_art.png")
    stats={"qualification":"STATIC_CANDIDATE_NOT_ENGINE_OR_VISUAL_APPROVED","source_sha256":sha(original),"candidate_sha256":sha(target.read_bytes()),"types":KINDS,"placements":len(placements),"placed":sum(x["side"]>0 for x in placements),"full_size":sum(x["side"]==3 for x in placements),"medium":sum(x["side"]==2 for x in placements),"compact":sum(x["side"]==1 for x in placements),"unplaced":[x["region_id"] for x in placements if not x["side"]],"atlas_tiles":len(tiles),"atlas_bytes":len(png),"layer_gid_upper_bound":reg,"engine":"NOT_RUN","placements_detail":placements}
    (a.out/"settlement_report.json").write_text(json.dumps(stats,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in stats.items() if k!="placements_detail"},indent=2))
if __name__=="__main__":main()
