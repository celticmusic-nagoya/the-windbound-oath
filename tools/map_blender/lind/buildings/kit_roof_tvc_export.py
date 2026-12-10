"""BUILD kit slate roof + ridge -> game GLB (shared slate maps + per-slate COLOR_0). Peaceful state.

Fixes the actual V13 defect reported by MAP-HQ R15 (#356 7579297398 / #364 7579296762): kit slate/ridge
materials are fully procedural (no image), so glTF export carries no base colour -> white roofs in game.
Kit `_slate` = mix(lichen(uv), ramp(piece_rand) * grain(uv: wave x noise), L) ; roughness = f(noise(uv));
normal = bump(grain). Decomposition:
  shared maps (one set for every building): baked once on a plane whose UV covers [0,2]^2 and whose 3D size
  matches the measured metres-per-UV of the slates, so bump height/derivative scale is preserved:
      T = (1-lf) * grain + lf * L / Rm  (Rm = area-mean of the slate ramp colour), rough, tangent normal
  COLOR_0 (per corner, constant per slate) = ramp(piece_rand) evaluated exactly with ColorRamp.evaluate
  TEXCOORD for the maps = UVMap / 2 (slates: exact, their UVs lie in [0,1.64]x[0,1.89] in all buildings)
Ridge (UV range up to +-20): per-piece integer shift of its UV into the baked domain -> pattern equivalent,
not bitwise identical; ridge ramp uses its own exact COLOR_0, lichen term shares T (recorded).
Original UVMap kept as TEXCOORD_0; maps use the added TVC_UV channel (texCoord 1), as verified by HQ R09.
Roof shape, per-piece weathering colour, other parts, doors, collision, states and transforms unchanged.
Technical evidence only (no G2/G4/adoption). Native .blend files not uploaded.
"""
import hashlib,json,math,os,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import kit_tvc_common as common
OUT=Path(sys.argv[sys.argv.index("--")+1]);SMOKE=os.environ.get("BUILD_COHESION_SMOKE")=="1"
TEX=OUT/"tex";os.environ["LIND_BUILD_TEX"]=str(TEX);texrows=common.provision(TEX)
import bpy,bmesh
import numpy as np
import build_village_buildings as kit
KEYS=("inn","shop","house_a","house_b")
DOMAIN=2.0;SIZE=1024
RES=(640,480) if SMOKE else (1280,960);SPP=4 if SMOKE else 32
def log(k,d):print(k,json.dumps(d),flush=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def px(im):w,h=im.size;a=np.empty(w*h*4,np.float32);im.pixels.foreach_get(a);return a.reshape(h,w,4)
def glb_json(p):
    raw=p.read_bytes();n,_=struct.unpack_from("<I4s",raw,12);g=json.loads(raw[20:20+n]);o=20+n;bl,_=struct.unpack_from("<I4s",raw,o);return g,raw[o+8:o+8+bl]
def ssim(a,b,m,r=3):
    def box(x):
        c=np.cumsum(np.cumsum(np.pad(x,((r+1,r),(r+1,r)),mode="edge"),0),1);k=2*r+1;return (c[k:,k:]-c[:-k,k:]-c[k:,:-k]+c[:-k,:-k])/(k*k)
    ya=a[...,:3]@[.2126,.7152,.0722];yb=b[...,:3]@[.2126,.7152,.0722];ma,mb=box(ya),box(yb);va=box(ya*ya)-ma*ma;vb=box(yb*yb)-mb*mb;cv=box(ya*yb)-ma*mb
    s=((2*ma*mb+1e-4)*(2*cv+9e-4))/((ma*ma+mb*mb+1e-4)*(va+vb+9e-4));return float(s[m].mean())
def ramp_node(mat):return next(n for n in mat.node_tree.nodes if n.type=="VALTORGB")
def ramp_eval(mat,vals):
    r=ramp_node(mat).color_ramp;return np.array([r.evaluate(float(v))[:3] for v in vals],np.float32)
def lichen_mix(mat):
    t=mat.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED");mx=bs.inputs["Base Color"].links[0].from_node
    assert mx.type=="MIX" and mx.blend_type=="MIX",mx.type
    return mx,tuple(mx.inputs[7].default_value)
def metres_per_uv(o):
    me=o.data;uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["UVMap"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
    co=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get("co",co);co=co.reshape(-1,3);a3=a2=0.0
    for f in me.polygons[:4000]:
        li=list(f.loop_indices);vi=list(f.vertices)
        for k in range(1,len(li)-1):
            p=co[[vi[0],vi[k],vi[k+1]]];q=uv[[li[0],li[k],li[k+1]]]
            a3+=np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))/2;a2+=abs((q[1,0]-q[0,0])*(q[2,1]-q[0,1])-(q[2,0]-q[0,0])*(q[1,1]-q[0,1]))/2
    return math.sqrt(a3/a2)
def bake_shared(slate_mat,rm,scale):
    """Plane covering UV [0,DOMAIN]^2 (source UV, active render) with bake UV [0,1]^2; 3D size = DOMAIN*scale m."""
    me=bpy.data.meshes.new("TVC_SLATE_BAKE_PLANE");bm=bmesh.new();s=DOMAIN*scale
    vs=[bm.verts.new(v) for v in ((0,0,0),(s,0,0),(s,s,0),(0,s,0))];bm.faces.new(vs);bm.to_mesh(me);bm.free()
    src=me.uv_layers.new(name="UVMap");dst=me.uv_layers.new(name="BAKE")
    for l,(u,v) in zip(me.loops,((0,0),(1,0),(1,1),(0,1))):src.data[l.index].uv=(u*DOMAIN,v*DOMAIN);dst.data[l.index].uv=(u,v)
    src.active_render=True;me.uv_layers.active=dst
    o=bpy.data.objects.new("TVC_SLATE_BAKE_PLANE",me);bpy.context.scene.collection.objects.link(o)
    # piece_rand is read by the ramp only; T replaces ramp by its mean so lichen term becomes L/Rm
    m=slate_mat.copy();t=m.node_tree;rn=ramp_node(m);rgb=t.nodes.new("ShaderNodeRGB");rgb.outputs[0].default_value=(1,1,1,1)
    for l in list(rn.outputs["Color"].links):t.links.new(rgb.outputs[0],l.to_socket)
    mx,L=lichen_mix(m);mx.inputs[7].default_value=(*(np.array(L[:3])/rm).tolist(),1)
    me.materials.append(m)
    bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED");out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
    surf=out.inputs["Surface"].links[0].from_socket
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=1;sc.render.bake.use_selected_to_active=False
    imgs={}
    for kind in ("Base Color","Roughness","Normal"):
        im=bpy.data.images.new("TVC_SHARED_SLATE_"+kind.replace(" ","_").upper(),SIZE,SIZE,alpha=False,float_buffer=(kind=="Base Color"));im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
        tg=t.nodes.new("ShaderNodeTexImage");tg.image=im;t.nodes.active=tg;em=None
        if kind!="Normal":
            em=t.nodes.new("ShaderNodeEmission");t.links.new(bs.inputs[kind].links[0].from_socket,em.inputs["Color"]);t.links.new(em.outputs[0],out.inputs["Surface"])
        bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
        assert "FINISHED" in bpy.ops.object.bake(type="NORMAL" if kind=="Normal" else "EMIT",margin=0,use_clear=True,uv_layer="BAKE")
        if em:t.nodes.remove(em);t.links.new(surf,out.inputs["Surface"])
        t.nodes.remove(tg)
        dest=OUT/"shared"/(im.name+".png");dest.parent.mkdir(exist_ok=True)
        a=px(im);row=dict(mean=a[...,:3].reshape(-1,3).mean(0).tolist(),max=float(a[...,:3].max()))
        if kind=="Base Color":
            # float bake is linear and may exceed 1 (grain 0.82..1.12): store T/kT, kT folded into COLOR_0
            kT=float(np.percentile(a[...,:3],99.95));row.update(kT=kT,clip=float((a[...,:3]/kT>1).mean()))
            enc=np.clip(a[...,:3]/kT,0,1);enc=np.where(enc<=.0031308,enc*12.92,1.055*enc**(1/2.4)-.055)
            b8=bpy.data.images.new(im.name+"_8",SIZE,SIZE,alpha=False);b8.colorspace_settings.name="sRGB"
            b8.pixels.foreach_set(np.concatenate([enc,np.ones((SIZE,SIZE,1))],-1).astype(np.float32).ravel());b8.filepath_raw=str(dest);b8.file_format="PNG";b8.save()
        else:im.filepath_raw=str(dest);im.file_format="PNG";im.save()
        row.update(path=dest,sha256=sha(dest));imgs[kind]=row
    bpy.data.objects.remove(o,do_unlink=True);bpy.data.materials.remove(m)
    return imgs
def main():
    cfg,info=kit.kit_config.load_config(kit.REPO);(OUT/"glb").mkdir();(OUT/"render").mkdir()
    rows=[];shared=None;embedded={}
    for bk in KEYS:
        kit.reset_scene();B=kit.Building(bk,cfg,"peaceful");B.build();objs=B.emit()
        roof=[o for o in objs if o.type=="MESH" and any(m and m.name.split(".")[0] in ("MAT_SLATE_BLUEGRAY_A","MAT_SLATE_RIDGE_A") for m in o.data.materials)]
        slates=next(o for o in roof if o.name.endswith("_SLATES"));ridge=next(o for o in roof if o.name.endswith("_RIDGE"));assert len(roof)==2,[o.name for o in roof]
        smat=slates.data.materials[0];rmat=ridge.data.materials[0]
        if shared is None:
            scale=metres_per_uv(slates)
            pr=np.empty(len(slates.data.polygons),np.float32);slates.data.attributes["piece_rand"].data.foreach_get("value",pr)
            area=np.array([f.area for f in slates.data.polygons]);rm=(ramp_eval(smat,pr)*area[:,None]).sum(0)/area.sum()
            shared=bake_shared(smat,rm,scale);shared["metres_per_uv"]=scale;shared["ramp_mean"]=rm.tolist();log("KIT_ROOF_SHARED",{k:(v if not isinstance(v,dict) else {x:(str(y) if isinstance(y,Path) else y) for x,y in v.items()}) for k,v in shared.items()})
        # matched reference render of the building as generated (procedural roof)
        kit.setup_render(cfg,*RES,SPP);kit.add_lighting("peaceful");sc=bpy.context.scene;sc.render.threads_mode="AUTO";sc.view_settings.view_transform="Standard"
        kit.frame_camera(cfg,[o for o in objs if o.type=="MESH"],*RES)
        def render(name,mask=False):
            sc.cycles.samples=1 if mask else SPP;sc.render.film_transparent=True;p=OUT/"render"/(name+".png");sc.render.filepath=str(p);bpy.ops.render.render(write_still=True)
            im=bpy.data.images.load(str(p),check_existing=False);a=px(im);bpy.data.images.remove(im);return a
        hid={o.name:o.hide_render for o in sc.objects}
        for o in sc.objects:
            if (o.type=="MESH" and o not in roof) or o.name.startswith("STG_"):o.hide_render=True
        mask=render("%s__ROOFMASK"%bk,True)[...,3]>.5
        for o in sc.objects:o.hide_render=hid[o.name]
        ref=render("%s__PROC"%bk)
        # slates: COLOR_0 = exact ramp(piece_rand) * kT ; TVC_UV = UVMap / DOMAIN (exact)
        me=slates.data;pr=np.empty(len(me.polygons),np.float32);me.attributes["piece_rand"].data.foreach_get("value",pr)
        lt=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get("loop_total",lt)
        col=ramp_eval(smat,pr)*shared["Base Color"]["kT"];c=np.concatenate([np.repeat(col,lt,0),np.ones((len(me.loops),1),np.float32)],1)
        vc_clip=float((c[:,:3]>1).mean());c[:,:3]=np.clip(c[:,:3],0,1)
        ca=me.color_attributes.new("TVC_COLOR","BYTE_COLOR","CORNER");ca.data.foreach_set("color",c.ravel());me.color_attributes.active_color=ca
        uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["UVMap"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
        assert uv.min()>=0 and uv.max()<=DOMAIN,(uv.min(),uv.max())
        tv=me.uv_layers.new(name="TVC_UV");tv.data.foreach_set("uv",(uv/DOMAIN).astype(np.float32).ravel())
        # ridge: UV range spans up to +-20 inside single pieces -> per-building exact atlas bake (512), no seams
        rme=ridge.data;ra=rme.uv_layers.new(name="TVC_UV");rme.uv_layers.active=ra
        bpy.ops.object.select_all(action="DESELECT");ridge.select_set(True);bpy.context.view_layer.objects.active=ridge;sc.tool_settings.use_uv_select_sync=True
        bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT");bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.01)
        bpy.ops.uv.select_all(action="SELECT");bpy.ops.uv.pack_islands(rotate=True,margin_method="FRACTION",margin=.01,shape_method="CONCAVE");bpy.ops.object.mode_set(mode="OBJECT")
        rme.uv_layers["UVMap"].active_render=True   # procedural keeps reading its original UV
        rt=rmat.node_tree;rbs=next(n for n in rt.nodes if n.type=="BSDF_PRINCIPLED");rout=next(n for n in rt.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output);rsurf=rout.inputs["Surface"].links[0].from_socket
        ridge_imgs={};sc.cycles.samples=1
        for kind in ("Base Color","Roughness","Normal"):
            RS=512;im=bpy.data.images.new("KIT_%s_RIDGE_%s"%(bk.upper(),kind.replace(" ","_").upper()),RS,RS,alpha=False);im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
            fill=(.5,.5,1.,1.) if kind=="Normal" else (0,0,0,1);im.pixels.foreach_set(np.tile(np.array(fill,np.float32),RS*RS))
            tg=rt.nodes.new("ShaderNodeTexImage");tg.image=im;rt.nodes.active=tg;em=None
            if kind!="Normal":em=rt.nodes.new("ShaderNodeEmission");rt.links.new(rbs.inputs[kind].links[0].from_socket,em.inputs["Color"]);rt.links.new(em.outputs[0],rout.inputs["Surface"])
            assert "FINISHED" in bpy.ops.object.bake(type="NORMAL" if kind=="Normal" else "EMIT",margin=4,margin_type="EXTEND",use_clear=False,uv_layer="TVC_UV")
            if em:rt.nodes.remove(em);rt.links.new(rsurf,rout.inputs["Surface"])
            rt.nodes.remove(tg);dest=OUT/"ridge"/(im.name+".png");dest.parent.mkdir(exist_ok=True);im.filepath_raw=str(dest);im.file_format="PNG";im.save();im.pack()
            ridge_imgs[kind]=im
        rm2=bpy.data.materials.new("MAT_KIT_RIDGE_BAKED");rm2.use_nodes=True;t2=rm2.node_tree;t2.nodes.clear()
        b2=t2.nodes.new("ShaderNodeBsdfPrincipled");o2=t2.nodes.new("ShaderNodeOutputMaterial");t2.links.new(b2.outputs["BSDF"],o2.inputs["Surface"]);b2.inputs["Metallic"].default_value=0
        u2=t2.nodes.new("ShaderNodeUVMap");u2.uv_map="TVC_UV"
        for kind,im in ridge_imgs.items():
            n=t2.nodes.new("ShaderNodeTexImage");n.image=im;t2.links.new(u2.outputs["UV"],n.inputs["Vector"])
            if kind=="Normal":nm2=t2.nodes.new("ShaderNodeNormalMap");nm2.uv_map="TVC_UV";t2.links.new(n.outputs["Color"],nm2.inputs["Color"]);t2.links.new(nm2.outputs["Normal"],b2.inputs["Normal"])
            elif kind=="Roughness":sp2=t2.nodes.new("ShaderNodeSeparateColor");t2.links.new(n.outputs["Color"],sp2.inputs["Color"]);t2.links.new(sp2.outputs["Green"],b2.inputs["Roughness"])
            else:t2.links.new(n.outputs["Color"],b2.inputs["Base Color"])
        rme.uv_layers["TVC_UV"].active_render=False;rme.uv_layers["UVMap"].active_render=True
        # glTF material (shared images)
        base=bpy.data.images.load(str(shared["Base Color"]["path"]));base.colorspace_settings.name="sRGB"
        rough=bpy.data.images.load(str(shared["Roughness"]["path"]));rough.colorspace_settings.name="Non-Color"
        nor=bpy.data.images.load(str(shared["Normal"]["path"]));nor.colorspace_settings.name="Non-Color"
        m=bpy.data.materials.new("MAT_KIT_SLATE_TVC");m.use_nodes=True;t=m.node_tree;t.nodes.clear()
        bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"]);bs.inputs["Metallic"].default_value=0
        uvn=t.nodes.new("ShaderNodeUVMap");uvn.uv_map="TVC_UV"
        tb=t.nodes.new("ShaderNodeTexImage");tb.image=base;t.links.new(uvn.outputs["UV"],tb.inputs["Vector"])
        ca=t.nodes.new("ShaderNodeVertexColor");ca.layer_name="TVC_COLOR";mx=t.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1
        t.links.new(tb.outputs["Color"],mx.inputs["A"]);t.links.new(ca.outputs["Color"],mx.inputs["B"]);t.links.new(mx.outputs["Result"],bs.inputs["Base Color"])
        tr=t.nodes.new("ShaderNodeTexImage");tr.image=rough;t.links.new(uvn.outputs["UV"],tr.inputs["Vector"]);sp=t.nodes.new("ShaderNodeSeparateColor");t.links.new(tr.outputs["Color"],sp.inputs["Color"]);t.links.new(sp.outputs["Green"],bs.inputs["Roughness"])
        tn=t.nodes.new("ShaderNodeTexImage");tn.image=nor;t.links.new(uvn.outputs["UV"],tn.inputs["Vector"]);nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="TVC_UV"
        t.links.new(tn.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        slates.data.materials[0]=m;ridge.data.materials[0]=rm2
        path=OUT/"glb"/("KIT_%s_ROOF_TVC.glb"%bk.upper())
        bpy.ops.object.select_all(action="DESELECT")
        for o in roof:o.select_set(True)
        bpy.context.view_layer.objects.active=slates
        assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,
                                                       export_materials="EXPORT",export_image_format="WEBP",export_image_quality=90,export_vertex_color="ACTIVE",export_active_vertex_color_when_no_material=False)
        g,blob=glb_json(path)
        for mt_ in g["materials"]:
            p_=mt_["pbrMetallicRoughness"];assert "baseColorTexture" in p_ and "normalTexture" in mt_ and "metallicRoughnessTexture" in p_,("MISSING_TEXTURE",mt_.get("name"))
        mt=next(x for x in g["materials"] if x.get("name")=="MAT_KIT_SLATE_TVC");pr_=mt["pbrMetallicRoughness"]
        slate_prim=[p for mm in g["meshes"] for p in mm["primitives"] if g["materials"][p["material"]].get("name")=="MAT_KIT_SLATE_TVC"]
        assert slate_prim and all("COLOR_0" in p["attributes"] for p in slate_prim)
        texcoord=dict(base=pr_["baseColorTexture"].get("texCoord",0),mr=pr_["metallicRoughnessTexture"].get("texCoord",0),normal=mt["normalTexture"].get("texCoord",0))
        imgs={};ridge_img={}
        for i,im in enumerate(g["images"]):
            bv=g["bufferViews"][im["bufferView"]];h_=hashlib.sha256(blob[bv.get("byteOffset",0):bv.get("byteOffset",0)+bv["byteLength"]]).hexdigest()
            (ridge_img if "RIDGE" in im.get("name","") else imgs)[im.get("name",str(i))]=h_
        existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
        imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"];assert len(imp)==2 and any(len(o.data.color_attributes)>0 for o in imp)
        for o in roof:o.hide_render=True
        x=render("%s__GLB_TVC"%bk)
        row=dict(building=bk,slate_tris=sum(len(f.vertices)-2 for f in slates.data.polygons),ridge_tris=sum(len(f.vertices)-2 for f in ridge.data.polygons),
                 glb=dict(bytes=path.stat().st_size,sha256=sha(path),texcoord=texcoord,shared_image_sha256=imgs,ridge_image_sha256=ridge_img),colour_clip=vc_clip,
                 roof_mae=float(np.abs(x-ref)[mask][:,:3].mean()),roof_ssim=ssim(x,ref,mask),mask_pixels=int(mask.sum()))
        rows.append(row);log("KIT_ROOF_BUILDING",row);embedded[bk]=sorted(imgs.values())
    identical=all(v==embedded[KEYS[0]] for v in embedded.values());assert identical,"SHARED_IDENTITY_BROKEN"
    summary=dict(scope="KIT_ROOF_TVC_GLB_PEACEFUL_NOT_G2_NOT_ADOPTION",smoke=SMOKE,render=dict(res=RES,spp=SPP),textures=texrows,
                 shared={k:({x:(str(y) if isinstance(y,Path) else y) for x,y in v.items()} if isinstance(v,dict) else v) for k,v in shared.items()},
                 shared_image_bytes_identical_across_buildings=identical,buildings=rows,
                 approximations=["slate lichen term normalised by area-mean slate ramp (lichen tint x ramp/mean)"],ridge="per-building exact 512 atlas bake (UV range too wide for shared domain)",
                 unchanged=["roof geometry","per-slate colour (exact ramp)","other parts","doors/collision/anchors","states","transforms"])
    (OUT/"KIT_ROOF_TVC_SUMMARY.json").write_text(json.dumps(summary,indent=1));print("KIT_ROOF_TVC_COMPLETE",flush=True)
main()
