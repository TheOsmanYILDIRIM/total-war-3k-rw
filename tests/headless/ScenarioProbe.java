import java.lang.instrument.Instrumentation;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
public class ScenarioProbe {
 static Instrumentation inst; static Object module; static ClassLoader loader; static final Map<String,Object> units=new LinkedHashMap<>(); static final Map<String,Object> metadata=new HashMap<>(); static final Map<String,Map<String,Object>> queries=new LinkedHashMap<>(); static List<String[]> spec; static int samples, interval;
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
  spec=Files.readAllLines(Path.of("scenario.tsv")).stream().map(l->l.split("\\t",-1)).toList();
  samples=Integer.parseInt(spec.get(0)[1]);interval=Integer.parseInt(spec.get(0)[2]);
  for(int i=0;i<90;i++){Thread.sleep(1000);if(!Files.exists(Path.of("probe-go")))continue;
   for(Class<?> c:inst.getAllLoadedClasses())if(c.getName().equals(P+"game.manage.HeadlessModuleManage"))try{module=call(singleton(c),"getHps");if(module!=null)break;}catch(Throwable ignored){}
   if(module!=null)break;}
  if(module==null)throw new IllegalStateException("headless module not ready");
  loader=(ClassLoader)call(module,"getUseClassLoader");
  log("MODULE "+loader);
  final int requiredTeams=Math.max(2,spec.stream().filter(r->r[0].equals("S")).mapToInt(r->Integer.parseInt(r[3])).max().orElse(1)+1);
  onGame(()->{try{Object mp=call(module,"getGameScriptMultiPlayer");for(int i=0;i<requiredTeams;i++)call(mp,"addAi");log("AI_ADDED");call(mp,"multiplayerStart");log("DIRECT_START");}catch(Throwable e){err(e);}});
  Files.writeString(Path.of("probe-ai-ready"),"ready");
  Object h=call(module,"getGameHessData");Object room=call(module,"getRoom");
  for(int i=0;i<40;i++){Thread.sleep(1000);int tick=((Number)call(h,"getTickHess")).intValue();Object eng=engine();Object map=get(eng,"bL");if(tick>10&&map!=null&&Boolean.TRUE.equals(get(map,"W"))){log("MATCH tick="+tick+" mapReady=true");break;}if(i==39)throw new IllegalStateException("match did not advance");}
  onGame(()->{try{
   Class<?> n=cls("com.corrodinggames.rts.game.n");
   List<Integer> teams=new ArrayList<>();List<Integer> ids=new ArrayList<>();
   for(int j=0;j<12;j++){Object p=call(n,"k",j);if(p!=null){int team=((Number)get(p,"r")).intValue();log("PLAYER "+j+" team="+team);if(team>=0){teams.add(team);ids.add(j); }}}
   if(ids.size()<requiredTeams)throw new IllegalStateException("required player slots "+requiredTeams+" found "+ids.size());
   for(String[] r:spec)if(r[0].equals("S"))spawn(ids.get(Integer.parseInt(r[3])),r[1],r[2],Float.parseFloat(r[4]),Float.parseFloat(r[5]));
   Class<?> parser=cls("com.corrodinggames.rts.game.units.custom.logicBooleans.LogicBooleanLoader");
   for(String[] r:spec)if(r[0].equals("Q")){
    Object expr=call(parser,"parseNumberBlock",metadata.get(r[1]),r[3]);
    if(expr==null)throw new IllegalStateException("null query "+r[3]);
    queries.computeIfAbsent(r[1],k->new LinkedHashMap<>()).put(r[2],expr);
   }
   sample(h);
  }catch(Throwable e){err(e);}});
  for(int i=1;i<samples;i++){Thread.sleep(interval);onGame(()->{try{sample(h);}catch(Throwable e){err(e);}});}
  log("END");
 }
 static Object engine()throws Exception{
  return call(singleton(cls(P+"plugin.internal.headless.inject.core.GameEngine")),"getGameEngine");
 }
 static void spawn(int id,String alias,String name,float x,float y)throws Exception{
  Class<?> n=cls("com.corrodinggames.rts.game.n"),meta=cls("com.corrodinggames.rts.game.units.custom.l");
  Object md=null;
  for(Object m:(Iterable<?>)field(meta,"c").get(null))if(name.equals(get(m,"M"))){md=m;break;}
  if(md==null)throw new IllegalStateException("unit metadata missing "+name);
  Object u=call(md,"a");
  field(u.getClass(),"eo").setFloat(u,x);field(u.getClass(),"ep").setFloat(u,y);
  Object team=call(n,"k",id);if(team==null)throw new IllegalStateException("missing team");
  call(u,"f",team);call(n,"c",u);
  units.put(alias,u);metadata.put(alias,md);log("CREATED "+alias+" "+name+" "+id+" "+x+" "+y);
 }
 static void sample(Object h)throws Exception{
  int tick=((Number)call(h,"getTickHess")).intValue();
  Class<?> am=cls("com.corrodinggames.rts.game.units.am");
  Class<?> hpClass=cls("com.corrodinggames.rts.game.units.custom.logicBooleans.LogicBooleanGameFunctions$HpBoolean");
  Object hp=hpClass.getConstructor().newInstance();
  Set<Object> live=Collections.newSetFromMap(new IdentityHashMap<>());
  for(Object u:(Iterable<?>)call(am,"bF"))if(u!=null)live.add(u);
  for(var entry:units.entrySet()){
   Object u=entry.getValue();
   if(!live.contains(u)||Boolean.TRUE.equals(get(u,"bV")))throw new IllegalStateException("unit no longer live "+entry.getKey());
   float value=((Number)call(hp,"getValue",u)).floatValue(), max=((Number)call(hp,"getMaxValue",u)).floatValue();
   if(value!=((Number)get(u,"cu")).floatValue()||max!=((Number)get(u,"cv")).floatValue())throw new IllegalStateException("HP field/API mismatch");
   String line="SAMPLE "+tick+" "+entry.getKey()+" id="+Integer.toUnsignedString(System.identityHashCode(u))+" hp="+value+" maxHp="+max+" x="+get(u,"eo")+" y="+get(u,"ep");
   for(var q:queries.getOrDefault(entry.getKey(),Collections.emptyMap()).entrySet()){
    float num=((Number)call(q.getValue(),"readNumber",u)).floatValue();
    if(!Float.isFinite(num))throw new IllegalStateException("nonfinite "+q.getKey());
    line+=" "+q.getKey()+"="+num;
   }
   log(line);
  }
 }
}
