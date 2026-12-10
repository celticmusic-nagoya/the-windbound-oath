"""Representative LOD1 shader bake / GLB roundtrip. Two objects, not full asset."""
import sys,json,struct,hashlib
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import probe_home_lod1 as lod
import restore_home_textures_lod_input as pack
EXPECTED="208bcfe1bb3acb57252ed4dadeb7b6f2abe6260b2c913a4cd5d4620d1b8b2005"
NAMES=("GEO_AIDANHOUSE_MASONRY_FRONT","GEO_AIDANHOUSE_SLATES_FRONT")
SIZE=2048
def select(o):
    bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
def pixels(im):
    p=np.empty(SIZE*SIZE*4,dtype=np.float32);im.pixels.foreach_get(p)
    p=p.reshape(SIZE,SIZE,4)
    assert np.isfinite(p).all()
    return p
def image(name,kind):
    im=bpy.data.images.new(name,width=SIZE,height=SIZE,alpha=False,float_buffer=False)
    im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
    return im
def bake(o,kind,materials,root):
    im=image(o.name+"_"+kind,kind)
    # One shared target image for all material slots on this mesh.
    states=[]
    for m in materials:
        t=m.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        target=t.nodes.new("ShaderNodeTexImage");target.image=im;t.nodes.active=target
        link=out.inputs["Surface"].links[0].from_socket
        em=None
        if kind!="Normal":
            em=t.nodes.new("ShaderNodeEmission")
            if kind=="MASK":em.inputs["Color"].default_value=(1,1,1,1)
            else:
                s=bs.inputs[kind]
                if s.is_linked:t.links.new(s.links[0].from_socket,em.inputs["Color"])
                elif kind=="Roughness":
                    v=s.default_value;em.inputs["Color"].default_value=(v,v,v,1)
                else:em.inputs["Color"].default_value=s.default_value
            t.links.new(em.outputs[0],out.inputs["Surface"])
        states.append((t,out,link,em,target))
    select(o)
    try:
        result=bpy.ops.object.bake(type="NORMAL" if kind=="Normal" else "EMIT",
                                  margin=0 if kind=="MASK" else 4,
                                  use_clear=True,uv_layer="QA_BAKE")
        assert "FINISHED" in result
        data=pixels(im)
        if kind=="MASK":return im,data
        dest=root/(o.name+"_"+kind.replace(" ","_")+".png")
        im.filepath_raw=str(dest);im.file_format="PNG";im.save()
        assert dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        im.pack()
        return im,data
    finally:
        for t,out,link,em,target in states:
            if em is not None:
                t.nodes.remove(em);t.links.new(link,out.inputs["Surface"])
            t.nodes.remove(target)
def process(o,root):
    # Keep original source UV explicitly connected in temporary material copies.
    assert o.data.uv_layers.get("UVMap") and o.data.users==1
    originals=list(o.data.materials);copies=[]
    for i,m in enumerate(originals):
        mc=m.copy();o.data.materials[i]=mc;copies.append(mc)
        t=mc.node_tree;uv=t.nodes.new("ShaderNodeUVMap");uv.uv_map="UVMap"
        for n in list(t.nodes):
            if n.type=="TEX_COORD":
                for link in list(n.outputs["UV"].links):t.links.new(uv.outputs["UV"],link.to_socket)
            if n.type=="NORMAL_MAP" and n.space=="TANGENT":n.uv_map="UVMap"
        bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        for key in ("Metallic","Transmission Weight","Emission Strength"):
            s=bs.inputs[key];assert not s.is_linked and abs(float(s.default_value))<1e-7,(m.name,key)
    atlas=o.data.uv_layers.new(name="QA_BAKE",do_init=False);o.data.uv_layers.active=atlas;atlas.active_render=True
    select(o);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.004,area_weight=.15)
    bpy.ops.object.mode_set(mode="OBJECT")
    atlas=o.data.uv_layers["QA_BAKE"] # reacquire RNA handle after edit-mode topology/UV operation
    uv=np.empty(len(o.data.loops)*2,dtype=np.float32);atlas.data.foreach_get("uv",uv)
    assert np.isfinite(uv).all() and uv.min()>=-1e-5 and uv.max()<=1+1e-5
    mask_im,mask_data=bake(o,"MASK",copies,root)
    mask=mask_data[:,:,:3].mean(axis=2)>.5
    count=int(mask.sum());assert count>SIZE*SIZE*.02
    bpy.data.images.remove(mask_im);del mask_data
    imgs={};stats={}
    for kind in ("Base Color","Roughness","Normal"):
        im,data=bake(o,kind,copies,root);imgs[kind]=im
        vals=data[mask,:3]
        stats[kind]=dict(min=float(vals.min()),max=float(vals.max()),mean=vals.mean(axis=0).tolist(),std=vals.std(axis=0).tolist(),
                         sha256=pack.sha(Path(im.filepath_raw)))
        assert float(vals.max())>.01
        del data,vals
    assert max(stats["Base Color"]["std"])>.003 and stats["Roughness"]["mean"][0]>.1
    assert stats["Normal"]["mean"][2]>.4
    # New glTF-compatible material; no procedural nodes or unsupported shader functions.
    m=bpy.data.materials.new(o.name+"_QA_BAKED_PBR");m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
    bs.inputs["Metallic"].default_value=0
    uvnode=t.nodes.new("ShaderNodeUVMap");uvnode.uv_map="QA_BAKE"
    for kind,im in imgs.items():
        n=t.nodes.new("ShaderNodeTexImage");n.image=im;t.links.new(uvnode.outputs["UV"],n.inputs["Vector"])
        if kind=="Normal":
            nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="QA_BAKE";t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        elif kind=="Roughness":
            sep=t.nodes.new("ShaderNodeSeparateColor");t.links.new(n.outputs["Color"],sep.inputs["Color"]);t.links.new(sep.outputs["Green"],bs.inputs["Roughness"])
        else:t.links.new(n.outputs["Color"],bs.inputs[kind])
    o.data.materials.clear();o.data.materials.append(m)
    for f in o.data.polygons:f.material_index=0
    # Layer collection mutations invalidate previously held RNA UV-layer references.
    assert "UVMap" in o.data.uv_layers and "QA_BAKE" in o.data.uv_layers
    o.data.uv_layers.remove(o.data.uv_layers["UVMap"])
    o.data.uv_layers.active=o.data.uv_layers["QA_BAKE"];o.data.uv_layers["QA_BAKE"].active_render=True
    for mc in copies:bpy.data.materials.remove(mc)
    result=dict(object=o.name,triangles=lod.tris(o),original_materials=[x.name for x in originals],atlas_size=SIZE,covered_pixels=count,coverage=count/(SIZE*SIZE),maps=stats)
    print("HOME_PBR_BAKE_OBJECT",json.dumps(result),flush=True)
    return result
def glb_info(path):
    raw=path.read_bytes();magic,ver,total=struct.unpack_from("<4sII",raw);assert magic==b"glTF" and ver==2 and total==len(raw)
    n,k=struct.unpack_from("<I4s",raw,12);assert k==b"JSON"
    g=json.loads(raw[20:20+n]);a=g["accessors"];prims=[p for m in g["meshes"] for p in m["primitives"]]
    assert len(g["materials"])==2 and len(prims)==2
    assert all(p.get("mode",4)==4 and "TEXCOORD_0" in p["attributes"] and "NORMAL" in p["attributes"] for p in prims)
    for m in g["materials"]:
        pbr=m["pbrMetallicRoughness"];assert "baseColorTexture" in pbr and "metallicRoughnessTexture" in pbr and "normalTexture" in m
    assert all("bufferView" in im and "uri" not in im for im in g["images"])
    assert all("uri" not in b for b in g["buffers"])
    tris=sum(a[p["indices"]]["count"]//3 for p in prims)
    return dict(triangles=tris,materials=len(g["materials"]),meshes=len(g["meshes"]),primitives=len(prims),embedded_images=len(g["images"]),bytes=len(raw),sha256=pack.sha(path))
def main(source,ledger,contract,root):
    candidate=lod.main(source,ledger,contract,root,render_view=False)
    assert pack.sha(candidate)==EXPECTED
    before=pack.snapshot();graph=pack.graph()
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=1
    scene.render.bake.use_selected_to_active=False
    objs=[bpy.data.objects[n] for n in NAMES];rows=[process(o,root) for o in objs]
    after=pack.snapshot()
    assert all(after[n]==before[n] for n in before if n not in NAMES)
    for n in NAMES:
        # transforms, vertex position, connectivity and polygon topology unchanged
        assert after[n][:7]==before[n][:7]
    assert pack.sha(candidate)==EXPECTED
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    path=root/"HOME_LOD1_PBR_TWO_MESH_PROBE.glb"
    assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,export_materials="EXPORT")
    report=glb_info(path);assert report["triangles"]==sum(r["triangles"] for r in rows)==10578
    existing=set(bpy.data.objects)
    assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
    imported=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"]
    assert len(imported)==2 and sum(lod.tris(o) for o in imported)==10578
    imported.sort(key=lambda o:lod.tris(o));orig=sorted(objs,key=lod.tris)
    delta=max(float(np.abs(a-b).max()) for x,y in zip(orig,imported) for a,b in zip(lod.bounds(x),lod.bounds(y)))
    assert delta<1e-4
    assert pack.sha(candidate)==EXPECTED and pack.sha(source)==pack.SOURCE
    print("HOME_PBR_GLB_PROBE",json.dumps(dict(report=report,objects=rows,imported_meshes=len(imported),max_world_aabb_delta_BU=delta,source_sha256=pack.SOURCE,lod1_sha256=EXPECTED,scope="TWO_MESH_TECHNICAL_PROBE_NOT_FULL_GAME_ASSET")),flush=True)
    print("HOME_PBR_GLB_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
