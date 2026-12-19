import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.gameFramework.GameEngine;
import com.corrodinggames.rts.gameFramework.effects.EffectManager;
import io.github.rwx.render.SkiaGraphicsEngine;
import kotlin.Unit;
import org.jetbrains.skia.Surface;
import org.jetbrains.skia.Image;
import org.jetbrains.skia.Data;
import org.jetbrains.skia.EncodedImageFormat;
import javax.imageio.ImageIO;
import java.nio.file.*;
import java.util.*;
public final class HanDayNightProbe {
  static void check(boolean b,String s){if(!b)throw new IllegalStateException(s);}
  static int phaseCount(int phase){
    int n=0;
    String prefix=phase==1?"hanTerrainEvening_":phase==2?"hanTerrainNight_":phase==3?"hanTerrainMorning_":"__none__";
    for(var fx:EffectManager.effects)if(fx.isActive&&fx.template.name!=null&&fx.template.name.startsWith(prefix))n++;
    return n;
  }
  static int allCount(){return phaseCount(1)+phaseCount(2)+phaseCount(3);}
  static void camera(GameEngine e,float x,float y,float zoom){
    e.zoom=zoom;
    e.updateWindowResolution(320,320);
    e.setViewpoint(x-160/zoom,y-160/zoom);
  }
  static int render(GameEngine e,CustomUnit city,float x,float y,float zoom,Path out,boolean tint)throws Exception{
    camera(e,x,y,zoom);
    SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
    try(Surface s=(Surface)SettlementNameplateProbe.call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},320,320)){
      s.getCanvas().clear(0xffa0a080);
      g.render(s.getCanvas(),320,320,graphics->{
        e.applyZoomTransform();
        // These are the same effect-manager passes called by the real drawGame.
        // The effect renderer itself checks the real camera and unscaled sprite bounds.
        if(tint){e.effectManager.getEffectCount(0f);e.effectManager.drawEffect(0f,1);}
        if(city!=null)for(Object hook:city.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r)r.c(city,0f);
        e.restoreZoomTransform();return Unit.INSTANCE;
      });
      try(Image im=s.makeImageSnapshot();Data d=im.encodeToData(EncodedImageFormat.PNG,100,0)){check(d!=null,"PNG");Files.write(out,d.getBytes());}
    }
    var im=ImageIO.read(out.toFile());
    int color=im.getRGB(160,160)&0xffffff;
    if(city==null&&tint){
      for(int y0:new int[]{20,80,160,240,299})for(int x0:new int[]{20,80,160,240,299})
        check((im.getRGB(x0,y0)&0xffffff)==color,"terrain mask seam or uncovered pixel zoom="+zoom+" at "+x+","+y+" sample "+x0+","+y0);
    }
    return color;
  }
  static void advance(GameEngine e,CustomUnit ctrl,int elapsed)throws Exception{
    int limit=15000;
    while(e.gameTimeMillis-ctrl.timeAliveStamp<elapsed&&limit-->0)Sandbox8PlaytestProbe.ticks(e,1);
    check(limit>0,"clock did not advance");
  }
  static void checkRuntime(GameEngine e,List<CustomUnit> units,CustomUnit ctrl,Path out,boolean test)throws Exception{
    String mode=test?"test":"normal";
    CustomUnit city=units.stream().filter(u->u.r().getUnitTypeDescriptionShort().endsWith("_capital")).findFirst().orElseThrow();
    int original=ctrl.timeAliveStamp;
    float dev=Sandbox8PlaytestProbe.value(city,"development"),wei=Sandbox8PlaytestProbe.value(city,"settlementwei");
    try{
      int period=test?10000:45000;
      // Real game ticks, not direct effect injection. Reset only the reference clock for this probe.
      ctrl.timeAliveStamp=e.gameTimeMillis;
      SettlementNameplateProbe.seed(ctrl,"hanMaskEpoch",0);
      int[] colors=new int[4];
      Set<Integer> cityFrames=new HashSet<>();
      for(int p=0;p<4;p++){
        advance(e,ctrl,p*period+500);
        check(allCount()==(p==0?0:63),"effect count phase "+p+" got "+allCount());
        check(phaseCount(p)==(p==0?0:63),"wrong phase effects "+p);
        colors[p]=render(e,null,9000,7000,1,out.resolve(mode+"_daynight_tint_"+p+".png"),true);
        // Corners, sector seams and distant camera positions; both portrait-size and close zoom.
        float[][] sites={{400,400},{2048,4096},{8192,6144},{17500,13600}};
        for(float zoom:new float[]{.25f,.5f,1f,2f,3f}){
          for(int n=0;n<sites.length;n++){
            // At .25 zoom a 320px frame spans 1280 world units; avoid map-edge outside pixels.
            float x=Math.max(700,Math.min(17100,sites[n][0]));
            float y=Math.max(700,Math.min(13300,sites[n][1]));
            int v=render(e,null,x,y,zoom,out.resolve(mode+"_daynight_zoom_"+p+"_"+zoom+"_"+n+".png"),true);
            check(v==colors[p],"phase tint changed with camera/zoom: "+p+" "+zoom+" "+n);
          }
        }
        Path only=out.resolve(mode+"_daynight_city_only_"+p+".png");
        render(e,city,city.posX,city.posY,1,only,false);
        var im=ImageIO.read(only.toFile());
        int[] pixels=im.getRGB(0,0,im.getWidth(),im.getHeight(),null,0,im.getWidth());
        check(Arrays.stream(pixels).anyMatch(px->(px&0xffffff)!=0xa0a080),"empty city phase "+p);
        cityFrames.add(Arrays.hashCode(pixels));
        // Ensure a refresh does not permanently accumulate duplicate overlay effects.
        advance(e,ctrl,p*period+5500);
        check(allCount()==(p==0?0:63),"refresh duplicated or lost effects "+p+" "+allCount());
      }
      check(colors[0]==0xa0a080,"noon tint active");
      check(new HashSet<Integer>(Arrays.asList(colors[0],colors[1],colors[2],colors[3])).size()==4,"missing tint phase");
      check((colors[2]>>8&255)<(colors[1]>>8&255),"night not darker");
      check(cityFrames.size()==4,"city frames not synchronized");
      for(int tier=0;tier<12;tier++){
        SettlementNameplateProbe.seed(city,"development",Math.min(tier,10));SettlementNameplateProbe.seed(city,"settlementwei",tier==11?1:0);
        render(e,city,city.posX,city.posY,1,out.resolve(mode+"_daynight_tier_"+tier+".png"),true);
      }
      advance(e,ctrl,4*period+500);
      check(allCount()==0,"morning tint remained in noon "+allCount());
      check(render(e,null,9000,7000,2,out.resolve(mode+"_daynight_return_noon.png"),true)==colors[0],"noon did not clear");
      System.out.println("HAN_DAYNIGHT_NATIVE_PASS period="+period+"ms; real ticks; 80 camera/zoom captures per mode; shared city clock; 63 bounded effects");
    }finally{
      ctrl.timeAliveStamp=original;SettlementNameplateProbe.seed(ctrl,"hanMaskEpoch",-1);
      SettlementNameplateProbe.seed(city,"development",dev);SettlementNameplateProbe.seed(city,"settlementwei",wei);e.zoom=1;
      for(var fx:EffectManager.effects)if(fx.isActive&&fx.template.name!=null&&fx.template.name.startsWith("hanTerrain"))fx.reset();
    }
  }
}
