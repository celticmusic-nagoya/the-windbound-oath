"""HOME exterior LOD1 full PBR bake using the method selected in run 48472953316 (V2 family).

Exact source -> qualified LOD1 (59,202 GEO tris, existing decimation) -> exterior objects grouped into
three shared atlases (masonry / roof / timber+props). Per group: hidden-face island shrink, concave
rotated repack, atlas size chosen from measured visible texel density (target >= 64 px/m, cap 2048),
bake Base Color / Roughness / Metallic / tangent Normal (flat-normal prefill), glTF-compatible baked
material. Glass keeps its constant transmission material (not baked). Interior stays out of the
exterior LOD1 (separate interior-load contract); master and interior objects are not modified.
Exports WebP q90 GLB (+PNG reference), verifies reimport, saves/reopens the work copy and renders
matched views: LOD0 master, LOD1 procedural, LOD1 baked GLB. Technical evidence, not G2/G4/adoption.
"""
import sys,json,os,math
from pathlib import Path
import bpy,bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
import restore_home_textures_lod_input as pack
import probe_home_lod1 as lod
import probe_home_pbr_glb as pbr
import probe_home_atlas_compare as cmp
import build_home_lod2_shell as shell
SMOKE=os.environ.get("HOME_ATLAS_SMOKE")=="1"
cmp.RES=RES=(400,250) if SMOKE else (800,500);cmp.SPP=SPP=4 if SMOKE else 32
TARGET_PX_PER_M=64;PACK_MARGIN=.002
P="GEO_AIDANHOUSE_"
GROUPS={"MASONRY":[P+"MASONRY_FRONT",P+"MASONRY_REAR",P+"MASONRY_EAST",P+"MASONRY_WEST",P+"CHIMNEY",P+"FOUNDATION",P+"PORCH"],
        # wall core is seen only through mortar joints: own small atlas instead of halving masonry density
        "MORTAR_CORE":[P+"WALLCORE"],
        # Decimated slates (ratio .21) collapse flat laps into domes (actual renders, this probe): the main roof is a
        # separate slab baked from the LOD0 slates instead (see ROOF_SLAB); small trims keep their own geometry.
        "ROOF_TRIM":[P+"RIDGE",P+"PORCH_SLATES",P+"FLASHING",P+"PORCH_FLASHING"],
        "TIMBER_PROPS":[P+"OPENINGS",P+"TIMBER",P+"PROPS_EXT",P+"PROPS_PLANTS",P+"PROPS_LAUNDRY"]}
UNBAKED=[P+"GLASS"]
FIXED_SIZE={"MORTAR_CORE":256}
SLAB_SIZE=1024
SLAB_SOURCES=[P+"SLATES_FRONT",P+"SLATES_REAR",P+"ROOFDECK"]       # appended from the exact LOD0 candidate
REPLACED_BY_SLAB=[P+"SLATES_FRONT",P+"SLATES_REAR",P+"ROOFDECK"]   # LOD1 objects not exported (kept in scene)
def build_roof_slab(candidate,root):
    with bpy.data.libraries.load(str(candidate),link=False) as (src,dst):dst.objects=list(SLAB_SOURCES)
    srcs=[o for o in dst.objects]
    for o in srcs:bpy.context.scene.collection.objects.link(o);o.hide_render=True
    assert len(srcs)==3 and lod.tris(srcs[0])>5000 and lod.tris(srcs[1])>5000,[lod.tris(o) for o in srcs]  # exact LOD0, not decimated
    me=bpy.data.meshes.new(P+"ROOF_SLAB_LOD1");bm=bmesh.new()
    for o in srcs[:2]:
        sub=bmesh.new();shell.hull_part(sub,[o.matrix_world@v.co for v in o.data.vertices])
        bmesh.ops.dissolve_limit(sub,angle_limit=math.radians(2.0),verts=sub.verts[:],edges=sub.edges[:]);bmesh.ops.triangulate(sub,faces=sub.faces[:])
        tmp=bpy.data.meshes.new("tmp");sub.to_mesh(tmp);sub.free();bm.from_mesh(tmp);bpy.data.meshes.remove(tmp)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(me);bm.free()
    slab=bpy.data.objects.new(P+"ROOF_SLAB_LOD1",me);bpy.context.scene.collection.objects.link(slab)
    slab.data.uv_layers.new(name="UVMap");pbr.select(slab);bpy.context.scene.tool_settings.use_uv_select_sync=True
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.004,area_weight=0)
    bm=bmesh.from_edit_mesh(me);uvl=bm.loops.layers.uv["UVMap"];bm.faces.ensure_lookup_table()
    for isl in cmp.uv_islands(bm,uvl):
        if max(bm.faces[i].normal.z for i in isl)<-.5:
            ls=[l for i in isl for l in bm.faces[i].loops];c=sum((l[uvl].uv for l in ls),Vector((0,0)))/len(ls)
            for l in ls:l[uvl].uv=c+(l[uvl].uv-c)*.3
    bmesh.update_edit_mesh(me);bpy.ops.uv.select_all(action="SELECT")
    assert "FINISHED" in bpy.ops.uv.pack_islands(rotate=True,rotate_method="ANY",scale=True,margin_method="FRACTION",margin=.003,shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    ras=cmp.raster(slab,SLAB_SIZE,"UVMap",np.ones(len(me.polygons),bool),eps=1e-6);assert ras["overlap_texels"]==0
    m=bpy.data.materials.new("MAT_AIDANHOUSE_LOD1_ROOF_SLAB_BAKED");m.use_nodes=True;me.materials.append(m)
    for o in srcs:o.hide_render=False
    imgs={};stats={}
    for kind in ("Base Color","Roughness","Normal"):
        im,p=shell.selected_bake(slab,kind,srcs,root,size=SLAB_SIZE,prefix="LOD1_ROOF_SLAB");imgs[kind]=im
        v=p[...,:3].reshape(-1,3);stats[kind]=dict(mean=v.mean(0).tolist(),std=v.std(0).tolist(),sha256=pack.sha(Path(im.filepath_raw)))
        if kind=="Normal":stats[kind]["unfilled_black_texels"]=int((p[...,:3].max(-1)<.02).sum())
    ao_im,ao=shell.selected_bake(slab,"AO",srcs,root,size=SLAB_SIZE,prefix="LOD1_ROOF_SLAB")
    bc=imgs["Base Color"];px=np.empty(SLAB_SIZE*SLAB_SIZE*4,np.float32);bc.pixels.foreach_get(px);px=px.reshape(SLAB_SIZE,SLAB_SIZE,4)
    px[...,:3]*=1-shell.AO_STRENGTH*(1-ao[...,:1]);bc.pixels.foreach_set(px.ravel());bc.update()
    dest=root/"lod1_roof_slab"/"LOD1_ROOF_SLAB_Base_Color_AO.png";bc.filepath_raw=str(dest);bc.file_format="PNG";bc.save();bc.pack()
    stats["AO"]=dict(mean=float(ao[...,0].mean()),sha256=pack.sha(Path(ao_im.filepath_raw)));bpy.data.images.remove(ao_im)
    assert stats["Normal"]["unfilled_black_texels"]==0 and stats["Normal"]["mean"][2]>.4
    t=m.node_tree;t.nodes.clear();bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"]);bs.inputs["Metallic"].default_value=0
    for kind,im in imgs.items():
        n=t.nodes.new("ShaderNodeTexImage");n.image=im
        if kind=="Normal":nm=t.nodes.new("ShaderNodeNormalMap");t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        elif kind=="Roughness":sp=t.nodes.new("ShaderNodeSeparateColor");t.links.new(n.outputs["Color"],sp.inputs["Color"]);t.links.new(sp.outputs["Green"],bs.inputs["Roughness"])
        else:t.links.new(n.outputs["Color"],bs.inputs["Base Color"])
    # appended LOD0 sources were only bake inputs: remove them (and their appended datablocks) from the work copy
    for o in srcs:
        me2=o.data;bpy.data.objects.remove(o,do_unlink=True)
        if me2.users==0:bpy.data.meshes.remove(me2)
    area=sum(f.area for f in me.polygons if f.normal.z>-.5)
    row=dict(group="ROOF_SLAB",objects=[slab.name],source="LOD0 "+",".join(SLAB_SOURCES),triangles=lod.tris(slab),atlas_size=SLAB_SIZE,uv=ras,
             visible_texel_px_per_m=math.sqrt(ras["coverage"]*SLAB_SIZE**2/area),maps=stats,ao=dict(distance=shell.AO_DISTANCE,strength=shell.AO_STRENGTH),
             gpu_rgba8_mip_bytes_estimate=int(SLAB_SIZE*SLAB_SIZE*4*4/3*3))
    log("HOME_LOD1_GROUP",row);return slab,row
GLASS_DARK=(.035,.038,.045,1)  # small transmissive prop glass inside baked groups: dark interior read (as LOD2)
def log(k,d):print(k,json.dumps(d),flush=True)
def views(lo,hi):
    c=(lo+hi)/2;y0=float(lo[1]);cx=float(c[0])
    return {"game_far":((-11.5,-15.5,5.2),(.3,0,2.9)),"mid_front":((cx-2.5,y0-7.0,2.2),(cx,y0,1.9)),
            "near_wall":((cx-1.0,y0-2.2,1.6),(cx-.4,y0,1.35)),"roof_near":((cx+.6,y0-1.2,6.6),(cx,y0+2.6,4.6)),
            "east_20":((c[0]+20,c[1]-4,3.5),(c[0],c[1],2.4)),"rear_20":((c[0]+5,c[1]+19,3.5),(c[0],c[1],2.4))}
def render_set(sc,vs,root,tag,show_only=None,hide=()):
    out={};(root/"lod1render").mkdir(exist_ok=True)
    hidden0={o.name:o.hide_render for o in sc.objects}
    with pack.render_only_camera(sc) as cam:
        cam.data.type="PERSP";cam.data.lens=35;cam.data.clip_start=.05
        for vn,(eye,tg) in vs.items():
            for o in sc.objects:
                if o.name in hidden0:o.hide_render=hidden0[o.name] or (o.name in hide)
            if show_only is not None:
                for o in sc.objects:
                    if o.type=="MESH" and o.name in hidden0:o.hide_render=o.name not in show_only
                out[vn]=cmp.render(sc,cam,eye,tg,root/"lod1render"/("%s__%s.png"%(vn,tag)),mask=True)
            else:out[vn]=cmp.render(sc,cam,eye,tg,root/"lod1render"/("%s__%s.png"%(vn,tag)))
    for o in sc.objects:
        if o.name in hidden0:o.hide_render=hidden0[o.name]
    return out
def prep_materials(o):
    originals=list(o.data.materials);copies=[]
    for i,m in enumerate(originals):
        mc=m.copy();o.data.materials[i]=mc;copies.append(mc);t=mc.node_tree
        uv=t.nodes.new("ShaderNodeUVMap");uv.uv_map="UVMap"
        for n in list(t.nodes):
            if n.type=="TEX_COORD":
                for l in list(n.outputs["UV"].links):t.links.new(uv.outputs["UV"],l.to_socket)
            if n.type=="NORMAL_MAP" and n.space=="TANGENT":n.uv_map="UVMap"
        bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        if m.name=="MAT_GLASS_CROWN_A":
            bs.inputs["Transmission Weight"].default_value=0;bs.inputs["Base Color"].default_value=GLASS_DARK;bs.inputs["Roughness"].default_value=.08
        for key in ("Transmission Weight","Emission Strength"):
            s=bs.inputs[key];assert not s.is_linked and abs(float(s.default_value))<1e-7,(m.name,key)
    return originals,copies
def group_bake(objs,kind,copies,size,margin,root,gname):
    im=bpy.data.images.new("%s_%s"%(gname,kind),width=size,height=size,alpha=False,float_buffer=False)
    im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
    fill=(.5,.5,1.,1.) if kind=="Normal" else (0.,0.,0.,1.)
    im.pixels.foreach_set(np.tile(np.array(fill,np.float32),size*size))
    states=[]
    for m in copies:
        t=m.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED")
        out=next(n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
        tgt=t.nodes.new("ShaderNodeTexImage");tgt.image=im;t.nodes.active=tgt
        link=out.inputs["Surface"].links[0].from_socket;em=None
        if kind!="Normal":
            em=t.nodes.new("ShaderNodeEmission")
            if kind=="MASK":em.inputs["Color"].default_value=(1,1,1,1)
            else:
                s=bs.inputs[kind]
                if s.is_linked:t.links.new(s.links[0].from_socket,em.inputs["Color"])
                elif kind in("Roughness","Metallic"):v=float(s.default_value);em.inputs["Color"].default_value=(v,v,v,1)
                else:em.inputs["Color"].default_value=s.default_value
            t.links.new(em.outputs[0],out.inputs["Surface"])
        states.append((t,out,link,em,tgt))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    try:
        assert "FINISHED" in bpy.ops.object.bake(type="NORMAL" if kind=="Normal" else "EMIT",margin=0 if kind=="MASK" else margin,
                                                 margin_type="EXTEND",use_clear=False,uv_layer="QA_BAKE")
        p=np.empty(size*size*4,np.float32);im.pixels.foreach_get(p);p=p.reshape(size,size,4);assert np.isfinite(p).all()
        if kind=="MASK":return im,p
        dest=root/"lod1atlas"/("%s_%s.png"%(gname,kind.replace(" ","_")));dest.parent.mkdir(exist_ok=True)
        im.filepath_raw=str(dest);im.file_format="PNG";im.save();im.pack();return im,p
    finally:
        for t,out,link,em,tgt in states:
            if em is not None:t.nodes.remove(em);t.links.new(link,out.inputs["Surface"])
            t.nodes.remove(tgt)
def author_group(gname,names,trees,root):
    objs=[bpy.data.objects[n] for n in names]
    for o in objs:assert o.data.users==1 and o.data.uv_layers.get("UVMap"),o.name
    occ={o.name:cmp.hidden_faces(o,trees) for o in objs}
    mats={o.name:prep_materials(o) for o in objs};copies=[m for o in objs for m in mats[o.name][1]]
    for o in objs:
        a=o.data.uv_layers.new(name="QA_BAKE",do_init=False);o.data.uv_layers.active=a;a.active_render=True
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0];bpy.context.scene.tool_settings.use_uv_select_sync=True
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.004,area_weight=.15)
    shrunk=0
    for o in objs:
        bm=bmesh.from_edit_mesh(o.data);uvl=bm.loops.layers.uv["QA_BAKE"];bm.faces.ensure_lookup_table()
        for isl in cmp.uv_islands(bm,uvl):
            if all(occ[o.name][i] for i in isl):
                ls=[l for i in isl for l in bm.faces[i].loops];c=sum((l[uvl].uv for l in ls),Vector((0,0)))/len(ls)
                for l in ls:l[uvl].uv=c+(l[uvl].uv-c)*cmp.SHRINK
                shrunk+=1
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.select_all(action="SELECT")
    assert "FINISHED" in bpy.ops.uv.pack_islands(rotate=True,rotate_method="ANY",scale=True,merge_overlap=False,margin_method="FRACTION",margin=PACK_MARGIN,shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    # Overlap is checked across the whole group because all objects share one image.
    vis_area=sum(float(np.array([f.area for f in o.data.polygons])[~occ[o.name]].sum()) for o in objs)
    probe=1024;cnt=np.zeros((probe,probe),np.uint16);visc=np.zeros((probe,probe),bool)
    for o in objs:
        r=cmp.raster(o,probe,"QA_BAKE",~occ[o.name],eps=1e-6);assert r["overlap_texels"]==0,(o.name,r)
    # Group-level union raster
    def union(size):
        tot=np.zeros((size,size),np.uint16);vv=np.zeros((size,size),bool)
        for o in objs:
            me=o.data;uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers["QA_BAKE"].data.foreach_get("uv",uv);uv=uv.reshape(-1,2)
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
                    ins=(l1>=1e-6)&(l2>=1e-6)&(1-l1-l2>=1e-6);tot[y0:y1,x0:x1]+=ins
                    if not occ[o.name][f.index]:vv[y0:y1,x0:x1]|=ins
        return dict(coverage=float((tot>0).mean()),visible_coverage=float(vv.mean()),overlap_texels=int((tot>1).sum()))
    u=union(probe);assert u["overlap_texels"]==0,(gname,u)
    dens=lambda s:math.sqrt(u["visible_coverage"]*s*s/vis_area)
    size=FIXED_SIZE.get(gname) or (1024 if dens(1024)>=TARGET_PX_PER_M else 2048)
    margin=max(2,round(PACK_MARGIN*size))
    mp=group_bake(objs,"MASK",copies,size,0,root,gname)[1];mask=mp[...,:3].mean(2)>.5;bpy.data.images.remove(bpy.data.images["%s_MASK"%gname]);del mp
    imgs={};stats={}
    for kind in ("Base Color","Roughness","Metallic","Normal"):
        im,data=group_bake(objs,kind,copies,size,margin,root,gname);imgs[kind]=im;vals=data[mask,:3]
        stats[kind]=dict(mean=vals.mean(0).tolist(),std=vals.std(0).tolist(),sha256=pack.sha(Path(im.filepath_raw)))
        if kind=="Base Color":stats[kind]["mip_leak"]=cmp.mip_leak(data[...,:3],mask)
        if kind=="Normal":stats[kind]["unfilled_black_texels"]=int((data[...,:3].max(-1)<.02).sum())
        del data,vals
    assert stats["Normal"]["unfilled_black_texels"]==0 and stats["Normal"]["mean"][2]>.4 and max(stats["Base Color"]["std"])>.003
    metal=stats["Metallic"]["mean"][0]>1e-4
    m=bpy.data.materials.new("MAT_AIDANHOUSE_LOD1_%s_BAKED"%gname);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
    uvn=t.nodes.new("ShaderNodeUVMap");uvn.uv_map="QA_BAKE";bs.inputs["Metallic"].default_value=0
    for kind,im in imgs.items():
        if kind=="Metallic" and not metal:continue
        n=t.nodes.new("ShaderNodeTexImage");n.image=im;t.links.new(uvn.outputs["UV"],n.inputs["Vector"])
        if kind=="Normal":
            nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map="QA_BAKE";t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        elif kind in("Roughness","Metallic"):
            sp=t.nodes.new("ShaderNodeSeparateColor");t.links.new(n.outputs["Color"],sp.inputs["Color"]);t.links.new(sp.outputs["Green"],bs.inputs[kind])
        else:t.links.new(n.outputs["Color"],bs.inputs["Base Color"])
    for o in objs:
        o.data.materials.clear();o.data.materials.append(m)
        for f in o.data.polygons:f.material_index=0
        o.data.uv_layers.remove(o.data.uv_layers["UVMap"]);o.data.uv_layers.active=o.data.uv_layers["QA_BAKE"];o.data.uv_layers["QA_BAKE"].active_render=True
    for mc in copies:bpy.data.materials.remove(mc)
    row=dict(group=gname,objects=names,triangles=sum(lod.tris(o) for o in objs),atlas_size=size,bake_margin_px=margin,
             visible_texel_px_per_m=dens(size),density_at_1024=dens(1024),uv=u,hidden_faces=int(sum(v.sum() for v in occ.values())),
             shrunk_islands=shrunk,visible_area_m2=vis_area,metallic_texture=metal,maps=stats,
             gpu_rgba8_mip_bytes_estimate=int(size*size*4*4/3*(3+metal)))
    log("HOME_LOD1_GROUP",row);return objs,row
def main(source,ledger,contract,root):
    # 1) LOD0 master reference renders (separate temporary restore; same exact source bytes).
    ref_root=root.parent/(root.name+"-lod0ref")
    pack.run(source,ledger,ref_root,render_views=False)
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.use_denoising=False
    sc.render.resolution_x,sc.render.resolution_y=RES;sc.render.resolution_percentage=100;sc.render.image_settings.file_format="PNG"
    ext=[n for g in GROUPS.values() for n in g]+UNBAKED
    lo=np.min([lod.bounds(bpy.data.objects[n])[0] for n in ext],0);hi=np.max([lod.bounds(bpy.data.objects[n])[1] for n in ext],0);vs=views(lo,hi)
    root.parent.mkdir(exist_ok=True)
    lod0=render_set(sc,vs,ref_root,"LOD0")
    # 2) qualified LOD1 restoration (asserts exact packed and LOD1 hashes)
    candidate=lod.main(source,ledger,contract,root,render_view=False);assert pack.sha(candidate)==pbr.EXPECTED
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.use_denoising=False
    sc.render.resolution_x,sc.render.resolution_y=RES;sc.render.resolution_percentage=100;sc.render.image_settings.file_format="PNG"
    (root/"lod1render").mkdir()
    import shutil
    for f in (ref_root/"lod1render").glob("*.png"):shutil.copy(f,root/"lod1render"/f.name)
    before=pack.snapshot();graph=pack.graph()
    masks=render_set(sc,vs,root,"MASK",show_only=set(ext))
    proc=render_set(sc,vs,root,"LOD1_PROCEDURAL")
    sc.cycles.samples=1;sc.render.bake.use_selected_to_active=False
    dg=bpy.context.evaluated_depsgraph_get()
    trees=[BVHTree.FromObject(o,dg) for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("GEO_") and not o.hide_render]
    rows=[];baked=[]
    for g,names in GROUPS.items():
        objs,row=author_group(g,names,trees,root);rows.append(row);baked+=objs
    slab,srow=build_roof_slab(root/"HOME_exact_textures_candidate.blend",root);rows.append(srow)  # exact packed LOD0, not the LOD1 file
    after=pack.snapshot()
    untouched=[n for n in before if n not in ext and n!=slab.name]
    assert all(after[n]==before[n] for n in untouched),"NON_EXTERIOR_OBJECT_CHANGED"
    for n in ext:assert after[n][:7]==before[n][:7],("GEOMETRY_OR_TRANSFORM_CHANGED",n)
    expo=[bpy.data.objects[n] for n in ext if n not in REPLACED_BY_SLAB]+[slab]
    glbs=[];(root/"lod1glb").mkdir()
    for fmt in ("WEBP","AUTO"):
        path=root/"lod1glb"/("HOME_LOD1_EXTERIOR_BAKED_%s.glb"%fmt)
        bpy.ops.object.select_all(action="DESELECT")
        for o in expo:o.select_set(True)
        bpy.context.view_layer.objects.active=expo[0]
        kw=dict(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,export_materials="EXPORT",export_image_format=fmt)
        if fmt!="AUTO":kw["export_image_quality"]=90
        assert "FINISHED" in bpy.ops.export_scene.gltf(**kw)
        g=cmp.glb_json(path);a=g["accessors"];gt=sum(a[p["indices"]]["count"]//3 for mm in g["meshes"] for p in mm["primitives"])
        assert gt==sum(lod.tris(o) for o in expo)
        for mm in g["materials"]:
            if "BAKED" in mm.get("name","") and "SLAB" not in mm.get("name",""):
                pr=mm["pbrMetallicRoughness"];assert "baseColorTexture" in pr and "metallicRoughnessTexture" in pr and "normalTexture" in mm
        existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
        imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"]
        for o in [o for o in bpy.data.objects if o not in existing and o.type!="MESH"]:bpy.data.objects.remove(o,do_unlink=True)
        assert len(imp)==len(expo) and sum(lod.tris(o) for o in imp)==gt
        ilo=np.min([lod.bounds(o)[0] for o in imp],0);ihi=np.max([lod.bounds(o)[1] for o in imp],0)
        d=float(max(np.abs(ilo-lo).max(),np.abs(ihi-hi).max()))
        info=dict(format=fmt,bytes=path.stat().st_size,sha256=pack.sha(path),triangles=gt,meshes=len(imp),materials=len(g["materials"]),
                  images=len(g["images"]),extensions=g.get("extensionsUsed",[]),aabb_delta_vs_lod0_BU=d);glbs.append(info);log("HOME_LOD1_GLB",info)
        if fmt=="WEBP":keep=imp
        else:
            for o in imp:bpy.data.objects.remove(o,do_unlink=True)
    assert max(g["aabb_delta_vs_lod0_BU"] for g in glbs)<.05
    for o in keep:o.name="GLBIMPORT_"+o.name
    slab.hide_render=True
    glbr=render_set(sc,vs,root,"LOD1_BAKED_GLB_WEBP",hide=set(ext)|{slab.name})
    slab.hide_render=False
    metrics=[]
    for vn in vs:
        m=masks[vn][...,3]>.5
        row=dict(view=vn,mask_pixels=int(m.sum()))
        for a,b,key in ((proc,lod0,"lod1proc_vs_lod0"),(glbr,proc,"lod1baked_vs_lod1proc"),(glbr,lod0,"lod1baked_vs_lod0")):
            row[key]=dict(mae=float(np.abs(a[vn]-b[vn])[m][:,:3].mean()),ssim=cmp.ssim(a[vn],b[vn],m))
        metrics.append(row);log("HOME_LOD1_VIEW",row)
    for o in keep:bpy.data.objects.remove(o,do_unlink=True)
    work=root/"HOME_LOD1_EXTERIOR_BAKED_UNAPPROVED.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(work),compress=True,relative_remap=False);wsha=pack.sha(work)
    snap=pack.snapshot()
    bpy.ops.wm.open_mainfile(filepath=str(work),load_ui=False,use_scripts=False)
    assert pack.snapshot()==snap and pack.sha(work)==wsha and pack.sha(source)==pack.SOURCE
    for n in [n for g in GROUPS.values() for n in g]+[P+"ROOF_SLAB_LOD1"]:
        mt=bpy.data.objects[n].data.materials[0];assert mt.name.endswith("_BAKED") and all(x.image.packed_file for x in mt.node_tree.nodes if x.type=="TEX_IMAGE")
    col=[o for o in bpy.data.objects if o.name.startswith("COL_")];coltris=sum(lod.tris(o) for o in col)
    summary=dict(scope="EXTERIOR_LOD1_BAKED_CANDIDATE_NOT_G2_NOT_RUNTIME",smoke=SMOKE,render=dict(res=RES,spp=SPP),method="V2 family from run 48472953316",
                 target_px_per_m=TARGET_PX_PER_M,groups=rows,unbaked=UNBAKED,interior_excluded=sorted(n for n in untouched if n.startswith(P)),
                 exterior_triangles=sum(r["triangles"] for r in rows)+sum(lod.tris(bpy.data.objects[n]) for n in UNBAKED),
                 not_exported_replaced_by_roof_slab=REPLACED_BY_SLAB,
                 gpu_rgba8_mip_bytes_estimate=sum(r["gpu_rgba8_mip_bytes_estimate"] for r in rows),glb=glbs,views=metrics,
                 collision=dict(objects=len(col),triangles=coltris,contract=300,unchanged=True),
                 work_blend=dict(sha256=wsha,bytes=work.stat().st_size,reopen=True),source_sha256=pack.SOURCE,lod1_sha256=pbr.EXPECTED)
    (root/"HOME_LOD1_EXTERIOR_BAKED_SUMMARY.json").write_text(json.dumps(summary,indent=1))
    print("HOME_LOD1_BAKED_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
