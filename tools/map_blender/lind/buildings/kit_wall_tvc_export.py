"""BUILD kit wall field -> game GLB with shared texture identity + per-building COLOR_0 (TVC method).

TWO-MAP-COMPLETION-20261210 §2B; MAP-HQ #356 7577888026 limited GO. Kit walls (GEO_<BID>_WALLS, single
MAT_STONE_RUBBLE_LIMESTONE_A, face attribute piece_rand) are converted exactly:
  UV      : UVMap * uv_mult + (piece_rand, 7.31 * piece_rand)  baked into TEXCOORD_0 (sampler REPEAT; no transform)
  texture : one shared yellow_stone_wall-derived limestone map (desat 0.15 in linear, / k), identical bytes for
            every building; source set kept separate from HOME's rock_boulder_dry set
  COLOR_0 : per-corner bake of the kit procedural (tint, per-piece value/hue, cohesion-B wall multiplier from
            run 48488787133) with the texture replaced by its area-weighted surface mean, * k / mean
  rough   : original yellow_stone_wall rough map bytes (rough_mult 1.0); normal: original nor_gl bytes (strength as kit)
Peaceful state only (soot 0). Doors, openings, collision proxies, anchors, other parts and transforms are not
exported or modified. Compares procedural-B walls vs reimported GLB walls in matched renders per building.
Technical evidence only (no G2/G4/adoption). Native .blend not uploaded.
"""
import hashlib,json,math,os,struct,sys,urllib.request
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=Path(sys.argv[sys.argv.index("--")+1])
SMOKE=os.environ.get("BUILD_COHESION_SMOKE")=="1"
TEX=OUT/"tex";TEX.mkdir(parents=True,exist_ok=False);os.environ["LIND_BUILD_TEX"]=str(TEX)
KIT_TEX={"yellow_stone_wall_diff_1k.png":"2100bac0e46a9f7924d61227210e5c9345db61e7ac2c97fc06d7faa2825dcc99",
         "yellow_stone_wall_rough_1k.png":"46cf0d1b5ee6b763c73643284253bceb2025cdbe8d612499ad02dca7653f2ffc",
         "yellow_stone_wall_nor_gl_1k.png":"bb5ac423049296a0329609cafa739dd78417111341f700d0da01c4b90f973876"}
OTHER={"rock_boulder_dry_diff_1k.jpg":"20f653a42fb24f42aa40641663070d578678da49af18cc1049dbdd4ed8679f3c",
       "rock_boulder_dry_nor_gl_1k.jpg":"5915fea28a97357c78a04fb31c2516f1f7ed1b3a9cef4ae25aa93e4655e6c595",
       "rock_boulder_dry_rough_1k.jpg":"cc5229dd6bbdc4e817cb647e60242224b8e4f0237473ac018861ea243f2e8130",
       "rough_wood_diff_1k.jpg":"abc46d8e3163d911220f4ec3a4043b68d2b0c6d750513f80871211acfefb2a98",
       "rough_wood_nor_gl_1k.jpg":"3d1c6f098b66d93e52071b41834dd14a424d8cd2f7c4130c62dc062acfa65011",
       "rough_wood_rough_1k.jpg":"4e9ea9962a7e8b69057937e6723c4b0134b949c1ee5cdb5f3687a54113027b09",
       "weathered_brown_planks_diff_1k.jpg":"94833feda44e025a9139f7b5723ea84e4f0258d3b54939a79e1013c133085e29",
       "weathered_brown_planks_nor_gl_1k.jpg":"8d38f02f121c0e58eaedc19cd668faea21381ae3ff4d5332cd90de75e6683393",
       "weathered_brown_planks_rough_1k.jpg":"b80c45969d8299ca5f21de969f0269138a5e3e78e51fc911af809683d99c5bc9"}
def fetch(url,name,sha):
    with urllib.request.urlopen(url,timeout=60) as r:data=r.read(20*1024*1024+1)
    assert hashlib.sha256(data).hexdigest()==sha,("TEXTURE_SHA_MISMATCH",name);(TEX/name).write_bytes(data);return dict(name=name,sha256=sha,bytes=len(data))
texrows=[fetch("https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/yellow_stone_wall/"+n,n,s) for n,s in KIT_TEX.items()]
for n,s in OTHER.items():
    a=n.split("_diff_")[0] if "_diff_" in n else n.split("_nor_gl_")[0] if "_nor_gl_" in n else n.split("_rough_")[0]
    texrows.append(fetch("https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/%s/%s"%(a,n),n,s))
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(HERE))
import build_village_buildings as kit
KEYS=("inn","shop","house_a","house_b")
# Cohesion-B WALL multipliers measured in run 48488787133 (artifact 16373781952, COHESION_SUMMARY.json multipliers_B).
WALL_MUL=(1.0248803364009933,1.193169717009122,1.2454898247164914)
RES=(640,480) if SMOKE else (1280,960);SPP=4 if SMOKE else 32
def log(k,d):print(k,json.dumps(d),flush=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def to_lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def to_srgb(x):x=np.clip(x,0,1);return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def px(im):w,h=im.size;a=np.empty(w*h*4,np.float32);im.pixels.foreach_get(a);return a.reshape(h,w,4)
def glb_json(p):
    raw=p.read_bytes();n,k=struct.unpack_from("<I4s",raw,12);g=json.loads(raw[20:20+n]);bin_off=20+n
    bl,bk=struct.unpack_from("<I4s",raw,bin_off);blob=raw[bin_off+8:bin_off+8+bl];return g,blob
def ssim(a,b,m,r=3):
    def box(x):
        c=np.cumsum(np.cumsum(np.pad(x,((r+1,r),(r+1,r)),mode="edge"),0),1);k=2*r+1;return (c[k:,k:]-c[:-k,k:]-c[k:,:-k]+c[:-k,:-k])/(k*k)
    ya=a[...,:3]@[.2126,.7152,.0722];yb=b[...,:3]@[.2126,.7152,.0722];ma,mb=box(ya),box(yb);va=box(ya*ya)-ma*ma;vb=box(yb*yb)-mb*mb;cv=box(ya*yb)-ma*mb
    s=((2*ma*mb+1e-4)*(2*cv+9e-4))/((ma*ma+mb*mb+1e-4)*(va+vb+9e-4));return float(s[m].mean())
def wall_params(mat):
    t=mat.node_tree;vm=next(n for n in t.nodes if n.type=="VECT_MATH" and n.operation=="MULTIPLY_ADD")
    mult=float(vm.inputs[1].default_value[0]);mul_node=next(n for n in t.nodes if n.type=="MATH" and n.operation=="MULTIPLY" and abs(n.inputs[1].default_value-7.31)<1e-6)
    hsd=[n for n in t.nodes if n.type=="HUE_SAT" and not n.inputs["Hue"].is_linked];desat=1-hsd[0].inputs["Saturation"].default_value if hsd else 0.0
    nm=next(n for n in t.nodes if n.type=="NORMAL_MAP");rm=next((n for n in t.nodes if n.type=="MATH" and n.operation=="MULTIPLY" and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type=="TEX_IMAGE"),None)
    return dict(uv_mult=mult,offset_y=7.31,desat=desat,normal_strength=nm.inputs["Strength"].default_value,rough_mult=rough_mult_of(rm))
def rough_mult_of(n):return 1.0 if n is None else float(n.inputs[1].default_value)
def desat_lin(D,s):
    # Blender Hue/Saturation node (hue .5, value 1) on linear RGB: scale HSV saturation
    mx=D.max(-1,keepdims=True);mn=D.min(-1,keepdims=True)
    return mx-(mx-D)*(1-s)  # equivalent to s'=s*(1-desat) at constant V and hue
def main():
    cfg,info=kit.kit_config.load_config(kit.REPO)
    built={}
    # pass 1: build each building, bake per-corner colour with texture -> mean, collect for a single shared k
    D=None;stats={}
    (OUT/"glb").mkdir();(OUT/"render").mkdir()
    rows=[];vc_all=[]
    for bk in KEYS:
        kit.reset_scene();B=kit.Building(bk,cfg,"peaceful");B.build();objs=B.emit()
        wall=next(o for o in objs if o.type=="MESH" and o.name.endswith("_WALLS"));mat=wall.data.materials[0]
        assert [m.name.split(".")[0] for m in wall.data.materials]==["MAT_STONE_RUBBLE_LIMESTONE_A"],wall.name
        p=wall_params(mat);t=mat.node_tree
        diff=next(n.image for n in t.nodes if n.type=="TEX_IMAGE" and "_diff_" in n.image.name)
        if D is None:
            raw=px(diff)[...,:3]
            # float-buffer images (16-bit PNG) expose linear .pixels; byte images expose encoded values
            D=desat_lin(raw if diff.is_float else to_lin(raw),p["desat"]);stats["diff_is_float"]=bool(diff.is_float)
        # cohesion-B multiply before Base Color (same as run 48488787133)
        bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED");s=bs.inputs["Base Color"]
        mx=t.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1;mx.inputs["B"].default_value=(*WALL_MUL,1)
        t.links.new(s.links[0].from_socket,mx.inputs["A"]);t.links.new(mx.outputs["Result"],s)
        # matched reference render: building as generated + B walls (procedural)
        kit.setup_render(cfg,*RES,SPP);kit.add_lighting("peaceful");sc=bpy.context.scene;sc.render.threads_mode="AUTO";sc.view_settings.view_transform="Standard"
        cam=kit.frame_camera(cfg,[o for o in objs if o.type=="MESH"],*RES)
        def render(name,mask=False):
            sc.cycles.samples=1 if mask else SPP;sc.render.film_transparent=True;p2=OUT/"render"/(name+".png");sc.render.filepath=str(p2);bpy.ops.render.render(write_still=True)
            im=bpy.data.images.load(str(p2),check_existing=False);a=px(im);bpy.data.images.remove(im);return a
        hid={o.name:o.hide_render for o in sc.objects}
        for o in sc.objects:
            if o.type=="MESH" and o!=wall:o.hide_render=True
            if o.name.startswith("STG_"):o.hide_render=True
        wmask=render("%s__WALLMASK"%bk,True)[...,3]>.5
        for o in sc.objects:o.hide_render=hid[o.name]
        ref=render("%s__PROC_B"%bk)
        # surface mean of the desaturated texture as sampled through the kit UV transform
        me=wall.data;uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["UVMap"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
        pr=np.empty(len(me.polygons),np.float32);me.attributes["piece_rand"].data.foreach_get("value",pr)
        lt=np.empty(len(me.polygons),np.int32);me.polygons.foreach_get("loop_total",lt);prl=np.repeat(pr,lt)
        newuv=uv*p["uv_mult"]+np.stack([prl,prl*p["offset_y"]],1)
        co=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get("co",co);co=co.reshape(-1,3)
        tris=[];areas=[]
        for f in me.polygons:
            li=list(f.loop_indices);vi=list(f.vertices)
            for k in range(1,len(li)-1):
                tris.append(newuv[[li[0],li[k],li[k+1]]]);q=co[[vi[0],vi[k],vi[k+1]]];areas.append(np.linalg.norm(np.cross(q[1]-q[0],q[2]-q[0]))/2)
        tris=np.array(tris);w=np.array(areas);rng=np.random.default_rng(11);idx=rng.choice(len(tris),60000,p=w/w.sum())
        r1=np.sqrt(rng.random(60000));r2=rng.random(60000);bary=np.stack([1-r1,r1*(1-r2),r1*r2],1);uvp=(tris[idx]*bary[...,None]).sum(1)%1.0
        h,wd,_=D.shape;meff=D[(uvp[:,1]*h).astype(int).clip(0,h-1),(uvp[:,0]*wd).astype(int).clip(0,wd-1)].mean(0)
        # bake copy: texture colour (after kit desat HSV) replaced by meff
        mb=mat.copy();tb=mb.node_tree;hs=[n for n in tb.nodes if n.type=="HUE_SAT" and not n.inputs["Hue"].is_linked]
        src_sock=hs[0].outputs["Color"] if hs else next(n for n in tb.nodes if n.type=="TEX_IMAGE" and "_diff_" in n.image.name).outputs["Color"]
        rgb=tb.nodes.new("ShaderNodeRGB");rgb.outputs[0].default_value=(*meff.tolist(),1)
        for l in list(src_sock.links):tb.links.new(rgb.outputs[0],l.to_socket)
        bsb=next(n for n in tb.nodes if n.type=="BSDF_PRINCIPLED");outb=next(n for n in tb.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        em=tb.nodes.new("ShaderNodeEmission");tb.links.new(bsb.inputs["Base Color"].links[0].from_socket,em.inputs["Color"]);tb.links.new(em.outputs[0],outb.inputs["Surface"])
        me.materials[0]=mb;me.color_attributes.new("TVC_COLOR","BYTE_COLOR","CORNER");me.color_attributes.active_color=me.color_attributes["TVC_COLOR"]
        bpy.ops.object.select_all(action="DESELECT");wall.select_set(True);bpy.context.view_layer.objects.active=wall;sc.cycles.samples=1
        assert "FINISHED" in bpy.ops.object.bake(type="EMIT",target="VERTEX_COLORS",use_clear=True)
        c=np.empty(len(me.loops)*4,np.float32);me.color_attributes["TVC_COLOR"].data.foreach_get("color",c);c=c.reshape(-1,4)
        me.materials[0]=mat;bpy.data.materials.remove(mb)
        uvl=me.uv_layers.new(name="TVC_UV");uvl.data.foreach_set("uv",newuv.astype(np.float32).ravel())
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/("%s_stage.blend"%bk)),compress=True)
        built[bk]=dict(cam=cam,meff=meff,vc=c,ref=ref,wmask=wmask,params=p,uv_range=[float(newuv.min()),float(newuv.max())],faces=len(me.polygons),tris=int(sum(lt-2)))
        vc_all.append(c[:,:3]/meff)
    V=np.concatenate(vc_all);grid=np.linspace(0.5,2.0,61)
    cost=[float((D/k>1).mean()+(V*k>1).mean()) for k in grid];K=float(grid[int(np.argmin(cost))])
    # shared images (identical for all buildings)
    def save_img(name,arr,cs):
        im=bpy.data.images.new(name,width=arr.shape[1],height=arr.shape[0],alpha=False);im.colorspace_settings.name=cs
        enc=to_srgb(arr) if cs=="sRGB" else np.clip(arr,0,1);im.pixels.foreach_set(np.concatenate([enc,np.ones(arr.shape[:2]+(1,))],-1).astype(np.float32).ravel())
        dest=OUT/"shared"/(name+".png");dest.parent.mkdir(exist_ok=True);im.filepath_raw=str(dest);im.file_format="PNG";im.save();return dest
    shared_base=save_img("TVC_SHARED_YELLOW_STONE_WALL_LIMESTONE",D/K,"sRGB")
    shared=dict(base=dict(path=shared_base.name,sha256=sha(shared_base),k=K,clip=float((D/K>1).mean())),rough=KIT_TEX["yellow_stone_wall_rough_1k.png"],normal=KIT_TEX["yellow_stone_wall_nor_gl_1k.png"])
    shared["diff_is_float"]=stats.get("diff_is_float");log("KIT_TVC_SHARED",shared)
    glbs={}
    for bk in KEYS:
        info_b=built[bk];bpy.ops.wm.open_mainfile(filepath=str(OUT/("%s_stage.blend"%bk)),load_ui=False,use_scripts=False);sc=bpy.context.scene
        wall=next(o for o in sc.objects if o.type=="MESH" and o.name.endswith("_WALLS"));me=wall.data
        c=info_b["vc"].copy();c[:,:3]*=K/info_b["meff"];clip=float((c[:,:3]>1).mean());c[:,:3]=np.clip(c[:,:3],0,1);me.color_attributes["TVC_COLOR"].data.foreach_set("color",c.ravel())
        base=bpy.data.images.load(str(shared_base));base.colorspace_settings.name="sRGB"
        rough=bpy.data.images.load(str(TEX/"yellow_stone_wall_rough_1k.png"));rough.colorspace_settings.name="Non-Color"
        nor=bpy.data.images.load(str(TEX/"yellow_stone_wall_nor_gl_1k.png"));nor.colorspace_settings.name="Non-Color"
        m=bpy.data.materials.new("MAT_KIT_WALL_TVC_LIMESTONE");m.use_nodes=True;t=m.node_tree;t.nodes.clear()
        bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"]);bs.inputs["Metallic"].default_value=0
        uvn=t.nodes.new("ShaderNodeUVMap");uvn.uv_map="TVC_UV"
        tb=t.nodes.new("ShaderNodeTexImage");tb.image=base;t.links.new(uvn.outputs["UV"],tb.inputs["Vector"])
        ca=t.nodes.new("ShaderNodeVertexColor");ca.layer_name="TVC_COLOR"
        mx=t.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1
        t.links.new(tb.outputs["Color"],mx.inputs["A"]);t.links.new(ca.outputs["Color"],mx.inputs["B"]);t.links.new(mx.outputs["Result"],bs.inputs["Base Color"])
        tr=t.nodes.new("ShaderNodeTexImage");tr.image=rough;t.links.new(uvn.outputs["UV"],tr.inputs["Vector"]);sp=t.nodes.new("ShaderNodeSeparateColor");t.links.new(tr.outputs["Color"],sp.inputs["Color"])
        if abs(info_b["params"]["rough_mult"]-1)>1e-6:
            mm=t.nodes.new("ShaderNodeMath");mm.operation="MULTIPLY";mm.inputs[1].default_value=info_b["params"]["rough_mult"];t.links.new(sp.outputs["Green"],mm.inputs[0]);t.links.new(mm.outputs[0],bs.inputs["Roughness"])
        else:t.links.new(sp.outputs["Green"],bs.inputs["Roughness"])
        tn=t.nodes.new("ShaderNodeTexImage");tn.image=nor;t.links.new(uvn.outputs["UV"],tn.inputs["Vector"]);nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="TVC_UV";nm.inputs["Strength"].default_value=info_b["params"]["normal_strength"]
        t.links.new(tn.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        me.materials[0]=m;me.uv_layers.active=me.uv_layers["TVC_UV"];me.uv_layers["TVC_UV"].active_render=True
        path=OUT/"glb"/("KIT_%s_WALLS_TVC.glb"%bk.upper())
        bpy.ops.object.select_all(action="DESELECT");wall.select_set(True);bpy.context.view_layer.objects.active=wall
        assert "FINISHED" in bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,
                                                       export_materials="EXPORT",export_image_format="WEBP",export_image_quality=90,export_vertex_color="ACTIVE",export_active_vertex_color_when_no_material=False)
        g,blob=glb_json(path);prims=[p for mm in g["meshes"] for p in mm["primitives"]]
        assert all("COLOR_0" in p["attributes"] and "TEXCOORD_0" in p["attributes"] for p in prims)
        assert "KHR_texture_transform" not in g.get("extensionsUsed",[])
        samplers=g.get("samplers",[]);assert all(s.get("wrapS",10497)==10497 and s.get("wrapT",10497)==10497 for s in samplers)
        imgs={}
        for i,im in enumerate(g["images"]):
            bv=g["bufferViews"][im["bufferView"]];imgs[im.get("name",str(i))]=hashlib.sha256(blob[bv.get("byteOffset",0):bv.get("byteOffset",0)+bv["byteLength"]]).hexdigest()
        tc=g["accessors"][prims[0]["attributes"]["TEXCOORD_0"]]
        existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
        imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"];assert len(imp)==1 and len(imp[0].data.color_attributes)>0
        wall.hide_render=True
        kit.setup_render(cfg,*RES,SPP)  # same render settings
        sc=bpy.context.scene;sc.render.threads_mode="AUTO";sc.view_settings.view_transform="Standard";sc.render.film_transparent=True;sc.cycles.samples=SPP
        p2=OUT/"render"/("%s__GLB_TVC.png"%bk);sc.render.filepath=str(p2);bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(str(p2),check_existing=False);x=px(im);bpy.data.images.remove(im)
        msk=info_b["wmask"];ref=info_b["ref"]
        row=dict(building=bk,faces=info_b["faces"],tris=info_b["tris"],uv_range=info_b["uv_range"],tex_uv_accessor_minmax=[tc.get("min"),tc.get("max")],
                 glb=dict(bytes=path.stat().st_size,sha256=sha(path),embedded_image_sha256=imgs,color_0=True,sampler_repeat=True),
                 colour_clip=clip,walls_mae=float(np.abs(x-ref)[msk][:,:3].mean()),walls_ssim=ssim(x,ref,msk),mask_pixels=int(msk.sum()),params=info_b["params"])
        rows.append(row);log("KIT_TVC_BUILDING",row);glbs[bk]=imgs
    # shared identity: base colour / rough / normal images byte-identical across all four GLBs
    sets=[sorted(v.values()) for v in glbs.values()];identical=all(s==sets[0] for s in sets)
    summary=dict(scope="KIT_WALL_TVC_GLB_PEACEFUL_NOT_G2_NOT_ADOPTION",smoke=SMOKE,render=dict(res=RES,spp=SPP),textures=texrows,shared=shared,
                 shared_image_bytes_identical_across_buildings=identical,buildings=rows,wall_multiplier_B=WALL_MUL,
                 not_exported=["doors/openings","collision","anchors","other parts","burning/ruin states"],uv_scale="kit uv_mult and per-piece offset baked exactly")
    assert identical,"SHARED_TEXTURE_IDENTITY_BROKEN"
    (OUT/"KIT_TVC_SUMMARY.json").write_text(json.dumps(summary,indent=1));print("KIT_TVC_COMPLETE",flush=True)
main()
