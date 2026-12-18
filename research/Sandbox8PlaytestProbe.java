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
        PlayerTeam.resetTeamRegistry();for(int i=0;i<8;i++){var t=new GameTeam(i,true);t.assignedTeamColorIndex=i;}PlayerTeam.refreshTeamInstances();
        e.playerTeam=PlayerTeam.k(0);e.tileMap=new TileMap();
        try(var in=Files.newInputStream(out.resolve("Three_Kingdoms_V65_Sandbox8_Candidate.tmx"))){e.tileMap.loadMapFromStream(in,false);}
        e.tileMap.fogEnabled=false;
        List<CustomUnit> units=new ArrayList<>();Map<String,CustomUnit> found=new HashMap<>();
        for(BaseUnit b:BaseUnit.bE)if(b instanceof CustomUnit u&&!u.isDead){
          String id=u.r().getUnitTypeDescriptionShort();if(id.startsWith("tw3k_")){check(found.put(id,u)==null,"duplicate "+id);units.add(u);}
        }
        check(units.size()==210,"expected 210 spawns, got "+units.size());
        e.isGameStarted=true;e.hasLoadedLevel=true;e.isStopped=false;e.isPaused=false;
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
