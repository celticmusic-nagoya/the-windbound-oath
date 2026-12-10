"""Technical matched-camera rendering of public kit candidates, not G2 art review.
Temporary output only; no publication or changes to original/native inputs.
"""
import json
import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, str(Path(__file__).resolve().parent))
import state_fixed_candidate as fixed
import state_compare as qa
import build_village_buildings as kit

STATES = ("peaceful", "burning", "ruin")
WIDTH, HEIGHT = 480, 360


def pixels(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    try:
        assert tuple(img.size) == (WIDTH, HEIGHT)
        v = np.empty(WIDTH*HEIGHT*4, dtype=np.float32)
        img.pixels.foreach_get(v)
        assert np.isfinite(v).all()
        return v.reshape(HEIGHT, WIDTH, 4)
    finally:
        bpy.data.images.remove(img)


def delta(a,b):
    union=(a[:,:,3]>.5)|(b[:,:,3]>.5)
    both=(a[:,:,3]>.5)&(b[:,:,3]>.5)
    assert union.any() and both.any()
    d=np.abs(a[:,:,:3]-b[:,:,:3])
    return dict(silhouette_iou=float(both.sum()/union.sum()),
                rgb_mae_on_overlap=float(d[both].mean()),
                changed_overlap_pixels=int((d[both].max(axis=1)>2/255).sum()),
                overlap_pixels=int(both.sum()))


def main(root):
    assert not root.exists()
    root.mkdir()
    # R2 outputs were ephemeral, so reproduce the verified generator, not old native masters.
    native=root/"native"
    fixed.main(native)
    cfg, info=kit.kit_config.load_config(kit.REPO)
    assert not info["fallback_used"]
    for key in ("inn","shop","house_a","house_b","house_c","storage"):
        bid=kit.kit_config.BUILDINGS[key]["bldg_id"]
        points=[]; paths={}; shas={}
        for state in STATES:
            p=native/f"{key}_{state}.blend"
            sha=qa.sha_file(p)
            pp,_,after=qa.inspect_native(p,sha,bid,state)
            assert sha==after
            points.extend(pp); paths[state]=p; shas[state]=sha
        c=qa.shared_camera(points,WIDTH,HEIGHT)
        frames={}; reports={}
        for state in STATES:
            p=paths[state]
            qa.inspect_native(p,shas[state],bid,state)
            # No story-specific point lighting: compare under a single controlled sun/world.
            for ob in bpy.context.scene.objects:
                if ob.type=="LIGHT":
                    ob.hide_render=True
            kit.setup_render(cfg,WIDTH,HEIGHT,8)
            scene=bpy.context.scene
            scene.cycles.use_denoising=False
            scene.render.image_settings.color_depth="8"
            kit.add_lighting("peaceful")
            data=bpy.data.cameras.new("STATE_COMPARE")
            data.type="ORTHO"; data.ortho_scale=c["ortho_scale"]
            data.clip_start=c["clip_start"]; data.clip_end=c["clip_end"]
            cam=bpy.data.objects.new("STATE_COMPARE",data)
            scene.collection.objects.link(cam)
            cam.matrix_world=Matrix(c["matrix_world"])
            scene.camera=cam
            scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1
            bpy.context.view_layer.update()
            assert all(0<=v.x<=1 and 0<=v.y<=1 and data.clip_start<=v.z<=data.clip_end for v in
                       (world_to_camera_view(scene,cam,Vector(p)) for p in points))
            out=root/f"{key}_{state}.png"
            elapsed=kit.render_to(str(out))
            assert out.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
            frames[state]=pixels(out)
            mask=frames[state][:,:,3]>.5
            assert mask.any(), (key,state,"empty render")
            reports[state]=dict(png_sha256=qa.sha_file(out),native_sha256=shas[state],
                                foreground_pixels=int(mask.sum()),render_seconds=elapsed)
            assert qa.sha_file(p)==shas[state]
            print("BUILD_RENDER_FRAME",json.dumps(dict(building=key,state=state,**reports[state]),sort_keys=True),flush=True)
        d={s:delta(frames[a],frames[b]) for s,a,b in
           (("peaceful_burning","peaceful","burning"),("peaceful_ruin","peaceful","ruin"),("burning_ruin","burning","ruin"))}
        print("BUILD_RENDER_TRIPLE",json.dumps(dict(building=key,camera=c,frames=reports,comparisons=d,
              status="TECHNICAL_FALLBACK_RENDER_NOT_G2"),sort_keys=True),flush=True)
    print("BUILD_MATCHED_RENDER_18_PASS",flush=True)


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
