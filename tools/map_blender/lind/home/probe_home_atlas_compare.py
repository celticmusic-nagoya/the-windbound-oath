"""HOME atlas packing / resolution / image-format representative comparison.

Successor of probe_home_pbr_glb.py (run 48000385366). Same exact source, same LOD1 restoration,
same two representative meshes. Adds, on duplicated work meshes only:
  V0_A2048    previous smart_project layout (baseline reproduction)
  V1_C2048    hidden-face island shrink + concave rotated repack, 2048
  V2_C1024m2  same layout family, 1024, 2 px gutter
  V3_C1024m4  same layout family, 1024, 4 px gutter
Measures UV overlap, total / visible-face coverage, visible texel density, mip leakage,
GLB bytes for PNG/JPEG/WebP embedding, reimport roundtrip, and matched-camera Cycles renders
against the original procedural material (seed noise floor included).
Technical comparison evidence only: not G2 art acceptance, not a locked budget, not adoption.
"""
import sys,json,math,os,struct
from pathlib import Path
import bpy,bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
import probe_home_lod1 as lod
import restore_home_textures_lod_input as pack
import probe_home_pbr_glb as pbr
NAMES=pbr.NAMES
SMOKE=os.environ.get("HOME_ATLAS_SMOKE")=="1"   # local syntax/flow smoke only; reported in output
RES=(400,250) if SMOKE else (800,500)
SPP=4 if SMOKE else 32
VARIANTS=[dict(tag="V0_A2048",size=2048,repack=False,shrink=False,pack_margin=None,bake_margin=4),
          dict(tag="V1_C2048",size=2048,repack=True,shrink=True,pack_margin=.002,bake_margin=4),
          dict(tag="V2_C1024m2",size=1024,repack=True,shrink=True,pack_margin=.002,bake_margin=2),
          dict(tag="V3_C1024m4",size=1024,repack=True,shrink=True,pack_margin=.004,bake_margin=4)]
FORMATS=("AUTO","JPEG","WEBP")
OCC_DIST=.03     # a face whose 5 probe rays all hit geometry within 3 cm is treated as hidden
SHRINK=.1
def log(k,d):print(k,json.dumps(d),flush=True)
# ---------- hidden-face classification ----------
def hidden_faces(o,trees):
    me=o.data;occ=np.zeros(len(me.polygons),bool)
    for f in me.polygons:
        c=f.center;n=f.normal
        pts=[c]+[c.lerp(me.vertices[v].co,.6) for v in f.vertices[:4]]
        occ[f.index]=all(any(t.ray_cast(p+n*2e-4,n,OCC_DIST)[0] is not None for t in trees) for p in pts)
    return occ
def uv_islands(bm,uvl):
    parent=list(range(len(bm.faces)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for e in bm.edges:
        if len(e.link_faces)!=2:continue
        f1,f2=e.link_faces
        if all(([l[uvl].uv for l in f1.loops if l.vert==v][0]-[l[uvl].uv for l in f2.loops if l.vert==v][0]).length<=1e-6 for v in e.verts):
            parent[find(f1.index)]=find(f2.index)
    groups={}
    for f in bm.faces:groups.setdefault(find(f.index),[]).append(f.index)
    return list(groups.values())
def raster(o,size,uvname,vis,eps=0.0):
    """Texel-centre rasterization of every UV triangle: overlap and visible-face coverage."""
    me=o.data;uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers[uvname].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
    cnt=np.zeros((size,size),np.uint16);visc=np.zeros((size,size),bool)
    for f in me.polygons:
        li=list(f.loop_indices)
        for k in range(1,len(li)-1):
            a,b,c=tri=uv[[li[0],li[k],li[k+1]]]*size
            x0,y0=np.maximum(np.floor(tri.min(0)).astype(int),0);x1,y1=np.minimum(np.ceil(tri.max(0)).astype(int),size)
            if x1<=x0 or y1<=y0:continue
            d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(d)<1e-12:continue
            xs,ys=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
            l1=((b[1]-c[1])*(xs-c[0])+(c[0]-b[0])*(ys-c[1]))/d;l2=((c[1]-a[1])*(xs-c[0])+(a[0]-c[0])*(ys-c[1]))/d
            ins=(l1>=eps)&(l2>=eps)&(1-l1-l2>=eps);cnt[y0:y1,x0:x1]+=ins
            if vis[f.index]:visc[y0:y1,x0:x1]|=ins
    return dict(coverage=float((cnt>0).mean()),visible_coverage=float(visc.mean()),overlap_texels=int((cnt>1).sum()))
def mip_leak(img,mask):
    """Difference between naive box mip and covered-texel-only mip on texels >=50% covered."""
    out={}
    for L in (1,2,3,4):
        f=2**L;h,w=mask.shape[0]//f,mask.shape[1]//f
        im=img[:h*f,:w*f].reshape(h,f,w,f,3);m=mask[:h*f,:w*f].reshape(h,f,w,f).astype(np.float32)
        full=im.mean((1,3));cov=m.mean((1,3));msum=m.sum((1,3))
        masked=(im*m[...,None]).sum((1,3))/np.maximum(msum,1)[...,None]
        used=cov>=.5;d=np.abs(full-masked).max(-1)[used]
        out["L%d"%L]=dict(p95=float(np.percentile(d,95)),max=float(d.max()),mean=float(d.mean()))
    return out
# ---------- variant authoring on duplicated work meshes ----------
def duplicate(o,tag):
    d=o.copy();d.data=o.data.copy();d.name=o.name+"__"+tag;d.data.name=d.name
    for c in o.users_collection:c.objects.link(d)
    return d
def bake(o,kind,materials,root,size,margin,tag):
    im=bpy.data.images.new(o.name+"_"+kind,width=size,height=size,alpha=False,float_buffer=False)
    im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
    states=[]
    for m in materials:
        t=m.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        target=t.nodes.new("ShaderNodeTexImage");target.image=im;t.nodes.active=target
        link=out.inputs["Surface"].links[0].from_socket;em=None
        if kind!="Normal":
            em=t.nodes.new("ShaderNodeEmission")
            if kind=="MASK":em.inputs["Color"].default_value=(1,1,1,1)
            else:
                s=bs.inputs[kind]
                if s.is_linked:t.links.new(s.links[0].from_socket,em.inputs["Color"])
                elif kind=="Roughness":v=s.default_value;em.inputs["Color"].default_value=(v,v,v,1)
                else:em.inputs["Color"].default_value=s.default_value
            t.links.new(em.outputs[0],out.inputs["Surface"])
        states.append((t,out,link,em,target))
    pbr.select(o)
    try:
        assert "FINISHED" in bpy.ops.object.bake(type="NORMAL" if kind=="Normal" else "EMIT",margin=0 if kind=="MASK" else margin,
                                                 margin_type="EXTEND",use_clear=True,uv_layer="QA_BAKE")
        p=np.empty(size*size*4,np.float32);im.pixels.foreach_get(p);p=p.reshape(size,size,4);assert np.isfinite(p).all()
        if kind=="MASK":return im,p
        dest=root/"atlas"/(tag+"_"+o.name.split("__")[0]+"_"+kind.replace(" ","_")+".png");dest.parent.mkdir(exist_ok=True)
        im.filepath_raw=str(dest);im.file_format="PNG";im.save();assert dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        im.pack();return im,p
    finally:
        for t,out,link,em,target in states:
            if em is not None:t.nodes.remove(em);t.links.new(link,out.inputs["Surface"])
            t.nodes.remove(target)
def author_variant(src,v,occ,root):
    o=duplicate(src,v["tag"]);size=v["size"]
    assert o.data.uv_layers.get("UVMap") and o.data.users==1
    originals=list(o.data.materials);copies=[]
    for i,m in enumerate(originals):
        mc=m.copy();o.data.materials[i]=mc;copies.append(mc);t=mc.node_tree
        uv=t.nodes.new("ShaderNodeUVMap");uv.uv_map="UVMap"
        for n in list(t.nodes):
            if n.type=="TEX_COORD":
                for l in list(n.outputs["UV"].links):t.links.new(uv.outputs["UV"],l.to_socket)
            if n.type=="NORMAL_MAP" and n.space=="TANGENT":n.uv_map="UVMap"
        bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        for key in ("Metallic","Transmission Weight","Emission Strength"):
            s=bs.inputs[key];assert not s.is_linked and abs(float(s.default_value))<1e-7,(m.name,key)
    atlas=o.data.uv_layers.new(name="QA_BAKE",do_init=False);o.data.uv_layers.active=atlas;atlas.active_render=True
    pbr.select(o);bpy.context.scene.tool_settings.use_uv_select_sync=True
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.004,area_weight=.15)
    shrunk=0
    if v["shrink"]:
        bm=bmesh.from_edit_mesh(o.data);uvl=bm.loops.layers.uv["QA_BAKE"];bm.faces.ensure_lookup_table()
        for isl in uv_islands(bm,uvl):
            if all(occ[i] for i in isl):
                ls=[l for i in isl for l in bm.faces[i].loops];c=sum((l[uvl].uv for l in ls),Vector((0,0)))/len(ls)
                for l in ls:l[uvl].uv=c+(l[uvl].uv-c)*SHRINK
                shrunk+=1
        bmesh.update_edit_mesh(o.data)
    if v["repack"]:
        bpy.ops.uv.select_all(action="SELECT")
        assert "FINISHED" in bpy.ops.uv.pack_islands(rotate=True,rotate_method="ANY",scale=True,merge_overlap=False,
                                                     margin_method="FRACTION",margin=v["pack_margin"],shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    uvs=np.empty(len(o.data.loops)*2,np.float32);o.data.uv_layers["QA_BAKE"].data.foreach_get("uv",uvs)
    assert np.isfinite(uvs).all() and uvs.min()>=-1e-5 and uvs.max()<=1+1e-5
    ras=raster(o,size,"QA_BAKE",~occ);assert ras["overlap_texels"]==0,("UV_OVERLAP",v["tag"],ras)
    area=np.array([f.area for f in o.data.polygons])
    mask_im,mp=bake(o,"MASK",copies,root,size,0,v["tag"]);mask=mp[:,:,:3].mean(2)>.5;bpy.data.images.remove(mask_im);del mp
    imgs={};stats={}
    for kind in ("Base Color","Roughness","Normal"):
        im,data=bake(o,kind,copies,root,size,v["bake_margin"],v["tag"]);imgs[kind]=im
        vals=data[mask,:3]
        stats[kind]=dict(mean=vals.mean(0).tolist(),std=vals.std(0).tolist(),sha256=pack.sha(Path(im.filepath_raw)),png_bytes=Path(im.filepath_raw).stat().st_size)
        if kind=="Base Color":stats[kind]["mip_leak"]=mip_leak(data[:,:,:3],mask)
        assert float(vals.max())>.01;del data,vals
    assert max(stats["Base Color"]["std"])>.003 and stats["Roughness"]["mean"][0]>.1 and stats["Normal"]["mean"][2]>.4
    m=bpy.data.materials.new(o.name+"_BAKED_PBR");m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
    bs.inputs["Metallic"].default_value=0;uvn=t.nodes.new("ShaderNodeUVMap");uvn.uv_map="QA_BAKE"
    for kind,im in imgs.items():
        n=t.nodes.new("ShaderNodeTexImage");n.image=im;n.interpolation="Linear";t.links.new(uvn.outputs["UV"],n.inputs["Vector"])
        if kind=="Normal":
            nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="QA_BAKE";t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        elif kind=="Roughness":
            sep=t.nodes.new("ShaderNodeSeparateColor");t.links.new(n.outputs["Color"],sep.inputs["Color"]);t.links.new(sep.outputs["Green"],bs.inputs["Roughness"])
        else:t.links.new(n.outputs["Color"],bs.inputs[kind])
    o.data.materials.clear();o.data.materials.append(m)
    for f in o.data.polygons:f.material_index=0
    o.data.uv_layers.remove(o.data.uv_layers["UVMap"]);o.data.uv_layers.active=o.data.uv_layers["QA_BAKE"];o.data.uv_layers["QA_BAKE"].active_render=True
    for mc in copies:bpy.data.materials.remove(mc)
    row=dict(variant=v["tag"],object=src.name,triangles=lod.tris(o),atlas_size=size,pack_margin_px=None if v["pack_margin"] is None else v["pack_margin"]*size,
             bake_margin_px=v["bake_margin"],hidden_faces=int(occ.sum()),shrunk_islands=shrunk,uv=ras,bake_mask_coverage=float(mask.mean()),
             visible_area_m2=float(area[~occ].sum()),visible_texel_px_per_m=math.sqrt(ras["visible_coverage"]*size*size/float(area[~occ].sum())),maps=stats)
    log("HOME_ATLAS_VARIANT",row);return o,row
# ---------- GLB ----------
def glb_json(path):
    raw=path.read_bytes();magic,ver,total=struct.unpack_from("<4sII",raw);assert magic==b"glTF" and ver==2 and total==len(raw)
    n,k=struct.unpack_from("<I4s",raw,12);assert k==b"JSON";return json.loads(raw[20:20+n])
def export_glb(objs,path,fmt):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    kw=dict(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,export_materials="EXPORT",export_image_format=fmt)
    if fmt!="AUTO":kw["export_image_quality"]=90
    assert "FINISHED" in bpy.ops.export_scene.gltf(**kw)
    g=glb_json(path);prims=[p for m in g["meshes"] for p in m["primitives"]];a=g["accessors"]
    assert len(g["materials"])==2 and len(prims)==2 and all("uri" not in im for im in g["images"])
    for m in g["materials"]:
        pr=m["pbrMetallicRoughness"];assert "baseColorTexture" in pr and "metallicRoughnessTexture" in pr and "normalTexture" in m
        assert float(pr.get("metallicFactor",1.0))==0.0,("METALLIC_FACTOR",m.get("name"),pr.get("metallicFactor"))
    mimes=sorted({im.get("mimeType") for im in g["images"]})
    if fmt=="WEBP":assert "EXT_texture_webp" in g.get("extensionsUsed",[])
    tris=sum(a[p["indices"]]["count"]//3 for p in prims)
    return dict(format=fmt,bytes=path.stat().st_size,sha256=pack.sha(path),triangles=tris,images=len(g["images"]),mime=mimes,extensions=g.get("extensionsUsed",[]))
def import_glb(path,ref):
    existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
    imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"];assert len(imp)==2
    for o in [o for o in bpy.data.objects if o not in existing and o.type!="MESH"]:bpy.data.objects.remove(o,do_unlink=True)
    imp.sort(key=lod.tris);orig=sorted(ref,key=lod.tris)
    assert [lod.tris(o) for o in imp]==[lod.tris(o) for o in orig]
    delta=max(float(np.abs(a-b).max()) for x,y in zip(orig,imp) for a,b in zip(lod.bounds(x),lod.bounds(y)));assert delta<1e-4
    spaces=[]
    for o in imp:
        for m in o.data.materials:
            for n in m.node_tree.nodes:
                if n.type=="TEX_IMAGE":
                    to=[l.to_socket.name for l in n.outputs["Color"].links]
                    spaces.append((to[0] if to else None,n.image.colorspace_settings.name))
    assert all((cs=="sRGB") if s=="Base Color" else (cs=="Non-Color") for s,cs in spaces if s),spaces
    return imp,dict(max_world_aabb_delta_BU=delta,image_colorspaces=sorted(set(spaces),key=str))
# ---------- matched renders ----------
def views(ref):
    lo=np.min([lod.bounds(o)[0] for o in ref[:1]],0);hi=np.max([lod.bounds(o)[1] for o in ref[:1]],0)
    cx=float((lo[0]+hi[0])/2);y0=float(lo[1]);s_lo,s_hi=lod.bounds(ref[1]);sc=Vector(((s_lo+s_hi)/2).tolist())
    return {"near_wall":((cx-1.0,y0-2.2,1.6),(cx-.4,y0,1.35)),
            "mid_front":((cx-2.5,y0-7.0,2.2),(cx,y0,1.9)),
            "game_far":((-11.5,-15.5,5.2),(.3,0,2.9)),
            "roof_near":(tuple(sc+Vector((.6,-4.2,2.4))),tuple(sc+Vector((0,-.6,0)))),
            "far_wide":((cx-4.0,y0-24.0,6.0),(cx,0,2.5)),
            "grazing_wall":((cx+3.6,y0-1.3,1.45),(cx-1.6,y0,1.6))}
def render(scene,cam,eye,target,path,seed=0,mask=False):
    cam.location=eye;cam.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
    scene.cycles.seed=seed;scene.cycles.samples=1 if mask else SPP;scene.render.film_transparent=mask
    scene.render.image_settings.color_mode="RGBA" if mask else "RGB"
    scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(str(path),check_existing=False);w,h=im.size
    p=np.empty(w*h*4,np.float32);im.pixels.foreach_get(p);bpy.data.images.remove(im);return p.reshape(h,w,4)
def ssim(a,b,m,r=3):
    def box(x):
        c=np.cumsum(np.cumsum(np.pad(x,((r+1,r),(r+1,r)),mode="edge"),0),1)
        k=2*r+1;return (c[k:,k:]-c[:-k,k:]-c[k:,:-k]+c[:-k,:-k])/(k*k)
    ya=a[...,:3]@[.2126,.7152,.0722];yb=b[...,:3]@[.2126,.7152,.0722]
    ma,mb=box(ya),box(yb);va=box(ya*ya)-ma*ma;vb=box(yb*yb)-mb*mb;cv=box(ya*yb)-ma*mb
    s=((2*ma*mb+1e-4)*(2*cv+9e-4))/((ma*ma+mb*mb+1e-4)*(va+vb+9e-4));return float(s[m].mean())
def show(groups,active):
    for name,objs in groups.items():
        for o in objs:o.hide_render=(name!=active)
def main(source,ledger,contract,root):
    candidate=lod.main(source,ledger,contract,root,render_view=False);assert pack.sha(candidate)==pbr.EXPECTED
    before=pack.snapshot();graph=pack.graph()
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=1;scene.render.bake.use_selected_to_active=False
    ref=[bpy.data.objects[n] for n in NAMES]
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(o,dg) for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("GEO_") and not o.hide_render]
    occ={o.name:hidden_faces(o,trees) for o in ref}
    groups={"REF":ref};rows=[]
    for v in VARIANTS:
        objs=[]
        for o in ref:
            d,row=author_variant(o,v,occ[o.name],root);objs.append(d);rows.append(row)
        groups[v["tag"]]=objs
    after=pack.snapshot()
    assert all(after[n]==before[n] for n in before),"ORIGINAL_SCENE_CHANGED"
    assert all(graph[k]==v for k,v in pack.graph().items() if k in graph) and set(graph)<=set(pack.graph())
    assert pack.sha(candidate)==pbr.EXPECTED
    glbs=[];imports={}
    (root/"glb").mkdir()
    for v in VARIANTS:
        for fmt in FORMATS:
            p=root/"glb"/("HOME_LOD1_2MESH_%s_%s.glb"%(v["tag"],fmt));info=export_glb(groups[v["tag"]],p,fmt)
            assert info["triangles"]==10578
            imp,ri=import_glb(p,groups[v["tag"]]);info.update(variant=v["tag"],reimport=ri);glbs.append(info);log("HOME_ATLAS_GLB",info)
            groups["GLB_%s_%s"%(v["tag"],fmt)]=imp
    # renders: identical camera, light, world, samples, seed; only the two target meshes switch.
    scene.render.resolution_x,scene.render.resolution_y=RES;scene.render.resolution_percentage=100
    scene.cycles.use_denoising=False;scene.render.image_settings.file_format="PNG"
    (root/"render").mkdir();metrics=[]
    others=[o for o in scene.objects if o.type=="MESH" and not any(o in g for g in groups.values())]
    base_hidden={o.name:o.hide_render for o in scene.objects}
    with pack.render_only_camera(scene) as cam:
        cam.data.type="PERSP";cam.data.lens=35;cam.data.clip_start=.05
        for vname,(eye,target) in views(ref).items():
            for o in others:o.hide_render=True
            show(groups,"REF");a=render(scene,cam,eye,target,root/"render"/("%s__MASK.png"%vname),mask=True)
            for o in others:o.hide_render=base_hidden[o.name]
            m=a[...,3]>.5
            show(groups,"REF");r0=render(scene,cam,eye,target,root/"render"/("%s__REF.png"%vname))
            r1=render(scene,cam,eye,target,root/"render"/("%s__REF_seed1.png"%vname),seed=1)
            floor=dict(mae=float(np.abs(r0-r1)[m][:,:3].mean()) if m.any() else None,ssim=ssim(r0,r1,m) if m.any() else None)
            targets=[v["tag"] for v in VARIANTS]
            if vname in ("near_wall","roof_near","game_far"):targets+=["GLB_%s_%s"%(v["tag"],f) for v in VARIANTS for f in FORMATS]
            row=dict(view=vname,mask_pixels=int(m.sum()),noise_floor=floor,variants={})
            for tg in targets:
                show(groups,tg);x=render(scene,cam,eye,target,root/"render"/("%s__%s.png"%(vname,tg)))
                row["variants"][tg]=dict(mae=float(np.abs(x-r0)[m][:,:3].mean()) if m.any() else None,ssim=ssim(x,r0,m) if m.any() else None)
            metrics.append(row);log("HOME_ATLAS_VIEW",row)
        show(groups,"REF")
    for o in scene.objects:o.hide_render=base_hidden.get(o.name,o.hide_render)
    assert all(pack.snapshot()[n]==before[n] for n in before) and pack.sha(candidate)==pbr.EXPECTED and pack.sha(source)==pack.SOURCE
    # Save the comparison scene (unapproved work copy) and verify reopen.
    view_transform=scene.view_settings.view_transform  # scene RNA is invalid after reopen
    work=root/"HOME_ATLAS_COMPARE_UNAPPROVED.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(work),compress=True,relative_remap=False);wsha=pack.sha(work)
    bpy.ops.wm.open_mainfile(filepath=str(work),load_ui=False,use_scripts=False)
    assert all(pack.snapshot()[n]==before[n] for n in before) and pack.sha(work)==wsha
    for v in VARIANTS:
        for n in NAMES:
            o=bpy.data.objects[n+"__"+v["tag"]];assert o.data.materials[0].name.endswith("_BAKED_PBR")
            assert all(n2.image.packed_file for n2 in o.data.materials[0].node_tree.nodes if n2.type=="TEX_IMAGE")
    summary=dict(scope="REPRESENTATIVE_TWO_MESH_ATLAS_COMPARISON_NOT_FULL_ASSET_NOT_G2",smoke=SMOKE,render=dict(res=RES,spp=SPP,engine="CYCLES_CPU",denoise=False,view_transform=view_transform),
                 source_sha256=pack.SOURCE,lod1_sha256=pbr.EXPECTED,variants=rows,glb=glbs,views=metrics,
                 work_blend=dict(sha256=wsha,bytes=work.stat().st_size,reopen=True),occlusion=dict(dist_m=OCC_DIST,shrink=SHRINK))
    (root/"HOME_ATLAS_COMPARE_SUMMARY.json").write_text(json.dumps(summary,indent=1))
    log("HOME_ATLAS_COMPARE_SUMMARY_SHA",dict(sha256=pack.sha(root/"HOME_ATLAS_COMPARE_SUMMARY.json")))
    print("HOME_ATLAS_COMPARE_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
