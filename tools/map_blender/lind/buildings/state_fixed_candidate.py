"""Isolated BUILD masonry continuity candidate; never edits source .blend files.
Reuses the current public kit, preserving its original generator and old candidates.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_village_buildings as kit
import state_compare as qa

FIXED = ("walls", "plinth", "dressing", "chimney")
ROLES = ("stone_wall", "stone_dressed", "clay", "lead")
FIELDS = ("faces", "face_mat", "face_rand", "seg", "vert_seg", "uv_scale")


def snapshot(builder, mats, fixed=True):
    data = {k: copy.deepcopy(getattr(builder,k)) for k in FIELDS}
    data["verts"] = [tuple(v) for v in builder.verts]
    data["face_uv"] = [[tuple(uv) for uv in face] for face in builder.face_uv]
    data["matrix"] = [list(row) for row in builder.M]
    if fixed:
        data["roles"] = [next(role for role in ROLES if mats[role] == mat) for mat in builder.mats]
    else:
        data["roles"] = [mat.name for mat in builder.mats]
    return data


def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,allow_nan=False).encode()).hexdigest()


def apply_fixed(builder, mats, data):
    assert [list(row) for row in builder.M] == data["matrix"], "placement changed"
    for k in FIELDS:
        setattr(builder,k,copy.deepcopy(data[k]))
    builder.verts = [Vector(v) for v in data["verts"]]
    builder.face_uv = [[tuple(uv) for uv in face] for face in data["face_uv"]]
    builder.mats = [mats[role] for role in data["roles"]]


def native_attrs(path, sha, bid, state):
    # Independently reopen each saved file and compare evaluated coordinates/connectivity.
    points, hashes, after = qa.inspect_native(path,sha,bid,state)
    assert sha == after
    attrs={}
    suffix = "" if state=="peaceful" else "_"+state.upper()
    for part in ("WALLS","PLINTH","DRESSINGS","CHIMNEY"):
        ob = bpy.context.scene.objects.get("GEO_"+bid+"_"+part+suffix)
        if not ob:
            continue
        me=ob.data
        attrs[part]=digest({"uv":[list(x.uv) for x in me.uv_layers["UVMap"].data],
                            "piece_rand":[x.value for x in me.attributes["piece_rand"].data],
                            "material_slots":[x.material.name for x in ob.material_slots],
                            "face_material":[x.material_index for x in me.polygons]})
    return points,hashes,attrs


def main(root):
    root.mkdir(parents=True,exist_ok=False)
    cfg,info=kit.kit_config.load_config(kit.REPO)
    assert not info["fallback_used"]
    for key in ("inn","shop","house_a","house_b","house_c","storage"):
        baseline=None
        points=[]; shapes={}; attrs={}; sources={}; changes={}
        for state in ("peaceful","burning","ruin"):
            kit.reset_scene()
            b=kit.Building(key,cfg,state); b.build()
            fixed={k:snapshot(b.parts[k],b.mats) for k in FIXED}
            mutable={k:digest(snapshot(v,b.mats,False)) for k,v in b.parts.items() if k not in FIXED}
            anchors=repr((b.anchors,b.collisions,b.fx,b.lights))
            if baseline is None:
                baseline=fixed
                changes[state]=[]
            else:
                changes[state]=[k for k in FIXED if digest(fixed[k])!=digest(baseline[k])]
                for k in FIXED:
                    apply_fixed(b.parts[k],b.mats,baseline[k])
                    assert digest(snapshot(b.parts[k],b.mats))==digest(baseline[k]), (key,state,k)
                assert mutable=={k:digest(snapshot(v,b.mats,False)) for k,v in b.parts.items() if k not in FIXED}
                assert anchors==repr((b.anchors,b.collisions,b.fx,b.lights))
            b.emit()
            path=root/f"{key}_{state}.blend"
            bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
            sha=qa.sha_file(path)
            pp,hh,aa=native_attrs(path,sha,b.bid,state)
            expected={"WALLS","PLINTH","DRESSINGS"} | (set() if key=="storage" else {"CHIMNEY"})
            assert set(hh)==expected==set(aa), (key,state,hh.keys(),aa.keys())
            points.extend(pp); shapes[state]=hh; attrs[state]=aa; sources[state]=sha
        for state in ("burning","ruin"):
            assert shapes[state]==shapes["peaceful"], (key,state,"geometry")
            assert attrs[state]==attrs["peaceful"], (key,state,"uv/face attributes/material slot identity")
        c=qa.shared_camera(points,1280,960)
        scene=bpy.context.scene
        data=bpy.data.cameras.new("QA_camera"); data.type="ORTHO"; data.ortho_scale=c["ortho_scale"]
        data.clip_start=c["clip_start"]; data.clip_end=c["clip_end"]
        cam=bpy.data.objects.new("QA_camera",data); scene.collection.objects.link(cam)
        cam.matrix_world=Matrix(c["matrix_world"]); scene.camera=cam
        scene.render.resolution_x,scene.render.resolution_y=c["resolution"]
        scene.render.resolution_percentage=100
        scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
        bpy.context.view_layer.update()
        assert all(0<=p.x<=1 and 0<=p.y<=1 and data.clip_start<=p.z<=data.clip_end for p in
                   (world_to_camera_view(scene,cam,Vector(v)) for v in points))
        print("BUILD_FIXED_TRIPLE",json.dumps(dict(building=key,pre_fix_differences=changes,
              persistent_components=sorted(shapes["peaceful"]),source_sha256=sources,
              shape_sha256=shapes,attribute_sha256=attrs,mutable_buffers_unchanged=True,
              camera=c,texture_fallback=bool(kit.KM.REPORT["missing"])),sort_keys=True),flush=True)
    print("BUILD_FIXED_6_TRIPLES_PASS",flush=True)


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
