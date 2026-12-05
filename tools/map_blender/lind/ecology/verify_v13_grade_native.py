"""Exact historical V13 local grade qualification, no artifact upload.
Input is an already existing public Actions work copy, never the protected current master.
Only run in the bounded owner workflow; temporary output and technical log only.
"""
import hashlib
import json
import math
import sys
from pathlib import Path
from array import array
import bpy
from mathutils import Matrix, Vector

SOURCE="c7abc4d59ea235be0aa785239a7b55563ad608afc9428fbd81207d282cd34691"
GROUND=("V3_village_reconstructed_patch","V8_west_grade","V9_east_grade","V10_perimeter_heightfield")
PREFIX={"house_b":"V8_GEO_DWELL02_","shop":"V9_GEO_SHOP_"}
SUFFIX={"house_b":("CHIMNEY","DRESSINGS","FLOORS","OPENINGS","PLINTH","PORCH","PROPS","RIDGE","ROOFFRAME","SLATES","TIMBER","WALLS"),
        "shop":("CHIMNEY","DRESSINGS","FLOORS","OPENINGS","PLINTH","PROPS","RIDGE","ROOFFRAME","SIGN","SLATES","TIMBER","WALLS")}

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()

def matrix(o):
    return tuple(float(v) for row in o.matrix_world for v in row)

def vertices(m):
    a=array("f",[0.0])* (3*len(m.vertices)); m.vertices.foreach_get("co",a)
    return a

def topology(m):
    loops=array("i",[0])*len(m.loops);m.loops.foreach_get("vertex_index",loops)
    starts=array("i",[0])*len(m.polygons);m.polygons.foreach_get("loop_start",starts)
    counts=array("i",[0])*len(m.polygons);m.polygons.foreach_get("loop_total",counts)
    mats=array("i",[0])*len(m.polygons);m.polygons.foreach_get("material_index",mats)
    uv={}
    for u in m.uv_layers:
        a=array("f",[0.0])*(2*len(m.loops));u.data.foreach_get("uv",a);uv[u.name]=digest(a)
    return (len(m.vertices),digest(loops),digest(starts),digest(counts),digest(mats),tuple(sorted(uv.items())),
            tuple(x.name_full if x else None for x in m.materials))

def snapshot():
    bpy.context.view_layer.update()
    return {o.name_full:(o.type,matrix(o),o.hide_render,o.hide_viewport,
            topology(o.data) if o.type=="MESH" else None,
            digest(vertices(o.data)) if o.type=="MESH" else None)
            for o in bpy.data.objects}

def support(o):
    p=[o.matrix_world@v.co for v in o.data.vertices];z=min(v.z for v in p)
    return sorted(set(tuple(v) for v in p if v.z<=z+.025))

def ground_hit(x,y):
    zs=[]
    for name in GROUND:
        o=bpy.data.objects[name];inv=o.matrix_world.inverted()
        hit,co,_,_=o.ray_cast(inv@Vector((x,y,20)),inv.to_3x3()@Vector((0,0,-1)),distance=60)
        if hit:zs.append((o.matrix_world@co).z)
    assert zs and max(zs)-min(zs)<1e-5,(x,y,"missing or discontinuous terrain")
    return max(zs)

def residuals(key):
    pts=support(bpy.data.objects[PREFIX[key]+"PLINTH"])
    gaps=[p[2]-ground_hit(p[0],p[1]) for p in pts]
    return dict(samples=len(gaps),signed_min=min(gaps),signed_max=max(gaps),max_abs=max(map(abs,gaps)))

def check_state(expected):
    actual=snapshot()
    assert set(actual)==set(expected)
    for name,a in actual.items():
        b=expected[name]
        assert a[:1]==b[:1] and a[2:]==b[2:],(name,"mesh local geometry/topology/visibility changed")
        assert max(abs(x-y) for x,y in zip(a[1],b[1]))<2e-6,(name,"transform changed")

def main(source,receipt,out):
    assert tuple(bpy.app.version)==(5,3,0)
    assert sha(source)==SOURCE and not out.exists()
    q=json.loads(receipt.read_text())
    assert q["source_native_sha256"]==SOURCE and len(q["patch"])==11
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    # No new external dependencies fetched. Fail closed if native file references
    # non-packed external textures or external libraries.
    assert not bpy.data.libraries,"external libraries"
    assert not [im for im in bpy.data.images if im.source=="FILE" and not im.packed_file],"unpacked images"
    before=snapshot()
    assert sum(x[0]=="MESH" for x in before.values())==323
    groups={}
    for key,prefix in PREFIX.items():
        groups[key]=[bpy.data.objects[prefix+s] for s in SUFFIX[key]]
        assert {o.name for o in groups[key]}=={o.name for o in bpy.data.objects if o.name.startswith(prefix)}
        for o in groups[key]:
            assert o.type=="MESH" and o.parent is None and not o.modifiers and not o.constraints
            assert max(abs(x-y) for x,y in zip(matrix(o),tuple(v for row in Matrix.Identity(4) for v in row)))<1e-7
    old_coords={n:vertices(bpy.data.objects[n].data) for n in GROUND}
    allowed={}
    for item in q["patch"]:
        n=item["mesh"];i=item["vertex_index"];o=bpy.data.objects[n]
        assert n in GROUND and o.data.users==1 and not o.modifiers and not o.constraints and o.parent is None
        assert max(abs(x-y) for x,y in zip(matrix(o),tuple(v for row in Matrix.Identity(4) for v in row)))<1e-7
        assert i not in allowed.setdefault(n,{})
        v=o.data.vertices[i];assert max(abs(x-y) for x,y in zip(v.co,item["xyz_before"]))<1e-7
        allowed[n][i]=item["delta_z_BU"]
        v.co.z+=item["delta_z_BU"]
    for n in allowed:bpy.data.objects[n].data.update()
    moved=set()
    for key,objects in groups.items():
        f=q["foundation"][key];sx,sy=f["source_xy"];dx,dy=f["target_xy"]
        transform=Matrix.Translation(Vector((dx,dy,f["building_dz_BU"])))@Matrix.Diagonal((-1,-1,1,1))@Matrix.Translation(Vector((-sx,-sy,0)))
        for o in objects:o.matrix_world=transform@o.matrix_world;moved.add(o.name)
    bpy.context.view_layer.update()
    after=snapshot();assert set(before)==set(after)
    for name,a in after.items():
        b=before[name]
        if name in moved:
            assert a[0]==b[0] and a[2:]==b[2:],(name,"non-transform change")
        elif name in allowed:
            assert a[:-1]==b[:-1],(name,"terrain non-position change")
        else:assert a==b,(name,"protected snapshot differs")
    changes=0
    for n,coords in old_coords.items():
        now=vertices(bpy.data.objects[n].data)
        for i in range(len(now)//3):
            old=coords[3*i:3*i+3];new=now[3*i:3*i+3]
            assert new[:2]==old[:2]
            if i in allowed.get(n,{}):
                assert abs(new[2]-old[2]-allowed[n][i])<1e-7;changes+=1
            else:assert new==old
    assert changes==11 and len(moved)==24
    pre={k:residuals(k) for k in PREFIX}
    for k,res in pre.items():
        f=q["foundation"][k];assert res["samples"]==f["samples"] and res["max_abs"]<=.08,(k,res)
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=False)
    output_sha=sha(out)
    bpy.ops.wm.open_mainfile(filepath=str(out),load_ui=False,use_scripts=False)
    check_state(after)
    post={k:residuals(k) for k in PREFIX}
    for k,res in post.items():
        assert res["samples"]==pre[k]["samples"] and abs(res["max_abs"]-pre[k]["max_abs"])<2e-6 and res["max_abs"]<=.08
    assert sha(source)==SOURCE and sha(out)==output_sha
    print("V13_NATIVE_GRADE_PASS",json.dumps(dict(source_sha256=SOURCE,candidate_sha256=output_sha,
          moved_mesh_objects=len(moved),edited_terrain_vertices=changes,protected_mesh_objects=323-len(moved)-len(allowed),
          before_save=pre,after_reopen=post,scope="HISTORICAL_EPHEMERAL_NATIVE_TECHNICAL_ONLY"),sort_keys=True),flush=True)

if __name__=="__main__":
    main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
