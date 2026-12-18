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
    try(Surface s=(Surface)SettlementNameplateProbe.call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},560,600)){
      s.getCanvas().clear(0xff202020);
      g.render(s.getCanvas(),560,600,graphics->{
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
  static CustomUnit slot(List<CustomUnit> list,int n){
    return list.stream().filter(u->u.r().getUnitTypeDescriptionShort().equals("tw3k_ui_slot_"+n)).findFirst().orElseThrow();
  }
  static boolean available(CustomUnit u,String key){CustomAction a=action(u,key);return a.isAvailable(u)&&a.canAfford(u,false);}
  static void finishProject(GameEngine e,CustomUnit city,CustomUnit faction,CustomUnit ctrl)throws Exception{
    int turns=(int)value(city,"buildRemaining");check(turns>0&&turns<=10,"project duration");
    for(int i=0;i<turns;i++){
      int before=(int)value(ctrl,"turn");e.playerTeam=faction.team;
      clickAction(e,faction,"sandboxNextTurn");ticks(e,480);
      check(value(ctrl,"turn")==before+1&&value(ctrl,"phase")==0,"project turn failed "+before);
    }
    check(value(city,"pending")==0&&value(city,"districtPendingSlot")==0,"project completion");
    e.playerTeam=city.team;
  }
  static void menuRegression(GameEngine e,List<CustomUnit> units,Path out,boolean test,CustomUnit faction,CustomUnit ctrl)throws Exception{
    CustomUnit city=null;
    for(CustomUnit u:units){
      if(!u.r().getUnitTypeDescriptionShort().endsWith("_capital"))continue;
      if(value(u,"development")>=2&&value(u,"development")<8&&action(u,"queueUpgrade").canAfford(u,false)&&action(u,"district_inn").canAfford(u,false)&&action(u,"district_farm").canAfford(u,false)){city=u;break;}
    }
    check(city!=null,"no naturally affordable two-slot city");
    String mode=test?"test":"normal";
    e.playerTeam=city.team;PlayerTeam owner=city.team;
    int initial=(int)value(city,"development");check(value(city,"pending")==0,"initial pending");
    clickAction(e,city,"openCityCompact");ticks(e,40);
    List<CustomUnit> list=menuUnits();check(list.size()==8&&value(city,"uiPanel")==1,"compact attachment count/state "+list.size());
    check(!action(city,"openCityCompact").canAfford(city,false),"duplicate compact open allowed");
    CustomUnit center=card(list,"center"),s1=slot(list,1),s2=slot(list,2),locked=slot(list,6);
    for(int i=1;i<=6;i++){CustomUnit child=slot(list,i);select(e,child,child.posX,child.posY);check(child.team==owner,"attachment owner");}
    check(!action(locked,"build_inn").isAvailable(locked)&&!available(locked,"build_farm"),"locked slot offers construction");
    check(available(s1,"build_inn")&&available(s2,"build_inn")&&available(s2,"build_farm"),"free choice unavailable");
    e.gameUI.clearSelection();
    check(renderMenu(e,list,out.resolve(mode+"_menu_compact.png"))>10000,"owner decal render blank");
    e.playerTeam=PlayerTeam.k((owner.teamId+1)%8);e.gameUI.clearSelection();
    check(e.gameUI.findUnitAtPosition(center.posX,center.posY,true)!=center,"enemy can target hidden card");
    check(renderMenu(e,list,out.resolve(mode+"_menu_enemy.png"))==0,"enemy UI decal leak");
    e.playerTeam=owner;
    clickAction(e,center,"upgrade");ticks(e,40);
    check(value(city,"pending")==1&&value(city,"districtProject")==0&&value(city,"buildCost")>0,"center reservation");
    check(!action(center,"upgrade").canAfford(center,false),"duplicate center reserve");
    clickAction(e,center,"cancel");ticks(e,40);
    check(value(city,"pending")==0&&value(city,"buildCost")==0&&value(city,"development")==initial,"center cancel");
    clickAction(e,s2,"build_inn");ticks(e,40);
    check(value(city,"pending")==1&&value(city,"districtProject")==1&&value(city,"districtPendingSlot")==2&&value(city,"districtSlot_inn")==0&&value(city,"uiRequestedSlot")==0,"inn request not assigned to chosen slot");
    check(!available(s1,"build_farm"),"simultaneous construction accepted");
    check(renderMenu(e,list,out.resolve(mode+"_menu_pending.png"))>10000,"pending render blank");
    clickAction(e,s2,"cancel");ticks(e,40);
    check(value(city,"pending")==0&&value(city,"buildCost")==0&&value(city,"districtPendingSlot")==0&&value(city,"districtProject")==0,"district cancel");
    clickAction(e,s2,"build_farm");ticks(e,40);
    check(value(city,"pending")==1&&value(city,"districtProject")==2&&value(city,"districtPendingSlot")==2,"same free slot cannot choose alternate family");
    clickAction(e,s2,"cancel");ticks(e,40);
    check(value(city,"pending")==0&&value(city,"districtPendingSlot")==0,"alternate family cancel");
    clickAction(e,s2,"close");ticks(e,40);check(menuUnits().isEmpty()&&value(city,"uiPanel")==0,"close leaked attachments");
    clickAction(e,city,"openCityWide");ticks(e,40);list=menuUnits();check(list.size()==8&&value(city,"uiPanel")==2,"wide attach count");
    check(renderMenu(e,list,out.resolve(mode+"_menu_wide.png"))>10000,"wide decal render blank");
    if(test){
      s1=slot(list,1);s2=slot(list,2);
      clickAction(e,s2,"build_inn");ticks(e,40);finishProject(e,city,faction,ctrl);
      check(value(city,"district_inn")==1&&value(city,"districtSlot_inn")==2,"inn did not complete in chosen slot");
      check(!action(s1,"build_inn").isAvailable(s1)&&!action(s2,"build_farm").isAvailable(s2),"duplicate chain or occupied slot offered");
      clickAction(e,s1,"build_farm");ticks(e,40);finishProject(e,city,faction,ctrl);
      check(value(city,"district_farm")==1&&value(city,"districtSlot_farm")==1&&value(city,"districtSlot_inn")==2,"mixed combination");
      check(renderMenu(e,list,out.resolve(mode+"_menu_combination.png"))>10000,"combination render");
      clickAction(e,s2,"upgrade_inn");ticks(e,40);
      check(value(city,"districtPendingSlot")==2&&value(city,"districtProject")==1,"upgrade moved slot");
      clickAction(e,s2,"cancel");ticks(e,40);
      clickAction(e,s2,"demolish_inn");ticks(e,40);
      check(value(city,"districtProject")==6&&value(city,"districtPendingSlot")==2,"demolition reserve");
      finishProject(e,city,faction,ctrl);
      check(value(city,"district_inn")==0&&value(city,"districtSlot_inn")==0&&value(city,"districtSlot_farm")==1,"demolition released wrong slot");
      if(initial<4)check(!available(s2,"build_workshop"),"workshop city-tier gate bypassed");
      clickAction(e,s2,"build_support");ticks(e,40);finishProject(e,city,faction,ctrl);
      check(value(city,"district_support")==1&&value(city,"districtSlot_support")==2&&value(city,"district_farm")==1,"demolished slot not reusable");
      check(renderMenu(e,list,out.resolve(mode+"_menu_reuse.png"))>10000,"reused slot render");
      System.out.println("SHARED_SLOT_TURN_PASS inn at 2, farm at 1, duplicate rejected, upgrade kept slot, demolition and agricultural support reuse through real turns");
    }
    clickAction(e,city,"closeCityPanel");ticks(e,40);check(menuUnits().isEmpty()&&value(city,"uiPanel")==0,"wide close leaked attachments");
    e.gameUI.clearSelection();e.playerTeam=PlayerTeam.k(0);
    System.out.println("DECAL_MENU_PLAYER_PASS six generic slots, locked/empty choice, exact selected reservation, cancel, owner-only render and cleanup");
  }
  static void verifyVanillaFood(List<CustomUnit> units,Path out,CustomUnit ctrl,boolean allTaxes)throws Exception{
    Map<String,int[]> rules=new HashMap<>();
    for(String line:Files.readAllLines(out.resolve("vanilla_economy_reference.tsv"))){
      String[] x=line.split("\t");int[] r=new int[7];for(int i=0;i<7;i++)r[i]=Integer.parseInt(x[i+2]);rules.put(x[0]+":"+x[1],r);
    }
    Map<String,CustomUnit> found=new HashMap<>();
    for(CustomUnit u:units)found.put(u.r().getUnitTypeDescriptionShort(),u);
    int[] farm={0,1,2,3,4,5},support={0,25,50,50,75,100};
    int[] tax={50,75,100,125,150},income={80,90,100,110,120},order={15,6,0,-6,-15};
    int n=0,exemptCount=0;Set<Integer> taxesSeen=new HashSet<>();
    int[] rawSilk=new int[8],rawSpice=new int[8],modSilk=new int[8],modSpice=new int[8];
    StringBuilder csv=new StringBuilder("site,level,tax,exempt,foodProduced,foodConsumed,silk,spice\n");
    for(String line:Files.readAllLines(out.resolve("sandbox8_construction.tsv"))){
      String[] x=line.split("\t");CustomUnit u=found.get("tw3k_campaign_"+x[0]);check(u!=null,"missing "+x[0]);
      int level=(int)value(u,"development"),f=(int)value(u,"snap_farm"),s=(int)value(u,"snap_support");
      int taxLevel=(int)value(u,"appliedTaxLevel")-1;boolean exempt=value(u,"taxExempt")==1;
      check(taxLevel>=0&&taxLevel<5,"bad tax level"); taxesSeen.add(taxLevel); if(exempt)exemptCount++;
      int[] r=rules.get(x[1]+":"+level);check(r!=null,"missing source profile "+x[1]+":"+level);
      int expected=exempt?0:((r[0]+(x[1].equals("city")?farm[f]:0))*(tax[taxLevel]+support[s])+r[1]*(100+support[s]))/100;
      check(value(u,"foodProduced")==expected,"source food "+x[0]+" actual "+value(u,"foodProduced")+" expected "+expected);
      check(value(u,"foodConsumed")==r[2],"source city consumption "+x[0]+" actual "+value(u,"foodConsumed")+" expected "+r[2]);
      check(value(u,"taxPercent")== (exempt?0:income[taxLevel])&&value(u,"farmPercent")== (exempt?0:tax[taxLevel])&&value(u,"taxOrderEffect")== (exempt?25:order[taxLevel]),"tax table "+x[0]);
      int silk=exempt?0:r[3]*income[taxLevel]/100, spice=exempt?0:r[4]*income[taxLevel]/100;
      check(value(u,"tradeSilk")==silk&&value(u,"tradeSpice")==spice,"luxury income base "+x[0]);
      check(value(u,"tradeSilkMod")==r[5]&&value(u,"tradeSpiceMod")==r[6],"luxury modifier "+x[0]);
      int team=u.team.teamId;check(team>=0&&team<8,"unexpected economic owner");
      rawSilk[team]+=silk;rawSpice[team]+=spice;modSilk[team]+=r[5];modSpice[team]+=r[6];
      csv.append(x[0]+","+level+","+(taxLevel+1)+","+exempt+","+value(u,"foodProduced")+","+value(u,"foodConsumed")+","+value(u,"tradeSilk")+","+value(u,"tradeSpice")+"\n");
      n++;
    }
    check(n==192,"food source count");
    for(CustomUnit u:units)if(u.r().getUnitTypeDescriptionShort().startsWith("tw3k_campaign_faction_")){
      int t=u.team.teamId;int expected=(rawSilk[t]*(100+modSilk[t])+rawSpice[t]*(100+modSpice[t]))/1000;
      check(value(u,"tradeSilkRaw")==rawSilk[t]&&value(u,"tradeSpiceRaw")==rawSpice[t]&&value(u,"tradeSilkPercent")==modSilk[t]&&value(u,"tradeSpicePercent")==modSpice[t],"luxury source aggregation team "+t);
      check(value(u,"tradeBonus")==expected,"separate faction silk/spice income team "+t);
    }
    if(allTaxes)check(taxesSeen.size()==5&&exemptCount>0,"not all five tax policies plus exemption exercised: "+taxesSeen+" exempt "+exemptCount);
    Files.writeString(out.resolve("vanilla_economy_turn_"+(int)value(ctrl,"turn")+".csv"),csv.toString());
    System.out.println("VANILLA_SOURCE_FOOD_PASS "+n+" sites at turn "+value(ctrl,"turn")+" taxes="+taxesSeen+" exempt="+exemptCount);
  }
  static double normalCorruption(int n){return Math.min(80,Math.max(0,n<=15?n-5:n<=45?2*n-20:n<=50?n+25:n/2.0+50));}
  static void verifyVanillaGDP(List<CustomUnit> units,Path out,CustomUnit ctrl)throws Exception{
    Map<String,int[]> rules=new HashMap<>();Map<String,CustomUnit> found=new HashMap<>();
    for(String line:Files.readAllLines(out.resolve("vanilla_gdp_reference.tsv"))){
      String[] x=line.split("\\t");int[] r=new int[5];for(int i=0;i<5;i++)r[i]=Integer.parseInt(x[i+2]);rules.put(x[0]+":"+x[1],r);
    }
    for(CustomUnit u:units)found.put(u.r().getUnitTypeDescriptionShort(),u);
    int[] count=new int[8];List<String> sites=Files.readAllLines(out.resolve("sandbox8_construction.tsv"));
    for(String line:sites){String[] x=line.split("\\t");count[found.get("tw3k_campaign_"+x[0]).team.teamId]++;}
    int[] farm={0,70,90,110,130,150},inn={0,100,120,140,160,200},support={0,10,25,50,75,100},admin={0,10,15,20,25,30},wi={0,5,10,15,20,25},wc={0,25,50,75,100,125},ic={0,10,25,50,75,100},wu={0,0,10,10,10,20},su={0,10,10,10,20,20},au={0,0,10,10,10,10};
    StringBuilder csv=new StringBuilder("site,team,development,cityLevel,tax,agriculture,industry,commerce,corruption,upkeep,netIncome\n");
    int n=0;
    for(String line:sites){String[] x=line.split("\\t");CustomUnit u=found.get("tw3k_campaign_"+x[0]);boolean city=x[1].equals("city");
      int lev=(int)value(u,"development"),cl=(int)value(u,"snap_cityLevel"),f=(int)value(u,"snap_farm"),i=(int)value(u,"snap_inn"),s=(int)value(u,"snap_support"),w=(int)value(u,"snap_workshop"),a=(int)value(u,"snap_admin"),tax=(int)value(u,"taxPercent"),work=(int)value(u,"workforce");
      int[] r=rules.get(x[1]+":"+lev);int cmod=rules.get("city:"+cl)[3];
      int ag=(int)((long)(r[0]+(city?farm[f]:0))*work*tax*(100+support[s]+admin[a])/100000000L);
      int ind=r[1]*tax*(100+wi[w]+admin[a])/100000, com=(r[2]+(city?inn[i]:0))*tax*(100+ic[i]+wc[w]+admin[a]+cmod)/100000;
      int upkeep=(r[4]+(city?wu[w]+su[s]+au[a]:0))/10,cor=(int)((ag+ind+com)*normalCorruption(count[u.team.teamId])/100);
      check(value(u,"agriculture")==ag&&value(u,"industry")==ind&&value(u,"commerce")==com,"source GDP "+x[0]+" expected "+ag+"/"+ind+"/"+com+" got "+value(u,"agriculture")+"/"+value(u,"industry")+"/"+value(u,"commerce"));
      check(value(u,"upkeep")==upkeep&&value(u,"corruption")==cor&&value(u,"netIncome")==ag+ind+com-cor-upkeep,"GDP net "+x[0]+" expected "+cor+"/"+upkeep+" actual "+value(u,"corruption")+"/"+value(u,"upkeep"));
      csv.append(x[0]+","+u.team.teamId+","+lev+","+cl+","+tax+","+ag+","+ind+","+com+","+cor+","+upkeep+","+(ag+ind+com-cor-upkeep)+"\n");n++;
    }
    check(n==192,"GDP sites");
    for(CustomUnit u:units)if(u.r().getUnitTypeDescriptionShort().startsWith("tw3k_campaign_faction_"))check(value(u,"tradeCorruption")==(int)(value(u,"tradeBonus")*normalCorruption(count[u.team.teamId])/100),"luxury corruption");
    Files.writeString(out.resolve("vanilla_gdp_turn_"+(int)value(ctrl,"turn")+".csv"),csv.toString());
    System.out.println("VANILLA_SOURCE_GDP_PASS "+n+" sites at turn "+value(ctrl,"turn"));
  }
  static double[] treasurySnapshot(List<CustomUnit> units){
    var resource=com.corrodinggames.rts.game.units.custom.condition.resources.Resource.b("g_tw3k_treasury");check(resource!=null,"treasury resource missing");
    double[] values=new double[8];int n=0;
    for(CustomUnit u:units)if(u.r().getUnitTypeDescriptionShort().startsWith("tw3k_campaign_faction_")){values[u.team.teamId]=resource.a(u);n++;}
    check(n==8,"treasury faction count");return values;
  }
  static void verifyTreasury(List<CustomUnit> units,Path out,CustomUnit ctrl,double[] before)throws Exception{
    double[] after=treasurySnapshot(units),settlement=new double[8];
    Map<String,CustomUnit> found=new HashMap<>();for(CustomUnit u:units)found.put(u.r().getUnitTypeDescriptionShort(),u);
    for(String line:Files.readAllLines(out.resolve("sandbox8_construction.tsv"))){CustomUnit u=found.get("tw3k_campaign_"+line.split("\\t")[0]);check(u!=null,"ledger site");settlement[u.team.teamId]+=value(u,"netIncome");}
    StringBuilder csv=new StringBuilder("team,opening,settlement,trade,background,staff,closing\n");
    for(CustomUnit u:units)if(u.r().getUnitTypeDescriptionShort().startsWith("tw3k_campaign_faction_")){
      int t=u.team.teamId;double trade=value(u,"tradeIncome"),staff=value(u,"staffExpense"),expected=before[t]+settlement[t]+trade+200-staff;
      check(Math.abs(after[t]-expected)<0.001,"treasury ledger team "+t+" expected "+expected+" got "+after[t]);
      csv.append(t+","+before[t]+","+settlement[t]+","+trade+",200,"+staff+","+after[t]+"\n");
    }
    Files.writeString(out.resolve("vanilla_treasury_turn_"+(int)value(ctrl,"turn")+".csv"),csv.toString());
    System.out.println("VANILLA_TREASURY_PASS all eight factions, native treasury at turn "+value(ctrl,"turn"));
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
        menuRegression(e,units,out,test,faction,ctrl);
        if(test){
          verifyVanillaFood(units,out,ctrl,false);
          verifyVanillaGDP(units,out,ctrl);
          clickAction(e,faction,"sandboxMax");ticks(e,180);
          int maxed=0;for(String l:Files.readAllLines(out.resolve("sandbox8_construction.tsv"))){
            String[] x=l.split("\t");CustomUnit u=found.get("tw3k_campaign_"+x[0]);check(u!=null,"missing "+x[0]);
            check(value(u,"development")==Integer.parseInt(x[3]),"max tier "+x[0]+" got "+value(u,"development"));
            if(x[1].equals("city"))for(String k:List.of("inn","farm","workshop","support","admin"))check(value(u,"district_"+k)==5,"max district "+x[0]+" "+k);
            maxed++;
          }
          check(maxed==192,"max count");check(!action(faction,"sandboxMax").canAfford(faction,false),"max request repeatable");
          int startTurn=(int)value(ctrl,"turn");
          String[] taxes={"taxMinimal","taxLow","taxNormal","taxHigh","taxExtortionate"};
          for(CustomUnit u:units){if(!u.r().getUnitTypeDescriptionShort().startsWith("tw3k_campaign_faction_"))continue;
            e.playerTeam=u.team;String key=taxes[u.team.teamId%5]; if(available(u,key)){clickAction(e,u,key);ticks(e,8);}
            check(value(u,"taxLevel")==u.team.teamId%5+1,"failed to set tax "+u.team.teamId);
          }
          CustomUnit exemptCity=units.stream().filter(u->u.r().getUnitTypeDescriptionShort().endsWith("_capital")&&available(u,"toggleTaxExempt")).findFirst().orElseThrow();
          e.playerTeam=exemptCity.team;clickAction(e,exemptCity,"toggleTaxExempt");ticks(e,8);
          check(value(exemptCity,"taxExempt")==1,"tax exemption not set");
          e.playerTeam=faction.team;
          for(int turn=startTurn+1;turn<=startTurn+2;turn++){
            double[] before=treasurySnapshot(units);
            clickAction(e,faction,"sandboxNextTurn");ticks(e,480);
            check(value(ctrl,"turn")==turn&&value(ctrl,"phase")==0,"UI advance turn "+turn+" actual "+value(ctrl,"turn")+"/"+value(ctrl,"phase"));
            verifyVanillaFood(units,out,ctrl,true);
            verifyVanillaGDP(units,out,ctrl);
            verifyTreasury(units,out,ctrl,before);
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
