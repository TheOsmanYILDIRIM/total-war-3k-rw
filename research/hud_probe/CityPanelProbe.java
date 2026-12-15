import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.units.BaseUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig;
import com.corrodinggames.rts.game.units.custom.CustomUnitCondition;
import com.corrodinggames.rts.game.units.custom.logicBooleans.VariableScope;
import com.corrodinggames.rts.game.units.custom.logicBooleans.LogicBooleanLoader;
import com.corrodinggames.rts.game.units.custom.hooks.AttachmentManagerHook;
import com.corrodinggames.rts.game.units.custom.hooks.AttachmentSlotDefinition;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.gameFramework.GameEngine;
import io.github.rwx.DesktopMain;
import io.github.rwx.headless.HeadlessGameSession;
import io.github.rwx.session.GameSession;
import io.github.rwx.render.SkiaGraphicsEngine;
import kotlin.Unit;
import org.jetbrains.skia.*;
import java.nio.file.Path;
import java.nio.file.Files;
import java.lang.reflect.Field;
import java.util.*;

public final class CityPanelProbe {
    static void check(boolean ok,String why){AttachmentProbe.check(ok,why);}
    static void expect(CustomUnit u,String k,float v){float n=LogicBooleanLoader.parseNumberBlock(u.unitConfig,"memory."+k).readNumber(u);check(n==v,k+" expected "+v+" got "+n);}
    static void seed(CustomUnit u,String k,double v){if(u.unitVariables==null)u.unitVariables=new VariableScope();u.unitVariables.setDataRaw(VariableScope.VariableName.get(k.toLowerCase()),new VariableScope.VariableDataNumber(v));}
    static CustomUnit make(String name,PlayerTeam team,float x,float y){
        var cfg=CustomUnitConfig.findConfigByName(name);check(cfg!=null,"missing "+name);
        var u=(CustomUnit)cfg.createCustomUnit(false);u.setUnitTeam(team);u.posX=x;u.posY=y;u.posZ=0;u.rotationSpeed=-90;
        return u;
    }
    static void action(CustomUnit u,String name) {
        var a=u.unitConfig.findCustomActionByDisplayName(name);
        check(a!=null,"missing action "+name);
        check(u.a(a,null,null,0,0),"dispatch failed "+name);
        CustomUnit.a(0f,0);
    }
    static void triggers(CustomUnit u) throws Exception {
        for(String key:new String[]{"autoTriggerConditionsEveryFrame","autoTriggerConditionsEvery4Frames","autoTriggerConditionsEvery8Frames"}){
            Field f=CustomUnitConfig.class.getDeclaredField(key);f.setAccessible(true);
            var arr=(CustomUnitCondition[])f.get(u.unitConfig);
            if(arr!=null)u.a(0f,arr);
        }
        CustomUnit.a(0f,0);
    }
    static Map<String,CustomUnit> children(CustomUnit u){
        Map<String,CustomUnit> out=new LinkedHashMap<>();
        for(Object o:u.unitConfig.attachmentSlotDefinitions.a())if(o instanceof AttachmentSlotDefinition s){
            var child=AttachmentManagerHook.a(u,s);
            if(child instanceof CustomUnit c&&!c.isDead&&!c.isDestroyed)out.put(s.b(),c);
        }
        return out;
    }
    static void hit(GameEngine e,CustomUnit city,String layout,String key,float x,float y) {
        var child=children(city).get(layout+"_"+key);
        check(child!=null,"missing card "+key);
        check(Math.abs(child.posX-x)<0.1&&Math.abs(child.posY-y)<0.1,"bad card position "+key+" "+child.posX+","+child.posY);
        var found=e.gameUI.findUnitAtPosition(x,y,true);
        check(found==child,"hit wrong card "+key);
        e.gameUI.handleUnitSelectionClick(found);
        check(child.isSelected,"not selected "+key);
        for(var c:children(city).values())if(c!=child)check(!c.isSelected,"another card still selected");
    }
    static void image(GameEngine e,CustomUnit city,String name,int w,int h,float zoom,float camX,float camY)throws Exception {
        e.zoom=zoom;e.setViewpoint(camX,camY);
        var g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
        try(Surface s=(Surface)AttachmentProbe.companionCall(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},w,h)){
            s.getCanvas().clear(0xff202020);
            g.render(s.getCanvas(),w,h,graphics->{
                e.applyZoomTransform();
                for(Object hook:city.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r){r.e(city,0f);r.c(city,0f);r.f(city,0f);}
                for(var u:children(city).values())for(Object hook:u.unitConfig.onDestroyListeners.a())if(hook instanceof CustomUnitDecalRenderer r)r.f(u,0f);
                e.restoreZoomTransform();return Unit.INSTANCE;
            });
            try(Image im=s.makeImageSnapshot();Data d=im.encodeToData(EncodedImageFormat.PNG,100,0)){check(d!=null,"PNG encode");Files.write(AttachmentProbe.output.resolve(name+".png"),d.getBytes());}
        }
    }
    public static void main(String[] args)throws Exception{
        AttachmentProbe.output=Path.of(args[0]);Files.createDirectories(AttachmentProbe.output);
        Thread boot=new Thread(()->DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}),"rwx-boot");boot.setDaemon(true);boot.start();
        try {
            HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
            while(System.nanoTime()<until){try{ss=AttachmentProbe.session();if(ss.getTick()>0||(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null))break;}catch(Exception ignored){}Thread.sleep(500);}
            check(ss!=null,"session unavailable");
            Field lock=GameSession.class.getDeclaredField("gameLock");lock.setAccessible(true);
            synchronized(lock.get(ss)){
                GameEngine e=GameEngine.getInstance();
                var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K City UI Candidate")).findFirst().orElseThrow();
                mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);
                check(mod.firstError==null,"City UI import: "+mod.firstError);
                PlayerTeam team=new GameTeam(0,false);e.playerTeam=team;
                var c=make("tw3k_campaign_3k_main_chenjun_capital",team,240,140);
                var ctrl=make("tw3k_campaign_controller",PlayerTeam.TEAM_ALL,30,30);
                var faction=make("tw3k_campaign_faction",team,35,35);
                // Only fixture setup bypasses map spawn/bind. Subsequent transitions use actual INI action/message and condition evaluators.
                // RWX UnitReference.Memory1/2UnitReference read unitTarget2/3 respectively.
                c.unitTarget2=ctrl;c.unitTarget3=faction;
                check(LogicBooleanLoader.parseBooleanBlock(c.unitConfig,"self.customTarget1 != nullUnit and self.customTarget2 != nullUnit",true).read(c),"fixture references not bound");
                seed(c,"initialized",1);seed(c,"treasury",100);seed(c,"population",1000);seed(c,"food",20);
                expect(c,"uiOpen",0);check(children(c).isEmpty(),"closed city allocated children");
                e.zoom=1;e.setViewpoint(0,0);e.gameUI.clearSelection();
                action(c,"opencompact");AttachmentManagerHook.a.b(c,0f);expect(c,"uiOpen",1);check(children(c).size()==4,"compact count");
                action(c,"opencompact");check(children(c).size()==4,"duplicate open");
                hit(e,c,"compact","center",198,216);hit(e,c,"compact","farm",282,216);
                var farm=children(c).get("compact_farm");
                action(farm,"reserve");expect(c,"pending",1);expect(c,"pendingKind",2);expect(c,"pendingRevision",1);expect(c,"treasury",90);expect(c,"farmLevel",0);
                image(e,c,"city_compact_reserved",360,640,1,64,0);
                action(children(c).get("compact_market"),"reserve");expect(c,"pendingKind",2);expect(c,"treasury",90);
                action(farm,"cancel");expect(c,"pending",0);expect(c,"pendingKind",0);expect(c,"treasury",100);
                seed(faction,"ready",1);action(farm,"reserve");expect(c,"pending",0);expect(c,"treasury",100);
                seed(faction,"ready",0);action(farm,"reserve");expect(c,"pendingKind",2);
                seed(ctrl,"phase",1);seed(faction,"ready",1);seed(faction,"readyRevision",1);
                triggers(c);expect(c,"farmLevel",1);expect(c,"centerLevel",0);expect(c,"marketLevel",0);expect(c,"applied",1);expect(c,"pending",0);expect(c,"treasury",97);expect(c,"population",1010);expect(c,"food",22);
                triggers(c);expect(c,"applied",1);expect(c,"farmLevel",1);
                action(farm,"close");AttachmentManagerHook.a.b(c,0f);expect(c,"uiOpen",0);check(children(c).isEmpty(),"close leaked cards");
                e.zoom=1;e.setViewpoint(0,0);check(e.gameUI.findUnitAtPosition(282,216,true)==null,"closed card remained selectable");
                seed(ctrl,"phase",0);seed(ctrl,"turn",1);seed(faction,"ready",0);
                action(c,"openwide");AttachmentManagerHook.a.b(c,0f);expect(c,"uiOpen",2);check(children(c).size()==4,"wide count");
                hit(e,c,"wide","market",282,216);hit(e,c,"wide","barracks",366,216);
                image(e,c,"city_wide",640,360,1,0,0);
                action(children(c).get("wide_barracks"),"reserve");expect(c,"pendingKind",4);expect(c,"treasury",87);
                action(c,"closePanel");AttachmentManagerHook.a.b(c,0f);expect(c,"uiOpen",0);check(children(c).isEmpty(),"parent close leaked");
                expect(c,"pendingKind",4);expect(c,"treasury",87);
                action(c,"cancelUpgrade");expect(c,"treasury",97);expect(c,"pendingKind",0);
                System.out.println("CITY_UI_CANDIDATE_PASS");
            }
            System.exit(0);
        }catch(Throwable e){e.printStackTrace();System.exit(1);}
    }
}
