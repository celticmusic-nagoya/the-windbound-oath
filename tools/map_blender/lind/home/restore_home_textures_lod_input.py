"""Exact HOME texture recovery on isolated temporary candidate, never publish native."""
import hashlib,json,sys,urllib.request
from pathlib import Path
from array import array
from contextlib import contextmanager
import bpy
import numpy as np
from mathutils import Vector
SOURCE="d35432e415fd1ad96f95487d647f80dfdc6ba7028a001424c39259e67ec5e00a"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()
def snapshot():
    result={}
    for o in bpy.data.objects:
        rec=[o.type,tuple(v for row in o.matrix_world for v in row),o.hide_render]
        if o.type=="MESH":
            m=o.data
            for coll,prop,n,t in ((m.vertices,"co",3,"f"),(m.loops,"vertex_index",1,"i"),(m.polygons,"loop_start",1,"i"),(m.polygons,"loop_total",1,"i"),(m.polygons,"material_index",1,"i")):
                a=array(t,[0])* (len(coll)*n);coll.foreach_get(prop,a);rec.append(digest(a))
            for u in m.uv_layers:
                a=array("f",[0])*(2*len(m.loops));u.data.foreach_get("uv",a);rec.append((u.name,digest(a)))
            rec.append(tuple(x.name if x else None for x in m.materials))
        result[o.name]=rec
    return result
def graph():
    # Compare material node inventory, image identity, socket links and scalar/vector defaults.
    out={}
    for m in bpy.data.materials:
        if not m.use_nodes:continue
        t=m.node_tree;nodes=[]
        for n in t.nodes:
            vals=[]
            for s in n.inputs:
                if not hasattr(s,"default_value"):continue
                v=s.default_value
                if isinstance(v,(float,int,str,bool)):pass
                elif hasattr(v,"__len__"):v=tuple(v)
                else:v=str(v)
                vals.append((s.identifier,v))
            nodes.append((n.name,n.bl_idname,getattr(getattr(n,"image",None),"name",None),vals))
        out[m.name]=(nodes,sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in t.links))
    return out
@contextmanager
def render_only_camera(scene):
    # The generator saves before set_camera(); never change the saved candidate.
    previous=scene.camera
    lights=[o for o in scene.objects if o.type=="LIGHT"]
    print("HOME_RENDER_SCENE",json.dumps(dict(scene=scene.name,world=scene.world.name if scene.world else None,
        active_camera=previous.name if previous else None,
        lights=[dict(name=o.name,kind=o.data.type,energy=o.data.energy,hide_render=o.hide_render) for o in lights])),flush=True)
    assert scene.world and any(o.data.energy>0 and not o.hide_render for o in lights),"HOME_RENDER_LIGHTING_MISSING"
    data=bpy.data.cameras.new("HOME_QA_TEMP_CAMERA")
    cam=None
    try:
        cam=bpy.data.objects.new("HOME_QA_TEMP_CAMERA",data)
        scene.collection.objects.link(cam)
        scene.camera=cam
        assert scene.camera==cam and cam.type=="CAMERA" and scene.objects.get(cam.name)==cam
        yield cam
    finally:
        scene.camera=previous
        if cam is not None:bpy.data.objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(data)
        bpy.context.view_layer.update()

def run(source,ledger,root,render_views=True):
    assert tuple(bpy.app.version)==(5,3,0) and sha(source)==SOURCE
    root.mkdir(exist_ok=False,parents=True)
    q=json.loads(ledger.read_text());assert q["provider"]=="Poly Haven" and q["license"]=="CC0-1.0" and len(q["files"])==9
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    assert not bpy.data.libraries
    images=[im for im in bpy.data.images if im.source=="FILE" and not im.packed_file]
    names=[Path(im.filepath).name for im in images]
    assert len(names)==9 and set(names)==set(q["files"])
    before=snapshot();materials=graph()
    rows=[]
    # All exact inputs must be restored before mutating even the temporary scene.
    for name in sorted(names):
        asset=name.split("_diff_")[0] if "_diff_" in name else name.split("_nor_gl_")[0] if "_nor_gl_" in name else name.split("_rough_")[0]
        url=q["url_template"].format(asset=asset,file=name)
        assert url=="https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/"+asset+"/"+name
        dest=root/name
        with urllib.request.urlopen(url,timeout=45) as response:
            data=response.read(10*1024*1024+1)
        assert len(data)<=10*1024*1024 and hashlib.sha256(data).hexdigest()==q["files"][name]["sha256"],("TEXTURE_SHA_MISMATCH",name)
        dest.write_bytes(data)
        rows.append(dict(name=name,sha256=sha(dest),bytes=len(data)))
        print("HOME_TEXTURE_EXACT",json.dumps(rows[-1]),flush=True)
    for im in images:
        name=Path(im.filepath).name;cs=im.colorspace_settings.name
        im.filepath_raw=str(root/name);im.reload()
        # Access size and pixels before has_data: Blender image buffers are lazy.
        size=tuple(im.size)
        count=len(im.pixels)
        pixel=float(im.pixels[0]) if count else None
        print("HOME_IMAGE_DECODE",json.dumps(dict(name=name,size=size,pixels=count,has_data=im.has_data)),flush=True)
        assert all(v>0 for v in size) and count>0 and np.isfinite(pixel) and im.has_data,("IMAGE_DECODE",name,size,count)
        im.pack()
        assert im.packed_file and hashlib.sha256(im.packed_file.data).hexdigest()==q["files"][name]["sha256"]
        assert im.colorspace_settings.name==cs
    assert snapshot()==before and graph()==materials
    candidate=root/"HOME_exact_textures_candidate.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(candidate),compress=True,relative_remap=False)
    ch=sha(candidate)
    bpy.ops.wm.open_mainfile(filepath=str(candidate),load_ui=False,use_scripts=False)
    assert snapshot()==before and graph()==materials and sha(source)==SOURCE
    for im in bpy.data.images:
        if im.source!="FILE":continue
        name=Path(im.filepath).name
        assert im.packed_file and name in q["files"] and hashlib.sha256(im.packed_file.data).hexdigest()==q["files"][name]["sha256"]
    print("HOME_TEXTURE_PACK_REOPEN_PASS",json.dumps(dict(source_sha256=SOURCE,candidate_sha256=ch,packed_images=9,geometry_material_graph_unchanged=True,files=rows,bytes=candidate.stat().st_size)),flush=True)
    if not render_views:return candidate
    # Existing generator's camera parameters; low-resolution technical comparison.
    scene=bpy.context.scene
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=8
    scene.cycles.seed=0;scene.cycles.use_denoising=False
    scene.render.resolution_x=640;scene.render.resolution_y=400;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    with render_only_camera(scene) as cam:
        for name,loc,tgt,lens in (("front_three_quarter",(-11.5,-15.5,5.2),(.3,0,2.9),40),("closeup_masonry_roof",(7.6,-6.6,2.3),(4,-3.2,3.2),42)):
            cam.data.type="PERSP";cam.data.lens=lens;cam.data.clip_start=.05
            cam.location=loc;cam.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat("-Z","Y").to_euler()
            dest=root/(name+".png");scene.render.filepath=str(dest);bpy.ops.render.render(write_still=True)
            assert dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
            im=bpy.data.images.load(str(dest),check_existing=False)
            assert tuple(im.size)==(640,400)
            px=np.empty(640*400*4,dtype=np.float32);im.pixels.foreach_get(px)
            assert np.isfinite(px).all() and float(px.reshape(-1,4)[:,:3].std(axis=0).max())>.01
            bpy.data.images.remove(im)
            print("HOME_TEXTURE_RENDER",json.dumps(dict(view=name,sha256=sha(dest),width=640,height=400)),flush=True)
    assert snapshot()==before and graph()==materials
    assert sha(candidate)==ch and sha(source)==SOURCE
    print("HOME_TEXTURE_TECHNICAL_COMPLETE",flush=True)
if __name__=="__main__":run(*map(Path,sys.argv[sys.argv.index("--")+1:]))
