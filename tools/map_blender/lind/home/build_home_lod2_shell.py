"""HOME LOD2_far exterior shell: separate structure derived from the exact LOD0 source.

Follows the 2026-12-08 feasibility gate (non-target 21,950 + closed-component floor 13,380 > 8,000):
no further decimation of the dense meshes. Instead build an exterior-only far proxy:
  wall body  = convex hull of the four masonry walls + wall core + foundation (gabled prism)
  roof       = separate hulls of each slate plane, ridge, chimney+flashing, porch roof
  porch      = existing low-poly porch frame kept (344 tris) so the entrance reads at distance
Interior, furniture, small exterior props and staging are excluded from the far representation only;
the master and its objects are never deleted or modified. Appearance (Base Color, Roughness, tangent
Normal) is baked selected-to-active from the exact LOD0 surfaces onto one repacked atlas.
Verifies triangle count against the provisional 8,000 contract, GLB export/reimport, save/reopen,
and matched far-distance renders vs LOD0 (silhouette IoU, MAE, SSIM). Not G2/G4 acceptance.
"""
import sys,json,os,math
from pathlib import Path
import bpy,bmesh
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import restore_home_textures_lod_input as pack
import probe_home_lod1 as lod
import probe_home_pbr_glb as pbr
import probe_home_atlas_compare as cmp
SMOKE=os.environ.get("HOME_ATLAS_SMOKE")=="1"
RES=(400,250) if SMOKE else (800,500)
SPP=4 if SMOKE else 32
SIZE=1024
BUDGET=8000
WALL=["GEO_AIDANHOUSE_MASONRY_"+x for x in ("FRONT","REAR","EAST","WEST")]+["GEO_AIDANHOUSE_WALLCORE","GEO_AIDANHOUSE_FOUNDATION"]
HULLS={"WALL":WALL,"SLATES_FRONT":["GEO_AIDANHOUSE_SLATES_FRONT"],"SLATES_REAR":["GEO_AIDANHOUSE_SLATES_REAR"],
       "RIDGE":["GEO_AIDANHOUSE_RIDGE"],"CHIMNEY":["GEO_AIDANHOUSE_CHIMNEY","GEO_AIDANHOUSE_FLASHING"],
       "PORCH_ROOF":["GEO_AIDANHOUSE_PORCH_SLATES","GEO_AIDANHOUSE_PORCH_FLASHING"]}
KEEP=["GEO_AIDANHOUSE_PORCH","GEO_AIDANHOUSE_TIMBER"]   # porch frame + gable bargeboards read at distance
# Bake sources: every exterior surface that can be seen from outside at distance.
SOURCES=WALL+["GEO_AIDANHOUSE_SLATES_FRONT","GEO_AIDANHOUSE_SLATES_REAR","GEO_AIDANHOUSE_RIDGE","GEO_AIDANHOUSE_CHIMNEY",
       "GEO_AIDANHOUSE_FLASHING","GEO_AIDANHOUSE_PORCH_SLATES","GEO_AIDANHOUSE_PORCH_FLASHING","GEO_AIDANHOUSE_PORCH",
       "GEO_AIDANHOUSE_OPENINGS","GEO_AIDANHOUSE_GLASS","GEO_AIDANHOUSE_TIMBER","GEO_AIDANHOUSE_ROOFDECK"]
def log(k,d):print(k,json.dumps(d),flush=True)
def world_verts(names):
    pts=[]
    for n in names:
        o=bpy.data.objects[n];mw=o.matrix_world;pts+=[mw@v.co for v in o.data.vertices]
    return pts
def hull_part(bm,pts):
    vs=[bm.verts.new(p) for p in pts]
    res=bmesh.ops.convex_hull(bm,input=vs,use_existing_faces=False)
    junk=list({v for v in res["geom_interior"]+res["geom_unused"] if isinstance(v,bmesh.types.BMVert) and v.is_valid})
    bmesh.ops.delete(bm,geom=junk,context="VERTS")
def build_proxy():
    me=bpy.data.meshes.new("GEO_AIDANHOUSE_LOD2_FAR");bm=bmesh.new();parts={}
    for key,names in HULLS.items():
        sub=bmesh.new();hull_part(sub,world_verts(names))
        bmesh.ops.dissolve_limit(sub,angle_limit=math.radians(2.0),verts=sub.verts[:],edges=sub.edges[:])
        bmesh.ops.triangulate(sub,faces=sub.faces[:])
        parts[key]=len(sub.faces);tmp=bpy.data.meshes.new("tmp");sub.to_mesh(tmp);sub.free();bm.from_mesh(tmp);bpy.data.meshes.remove(tmp)
    for n in KEEP:
        o=bpy.data.objects[n];tmp=o.data.copy();tmp.transform(o.matrix_world);bm.from_mesh(tmp);parts[n]=sum(len(f.vertices)-2 for f in tmp.polygons);bpy.data.meshes.remove(tmp)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(me);bm.free()
    for p in me.polygons:p.use_smooth=False
    o=bpy.data.objects.new("GEO_AIDANHOUSE_LOD2_FAR",me);bpy.context.scene.collection.objects.link(o)
    return o,parts
GLASS_DARK=(.035,.038,.045,1)   # dark interior seen through crown glass at distance (LOD0 renders read near-black)
AO_DISTANCE=.25                   # local cavity/overlap occlusion only (slate laps, joints), not ground or eaves
AO_STRENGTH=.7                    # non-directional occlusion only; no directional light baked into Base Color
def selected_bake(low,kind,sources,root,size=None,prefix="LOD2"):
    SIZE=size or globals()["SIZE"]
    im=bpy.data.images.new(prefix+"_"+kind,width=SIZE,height=SIZE,alpha=False,float_buffer=False)
    im.colorspace_settings.name="sRGB" if kind=="Base Color" else "Non-Color"
    # Unfilled texels must decode to a flat normal, not (0,0,0) -> back-facing normal (black specks seen in run 48472953316).
    fill=(.5,.5,1.,1.) if kind=="Normal" else (1.,1.,1.,1.) if kind=="AO" else (0.,0.,0.,1.)
    im.pixels.foreach_set(np.tile(np.array(fill,np.float32),SIZE*SIZE))
    mat=low.data.materials[0];t=mat.node_tree;tgt=t.nodes.new("ShaderNodeTexImage");tgt.image=im;t.nodes.active=tgt
    states=[];seen=set()
    for s in sources:
        for m in s.data.materials:
            if not m or m.name in seen or kind in ("Normal","AO"):continue
            seen.add(m.name);mt=m.node_tree
            out=next(n for n in mt.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output)
            bs=next((n for n in mt.nodes if n.type=="BSDF_PRINCIPLED"),None)
            link=out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
            em=mt.nodes.new("ShaderNodeEmission")
            if m.name=="MAT_GLASS_CROWN_A":em.inputs["Color"].default_value=GLASS_DARK if kind=="Base Color" else (.08,.08,.08,1)
            elif bs is None:em.inputs["Color"].default_value=(.5,.5,.5,1) if kind=="Roughness" else (.2,.2,.2,1)
            else:
                sk=bs.inputs[kind]
                if sk.is_linked:mt.links.new(sk.links[0].from_socket,em.inputs["Color"])
                elif kind=="Roughness":v=sk.default_value;em.inputs["Color"].default_value=(v,v,v,1)
                else:em.inputs["Color"].default_value=sk.default_value
            mt.links.new(em.outputs[0],out.inputs["Surface"]);states.append((mt,out,link,em))
    bpy.ops.object.select_all(action="DESELECT")
    for s in sources:s.select_set(True)
    low.select_set(True);bpy.context.view_layer.objects.active=low
    sc=bpy.context.scene;sc.render.bake.use_selected_to_active=True;sc.render.bake.cage_extrusion=.35;sc.render.bake.max_ray_distance=.8
    try:
        sc.cycles.samples=(4 if SMOKE else 32) if kind=="AO" else 1
        ls=sc.world.light_settings;prev_d=ls.distance
        if kind=="AO":ls.distance=AO_DISTANCE
        assert "FINISHED" in bpy.ops.object.bake(type={"Normal":"NORMAL","AO":"AO"}.get(kind,"EMIT"),use_selected_to_active=True,cage_extrusion=.35,
                                                 max_ray_distance=.8,margin=4,margin_type="EXTEND",use_clear=False,uv_layer="UVMap")
        p=np.empty(SIZE*SIZE*4,np.float32);im.pixels.foreach_get(p);assert np.isfinite(p).all()
        dest=root/prefix.lower()/(prefix+"_"+kind.replace(" ","_")+".png");dest.parent.mkdir(exist_ok=True)
        im.filepath_raw=str(dest);im.file_format="PNG";im.save();im.pack()
        return im,p.reshape(SIZE,SIZE,4)
    finally:
        for mt,out,link,em in states:
            mt.nodes.remove(em)
            if link is not None:mt.links.new(link,out.inputs["Surface"])
        t.nodes.remove(tgt);sc.render.bake.use_selected_to_active=False;sc.cycles.samples=1;sc.world.light_settings.distance=prev_d
def main(source,ledger,contract,root):
    candidate=pack.run(source,ledger,root,render_views=False);assert pack.sha(candidate)==lod.EXPECTED
    q=json.loads(contract.read_text());assert q["lod_budgets_tris"]["LOD2_far"]==BUDGET
    before=pack.snapshot();graph=pack.graph()
    sc=bpy.context.scene;sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=1
    low,parts=build_proxy()
    tris=lod.tris(low);log("HOME_LOD2_PROXY",dict(triangles=tris,parts=parts,budget=BUDGET))
    assert tris<=BUDGET,("LOD2_OVER_BUDGET",tris)
    lo,hi=lod.bounds(low);src_lo=np.min([lod.bounds(bpy.data.objects[n])[0] for n in SOURCES],0);src_hi=np.max([lod.bounds(bpy.data.objects[n])[1] for n in SOURCES],0)
    footprint=dict(lod2_min=lo.tolist(),lod2_max=hi.tolist(),src_min=src_lo.tolist(),src_max=src_hi.tolist(),max_delta_BU=float(max(np.abs(lo-src_lo).max(),np.abs(hi-src_hi).max())))
    log("HOME_LOD2_FOOTPRINT",footprint);assert footprint["max_delta_BU"]<.05
    pbr.select(low);sc.tool_settings.use_uv_select_sync=True
    low.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.1519173,island_margin=.004,area_weight=0)
    # Soffits and the foundation underside are rarely or never visible at far range: give them fewer texels.
    bm=bmesh.from_edit_mesh(low.data);uvl=bm.loops.layers.uv["UVMap"];bm.faces.ensure_lookup_table();down=0
    for isl in cmp.uv_islands(bm,uvl):
        nz=[bm.faces[i].normal.z for i in isl]
        if max(nz)<-.5:
            k=.05 if max(nz)<-.95 else .3;ls=[l for i in isl for l in bm.faces[i].loops];c=sum((l[uvl].uv for l in ls),Vector((0,0)))/len(ls)
            for l in ls:l[uvl].uv=c+(l[uvl].uv-c)*k
            down+=1
    bmesh.update_edit_mesh(low.data)
    bpy.ops.uv.select_all(action="SELECT")
    assert "FINISHED" in bpy.ops.uv.pack_islands(rotate=True,rotate_method="ANY",scale=True,margin_method="FRACTION",margin=.004,shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    ras=cmp.raster(low,SIZE,"UVMap",np.ones(len(low.data.polygons),bool),eps=1e-6);ras["edge_tie_rule"]="texel centre within 1e-6 barycentric of an edge excluded";assert ras["overlap_texels"]==0,("UV_OVERLAP",ras,down)
    m=bpy.data.materials.new("MAT_AIDANHOUSE_LOD2_BAKED");m.use_nodes=True;low.data.materials.append(m)
    sources=[bpy.data.objects[n] for n in SOURCES]
    imgs={};stats={}
    for kind in ("Base Color","Roughness","Normal"):
        im,p=selected_bake(low,kind,sources,root);imgs[kind]=im
        v=p[...,:3].reshape(-1,3);stats[kind]=dict(mean=v.mean(0).tolist(),std=v.std(0).tolist(),sha256=pack.sha(Path(im.filepath_raw)))
    assert max(stats["Base Color"]["std"])>.01 and stats["Normal"]["mean"][2]>.4
    ao_im,ao=selected_bake(low,"AO",sources,root);stats["AO"]=dict(mean=float(ao[...,0].mean()),min=float(ao[...,0].min()),sha256=pack.sha(Path(ao_im.filepath_raw)))
    bc=imgs["Base Color"];p=np.empty(SIZE*SIZE*4,np.float32);bc.pixels.foreach_get(p);p=p.reshape(SIZE,SIZE,4)
    f=1-AO_STRENGTH*(1-ao[...,:1]);p[...,:3]*=f;bc.pixels.foreach_set(p.ravel());bc.update()
    dest=root/"lod2"/"LOD2_Base_Color_AO.png";bc.filepath_raw=str(dest);bc.file_format="PNG";bc.save();bc.pack()
    stats["Base Color"]["ao_multiplied_sha256"]=pack.sha(dest);bpy.data.images.remove(ao_im)
    t=m.node_tree;t.nodes.clear();bs=t.nodes.new("ShaderNodeBsdfPrincipled");out=t.nodes.new("ShaderNodeOutputMaterial");t.links.new(bs.outputs["BSDF"],out.inputs["Surface"])
    bs.inputs["Metallic"].default_value=0
    for kind,im in imgs.items():
        n=t.nodes.new("ShaderNodeTexImage");n.image=im
        if kind=="Normal":
            nm=t.nodes.new("ShaderNodeNormalMap");t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        elif kind=="Roughness":
            s=t.nodes.new("ShaderNodeSeparateColor");t.links.new(n.outputs["Color"],s.inputs["Color"]);t.links.new(s.outputs["Green"],bs.inputs["Roughness"])
        else:t.links.new(n.outputs["Color"],bs.inputs["Base Color"])
    after=pack.snapshot();assert all(after[n]==before[n] for n in before),"MASTER_CHANGED"
    assert all(graph[k]==v for k,v in pack.graph().items() if k in graph)
    # GLB roundtrip, WebP (smallest in the atlas comparison) and PNG reference.
    glbs=[];(root/"lod2glb").mkdir()
    for fmt in ("AUTO","WEBP"):
        path=root/"lod2glb"/("HOME_LOD2_FAR_%s.glb"%fmt)
        bpy.ops.object.select_all(action="DESELECT");low.select_set(True);bpy.context.view_layer.objects.active=low
        kw=dict(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True,export_normals=True,export_texcoords=True,export_materials="EXPORT",export_image_format=fmt)
        if fmt!="AUTO":kw["export_image_quality"]=90
        assert "FINISHED" in bpy.ops.export_scene.gltf(**kw)
        g=cmp.glb_json(path);pr=g["materials"][0]["pbrMetallicRoughness"];assert float(pr.get("metallicFactor",1))==0 and "normalTexture" in g["materials"][0]
        a=g["accessors"];gt=sum(a[p["indices"]]["count"]//3 for mm in g["meshes"] for p in mm["primitives"]);assert gt==tris
        existing=set(bpy.data.objects);assert "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path))
        imp=[o for o in bpy.data.objects if o not in existing and o.type=="MESH"];assert len(imp)==1 and lod.tris(imp[0])==tris
        d=float(max(np.abs(x-y).max() for x,y in zip(lod.bounds(imp[0]),lod.bounds(low))));assert d<1e-4
        for o in imp:bpy.data.objects.remove(o,do_unlink=True)
        glbs.append(dict(format=fmt,bytes=path.stat().st_size,sha256=pack.sha(path),triangles=gt,aabb_delta=d));log("HOME_LOD2_GLB",glbs[-1])
    # Matched far-distance renders: LOD0 (exact source, all exterior objects) vs LOD2 shell.
    sc.render.resolution_x,sc.render.resolution_y=RES;sc.render.resolution_percentage=100;sc.cycles.use_denoising=False;sc.render.image_settings.file_format="PNG"
    house=[o for o in sc.objects if o.type=="MESH" and o.name.startswith("GEO_AIDANHOUSE_") and o!=low]
    stage=[o for o in sc.objects if o.type=="MESH" and o.name.startswith("STG_")]
    hidden0={o.name:o.hide_render for o in sc.objects}
    c=(src_lo+src_hi)/2
    views={"game_far":((-11.5,-15.5,5.2),(.3,0,2.9)),"front_30":((c[0]-8,c[1]-29,4.0),(c[0],c[1],2.6)),
           "front_50":((c[0]-14,c[1]-48,6.0),(c[0],c[1],2.6)),"east_35":((c[0]+35,c[1]-6,5.0),(c[0],c[1],2.6)),
           "rear_35":((c[0]+9,c[1]+34,5.0),(c[0],c[1],2.6)),"high_40":((c[0]-20,c[1]-28,24.0),(c[0],c[1],1.5))}
    (root/"lod2render").mkdir();rows=[]
    with pack.render_only_camera(sc) as cam:
        cam.data.type="PERSP";cam.data.lens=35;cam.data.clip_start=.05
        def setvis(group,with_stage):
            for o in house:o.hide_render=hidden0[o.name] if group=="LOD0" else True
            low.hide_render=(group!="LOD2")
            for o in stage:o.hide_render=not with_stage
        for vn,(eye,tg) in views.items():
            out={}
            for g in ("LOD0","LOD2"):
                setvis(g,False);out[g+"_mask"]=cmp.render(sc,cam,eye,tg,root/"lod2render"/("%s__%s_MASK.png"%(vn,g)),mask=True)
                setvis(g,True);out[g]=cmp.render(sc,cam,eye,tg,root/"lod2render"/("%s__%s.png"%(vn,g)))
            m0=out["LOD0_mask"][...,3]>.5;m2=out["LOD2_mask"][...,3]>.5;u=m0|m2
            row=dict(view=vn,lod0_pixels=int(m0.sum()),lod2_pixels=int(m2.sum()),silhouette_iou=float((m0&m2).sum()/max(u.sum(),1)),
                     mae=float(np.abs(out["LOD0"]-out["LOD2"])[u][:,:3].mean()),ssim=cmp.ssim(out["LOD0"],out["LOD2"],u))
            rows.append(row);log("HOME_LOD2_VIEW",row)
    for o in sc.objects:o.hide_render=hidden0.get(o.name,o.hide_render)
    after=pack.snapshot();assert all(after[n]==before[n] for n in before)
    excluded=sorted(o.name for o in house if o.name not in SOURCES)  # object RNA is invalid after reopen
    work=root/"HOME_LOD2_FAR_UNAPPROVED.blend";bpy.ops.wm.save_as_mainfile(filepath=str(work),compress=True,relative_remap=False);wsha=pack.sha(work)
    bpy.ops.wm.open_mainfile(filepath=str(work),load_ui=False,use_scripts=False)
    o2=bpy.data.objects["GEO_AIDANHOUSE_LOD2_FAR"];assert lod.tris(o2)==tris and all(n.image.packed_file for n in o2.data.materials[0].node_tree.nodes if n.type=="TEX_IMAGE")
    assert all(pack.snapshot()[n]==before[n] for n in before) and pack.sha(source)==pack.SOURCE
    summary=dict(scope="LOD2_FAR_EXTERIOR_SHELL_CANDIDATE_NOT_G2_NOT_RUNTIME",smoke=SMOKE,triangles=tris,downward_islands_shrunk=down,
                 glass_far_color=GLASS_DARK,ao_strength=AO_STRENGTH,ao_distance_BU=AO_DISTANCE,budget_provisional=BUDGET,parts=parts,
                 excluded_from_far_representation_only=excluded,footprint=footprint,uv=ras,maps=stats,
                 glb=glbs,views=rows,work_blend=dict(sha256=wsha,bytes=work.stat().st_size,reopen=True),source_sha256=pack.SOURCE,packed_sha256=lod.EXPECTED,
                 collision_contract=dict(budget=q["lod_budgets_tris"]["collision"],note="existing COL_ boxes unchanged; LOD2 is render-only"))
    (root/"HOME_LOD2_FAR_SUMMARY.json").write_text(json.dumps(summary,indent=1))
    print("HOME_LOD2_FAR_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
