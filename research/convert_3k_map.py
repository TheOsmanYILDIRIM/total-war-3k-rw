#!/usr/bin/env python3
"""Convert authentic TW3K v19 map.hex cells to an orthogonal RW TMX.
Format reference: CAIME MapHexFile.cs / Hex.cs, upstream 318f641c84e937f229d7d5ad20ee00b125fc6bc9.
No generated geography or guessed settlement coordinates. Rendering is a new schematic palette.
"""
import argparse, base64, collections, gzip, hashlib, json, math, pathlib, struct, zlib
import xml.etree.ElementTree as ET

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
class Reader:
    def __init__(self,b): self.b=b; self.p=0
    def take(self,n):
        require(0<=n<=len(self.b)-self.p,"truncated map at "+str(self.p))
        v=self.b[self.p:self.p+n]; self.p+=n; return v
    def uint(self): return struct.unpack("<I",self.take(4))[0]
    def string(self):
        n=self.uint(); require(n<=4096,"invalid string size")
        return self.take(n).decode("ascii")
    def strings(self):
        n=self.uint(); require(n<=8192,"invalid list size")
        return [self.string() for _ in range(n)]
    def ints(self):
        n=self.uint(); require(n<=8192,"invalid color table size")
        return list(struct.unpack("<"+"I"*n,self.take(n*4)))

def parse(raw):
    r=Reader(raw); major,minor=r.uint(),r.uint()
    require(minor==19,"only Three Kingdoms map.hex version 19 is supported")
    stamp=struct.unpack("<Q",r.take(8))[0]; game,name=r.string(),r.string()
    require(name.startswith("3k_"),"not a Three Kingdoms campaign")
    land,sea,lg,sg,climate,attrition,interest=[r.strings() for _ in range(7)]
    colors=[r.ints(),r.ints()]
    w,h=r.uint(),r.uint()
    require(0<w<=2048 and 0<h<=2048 and w*h<=1500000,"invalid dimensions")
    cells=r.take(w*h*16)
    trailing=raw[r.p:]
    require(len(trailing) in (0,4),"unexpected trailing bytes: "+str(len(trailing)))
    regions=land+sea; grounds=lg+sg
    require(len(regions)==len(set(regions)),"duplicate region names")
    return dict(major=major,minor=minor,timestamp=stamp,game=game,campaign=name,width=w,height=h,
                land_regions=land,sea_regions=sea,ground_types=grounds,climates=climate,
                attritions=attrition,areas_of_interest=interest,colors=colors,
                trailing_bytes=len(trailing),source_sha256=sha(raw)),cells

def cell(raw,i):
    j=i*16; a,b,c,d,e,f,g,h,k,n,*_=raw[j:j+16]
    return ((b<<5)|(a>>3))-1,(((g&7)<<4)|(f>>4))-1,a&3,not bool(c&8),(c>>4)-1,(d>>1)&63,e&63,bool(d&128),raw[j+15]>>2

def png(w,h,pixels):
    def chunk(t,d): return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    stride=w*3
    require(len(pixels)==stride*h,"PNG dimensions")
    raw=b"".join(b"\0"+pixels[y*stride:(y+1)*stride] for y in range(h))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")

def ground_color(name,kind,passable):
    s=name.lower()
    if kind==1: return (61,105,135)
    if kind==2: return (190,169,114)
    if kind==3 or not passable: return (102,98,91)
    for word,color in [("snow",(200,213,215)),("mountain",(128,124,115)),("desert",(192,157,99)),
                       ("sand",(192,157,99)),("forest",(74,111,68)),("marsh",(104,134,112)),
                       ("swamp",(104,134,112)),("grass",(140,166,102)),("fertile",(148,170,103)),
                       ("arid",(174,153,103)),("steppe",(164,164,105)),("plain",(153,173,113)),
                       ("hill",(133,140,96)),("river",(67,125,160)),("water",(61,105,135))]:
        if word in s:return color
    # Unknown terrain is not reclassified; a stable neutral palette only.
    b=hashlib.sha256(s.encode()).digest()
    return (110+b[0]%36,126+b[1]%36,86+b[2]%36)

def prop(parent,name,value):
    p=parent.find("properties")
    if p is None:p=ET.SubElement(parent,"properties")
    ET.SubElement(p,"property",name=name,value=str(value))
def encoded(vals):
    return base64.b64encode(gzip.compress(struct.pack("<"+"I"*len(vals),*vals),mtime=0)).decode()
def emit_layer(root,name,w,h,vals):
    el=ET.SubElement(root,"layer",name=name,width=str(w),height=str(h))
    ET.SubElement(el,"data",encoding="base64",compression="gzip").text=encoded(vals)

def analyze(meta,raw,catalog):
    w,h=meta["width"],meta["height"]; regions=meta["land_regions"]+meta["sea_regions"]
    grounds=meta["ground_types"]; cells=[]; slots=collections.defaultdict(list); edges=collections.Counter()
    counts=collections.Counter(); ground_counts=collections.Counter(); region_counts=collections.Counter()
    for i in range(w*h):
        c=cell(raw,i); ri,gi,kind,passable,slot,road,river,bridge,border=c
        require(-1<=ri<len(regions),f"region index {ri} at {i}")
        require(-1<=gi<len(grounds),f"ground index {gi} at {i}")
        cells.append(c); counts["sea" if kind==1 else "land"]+=1
        if not passable:counts["impassable"]+=1
        for key,value in [("road",road),("river",river),("bridge",bridge),("border",border)]:
            if value:counts[key]+=1
        if gi>=0:ground_counts[grounds[gi]]+=1
        if ri>=0:
            region_counts[regions[ri]]+=1
            if slot==0 and kind!=1:slots[ri].append(i)
    # Native flat-top offset neighbors, not guessed nearest cities.
    for i,c in enumerate(cells):
        ri=c[0]; x=i%w; y=i//w
        if ri<0:continue
        for dx,dy in ((0,1),(1,x%2),(1,x%2-1)):
            nx,ny=x+dx,y+dy
            if 0<=nx<w and 0<=ny<h:
                rj=cells[ny*w+nx][0]
                if rj>=0 and rj!=ri:edges[tuple(sorted((regions[ri],regions[rj])))]+=1
    towns={}
    for ri,indices in slots.items():
        mx=sum(i%w for i in indices)/len(indices); my=sum(i//w for i in indices)/len(indices)
        best=min(indices,key=lambda i:((i%w-mx)**2+(i//w-my)**2,i))
        towns[regions[ri]]=dict(source_x=best%w,source_y=best//w,slot_cells=len(indices))
    old={s["region_id"]:s for s in catalog["settlements"]} if catalog else {}
    joined={k:{**v,"catalog_2019":k in old,"name_2019":old[k]["name_2019"] if k in old else None} for k,v in towns.items()}
    result=dict(source=meta,counts=dict(counts),ground_counts=dict(ground_counts),region_cell_counts=dict(region_counts),
                towns=joined,adjacency=[dict(a=a,b=b,shared_hex_edges=n) for (a,b),n in sorted(edges.items())],
                catalog_2019_count=len(old),catalog_2019_exact_town_matches=len(set(old)&set(towns)),
                catalog_2019_missing_town=sorted(set(old)-set(towns)),later_only_towns=sorted(set(towns)-set(old)) if old else [])
    require(counts["land"]>0 and counts["sea"]>0 and counts["road"]>0 and counts["river"]>0 and len(towns)>100,"source lacks expected map content")
    return cells,result

def convert(meta,cells,result,step,out):
    sw,sh=meta["width"],meta["height"]; w=math.ceil(sw/step); h=math.ceil(sh/step); ts=20
    ground=meta["ground_types"]; kinds=[]; lookup={}; vals=[]; preview=bytearray()
    def sample(x,y):
        q=min(sw-1,x*step+step//2)
        row=sh-1-min(sh-1,y*step+step//2)
        return cells[row*sw+q]
    for y in range(h):
        for x in range(w):
            ri,gi,kind,passable,slot,road,river,bridge,border=sample(x,y)
            key=(gi,kind,passable,bool(road),bool(river),bridge,bool(border))
            if key not in lookup:
                lookup[key]=len(kinds)+1;kinds.append(key)
            vals.append(lookup[key])
            col=ground_color(ground[gi] if gi>=0 else "unknown",kind,passable)
            if river and not bridge:col=(65,120,161)
            if road or bridge:col=(176,144,95)
            if border:col=tuple(int(v*.77) for v in col)
            preview.extend(col)
    # Native RW terrain atlas: one original, compact palette tile per unique semantic combination.
    cols=16; rows=math.ceil(len(kinds)/cols); aw,ah=cols*ts,rows*ts
    require(aw<=2048 and ah<=2048,"tileset too large")
    atlas=bytearray(aw*ah*3)
    mapxml=ET.Element("map",version="1.0",orientation="orthogonal",width=str(w),height=str(h),tilewidth=str(ts),tileheight=str(ts))
    tset=ET.SubElement(mapxml,"tileset",firstgid="1",name="3K_source_terrain",tilewidth=str(ts),tileheight=str(ts),tilecount=str(len(kinds)),columns=str(cols))
    for idx,(gi,kind,passable,road,river,bridge,border) in enumerate(kinds):
        col=ground_color(ground[gi] if gi>=0 else "unknown",kind,passable)
        tile=ET.SubElement(tset,"tile",id=str(idx))
        if kind==1:prop(tile,"water","true")
        if not passable or kind==3:prop(tile,"cliff","true")
        if river and not bridge and kind!=1:prop(tile,"block-land","true")
        ox,oy=(idx%cols)*ts,(idx//cols)*ts
        for yy in range(ts):
            for xx in range(ts):
                rgb=col
                if river and not bridge and 8<=xx<=11:rgb=(65,120,161)
                if road or bridge:
                    if 8<=yy<=11:rgb=(176,144,95)
                if border and (xx==0 or yy==0):rgb=tuple(int(v*.60) for v in rgb)
                j=((oy+yy)*aw+ox+xx)*3;atlas[j:j+3]=bytes(rgb)
    atlas_bytes=png(aw,ah,atlas)
    # Insert properties before image/tile entries for RW/Tiled compatibility.
    props=ET.Element("properties");ET.SubElement(props,"property",name="embedded_png",value=base64.b64encode(atlas_bytes).decode())
    tset.insert(0,props);tset.insert(1,ET.Element("image",source="terrain.png",width=str(aw),height=str(ah)))
    emit_layer(mapxml,"Ground",w,h,vals)
    emit_layer(mapxml,"Items",w,h,[0]*(w*h))
    emit_layer(mapxml,"Units",w,h,[0]*(w*h))
    tr=ET.SubElement(mapxml,"objectgroup",name="Triggers")
    info=ET.SubElement(tr,"object",id="1",name="map_info",type="mapInfo",x="0",y="0",width="20",height="20")
    prop(info,"type","skirmish")
    # Settlement slots are exported separately until scenario ownership is approved.
    town_rows=[]; occupied=collections.defaultdict(list)
    for k,v in sorted(result["towns"].items()):
        x=v["source_x"]//step;y=(sh-1-v["source_y"])//step
        occupied[x,y].append(k)
        town_rows.append(dict(region_id=k,tile_x=x,tile_y=y,world_x=x*ts+ts//2,world_y=y*ts+ts//2,**v))
        for dy,dx in ((0,0),(0,1),(0,-1),(1,0),(-1,0)):
            if 0<=x+dx<w and 0<=y+dy<h:
                pos=((y+dy)*w+x+dx)*3;preview[pos:pos+3]=bytes((244,221,151))
    collisions=[dict(tile=list(k),regions=v) for k,v in occupied.items() if len(v)>1]
    folder=out/("rw_"+str(w)+"x"+str(h));folder.mkdir(parents=True,exist_ok=True)
    map_path=folder/"Three_Kingdoms_geography.tmx"
    ET.ElementTree(mapxml).write(map_path,encoding="utf-8",xml_declaration=True)
    (folder/"terrain.png").write_bytes(atlas_bytes)
    (folder/"preview.png").write_bytes(png(w,h,preview))
    (folder/"settlements.json").write_text(json.dumps(town_rows,ensure_ascii=False,indent=2))
    # Read-back every tile/layer, image and marker range before reporting a result.
    loaded=ET.parse(map_path).getroot()
    for layer in loaded.findall("layer"):
        raw=gzip.decompress(base64.b64decode(layer.find("data").text))
        require(len(raw)==w*h*4,"wrong TMX layer size")
        if layer.get("name")=="Ground":
            require(list(struct.unpack("<"+"I"*(w*h),raw))==vals,"ground roundtrip mismatch")
        else:require(not any(raw),"unexpected unit placement")
    require(all(0<=t["tile_x"]<w and 0<=t["tile_y"]<h for t in town_rows),"town bounds")
    return dict(width=w,height=h,tile_size=ts,source_step=step,atlas_tiles=len(kinds),towns=len(town_rows),town_collisions=collisions,
                tmx_sha256=sha(map_path.read_bytes()),preview_sha256=sha((folder/"preview.png").read_bytes()))

def main():
    p=argparse.ArgumentParser();p.add_argument("hex",type=pathlib.Path);p.add_argument("--catalog",type=pathlib.Path)
    p.add_argument("--out",type=pathlib.Path,required=True);p.add_argument("--steps",nargs="+",type=int,default=[1,2]);a=p.parse_args()
    require(all(s in (1,2,4) for s in a.steps),"supported steps: 1,2,4")
    meta,raw=parse(a.hex.read_bytes());catalog=json.loads(a.catalog.read_text()) if a.catalog else None
    cells,result=analyze(meta,raw,catalog);a.out.mkdir(parents=True,exist_ok=True)
    result["maps"]=[convert(meta,cells,result,s,a.out) for s in a.steps]
    # Full semantic cell grid retains every region, ground type and exact directional mask.
    # Signed region/ground/slot, unsigned terrain/pass/road/river/bridge/border; source row order (south to north).
    fmt="<hhBBbBBBB"
    semantic=b"".join(struct.pack(fmt,*c) for c in cells)
    (a.out/"source_semantics.bin.gz").write_bytes(gzip.compress(semantic,mtime=0))
    result["semantic_grid"]=dict(record_format=fmt,record_bytes=struct.calcsize(fmt),fields=["region_index","ground_index","coast_type","passable","town_slot","road_mask","river_mask","bridge","region_border_mask"],sha256=sha(semantic),row_order="source south to north")
    result["qualification"]="SOURCE_HEX_CONVERTED_TMX_STATIC_VERIFIED_NOT_RW_RUNTIME"
    (a.out/"map-report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({k:result[k] for k in ("source","counts","catalog_2019_count","catalog_2019_exact_town_matches","catalog_2019_missing_town","maps","qualification")},ensure_ascii=False,indent=2))
if __name__=="__main__":main()
