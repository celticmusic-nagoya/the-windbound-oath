"""Reusable SHA-locked layered 2.5D native rig loader; public tests use synthetic art only."""
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(root):
    root = Path(root).resolve()
    m = json.loads((root / 'input.json').read_text())
    if m['schema'] != 'two-layer-rig/1':
        raise ValueError('schema')
    w, h = m['canvas']
    if not (1 <= w <= 2048 and 1 <= h <= 2048):
        raise ValueError('canvas')
    items = [m['reference']] + m['layers']
    names = [x['name'] for x in m['layers']]
    if len(names) != len(set(names)) or not 1 <= len(names) <= 12:
        raise ValueError('layer names')
    arrays = []
    for item in items:
        p = root / item['file']
        if p.parent != root or p.is_symlink() or digest(p) != item['sha256']:
            raise ValueError('input digest/path')
        with Image.open(p) as im:
            if im.mode != 'RGBA' or im.size != (w,h):
                raise ValueError('RGBA size')
            arrays.append(im.tobytes())
    ref, *parts = arrays
    # At rest: exactly one owner for each nontransparent source pixel.
    for i in range(0,len(ref),4):
        visible = [p[i:i+4] for p in parts if p[i+3]]
        if ref[i+3]:
            if visible != [ref[i:i+4]]:
                raise ValueError('rest ownership')
        elif visible:
            raise ValueError('unexpected visible pixel')
    for layer in m['layers']:
        x,y = layer['pivot_px']
        if not all(math.isfinite(v) for v in (x,y)) or not (0<=x<w and 0<=y<h):
            raise ValueError('pivot')
    return m


def build(root, out):
    import bpy
    from mathutils import Vector
    root, out = Path(root).resolve(), Path(out).resolve()
    m = validate(root)
    assert bpy.app.version_string == '5.3.0'
    assert bpy.app.build_hash.decode() == '02f0899d78e3'
    out.mkdir(parents=True,exist_ok=False)
    w,h=m['canvas']; scale=.003
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    arm=bpy.data.armatures.new('LayerBones'); rig=bpy.data.objects.new('LayerRig',arm)
    scene.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for item in m['layers']:
        x,y=item['pivot_px'];b=arm.edit_bones.new(item['name']);b.head=((x-w/2)*scale,(h/2-y)*scale,0);b.tail=b.head+Vector((0,.1,0))
    bpy.ops.object.mode_set(mode='OBJECT')
    for index,item in enumerate(m['layers']):
        name=item['name'];z=index*.001; mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(-w*scale/2,-h*scale/2,z),(w*scale/2,-h*scale/2,z),(w*scale/2,h*scale/2,z),(-w*scale/2,h*scale/2,z)],[],[(0,1,2,3)])
        mesh.update();uv=mesh.uv_layers.new(name='UVMap')
        for loop,value in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=value
        obj=bpy.data.objects.new('Layer_'+name,mesh);scene.collection.objects.link(obj)
        group=obj.vertex_groups.new(name=name);group.add([0,1,2,3],1,'REPLACE')
        mod=obj.modifiers.new('Rig','ARMATURE');mod.object=rig
        image=bpy.data.images.load(str(root/item['file']),check_existing=False);image.name='Tex_'+name;image.pack()
        mat=bpy.data.materials.new('Mat_'+name);mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear();links=mat.node_tree.links
        tex=nodes.new('ShaderNodeTexImage');tex.image=image;tex.interpolation='Closest'
        emit=nodes.new('ShaderNodeEmission');trans=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader');output=nodes.new('ShaderNodeOutputMaterial')
        links.new(tex.outputs['Color'],emit.inputs['Color']);links.new(tex.outputs['Alpha'],mix.inputs[0]);links.new(trans.outputs[0],mix.inputs[1]);links.new(emit.outputs[0],mix.inputs[2]);links.new(mix.outputs[0],output.inputs['Surface']);mesh.materials.append(mat)
        pose=rig.pose.bones[name];pose.rotation_mode='XYZ';pose.rotation_euler.z=0;pose.keyframe_insert(data_path='rotation_euler',frame=1)
        pose.rotation_euler.z=math.radians(4 if index%2 else -3);pose.keyframe_insert(data_path='rotation_euler',frame=12)
        pose.rotation_euler.z=0;pose.keyframe_insert(data_path='rotation_euler',frame=24)
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=8;scene.cycles.use_denoising=False;scene.cycles.transparent_max_bounces=16
    scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100;scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='Standard'
    scene.world=bpy.data.worlds.new('World');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0
    cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(cam);cam.location=(0,0,5);cam.data.type='ORTHO';cam.data.ortho_scale=max(w,h)*scale;scene.camera=cam
    def sample(frame):
        s=bpy.context.scene;s.frame_set(frame);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();rows={}
        for name in (x['name'] for x in m['layers']):
            obj=bpy.data.objects['Layer_'+name].evaluated_get(dg);mesh=obj.to_mesh()
            try:rows[name]=[list(v.co) for v in mesh.vertices]
            finally:obj.to_mesh_clear()
        return rows
    before=[sample(f) for f in (1,12,24)];assert before[0]==before[2] and before[0]!=before[1]
    for item in m['layers']:assert bpy.data.images['Tex_'+item['name']].packed_file is not None
    native=out/'layer_rig.blend';scene.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(native),compress=True);native_sha=digest(native)
    bpy.ops.wm.open_mainfile(filepath=str(native),load_ui=False)
    after=[sample(f) for f in (1,12,24)];assert before==after
    for item in m['layers']:assert bpy.data.images['Tex_'+item['name']].packed_file is not None
    for frame in (1,12):
        scene=bpy.context.scene;scene.frame_set(frame);scene.render.filepath=str(out/('frame_%02d.png'%frame));bpy.ops.render.render(write_still=True)
    with Image.open(out/'frame_01.png') as a,Image.open(out/'frame_12.png') as b:
        assert a.size==b.size==(w,h) and a.mode==b.mode=='RGBA';assert a.getchannel('A').getextrema()[0]==0 and a.getchannel('A').getextrema()[1]>128;assert a.tobytes()!=b.tobytes()
    assert digest(native)==native_sha
    report={'status':'PASS','scope':'layer rig technical candidate only','input_sha256':digest(root/'input.json'),'native_sha256':native_sha,'native_bytes':native.stat().st_size,'layers':len(m['layers']),'sampled_frames':3,'reopen_exact':True,'render_sha256':[digest(out/('frame_%02d.png'%f)) for f in (1,12)]}
    (out/'qa.json').write_text(json.dumps(report,sort_keys=True));print('TWO_LAYER_RIG_PASS '+json.dumps(report,sort_keys=True),flush=True)


class LayerRigTest(unittest.TestCase):
    def test_native_layer_rig(self):
        from PIL import ImageDraw
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);inp=root/'in';inp.mkdir();ref=Image.new('RGBA',(64,64));layers=[]
            for i,(name,box,col) in enumerate([('leg',(8,36,23,56),(210,50,30,255)),('body',(23,8,42,35),(40,220,60,255)),('cane',(49,15,54,57),(30,60,220,255))]):
                im=Image.new('RGBA',ref.size);ImageDraw.Draw(im).rectangle(box,fill=col);ref.alpha_composite(im);path=inp/(name+'.png');im.save(path);layers.append({'name':name,'file':path.name,'sha256':digest(path),'pivot_px':[box[0],box[1]]})
            ref.save(inp/'reference.png');m={'schema':'two-layer-rig/1','canvas':[64,64],'reference':{'file':'reference.png','sha256':digest(inp/'reference.png')},'layers':layers};(inp/'input.json').write_text(json.dumps(m));validate(inp)
            bad=layers[0]['sha256'];layers[0]['sha256']='0'*64;(inp/'input.json').write_text(json.dumps(m))
            with self.assertRaises(ValueError):validate(inp)
            layers[0]['sha256']=bad;(inp/'input.json').write_text(json.dumps(m));out=root/'out'
            p=subprocess.run([sys.executable,'-I',str(Path(__file__).resolve()),str(inp),str(out)],capture_output=True,text=True,timeout=120)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-8000:]);self.assertIn('TWO_LAYER_RIG_PASS',p.stdout);print(p.stdout[-1500:],flush=True)
            report=json.loads((out/'qa.json').read_text());self.assertTrue(report['reopen_exact']);self.assertEqual(report['layers'],3)
            with Image.open(out/'frame_01.png') as im:
                for x,y,c in [(15,45,0),(30,20,1),(51,30,2)]:
                    p=im.getpixel((x,y));self.assertGreater(p[3],200);self.assertGreater(p[c],max(p[j] for j in range(3) if j!=c)+70)


if __name__=='__main__':
    if len(sys.argv)==3:build(sys.argv[1],sys.argv[2])
    else:unittest.main()
