#!/usr/bin/env python3
"""Render representative map crops from the actual candidate; static art, not a RW screenshot."""
import argparse
from pathlib import Path
from functools import lru_cache
import array, base64, bisect, gzip, io, json, sys, xml.etree.ElementTree as ET, zlib
from PIL import Image, ImageDraw

def main():
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);a=p.parse_args();out=a.folder
    r=ET.parse(out/"Three_Kingdoms_V47_settlement_art_candidate.tmx").getroot()
    w,h=int(r.get("width")),int(r.get("height"))
    sets=[]
    for ts in r.findall("tileset"):
        pr=next(x for x in ts.findall("properties/property") if x.get("name")=="embedded_png")
        im=Image.open(io.BytesIO(base64.b64decode(pr.get("value") or pr.text))).convert("RGBA")
        sets.append((int(ts.get("firstgid")),im,int(ts.get("columns"))))
    starts=[s[0] for s in sets];layers={}
    for el in r.findall("layer"):
        d=el.find("data");b=base64.b64decode(d.text)
        b=gzip.decompress(b) if d.get("compression")=="gzip" else zlib.decompress(b) if d.get("compression")=="zlib" else b
        v=array.array("I");v.frombytes(b)
        if sys.byteorder!="little":v.byteswap()
        assert len(v)==w*h;layers[el.get("name")]=v
    @lru_cache(maxsize=10000)
    def tile(raw):
        gid=raw&0x0fffffff;first,im,cols=sets[bisect.bisect_right(starts,gid)-1]
        i=gid-first;x=i%cols*20;y=i//cols*20;t=im.crop((x,y,x+20,y+20))
        if raw&0x20000000:t=t.transpose(Image.Transpose.TRANSPOSE)
        if raw&0x80000000:t=t.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if raw&0x40000000:t=t.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        return t
    report=json.loads((out/"settlement_report.json").read_text());recs=report["placements_detail"]
    kinds=["city","farms","lumber","livestock","iron","gate_pass","trade_port","tea","fish","temple","copper","silk"]
    sheet=Image.new("RGB",(4*270,3*290),(29,33,26));d=ImageDraw.Draw(sheet)
    for i,k in enumerate(kinds):
        choices=[v for v in recs if v["kind"]==k];rec=max(choices,key=lambda x:x["side"])
        x,y=rec["cell_x"],rec["cell_y"];crop=Image.new("RGBA",(260,260))
        for name,v in layers.items():
            if name in ("Units","Items"):continue # gameplay masks are not the art layer
            for dy in range(13):
                for dx in range(13):
                    xx=x-6+dx;yy=y-6+dy
                    if 0<=xx<w and 0<=yy<h and (g:=v[yy*w+xx])&0x0fffffff:
                        crop.alpha_composite(tile(g),(dx*20,dy*20))
        ox=i%4*270+5;oy=i//4*290+5;sheet.paste(crop,(ox,oy),crop)
        d.text((ox,oy+263),f"{rec['name']} | {k} ({rec['side']}x{rec['side']})",fill=(232,228,204))
    sheet.save(out/"settlement_map_preview.png")
if __name__=="__main__":main()
