"""Blender 4.5 LTS / Cycles CPU offline city baker. Does not modify game assets."""
import argparse, hashlib, json, math, os
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from PIL import Image
from han_material_calibrate import PROFILES, calibrate

MAT=list(PROFILES)
ROUGH=[.85,.76,.68,.96,.92,.88,.94,.78,.78,.62,.74,.90]
PHASES={
 'morning':((55,15,26),1.85,(1,.77,.48),.42,(.69,.82,1),(.99,.86,.69)),
 'noon':((-48,30,58),2.45,(1,.93,.81),.50,(.76,.86,1),(1,1,1)),
 'evening':((-60,-18,22),1.65,(1,.59,.29),.32,(.65,.76,1),(.83,.56,.40)),
 'night':((20,-35,55),.12,(.48,.69,1),.075,(.38,.56,1),(.11,.19,.36)),
}

def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)

def main(a):
    a.out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU';sc.cycles.samples=a.samples
    sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.025;sc.cycles.use_denoising=True
    sc.cycles.max_bounces=8;sc.cycles.diffuse_bounces=4;sc.cycles.glossy_bounces=3;sc.cycles.transparent_max_bounces=8
    sc.cycles.seed=421;sc.render.threads_mode='AUTO';sc.render.film_transparent=True
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.color_depth='8'
    sc.view_settings.view_transform='Standard';sc.view_settings.look='None';sc.view_settings.exposure=0;sc.view_settings.gamma=1
    source=a.inputs/'inputs/compact/ground.png';ground=Image.open(source).convert('RGBA');W,H=ground.size
    layout=json.loads((source.parent/'render_manifest.json').read_text());tier=layout.get('id') if layout.get('layout_version') in ('tier-v1','tier-v2-civic') else None
    if tier is None:
        P=np.array([W/2,H/2+30]);assert (W,H)==(2240,1840);expected=394866
    else:
        assert 0<=tier<=11 and layout['canvas']==[W,H];P=np.array(layout['pivot']);expected=layout['triangles']
    sc.render.resolution_x=W;sc.render.resolution_y=H;sc.render.resolution_percentage=a.resolution
    z=np.load(a.inputs/'mesh/scene_mesh.npz');V=z['triangles'];N=z['normals'];M=z['material'];UV=calibrate(z['uv'],M,MAT);assert len(V)==expected and len(M)==expected and V.shape==(expected,3,3)
    # Weld identical position vertices but keep UVs on face corners; flat normals preserve V3 geometry.
    verts,inv=np.unique(V.reshape(-1,3),axis=0,return_inverse=True);faces=inv.reshape(-1,3).astype(np.int32)
    # Plan Y south -> Blender Y north, reverse winding to preserve outward normals.
    verts[:,1]*=-1;faces=faces[:,[0,2,1]];UV=UV[:,[0,2,1]]
    me=bpy.data.meshes.new('Han V3');me.from_pydata(verts.tolist(),[],faces.tolist());me.update()
    assert len(me.polygons)==len(M) and len(me.loops)==3*len(M)
    city=bpy.data.objects.new('Han city V3',me);sc.collection.objects.link(city)
    def material(name):
        mat=bpy.data.materials.new(name);mat.use_nodes=True;return mat,mat.node_tree.nodes,mat.node_tree.links
    for i,name in enumerate(MAT):
        mat,nd,lk=material(name);bs=nd.get('Principled BSDF');bs.inputs['Roughness'].default_value=ROUGH[i];bs.inputs['Specular IOR Level'].default_value=.3
        al=nd.new('ShaderNodeTexImage');al.image=bpy.data.images.load(str(a.inputs/'albedo'/f'{name}.png'));al.extension='REPEAT';al.interpolation='Linear';lk.new(al.outputs['Color'],bs.inputs['Base Color'])
        no=nd.new('ShaderNodeTexImage');no.image=bpy.data.images.load(str(a.inputs/'normals'/f'{name}.png'));no.image.colorspace_settings.name='Non-Color';no.extension='REPEAT';no.interpolation='Linear'
        nm=nd.new('ShaderNodeNormalMap');nm.space='TANGENT';nm.uv_map='UVMap';nm.inputs['Strength'].default_value=PROFILES[name][1];lk.new(no.outputs['Color'],nm.inputs['Color']);lk.new(nm.outputs['Normal'],bs.inputs['Normal'])
        me.materials.append(mat)
    me.polygons.foreach_set('material_index',M.astype(np.int32));uv=me.uv_layers.new(name='UVMap');uv.data.foreach_set('uv',UV.astype(np.float32).ravel());me.update()
    # Preserve calibrated tangent orientation on each triangle, and one shared game pivot.
    az,el=np.radians([10,60]);E=np.array([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)]);R=np.array([np.cos(az),np.sin(az),0]);U=np.cross(E,R);U=unit(U)
    # Blender camera right/up = R/U. Target offset gives world origin pixel (1120,950).
    target=U*((P[1]-H/2)/8)-R*((P[0]-W/2)/8)
    cam=bpy.data.cameras.new('Orthographic campaign');camera=bpy.data.objects.new('Campaign',cam);sc.collection.objects.link(camera);camera.location=Vector(target+E*300);camera.rotation_euler=(-Vector(E)).to_track_quat('-Z','Y').to_euler();cam.type='ORTHO';cam.ortho_scale=W/8;cam.clip_end=1500;sc.camera=camera
    # Exact alignment check in Blender's coordinate projection before rendering.
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    q=world_to_camera_view(sc,camera,Vector((0,0,0)));assert abs(q.x*W-P[0])<.1 and abs((1-q.y)*H-P[1])<.1,(q,P)
    # Ground source is an existing map texture, not a generated render output.
    # Back-project original ground UV coordinates onto a horizontal plane.
    bpy.ops.mesh.primitive_plane_add(size=800);plane=bpy.context.object;plane.name='Terrain / bounce / shadow receiver';plane.location.z=-.025
    gmat,nd,lk=material('Terrain');bs=nd.get('Principled BSDF');bs.inputs['Roughness'].default_value=.97;bs.inputs['Specular IOR Level'].default_value=.12
    tex=nd.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(source));tex.extension='CLIP';mix=nd.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.17,.20,.085,1);lk.new(tex.outputs['Alpha'],mix.inputs[0]);lk.new(tex.outputs['Color'],mix.inputs[2]);lk.new(mix.outputs[0],bs.inputs['Base Color']);plane.data.materials.append(gmat)
    for poly in plane.data.polygons:
        for j in poly.loop_indices:
            p=np.array(plane.data.vertices[plane.data.loops[j].vertex_index].co);p[2]=-.025
            plane.data.uv_layers.active.data[j].uv=((p@R*8+P[0])/W,1-(-p@U*8+P[1])/H)
    # Sun and sky physically illuminate the same scene. Values are artist-selected presets, not calibrated solar radiometry.
    direction,energy,scolor,ambient,wcolor,gain=PHASES[a.phase]
    sun=bpy.data.lights.new('Sun','SUN');sun.energy=energy;sun.color=scolor;sun.angle=math.radians(5 if a.phase=='night' else 3)
    so=bpy.data.objects.new('Sun',sun);sc.collection.objects.link(so);d=np.array(direction,float);d[1]*=-1;so.rotation_euler=(-Vector(d)).to_track_quat('-Z','Y').to_euler()
    world=bpy.data.worlds.new('Sky');world.use_nodes=True;world.node_tree.nodes.get('Background').inputs['Color'].default_value=(*wcolor,1);world.node_tree.nodes.get('Background').inputs['Strength'].default_value=ambient;sc.world=world
    lights=[]
    if a.phase=='night':
        # Approved positions inferred from facade geometry in prior preview. Physically occluded point sources.
        meta=json.loads((a.inputs/'audit/daynight_manifest.json').read_text())
        for i,src in enumerate(meta['lights']):
            l=bpy.data.lights.new(f'Lantern {i}','POINT');l.energy=115*src['power'];l.color=(1,.37,.085);l.shadow_soft_size=.18
            o=bpy.data.objects.new(l.name,l);sc.collection.objects.link(o);x,y,z0=src['position'];o.location=(x,-y,z0);lights.append(o)
            # Small visible emissive flame bead at each light position, not fire effects.
            bpy.ops.mesh.primitive_uv_sphere_add(segments=8,ring_count=4,radius=.115,location=o.location);bulb=bpy.context.object;bulb.name=f'Lantern emitter {i}';ma,ns,ls=material(bulb.name);b=ns.get('Principled BSDF');b.inputs['Base Color'].default_value=(1,.38,.06,1);b.inputs['Emission Color'].default_value=(1,.34,.06,1);b.inputs['Emission Strength'].default_value=5;bulb.data.materials.append(ma);lights.append(bulb)
    def render(name):
        sc.render.filepath=str(a.out/f'{name}.png');bpy.ops.render.render(write_still=True);assert (a.out/f'{name}.png').stat().st_size>1000
    def toggle_lights(on):
        for ob in lights:ob.hide_render=not on
    # Camera visibility is separate from shadow, diffuse and glossy visibility.
    plane.visible_camera=False; city.visible_camera=True;toggle_lights(True);render('architecture')
    if lights:
        toggle_lights(False);render('architecture_unlit');toggle_lights(True)
    # Full ground beauty including real contact shadows and reflected light. No architectural foreground.
    plane.visible_camera=True;city.visible_camera=False
    for ob in lights:
        if ob.type=='MESH':ob.visible_camera=False
    render('ground_with_occlusion')
    city.hide_render=True;toggle_lights(False);render('ground_baseline')
    # Separate transparent shadow-catcher pass for external map terrain (black/color alpha).
    city.hide_render=False;plane.is_shadow_catcher=True;toggle_lights(True);render('shadow_catcher')
    # Retain provenance of actual settings and input.
    (a.out/'manifest.json').write_text(json.dumps({'phase':a.phase,'tier_id':tier,'engine':'CYCLES','blender':bpy.app.version_string,'samples':a.samples,'resolution_percent':a.resolution,'canvas':[W,H],'pivot':P.tolist(),'camera':[60,10,0],'plan_light':direction,'mesh_sha256':hashlib.sha256((a.inputs/'mesh/scene_mesh.npz').read_bytes()).hexdigest(),'triangles':len(M),'materials':MAT,'lantern_count':sum(o.type=='LIGHT' for o in lights),'terrain_gain':gain,'source_commit':os.environ.get('GITHUB_SHA','local')},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--phase',choices=PHASES,required=True);p.add_argument('--samples',type=int,default=64);p.add_argument('--resolution',type=int,default=100);a=p.parse_args();assert 8<=a.samples<=512 and 25<=a.resolution<=200;main(a)
