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
    from PIL import Image, ImageDraw, ImageFont
    # Original representative in-world commandery panel, not a composited mock screenshot.
    for page in ["overview","construction"]:
        im=Image.new("RGBA",(232,100),(0,0,0,0)); d=ImageDraw.Draw(im)
        d.rounded_rectangle((0,0,231,99),radius=5,fill=(36,32,27,255),outline=(173,145,90,255),width=2)
        d.rectangle((7,7,224,24),fill=(61,52,39,255))
        d.text((12,10),"CHENGDU  /  "+page.upper(),fill=(235,221,183,255))
        if page=="overview":
            d.text((12,35),"Population   1,000",fill=(235,221,183,255));d.text((12,53),"Food         +20",fill=(235,221,183,255));d.text((12,71),"Treasury     100",fill=(235,221,183,255))
            d.rectangle((209,8,221,19),fill=(77,145,91,255))
        else:
            d.text((12,35),"FARM      Upgrade 10",fill=(235,221,183,255));d.text((12,53),"Reserve via native action",fill=(235,221,183,255));d.text((12,71),"Order:",fill=(235,221,183,255))
            d.rounded_rectangle((150,65,218,90),radius=3,fill=(83,66,42,255),outline=(173,145,90,255)); d.text((158,72),"RESERVE",fill=(235,221,183,255))
            d.rectangle((209,8,221,19),fill=(101,119,180,255))
        im.save(root/(page+".png"))
    png(root/"reserved.png",60,10,(120,180,65))
    (root/"probe.ini").write_text("""[core]
name: tw3k_hud_visual_probe
displayText: HUD Visual Probe
class: CustomUnitMetadata
price: 0
maxHp: 100
mass: 100
radius: 12
@memory page: float
@memory reserved: float
[graphics]
image: SHARED:blank.png
[attack]
canAttack: false
maxAttackRange: 200
[turret_uiTarget]
x: 0
y: 0
invisible: true
canShoot: false
projectile: uiNoDamage
[projectile_uiNoDamage]
directDamage: 0
areaDamage: 0
life: 1
speed: 1
invisible: true
targetGround: true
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
[decal_overview]
image: overview.png
layer: beforeUI
order: 10
alwaysStartDirAtZero: true
yOffsetAbsolute: 90
onlyWhenSelectedByOwnPlayer: true
isVisible: if memory.page == 0
[decal_construction]
image: construction.png
layer: beforeUI
order: 10
alwaysStartDirAtZero: true
yOffsetAbsolute: 90
onlyWhenSelectedByOwnPlayer: true
isVisible: if memory.page == 1
[decal_reserved]
image: reserved.png
layer: beforeUI
order: 11
alwaysStartDirAtZero: true
xOffsetAbsolute: -40
yOffsetAbsolute: 119
onlyWhenSelectedByOwnPlayer: true
isVisible: if memory.page == 1 and memory.reserved == 1
[action_openConstruction]
text: Construction
buildSpeed: 0s
setUnitMemory: page=1
[action_reserve]
text: Interact with panel
buildSpeed: 0s
isVisible: if memory.page == 1 and memory.reserved == 0
fireTurretXAtGround: uiTarget
fireTurretXAtGround_count: 0
requireConditional: if memory.page == 1 and memory.reserved == 0 and thisActionTarget.x >= self.x+34 and thisActionTarget.x <= self.x+102 and thisActionTarget.y >= self.y+105 and thisActionTarget.y <= self.y+130
setUnitMemory: reserved=1
[action_overview]
text: Overview
buildSpeed: 0s
setUnitMemory: page=0
""")
    # Native HUD: resource badges are sized by the engine, not positioned by decals.
    # Action artwork is original and only serves as a thumbnail within native controls.
    badges=[("treasury",(208,158,69),"GOLD"),("food",(91,166,81),"FOOD"),("year",(85,146,194),"YEAR"),("turn",(193,102,91),"TURN")]
    for key,color,label in badges:
        im=Image.new("RGBA",(90,30),(0,0,0,0)); d=ImageDraw.Draw(im)
        d.rounded_rectangle((1,1,88,28),radius=4,fill=(39,34,28,255),outline=(182,150,90,255),width=2)
        d.rectangle((6,6,23,23),fill=(*color,255))
        d.text((29,9),label,fill=(244,226,184,255))
        im.save(root/(key+"_hud.png"))
    for key,label,color in [("court","COURT",(182,145,74)),("army","ARMY",(178,73,65)),("reform","REFORM",(75,138,181)),("advance","END TURN",(96,155,83))]:
        im=Image.new("RGBA",(88,56),(0,0,0,0)); d=ImageDraw.Draw(im)
        d.rounded_rectangle((1,1,86,54),radius=4,fill=(40,33,27,255),outline=(193,164,100,255),width=2)
        d.rectangle((8,8,79,35),fill=(*color,255))
        d.text((8,40),label,fill=(244,226,184,255))
        im.save(root/(key+"_action.png"))
    native="""[core]
name: tw3k_fixed_hud_probe
displayText: Campaign Council
isBuilding: true
@memory tab: float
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
"""
    for i,(key,color,label) in enumerate(badges):
        native+=f"""
[global_resource_HUD{key}]
displayName: {label}
displayColor: #E7D4A7
displayRoundedDown: true
displayWhenZero: true
displayPos: {i+1}
stackHorizontal: true
displayDigitGrouping: comma
iconImage: {key}_hud.png
displayNameHideWhenIconShownInHUD: true
iconImageUseInText: false
"""
    native+="""
[action_seed]
text: Initialize demo values
buildSpeed: 0s
addResources: HUDtreasury=12500, HUDfood=25, HUDyear=190, HUDturn=1
[action_court]
text: Court
pos: 1
iconExtraImage: court_action.png
iconExtraColor: #FFFFFFFF
displayType: action
buildSpeed: 0s
setUnitMemory: tab=1
[action_army]
text: Armies
pos: 2
iconExtraImage: army_action.png
iconExtraColor: #FFFFFFFF
displayType: action
buildSpeed: 0s
setUnitMemory: tab=2
[action_reform]
text: Reforms
pos: 3
iconExtraImage: reform_action.png
iconExtraColor: #FFFFFFFF
displayType: action
buildSpeed: 0s
setUnitMemory: tab=3
[action_advance]
text: End turn (demo)
pos: 4
iconExtraImage: advance_action.png
iconExtraColor: #FFFFFFFF
buildSpeed: 0s
addResources: HUDtreasury=250, HUDfood=-2, HUDturn=1
"""
    (root/"fixed_hud.ini").write_text(native)
def mobile(root):
    """Independent Android diagnostic: no invisible controller, no horizontal stacking."""
    from PIL import Image, ImageDraw
    root.mkdir(parents=True,exist_ok=True)
    (root/"mod-info.txt").write_text("[mod]\ntitle: HUD Mobile Diagnostic V2\nminVersion: 1.15\n")
    for name,size,color in [("council",(48,48),(217,160,65)),("icon",(24,24),(80,190,105)),("wide",(90,30),(95,148,210)),("extra",(48,48),(205,95,170))]:
        im=Image.new("RGBA",size,(0,0,0,0))
        d=ImageDraw.Draw(im)
        d.rectangle((1,1,size[0]-2,size[1]-2),fill=color,outline=(255,244,205),width=2)
        if name=="council":
            d.polygon([(24,5),(5,20),(43,20)],fill=(71,47,25))
            d.rectangle((10,22,38,41),fill=(71,47,25))
            d.rectangle((20,25,28,41),fill=(255,244,205))
        im.save(root/(name+".png"))
    (root/"mobile.ini").write_text("""[core]
name: tw3k_mobile_hud_diagnostic
displayText: HUD Mobile Test V2
displayDescription: Own this council to test native mobile HUD. A=plain text, B=24px icon, C=90px icon.
class: CustomUnitMetadata
price: 0
maxHp: 100
mass: 100
radius: 24
isBuilding: true
showInEditor: true
onNewMapSpawn: spawnPoint_eachActiveTeam
@memory initialized: float
autoTriggerCheckRate: every8Frames
[graphics]
image: council.png
[attack]
canAttack: false
[movement]
movementType: NONE
moveSpeed: 0
[global_resource_mobtestA]
displayName: A Text
displayPos: 1
displayWhenZero: true
displayInHud: true
displayRoundedDown: true
[global_resource_mobtestB]
displayName: B Icon
displayPos: 2
displayWhenZero: true
displayInHud: true
displayRoundedDown: true
iconImage: icon.png
[global_resource_mobtestC]
displayName: C Wide
displayPos: 3
displayWhenZero: true
displayInHud: true
displayRoundedDown: true
iconImage: wide.png
[hiddenAction_init]
autoTrigger: if memory.initialized == 0
setUnitMemory: initialized=1
setResourcesWithLogic: mobtestA=190, mobtestB=25, mobtestC=1
[action_reset]
text: Reset A B C
pos: 0
buildSpeed: 0s
setResourcesWithLogic: mobtestA=190, mobtestB=25, mobtestC=1
[action_plain]
text: A Plain +1
pos: 1
buildSpeed: 0s
addResources: mobtestA=1
[action_icon]
text: B Icon +1
pos: 2
buildSpeed: 0s
iconImage: icon.png
addResources: mobtestB=1
[action_extra]
text: C Extra +1
pos: 3
buildSpeed: 0s
iconExtraImage: extra.png
iconExtraColor: #FFFFFFFF
addResources: mobtestC=1
""")

def verify(out):
    from PIL import Image
    colors={"anchor":(240,40,40),"zoom":(30,220,220),"selected":(220,40,220),"owner":(240,220,40),"overview":(77,145,91),"construction":(101,119,180),"reserved":(120,180,65)}
    names=["01_base","02_pan","03_zoom","04_selected","05_other_team","06_moved","07_construction","08_reserved","09_closed","10_miss"]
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
    expect("04_selected","overview",[333,248,346,260])
    expect("04_selected","construction",None)
    expect("07_construction","overview",None)
    expect("07_construction","construction",[333,248,346,260])
    expect("07_construction","reserved",None)
    expect("10_miss","reserved",None)
    expect("08_reserved","reserved",[170,314,230,324])
    expect("09_closed","construction",None)
    expect("09_closed","reserved",None)
    # Actual screen-space resource renderer must be invariant to camera motion and zoom.
    from PIL import ImageChops
    native_a=Image.open(out/"11_hud_unselected.png").convert("RGB")
    native_b=Image.open(out/"12_hud_pan_zoom.png").convert("RGB")
    native_c=Image.open(out/"13_hud_commands.png").convert("RGB")
    native_d=Image.open(out/"14_hud_advanced.png").convert("RGB")
    bg=Image.new("RGB",native_a.size,(32,32,32))
    bbox=ImageChops.difference(native_a,bg).getbbox()
    checks["native_resource_visible"]={"actual":bbox,"pass":bbox is not None}
    # A second row of duplicated resources was visible in the earlier chain-based fixture.
    # Four distinct badge colors must occur in a single upper row, with no repeats.
    for key,color in [("gold",(208,158,69)),("food",(91,166,81)),("year",(85,146,194)),("turn",(193,102,91))]:
        pix=[(x,y) for y in range(100) for x in range(480) if max(abs(a-b) for a,b in zip(native_a.getpixel((x,y)),color))<=12]
        bounds=[min(y for x,y in pix),max(y for x,y in pix)] if pix else None
        checks["single_row_"+key]={"actual":bounds,"pass":bool(pix) and bounds[1]<35}
    checks["native_resource_screen_fixed"]={"pass":ImageChops.difference(native_a,native_b).getbbox() is None}
    checks["native_command_panel_diff"]={"pass":ImageChops.difference(native_a,native_c).getbbox() is not None}
    checks["native_turn_updates"]={"pass":ImageChops.difference(native_c,native_d).getbbox() is not None}
    evidence={"engine":"RWX v1.2.0","method":"actual CustomUnitDecalRenderer beforeUI + engine zoom transform on Skia raster surface","checks":checks,"all_pass":all(c["pass"] for c in checks.values()),"not_tested":["original RW client","full game-frame compositor","touch hit testing","Android FPS","RWX JVM HUD"]}
    (out/"result.json").write_text(json.dumps(evidence,indent=2))
    print(json.dumps(evidence,indent=2))
    assert evidence["all_pass"],"Pixel acceptance failed"
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["generate","verify","mobile"]);p.add_argument("path",type=Path);a=p.parse_args()
    {"generate":generate,"verify":verify,"mobile":mobile}[a.mode](a.path)
