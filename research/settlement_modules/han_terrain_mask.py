"""World-aligned terrain tint independent of the controller's camera culling.
RW 1.15 effects test the unscaled image rectangle against the viewport. Use
one shared real-size solid texture, no giant scaled decals, no new units.
"""
import argparse
from pathlib import Path
from PIL import Image
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from organize_campaign import parse,dump

SIZE=2048
WIDTH,HEIGHT=17840,14040
COLORS={1:('Evening','FF4A2D21','0.23'),2:('Night','FF142342','0.52'),3:('Morning','FFAA845B','0.08')}
def install(source):
    root=Path(source);path=root/'units/controllers/controller.ini'
    d=parse(path.read_bytes())
    for k in list(d):
        if k.startswith(('decal_hanTerrain','effect_hanTerrain','hiddenAction_hanTerrain','template_hanTerrain')):
            del d[k]
    assert d['core']['radius']=='16'
    d['core']['@memory hanMaskEpoch']='float'
    d['graphics'].update(imageScale='1',drawLayer='bottom')
    # One shared 16 MiB RGBA texture at runtime, compressed solid PNG on disk.
    image=root/'assets/ui/han_terrain_sector.png'
    Image.new('RGBA',(SIZE,SIZE),(255,255,255,255)).save(image,optimize=True)
    # 5-second visual refresh also recovers the visual-only effects after save/load.
    # At the engine's normal fixed tick (16 ms clock increment), 312.5 ticks = 5s.
    # No unit spawning, searching, gameplay resource or map file changes.
    d['template_hanTerrainCommon']={
        'image':'ROOT:assets/ui/han_terrain_sector.png',
        'life':'312.5','fadeOut':'false','fadeInTime':'0',
        'priority':'critical','createWhenOffscreen':'true','createWhenZoomedOut':'true',
        'showInFog':'true','attachedToUnit':'false','drawUnderUnits':'true',
        'alwaysStartDirAtZero':'true','scaleFrom':'1','scaleTo':'1'}
    epoch='int(self.timeAlive / 5)'
    phase='int(self.timeAlive / ${hanPhaseSeconds}) % 4'
    d['hiddenAction_hanTerrainRefresh']={
        'autoTrigger':f'if memory.hanMaskEpoch != {epoch}',
        'autoTriggerCheckRate':'everyFrame',
        'setUnitMemory':f'hanMaskEpoch={epoch}',
        'alsoTriggerAction':','.join('hanTerrain'+n for n,_,_ in COLORS.values()),
        'alsoTriggerOrQueueActionWithTarget':'self.getOffsetAbsolute(x=0-self.x,y=0-self.y)'}
    for i,(name,color,alpha) in COLORS.items():
        common='template_hanTerrain'+name
        d[common]={'@copyFromSection':'template_hanTerrainCommon','color':'#'+color,'alpha':alpha}
        effects=[]
        for y in range(0,HEIGHT,SIZE):
            for x in range(0,WIDTH,SIZE):
                key=f'hanTerrain{name}_{x//SIZE}_{y//SIZE}'
                d['effect_'+key]={'@copyFromSection':common,'xOffsetAbsolute':str(x+SIZE//2),'yOffsetAbsolute':str(y+SIZE//2)}
                effects.append('CUSTOM:'+key)
        assert len(effects)==63
        d['hiddenAction_hanTerrain'+name]={'requireConditional':f'if ({phase}) == {i}','spawnEffectsAtActionTarget':','.join(effects)}
    path.write_bytes(dump(d,'Campaign controller; bounded terrain effect sectors independent of unit visibility'))
    print('HAN_TERRAIN_SECTORS_CONFIG_PASS 9x7 sectors, one shared texture, normal/TEST shared clock')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);a=p.parse_args();install(a.source)
