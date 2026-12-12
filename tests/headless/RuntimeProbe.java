import java.lang.instrument.Instrumentation;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
public class RuntimeProbe {
 static Instrumentation inst; static Object module; static ClassLoader loader;
 static final String P="net.rwhps.server.";
 static Object call(Object o,String name,Object... args) throws Exception {
  Class<?> c=o instanceof Class?(Class<?>)o:o.getClass();
  for(Method m:c.getMethods()) if(m.getName().equals(name)&&m.getParameterCount()==args.length){
   boolean ok=true;Class<?>[] ts=m.getParameterTypes();
   for(int i=0;i<ts.length;i++){Class<?> t=ts[i]; if(t==int.class)t=Integer.class; if(t==float.class)t=Float.class; if(t==boolean.class)t=Boolean.class; if(args[i]!=null&&!t.isInstance(args[i]))ok=false;}
   if(ok){m.setAccessible(true);return m.invoke(o instanceof Class?null:o,args);}
  }
  throw new NoSuchMethodException(c.getName()+"."+name);
 }
 static Field field(Class<?> c,String name)throws Exception{for(Class<?> k=c;k!=null;k=k.getSuperclass())try{Field f=k.getDeclaredField(name);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}throw new NoSuchFieldException(c.getName()+"."+name);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static Class<?> cls(String s)throws Exception{return Class.forName(s,false,loader);}
 static Object singleton(Class<?> c)throws Exception{return field(c,"INSTANCE").get(null);}
 static void onGame(Runnable r)throws Exception{if(!Boolean.TRUE.equals(call(call(module,"getGameFunction"),"suspendMainThreadOperations",r)))throw new IllegalStateException("game-thread dispatch failed");}
 static void log(String s){System.out.println("RWTEST "+s);System.out.flush();}
 static void err(Throwable e){e.printStackTrace(System.out);log("ERROR "+e);}
 public static void premain(String x,Instrumentation i){inst=i;if(!System.getProperty("sun.java.command","").contains("Server-All.jar"))return;Thread t=new Thread(()->{try{work();}catch(Throwable e){err(e);}},"rw-test-probe");t.setDaemon(true);t.start();}
 static void work()throws Exception{
  for(int i=0;i<90;i++){Thread.sleep(1000);if(!Files.exists(Path.of("probe-go")))continue;
   for(Class<?> c:inst.getAllLoadedClasses())if(c.getName().equals(P+"game.manage.HeadlessModuleManage"))try{module=call(singleton(c),"getHps");if(module!=null)break;}catch(Throwable ignored){}
   if(module!=null)break;}
  if(module==null)throw new IllegalStateException("headless module not ready");
  loader=(ClassLoader)call(module,"getUseClassLoader");
  log("MODULE "+loader);
  onGame(()->{try{Object mp=call(module,"getGameScriptMultiPlayer");call(mp,"addAi");call(mp,"addAi");log("AI_ADDED");}catch(Throwable e){err(e);}});
  Files.writeString(Path.of("probe-ai-ready"),"ready");
  Object h=call(module,"getGameHessData");Object room=call(module,"getRoom");
  for(int i=0;i<40;i++){Thread.sleep(1000);int tick=((Number)call(h,"getTickHess")).intValue();if(tick>10){log("MATCH tick="+tick);break;}if(i==39)throw new IllegalStateException("match did not advance");}
  onGame(()->{try{
   Class<?> n=cls("com.corrodinggames.rts.game.n");
   List<Integer> teams=new ArrayList<>();List<Integer> ids=new ArrayList<>();
   for(int j=0;j<12;j++){Object p=call(n,"k",j);if(p!=null){int team=((Number)get(p,"r")).intValue();log("PLAYER "+j+" team="+team);if(team>=0&&!teams.contains(team)){teams.add(team);ids.add(j);}}}
   if(ids.size()<2)throw new IllegalStateException("two teams required");
   Object net=singleton(cls(P+"data.global.NetStaticData"));
   Object rw=call(net,"getRwHps");Object packets=call(rw,"getAbstractNetPacket");
   Object queue=call(call(module,"getGameData"),"getCommandPacketList");
   spawn(packets,queue,ids.get(0),"rw_runtime_attacker",500f,500f);
   spawn(packets,queue,ids.get(1),"rw_runtime_target",560f,500f);
   spawn(packets,queue,ids.get(1),"rw_runtime_control",900f,900f);
   spawn(packets,queue,ids.get(0),"rw_runtime_logic",400f,500f);
   spawn(packets,queue,ids.get(0),"rw_runtime_false",400f,550f);
  }catch(Throwable e){err(e);}});
  for(int i=0;i<16;i++){Thread.sleep(1000);onGame(()->{try{sample(h);}catch(Throwable e){err(e);}});}
  log("END");
 }
 static void spawn(Object packets,Object queue,int id,String name,float x,float y)throws Exception{
  Object packet=call(packets,"gameSummonPacket",id,name,x,y,0);
  call(queue,"add",call(packet,"getBytes"));log("QUEUED "+name+" "+id+" "+x+" "+y);
 }
 static void sample(Object h)throws Exception{
  int tick=((Number)call(h,"getTickHess")).intValue();
  Class<?> am=cls("com.corrodinggames.rts.game.units.am"),meta=cls("com.corrodinggames.rts.game.units.custom.l");
  Object all=call(am,"bF"); Iterable<?> list=(Iterable<?>)all;
  for(Object u:list){if(u==null||!am.isInstance(u))continue;
   Object md=null;
   for(Class<?> c=u.getClass();c!=null&&md==null;c=c.getSuperclass())for(Field f:c.getDeclaredFields())if(!Modifier.isStatic(f.getModifiers())&&meta.isAssignableFrom(f.getType())){f.setAccessible(true);Object v=f.get(u);if(v!=null){md=v;break;}}
   if(md==null)continue;String name=String.valueOf(get(md,"M"));if(!name.startsWith("rw_runtime_"))continue;
   StringBuilder sb=new StringBuilder("SAMPLE "+tick+" "+name+" id="+System.identityHashCode(u));
   for(Class<?> c=u.getClass();c!=null;c=c.getSuperclass())for(Field f:c.getDeclaredFields())if(!Modifier.isStatic(f.getModifiers())&&(f.getType()==float.class||f.getType()==double.class)){f.setAccessible(true);double v=((Number)f.get(u)).doubleValue();if(Double.isFinite(v))sb.append(" ").append(c.getSimpleName()).append(".").append(f.getName()).append("=").append(v);}
   log(sb.toString());
  }
 }
}
