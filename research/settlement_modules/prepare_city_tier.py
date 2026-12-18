"""Create one verified city-tier input bundle without altering the legacy Lv4 bundle."""
import argparse, json, math
from pathlib import Path
import numpy as np
from PIL import Image
from shapely.geometry import Point, Polygon
from han_city_tiers import load_library, plan, mesh, ground

ROOT=Path(__file__).resolve().parent

def prepare(inputs, out, tier, source=ROOT/'build_models_v3.py', warm=ROOT/'warm_terrain.webp'):
    inputs=inputs.resolve();out=out.resolve()
    if out==inputs or out.exists():raise ValueError('Use a new output directory; never overwrite the source bundle')
    work=inputs/'inputs/work';ns=load_library(source.resolve(),work)
    pl=plan(tier,ns['library']);V,UV,N,M=mesh(pl,ns)
    grass=np.asarray(Image.open(next(work.glob('TW3K_Atlas01_06*/shared/grass.png'))).convert('RGB'))
    warm=np.asarray(Image.open(warm).convert('RGB'))
    g,_,pivot=ground(pl,grass,warm,8)
    (out/'inputs/compact').mkdir(parents=True);(out/'mesh').mkdir();(out/'audit').mkdir()
    for key in ('albedo','normals'):(out/key).symlink_to(inputs/key,target_is_directory=True)
    (out/'inputs/work').symlink_to(work,target_is_directory=True)
    g.save(out/'inputs/compact/ground.png');np.savez_compressed(out/'mesh/scene_mesh.npz',triangles=V,uv=UV,normals=N,material=M)
    pl.update(canvas=list(g.size),pivot=pivot.tolist(),triangles=len(V),layout_version='tier-v2-civic')
    (out/'inputs/compact/render_manifest.json').write_text(json.dumps(pl,ensure_ascii=False,indent=2))
    # Each night lamp is a facade candidate derived from the new placement, not an old Lv4 position.
    buildings=[p for p in pl['placements'] if 'footprint' in p];polys=[Polygon(p['footprint']) for p in buildings];lights=[]
    for i,b in enumerate(buildings):
        if b['role']=='residential' and i%4:continue
        t=math.radians(b['angle']);d=np.array([-math.sin(t),math.cos(t)]);c=np.array(b['center'])
        local=getattr(ns['library'][b['asset']],'lanterns',None)
        if local:
            R=np.array([[math.cos(t),-math.sin(t)],[math.sin(t),math.cos(t)]])
            for x,y,z in local:
                xy=c+R@np.array([x,y])*b['scale'];lights.append({'position':[float(xy[0]),float(xy[1]),z*b['scale']],'radius':3.8,'power':.9})
            continue
        pos=c+d*(b['slot']['h']/2+.25)
        if any(poly.covers(Point(pos)) for poly in polys):continue
        lights.append({'position':[float(pos[0]),float(pos[1]),1.4*b['scale']],'radius':3.8,'power':.9})
    assert lights,'At least one unobstructed facade lamp is required'
    (out/'audit/daynight_manifest.json').write_text(json.dumps({'lights':lights,'tier_id':tier,'limitation':'Approximate facade lantern positions; not window geometry'},indent=2))
    print(f'Prepared tier {tier}: {len(buildings)} buildings, {len(V)} triangles, canvas {g.size}, {len(lights)} lamps',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--tier',type=int,choices=range(12),required=True);p.add_argument('--source',type=Path,default=ROOT/'build_models_v3.py');p.add_argument('--warm',type=Path,default=ROOT/'warm_terrain.webp');a=p.parse_args();prepare(a.inputs,a.out,a.tier,a.source,a.warm)
