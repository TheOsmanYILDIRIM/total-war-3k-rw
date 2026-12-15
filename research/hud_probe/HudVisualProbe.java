import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.gameFramework.GameEngine;
import io.github.rwx.DesktopMain;
import io.github.rwx.geometry.PointF;
import io.github.rwx.headless.HeadlessGameSession;
import io.github.rwx.render.SkiaGraphicsEngine;
import io.github.rwx.session.GameSession;
import kotlin.Unit;
import kotlin.jvm.JvmClassMappingKt;
import org.koin.core.context.GlobalContext;
import org.jetbrains.skia.*;
import java.nio.file.Path;
import java.nio.file.Files;
import java.lang.reflect.*;

public final class HudVisualProbe {
    static Path output;
    static void check(boolean ok, String why) { if (!ok) throw new IllegalStateException(why); }
    static Object companionCall(Class<?> c, String name, Class<?>[] types, Object... args) throws Exception {
        try { return c.getMethod(name, types).invoke(null, args); }
        catch (NoSuchMethodException e) {
            Object co = c.getField("Companion").get(null);
            return co.getClass().getMethod(name,types).invoke(co,args);
        }
    }
    static HeadlessGameSession session() throws Exception {
        Object koin=GlobalContext.INSTANCE.get();
        for (Method m:koin.getClass().getMethods()) {
            if (m.getName().equals("get") && m.getParameterCount()==3 &&
                m.getParameterTypes()[0].getName().equals("kotlin.reflect.KClass"))
                return (HeadlessGameSession)m.invoke(koin,JvmClassMappingKt.getKotlinClass(GameSession.class),null,null);
        }
        throw new IllegalStateException("Koin get(KClass, qualifier, parameters) not found");
    }
    static void capture(GameEngine e, CustomUnit u, String label, float vx, float vy, float zoom, boolean selected, boolean own) throws Exception {
        e.zoom=zoom; e.setViewpoint(vx,vy);
        e.playerTeam=own?u.team:PlayerTeam.TEAM_UNKNOWN;
        u.isSelected=selected;
        SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
        try(Surface s=(Surface)companionCall(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},640,480)) {
            s.getCanvas().clear(0xff202020);
            g.render(s.getCanvas(),640,480,graphics -> {
                e.applyZoomTransform();
                for(Object hook:u.unitConfig.onDestroyListeners.a())
                    if(hook instanceof CustomUnitDecalRenderer r) r.f(u,0f);
                e.restoreZoomTransform();
                return Unit.INSTANCE;
            });
            try(Image img=s.makeImageSnapshot()) {
                try(Data data=img.encodeToData(EncodedImageFormat.PNG,100,0)) {
                    check(data!=null,"PNG encoding failed");
                    Files.write(output.resolve(label+".png"),data.getBytes());
                }
            }
        }
        System.out.println("Captured "+label+" at camera "+vx+","+vy+" zoom "+zoom+" selected "+selected+" own "+own);
    }
    static void nativeHud(GameEngine e, String label, float x, float y, float zoom, boolean actions) throws Exception {
        e.zoom=zoom; e.setViewpoint(x,y);
        SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
        Method commands=e.gameUI.interfaceRenderer.getClass().getDeclaredMethod("drawUnitCommands",float.class);
        commands.setAccessible(true);
        try(Surface s=(Surface)companionCall(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},640,480)) {
            s.getCanvas().clear(0xff202020);
            g.render(s.getCanvas(),640,480,graphics -> {
                e.gameUI.processTouchInput(0f);
                if(actions) try {commands.invoke(e.gameUI.interfaceRenderer,0f);} catch(Exception ex) {throw new RuntimeException(ex);}
                return Unit.INSTANCE;
            });
            try(Image img=s.makeImageSnapshot(); Data data=img.encodeToData(EncodedImageFormat.PNG,100,0)) {
                check(data!=null,"PNG encoding failed");
                Files.write(output.resolve(label+".png"),data.getBytes());
            }
        }
        System.out.println("Captured "+label+" native HUD");
    }
    static void runNativeHud(GameEngine e) throws Exception {
        CustomUnitConfig cfg=CustomUnitConfig.findConfigByName("tw3k_fixed_hud_probe");
        check(cfg!=null,"fixed HUD config missing");
        CustomUnit u=(CustomUnit)cfg.createCustomUnit(true);
        PlayerTeam team=new GameTeam(0,false);
        e.playerTeam=team;u.team=team;u.posX=240;u.posY=200;u.posZ=0;
        var seed=cfg.findCustomActionByDisplayName("seed");
        check(seed!=null && u.a(seed,null,null,0,0),"native HUD seed action failed");
        e.gameUI.clearSelection();
        nativeHud(e,"11_hud_unselected",0,0,1,false);
        nativeHud(e,"12_hud_pan_zoom",80,50,0.5f,false);
        check(e.gameUI.selectUnit(u),"controller selection failed");
        nativeHud(e,"13_hud_commands",0,0,1,true);
        var advance=cfg.findCustomActionByDisplayName("advance");
        check(advance!=null && u.a(advance,null,null,0,0),"native HUD advance action failed");
        nativeHud(e,"14_hud_advanced",0,0,1,true);
    }
    public static void main(String[] args) throws Exception {
        output=Path.of(args[0]);Files.createDirectories(output);
        Thread boot=new Thread(() -> DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}),"rwx-boot");
        boot.setDaemon(true);boot.start();
        try {
            HeadlessGameSession ss=null; long until=System.nanoTime()+120_000_000_000L;
            while(System.nanoTime()<until) {
                try { ss=session(); if(ss.getTick() > 0 || (GameEngine.getInstance()!=null && GameEngine.getInstance().gameUI!=null && GameEngine.getInstance().modManager!=null)) break; } catch(Exception ignored) {}
                Thread.sleep(500);
            }
            check(ss!=null,"Session not created");
            Field f=GameSession.class.getDeclaredField("gameLock");f.setAccessible(true);
            synchronized(f.get(ss)) {
                GameEngine e=GameEngine.getInstance();
                check(e!=null && e.modManager!=null && e.gameUI!=null,"Engine not initialized");
                var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("HUD Visual Probe")).findFirst().orElseThrow(()->new IllegalStateException("Probe mod not discovered"));
                mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);
                check(mod.firstError==null,"Mod load error: "+mod.firstError);
                CustomUnitConfig cfg=CustomUnitConfig.findConfigByName("tw3k_hud_visual_probe");
                check(cfg!=null,"Probe config not loaded");
                CustomUnit u=(CustomUnit)cfg.createCustomUnit(true);
                u.team=PlayerTeam.TEAM_ALL;u.posX=240;u.posY=200;u.posZ=0;u.rotationSpeed=0;
                capture(e,u,"01_base",0,0,1,false,true);
                capture(e,u,"02_pan",100,60,1,false,true);
                capture(e,u,"03_zoom",0,0,0.5f,false,true);
                capture(e,u,"04_selected",0,0,1,true,true);
                var open=cfg.findCustomActionByDisplayName("openConstruction");
                if(open==null) open=cfg.findCustomActionByDisplayName("action_openConstruction");
                check(open!=null,"Open construction action absent");
                check(u.a(open,null,null,0,0),"Open construction action failed");
                capture(e,u,"07_construction",0,0,1,true,true);
                var reserve=cfg.findCustomActionByDisplayName("reserve");
                if(reserve==null) reserve=cfg.findCustomActionByDisplayName("action_reserve");
                check(reserve!=null,"Reserve action absent");
                check(u.a(reserve,new PointF(400,380),null,0,0),"Outside action dispatch failed");
                capture(e,u,"10_miss",0,0,1,true,true);
                check(u.a(reserve,new PointF(300,319),null,0,0),"Inside action dispatch failed");
                capture(e,u,"08_reserved",0,0,1,true,true);
                capture(e,u,"09_closed",0,0,1,false,true);
                capture(e,u,"05_other_team",0,0,1,false,false);
                // Move the source unit, not the camera.
                u.posX=300;u.posY=240;
                capture(e,u,"06_moved",0,0,1,false,true);
                runNativeHud(e);
                // Load the independent mobile diagnostic after the prior fixed-layout regression.
                var mobile=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("HUD Mobile Diagnostic V2")).findFirst().orElseThrow();
                mobile.disabled=false;mod.disabled=true;
                e.modManager.saveModSelection();e.modManager.applyMods(false,false);
                check(mobile.firstError==null,"Mobile diagnostic load error: "+mobile.firstError);
                var mobileCfg=CustomUnitConfig.findConfigByName("tw3k_mobile_hud_diagnostic");
                check(mobileCfg!=null,"Mobile diagnostic unit not loaded");
                var council=(CustomUnit)mobileCfg.createCustomUnit(true);
                var mobileTeam=new GameTeam(0,false);e.playerTeam=mobileTeam;council.team=mobileTeam;council.posX=240;council.posY=200;
                var reset=mobileCfg.findCustomActionByDisplayName("reset");
                check(reset!=null && council.a(reset,null,null,0,0),"Mobile resource reset failed");
                e.gameUI.clearSelection();
                nativeHud(e,"15_mobile_hud_unselected",0,0,1,false);
                check(e.gameUI.selectUnit(council),"Mobile diagnostic council selection failed");
                nativeHud(e,"16_mobile_hud_selected",0,0,1,true);
            }
            System.exit(0);
        } catch(Throwable err) {err.printStackTrace();System.exit(1);}
    }
}
