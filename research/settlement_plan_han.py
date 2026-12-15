import math, random, json
from pathlib import Path
from shapely.geometry import Polygon, box, LineString, Point
from shapely.affinity import rotate
from shapely.ops import unary_union
from PIL import Image, ImageDraw, ImageFont
OUT=Path(__file__).parent
SPECS=[(0,'Mezra',88,64,5),(1,'Küçük köy',116,86,10),(2,'Büyük köy',150,110,18),(3,'Kasaba',188,142,26),(4,'Büyük kasaba',232,174,37),(5,'Küçük şehir',275,205,53),(6,'Şehir',320,242,75),(7,'Büyük şehir',360,275,98),(8,'Metropol',405,310,128),(9,'Büyük metropol',455,350,166),(10,'Başkent · Han',505,390,218),(10,'Başkent · Wei',505,390,218)]
C={'thatch':'#b89a63','home':'#8b8c82','granary':'#a47b46','market':'#ca8051','workshop':'#a86b58','admin':'#57878a','barracks':'#777897','palace':'#a94a3e','ritual':'#668653','tower':'#79624b','wall':'#9b815d','road':'#d9c9a7','court':'#d9c7ac','field':'#b8bb8d'}
def polygons(g):
 if g.is_empty:return []
 if g.geom_type=='Polygon':return [{'outer':list(g.exterior.coords),'holes':[list(r.coords) for r in g.interiors]}]
 return [p for x in getattr(g,'geoms',[]) for p in polygons(x)]
def plan(i,s):
 lv,name,w,h,target=s;r=random.Random(8017+i*171);roads=[]; buildings=[]; occupied=[]; precincts=[]; walls=[]; fields=[]; courts=[]; towers=[]; gates=[]
 # Total settlement envelope includes suburbs, not just walls.
 x=w/2;y=h/2; extent=box(-x,-y,x,y)
 def road(p,width,kind='lane'):roads.append(dict(points=p,width=width,kind=kind))
 if lv<3:
  core=None
  path=[(-x,y*.36),(-x*.57,y*.12),(-x*.13,-y*.10),(x*.35,y*.08),(x,y*.40)]
  road(path,5.5,'main')
  if lv>=1:road([path[2],(-x*.24,-y*.45),(-x*.17,-y)],4)
  if lv>=2:road([path[3],(x*.42,-y*.42),(x*.72,-y*.85)],4)
  if lv>=2:road([path[1],(-x*.32,y*.73)],3)
 else:
  # Unequal sides, slightly angled perimeter; no European bastions.
  a=x*(.77 if lv>=5 else .73);b=y*.76
  skew=r.uniform(-.10,.10); l=-a;rr=a;top=-b;bot=b
  pts=[(l+7,top+4),(rr-10,top-3),(rr+3,bot*.36),(rr-7,bot),(l-5,bot-6),(l-3,top*.20)] if i%3!=0 else [(l,top+5),(rr,top),(rr-5,bot),(l-9,bot-5)]
  core=Polygon(pts);ax=-a*.16 if i!=11 else a*.05;ay=b*.14 if i!=11 else b*.23
  # Major streets aligned to actual gates, local streets discontinuous.
  road([(ax,-b*.18 if i==11 else -y),(ax, y)],10 if lv>=8 else 8 if lv>=5 else 6,'main')
  road([(-x,ay),(x,ay)],9 if lv>=7 else 6,'main')
  if lv>=4:
   road([(l+12,ay),(l+12,-b*.45),(ax,-b*.45)],4.5)
   road([(ax,b*.56),(a*.49,b*.56),(a*.49,ay)],4.5)
  if lv>=6 and i!=11:
   road([(ax,-b*.70),(a*.56,-b*.70),(a*.56,ay)],5)
   road([(l+12,-b*.45),(l+31,-b*.45),(l+31,ay),(l+31,b*.58),(ax,b*.58)],4)
   road([(a*.56,-b*.31),(a*.27,-b*.31),(a*.27,ay)],3.5)
  if lv>=8 and i!=11:
   road([(ax,-b*.12),(-a*.46,-b*.12),(-a*.46,-b*.45)],4)
   road([(a*.49,b*.56),(a*.77,b*.56),(a*.77,ay)],3.5)
   road([(l+31,b*.58),(l+31,b*.82),(ax,b*.82)],3.5)
  # Organic branches outside gates, no ring of identical houses.
  road([(ax,b*.91),(ax+12,b+12),(ax+27,y*.94)],4)
  road([(a*.98,ay),(a+12,ay-14),(x*.96,ay-18)],4)
  if lv>=6:road([(l,ay),(-a-12,ay+14),(-x*.95,ay+27)],4)
  if lv>=7 and i!=11:road([(ax,-b*.94),(ax-14,-b-10),(ax-30,-y*.94)],4)
  if i==11:
   road([(-a*.72,-y),(-a*.72,ay)],5,'main')
   road([(a*.72,-b*.78),(a*.72,ay),(a*.72,b*.73),(ax,b*.73)],4)
   road([(-a*.72,ay),(-a*.72,b*.52),(ax,b*.52)],4)
  if lv>=5:
   road([(ax+12,b+12),(ax+42,b+15),(min(x-8,ax+72),b+9)],3.5)
   road([(a+12,ay-14),(a+15,ay-38),(a+8,ay-55)],3.5)
 rp=unary_union([LineString(q['points']).buffer(q['width']/2,cap_style=2,join_style=2) for q in roads]); forbidden=rp.buffer(.8)
 def geom(x,y,bw,bh,ang=0):return rotate(box(x-bw/2,y-bh/2,x+bw/2,y+bh/2),ang,origin=(x,y))
 if core:
  wallwidth=2.3 if lv==3 else 3.2 if lv<6 else 4.5 if lv<9 else 5.5
  wb=core.boundary.buffer(wallwidth/2,join_style=2); wall=wb.difference(rp.buffer(1));walls.append(wall)
  forbidden=forbidden.union(wb.buffer(3.0))
  for q in roads:
   cross=LineString(q['points']).intersection(core.boundary)
   for g in getattr(cross,'geoms',[cross]):
    if g.geom_type=='Point':
     # All actual crossings become gates; merge nearby entries into a single gate.
     if any(math.hypot(g.x-t['x'],g.y-t['y'])<max(q['width'],t['width'])+2 for t in gates):continue
     angle=0 if min(abs(g.y-bot),abs(g.y-top))<min(abs(g.x-l),abs(g.x-rr)) else 90
     gates.append(dict(x=g.x,y=g.y,width=q['width'],angle=angle))
  if lv>=4:
   for px,py in list(core.exterior.coords)[:-1]:towers.append(dict(x=px,y=py,w=8 if lv<7 else 11,h=8 if lv<7 else 11))
 def add(kind,x,y,bw,bh,ang=0,zone=None,compound=False):
  p=geom(x,y,bw,bh,ang)
  if not extent.buffer(-1).covers(p) or forbidden.intersects(p) or any(p.buffer(.65).intersects(q) for q in occupied):return False
  if zone is not None and not zone.covers(p):return False
  buildings.append(dict(kind=kind,x=round(x,3),y=round(y,3),w=bw,h=bh,angle=ang,polygon=polygons(p)[0]['outer'],outside=bool(core and not core.covers(p))))
  occupied.append(p);return True
 def landmark(kind,px,py,bw,bh,zone=None):
  offsets=[(0,0)]+[(rad*math.cos(t*math.pi/4),rad*math.sin(t*math.pi/4)) for rad in range(4,65,4) for t in range(8)]
  for dx,dy in offsets:
   if add(kind,px+dx,py+dy,bw,bh,0,zone):return True
  return False
 inner=core.buffer(-4) if core else extent
 outer=extent.difference(core.buffer(4)) if core else None
 # courtyard compounds reserve a void; grouped structures rather than isolated rectangles.
 def compound(cx,cy,bw,bh,kind,zone,ang=0):
  p=geom(cx,cy,bw,bh,ang)
  if not zone.covers(p) or forbidden.intersects(p) or any(p.buffer(.6).intersects(q) for q in occupied):return False
  local=[(0,-bh*.31,bw*.85,bh*.25),( -bw*.34,bh*.12,bw*.22,bh*.45),(bw*.34,bh*.12,bw*.22,bh*.45)]
  for dx,dy,ww,hh in local:
   ar=math.radians(ang);xx=cx+dx*math.cos(ar)-dy*math.sin(ar);yy=cy+dx*math.sin(ar)+dy*math.cos(ar)
   add(kind,xx,yy,ww,hh,ang,zone)
  occupied.append(p);courts.append(p);return True
 # Large administrative / palace compounds on independent north-south axes.
 if lv>=8:
  # Han variant: two separate palace cores at Lv10, Wei: northern central court axis.
  palace_zones=[(-a*.30,-b*.72, max(34,a*.60),b*.43)] if i!=11 else [(ax,-b*.57,a*.85,b*.65)]
  if i==10:palace_zones.append((a*.33,b*.31,a*.47,b*.48))
  for px,py,pw,ph in palace_zones:
   # Select largest usable rectangle from available space, excluding roads.
   found=False
   for scale in (1,.85,.7,.55):
    for dx,dy in [(0,0),(-15,0),(15,0),(0,15),(0,-15),(-30,0),(30,0)]:
     p=box(px+dx-pw*scale/2,py+dy-ph*scale/2,px+dx+pw*scale/2,py+dy+ph*scale/2)
     if inner.covers(p) and not forbidden.intersects(p) and not any(p.intersects(q) for q in occupied):
      mnx,mny,mxx,mxy=p.bounds;cx=(mnx+mxx)/2;cy=(mny+mxy)/2;ww=mxx-mnx;hh=mxy-mny
      add('palace',cx,mny+hh*.23,ww*.72,hh*.26,0,p);add('palace',cx,mny+hh*.62,ww*.48,hh*.17,0,p)
      precincts.append(p);occupied.append(p);walls.append(p.boundary.buffer(1.1,join_style=2).difference(box(cx-4,mxy-3,cx+4,mxy+3)));found=True;break
    if found:break
 if lv>=1:landmark('granary',-x*.34,-y*.25,15,9,inner)
 if lv>=2:landmark('market',x*.18,y*.32,20,12,inner)
 if lv>=3:landmark('admin',a*.27,-b*.18,23,14,inner)
 if lv>=4:landmark('workshop',a+9,ay+17,13,10,outer);landmark('market',ax+18,b+10,20,11,outer)
 if lv>=5:landmark('barracks',-a*.57,-b*.72,23,13,inner);landmark('granary',a*.7,b*.35,17,11,inner)
 if lv>=6:landmark('ritual',-a*.50,b*.35,20,13,inner);landmark('workshop',-a-11,ay+25,13,9,outer)
 if lv>=8:landmark('market',a*.67,b*.3,25,14,inner);landmark('ritual',ax+45,b+13,21,12,outer)
 # Irregular compounds cluster around lanes, not a full-city grid.
 for k in range(1 if lv==0 else min(2+lv,12)):
  zone=inner if not core or k%4!=3 else outer
  for _ in range(180):
   xx=r.uniform(-x,x);yy=r.uniform(-y,y)
   if compound(xx,yy,r.uniform(18,25),r.uniform(16,21),'thatch' if lv<3 else 'home',zone,r.choice([-12,-6,0,0,0,8]) if lv<3 else r.choice([0,0,0,90])):break
 # Exterior fraction is deliberate, varies by stage. More buildings near gate approaches.
 out_target=0 if not core else round(target*(.24 if lv<=6 else .22 if lv<9 else .21))
 def fill(zone,n,out=False):
  for _ in range(12000):
   if (sum(b['outside'] for b in buildings) if out else sum(not b['outside'] for b in buildings))>=n:break
   xx=r.uniform(-x,x);yy=r.uniform(-y,y);pt=Point(xx,yy)
   if not zone.covers(pt):continue
   d=rp.distance(pt)
   if out and (d>22 or (d>12 and r.random()<.65)):continue
   if not core and d>22:continue
   if core and not out and d>22 and r.random()<.65:continue
   ang=r.choice([-17,-10,-5,0,5,12,18]) if lv<3 or out else r.choice([0,0,0,0,90,90,5,-5])
   kind='thatch' if r.random()<(max(.04,.83-lv*.14) if not out else .46) else 'home'
   bw,bh=r.choice([(13,9),(14,10),(15,10),(16,11),(12,9)])
   add(kind,xx,yy,bw,bh,ang,zone)
 if core:fill(outer,out_target,True)
 fill(inner,target-out_target)
 if core and len(buildings)<target:fill(outer,target-sum(not b['outside'] for b in buildings),True)
 if len(buildings)<target:fill(inner,target-sum(b['outside'] for b in buildings))
 assert len(buildings)==target,(i,len(buildings),target)
 if lv>=8:assert precincts,(i,'missing palace')
 # Rural fields in remaining open land (schematic land use, not buildings).
 if lv<=2:
  for _ in range(100):
   if len(fields)>=lv+2:break
   xx=r.uniform(-x,x);yy=r.uniform(-y,y);p=geom(xx,yy,r.uniform(13,24),r.uniform(10,19),r.choice([-12,0,8]))
   if extent.covers(p) and not forbidden.intersects(p) and not any(p.buffer(1).intersects(q) for q in occupied+fields):fields.append(p)
 # verify no structures overlap, roads/walls or enclosure constraints violated
 bp=[Polygon(b['polygon']) for b in buildings]
 assert all(not a.intersects(b) for k,a in enumerate(bp) for b in bp[k+1:])
 assert all(not forbidden.intersects(a) for a in bp)
 return dict(id=i,level=lv,name=name,width=w,height=h,footprint=list(extent.exterior.coords),core=list(core.exterior.coords) if core else [],roads=roads,road_polygons=polygons(rp.intersection(extent)),buildings=buildings,wall_polygons=[p for g in walls for p in polygons(g)],towers=towers,gates=gates,courts=[p for g in courts for p in polygons(g)],precincts=[p for g in precincts for p in polygons(g)],fields=[p for g in fields for p in polygons(g)])
plans=[plan(i,s) for i,s in enumerate(SPECS)]
(OUT/'settlement_plan_han_coordinates.json').write_text(json.dumps({'units':'world px, schematic historical interpretation; 90 degrees','plans':plans},ensure_ascii=False,indent=2))
F=lambda n,b=False:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if b else '')+'.ttf',n)
def render(ps,path,cols):
 k=1.10 if len(ps)>4 else min(2.75,550/max(p['width'] for p in ps),435/max(p['height'] for p in ps));cw=600;ch=535;rows=math.ceil(len(ps)/cols);W=cols*cw+32;H=rows*ch+175
 im=Image.new('RGB',(W,H),'#f4f0e4');d=ImageDraw.Draw(im)
 d.text((28,18),'HAN–WEI  /  YERLEŞİM KROKİLERİ',font=F(31,True),fill='#34362e');d.text((30,59),'Ortak ölçek • sur dışı büyüme • avlulu yapılar • ana yol / ara sokak',font=F(18),fill='#656858')
 for j,p in enumerate(ps):
  x=16+j%cols*cw;y=93+j//cols*ch;cx=x+cw/2;cy=y+ch/2+18
  d.rounded_rectangle((x+5,y+4,x+cw-5,y+ch-4),12,fill='#e7e8d3',outline='#c4c6b3')
  ext=sum(b['outside'] for b in p['buildings']);d.text((x+18,y+12),f"{p['level']:02d}  {p['name']}",font=F(24,True),fill='#34362e');d.text((x+18,y+43),f"{len(p['buildings'])} yapı  ·  sur dışında {ext}  ·  {p['width']} birim" if p['core'] else f"{len(p['buildings'])} yapı  ·  sur yok  ·  {p['width']} birim",font=F(16),fill='#626553')
  xy=lambda q:(round(cx+q[0]*k),round(cy+q[1]*k))
  def pg(q,col):
   d.polygon([xy(t) for t in q['outer']],fill=col)
   for h in q['holes']:d.polygon([xy(t) for t in h],fill='#e7e8d3')
  if p['core']:d.polygon([xy(q) for q in p['core']],fill='#e4ddc7')
  for q in p['fields']:pg(q,C['field']);d.line([xy(t) for t in q['outer']],fill='#9a9f75',width=1)
  for q in p['roads']:
   d.line([xy(t) for t in q['points']],fill=C['road'],width=max(1,round(q['width']*k)),joint='curve')
  for q in p['courts']:pg(q,C['court'])
  for q in p['precincts']:pg(q,'#d6b59d')
  for q in p['wall_polygons']:pg(q,C['wall'])
  for b in p['buildings']:
   poly=[xy(q) for q in b['polygon']];d.polygon(poly,fill=C[b['kind']],outline='#56584e')
  for t in p['towers']:
   xx,yy=t['x'],t['y'];ww=t['w']/2;hh=t['h']/2;d.rectangle((*xy((xx-ww,yy-hh)),*xy((xx+ww,yy+hh))),fill=C['tower'],outline='#64523c')
  for g in p['gates']:
   xx,yy=g['x'],g['y'];ww=g['width']/2+2;hh=3
   if g['angle']==90:ww,hh=hh,ww
   d.rectangle((*xy((xx-ww,yy-hh)),*xy((xx+ww,yy+hh))),outline='#70523c',width=2)
  d.line((x+18,y+ch-20,x+18+round(40*k),y+ch-20),fill='#676858',width=2);d.text((x+26+round(40*k),y+ch-29),'40 birim',font=F(13),fill='#676858')
 legend=[('thatch','Saz ev'),('home','Kiremit ev'),('granary','Ambar'),('market','Pazar'),('workshop','Atölye'),('admin','Yönetim'),('barracks','Kışla'),('ritual','Tören'),('palace','Saray'),('wall','Toprak sur'),('field','Tarla'),('road','Yol')]
 xx=28;yy=93+rows*ch+12
 for key,label in legend:
  n=int(d.textlength(label,font=F(16)))+43
  if xx+n>W-15:xx=28;yy+=27
  d.rectangle((xx,yy+2,xx+17,yy+19),fill=C[key],outline='#807b67');d.text((xx+22,yy),label,font=F(16),fill='#34362e');xx+=n
 im.save(path)
render(plans,OUT/'settlement_han_plan.png',4)
for j in range(3):render(plans[j*4:j*4+4],OUT/f'settlement_han_plan_{j+1}.png',2)
print([(p['id'],len(p['buildings']),sum(b['outside'] for b in p['buildings']),len(p['precincts'])) for p in plans])
