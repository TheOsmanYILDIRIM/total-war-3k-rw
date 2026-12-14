"""Generate an original INI probe and verify actual RWX PNGs, not a simulated renderer."""
import argparse, struct, zlib, json
from pathlib import Path
def png(path,w,h,rgb):
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress((b"\0"+bytes((*rgb,255))*w)*h))+chunk(b"IEND",b""))
def generate(root):
    root.mkdir(parents=True,exist_ok=True)
    (root/"mod-info.txt").write_text("[mod]\ntitle: HUD Visual Probe\nminVersion: 1.15\n")
    colors={"red":(240,40,40),"cyan":(30,220,220),"magenta":(220,40,220),"yellow":(240,220,40)}
    for name,color in colors.items(): png(root/(name+".png"),40,20,color)
    (root/"probe.ini").write_text("""[core]
name: tw3k_hud_visual_probe
displayText: HUD Visual Probe
class: CustomUnitMetadata
price: 0
maxHp: 100
mass: 100
radius: 12
[graphics]
image: SHARED:blank.png
[attack]
canAttack: false
[movement]
movementType: LAND
moveSpeed: 0
[decal_anchor]
image: red.png
layer: beforeUI
alwaysStartDirAtZero: true
[decal_zoom]
image: cyan.png
layer: beforeUI
alwaysStartDirAtZero: true
xOffsetAbsolute: 80
onlyWithZoomLevelOrMore: 0.75
[decal_selected]
image: magenta.png
layer: beforeUI
alwaysStartDirAtZero: true
yOffsetAbsolute: -50
onlyWhenSelectedByAnyPlayer: true
[decal_owner]
image: yellow.png
layer: beforeUI
alwaysStartDirAtZero: true
xOffsetAbsolute: -80
onlyTeam: own
""")
def verify(out):
    from PIL import Image
    colors={"anchor":(240,40,40),"zoom":(30,220,220),"selected":(220,40,220),"owner":(240,220,40)}
    names=["01_base","02_pan","03_zoom","04_selected","05_other_team","06_moved"]
    boxes={}
    for name in names:
        im=Image.open(out/(name+".png")).convert("RGB")
        assert im.size==(640,480)
        found={key:[] for key in colors}
        for y in range(im.height):
            for x in range(im.width):
                c=im.getpixel((x,y))
                for key,rgb in colors.items():
                    if max(abs(a-b) for a,b in zip(c,rgb))<=8: found[key].append((x,y))
        boxes[name]={k:[min(x for x,y in v),min(y for x,y in v),max(x for x,y in v)+1,max(y for x,y in v)+1] if v else None for k,v in found.items()}
    checks={}
    def expect(name,key,expected):
        actual=boxes[name][key]
        ok=actual is None if expected is None else actual is not None and all(abs(a-b)<=2 for a,b in zip(actual,expected))
        checks[name+"_"+key]={"expected":expected,"actual":actual,"pass":ok}
    expect("01_base","anchor",[220,190,260,210])
    expect("02_pan","anchor",[120,130,160,150])
    expect("03_zoom","anchor",[110,95,130,105])
    expect("06_moved","anchor",[280,230,320,250])
    expect("01_base","zoom",[300,190,340,210])
    expect("03_zoom","zoom",None)
    expect("01_base","selected",None)
    expect("04_selected","selected",[220,140,260,160])
    expect("01_base","owner",[140,190,180,210])
    expect("05_other_team","owner",None)
    evidence={"engine":"RWX v1.2.0","method":"actual CustomUnitDecalRenderer beforeUI + engine zoom transform on Skia raster surface","checks":checks,"all_pass":all(c["pass"] for c in checks.values()),"not_tested":["original RW client","full game-frame compositor","touch hit testing","Android FPS","RWX JVM HUD"]}
    (out/"result.json").write_text(json.dumps(evidence,indent=2))
    print(json.dumps(evidence,indent=2))
    assert evidence["all_pass"],"Pixel acceptance failed"
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["generate","verify"]);p.add_argument("path",type=Path);a=p.parse_args()
    (generate if a.mode=="generate" else verify)(a.path)
