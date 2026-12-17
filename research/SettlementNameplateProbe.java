import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.map.TileMap;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig;
import com.corrodinggames.rts.game.units.custom.logicBooleans.VariableScope;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.gameFramework.GameEngine;
import io.github.rwx.DesktopMain;
import io.github.rwx.headless.HeadlessGameSession;
import io.github.rwx.session.GameSession;
import io.github.rwx.render.SkiaGraphicsEngine;
import kotlin.Unit;
import kotlin.jvm.JvmClassMappingKt;
import org.koin.core.context.GlobalContext;
import org.jetbrains.skia.*;
import java.nio.file.Path;
import java.nio.file.Files;
import java.lang.reflect.*;

public final class SettlementNameplateProbe {
  static Path output;
  static void check(boolean b,String s){if(!b)throw new IllegalStateException(s);}
  static HeadlessGameSession session() throws Exception {
    Object k=GlobalContext.INSTANCE.get();
    for(Method m:k.getClass().getMethods())if(m.getName().equals("get")&&m.getParameterCount()==3&&m.getParameterTypes()[0].getName().equals("kotlin.reflect.KClass"))
      return (HeadlessGameSession)m.invoke(k,JvmClassMappingKt.getKotlinClass(GameSession.class),null,null);
    throw new IllegalStateException("session not found");
  }
  static Object call(Class<?> c,String n,Class<?>[] types,Object... a)throws Exception{
    try{return c.getMethod(n,types).invoke(null,a);}catch(NoSuchMethodException e){
      Object co=c.getField("Companion").get(null);return co.getClass().getMethod(n,types).invoke(co,a);
    }
  }
  static void seed(CustomUnit u,String k,double v){
    if(u.unitVariables==null)u.unitVariables=new VariableScope();
    u.unitVariables.setDataRaw(VariableScope.VariableName.get(k),new VariableScope.VariableDataNumber(v));
  }
  static CustomUnit makeBare(String name,PlayerTeam t,float x,float y){
    var cfg=CustomUnitConfig.findConfigByName(name);check(cfg!=null,"missing "+name);
    CustomUnit u=(CustomUnit)cfg.createCustomUnit(false);u.setUnitTeam(t);u.posX=x;u.posY=y;u.posZ=0;u.rotationSpeed=-90;return u;
  }
  static CustomUnit make(String name,PlayerTeam t,float x,float y){
    CustomUnit u=makeBare(name,t,x,y);
    seed(u,"initialized",1);seed(u,"population",1000);seed(u,"food",20);seed(u,"treasury",100);return u;
  }
  static void image(GameEngine e,CustomUnit c,String name)throws Exception{
    e.zoom=1;e.setViewpoint(0,0);
    SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
    try(Surface s=(Surface)call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},360,300)){
      s.getCanvas().clear(0xff202020);
      g.render(s.getCanvas(),360,300,graphics->{
        e.applyZoomTransform();
        for(Object hook:c.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r){r.e(c,0f);r.c(c,0f);r.f(c,0f);}
        e.restoreZoomTransform();return Unit.INSTANCE;
      });
      try(Image img=s.makeImageSnapshot();Data d=img.encodeToData(EncodedImageFormat.PNG,100,0)){check(d!=null,"PNG");Files.write(output.resolve(name+".png"),d.getBytes());}
    }
  }
  static void terrainImage(GameEngine e,CustomUnit c,String name)throws Exception{
    e.zoom=1;e.setViewpoint(0,0);
    SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
    try(Surface s=(Surface)call(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},700,620)){
      s.getCanvas().clear(0xff202020);
      g.render(s.getCanvas(),700,620,graphics->{
        e.tileMap.groundLayer.renderLayerRegion(graphics,0f,0f,0f,0f,700f,620f,1f,1f,false,false,false);
        e.applyZoomTransform();
        if(c!=null) for(Object hook:c.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r){r.e(c,0f);r.c(c,0f);r.f(c,0f);}
        e.restoreZoomTransform();return Unit.INSTANCE;
      });
      try(Image img=s.makeImageSnapshot();Data d=img.encodeToData(EncodedImageFormat.PNG,100,0)){check(d!=null,"PNG");Files.write(output.resolve(name+".png"),d.getBytes());}
    }
  }
  public static void main(String[] args)throws Exception{
    output=Path.of(args[0]);Files.createDirectories(output);
    Thread boot=new Thread(()->DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}));boot.setDaemon(true);boot.start();
    try{
      HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
      while(System.nanoTime()<until){try{ss=session();if(ss.getTick()>0||(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null))break;}catch(Exception ignored){}Thread.sleep(500);}
      check(ss!=null,"session unavailable");
      Field lock=GameSession.class.getDeclaredField("gameLock");lock.setAccessible(true);
      synchronized(lock.get(ss)){
        GameEngine e=GameEngine.getInstance();
        var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K Nameplate Candidate")).findFirst().orElseThrow();
        // RWX headless explicitly returns the same texture for every team when non-Android and !PC/iOS.
        // Enable the normal renderer's eager native team-color path only for asset loading.
        e.settingsEngine.disableModLazyLoad=true;
        boolean oldPc=GameEngine.isPCOrIOSVersion;
        try {
          GameEngine.isPCOrIOSVersion=true;
          mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);
        } finally { GameEngine.isPCOrIOSVersion=oldPc; }
        check(mod.firstError==null,"nameplate import: "+mod.firstError);
        PlayerTeam a=new GameTeam(0,false),b=new GameTeam(1,false);a.assignedTeamColorIndex=0;b.assignedTeamColorIndex=1;
        check(a.getTeamColorIndex()==0&&b.getTeamColorIndex()==1,"fixture team palette");e.playerTeam=a;
        var c=make("tw3k_campaign_3k_main_chenjun_capital",a,180,100);
        c.isSelected=false;image(e,c,"compact");
        c.isSelected=true;image(e,c,"own");
        e.playerTeam=b;image(e,c,"enemy");
        c.isSelected=false;c.setUnitTeam(b);check(c.team==b&&c.team.getTeamColorIndex()==1,"capture fixture ownership");image(e,c,"capture");
        c.setUnitTeam(a);e.playerTeam=a;
        seed(c,"development",4);image(e,c,"tier4");
        seed(c,"development",8);image(e,c,"tier8");
        var county=make("tw3k_campaign_resource_city",a,180,100);image(e,county,"county");county.isSelected=true;image(e,county,"county_own");
        System.out.println("NAMEPLATE_PROBE_PASS");
        e.tileMap=new TileMap();
        try(var in=Files.newInputStream(output.resolve("han_terrain.tmx"))){e.tileMap.loadMapFromStream(in,false);}
        e.tileMap.fogEnabled=false;
        terrainImage(e,null,"han_terrain");
        var city=make("tw3k_campaign_3k_main_chenjun_capital",a,350,310);
        for(int level:new int[]{0,1,2,3,4,5,6,7,8,9,10,11}){
          seed(city,"development",level);
          terrainImage(e,city,"han_level"+level);
        }
        city.setUnitTeam(b);seed(city,"development",10);
        terrainImage(e,city,"han_capture");
        city.setUnitTeam(a);seed(city,"settlementwei",1);
        terrainImage(e,city,"han_wei");
        city.setUnitTeam(b);terrainImage(e,city,"han_wei_capture");
        city.setUnitTeam(a);seed(city,"development",9);terrainImage(e,city,"han_wei_downgrade");
        var resource=make("tw3k_campaign_resource_city",a,350,310);
        terrainImage(e,resource,"han_county");
        System.out.println("HAN_SPRITE_RENDER_PASS");
        String[] kinds={"farms","livestock","horses","fish"};
        String[] ids={"tw3k_campaign_3k_main_chenjun_resource_2","tw3k_campaign_3k_main_chenjun_resource_1","tw3k_campaign_3k_main_daijun_resource_1","tw3k_campaign_3k_main_bohai_resource_1"};
        for(int i=0;i<kinds.length;i++){
          var r=make(ids[i],a,350,310);
          for(int level:new int[]{0,1,2,3,4,5,6,10}){
            seed(r,"development",level);
            terrainImage(e,r,"resource_"+kinds[i]+"_"+level);
          }
          seed(r,"development",0);terrainImage(e,r,"resource_"+kinds[i]+"_downgrade");
          seed(r,"development",1);r.setUnitTeam(b);
          terrainImage(e,r,"resource_"+kinds[i]+"_capture");
          r.setUnitTeam(a);r.isSelected=true;
          terrainImage(e,r,"resource_"+kinds[i]+"_own");
          e.playerTeam=b;
          terrainImage(e,r,"resource_"+kinds[i]+"_enemy");
          e.playerTeam=a;r.isSelected=false;seed(r,"development",5);r.setUnitTeam(b);
          terrainImage(e,r,"resource_"+kinds[i]+"_5_capture");
          r.setUnitTeam(a);r.isSelected=true;
          terrainImage(e,r,"resource_"+kinds[i]+"_5_own");
          e.playerTeam=b;terrainImage(e,r,"resource_"+kinds[i]+"_5_enemy");
          e.playerTeam=a;r.isSelected=false;seed(r,"development",4);terrainImage(e,r,"resource_"+kinds[i]+"_5_downgrade");
        }
        System.out.println("RESOURCE_SPRITE_RENDER_PASS");
        String[] fixedKinds={"lumber","tea","spice","silk","iron","copper","jade","salt","tools","craftsmen_armour","craftsmen_weapon","craftsmen_mounts","temple"};
        String[] fixedIds={"tw3k_campaign_3k_main_chenjun_resource_3","tw3k_campaign_3k_main_changsha_resource_3","tw3k_campaign_3k_main_jianning_resource_2","tw3k_campaign_3k_main_hanzhong_resource_1","tw3k_campaign_3k_dlc06_hedong_resource_2","tw3k_campaign_3k_dlc06_jianning_resource_3","tw3k_campaign_3k_main_changan_resource_1","tw3k_campaign_3k_main_chengdu_resource_3","tw3k_campaign_3k_main_anding_resource_2","tw3k_campaign_3k_main_changsha_resource_2","tw3k_campaign_3k_main_poyang_resource_3","tw3k_campaign_3k_main_shoufang_resource_2","tw3k_campaign_3k_main_penchang_resource_1"};
        for(int i=0;i<fixedKinds.length;i++){
          var r=make(fixedIds[i],a,350,310);
          for(int level:new int[]{0,1,2,3,4,5,10}){
            seed(r,"development",level);
            terrainImage(e,r,"fixed_"+fixedKinds[i]+"_"+level);
          }
          seed(r,"development",0);terrainImage(e,r,"fixed_"+fixedKinds[i]+"_downgrade");
          r.setUnitTeam(b);terrainImage(e,r,"fixed_"+fixedKinds[i]+"_capture");
          r.setUnitTeam(a);r.isSelected=true;terrainImage(e,r,"fixed_"+fixedKinds[i]+"_own");
          e.playerTeam=b;terrainImage(e,r,"fixed_"+fixedKinds[i]+"_enemy");e.playerTeam=a;
        }
        System.out.println("FIXED_RESOURCE_RENDER_PASS");
        // Render all 18 oriented sites on their own actual V65 terrain crops, not the Chenjun proxy.
        java.util.List<Path> atlas8Maps;
        try(var files=Files.list(output)){
          atlas8Maps=files.filter(p->p.getFileName().toString().startsWith("atlas08_")&&p.getFileName().toString().endsWith(".tmx")).sorted().toList();
        }
        check(atlas8Maps.size()==18,"Atlas 8 site count");
        for(var map:atlas8Maps){
          String stem=map.getFileName().toString().replace(".tmx","");
          String id=stem.substring("atlas08_".length());
          boolean gate=id.endsWith("_pass");
          e.tileMap=new TileMap();
          try(var in=Files.newInputStream(map)){e.tileMap.loadMapFromStream(in,false);}
          e.tileMap.fogEnabled=false;
          terrainImage(e,null,stem+"_terrain");
          e.playerTeam=a;
          var site=gate?makeBare("tw3k_campaign_"+id,a,350,310):make("tw3k_campaign_"+id,a,350,310);
          terrainImage(e,site,stem+"_0");
          if(gate){
            site.setUnitTeam(b);site.isSelected=true;e.playerTeam=b;
            terrainImage(e,site,stem+"_team");e.playerTeam=a;
          }else{
            seed(site,"development",10);terrainImage(e,site,stem+"_10");
            seed(site,"development",0);site.setUnitTeam(b);terrainImage(e,site,stem+"_capture");
            site.setUnitTeam(a);site.isSelected=true;terrainImage(e,site,stem+"_own");
            e.playerTeam=b;terrainImage(e,site,stem+"_enemy");e.playerTeam=a;
          }
        }
        System.out.println("ATLAS08_SITE_RENDER_PASS");
        // Load the FULL V65 native TMX, not a hand-instantiated proxy or cropped fixture.
        var before=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<com.corrodinggames.rts.game.units.BaseUnit,Boolean>());
        for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList())before.add(u);
        var expected=new java.util.HashMap<String,String[]>();
        for(String row:Files.readAllLines(output.resolve("placement_expected.tsv"))){
          String[] p=row.split("\t");check(p.length==3,"placement TSV");check(expected.put(p[1]+","+p[2],p)==null,"duplicate coordinate");
        }
        check(expected.size()==201,"expected placement count");
        e.tileMap=new TileMap();
        try(var in=Files.newInputStream(output.resolve("Three_Kingdoms_V65_Placement_Preview.tmx"))){e.tileMap.loadMapFromStream(in,false);}
        e.tileMap.fogEnabled=false;
        var actual=new java.util.TreeMap<String,String>(); int gates=0;
        for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList()){
          if(before.contains(u))continue;
          check(u instanceof CustomUnit,"unexpected native spawn type "+u);
          CustomUnit cu=(CustomUnit)u;
          check(cu.posX==(int)cu.posX&&cu.posY==(int)cu.posY,"fractional spawn");
          String key=(int)cu.posX+","+(int)cu.posY;String[] row=expected.remove(key);
          check(row!=null,"unexpected/duplicate native spawn coordinate "+key);
          check(cu.unitConfig==CustomUnitConfig.findConfigByName(row[0]),"wrong unit at "+key);
          check(cu.team==PlayerTeam.k(-1),"nonneutral preview ownership at "+key);
          if(row[0].endsWith("_pass"))gates++;
          check(actual.put(row[0],row[0]+"\t"+key.replace(',','\t'))==null,"duplicate unit");
        }
        check(expected.isEmpty()&&actual.size()==201&&gates==9,"missing/extra native placements "+expected.keySet()+" count="+actual.size()+" gates="+gates);
        Files.write(output.resolve("placement_actual.tsv"),actual.values());
        System.out.println("V65_NATIVE_PLACEMENT_PASS "+actual.size()+" native units, "+gates+" gates, exact catalog position/config, neutral technical preview");
        // Test native faction identity in two different RW slot mappings, without territory/economy assumptions.
        PlayerTeam[] slots=new PlayerTeam[8];
        for(int i=0;i<8;i++){slots[i]=new GameTeam(i,true);slots[i].assignedTeamColorIndex=i;check(PlayerTeam.k(i)==slots[i],"team registration "+i);}
        e.playerTeam=slots[0];
        for(int variant=0;variant<2;variant++){
          var prev=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<com.corrodinggames.rts.game.units.BaseUnit,Boolean>());
          for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList())prev.add(u);
          var exp=new java.util.HashMap<String,String[]>();
          for(String row:Files.readAllLines(output.resolve("faction_identity_"+variant+".tsv"))){
            String[] p=row.split("\t");check(p.length==5,"faction TSV");check(exp.put(p[3]+","+p[4],p)==null,"duplicate faction coordinate");
          }
          e.tileMap=new TileMap();
          try(var in=Files.newInputStream(output.resolve("faction_identity_"+variant+".tmx"))){e.tileMap.loadMapFromStream(in,false);}
          var results=new java.util.TreeMap<String,String>();var foundSlots=new java.util.HashSet<Integer>();
          for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList()){
            if(prev.contains(u))continue;
            check(u instanceof CustomUnit,"unexpected faction spawn");
            CustomUnit cu=(CustomUnit)u;
            String key=(int)cu.posX+","+(int)cu.posY;String[] row=exp.remove(key);check(row!=null,"unexpected faction position "+key);
            check(cu.posX==Integer.parseInt(row[3])&&cu.posY==Integer.parseInt(row[4]),"faction coordinates");
            int slot=Integer.parseInt(row[2]);check(cu.team==slots[slot]&&foundSlots.add(slot),"incorrect/duplicate faction team");
            check(cu.unitConfig==CustomUnitConfig.findConfigByName(row[0]),"wrong faction unit");
            var tags=cu.getTags();
            var Tag=com.corrodinggames.rts.game.units.custom.AnimationTag.a("tw3k_faction,"+row[1]);
            check(tags.a(Tag),"wrong native faction tags "+tags);
            check(results.put(row[0],String.join("\t",row))==null,"duplicate faction identity");
            float oldX=cu.posX,oldY=cu.posY;cu.posX=180;cu.posY=100;
            image(e,cu,"atlas09_"+row[0]+"_"+variant);
            PlayerTeam viewer=e.playerTeam;
            e.playerTeam=slots[slot];cu.isSelected=false;
            image(e,cu,"atlas10_"+row[0]+"_"+variant+"_idle");
            cu.isSelected=true;
            image(e,cu,"atlas10_"+row[0]+"_"+variant+"_own");
            e.playerTeam=slots[(slot+1)%8];
            image(e,cu,"atlas10_"+row[0]+"_"+variant+"_enemy");
            // Probe presentation of the real faction memory without advancing the turn state machine.
            e.playerTeam=slots[slot];seed(cu,"initialized",1);seed(cu,"ready",1);
            image(e,cu,"atlas11_"+row[0]+"_"+variant+"_ready");
            e.playerTeam=slots[(slot+1)%8];
            image(e,cu,"atlas11_"+row[0]+"_"+variant+"_enemy");
            e.playerTeam=slots[slot];cu.isSelected=false;
            image(e,cu,"atlas11_"+row[0]+"_"+variant+"_idle");
            cu.isSelected=true;seed(cu,"initialized",0);
            image(e,cu,"atlas11_"+row[0]+"_"+variant+"_uninitialized");
            seed(cu,"initialized",1);seed(cu,"ready",0);
            image(e,cu,"atlas11_"+row[0]+"_"+variant+"_cleared");
            seed(cu,"initialized",0);

            cu.isSelected=false;e.playerTeam=viewer;

            cu.posX=oldX;cu.posY=oldY;

          }
          check(exp.isEmpty()&&results.size()==8&&foundSlots.size()==8,"faction map count");
          Files.write(output.resolve("faction_identity_actual_"+variant+".tsv"),results.values());
        }
        System.out.println("FACTION_NATIVE_IDENTITY_PASS 8 distinct factions, 16 native spawns, two slot permutations");
        // Full ownership candidate, real native TMX loader. No simulated turn claims.
        var prior=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<com.corrodinggames.rts.game.units.BaseUnit,Boolean>());
        for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList())prior.add(u);
        var se=new java.util.HashMap<String,String[]>();
        for(String row:Files.readAllLines(output.resolve("sandbox8_expected.tsv"))){
          String[] p=row.split("\t");check(p.length==5,"sandbox TSV");check(se.put(p[2]+","+p[3],p)==null,"sandbox expected duplicate");
        }
        check(se.size()==210,"sandbox expected count");
        e.tileMap=new TileMap();
        try(var in=Files.newInputStream(output.resolve("Three_Kingdoms_V65_Sandbox8_Candidate.tmx"))){e.tileMap.loadMapFromStream(in,false);}
        int owned=0,neutral=0,controllers=0;int[] teamCities=new int[8],teamFactions=new int[8];
        var actualScenario=new java.util.TreeMap<String,String>();
        for(var u:com.corrodinggames.rts.game.units.BaseUnit.getGlobalUnitList()){
          if(prior.contains(u))continue;
          check(u instanceof CustomUnit,"sandbox unexpected unit type");
          CustomUnit cu=(CustomUnit)u;
          String key=(int)cu.posX+","+(int)cu.posY;String[] p=se.remove(key);
          check(p!=null,"sandbox unexpected or duplicate coordinate "+key);
          check(cu.posX==Integer.parseInt(p[2])&&cu.posY==Integer.parseInt(p[3]),"sandbox position "+key);
          check(cu.unitConfig==CustomUnitConfig.findConfigByName(p[0]),"sandbox wrong config "+key);
          int slot=Integer.parseInt(p[1]);check(cu.team==(slot<0?PlayerTeam.k(-1):slots[slot]),"sandbox wrong owner "+key);
          switch(p[4]){
            case "settlement" -> {owned++;teamCities[slot]++;check(com.corrodinggames.rts.game.units.custom.AnimationTag.a(com.corrodinggames.rts.game.units.custom.AnimationTag.c("tw3k_city"),cu.getTags()),"sandbox city tag");}
            case "gate" -> neutral++;
            case "faction" -> {teamFactions[slot]++;check(com.corrodinggames.rts.game.units.custom.AnimationTag.a(com.corrodinggames.rts.game.units.custom.AnimationTag.c("tw3k_faction"),cu.getTags()),"sandbox faction tag");}
            case "controller" -> {controllers++;check(com.corrodinggames.rts.game.units.custom.AnimationTag.a(com.corrodinggames.rts.game.units.custom.AnimationTag.c("tw3k_controller"),cu.getTags()),"sandbox controller tag");}
            default -> throw new IllegalStateException("bad sandbox type");
          }
          actualScenario.put(key,String.join("\t",p));
        }
        check(se.isEmpty()&&actualScenario.size()==210&&owned==192&&neutral==9&&controllers==1,"sandbox counts");
        for(int slot=0;slot<8;slot++)check(teamFactions[slot]==1&&teamCities[slot]>0,"sandbox slot topology "+slot);
        Files.write(output.resolve("sandbox8_actual.tsv"),actualScenario.values());
        System.out.println("SANDBOX8_NATIVE_OWNERSHIP_PASS 210 objects, 192 owned settlements, 9 neutral gates, 8 factions, 1 controller");



      }
      System.exit(0);
    }catch(Throwable t){t.printStackTrace();System.exit(1);}
  }
}
