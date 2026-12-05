"""Isolated four-building layout/interface probe using existing scenic V8/V9/V11 anchors.
No terrain restoration, no canonical transform or runtime route acceptance.
"""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_village_buildings as kit
import state_fixed_candidate as fixed
import state_compare as qa
import ruin_roof_candidate as ruin

# Exact provisional anchor values in HQ #364 at 9064c316:
# V8 73ce0d1f, V9 87275d39, V11 97f0a321.
PLACEMENTS=(("house_a",(-16,8,0),0),("house_b",(-24,-9.1,0),180),
            ("inn",(18.5,8.8,0),0),("shop",(26,-9.8,0),180))
STATES=("peaceful","burning","ruin")


def bounds(points):
    return [[min(p[i] for p in points) for i in range(3)],
            [max(p[i] for p in points) for i in range(3)]]


def coords(ob):
    return [tuple(ob.matrix_world@v.co) for v in ob.data.vertices]


def matrix(ob):
    return [[float(v) for v in row] for row in ob.matrix_world]


def distance_xy(p,bb):
    return math.hypot(*(max(bb[0][i]-p[i],0,p[i]-bb[1][i]) for i in range(2)))


def main(root):
    root.mkdir(parents=True,exist_ok=False)
    cfg,info=kit.kit_config.load_config(kit.REPO)
    assert not info["fallback_used"]
    baseline={}; reports={}; allpts=[]; native={}
    kit.KR.gable_roof=ruin.collapsed_roof
    try:
        for state in STATES:
            kit.reset_scene()
            records={}
            for key,offset,yaw in PLACEMENTS:
                before=set(bpy.data.objects.keys())
                b=kit.Building(key,cfg,state,offset=offset); b.build()
                if state=="peaceful":
                    baseline[key]={k:fixed.snapshot(b.parts[k],b.mats) for k in fixed.FIXED}
                else:
                    for k in fixed.FIXED:
                        fixed.apply_fixed(b.parts[k],b.mats,baseline[key][k])
                objs=b.emit()
                bpy.context.view_layer.update()
                new=[o for o in bpy.data.objects if o.name not in before]
                transform=Matrix.Translation(Vector(offset))@Matrix.Rotation(math.radians(yaw),4,"Z")@Matrix.Translation(-Vector(offset))
                for o in new:
                    o.matrix_world=transform@o.matrix_world
                bpy.context.view_layer.update()
                pts=[p for o in objs for p in coords(o)]
                allpts.extend(tuple(o.matrix_world@Vector(p)) for o in objs for p in o.bound_box)
                anchors={o.name:dict(matrix_world=matrix(o),door_state=o.get("door_state"),
                                      links_to=o.get("links_to"),runtime_id=o.get("runtime_id"))
                         for o in new if o.get("anchor_kind")=="door"}
                assert len(anchors)==2
                collisions={o.name:bounds(coords(o)) for o in new if o.type=="MESH" and o.name.startswith("COL_")}
                assert collisions
                parts={o.name:dict(bounds=bounds(coords(o)),vertices=len(o.data.vertices),
                                   faces=len(o.data.polygons),triangles=sum(len(f.vertices)-2 for f in o.data.polygons),
                                   matrix_world=matrix(o))
                       for o in objs}
                records[key]=dict(bldg_id=b.bid,anchor_offset=offset,yaw=yaw,
                    render_bounds=bounds(pts),door_anchors=anchors,collision_bounds=collisions,parts=parts)
            # Central straight segment only, as defined by V11 curve, no assumed terrain z.
            samples=[(-32.5+i*75/300,0) for i in range(301)]
            clearance={key:min(distance_xy(p,d["render_bounds"]) for p in samples)
                       for key,d in records.items()}
            for key,d in records.items():
                d["central_segment_aabb_clearance_BU"]=clearance[key]
            pairs=[]
            for i,(k,a) in enumerate(records.items()):
                for j,(q,b) in enumerate(records.items()):
                    if j<=i:continue
                    ab,bb=a["render_bounds"],b["render_bounds"]
                    pairs.append(dict(a=k,b=q,xy_aabb_overlap=all(ab[0][n]<bb[1][n] and bb[0][n]<ab[1][n] for n in range(2))))
            p=root/f"layout_{state}.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(p),compress=True)
            h=qa.sha_file(p)
            native[state]=(p,h)
            reports[state]=dict(buildings=records,pairs=pairs,central_segment_samples=len(samples),native_sha256=h)
            print("BUILD_LAYOUT_STATE",json.dumps(dict(state=state,clearance=clearance,pairs=pairs,
                     buildings={k:dict(render_bounds=d["render_bounds"],door_anchors=d["door_anchors"],
                                       collision_bounds=d["collision_bounds"],parts=len(d["parts"]))
                                for k,d in records.items()}),sort_keys=True),flush=True)
        # Compare exact anchor and collision geometry across states; door state may change.
        for key in reports["peaceful"]["buildings"]:
            a=reports["peaceful"]["buildings"][key]
            for state in STATES[1:]:
                b=reports[state]["buildings"][key]
                assert a["collision_bounds"]==b["collision_bounds"],(key,state,"collision changed")
                assert set(a["door_anchors"])==set(b["door_anchors"])
                for n,v in a["door_anchors"].items():
                    assert v["matrix_world"]==b["door_anchors"][n]["matrix_world"],(key,state,n)
        c=qa.shared_camera(allpts,960,360,elevation=27,azimuth=-18)
        for state,(p,h) in native.items():
            assert qa.sha_file(p)==h
            bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
            for ob in bpy.context.scene.objects:
                if ob.type=="LIGHT":ob.hide_render=True
            kit.setup_render(cfg,960,360,8)
            scene=bpy.context.scene
            scene.cycles.use_denoising=False
            kit.add_lighting("peaceful")
            cd=bpy.data.cameras.new("LAYOUT_COMPARE"); cd.type="ORTHO"; cd.ortho_scale=c["ortho_scale"]
            cd.clip_start=c["clip_start"];cd.clip_end=c["clip_end"]
            cam=bpy.data.objects.new("LAYOUT_COMPARE",cd);scene.collection.objects.link(cam)
            cam.matrix_world=Matrix(c["matrix_world"]);scene.camera=cam
            bpy.context.view_layer.update()
            assert all(0<=v.x<=1 and 0<=v.y<=1 and cd.clip_start<=v.z<=cd.clip_end for v in
                       (world_to_camera_view(scene,cam,Vector(p)) for p in allpts))
            out=root/f"layout_{state}.png"; sec=kit.render_to(str(out))
            assert out.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
            assert qa.sha_file(p)==h
            reports[state]["render_sha256"]=qa.sha_file(out)
            print("BUILD_LAYOUT_RENDER",json.dumps(dict(state=state,sha256=qa.sha_file(out),seconds=sec)),flush=True)
        result=dict(status="SCENIC_LAYOUT_INTERFACE_PROBE_NOT_WORLD_QA",source_hq="9064c3163f2907d63f1e5fde83da9c709348f3b1",
                    frame="provisional local BU; no canonical transform",camera=c,states=reports,
                    limitations=["No terrain, HOME, ECO, bridges, monument, or interior debris in this probe",
                                 "AABB central segment only; not collision or gameplay acceptance",
                                 "No PBR assets; fallback technical render"])
        (root/"layout_interface.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        print("BUILD_LAYOUT_INTERFACE_PASS",json.dumps(dict(report_sha256=qa.sha_file(root/"layout_interface.json"),
              states=len(reports),building_instances=4,door_transforms_preserved=True,collision_bounds_preserved=True)),flush=True)
    finally:
        kit.KR.gable_roof=ruin.ORIGINAL


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
