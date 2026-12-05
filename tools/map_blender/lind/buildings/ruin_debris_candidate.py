"""Provisional fallen slate / charred timber debris inside blocked building shells.
Read-only toward previous assets. Technical visual contact, not terrain/navigation certification.
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from collections import Counter
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_village_buildings as kit
import state_fixed_candidate as fixed
import state_compare as qa
import state_render_candidate as render
import ruin_roof_candidate as ruin

KEYS=("inn","shop","house_a","house_b","house_c","storage")


def bounds(points):
    return tuple(min(p[i] for p in points) for i in range(3)),tuple(max(p[i] for p in points) for i in range(3))


def overlap(a,b,gap=0.0):
    return all(a[0][i]<b[1][i]+gap and b[0][i]<a[1][i]+gap for i in range(3))


def world_mesh(ob):
    return [tuple(ob.matrix_world@v.co) for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons]


def mesh_hash(ob):
    return qa.geometry_hash(*world_mesh(ob))


def inventory(exclude=None):
    return {ob.name:mesh_hash(ob) for ob in bpy.context.scene.objects if ob.type=="MESH" and ob.name!=exclude}


def surface_z(ob, point, z):
    inv=ob.matrix_world.inverted()
    origin=inv@Vector((point[0],point[1],z))
    direction=inv.to_3x3()@Vector((0,0,-1))
    hit,loc,normal,_=ob.ray_cast(origin,direction,distance=2.0)
    if not hit:
        return None
    return (ob.matrix_world@loc).z


def fit_debris(b, floor):
    # Existing interior consists of floor, charred beams, and non-emissive
    # overlay. Six faces per box. Only the actual visible support plane is used.
    buf=b.parts["interior"]
    assert len(buf.faces)%6==0 and all(len(f)==4 for f in buf.faces)
    solids=[]
    for i in range(0,len(buf.faces),6):
        bb=bounds([buf.verts[j] for f in buf.faces[i:i+6] for j in f])
        if bb[1][2]>b.ffl+.031:
            solids.append(bb)
    W,D=b.Wc/2-b.t-.32,b.Dc/2-b.t-.32
    rng=random.Random(87131+b.spec["index"]*100)
    placed=[]; vertices=[]; faces=[]; roles=[]; samples=[]
    # small clusters, not a full covering layer; dimensions are provisional.
    target=max(12,min(40,round(b.Wc*b.Dc*.36)))
    for attempt in range(3000):
        if len(placed)==target:
            break
        charred=len(placed)%5==0
        length=rng.uniform(.38,.78) if charred else rng.uniform(.16,.38)
        width=rng.uniform(.075,.13) if charred else rng.uniform(.11,.23)
        thickness=rng.uniform(.07,.10) if charred else rng.uniform(.018,.034)
        x,y=rng.uniform(-W,W),rng.uniform(-D,D)
        angle=rng.uniform(0,2*math.pi)
        c,s=math.cos(angle),math.sin(angle)
        outline=[(-.5,-.5),(.36,-.5),(.5,-.13),(.43,.5),(-.5,.35)]
        if charred:
            outline=[(-.5,-.5),(.5,-.5),(.40,.18),(.5,.5),(-.5,.5)]
        local=[(x+c*u*length-s*v*width,y+s*u*length+c*v*width) for u,v in outline]
        if any(abs(u)>W or abs(v)>D for u,v in local):
            continue
        xy=[b.M@Vector((u,v,0)) for u,v in local]
        # All bottom vertices plus the centroid must contact one common plane.
        probe=xy+[sum(xy,Vector())/len(xy)]
        zs=[surface_z(floor,p,b.ffl+.15) for p in probe]
        if any(z is None or abs(z-(b.ffl+.03))>0.0001 for z in zs):
            continue
        z=sum(zs)/len(zs)
        vv=[(p.x,p.y,z) for p in xy]+[(p.x,p.y,z+thickness*(.76+.24*rng.random())) for p in xy]
        bb=bounds(vv)
        if any(overlap(bb,v,.025) for v in solids+placed):
            continue
        off=len(vertices); n=len(xy)
        ff=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        vertices.extend(vv); faces.extend(tuple(off+i for i in f) for f in ff)
        roles.extend([1 if charred else 0]*len(ff))
        samples.extend((p.x,p.y,z) for p in probe)
        placed.append(bb)
    assert len(placed)==target,(b.key,"placement shortage",len(placed),target)
    return vertices,faces,roles,samples,placed


def verify_native(path,sha,name,floor_name,prior,samples,expected_hash):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    assert qa.sha_file(path)==sha
    assert inventory(name)==prior, "existing mesh changed"
    ob=bpy.context.scene.objects[name]; floor=bpy.context.scene.objects[floor_name]
    assert mesh_hash(ob)==expected_hash
    v,f=world_mesh(ob)
    edges=Counter(tuple(sorted((p[i],p[(i+1)%len(p)]))) for p in f for i in range(len(p)))
    assert all(n==2 for n in edges.values()),"open or non-manifold shard"
    assert all(math.isfinite(x) for p in v for x in p)
    gaps=[abs(surface_z(floor,p,p[2]+.15)-p[2]) for p in samples]
    assert max(gaps)<.0001
    # Surface intersection test with every original render mesh except the
    # intended support mesh (beam separation was checked by expanded AABB).
    tree=BVHTree.FromPolygons([Vector(p) for p in v],f,all_triangles=False)
    for other in bpy.context.scene.objects:
        if other.type!="MESH" or other.name in (name,floor_name) or other.hide_render:
            continue
        vv,ff=world_mesh(other)
        if overlap(bounds(v),bounds(vv)):
            t=BVHTree.FromPolygons([Vector(p) for p in vv],ff,all_triangles=False)
            assert not tree.overlap(t),(name,other.name,"surface intersection")
    return max(gaps),len(v),len(f)


def render_frame(root,path,sha,key,label,cfg,c):
    assert qa.sha_file(path)==sha
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    for ob in bpy.context.scene.objects:
        if ob.type=="LIGHT": ob.hide_render=True
    kit.setup_render(cfg,render.WIDTH,render.HEIGHT,8)
    scene=bpy.context.scene; scene.cycles.use_denoising=False
    scene.render.image_settings.color_depth="8"
    kit.add_lighting("peaceful")
    data=bpy.data.cameras.new("DEBRIS_COMPARE"); data.type="ORTHO"; data.ortho_scale=c["ortho_scale"]
    data.clip_start=c["clip_start"]; data.clip_end=c["clip_end"]
    cam=bpy.data.objects.new("DEBRIS_COMPARE",data); scene.collection.objects.link(cam)
    cam.matrix_world=Matrix(c["matrix_world"]); scene.camera=cam
    scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
    out=root/f"{key}_{label}.png"; elapsed=kit.render_to(str(out))
    px=render.pixels(out)
    assert (px[:,:,3]>.5).any()
    assert qa.sha_file(path)==sha
    return px,dict(png_sha256=qa.sha_file(out),render_seconds=elapsed)


def main(root):
    root.mkdir(parents=True,exist_ok=False)
    cfg,info=kit.kit_config.load_config(kit.REPO); assert not info["fallback_used"]
    kit.KR.gable_roof=ruin.collapsed_roof
    try:
        for key in KEYS:
            kit.reset_scene()
            b=kit.Building(key,cfg,"peaceful"); b.build()
            persistent={k:fixed.snapshot(b.parts[k],b.mats) for k in fixed.FIXED}
            kit.reset_scene()
            b=kit.Building(key,cfg,"ruin"); b.build()
            for k in fixed.FIXED: fixed.apply_fixed(b.parts[k],b.mats,persistent[k])
            assert all(p[3]["door_state"]=="blocked" for p in b.anchors if p[3].get("anchor_kind")=="door")
            objs=b.emit()
            bpy.context.view_layer.update()
            floor=next(o for o in objs if "_FLOORS_" in o.name)
            floor_name=floor.name
            prior=inventory()
            points=[tuple(o.matrix_world@Vector(p)) for o in objs for p in o.bound_box]
            before=root/f"{key}_before.blend"; bpy.ops.wm.save_as_mainfile(filepath=str(before),compress=True)
            before_sha=qa.sha_file(before)
            v,f,roles,samples,boxes=fit_debris(b,floor)
            name="GEO_"+b.bid+"_RUIN_DEBRIS"
            me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.update()
            ob=bpy.data.objects.new(name,me)
            col=bpy.data.collections.new("RUIN_DEBRIS_"+b.bid); bpy.context.scene.collection.children.link(col); col.objects.link(ob)
            me.materials.append(b.mats["slate"]); me.materials.append(b.mats["charred"])
            uv=me.uv_layers.new(name="UVMap")
            attr=me.attributes.new("piece_rand","FLOAT","FACE")
            for poly,role in zip(me.polygons,roles):
                poly.material_index=role
                attr.data[poly.index].value=((poly.index//7)*0.61803398875)%1
                for li in poly.loop_indices:
                    p=me.vertices[me.loops[li].vertex_index].co
                    uv.data[li].uv=(p.x*2,p.y*2)
            bpy.context.view_layer.update()
            assert inventory(name)==prior
            expected=mesh_hash(ob)
            after=root/f"{key}_after.blend"; bpy.ops.wm.save_as_mainfile(filepath=str(after),compress=True)
            after_sha=qa.sha_file(after)
            gap,nv,nf=verify_native(after,after_sha,name,floor_name,prior,samples,expected)
            assert qa.sha_file(before)==before_sha
            c=qa.shared_camera(points+v,render.WIDTH,render.HEIGHT)
            a,ar=render_frame(root,before,before_sha,key,"before",cfg,c)
            z,zr=render_frame(root,after,after_sha,key,"after",cfg,c)
            print("BUILD_DEBRIS_PAIR",json.dumps(dict(building=key,pieces=len(boxes),support_samples=len(samples),
                  max_visual_support_gap_m=gap,vertices=nv,faces=nf,existing_meshes_unchanged=len(prior),
                  before_native_sha256=before_sha,after_native_sha256=after_sha,debris_mesh_sha256=expected,
                  before=ar,after=zr,image_delta=render.delta(a,z),blocked_local_interior_only=True,
                  status="PROVISIONAL_VISUAL_CONTACT_NOT_WORLD_NAVIGATION"),sort_keys=True),flush=True)
        print("BUILD_DEBRIS_6_PAIRS_PASS",flush=True)
    finally:
        kit.KR.gable_roof=ruin.ORIGINAL


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
