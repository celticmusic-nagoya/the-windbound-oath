"""HOME memory-first representative trial: shared CC0 tiling textures + per-stone vertex colour vs unique bake.

Single representative trial requested by MAP-HQ (#355 7576587930), not a repeat of the full bake.
Scope: the four LOD1 masonry walls (MAT_STONE_RUBBLE_LIMESTONE_A / MAT_STONE_QUOIN_DRESSED_A).
Procedural Base Color = mix(HSV(rock_diff) * ramp(part_rand), W, f(position noise)) is decomposed as
  texture T = HSV(rock_diff)/k   (shared, 1k, Poly Haven CC0 derivative, reusable by every building)
  COLOR_0  = bake(procedural with HSV(rock_diff) -> its mean) * k / mean   (per-corner, per house)
Roughness = derived shared 1k (0.72 + 0.23 * rough), Normal = original CC0 1k (strength 0.9).
Compared on the same scene and cameras with the unique-atlas bake of the same four walls (V2 method):
GLB bytes, decoded texture inventory (shared vs per-house), COLOR_0 presence after reimport, clip
fractions, matched renders vs LOD0 and LOD1 procedural. Technical evidence only; no G2/G4/adoption.
"""
import sys,json,os,math
from pathlib import Path
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import restore_home_textures_lod_input as pack
import probe_home_lod1 as lod
import probe_home_pbr_glb as pbr
import probe_home_atlas_compare as cmp
import build_home_lod1_baked as lb
from mathutils.bvhtree import BVHTree
WALLS=["GEO_AIDANHOUSE_MASONRY_"+x for x in ("FRONT","REAR","EAST","WEST")]
STONE=("MAT_STONE_RUBBLE_LIMESTONE_A","MAT_STONE_QUOIN_DRESSED_A")
def log(k,d):print(k,json.dumps(d),flush=True)
def to_lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def to_srgb(x):x=np.clip(x,0,1);return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def img_px(im):
    w,h=im.size;p=np.empty(w*h*4,np.float32);im.pixels.foreach_get(p);return p.reshape(h,w,4)
def hsv_node(rgb,hue,sat,val):
    # Blender Hue/Saturation/Value node on linear RGB (hue offset 0.5 = no change)
    mx=rgb.max(-1);mn=rgb.min(-1);d=mx-mn;v=mx;s=np.where(mx>0,d/np.maximum(mx,1e-9),0)
    r,g,b=rgb[...,0],rgb[...,1],rgb[...,2];hh=np.zeros_like(mx);dd=np.maximum(d,1e-9)
    hh=np.where(mx==r,((g-b)/dd)%6,hh);hh=np.where(mx==g,(b-r)/dd+2,hh);hh=np.where(mx==b,(r-g)/dd+4,hh);hh=np.where(d==0,0,hh)/6
    hh=(hh+hue-.5)%1;s=np.clip(s*sat,0,1);v=v*val
    i=np.floor(hh*6).astype(int)%6;f=hh*6-np.floor(hh*6);p=v*(1-s);q=v*(1-s*f);t=v*(1-s*(1-f))
    out=np.stack([np.choose(i,[v,q,p,p,t,v]),np.choose(i,[t,v,v,q,p,p]),np.choose(i,[p,p,t,v,v,q])],-1);return out
def new_image(name,arr,colorspace,root):
    h,w,_=arr.shape;im=bpy.data.images.new(name,width=w,height=h,alpha=False,float_buffer=False);im.colorspace_settings.name=colorspace
    # byte image .pixels hold stored (encoded) values: encode linear input for sRGB images
    enc=to_srgb(arr) if colorspace=="sRGB" else np.clip(arr,0,1)
    rgba=np.concatenate([enc,np.ones((h,w,1),np.float32)],-1);im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    dest=root/"tvc"/(name+".png");dest.parent.mkdir(exist_ok=True);im.filepath_raw=str(dest);im.file_format="PNG";im.save();im.pack()
    return im,pack.sha(dest)
def surface_mean(dups,matname,H,n=60000,seed=7):
    """Mean of H as actually sampled on the walls: 3D-area-weighted points, wrapped UVs, bilinear-free nearest."""
    rng=np.random.default_rng(seed);tris=[];areas=[]
    for o in dups:
        me=o.data;uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["UVMap"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
        co=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get("co",co);co=co.reshape(-1,3)
        for f in me.polygons:
            if me.materials[f.material_index].name.split("__")[0]!=matname:continue
            li=list(f.loop_indices);vi=list(f.vertices)
            for k in range(1,len(li)-1):
                tris.append(uv[[li[0],li[k],li[k+1]]]);p=co[[vi[0],vi[k],vi[k+1]]];areas.append(np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))/2)
    tris=np.array(tris);w=np.array(areas);idx=rng.choice(len(tris),n,p=w/w.sum())
    r1=np.sqrt(rng.random(n));r2=rng.random(n);bary=np.stack([1-r1,r1*(1-r2),r1*r2],1)
    uvp=(tris[idx]*bary[...,None]).sum(1)%1.0;h,wd,_=H.shape
    px=H[(uvp[:,1]*h).astype(int).clip(0,h-1),(uvp[:,0]*wd).astype(int).clip(0,wd-1)]
    return px.mean(0),len(tris)
def convert(dups,root):
    src=bpy.data.materials[STONE[0]].node_tree
    diff=next(n.image for n in src.nodes if n.type=="TEX_IMAGE" and "_diff_" in n.image.name)
    rough=next(n.image for n in src.nodes if n.type=="TEX_IMAGE" and "_rough_" in n.image.name)
    nor=next(n.image for n in src.nodes if n.type=="TEX_IMAGE" and "_nor_gl_" in n.image.name)
    D=to_lin(img_px(diff)[...,:3]);R=img_px(rough)[...,0]   # diffuse JPEG is sRGB-encoded in .pixels; shader math is linear
    rmr=next(n for n in src.nodes if n.type=="MAP_RANGE" and abs(n.inputs["To Min"].default_value-.72)<1e-6)
    lo_r,hi_r=rmr.inputs["To Min"].default_value,rmr.inputs["To Max"].default_value
    rim,rsha=new_image("TVC_SHARED_ROUGH",np.repeat((lo_r+(hi_r-lo_r)*R)[...,None],3,-1),"Non-Color",root)
    info={"rough":dict(sha256=rsha,size=list(rough.size)),"materials":{}};M={}
    for name in STONE:
        t=bpy.data.materials[name].node_tree;hs=next(n for n in t.nodes if n.type=="HUE_SAT")
        mp=next(n for n in t.nodes if n.type=="MAPPING");assert all(abs(v)<1e-9 for v in mp.inputs["Location"].default_value) and all(abs(v-1)<1e-9 for v in mp.inputs["Scale"].default_value)
        H=hsv_node(D,hs.inputs["Hue"].default_value,hs.inputs["Saturation"].default_value,hs.inputs["Value"].default_value)
        meff,ntri=surface_mean(dups,name,H)
        mb=bpy.data.materials[name].copy();mb.name=name+"__TVC_BAKE";tb=mb.node_tree;hsb=next(n for n in tb.nodes if n.type=="HUE_SAT")
        rgb=tb.nodes.new("ShaderNodeRGB");rgb.outputs[0].default_value=(*meff.tolist(),1)
        for l in list(hsb.outputs["Color"].links):tb.links.new(rgb.outputs[0],l.to_socket)
        t2=mb.node_tree;bs=next(n for n in t2.nodes if n.type=="BSDF_PRINCIPLED");out=next(n for n in t2.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        em=t2.nodes.new("ShaderNodeEmission");t2.links.new(bs.inputs["Base Color"].links[0].from_socket,em.inputs["Color"]);t2.links.new(em.outputs[0],out.inputs["Surface"])
        M[name]=dict(H=H,meff=meff,bake=mb,ntri=ntri,vc=[])
    raw={}
    for o in dups:
        o.data.color_attributes.new("TVC_COLOR","BYTE_COLOR","CORNER");o.data.color_attributes.active_color=o.data.color_attributes["TVC_COLOR"]
        orig=[m.name.split("__")[0] for m in o.data.materials];assert set(orig)<=set(STONE),(o.name,orig)
        for i,n in enumerate(orig):o.data.materials[i]=M[n]["bake"]
        o.hide_render=False;pbr.select(o);assert "FINISHED" in bpy.ops.object.bake(type="EMIT",target="VERTEX_COLORS",use_clear=True);o.hide_render=True
        ca=o.data.color_attributes["TVC_COLOR"];c=np.empty(len(o.data.loops)*4,np.float32);ca.data.foreach_get("color",c);c=c.reshape(-1,4)
        mi=np.empty(len(o.data.polygons),np.int32);o.data.polygons.foreach_get("material_index",mi);lt=np.empty(len(o.data.polygons),np.int32);o.data.polygons.foreach_get("loop_total",lt)
        cm=np.repeat(mi,lt);raw[o.name]=(c,cm,orig)
        for i,n in enumerate(orig):M[n]["vc"].append(c[cm==i,:3])
    newmat={}
    for name in STONE:
        H=M[name]["H"];meff=M[name]["meff"];vcs=np.concatenate(M[name]["vc"])
        # split brightness between shared texture (H/k) and colour (vc*k/meff): minimise total clipped fraction
        grid=np.linspace(1.0,2.0,41);cost=[float((H/k>1).mean()+(vcs*(k/meff)>1).mean()) for k in grid];k=float(grid[int(np.argmin(cost))])
        tim,tsha=new_image("TVC_SHARED_"+name.replace("MAT_",""),H/k,"sRGB",root)
        info["materials"][name]=dict(texture_sha256=tsha,k=k,surface_mean=meff.tolist(),image_mean=H.reshape(-1,3).mean(0).tolist(),sample_tris=M[name]["ntri"],
                                    texture_clip_fraction=float((H/k>1).mean()),colour_clip_fraction=float((vcs*(k/meff)>1).mean()))
        t=bpy.data.materials[name].node_tree
        mf=bpy.data.materials.new(name.replace("MAT_","MAT_TVC_"));mf.use_nodes=True;tf=mf.node_tree;tf.nodes.clear()
        bs=tf.nodes.new("ShaderNodeBsdfPrincipled");out=tf.nodes.new("ShaderNodeOutputMaterial");tf.links.new(bs.outputs["BSDF"],out.inputs["Surface"]);bs.inputs["Metallic"].default_value=0
        nt=tf.nodes.new("ShaderNodeTexImage");nt.image=tim;ca=tf.nodes.new("ShaderNodeVertexColor");ca.layer_name="TVC_COLOR"
        mx=tf.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1
        tf.links.new(nt.outputs["Color"],mx.inputs["A"]);tf.links.new(ca.outputs["Color"],mx.inputs["B"]);tf.links.new(mx.outputs["Result"],bs.inputs["Base Color"])
        rt=tf.nodes.new("ShaderNodeTexImage");rt.image=rim;sp=tf.nodes.new("ShaderNodeSeparateColor");tf.links.new(rt.outputs["Color"],sp.inputs["Color"]);tf.links.new(sp.outputs["Green"],bs.inputs["Roughness"])
        ntx=tf.nodes.new("ShaderNodeTexImage");ntx.image=nor;nm=tf.nodes.new("ShaderNodeNormalMap");nm.inputs["Strength"].default_value=next(n for n in t.nodes if n.type=="NORMAL_MAP").inputs["Strength"].default_value
        tf.links.new(ntx.outputs["Color"],nm.inputs["Color"]);tf.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        newmat[name]=(mf,k,meff)
    clip=[]
    for o in dups:
        c,cm,orig=raw[o.name]
        for i,n in enumerate(orig):_,k,meff=newmat[n];c[cm==i,:3]*=(k/meff)
        clip.append(float((c[:,:3]>1).mean()));c[:,:3]=np.clip(c[:,:3],0,1);o.data.color_attributes["TVC_COLOR"].data.foreach_set("color",c.ravel())
        for i,n in enumerate(orig):o.data.materials[i]=newmat[n][0]
    for n in STONE:bpy.data.materials.remove(M[n]["bake"])
    info["vertex_colour_clip_fraction_per_wall"]=clip;return info
def main(source,ledger,contract,root):
    ref_root=root.parent/(root.name+"-lod0ref");pack.run(source,ledger,ref_root,render_views=False)
    sc=bpy.context.scene
    def setup(sc):
        sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.use_denoising=False;sc.render.resolution_x,sc.render.resolution_y=lb.RES
        sc.render.resolution_percentage=100;sc.render.image_settings.file_format="PNG";sc.cycles.samples=lb.SPP
    setup(sc);cmp.SPP=lb.SPP
    lo=np.min([lod.bounds(bpy.data.objects[n])[0] for n in WALLS],0);hi=np.max([lod.bounds(bpy.data.objects[n])[1] for n in WALLS],0)
    vs={k:v for k,v in lb.views(lo,hi).items() if k!="roof_near"}
    lod0=lb.render_set(sc,vs,ref_root,"LOD0")
    candidate=lod.main(source,ledger,contract,root,render_view=False);assert pack.sha(candidate)==pbr.EXPECTED
    sc=bpy.context.scene;setup(sc);import shutil;(root/"lod1render").mkdir()
    for f in (ref_root/"lod1render").glob("*.png"):shutil.copy(f,root/"lod1render"/f.name)
    before=pack.snapshot()
    masks=lb.render_set(sc,vs,root,"MASK_WALLS",show_only=set(WALLS));proc=lb.render_set(sc,vs,root,"LOD1_PROCEDURAL")
    sc.cycles.samples=1
    dups=[];
    for n in WALLS:d=cmp.duplicate(bpy.data.objects[n],"TVC");d.hide_render=True;dups.append(d)
    info=convert(dups,root);log("HOME_TVC_CONVERT",info)
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(o,dg) for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("GEO_") and not o.hide_render and "__" not in o.name]
    lb.FIXED_SIZE.pop("MASONRY4",None)
    _,brow=lb.author_group("MASONRY4",WALLS,trees,root)
    assert all(pack.snapshot()[n]==before[n] for n in before if n not in WALLS)
    sc.cycles.samples=lb.SPP;(root/"tvcglb").mkdir();glbs={}
    for tag,objs,vc in (("BAKED",[bpy.data.objects[n] for n in WALLS],"NONE"),("TVC",dups,"ACTIVE")):
        for o in objs:o.hide_render=False
        path=root/"tvcglb"/("HOME_LOD1_WALLS_%s_WEBP.glb"%tag)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,
                                                       export_materials="EXPORT",export_image_format="WEBP",export_image_quality=90,export_vertex_color=vc)
        g=cmp.glb_json(path);prims=[p for m in g["meshes"] for p in m["primitives"]];a=g["accessors"]
        has_c=all("COLOR_0" in p["attributes"] for p in prims)
        if tag=="TVC":assert has_c,"COLOR_0_MISSING"
        texinfo=[dict(name=im.get("name"),mime=im.get("mimeType")) for im in g["images"]]
        existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
        imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"]
        for o in [o for o in bpy.data.objects if o not in existing and o.type!="MESH"]:bpy.data.objects.remove(o,do_unlink=True)
        assert len(imp)==4 and sum(lod.tris(o) for o in imp)==sum(lod.tris(o) for o in objs)
        if tag=="TVC":assert all(len(o.data.color_attributes)>0 for o in imp),"REIMPORT_COLOR_MISSING"
        for o in imp:o.name="GLBIMPORT_%s_%s"%(tag,o.name);o.hide_render=True
        glbs[tag]=dict(bytes=path.stat().st_size,sha256=pack.sha(path),triangles=sum(lod.tris(o) for o in imp),color_0=has_c,images=texinfo,objs=[o.name for o in imp])
        for o in objs:o.hide_render=True
        log("HOME_TVC_GLB",dict(tag=tag,**{k:v for k,v in glbs[tag].items() if k!="objs"}))
    rend={}
    for tag in ("BAKED","TVC"):
        for n in glbs[tag]["objs"]:bpy.data.objects[n].hide_render=False
        rend[tag]=lb.render_set(sc,vs,root,"WALLS_%s_GLB"%tag,hide=set(WALLS)|{d.name for d in dups})
        for n in glbs[tag]["objs"]:bpy.data.objects[n].hide_render=True
    rows=[]
    for vn in vs:
        m=masks[vn][...,3]>.5;row=dict(view=vn,mask_pixels=int(m.sum()))
        for tag in ("BAKED","TVC"):
            for refn,ref in (("lod0",lod0),("lod1proc",proc)):
                row["%s_vs_%s"%(tag,refn)]=dict(mae=float(np.abs(rend[tag][vn]-ref[vn])[m][:,:3].mean()),ssim=cmp.ssim(rend[tag][vn],ref[vn],m))
        row["lod1proc_vs_lod0"]=dict(mae=float(np.abs(proc[vn]-lod0[vn])[m][:,:3].mean()),ssim=cmp.ssim(proc[vn],lod0[vn],m))
        rows.append(row);log("HOME_TVC_VIEW",row)
    # memory inventory (RGBA8 + full mip chain, decoded sizes; excludes driver overhead)
    def mip(w,h):return int(w*h*4*4/3)
    baked_px=brow["atlas_size"];baked_mem=mip(baked_px,baked_px)*(3+brow["metallic_texture"])
    shared_mem=mip(1024,1024)*4   # 2 tinted diffuse + shared rough + original normal, reused by every building using these stones
    vc_bytes=sum(len(o.data.loops) for o in dups)*4
    summary=dict(scope="REPRESENTATIVE_MEMORY_TRIAL_FOUR_WALLS_NOT_G2",smoke=lb.SMOKE,render=dict(res=lb.RES,spp=lb.SPP),convert=info,baked_group=brow,glb=glbs,views=rows,
                 memory=dict(baked_per_house_texture_bytes=baked_mem,tvc_shared_once_texture_bytes=shared_mem,tvc_per_house_colour_bytes_before_vertex_split=vc_bytes,
                             note="decoded RGBA8+mips estimate; GPU/driver not measured"),source_sha256=pack.SOURCE,lod1_sha256=pbr.EXPECTED)
    (root/"HOME_TVC_SUMMARY.json").write_text(json.dumps(summary,indent=1));print("HOME_TVC_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
