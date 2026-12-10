"""LOD1 representative native probe, exact existing HOME source, ephemeral output only."""
import sys,json,math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import restore_home_textures_lod_input as pack
import qa_aidan_house as qa
EXPECTED="73c10756d7c4df1c5d45aa97002f0e468ae0bdff838e491c80aa4db8650678c3"
TARGETS={**{"GEO_AIDANHOUSE_MASONRY_"+x:.17 for x in ("EAST","FRONT","REAR","WEST")},
         **{"GEO_AIDANHOUSE_SLATES_"+x:.21 for x in ("FRONT","REAR")}}
def bounds(o):
    p=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices],dtype=np.float64)
    return p.min(axis=0),p.max(axis=0)
def tris(o):
    return sum(len(f.vertices)-2 for f in o.data.polygons)
def main(source,ledger,contract,root,render_view=True):
    candidate=pack.run(source,ledger,root,render_views=False)
    assert pack.sha(candidate)==EXPECTED
    q=json.loads(contract.read_text());limit=q["lod_budgets_tris"]["LOD1_game"]
    bpy.context.view_layer.update()
    before=pack.snapshot();materials=pack.graph()
    geo=[o for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("GEO_")]
    original=sum(tris(o) for o in geo)
    assert original==229094 and set(TARGETS)<=set(before)
    rows=[]
    for name,ratio in TARGETS.items():
        o=bpy.data.objects[name];assert o.data.users==1 and not o.modifiers and not o.constraints
        old=qa.mesh_checks(o);lo,hi=bounds(o)
        bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
        mod=o.modifiers.new("QA_LOD1_COLLAPSE","DECIMATE");mod.decimate_type="COLLAPSE";mod.ratio=ratio;mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new=qa.mesh_checks(o);lo2,hi2=bounds(o)
        # Diagnostic tolerance, not locked design requirement.
        change=float(max(np.abs(lo-lo2).max(),np.abs(hi-hi2).max()))
        ok=(new["components"]==old["components"] and new["closed_components"]==old["closed_components"] and
            new["inverted_closed_components"]==0 and new["nonmanifold_edges_gt2"]==0 and new["boundary_edges"]==0 and
            new["degenerate_faces"]==0 and new["wire_edges"]==0 and new["uv"] and new["material_slots_ok"] and
            new["materials"]==old["materials"] and change<=.02)
        row=dict(name=name,ratio=ratio,before=old,after=new,aabb_max_delta_BU=change,bounded_pass=ok)
        rows.append(row);print("HOME_LOD1_MESH",json.dumps(row),flush=True)
    bpy.context.view_layer.update()
    after=pack.snapshot()
    assert set(before)==set(after) and pack.graph()==materials
    assert all(after[n]==before[n] for n in before if n not in TARGETS)
    assert all(after[n][:3]==before[n][:3] for n in TARGETS)
    total=sum(tris(o) for o in geo)
    checks=dict(triangle_budget=total<=limit,all_six_meshes=all(r["bounded_pass"] for r in rows),protected_objects=True,material_graph=True)
    assert pack.sha(candidate)==EXPECTED and pack.sha(source)==pack.SOURCE
    summary=dict(source_sha256=pack.SOURCE,packed_source_sha256=EXPECTED,original_geo_tris=original,lod1_geo_tris=total,
        budget=limit,protected_objects=len(before)-len(TARGETS),checks=checks,rows=rows,
        scope="BOUND_DIAGNOSTIC_COLLAPSE_NOT_ART_OR_RUNTIME")
    # Even a failed probe is saved only as a temporary, explicitly unapproved comparison, never overwriting input.
    dest=root/"HOME_LOD1_probe_UNAPPROVED.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    ch=pack.sha(dest);bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    assert pack.snapshot()==after and pack.graph()==materials and pack.sha(dest)==ch and pack.sha(candidate)==EXPECTED
    for im in bpy.data.images:
        if im.source=="FILE":
            assert im.packed_file
            assert __import__("hashlib").sha256(im.packed_file.data).hexdigest()==json.loads(ledger.read_text())["files"][Path(im.filepath).name]["sha256"]
    summary.update(candidate_sha256=ch,bytes=dest.stat().st_size,reopen=True)
    print("HOME_LOD1_PROBE_RESULT",json.dumps(summary),flush=True)
    if not render_view:return dest
    # Same previously qualified camera; technical actual image only, not visual acceptance.
    scene=bpy.context.scene
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8;scene.cycles.seed=0;scene.cycles.use_denoising=False
    scene.render.resolution_x=640;scene.render.resolution_y=400;scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
    with pack.render_only_camera(scene) as cam:
        cam.data.type="PERSP";cam.data.lens=40;cam.data.clip_start=.05;cam.location=(-11.5,-15.5,5.2)
        cam.rotation_euler=(Vector((.3,0,2.9))-cam.location).to_track_quat("-Z","Y").to_euler()
        png=root/"lod1_front.png";scene.render.filepath=str(png);bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(str(png),check_existing=False)
        assert tuple(im.size)==(640,400)
        px=np.empty(640*400*4,dtype=np.float32);im.pixels.foreach_get(px);assert np.isfinite(px).all() and float(px.reshape(-1,4)[:,:3].std(axis=0).max())>.01
        bpy.data.images.remove(im)
        print("HOME_LOD1_RENDER",json.dumps(dict(sha256=pack.sha(png),width=640,height=400)),flush=True)
    assert pack.snapshot()==after and pack.graph()==materials and pack.sha(dest)==ch and pack.sha(candidate)==EXPECTED and pack.sha(source)==pack.SOURCE
    print("HOME_LOD1_PROBE_COMPLETE",flush=True)
if __name__=="__main__":main(*map(Path,sys.argv[sys.argv.index("--")+1:]))
