"""Historical V13 comparative render and approach ray diagnostics, not G2/G4.
Exact public work copy only, no persistent native/PNG output or protected inputs.
"""
import json, math, sys
from pathlib import Path
from array import array
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify_v13_grade_native as grade

# Candidate approach stations from #356 audit blob 1cb6cd7e (not V13 door mapping).
APPROACH=(("house_a",-16.399999618530273,4.599999904632568),
          ("house_b",-23.999998092651367,-4.90000057220459),
          ("inn",18.5,2.700000286102295),("shop",24.400001525878906,-4.999999523162842))
# Exact camera eye/aim/lens from V13 generator blob 76eddfc2.
CAMERAS=(("street",(-8,-1.6,2.5),(18,2.8,2.3),31),
         ("plaza",(12,-13,4.8),(20,1,2.5),35),
         ("overview",(3,-34,48),(3,7,0),28))
W,H=640,360

def ray(o,a,b):
    inv=o.matrix_world.inverted()
    aa=inv@Vector(a);bb=inv@Vector(b);d=bb-aa
    if d.length==0:return None
    ok,p,_,_=o.ray_cast(aa,d.normalized(),distance=d.length)
    return tuple(o.matrix_world@p) if ok else None

def survey():
    scene=bpy.context.scene
    paving=scene.objects["V13_paving_stonework"]
    obstacles=[]
    for o in scene.objects:
        if o.type!="MESH" or o.hide_render or o.name in grade.GROUND or o==paving or o.name.startswith("COL_") or "template" in o.name.lower():continue
        corners=[o.matrix_world@Vector(p) for p in o.bound_box]
        obstacles.append((o,tuple(min(p[i] for p in corners) for i in range(3)),tuple(max(p[i] for p in corners) for i in range(3))))
    rows=[]
    for key,x,y in APPROACH:
        for off in (-.6,-.3,0,.3,.6):
            xx=x+off;count=math.ceil(abs(y)/.1)+1
            yy=[y*i/(count-1) for i in range(count)]
            gg=[grade.ground_hit(xx,j) for j in yy]
            pp=[ray(paving,(xx,j,20),(xx,j,-40)) for j in yy]
            z=[max(g,p[2]) if p else g for g,p in zip(gg,pp)]
            hits=[]
            # Three straight horizontal probe levels on the nominal ground plane.
            # Not a swept capsule or inside-solid test.
            for h in (.15,.75,1.5):
                a=(xx,0,gg[0]+h);b=(xx,y,gg[0]+h)
                for o,lo,hi in obstacles:
                    if any(max(a[i],b[i])<lo[i]-1e-6 or min(a[i],b[i])>hi[i]+1e-6 for i in range(3)):continue
                    hit=ray(o,a,b)
                    if hit is not None:hits.append(dict(object=o.name,level_BU=h,xyz=hit))
            rows.append(dict(building=key,lateral_BU=off,stations=count,
                paved_hits=sum(p is not None for p in pp),ground_end_BU=gg[-1],surface_end_BU=z[-1],
                max_surface_step_BU=max(abs(a-b) for a,b in zip(z,z[1:])),
                max_ground_step_BU=max(abs(a-b) for a,b in zip(gg,gg[1:])),visual_ray_hits=hits))
    return rows

def render(path,root,label,expected):
    assert grade.sha(path)==expected
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    scene=bpy.context.scene
    rows=survey()
    print("V13_APPROACH_SURVEY",json.dumps(dict(phase=label,rows=rows),sort_keys=True),flush=True)
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8
    scene.cycles.seed=29;scene.cycles.use_animated_seed=False;scene.cycles.use_denoising=False
    scene.render.resolution_x=W;scene.render.resolution_y=H;scene.render.resolution_percentage=100
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.color_depth="8";scene.render.use_file_extension=True
    frames={}
    for key,eye,aim,lens in CAMERAS:
        d=bpy.data.cameras.new("QA_"+key);o=bpy.data.objects.new("QA_"+key,d);scene.collection.objects.link(o)
        o.location=eye;o.rotation_euler=(Vector(aim)-o.location).to_track_quat("-Z","Y").to_euler();d.lens=lens;d.clip_end=300
        scene.camera=o
        dest=root/f"{label}_{key}.png";scene.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True)
        assert dest.is_file() and dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        img=bpy.data.images.load(str(dest),check_existing=False)
        try:
            assert tuple(img.size)==(W,H)
            px=np.empty(W*H*4,dtype=np.float32);img.pixels.foreach_get(px)
            assert np.isfinite(px).all()
            px=px.reshape(H,W,4)[:,:,:3].copy()
            assert float(px.max()-px.min())>.01
            frames[key]=px
        finally:bpy.data.images.remove(img)
        print("V13_GRADE_RENDER_FRAME",json.dumps(dict(phase=label,camera=key,png_sha256=grade.sha(dest),native_sha256=expected,width=W,height=H)),flush=True)
    assert grade.sha(path)==expected
    return rows,frames

def main(source,receipt,root):
    root.mkdir(parents=True,exist_ok=False)
    candidate=root/"candidate.blend"
    # Prior candidate was ephemeral. Reproduce exact already verified patch.
    grade.main(source,receipt,candidate)
    new_sha=grade.sha(candidate)
    a,old=render(source,root,"before",grade.SOURCE)
    b,new=render(candidate,root,"after",new_sha)
    assert len(a)==len(b)==20 and sum(x["stations"] for x in a)==890==sum(x["stations"] for x in b)
    for key in old:
        delta=np.abs(old[key]-new[key])
        print("V13_GRADE_IMAGE_DELTA",json.dumps(dict(camera=key,rgb_mae=float(delta.mean()),
              changed_pixels=int((delta.max(axis=2)>2/255).sum()),pixels=W*H)),flush=True)
    print("V13_GRADE_SCENIC_COMPARISON_COMPLETE",json.dumps(dict(rendered_frames=6,approach_station_count_per_phase=890,
          diagnostic_ray_lines_per_phase=60,candidate_sha256=new_sha,source_sha256=grade.SOURCE,
          status="TECHNICAL_RENDER_AND_VISUAL_RAY_DIAGNOSTIC_NOT_G2_G4")),flush=True)

if __name__=="__main__":
    main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
