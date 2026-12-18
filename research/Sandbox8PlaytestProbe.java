import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.map.TileMap;
import com.corrodinggames.rts.game.units.BaseUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.logic.CustomAction;
import com.corrodinggames.rts.gameFramework.GameEngine;
import io.github.rwx.DesktopMain;
import io.github.rwx.headless.HeadlessGameSession;
import io.github.rwx.session.GameSession;
import java.lang.reflect.*;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import io.github.rwx.render.SkiaGraphicsEngine;
import kotlin.Unit;
import org.jetbrains.skia.Surface;
import org.jetbrains.skia.Image;
import org.jetbrains.skia.Data;
import org.jetbrains.skia.EncodedImageFormat;
import javax.imageio.ImageIO;
import java.nio.file.*;
import java.util.*;

public final class Sandbox8PlaytestProbe {
  static void check(boolean ok,String message){if(!ok)throw new IllegalStateException(message);}
  static float value(CustomUnit u,String key){return Sandbox8DistrictProbe.value(u,key);}
  static CustomAction action(CustomUnit u,String key){
    for(Object o:u.getAvailableActions())if(o instanceof CustomAction a && key.equalsIgnoreCase(a.actionDef.displayName))return a;
    throw new IllegalStateException("missing action "+key);
  }
  static void select(GameEngine e,CustomUnit u,float x,float y){
    e.gameUI.clearSelection();
    BaseUnit hit=e.gameUI.findUnitAtPosition(x,y,true);
    check(hit==u,"native world hit expected "+u.r().getUnitTypeDescriptionShort()+" got "+(hit==null?"null":hit.r().getUnitTypeDescriptionShort())+" at "+x+","+y);
    e.gameUI.handleUnitSelectionClick(hit);
    check(u.isSelected,"selection click did not select "+u.r().getUnitTypeDescriptionShort());
  }
  static void clickAction(GameEngine e,CustomUnit u,String key){
    select(e,u,u.posX,u.posY);
    CustomAction a=action(u,key);
    check(a.isAvailable(u)&&a.canAfford(u,false),"disabled player command "+key);
    e.gameUI.executeUnitAction(a,u.posX,u.posY);
  }
  static void ticks(GameEngine e,int n)throws Exception{
    for(int i=0;i<n;i++){e.shouldSkipNextDraw=true;e.gameLoop(1f,16);}
  }
  static List<CustomUnit> menuUnits(){
    List<CustomUnit> list=new ArrayList<>();
    for(BaseUnit b:BaseUnit.bE)if(b instanceof CustomUnit u&&!u.isDead&&u.r().getUnitTypeDescriptionShort().startsWith("tw3k_ui_"))list.add(u);
    list.sort(Comparator.comparing(u->u.r().getUnitTypeDescriptionShort()));
    return list;
  }
  static CustomUnit card(List<CustomUnit> list,String kind){
    return list.stream().filter(u->u.r().getUnitTypeDescriptionShort().equals("tw3k_ui_card_"+kind)).findFirst().orElseThrow();
  }
  static int renderMenu(GameEngine e,List<CustomUnit> list,Path output)throws Exception{
    float x=list.stream().map(u->u.posX).min(Float::compare).orElseThrow();
    float y=list.stream().map(u->u.posY).min(Float::compare).orElseThrow();
    e.zoom=1;e.setViewpoint(x-110,y-105);
    SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
    try(Surface s=(Surface)SettlementNameplateProbe.call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},480,460)){
      s.getCanvas().clear(0xff202020);
      g.render(s.getCanvas(),480,460,graphics->{
        e.applyZoomTransform();
        for(CustomUnit u:list)for(Object hook:u.unitConfig.onDestroyListeners.a())
          if(hook instanceof CustomUnitDecalRenderer r)r.f(u,0f);
        e.restoreZoomTransform();return Unit.INSTANCE;
      });
      try(Image img=s.makeImageSnapshot();Data data=img.encodeToData(EncodedImageFormat.PNG,100,0)){
        check(data!=null,"menu PNG");Files.write(output,data.getBytes());
      }
    }
    var im=ImageIO.read(output.toFile());int pixels=0;
    for(int y0=0;y0<im.getHeight();y0++)for(int x0=0;x0<im.getWidth();x0++)if((im.getRGB(x0,y0)&0xffffff)!=0x202020)pixels++;
    return pixels;
  }
  static void menuRegression(GameEngine e,List<CustomUnit> units,Path out,String mode)throws Exception{
    CustomUnit city=null;
    for(CustomUnit u:units){
      if(!u.r().getUnitTypeDescriptionShort().endsWith("_capital"))continue;
      if(action(u,"queueUpgrade").canAfford(u,false)&&action(u,"district_inn").canAfford(u,false)){city=u;break;}
    }
    check(city!=null,"no naturally affordable city and inn for real UI fixture");
    e.playerTeam=city.team;PlayerTeam owner=city.team;
    int initial=(int)value(city,"development");float before=value(city,"pending");check(before==0,"initial pending");
    clickAction(e,city,"openCityCompact");ticks(e,40);
    List<CustomUnit> list=menuUnits();check(list.size()==7&&value(city,"uiPanel")==1,"compact attachment count/state "+list.size());
    check(!action(city,"openCityCompact").canAfford(city,false),"duplicate compact open allowed");
    CustomUnit center=card(list,"center"),inn=card(list,"inn");
    for(String kind:List.of("center","inn","farm","workshop","support","admin")){
      CustomUnit child=card(list,kind);select(e,child,child.posX,child.posY);
      check(child.team==owner,"attachment owner");
    }
    e.gameUI.clearSelection();
    check(renderMenu(e,list,out.resolve(mode+"_menu_compact.png"))>10000,"owner decal render blank");
    e.playerTeam=PlayerTeam.k((owner.teamId+1)%8);e.gameUI.clearSelection();
    check(e.gameUI.findUnitAtPosition(center.posX,center.posY,true)!=center,"enemy can target hidden card");
    check(renderMenu(e,list,out.resolve(mode+"_menu_enemy.png"))==0,"enemy UI decal leak");
    e.playerTeam=owner;
    clickAction(e,center,"upgrade");ticks(e,40);
    check(value(city,"pending")==1&&value(city,"districtProject")==0&&value(city,"buildCost")>0,"center request did not use native reservation");
    check(!action(center,"upgrade").canAfford(center,false),"duplicate card reserve");
    clickAction(e,center,"cancel");ticks(e,40);
    check(value(city,"pending")==0&&value(city,"buildCost")==0&&value(city,"development")==initial,"center cancel");
    clickAction(e,inn,"upgrade");ticks(e,40);
    check(value(city,"pending")==1&&value(city,"districtProject")==1&&value(city,"buildCost")>0,"inn request did not use native reservation");
    clickAction(e,inn,"cancel");ticks(e,40);check(value(city,"pending")==0&&value(city,"buildCost")==0,"district cancel");
    clickAction(e,inn,"close");ticks(e,40);check(menuUnits().isEmpty()&&value(city,"uiPanel")==0,"close leaked attachments");
    clickAction(e,city,"openCityWide");ticks(e,40);list=menuUnits();check(list.size()==7&&value(city,"uiPanel")==2,"wide attach count");
    check(renderMenu(e,list,out.resolve(mode+"_menu_wide.png"))>10000,"wide decal render blank");
    clickAction(e,city,"closeCityPanel");ticks(e,40);check(menuUnits().isEmpty()&&value(city,"uiPanel")==0,"wide close leaked attachments");
    e.gameUI.clearSelection();e.playerTeam=PlayerTeam.k(0);
    System.out.println("DECAL_MENU_PLAYER_PASS six real cards, compact/wide, owner render, enemy privacy, primary/inn reserve/cancel, close cleanup");
  }
  public static void main(String[] args)throws Exception{
    Path out=Path.of(args[0]);boolean test=Boolean.getBoolean("sandbox.test");
    Thread boot=new Thread(()->DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}));boot.setDaemon(true);boot.start();
    try{
      HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
      while(System.nanoTime()<until){try{ss=SettlementNameplateProbe.session();if(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null)break;}catch(Exception ignored){}Thread.sleep(500);}
      check(ss!=null,"session unavailable");Field lock=GameSession.class.getDeclaredField("gameLock");lock.setAccessible(true);
      synchronized(lock.get(ss)){
        GameEngine e=GameEngine.getInstance();
        var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K V65 Sandbox8 "+(test?"TEST":"Campaign"))).findFirst().orElseThrow();
        e.settingsEngine.disableModLazyLoad=true;boolean oldPc=GameEngine.isPCOrIOSVersion;
        try{GameEngine.isPCOrIOSVersion=true;mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);}
        finally{GameEngine.isPCOrIOSVersion=oldPc;}
        check(mod.firstError==null,"mod import "+mod.firstError);
        // Full skirmish loader initializes spatial index, command queue, pathing, map and eight teams.
        e.currentMapPath=out.resolve("Three_Kingdoms_V65_Sandbox8_Candidate.tmx").toAbsolutePath().toString();
        e.loadGame(true,com.corrodinggames.rts.gameFramework.GameMode.normal);
        check(e.hasLoadedLevel,"full game load failed");
        e.tileMap.fogEnabled=false;
        List<CustomUnit> units=new ArrayList<>();Map<String,CustomUnit> found=new HashMap<>();
        for(BaseUnit b:BaseUnit.bE)if(b instanceof CustomUnit u&&!u.isDead){
          String id=u.r().getUnitTypeDescriptionShort();if(id.startsWith("tw3k_")){check(found.put(id,u)==null,"duplicate "+id);units.add(u);}
        }
        check(units.size()==210,"expected 210 spawns, got "+units.size());
        e.isGameStarted=true;e.isStopped=false;e.isPaused=false;
        // Real defeat checks, not just manually invoked economy auto-trigger arrays.
        for(int j=0;j<35;j++)for(int i=0;i<8;i++)PlayerTeam.k(i).e(1f);
        for(int i=0;i<8;i++){PlayerTeam p=PlayerTeam.k(i);check(!p.isTeamWipedOut&&!p.isTeamDefeatedTech,"startup defeat "+i);}
        for(CustomUnit u:units)check(!u.isDead,"startup death "+u.r().getUnitTypeDescriptionShort());
        e.zoom=1f;
        int hits=0;StringBuilder hitLog=new StringBuilder("id,team,radius,displayRadius,centre_click,edge_click\n");
        for(CustomUnit u:units){
          String id=u.r().getUnitTypeDescriptionShort();if(id.contains("controller"))continue;
          if(u.team.teamId>=0)e.playerTeam=u.team;else e.playerTeam=PlayerTeam.k(0);
          select(e,u,u.posX,u.posY);check(u.radius>16&&u.displayRadius==u.radius,"invalid selection size "+id);
          // Test a point beyond the old 16px radius, where the real nearest-center target is this unit.
          e.gameUI.clearSelection();boolean edge=false;
          for(int a=0;a<8&&!edge;a++){
            double angle=a*Math.PI/4;float dist=Math.min(u.radius*.6f,35f);
            float x=u.posX+(float)Math.cos(angle)*dist,y=u.posY+(float)Math.sin(angle)*dist;
            if(e.gameUI.findUnitAtPosition(x,y,true)==u){e.gameUI.handleUnitSelectionClick(u);edge=u.isSelected;}
          }
          check(edge,"no selectable sprite area beyond previous radius "+id);
          e.gameUI.clearSelection();
          check(e.gameUI.findUnitAtPosition(u.posX+u.radius+21,u.posY,true)!=u,"oversized outer hit "+id);
          hitLog.append(id+","+u.team.teamId+","+u.radius+","+u.displayRadius+",1,1\n");hits++;
        }
        check(hits==209,"clickable object count "+hits);Files.writeString(out.resolve((test?"test":"normal")+"_player_hits.csv"),hitLog.toString());
        e.gameUI.clearSelection();e.playerTeam=PlayerTeam.k(0);
        CustomUnit faction=found.get("tw3k_campaign_faction_cao_cao"),ctrl=found.get("tw3k_campaign_controller_sandbox8");
        check(faction!=null&&ctrl!=null,"controller/faction missing");
        // Normal gameplay ticks and native UI command path; do not seed state.
        ticks(e,180);
        check(e.currentTick>0,"simulation did not tick");
        check(value(faction,"initialized")==1,"faction not initialized through tick loop");
        for(int i=0;i<8;i++)check(!PlayerTeam.k(i).isTeamWipedOut&&!PlayerTeam.k(i).isTeamDefeatedTech,"live defeat "+i);
        for(CustomUnit u:units)check(!u.isDead,"live death "+u.r().getUnitTypeDescriptionShort());
        menuRegression(e,units,out,test?"test":"normal");
        if(test){
          clickAction(e,faction,"sandboxMax");ticks(e,180);
          int maxed=0;for(String l:Files.readAllLines(out.resolve("sandbox8_construction.tsv"))){
            String[] x=l.split("\t");CustomUnit u=found.get("tw3k_campaign_"+x[0]);check(u!=null,"missing "+x[0]);
            check(value(u,"development")==Integer.parseInt(x[3]),"max tier "+x[0]+" got "+value(u,"development"));
            if(x[1].equals("city"))for(String k:List.of("inn","farm","workshop","support","admin"))check(value(u,"district_"+k)==5,"max district "+x[0]+" "+k);
            maxed++;
          }
          check(maxed==192,"max count");check(!action(faction,"sandboxMax").canAfford(faction,false),"max request repeatable");
          for(int turn=1;turn<=2;turn++){
            clickAction(e,faction,"sandboxNextTurn");ticks(e,480);
            check(value(ctrl,"turn")==turn&&value(ctrl,"phase")==0,"UI advance turn "+turn+" actual "+value(ctrl,"turn")+"/"+value(ctrl,"phase"));
          }
          System.out.println("SANDBOX_TEST_UI_PASS max all 192; two real queued UI end-turn commands");
        }else{
          for(Object o:faction.getAvailableActions())if(o instanceof CustomAction a)check(!a.actionDef.displayName.startsWith("sandbox"),"test action leaked");
          clickAction(e,faction,"endTurn");ticks(e,120);
          check(value(faction,"ready")==1&&value(ctrl,"turn")==0,"native single-player faction order did not wait for peers");
        }
        System.out.println("SANDBOX_PLAYER_PASS "+hits+" world click targets; 210 survivors; actual gameLoop and native UI actions; test="+test);
      }
      System.exit(0);
    }catch(Throwable t){t.printStackTrace();System.exit(1);}
  }
}
