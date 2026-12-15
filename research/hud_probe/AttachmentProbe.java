import com.corrodinggames.rts.game.PlayerTeam;
import com.corrodinggames.rts.game.GameTeam;
import com.corrodinggames.rts.game.units.custom.CustomUnit;
import com.corrodinggames.rts.game.units.custom.CustomUnitConfig;
import com.corrodinggames.rts.game.units.custom.hooks.CustomUnitDecalRenderer;
import com.corrodinggames.rts.game.units.custom.hooks.AttachmentManagerHook;
import com.corrodinggames.rts.game.units.custom.hooks.AttachmentSlotDefinition;
import com.corrodinggames.rts.game.units.BaseUnit;
import java.util.*;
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

public final class AttachmentProbe {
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
    static void render(GameEngine e, List<CustomUnit> units, String label) throws Exception {
        SkiaGraphicsEngine g=(SkiaGraphicsEngine)e.renderGraphicsEngine;
        try(Surface s=(Surface)companionCall(Surface.class,"makeRasterN32Premul",new Class<?>[]{int.class,int.class},640,480)) {
            s.getCanvas().clear(0xff202020);
            g.render(s.getCanvas(),640,480,graphics -> {
                e.applyZoomTransform();
                for(CustomUnit u:units) for(Object hook:u.unitConfig.onDestroyListeners.a())
                    if(hook instanceof CustomUnitDecalRenderer r) r.f(u,0f);
                e.restoreZoomTransform();
                return Unit.INSTANCE;
            });
            try(Image img=s.makeImageSnapshot(); Data data=img.encodeToData(EncodedImageFormat.PNG,100,0)){
                check(data!=null,"PNG encoding failed");Files.write(output.resolve(label+".png"),data.getBytes());
            }
        }
    }
    public static void main(String[] args) throws Exception {
        output=Path.of(args[0]);Files.createDirectories(output);
        Thread boot=new Thread(() -> DesktopMain.main(new String[]{"--headless","--ticks=18000","--no-steam"}),"rwx-boot");boot.setDaemon(true);boot.start();
        try {
            HeadlessGameSession ss=null;long until=System.nanoTime()+120_000_000_000L;
            while(System.nanoTime()<until){try{ss=session();if(ss.getTick()>0||(GameEngine.getInstance()!=null&&GameEngine.getInstance().gameUI!=null&&GameEngine.getInstance().modManager!=null))break;}catch(Exception ignored){}Thread.sleep(500);}
            check(ss!=null,"Session not created");
            Field f=GameSession.class.getDeclaredField("gameLock");f.setAccessible(true);
            synchronized(f.get(ss)){
                GameEngine e=GameEngine.getInstance();
                var mod=e.modManager.getMods().stream().filter(m->m.getDisplayTitle().equals("3K Attachment Card Test")).findFirst().orElseThrow();
                mod.disabled=false;e.modManager.saveModSelection();e.modManager.applyMods(false,false);
                check(mod.firstError==null,"Mod load error: "+mod.firstError);
                CustomUnitConfig cfg=CustomUnitConfig.findConfigByName("tw3k_attachment_city");
                check(cfg!=null,"missing city");
                PlayerTeam team=new GameTeam(0,false);e.playerTeam=team;
                CustomUnit city=(CustomUnit)cfg.createCustomUnit(false);
                city.team=team;city.posX=240;city.posY=140;city.posZ=0;city.rotationSpeed=-90;
                AttachmentManagerHook.a.a(city);
                List<CustomUnit> children=new ArrayList<>();
                for(Object o:cfg.attachmentSlotDefinitions.a()){
                    if(o instanceof AttachmentSlotDefinition slot) {
                        var child=AttachmentManagerHook.a(city,slot);
                        check(child instanceof CustomUnit,"missing attachment "+slot.b());
                        children.add((CustomUnit)child);
                        System.out.println("ATTACHED "+slot.b()+" @ "+child.posX+","+child.posY);
                    }
                }
                check(children.size()==3,"expected exactly 3 children");
                e.zoom=1;e.setViewpoint(0,0);e.gameUI.clearSelection();
                String[] keys={"farm","market","barracks"};float[][] positions={{188,222},{292,222},{240,296}};
                for(int i=0;i<3;i++){
                    var hit=e.gameUI.findUnitAtPosition(positions[i][0],positions[i][1],true);
                    check(hit instanceof CustomUnit,"no card hit "+keys[i]);
                    CustomUnit u=(CustomUnit)hit;
                    check(u.unitConfig==CustomUnitConfig.findConfigByName("tw3k_attachment_"+keys[i]),"wrong card "+keys[i]);
                    e.gameUI.handleUnitSelectionClick(hit);
                    check(u.isSelected,"native click did not select "+keys[i]);
                    for(CustomUnit other:children)if(other!=u)check(!other.isSelected,"previous card stayed selected");
                    render(e,children,"attachment_"+keys[i]);
                    System.out.println("HIT PASS "+keys[i]);
                }
                check(e.gameUI.findUnitAtPosition(240,222,true)==null,"gap should not select a card");
                var farm=(CustomUnit)e.gameUI.findUnitAtPosition(188,222,true);
                var upgrade=farm.unitConfig.findCustomActionByDisplayName("upgrade");
                check(upgrade!=null&&farm.a(upgrade,null,null,0,0),"upgrade action failed");
                e.gameUI.handleUnitSelectionClick(farm);render(e,children,"attachment_farm_upgraded");
                System.out.println("ATTACHMENT_SELECTION_PASS");
            }
            System.exit(0);
        }catch(Throwable err){err.printStackTrace();System.exit(1);}
    }
}
