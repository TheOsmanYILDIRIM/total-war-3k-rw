import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.gameFramework.GameEngine;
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
  static int render(GameEngine e,CustomUnit ctrl,CustomUnit city,float x,float y,Path out)throws Exception{
    return render(e,ctrl,city,x,y,out,true);
  }
  static int render(GameEngine e,CustomUnit ctrl,CustomUnit city,float x,float y,Path out,boolean tint)throws Exception{
    e.zoom=1;e.setViewpoint(x-128,y-128);
    check(ctrl.isVisibleOnScreen(),"tint controller culled at "+x+","+y);
    SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
    try(Surface s=(Surface)SettlementNameplateProbe.call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},256,256)){
      s.getCanvas().clear(0xffa0a080);
      g.render(s.getCanvas(),256,256,graphics->{
        e.applyZoomTransform();
        if(tint)for(Object hook:ctrl.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r)r.d(ctrl,0f);
        if(city!=null)for(Object hook:city.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r)r.c(city,0f);
        e.restoreZoomTransform();return Unit.INSTANCE;
      });
      try(Image im=s.makeImageSnapshot();Data d=im.encodeToData(EncodedImageFormat.PNG,100,0)){check(d!=null,"PNG");Files.write(out,d.getBytes());}
    }
    return ImageIO.read(out.toFile()).getRGB(128,128)&0xffffff;
  }
  static void checkRuntime(GameEngine e,List<CustomUnit> units,CustomUnit ctrl,Path out,boolean test)throws Exception{
    String mode=test?"test":"normal";
    CustomUnit city=units.stream().filter(u->u.r().getUnitTypeDescriptionShort().endsWith("_capital")).findFirst().orElseThrow();
    int original=ctrl.timeAliveStamp;
    float dev=Sandbox8PlaytestProbe.value(city,"development"),wei=Sandbox8PlaytestProbe.value(city,"settlementwei");
    try{
      int period=test?10000:45000;
      int[] colors=new int[4];
      Set<Integer> cityFrames=new HashSet<>();
      for(int p=0;p<4;p++){
        ctrl.timeAliveStamp=e.gameTimeMillis-p*period-1000;
        colors[p]=render(e,ctrl,null,150,150,out.resolve(mode+"_daynight_tint_"+p+".png"));
        int far=render(e,ctrl,null,17500,13700,out.resolve(mode+"_daynight_far_"+p+".png"));
        check(colors[p]==far,"map tint differs at distant camera");
        render(e,ctrl,city,city.posX,city.posY,out.resolve(mode+"_daynight_city_"+p+".png"));
        Path cityOnly=out.resolve(mode+"_daynight_city_only_"+p+".png");
        render(e,ctrl,city,city.posX,city.posY,cityOnly,false);
        var im=ImageIO.read(cityOnly.toFile());
        int[] pixels=im.getRGB(0,0,im.getWidth(),im.getHeight(),null,0,im.getWidth());
        check(Arrays.stream(pixels).anyMatch(px->(px&0xffffff)!=0xa0a080),"empty city frame "+p);
        cityFrames.add(Arrays.hashCode(pixels));
      }
      check(colors[0]==0xa0a080,"noon tint unexpectedly active "+Integer.toHexString(colors[0]));
      check(colors[1]!=colors[0]&&colors[2]!=colors[0]&&colors[3]!=colors[0],"tint phase missing");
      check((colors[2]>>8&255)<(colors[0]>>8&255),"night not darker");
      check(new HashSet<Integer>(Arrays.asList(colors[0],colors[1],colors[2],colors[3])).size()==4,"tint phases identical");
      check(cityFrames.size()==4,"city frames do not follow the controller clock");
      for(int edge:new int[]{period-1,period,2*period,3*period,4*period}){
        ctrl.timeAliveStamp=e.gameTimeMillis-edge;
        int actual=render(e,ctrl,null,150,150,out.resolve(mode+"_daynight_edge_"+edge+".png"));
        check(actual==colors[(edge/period)%4],"phase boundary "+edge+"ms");
      }
      ctrl.timeAliveStamp=e.gameTimeMillis-2*period-1000;
      for(int tier=0;tier<12;tier++){
        SettlementNameplateProbe.seed(city,"development",Math.min(tier,10));SettlementNameplateProbe.seed(city,"settlementwei",tier==11?1:0);
        render(e,ctrl,city,city.posX,city.posY,out.resolve(mode+"_daynight_tier_"+tier+".png"));
      }
      System.out.println("HAN_DAYNIGHT_NATIVE_PASS period="+period+"ms; four distinct city frames, exact phase boundaries, distant camera visibility and all 12 city decal hooks");
    }finally{
      ctrl.timeAliveStamp=original;SettlementNameplateProbe.seed(city,"development",dev);SettlementNameplateProbe.seed(city,"settlementwei",wei);e.zoom=1;
    }
  }
}
