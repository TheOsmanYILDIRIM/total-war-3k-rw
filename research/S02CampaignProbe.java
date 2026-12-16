import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.map.TileMap;
import com.corrodinggames.rts.game.units.BaseUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnitCondition;
import com.corrodinggames.rts.game.units.custom.logicBooleans.VariableScope;
import com.corrodinggames.rts.game.units.actions.AbstractUnitAction;
import com.corrodinggames.rts.game.units.custom.logic.CustomAction;
import com.corrodinggames.rts.gameFramework.GameEngine;
import io.github.rwx.geometry.PointF;
import io.github.rwx.DesktopMain;
import io.github.rwx.headless.HeadlessGameSession;
import io.github.rwx.session.GameSession;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;

public final class S02CampaignProbe {
  record Spawn(String id,String type,int team,float x,float y,String tag){}
  static void check(boolean b,String msg){if(!b)throw new IllegalStateException(msg);}
  static float value(CustomUnit u,String key){
    if(u.unitVariables==null)return 0;
    var v=u.unitVariables.getDataObjectRaw(VariableScope.VariableName.get(key.toLowerCase(Locale.ROOT)));
    return v==null?0:v.readNumber(u);
  }
  // Execute the native auto-trigger arrays with deterministic rounds under the engine lock.
  // This is a controlled native action probe, not a full real-time/network match.
  static void round(List<CustomUnit> all)throws Exception{
    for(CustomUnit u:all){
      for(String name:List.of("autoTriggerConditionsEveryFrame","autoTriggerConditionsEvery4Frames","autoTriggerConditionsEvery8Frames")){
        Field f=u.unitConfig.getClass().getDeclaredField(name);f.setAccessible(true);
        CustomUnitCondition[] a=(CustomUnitCondition[])f.get(u.unitConfig);
        if(a!=null)u.a(1f,a);
      }
    }
  }
  static void action(CustomUnit u,String name){
    for(Object o:u.getAvailableActions())if(o instanceof CustomAction a){
      // The parser stores the action section suffix in displayName, not the generated ActionId.
      if(name.equalsIgnoreCase(a.actionDef.displayName)){
        u.a(a,new PointF(u.posX,u.posY),null,0,0);return;
      }
    }
    throw new IllegalStateException("missing action "+name+" "+u.getAvailableActions());
  }
  public static void main(String[] args)throws Exception{
    Path out=Path.of(args[0]);List<Spawn> spec=new ArrayList<>();
    for(String l:Files.readAllLines(out.resolve("s02_spawn.tsv"))){
      String[] s=l.split("\t");spec.add(new Spawn(s[0],s[1],Integer.parseInt(s[2]),Float.parseFloat(s[3]),Float.parseFloat(s[4]),s[5]));
    }
    Thread boot=new Thread(()->DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}));boot.setDaemon(true);boot.start();
    try{
      HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
      while(System.nanoTime()<until){try{ss=SettlementNameplateProbe.session();if(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null)break;}catch(Exception ignored){}Thread.sleep(500);}
      check(ss!=null,"session unavailable");
      Field lock=GameSession.class.getDeclaredField("gameLock");lock.setAccessible(true);
      synchronized(lock.get(ss)){
        GameEngine e=GameEngine.getInstance();
        var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K S02 Technical Scenario")).findFirst().orElseThrow();
        e.settingsEngine.disableModLazyLoad=true;
        boolean oldPc=GameEngine.isPCOrIOSVersion;
        try{GameEngine.isPCOrIOSVersion=true;mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);}
        finally{GameEngine.isPCOrIOSVersion=oldPc;}
        check(mod.firstError==null,"mod import: "+mod.firstError);
        PlayerTeam.resetTeamRegistry();
        int max=spec.stream().mapToInt(Spawn::team).max().orElseThrow();
        for(int i=0;i<=max;i++){var t=new GameTeam(i,true);t.assignedTeamColorIndex=i;}
        PlayerTeam.refreshTeamInstances();
        e.playerTeam=PlayerTeam.k(0);
        e.tileMap=new TileMap();
        try(var in=Files.newInputStream(out.resolve("Three_Kingdoms_S02.tmx"))){e.tileMap.loadMapFromStream(in,false);}
        check(e.tileMap.getWorldWidth()==17840&&e.tileMap.getWorldHeight()==14040,"native map dimensions");
        e.tileMap.fogEnabled=false;
        // Direct TileMap loading omits GameEngine's normal team-cache initialization.
        // Rebuild the real native registry/statistics, not synthetic unit counts.
        for(PlayerTeam t:PlayerTeam.getTeamInstances())t.d(true);
        Map<String,CustomUnit> found=new LinkedHashMap<>();
        int actual=0;
        for(BaseUnit bu:BaseUnit.getGlobalUnitList()){
          if(!(bu instanceof CustomUnit u)||u.isDead)continue;
          String type=u.r().getUnitTypeDescriptionShort();
          if(!type.startsWith("tw3k_"))continue;
          actual++;
          List<Spawn> matches=spec.stream().filter(s->s.type.equals(type)&&s.team==u.team.teamId&&Math.abs(s.x-u.posX)<0.01&&Math.abs(s.y-u.posY)<0.01).toList();
          check(matches.size()==1,"unexpected native unit "+type+" "+u.posX+","+u.posY);
          Spawn s=matches.get(0);check(found.put(s.id,u)==null,"duplicate "+s.id);
          if(!s.tag.equals("-"))check(u.getTags().toString().contains(s.tag),"missing commandery tag "+s.id);
        }
        check(actual==spec.size()&&found.size()==spec.size(),"native spawn count "+actual+"/"+spec.size());
        System.out.println("S02_NATIVE_SPAWN_PASS "+actual+" units, 192 named settlements");
        List<CustomUnit> all=new ArrayList<>(found.values());
        CustomUnit ctrl=found.get("controller"),a=found.get("faction_0"),b=found.get("faction_1");
        List<CustomUnit> cities=spec.stream().filter(s->!s.tag.equals("-")).map(s->found.get(s.id)).toList();
        for(int i=0;i<12;i++)round(all);
        check(value(ctrl,"expectedcities")==192,"controller topology");
        check(value(a,"initialized")==1&&value(b,"initialized")==1,"faction init");
        for(CustomUnit c:cities)check(value(c,"initialized")==1&&value(c,"applied")==0,"settlement init "+c.r().getUnitTypeDescriptionShort());
        CustomUnit city=cities.stream().filter(c->c.team.teamId==0).findFirst().orElseThrow();
        CustomUnit idle=cities.stream().filter(c->c.team.teamId==1).findFirst().orElseThrow();
        float original=value(city,"development");
        action(city,"queueUpgrade");check(value(city,"pending")==1,"reserve");
        action(city,"cancelUpgrade");check(value(city,"pending")==0,"cancel");
        action(city,"cancelUpgrade");check(value(city,"pending")==0,"duplicate cancel");
        action(city,"queueUpgrade");action(city,"queueUpgrade");check(value(city,"pending")==1,"reserve once");
        action(a,"endTurn");for(int i=0;i<5;i++)round(all);
        check(value(ctrl,"turn")==0&&value(ctrl,"phase")==0&&value(a,"ready")==1,"one faction cannot advance");
        action(city,"cancelUpgrade");check(value(city,"pending")==1,"locked order modified");
        action(b,"endTurn");for(int i=0;i<20;i++)round(all);
        check(value(ctrl,"turn")==1&&value(ctrl,"phase")==0,"turn did not complete");
        check(value(city,"development")==original+1&&value(city,"pending")==0,"upgrade applied incorrectly");
        check(value(idle,"development")==0,"idle settlement changed");
        for(CustomUnit c:cities)check(value(c,"applied")==1,"missing settlement ACK");
        for(int i=0;i<10;i++)round(all);
        check(value(ctrl,"turn")==1&&value(city,"development")==original+1,"duplicate turn");
        System.out.println("S02_NATIVE_TURN_PASS one barrier, 192 settlement ACKs, reserve/cancel/lock/upgrade");
      }
      System.exit(0);
    }catch(Throwable t){t.printStackTrace();System.exit(1);}
  }
}
