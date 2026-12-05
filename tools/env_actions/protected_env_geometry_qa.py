"""Read-only native environment QA: actual evaluated world-space triangles.
Synthetic selftest on hosted Blender; real source/candidate usage requires reviewed
private profile and owner scope. No mesh edit, save, network or publication.
"""
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def require(ok, message):
    if not ok:
        raise ValueError(message)


def world_triangles(obj, dg, selected=None):
    """Use Blender's evaluated loop triangles, never an invented triangle fan.
    Vertex-index selection is permitted only when evaluated topology matches source.
    """
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        require(mesh is not None, "missing evaluated mesh")
        if selected is not None:
            original = obj.data
            require(len(mesh.vertices)==len(original.vertices)
                    and len(mesh.polygons)==len(original.polygons)
                    and all(tuple(a.vertices)==tuple(b.vertices)
                            for a,b in zip(mesh.polygons,original.polygons)),
                    "evaluated topology cannot be mapped to leaf indices")
        mesh.calc_loop_triangles()
        verts = [ev.matrix_world @ v.co for v in mesh.vertices]
        polys = [tuple(t.vertices) for t in mesh.loop_triangles
                 if selected is None or all(i in selected for i in t.vertices)]
        if selected is not None:
            require(not any(any(i in selected for i in t.vertices)
                            and not all(i in selected for i in t.vertices)
                            for t in mesh.loop_triangles), "selection crosses triangle boundary")
        require(bool(polys), "empty triangle set")
        used = sorted(set(i for tri in polys for i in tri))
        remap = {i:j for j,i in enumerate(used)}
        return [verts[i] for i in used], [tuple(remap[i] for i in tri) for tri in polys]
    finally:
        ev.to_mesh_clear()


def bvh(data):
    verts, tris = data
    return BVHTree.FromPolygons(verts, tris, all_triangles=True, epsilon=0.0)


def contact(a,b):
    """Intersections, not a percentage rank or fabricated signed distance.
    BVH overlap is triangulated surface intersection evidence, not welded topology.
    The vertex samples are diagnostic upper bounds, not exact surface distance.
    """
    av,at=a; bv,bt=b
    x,y=bvh(a),bvh(b)
    pairs=x.overlap(y)
    ds=[y.find_nearest(v)[3] for v in av]+[x.find_nearest(v)[3] for v in bv]
    require(all(d is not None and math.isfinite(d) for d in ds),"invalid nearest sample")
    return {"triangle_pairs":len(pairs),"a_contact_triangles":len({i for i,j in pairs}),
            "b_contact_triangles":len({j for i,j in pairs}),"sample_min_distance_m":min(ds),
            "surface_intersection":bool(pairs),"welded_topology":"NOT_TESTED"}


def forest_report(scene, contract):
    dg=bpy.context.evaluated_depsgraph_get()
    objs=bpy.data.objects
    leaf=objs.get(contract["leaf_object"]); stem=objs.get(contract["stem_object"])
    connector=objs.get(contract["connector_object"])
    require(all(o and o.type=="MESH" for o in (leaf,stem,connector)),"target mesh missing")
    selected=set(contract["leaf_vertex_indices"])
    require(len(selected)==len(contract["leaf_vertex_indices"]) and
            all(type(i) is int and 0<=i<len(leaf.data.vertices) for i in selected),"invalid leaf index")
    ld=world_triangles(leaf,dg,selected)
    sd=world_triangles(stem,dg); cd=world_triangles(connector,dg)
    stem_contact=contact(cd,sd); leaf_contact=contact(cd,ld)
    stones=[]
    require(isinstance(contract["stone_objects"],list) and contract["stone_objects"],"stone inventory missing")
    for name in contract["stone_objects"]:
        ob=objs.get(name)
        require(ob and ob.type=="MESH","stone missing")
        rd=world_triangles(ob,dg)
        stones.append({"object":name,"connector":contact(cd,rd),"leaf":contact(ld,rd)})
    # A positive surface intersection with stone is a defect. Absence is not proof
    # against complete containment in a closed solid; do not claim full clearance.
    state=("SURFACE_CONTACT_OBSERVED" if stem_contact["surface_intersection"] and leaf_contact["surface_intersection"]
           and not any(x["connector"]["surface_intersection"] or x["leaf"]["surface_intersection"] for x in stones)
           else "HOLD")
    return {"state":state,"leaf_triangles":len(ld[1]),"stem_triangles":len(sd[1]),
            "connector_triangles":len(cd[1]),"stem_contact":stem_contact,"leaf_contact":leaf_contact,
            "stone_tests":stones,"closed_solid_containment":"NOT_TESTED","G2":"NOT_RUN","LOD":"NOT_RUN"}


def hash_mesh(obj,dg):
    """Exact numeric evaluated world geometry, topology, slot names, UV and visibility."""
    h=hashlib.sha256()
    def put(value):
        raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        h.update(struct.pack("<Q",len(raw)));h.update(raw)
    put([obj.type,[[float(v) for v in row] for row in obj.matrix_world],
         obj.hide_render,obj.hide_viewport, sorted(c.name for c in obj.users_collection)])
    if obj.type=="MESH":
        ev=obj.evaluated_get(dg); m=ev.to_mesh()
        try:
            put([len(m.vertices),len(m.edges),len(m.polygons),len(m.loops)])
            for v in m.vertices: put(tuple(float(x) for x in ev.matrix_world @ v.co))
            for e in m.edges: put(tuple(e.vertices))
            for f in m.polygons: put([tuple(f.vertices),f.material_index,f.use_smooth])
            put([slot.material.name if slot.material else None for slot in ev.material_slots])
            for layer in m.uv_layers:
                put(layer.name)
                for uv in layer.data:put(tuple(float(x) for x in uv.uv))
        finally:ev.to_mesh_clear()
    return h.hexdigest()


def village_snapshot(contract):
    dg=bpy.context.evaluated_depsgraph_get()
    target=bpy.data.objects.get(contract["aftermath_object"])
    peaceful=bpy.data.objects.get(contract["peaceful_object"])
    require(target and peaceful and target!=peaceful and target.type=="MESH","village objects missing")
    tree=bvh(world_triangles(target,dg))
    probes=[]
    require(len(contract["interior_probes"])>=5,"insufficient hollow probes")
    for xy in contract["interior_probes"]:
        origin=Vector((xy[0],xy[1],contract["ray_start_z"]))
        loc,_,_,_=tree.ray_cast(origin,Vector((0,0,-1)),contract["ray_length"])
        probes.append(None if loc is None else float(loc.z))
    return {"objects":{o.name:hash_mesh(o,dg) for o in bpy.data.objects},
            "target":target.name,"peaceful":peaceful.name,"interior_ray_hit_z":probes}


def compare_village(before,after,contract):
    target=contract["aftermath_object"]; prefix=contract["new_object_prefix"]
    require(before["target"]==after["target"]==target and
            before["peaceful"]==after["peaceful"]==contract["peaceful_object"],"identity drift")
    old,new=before["objects"],after["objects"]
    require(target in old and target in new and old[target]!=new[target],"no target delta")
    missing=set(old)-set(new)
    changed=sorted(k for k in old if k in new and old[k]!=new[k] and k!=target)
    added=sorted(set(new)-set(old))
    bad_added=[k for k in added if not k.startswith(prefix)]
    lo,hi=contract["floor_hit_range"]
    before_hits=before["interior_ray_hit_z"]; after_hits=after["interior_ray_hit_z"]
    require(len(before_hits)==len(after_hits)==len(contract["interior_probes"]),"probe count drift")
    floor=lambda z:z is not None and lo<=z<=hi
    b=sum(floor(z) for z in before_hits); a=sum(floor(z) for z in after_hits)
    minimum=contract["minimum_floor_hits"]
    require(type(minimum) is int and 1<=minimum<=len(after_hits),"invalid probe minimum")
    ok=not missing and not changed and not bad_added and a>=minimum and a>b
    return {"state":"LOCAL_HOLLOW_QA_PASS" if ok else "HOLD","missing_objects":sorted(missing),
            "changed_protected_objects":changed,"unexpected_new_objects":bad_added,
            "added_objects":added,"floor_hits_before":b,"floor_hits_after":a,
            "total_probes":len(after_hits),"collision":"NOT_RUN","scene_32_views":"NOT_RUN","G2":"NOT_RUN"}


def render_village(contract,out,label):
    """Registered cameras supplied by reviewed private profile. No scene save."""
    scene=bpy.context.scene
    require(label in ("before","after") and len(contract["views"])==2,"camera registry")
    scene.render.engine="CYCLES";scene.cycles.samples=8;scene.cycles.use_denoising=True
    scene.render.resolution_x=640;scene.render.resolution_y=360;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    p=bpy.data.objects[contract["peaceful_object"]]; a=bpy.data.objects[contract["aftermath_object"]]
    parts=[o for o in bpy.data.objects if o.name.startswith(contract["new_object_prefix"])]
    hidden=[bpy.data.objects.get(n) for n in contract["phase_hidden_objects"]]
    require(all(o and o not in (a,p) and o not in parts for o in hidden),"phase visibility inventory")
    for phase in ("peaceful","aftermath"):
        af=phase=="aftermath";p.hide_render=af;a.hide_render=not af
        for c in a.users_collection:
            c.hide_render=False
            require(all(o in (a,p) or o in parts or o in hidden for o in c.objects),"unreviewed phase collection member")
        for o in hidden:o.hide_render=True
        for o in parts:o.hide_render=not af
        for i,v in enumerate(contract["views"]):
            camera=bpy.data.cameras.new("registered_QA");camera.lens=float(v["lens_mm"])
            obj=bpy.data.objects.new("registered_QA",camera);scene.collection.objects.link(obj)
            obj.location=Vector(v["location"]);obj.rotation_euler=(Vector(v["target"])-obj.location).to_track_quat("-Z","Y").to_euler()
            scene.camera=obj
            dest=out/(f"{label}_{phase}_{i}.png")
            require(not dest.exists(),"render already exists")
            scene.render.filepath=str(dest)
            bpy.ops.render.render(write_still=True)
            require(dest.is_file() and dest.stat().st_size>0,"render missing")
            bpy.data.objects.remove(obj,do_unlink=True);bpy.data.cameras.remove(camera)


def selftest():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    def cube(name,loc,scale):
        bpy.ops.mesh.primitive_cube_add(size=2,location=loc)
        o=bpy.context.object;o.name=name;o.scale=scale;return o
    def plane(name,z):
        bpy.ops.mesh.primitive_plane_add(size=2,location=(0,0,z))
        o=bpy.context.object;o.name=name;return o
    stem=cube("stem",(0,0,0),(0.2,0.2,0.5))
    leaf=plane("leaf",0.8)
    connector=cube("connector",(0,0,0.65),(0.08,0.08,0.25))
    stone=cube("stone",(3,0,0),(0.5,0.5,0.5))
    contract={"leaf_object":"leaf","stem_object":"stem","connector_object":"connector",
              "leaf_vertex_indices":list(range(4)),"stone_objects":["stone"]}
    bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="SURFACE_CONTACT_OBSERVED"
    connector.location.z=1.4;bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="HOLD"
    connector.location.z=0.65;stone.location=(0,0,0.85);bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="HOLD"
    # Topology-changing evaluation must never be indexed as the original leaf.
    mod=leaf.modifiers.new("subdivide","SUBSURF");mod.levels=1
    bpy.context.view_layer.update()
    try:forest_report(bpy.context.scene,contract)
    except ValueError:pass
    else:raise AssertionError("topology change accepted")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    target=cube("burnt",(0,0,1),(1,1,1))
    peaceful=cube("peaceful",(4,0,1),(1,1,1))
    c={"aftermath_object":"burnt","peaceful_object":"peaceful","new_object_prefix":"aftermath-",
       "interior_probes":[[-0.5,-0.5],[-0.5,0.5],[0,0],[0.5,-0.5],[0.5,0.5]],
       "ray_start_z":4,"ray_length":8,"floor_hit_range":[-0.01,0.05],"minimum_floor_hits":5}
    bpy.context.view_layer.update();before=village_snapshot(c)
    target.scale.z=0.01;target.location.z=0.01;bpy.context.view_layer.update()
    after=village_snapshot(c)
    assert compare_village(before,after,c)["state"]=="LOCAL_HOLLOW_QA_PASS"
    peaceful.location.x+=0.1;bpy.context.view_layer.update()
    assert compare_village(before,village_snapshot(c),c)["state"]=="HOLD"
    peaceful.location.x-=0.1;bpy.context.view_layer.update()
    cube("unexpected",(9,0,0),(1,1,1));bpy.context.view_layer.update()
    assert compare_village(before,village_snapshot(c),c)["state"]=="HOLD"
    print("ENV_EVALUATED_GEOMETRY_SELFTEST_PASS 7")

def render_fixture(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    # Explicit phase-only collection. The peaceful object lives separately.
    col=bpy.data.collections.new("raid-fixture");scene.collection.children.link(col)
    bpy.ops.mesh.primitive_cube_add(size=2)
    a=bpy.context.object;a.name="burnt";a.scale.z=.4
    for c in list(a.users_collection):c.objects.unlink(a)
    col.objects.link(a)
    bpy.ops.mesh.primitive_cube_add(size=2)
    p=bpy.context.object;p.name="peaceful";p.scale.z=1.0
    scene.world=bpy.data.worlds.new("fixture world");scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.65,.65,.65,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=1
    c={"aftermath_object":"burnt","peaceful_object":"peaceful","new_object_prefix":"aftermath-",
       "phase_hidden_objects":[],"views":[{"location":[4,-6,4],"target":[0,0,0],"lens_mm":35},
                                         {"location":[-4,-6,3],"target":[0,0,0],"lens_mm":35}]}
    out.mkdir(parents=True,exist_ok=False)
    render_village(c,out,"before")
    a.scale.z=.15
    render_village(c,out,"after")
    names={f.name for f in out.iterdir()}
    assert names=={f"{l}_{p}_{i}.png" for l in ("before","after") for p in ("peaceful","aftermath") for i in range(2)}
    for i in range(2):
        def digest(name):
            data=(out/name).read_bytes();assert data.startswith(b"\x89PNG\r\n\x1a\n")
            return hashlib.sha256(data).hexdigest()
        assert digest(f"before_aftermath_{i}.png")!=digest(f"after_aftermath_{i}.png")
    print("ENV_REGISTERED_RENDER_FIXTURE_PASS 8")


def main():
    args=sys.argv[sys.argv.index("--")+1:]
    if args==["selftest"]:selftest();return
    if len(args)==2 and args[0]=="render-fixture":render_fixture(Path(args[1]));return
    mode,contract_file,outfile=args[:3]
    c=json.loads(Path(contract_file).read_text());out=Path(outfile)
    if mode=="forest":report=forest_report(bpy.context.scene,c)
    elif mode=="village-snapshot":report=village_snapshot(c)
    elif mode=="village-compare":report=compare_village(json.loads(Path(args[3]).read_text()),json.loads(Path(args[4]).read_text()),c)
    elif mode=="village-render":
        render_village(c,out,args[3]);return
    else:raise ValueError("unknown QA mode")
    with out.open("x") as f:json.dump(report,f,indent=2,allow_nan=False)


if __name__=="__main__":main()
