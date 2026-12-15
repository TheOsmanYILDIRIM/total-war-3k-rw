"""Standalone native attachment hitbox experiment. No RWX extension required by mod."""
from PIL import Image, ImageDraw
from pathlib import Path
import sys,zipfile
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
(root/"mod-info.txt").write_text("[mod]\ntitle: 3K Attachment Card Test\nminVersion: 1.15\ndescription: Tap one of the three cards, then use Upgrade.\n")
def save(name,im): im.save(root/(name+".png"))
def card(label,color,kind):
    im=Image.new("RGBA",(74,68));d=ImageDraw.Draw(im)
    d.rounded_rectangle((1,1,72,66),radius=4,fill=(33,29,25,250),outline=(182,151,91),width=2)
    if kind=="farm":
        for x in range(21,54,8): d.line((x,37,x,13),fill=color,width=2);d.ellipse((x-3,10,x+3,18),fill=color)
    elif kind=="market":
        d.polygon([(12,24),(37,9),(62,24)],fill=color);d.rectangle((17,26,57,39),fill=(170,125,69));d.rectangle((31,28,43,39),fill=(43,34,25))
    else:
        d.rectangle((17,22,57,39),fill=color);d.polygon([(11,22),(37,7),(63,22)],fill=(181,139,79));d.rectangle((33,28,41,39),fill=(42,30,24))
    d.text((37,46),label,anchor="mt",fill=(246,224,180))
    save(kind,im)
city=Image.new("RGBA",(86,48));d=ImageDraw.Draw(city);d.rounded_rectangle((1,1,84,46),5,fill=(46,34,26),outline=(217,178,99),width=2);d.text((43,9),"CHENLIU",anchor="mt",fill=(245,225,183));d.text((43,27),"Select a card",anchor="mt",fill=(235,210,158));save("city",city)
save("blank",Image.new("RGBA",(2,2)))
border=Image.new("RGBA",(74,68));ImageDraw.Draw(border).rounded_rectangle((0,0,73,67),5,outline=(255,219,112),width=4);save("selected",border)
levels=Image.new("RGBA",(54,14))
for i in range(3):
    d=ImageDraw.Draw(levels);d.rectangle((18*i,0,18*i+17,13),fill=(72,49,24));d.text((18*i+9,7),str(i+1),anchor="mm",fill=(255,239,181))
save("levels",levels)
parent="""[core]
name: tw3k_attachment_city
displayText: Chenliu - attachment test
class: CustomUnitMetadata
price: 0
maxHp: 1000
mass: 1000
radius: 24
isBuilding: true
showInEditor: true
onNewMapSpawn: spawnPoint_eachActiveTeam
[graphics]
image: city.png
showHealthBar: false
[attack]
canAttack: false
[movement]
movementType: NONE
moveSpeed: 0
"""
# Building heading -90: attachment x is world x, attachment y is -world y.
for kind,label,color,x,y in [("farm","TAHIL",(126,187,94),-52,-82),("market","PAZAR",(217,177,76),52,-82),("barracks","KISLA",(210,99,78),0,-156)]:
    card(label,color,kind)
    parent+=f"""
[attachment_{kind}]
x: {x}
y: {y}
onCreateSpawnUnitOf: tw3k_attachment_{kind}
isUnselectable: false
isVisible: true
canAttack: false
canBeAttackedAndDamaged: false
deattachIfWantingToMove: false
keepAliveWhenParentDies: false
rotateWithParent: false
"""
    (root/(kind+".ini")).write_text(f"""[core]
name: tw3k_attachment_{kind}
displayText: {label} - bina karti
class: CustomUnitMetadata
price: 0
maxHp: 100
mass: 1
radius: 30
showInEditor: false
disableAllUnitCollisions: true
canNotBeDirectlyAttacked: true
isUnselectable: false
isUnselectableAsTarget: true
@memory level: float
[graphics]
image: blank.png
showHealthBar: false
showEnergyBar: false
showQueueBar: false
isVisibleToEnemies: false
[attack]
canAttack: false
[movement]
movementType: NONE
moveSpeed: 0
[decal_card]
image: {kind}.png
layer: beforeUI
alwaysStartDirAtZero: true
onlyTeam: own
[decal_selected]
image: selected.png
layer: beforeUI
order: 2
alwaysStartDirAtZero: true
onlyWhenSelectedByOwnPlayer: true
[decal_level]
image: levels.png
layer: beforeUI
order: 3
alwaysStartDirAtZero: true
onlyTeam: own
xOffsetAbsolute: 24
yOffsetAbsolute: -20
frame_width: 18
frame_height: 14
frame: memory.level
[action_upgrade]
text: {label} +1
description: Test only: upgrades this selected building card.
buildSpeed: 0s
isActive: if memory.level < 2
requireConditional: if memory.level < 2
setUnitMemory: level=memory.level+1
""")
(root/"city.ini").write_text(parent)
with zipfile.ZipFile(root.parent/"3K_Attachment_Card_Test.rwmod","w",zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.iterdir()): z.write(p,p.name)
