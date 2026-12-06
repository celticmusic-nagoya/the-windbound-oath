"""Read-only exact HOME candidate mesh QA; no save/render/publication."""
import hashlib,json,sys,math
from pathlib import Path
import bpy,bmesh
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import qa_aidan_house as old

EXPECTED="d35432e415fd1ad96f95487d647f80dfdc6ba7028a001424c39259e67ec5e00a"
LEGACY="3a18c72842a5e998881d4b8cf39860499a48f3d87dad4f7ce99bb0ef026fb4e9"
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def run(path):
    assert tuple(bpy.app.version)==(5,3,0)
    actual=sha(path)
    print("HOME_EXACT_SOURCE",json.dumps(dict(sha256=actual,expected=EXPECTED,legacy_qa=LEGACY,bytes=path.stat().st_size)),flush=True)
    # Distinguish exact artifact source from tracked candidate if they differ.
    if actual!=EXPECTED:
        print("HOME_SOURCE_HOLD_HASH_MISMATCH",flush=True)
        return
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    meshes=[o for o in bpy.data.objects if o.type=="MESH"]
    rows={}
    for o in meshes:
        a=old.mesh_checks(o)
        bm=bmesh.new();bm.from_mesh(o.data)
        a["same_direction_shared_edges"]=sum(len(e.link_faces)==2 and not e.is_contiguous for e in bm.edges)
        bm.free()
        a["vertices"]=len(o.data.vertices)
        a["world_matrix_determinant"]=o.matrix_world.to_3x3().determinant()
        a["finite_vertices"]=all(math.isfinite(x) for v in o.data.vertices for x in v.co)
        a["finite_uv"]=all(math.isfinite(x) for uv in o.data.uv_layers for loop in uv.data for x in loop.uv)
        rows[o.name]=a
    sums={k:sum(a[k] for a in rows.values()) for k in ("vertices","faces","tris","components","closed_components","inverted_closed_components","boundary_edges","nonmanifold_edges_gt2","wire_edges","degenerate_faces","same_direction_shared_edges")}
    porch=rows["GEO_AIDANHOUSE_PORCH_SLATES"]
    contract=json.loads(Path("docs/production/lind/home/arch-kit-contract.v1.json").read_text())
    shell_cols=("FOUNDATION","WALL_SHELL","MASONRY","TIMBER","ROOF_STRUCT","ROOF_SLATE","OPENINGS","CHIMNEY","PORCH")
    shell_mats=sorted({m.name for c in shell_cols for o in bpy.data.collections[c].all_objects if o.type=="MESH" for m in o.data.materials if m})
    all_mats=sorted({m.name for o in meshes if not o.name.startswith("STG_") for m in o.data.materials if m})
    def tris(c):return sum(rows[o.name]["tris"] for o in bpy.data.collections[c].all_objects if o.type=="MESH")
    budget=contract["lod_budgets_tris"]
    used={"LOD0_master_house_shell":sum(tris(c) for c in shell_cols),"LOD0_props_ext":tris("PROPS_EXT"),"LOD0_interior":tris("INTERIOR"),"collision":tris("COLLISION")}
    anchors={o.name:[float(v) for v in o.matrix_world.translation] for o in bpy.data.objects if o.name.startswith("ANC_")}
    checks={"mesh_inventory":len(rows)==42,"finite":all(a["finite_vertices"] and a["finite_uv"] for a in rows.values()),"positive_object_transforms":all(a["world_matrix_determinant"]>0 for a in rows.values()),"degenerate_zero":sums["degenerate_faces"]==0,"nonmanifold_zero":sums["nonmanifold_edges_gt2"]==0,"wire_zero":sums["wire_edges"]==0,"shared_direction_zero":sums["same_direction_shared_edges"]==0,"inverted_zero":sums["inverted_closed_components"]==0,"porch_94_closed_outward":porch["closed_components"]==94 and porch["inverted_closed_components"]==0 and porch["boundary_edges"]==0,"closed_required":all(a["boundary_edges"]==0 for n,a in rows.items() if n not in old.OPEN_OK),"uv_material":all(a["uv"] and a["material_slots_ok"] for n,a in rows.items() if not n.startswith("COL_")),"budgets":all(v<=budget[k] for k,v in used.items()),"shell_material_limit":len(shell_mats)<=contract["max_unique_materials_per_building"],"required_anchors":all(n in anchors for n in old.REQUIRED_ANCHORS),"collision_hidden":all(o.hide_render for o in meshes if o.name.startswith("COL_")) and any(o.name.startswith("COL_") for o in meshes)}
    assert sha(path)==actual
    print("HOME_NATIVE_REOPEN_QA",json.dumps(dict(source_sha256=actual,mesh_objects=len(rows),sums=sums,porch=porch,checks=checks,rows=rows,budget_used=used,budget_limits={k:budget[k] for k in used},shell_materials=shell_mats,shell_material_limit=contract["max_unique_materials_per_building"],all_material_count=len(all_mats),anchors=anchors,external_libraries=len(bpy.data.libraries),unpacked_file_images=sum(im.source=="FILE" and not im.packed_file for im in bpy.data.images),source_unchanged=True,scope="READ_ONLY_NATIVE_MESH_NOT_FULL_G1_G3_G4"),sort_keys=True),flush=True)
    print("HOME_NATIVE_REOPEN_MEASURED",flush=True)
if __name__=="__main__":run(Path(sys.argv[sys.argv.index("--")+1]))
