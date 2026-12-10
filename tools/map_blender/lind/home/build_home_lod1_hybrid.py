"""HOME exterior LOD1 complete hybrid: every consumer of the masonry atlas converted to shared tiles + COLOR_0.

MAP-HQ R11 (#355 7578631894): a wall-only hybrid kept the 2048 masonry atlas alive through CHIMNEY (4,422
tris), FOUNDATION (24) and PORCH (344) -> +21.3 MiB. Here all seven MASONRY-group objects are converted:
  stone (rubble / quoin) : shared HSV(rock_diff)/k map (linear-space) x COLOR_0 (texture -> surface mean bake)
  timber (porch)         : original rough_wood diff bytes with the material's UV scale baked into TVC_UV,
                           COLOR_0 = exact ramp(part_rand); derived roughness (material map-range), original normal
  mortar / terracotta    : COLOR_0 only (position-noise procedural baked per corner; bump not carried)
All other exterior groups use the qualified baked LOD1 path unchanged (MORTAR_CORE, ROOF_TRIM, TIMBER_PROPS,
LOD0-baked ROOF_SLAB, unbaked glass). Measures the complete GLB inventory (images, decoded RGBA8+mips) against
the baked baseline (run 48477141635) and renders matched views vs LOD0. Technical evidence only.
"""
import sys,json,os,math,struct,hashlib
from pathlib import Path
import bpy,bmesh
import numpy as np
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
import restore_home_textures_lod_input as pack
import probe_home_lod1 as lod
import probe_home_pbr_glb as pbr
import probe_home_atlas_compare as cmp
import build_home_lod1_baked as lb
import probe_home_tiling_vc as tv
P="GEO_AIDANHOUSE_"
TVC_OBJS=lb.GROUPS["MASONRY"]
STONE=tv.STONE;TIMBER="MAT_TIMBER_OAK_WEATHERED_A";VC_ONLY=("MAT_MORTAR_LIME_A","MAT_TERRACOTTA_A")
def log(k,d):print(k,json.dumps(d),flush=True)
def img_bytes_of(g,blob):
    out={}
    for i,im in enumerate(g["images"]):
        bv=g["bufferViews"][im["bufferView"]];o=bv.get("byteOffset",0);out[im.get("name",str(i))]=hashlib.sha256(blob[o:o+bv["byteLength"]]).hexdigest()
    return out
def glb_full(p):
    raw=p.read_bytes();n,_=struct.unpack_from("<I4s",raw,12);g=json.loads(raw[20:20+n]);o=20+n;bl,_=struct.unpack_from("<I4s",raw,o);return g,raw[o+8:o+8+bl]
def node_img(t,key):return next(n for n in t.nodes if n.type=="TEX_IMAGE" and key in n.image.name)
def convert(objs,root):
    mats={m.name for o in objs for m in o.data.materials};assert mats<=set(STONE)|{TIMBER}|set(VC_ONLY),mats
    st=bpy.data.materials[STONE[0]].node_tree
    diff=node_img(st,"_diff_").image;rough=node_img(st,"_rough_").image;nor=node_img(st,"_nor_gl_").image
    D=tv.to_lin(tv.img_px(diff)[...,:3]) if not diff.is_float else tv.img_px(diff)[...,:3];R=tv.img_px(rough)[...,0]
    rmr=next(n for n in st.nodes if n.type=="MAP_RANGE" and abs(n.inputs["To Min"].default_value-.72)<1e-6)
    rim,rsha=tv.new_image("TVC_SHARED_ROUGH",np.repeat((rmr.inputs["To Min"].default_value+(rmr.inputs["To Max"].default_value-rmr.inputs["To Min"].default_value)*R)[...,None],3,-1),"Non-Color",root)
    info={"stone":{},"timber":{}}
    M={}
    # stone: bake copies with HSV(img) -> surface mean
    for name in STONE:
        t=bpy.data.materials[name].node_tree;hs=next(n for n in t.nodes if n.type=="HUE_SAT")
        H=tv.hsv_node(D,hs.inputs["Hue"].default_value,hs.inputs["Saturation"].default_value,hs.inputs["Value"].default_value)
        meff,ntri=tv.surface_mean(objs,name,H)
        mb=bpy.data.materials[name].copy();tb=mb.node_tree;hsb=next(n for n in tb.nodes if n.type=="HUE_SAT")
        rgb=tb.nodes.new("ShaderNodeRGB");rgb.outputs[0].default_value=(*meff.tolist(),1)
        for l in list(hsb.outputs["Color"].links):tb.links.new(rgb.outputs[0],l.to_socket)
        M[name]=dict(H=H,meff=meff,bake=mb,vc=[])
    # timber: image -> white, so the bake is exactly the ramp(part_rand) tint
    tt=bpy.data.materials[TIMBER].node_tree;mp=next(n for n in tt.nodes if n.type=="MAPPING")
    assert mp.vector_type=="POINT" and all(abs(v)<1e-9 for v in mp.inputs["Location"].default_value) and all(abs(v)<1e-9 for v in mp.inputs["Rotation"].default_value)
    tscale=tuple(mp.inputs["Scale"].default_value)[:2]
    tbk=bpy.data.materials[TIMBER].copy();tbt=tbk.node_tree;di=node_img(tbt,"_diff_");w=tbt.nodes.new("ShaderNodeRGB");w.outputs[0].default_value=(1,1,1,1)
    for l in list(di.outputs["Color"].links):tbt.links.new(w.outputs[0],l.to_socket)
    for m in [M[n]["bake"] for n in STONE]+[tbk]+[bpy.data.materials[n].copy() for n in VC_ONLY]:
        t=m.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED");out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        em=t.nodes.new("ShaderNodeEmission");t.links.new(bs.inputs["Base Color"].links[0].from_socket,em.inputs["Color"]);t.links.new(em.outputs[0],out.inputs["Surface"])
        M.setdefault("_bakemats",{})[m.name.split(".")[0] if m.name.split(".")[0] in VC_ONLY else m.name]=m
    bakemap={**{n:M[n]["bake"] for n in STONE},TIMBER:tbk,**{n:M["_bakemats"][n] for n in VC_ONLY}}
    raw={}
    for o in objs:
        me=o.data;orig=[m.name for m in me.materials]
        ca=me.color_attributes.new("TVC_COLOR","BYTE_COLOR","CORNER");me.color_attributes.active_color=ca
        for i,n in enumerate(orig):me.materials[i]=bakemap[n]
        pbr.select(o);assert "FINISHED" in bpy.ops.object.bake(type="EMIT",target="VERTEX_COLORS",use_clear=True)
        c=np.empty(len(me.loops)*4,np.float32);ca.data.foreach_get("color",c);c=c.reshape(-1,4)
        mi=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get("material_index",mi);lt=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get("loop_total",lt)
        cm=np.repeat(mi,lt);raw[o.name]=(c,cm,orig)
        for i,n in enumerate(orig):
            if n in STONE:M[n]["vc"].append(c[cm==i,:3])
        # TVC_UV: stone identity, timber scaled, others copy
        uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["UVMap"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
        out=uv.copy()
        for i,n in enumerate(orig):
            if n==TIMBER:sel=cm==i;out[sel]=uv[sel]*np.array(tscale,np.float32)
        tvu=me.uv_layers.new(name="TVC_UV");tvu.data.foreach_set("uv",out.ravel())
    newmat={}
    for name in STONE:
        H=M[name]["H"];meff=M[name]["meff"];vcs=np.concatenate(M[name]["vc"])
        grid=np.linspace(.5,2.0,61);cost=[float((H/k>1).mean()+(vcs*(k/meff)>1).mean()) for k in grid];k=float(grid[int(np.argmin(cost))])
        tim,tsha=tv.new_image("TVC_SHARED_"+name.replace("MAT_",""),H/k,"sRGB",root)
        info["stone"][name]=dict(texture_sha256=tsha,k=k,surface_mean=meff.tolist(),texture_clip=float((H/k>1).mean()),colour_clip=float((vcs*(k/meff)>1).mean()))
        newmat[name]=(tex_material(name.replace("MAT_","MAT_TVC_"),tim,rim,nor,next(n for n in bpy.data.materials[name].node_tree.nodes if n.type=="NORMAL_MAP").inputs["Strength"].default_value),k,meff)
    # timber material: original diff bytes, derived roughness from its own map range
    tdi=node_img(tt,"_diff_").image;tro=node_img(tt,"_rough_").image;tno=node_img(tt,"_nor_gl_").image
    tmr=next(n for n in tt.nodes if n.type=="MAP_RANGE");Rt=tv.img_px(tro)[...,0]
    fmn,fmx,tmn,tmx=(tmr.inputs[k].default_value for k in ("From Min","From Max","To Min","To Max"))
    trim,trsha=tv.new_image("TVC_SHARED_TIMBER_ROUGH",np.repeat(np.clip(tmn+(tmx-tmn)*(Rt-fmn)/max(fmx-fmn,1e-6),0,1)[...,None],3,-1),"Non-Color",root)
    newmat[TIMBER]=(tex_material("MAT_TVC_TIMBER_OAK",tdi,trim,tno,next(n for n in tt.nodes if n.type=="NORMAL_MAP").inputs["Strength"].default_value),1.0,None)
    info["timber"]=dict(uv_scale=tscale,diff=tdi.name,rough_sha256=trsha)
    for n in VC_ONLY:
        m=bpy.data.materials.new(n.replace("MAT_","MAT_TVC_VC_"));m.use_nodes=True;t=m.node_tree;t.nodes.clear()
        bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
        src=next(x for x in bpy.data.materials[n].node_tree.nodes if x.type=="BSDF_PRINCIPLED")
        bs.inputs["Roughness"].default_value=src.inputs["Roughness"].default_value if not src.inputs["Roughness"].is_linked else .8;bs.inputs["Metallic"].default_value=0
        ca=t.nodes.new("ShaderNodeVertexColor");ca.layer_name="TVC_COLOR";t.links.new(ca.outputs["Color"],bs.inputs["Base Color"])
        newmat[n]=(m,1.0,None)
    clip=[]
    for o in objs:
        c,cm,orig=raw[o.name]
        for i,n in enumerate(orig):
            if n in STONE:_,k,meff=newmat[n];c[cm==i,:3]*=(k/meff)
        clip.append(float((c[:,:3]>1).mean()));c[:,:3]=np.clip(c[:,:3],0,1);o.data.color_attributes["TVC_COLOR"].data.foreach_set("color",c.ravel())
        for i,n in enumerate(orig):o.data.materials[i]=newmat[n][0]
        o.data.uv_layers["TVC_UV"].active_render=False   # TVC materials name TVC_UV explicitly
    info["vertex_colour_clip_per_object"]=dict(zip([o.name for o in objs],clip));return info
def tex_material(name,base,rough,nor,strength):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"]);bs.inputs["Metallic"].default_value=0
    uv=t.nodes.new("ShaderNodeUVMap");uv.uv_map="TVC_UV"
    tb=t.nodes.new("ShaderNodeTexImage");tb.image=base;t.links.new(uv.outputs["UV"],tb.inputs["Vector"])
    ca=t.nodes.new("ShaderNodeVertexColor");ca.layer_name="TVC_COLOR";mx=t.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1
    t.links.new(tb.outputs["Color"],mx.inputs["A"]);t.links.new(ca.outputs["Color"],mx.inputs["B"]);t.links.new(mx.outputs["Result"],bs.inputs["Base Color"])
    tr=t.nodes.new("ShaderNodeTexImage");tr.image=rough;t.links.new(uv.outputs["UV"],tr.inputs["Vector"]);sp=t.nodes.new("ShaderNodeSeparateColor");t.links.new(tr.outputs["Color"],sp.inputs["Color"]);t.links.new(sp.outputs["Green"],bs.inputs["Roughness"])
    tn=t.nodes.new("ShaderNodeTexImage");tn.image=nor;t.links.new(uv.outputs["UV"],tn.inputs["Vector"]);nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="TVC_UV";nm.inputs["Strength"].default_value=strength
    t.links.new(tn.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"]);return m
def main(source,ledger,contract,root):
    ref_root=root.parent/(root.name+"-lod0ref");pack.run(source,ledger,ref_root,render_views=False)
    sc=bpy.context.scene
    def setup(sc):
        sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.use_denoising=False;sc.render.resolution_x,sc.render.resolution_y=lb.RES
        sc.render.resolution_percentage=100;sc.render.image_settings.file_format="PNG";sc.cycles.samples=lb.SPP
    setup(sc);cmp.SPP=lb.SPP
    ext=[n for g in lb.GROUPS.values() for n in g]+lb.UNBAKED
    lo=np.min([lod.bounds(bpy.data.objects[n])[0] for n in ext],0);hi=np.max([lod.bounds(bpy.data.objects[n])[1] for n in ext],0);vs=lb.views(lo,hi)
    lod0=lb.render_set(sc,vs,ref_root,"LOD0")
    candidate=lod.main(source,ledger,contract,root,render_view=False);assert pack.sha(candidate)==pbr.EXPECTED
    sc=bpy.context.scene;setup(sc);import shutil;(root/"lod1render").mkdir()
    for f in (ref_root/"lod1render").glob("*.png"):shutil.copy(f,root/"lod1render"/f.name)
    before=pack.snapshot()
    masks=lb.render_set(sc,vs,root,"MASK",show_only=set(ext))
    sc.cycles.samples=1;sc.render.bake.use_selected_to_active=False
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(o,dg) for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("GEO_") and not o.hide_render]
    rows=[]
    for g,names in lb.GROUPS.items():
        if g=="MASONRY":continue
        _,row=lb.author_group(g,names,trees,root);rows.append(row)
    slab,srow=lb.build_roof_slab(root/"HOME_exact_textures_candidate.blend",root);rows.append(srow)
    tobjs=[bpy.data.objects[n] for n in TVC_OBJS];info=convert(tobjs,root);log("HOME_HYBRID_TVC",info)
    after=pack.snapshot();untouched=[n for n in before if n not in ext and n!=slab.name]
    assert all(after[n]==before[n] for n in untouched),"NON_EXTERIOR_OBJECT_CHANGED"
    for n in ext:assert after[n][:7]==before[n][:7],("GEOMETRY_OR_TRANSFORM_CHANGED",n)
    expo=[bpy.data.objects[n] for n in ext if n not in lb.REPLACED_BY_SLAB]+[slab]
    path=root/"lod1glb"/"HOME_LOD1_EXTERIOR_HYBRID_TVC_WEBP.glb";path.parent.mkdir()
    bpy.ops.object.select_all(action="DESELECT")
    for o in expo:o.select_set(True)
    bpy.context.view_layer.objects.active=expo[0]
    assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,
                                                   export_materials="EXPORT",export_image_format="WEBP",export_image_quality=90,export_vertex_color="ACTIVE",export_active_vertex_color_when_no_material=False)
    g,blob=glb_full(path);a=g["accessors"];gt=sum(a[p["indices"]]["count"]//3 for mm in g["meshes"] for p in mm["primitives"]);assert gt==sum(lod.tris(o) for o in expo)
    names=[im.get("name","") for im in g["images"]];assert not any("MASONRY" in n for n in names),("MASONRY_ATLAS_STILL_REFERENCED",names)
    hashes=img_bytes_of(g,blob)
    existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
    imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"]
    for o in [o for o in bpy.data.objects if o not in existing and o.type!="MESH"]:bpy.data.objects.remove(o,do_unlink=True)
    assert len(imp)==len(expo) and sum(lod.tris(o) for o in imp)==gt
    tvc_imp=[o for o in imp if any(m and m.name.startswith("MAT_TVC") for m in o.data.materials)];assert tvc_imp and all(len(o.data.color_attributes)>0 for o in tvc_imp)
    used={im.name:im for o in imp for m in o.data.materials if m for n in m.node_tree.nodes if n.type=="TEX_IMAGE" for im in [n.image]}
    inv=[dict(name=n,w=im.size[0],h=im.size[1],decoded_rgba8_mips=int(im.size[0]*im.size[1]*4*4/3)) for n,im in sorted(used.items())]
    total=sum(r["decoded_rgba8_mips"] for r in inv)
    for o in imp:o.name="GLBIMPORT_"+o.name
    hyb=lb.render_set(sc,vs,root,"LOD1_HYBRID_GLB_WEBP",hide=set(ext)|{slab.name})
    metrics=[]
    for vn in vs:
        m=masks[vn][...,3]>.5;metrics.append(dict(view=vn,hybrid_vs_lod0=dict(mae=float(np.abs(hyb[vn]-lod0[vn])[m][:,:3].mean()),ssim=cmp.ssim(hyb[vn],lod0[vn],m))));log("HOME_HYBRID_VIEW",metrics[-1])
    summary=dict(scope="HOME_EXTERIOR_LOD1_COMPLETE_HYBRID_NOT_G2",smoke=lb.SMOKE,render=dict(res=lb.RES,spp=lb.SPP),tvc_objects=TVC_OBJS,tvc=info,baked_groups=[{k:v for k,v in r.items() if k!="maps"} for r in rows],
                 glb=dict(bytes=path.stat().st_size,sha256=pack.sha(path),triangles=gt,images=len(g["images"]),image_names=names,embedded_image_sha256=hashes),
                 inventory=inv,decoded_rgba8_mips_total_bytes=total,decoded_MiB=total/2**20,
                 baseline=dict(run=48477141635,glb_sha256="27c756a1",note="baked LOD1: 15 images, 161 MiB (MAP-HQ R11 inventory)"),views=metrics,source_sha256=pack.SOURCE,lod1_sha256=pbr.EXPECTED)
    (root/"HOME_LOD1_HYBRID_SUMMARY.json").write_text(json.dumps(summary,indent=1));print("HOME_LOD1_HYBRID_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
