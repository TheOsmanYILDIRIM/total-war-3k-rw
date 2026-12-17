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

public final class Sandbox8DistrictProbe {
  record Spawn(String id,String type,int team,float x,float y,String kind){}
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
  static int[] ints(String s){return Arrays.stream(s.split(",")).mapToInt(Integer::parseInt).toArray();}
  public static void main(String[] args)throws Exception{
    Path out=Path.of(args[0]);List<Spawn> spec=new ArrayList<>();
    for(String l:Files.readAllLines(out.resolve("sandbox8_expected.tsv"))){
      String[] s=l.split("\t");spec.add(new Spawn(s[0],s[0],Integer.parseInt(s[1]),Float.parseFloat(s[2]),Float.parseFloat(s[3]),s[4]));
    }
    Thread boot=new Thread(()->DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}));boot.setDaemon(true);boot.start();
    try{
      HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
      while(System.nanoTime()<until){try{ss=SettlementNameplateProbe.session();if(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null)break;}catch(Exception ignored){}Thread.sleep(500);}
      check(ss!=null,"session unavailable");
      Field lock=GameSession.class.getDeclaredField("gameLock");lock.setAccessible(true);
      synchronized(lock.get(ss)){
        GameEngine e=GameEngine.getInstance();
        var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K V65 Sandbox8 Economy Candidate")).findFirst().orElseThrow();
        e.settingsEngine.disableModLazyLoad=true;
        boolean oldPc=GameEngine.isPCOrIOSVersion;
        try{GameEngine.isPCOrIOSVersion=true;mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);}
        finally{GameEngine.isPCOrIOSVersion=oldPc;}
        check(mod.firstError==null,"mod import: "+mod.firstError);
        PlayerTeam.resetTeamRegistry();
        int max=7;
        for(int i=0;i<=max;i++){var t=new GameTeam(i,true);t.assignedTeamColorIndex=i;}
        PlayerTeam.refreshTeamInstances();
        e.playerTeam=PlayerTeam.k(0);
        e.tileMap=new TileMap();
        try(var in=Files.newInputStream(out.resolve("Three_Kingdoms_V65_Sandbox8_Candidate.tmx"))){e.tileMap.loadMapFromStream(in,false);}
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
          check(u.team.teamId==s.team,"wrong owner "+s.id);
        }
        check(actual==spec.size()&&found.size()==spec.size(),"native spawn count "+actual+"/"+spec.size());
        System.out.println("SANDBOX8_ECONOMY_SPAWN_PASS "+actual+" units, 192 named settlements");
        List<CustomUnit> all=new ArrayList<>(found.values());
        CustomUnit ctrl=found.get("tw3k_campaign_controller_sandbox8");
        CustomUnit[] factions=new CustomUnit[8];
        long[] treasury=new long[8],pool=new long[8];int[] count=new int[8];
        for(String line:Files.readAllLines(out.resolve("sandbox8_economy_factions.tsv"))){
          String[] s=line.split("\t");int team=Integer.parseInt(s[1]);factions[team]=found.get(s[0]);treasury[team]=Long.parseLong(s[2]);
        }
        record Site(String id,CustomUnit unit,String kind,int level,int[] profile){}
        List<Site> sites=new ArrayList<>();
        for(String line:Files.readAllLines(out.resolve("sandbox8_economy_inputs.tsv"))){
          String[] s=line.split("\t");CustomUnit u=found.get("tw3k_campaign_"+s[0]);check(u!=null,"missing site "+s[0]);
          sites.add(new Site(s[0],u,s[2],Integer.parseInt(s[1]),Arrays.stream(s[3].split(",")).mapToInt(Integer::parseInt).toArray()));count[u.team.teamId]++;
        }
        check(sites.size()==192&&all.size()==210,"scenario cardinality");
        for(int i=0;i<20;i++)round(all);
        check(value(ctrl,"expectedcities")==192&&value(ctrl,"expectedfactions")==8,"controller topology");
        for(int t=0;t<8;t++){check(value(factions[t],"initialized")==1&&value(factions[t],"auditTreasury")==treasury[t],"initial faction "+t);check(count[t]>0,"empty faction");}
        for(Site s:sites)check(value(s.unit,"initialized")==1&&value(s.unit,"development")==s.level&&value(s.unit,"population")==1000&&value(s.unit,"food")==20,"initial site "+s.id);
        record Build(int max,int[] cost,int[] time,int[] tech,int[] slots,String parent){}
        Map<String,Build> build=new HashMap<>();
        for(String l:Files.readAllLines(out.resolve("sandbox8_construction.tsv"))){
          String[] s=l.split("\t");
          build.put(s[0],new Build(Integer.parseInt(s[3]),ints(s[4]),ints(s[5]),ints(s[6]),ints(s[7]),s[8]));
        }
        check(build.size()==192,"construction catalog count");
        // All six runtime states of all five chains, actual RWX action visibility and loaded textures.
        Site iconSite=sites.stream().filter(s->s.kind.equals("city")).findFirst().orElseThrow();
        var iconCity=SettlementNameplateProbe.makeBare("tw3k_campaign_"+iconSite.id,PlayerTeam.k(iconSite.unit.team.teamId),0,0);
        Set<Object> iconTextures=Collections.newSetFromMap(new IdentityHashMap<>());
        StringBuilder iconReport=new StringBuilder("chain,current,action,visible,icon_loaded\\n");
        for(String k:List.of("inn","farm","workshop","support","admin")){
          Object last=null;
          for(int level=0;level<=5;level++){
            SettlementNameplateProbe.seed(iconCity,"district_"+k,level);
            String expected="district_"+k+(level==0?"":level==5?"_max":"_"+(level+1));
            int visible=0,total=0;
            for(Object o:iconCity.getAvailableActions())if(o instanceof CustomAction a){
              String name=a.actionDef.displayName;
              if(name.equals("district_"+k)||name.startsWith("district_"+k+"_")){
                total++;
                if(a.isAvailable(iconCity)){
                  visible++;
                  check(name.equals(expected),"wrong tier action "+k+"/"+level+" "+name);
                  Object texture=a.getIconTexture();check(texture!=null,"missing icon "+name);
                  if(level<5)check(iconTextures.add(texture),"reused icon "+name);
                  else check(texture==last,"max icon mismatch "+name);
                  last=texture;
                  if(level==5)check(!a.canAfford(iconCity,false),"max action active "+name);
                  iconReport.append(k+","+level+","+name+",1,1\\n");
                }
              }
            }
            check(total==6&&visible==1,"district visibility "+k+"/"+level+" "+total+"/"+visible);
          }
        }
        check(iconTextures.size()==25,"distinct native icons");
        Site iconCounty=sites.stream().filter(s->!s.kind.equals("city")).findFirst().orElseThrow();
        for(Object o:iconCounty.unit.getAvailableActions())if(o instanceof CustomAction a)
          check(!a.actionDef.displayName.startsWith("district_"),"district button on county");
        Files.writeString(out.resolve("atlas12_native_actions.csv"),iconReport.toString());
        System.out.println("ATLAS12_NATIVE_ACTION_PASS 25 unique textures, 30 level states, county hidden");

        // Test a city and a county of different commanderies, with genuine source
        // prices/durations. Seed starting funds only in the disposable probe.
        Site upgrade=sites.stream().filter(s->s.unit.team.teamId==0&&s.kind.equals("city")&&s.level<10&&sites.stream().anyMatch(c->!c.kind.equals("city")&&build.get(c.id).parent.equals(s.id)&&c.level<build.get(c.id).max&&build.get(c.id).tech[c.level]==0)).findFirst().orElseThrow();
        Build ub=build.get(upgrade.id);
        Site child=sites.stream().filter(s->!s.kind.equals("city")&&build.get(s.id).parent.equals(upgrade.id)&&s.level<build.get(s.id).max&&build.get(s.id).tech[s.level]==0).findFirst().orElseThrow();
        Site county=sites.stream().filter(s->!s.kind.equals("city")&&s.unit.team.teamId==1&&s.level<build.get(s.id).max&&build.get(s.id).tech[s.level]==0).findFirst().orElseThrow();
        Build cb=build.get(county.id);
        Site expensive=sites.stream().filter(s->s.level<build.get(s.id).max&&build.get(s.id).tech[s.level]==0&&build.get(s.id).cost[s.level]>treasury[s.unit.team.teamId]).findFirst().orElseThrow();
        action(expensive.unit,"queueUpgrade");check(value(expensive.unit,"pending")==0,"insufficient treasury");
        for(int t=0;t<8;t++){action(factions[t],"testSeedFunds");treasury[t]+=2000;}
        for(int i=0;i<4;i++)round(all);
        int price=ub.cost[upgrade.level],duration=ub.time[upgrade.level],cp=cb.cost[county.level],cd=cb.time[county.level];
        check(duration>=4&&cd>=1,"construction durations");
        action(upgrade.unit,"queueUpgrade");check(value(upgrade.unit,"pending")==1&&value(upgrade.unit,"buildCost")==price&&value(upgrade.unit,"buildRemaining")==duration,"initial reservation");
        action(upgrade.unit,"cancelUpgrade");action(upgrade.unit,"cancelUpgrade");for(int i=0;i<4;i++)round(all);
        check(value(factions[0],"auditTreasury")==treasury[0],"refund once");
        action(upgrade.unit,"queueUpgrade");action(upgrade.unit,"queueUpgrade");treasury[0]-=price;
        action(child.unit,"queueUpgrade");check(value(child.unit,"pending")==0,"commandery double reservation");
        action(county.unit,"queueUpgrade");treasury[1]-=cp;
        Site locked=sites.stream().filter(s->s.level<build.get(s.id).max&&build.get(s.id).tech[s.level]==1).findFirst().orElseThrow();
        action(locked.unit,"queueUpgrade");check(value(locked.unit,"pending")==0,"reform gate");
        Site capped=sites.stream().filter(s->s.level==build.get(s.id).max).findFirst().orElseThrow();
        action(capped.unit,"queueUpgrade");check(value(capped.unit,"pending")==0,"max tier");
        action(factions[0],"registerSabre");treasury[0]-=75;check(value(factions[0],"sabreCount")==1,"staff register");
        Map<String,int[]> district=new HashMap<>();
        for(String l:Files.readAllLines(out.resolve("sandbox8_district_inputs.tsv"))){String[] a=l.split("\t");district.put(a[0]+a[1],ints(a[2]));}
        check(district.size()==25,"district catalog");
        Site inn=sites.stream().filter(s->s.kind.equals("city")&&s.unit.team.teamId==4&&s.level>=1&&build.get(s.id).slots[s.level]==1).findFirst().orElseThrow();
        Site farm=sites.stream().filter(s->s.kind.equals("city")&&s.unit.team.teamId==3&&s.level>=1&&s.level<4).findFirst().orElseThrow();
        int[] ip=district.get("inn1"),fp=district.get("farm1");
        action(inn.unit,"district_inn");check(value(inn.unit,"pending")==1&&value(inn.unit,"buildRemaining")==ip[1],"district queue");
        action(inn.unit,"cancelDistrict");action(inn.unit,"cancelDistrict");for(int i=0;i<4;i++)round(all);
        check(value(factions[4],"auditTreasury")==treasury[4],"district refund once");
        action(inn.unit,"district_inn");action(inn.unit,"district_inn");treasury[4]-=ip[0];
        action(farm.unit,"district_farm");treasury[3]-=fp[0];
        action(inn.unit,"district_farm");check(value(inn.unit,"districtProject")==1,"district contention");
        boolean reverse=Boolean.getBoolean("sandbox.reverse");
        StringBuilder report=new StringBuilder("turn,team,treasury,foodReserve,foodBalance,netSettlementIncome,tradeBonus,upkeep\n");
        StringBuilder events=new StringBuilder("turn,region,team,development,population,foodProduced,foodConsumed,foodShortfall,netIncome\n");
        int[] modifiers={15,25,40,50,65};
        for(int turn=1;turn<=20;turn++){
          long[] net=new long[8],balance=new long[8],silk=new long[8],spice=new long[8],sm=new long[8],pm=new long[8];
          if(turn==2){action(child.unit,"queueUpgrade");check(value(child.unit,"pending")==0,"commandery reservation lost during construction");}
          if(turn==duration+1){action(child.unit,"queueUpgrade");check(value(child.unit,"pending")==1,"commandery reservation not released");action(child.unit,"cancelUpgrade");check(value(child.unit,"pending")==0,"child cancellation");}
          if(turn==ip[1]+1){
            action(inn.unit,"district_farm");check(value(inn.unit,"pending")==0,"occupied slot limit");
            action(inn.unit,"district_inn_2");check(value(inn.unit,"pending")==1,"upgrade in occupied slot");
            action(inn.unit,"cancelDistrict");check(value(inn.unit,"pending")==0,"district upgrade cancellation");
          }
          if(turn==11)action(factions[0],"releaseSabre");
          for(int n=0;n<7;n++)action(factions[reverse?7-n:n],"endTurn");
          for(int i=0;i<5;i++)round(all);
          check(value(ctrl,"turn")==turn-1&&value(ctrl,"phase")==0,"seven ready advanced turn "+turn);
          if(turn==1&&!reverse){
            action(upgrade.unit,"cancelUpgrade");check(value(upgrade.unit,"pending")==1,"ready lock");
          }
          action(factions[reverse?0:7],"endTurn");
          for(int i=0;i<30;i++)round(all);
          check(value(ctrl,"turn")==turn&&value(ctrl,"phase")==0,"turn failed "+turn);
          int prevPop=Math.min(1200,1000+10*(turn-1)),pop=Math.min(1200,prevPop+10);
          int consumed=(prevPop+99)/100;
          for(Site s:sites){
            int t=s.unit.team.teamId,level=s.level+((s==upgrade&&turn>=duration)||(s==county&&turn>=cd)?1:0);
            int ix=Math.min(level,s.profile.length/7-1)*7;
            int[] d=build.get(s.id).parent.equals(inn.id)&&turn>ip[1]?ip:build.get(s.id).parent.equals(farm.id)&&turn>fp[1]?fp:new int[14];
            boolean isCity=s.kind.equals("city");
            int a=(50+s.profile[ix]+(isCity?d[4]:0))*(100+d[7]+d[10])/1000;
            int b=(30+s.profile[ix+1]+(isCity?d[5]:0))*(100+d[8]+d[10])/1000;
            int c=(40+20*level+s.profile[ix+2]+s.profile[ix+3]+s.profile[ix+4]+(isCity?d[6]:0))*(100+d[9]+d[10])/1000;
            int gross=a+b+c,income=gross-gross/10-4-s.profile[ix+6]/10-(isCity?d[13]/10:0),produced=(12+s.profile[ix+5]+(isCity?d[11]:0))*(100+d[12])/100;
            check(value(s.unit,"district_inn")==((s==inn&&turn>=ip[1])?1:0)&&value(s.unit,"district_farm")==((s==farm&&turn>=fp[1])?1:0),"district active level "+s.id);
            int remaining=s==upgrade?Math.max(0,duration-turn):s==county?Math.max(0,cd-turn):s==inn?Math.max(0,ip[1]-turn):s==farm?Math.max(0,fp[1]-turn):0;
            check(value(s.unit,"applied")==turn&&value(s.unit,"pending")== (remaining>0?1:0)&&value(s.unit,"econStage")==0,"ACK "+s.id);
            check(value(s.unit,"buildRemaining")==remaining,"construction duration "+s.id+" turn "+turn);
            check(value(s.unit,"buildCost")== (remaining>0?(s==upgrade?price:s==county?cp:s==inn?ip[0]:fp[0]):0),"reserved cost "+s.id);
            check(value(s.unit,"development")==level&&value(s.unit,"population")==pop&&value(s.unit,"food")==0&&value(s.unit,"foodShortfall")==0,"site state "+s.id);
            check(value(s.unit,"foodProduced")==produced&&value(s.unit,"foodConsumed")==consumed&&value(s.unit,"netIncome")==income,"site income/food "+s.id+" t"+turn+" expected "+income+" actual "+value(s.unit,"netIncome"));
            net[t]+=income;balance[t]+=produced-consumed;silk[t]+=s.profile[ix+3];spice[t]+=s.profile[ix+4];
            if(s.kind.equals("silk"))sm[t]+=modifiers[Math.min(level,4)];
            if(s.kind.equals("spice"))pm[t]+=modifiers[Math.min(level,4)];
            events.append(turn+","+s.id+","+t+","+level+","+pop+","+produced+","+consumed+",0,"+income+"\n");
          }
          for(int t=0;t<8;t++){
            int bonus=(int)((silk[t]*sm[t]+spice[t]*pm[t])/1000),staff=t==0&&turn<=10?16:0;
            treasury[t]+=net[t]+bonus-bonus/10-staff;
            pool[t]=Math.min(100L*count[t],pool[t]+balance[t]+(turn==1?20L*count[t]:0));
            CustomUnit f=factions[t];
            check(value(f,"applied")==turn&&value(f,"ready")==0&&value(f,"tradeRoute")==0,"faction ACK/trade "+t);
            check(value(f,"tradeBonus")==bonus&&value(f,"armyUpkeep")==staff,"bonus/staff "+t);
            check(value(f,"auditTreasury")==treasury[t],"treasury reconciliation "+turn+"/"+t+" expected "+treasury[t]+" got "+value(f,"auditTreasury"));
            check(value(f,"auditPool")==pool[t]&&value(f,"auditFood")==balance[t],"food conservation "+turn+"/"+t);
            report.append(turn+","+t+","+treasury[t]+","+pool[t]+","+balance[t]+","+net[t]+","+bonus+","+staff+"\n");
          }
          for(int i=0;i<4;i++)round(all);
          check(value(ctrl,"turn")==turn,"duplicate turn");
          for(int t=0;t<8;t++)check(value(factions[t],"auditTreasury")==treasury[t]&&value(factions[t],"auditPool")==pool[t],"duplicate economic post");
        }
        Files.writeString(out.resolve("sandbox8_economy_ledger.csv"),report.toString());
        Files.writeString(out.resolve("sandbox8_settlement_events.csv"),events.toString());
        check(value(upgrade.unit,"development")==upgrade.level+1&&value(county.unit,"development")==county.level+1,"both projects complete");
        System.out.println("S04_NATIVE_DISTRICT_PASS city "+upgrade.id+" cost "+price+" duration "+duration+" county "+county.id+" cost "+cp+" duration "+cd+"; reserve/refund/lock/tech/cap and 20-turn ledger");
      }
      System.exit(0);
    }catch(Throwable t){t.printStackTrace();System.exit(1);}
  }
}
