"""Native save/reopen and alpha-render smoke test using only synthetic assets."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


WORKER = r'''
import sys
from pathlib import Path
import bpy
from PIL import Image

root = Path(sys.argv[1])
assert bpy.app.version_string == '5.3.0', bpy.app.version_string
assert bpy.app.build_hash.decode() == '02f0899d78e3'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 8
scene.cycles.seed = 48
scene.cycles.use_denoising = False
scene.render.resolution_x = 96
scene.render.resolution_y = 64
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.view_settings.view_transform = 'Standard'
scene.world = bpy.data.worlds.new('SmokeWorld')
scene.world.use_nodes = True
scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value = 0

# Both surfaces have actual UVs; the image is generated here, not imported.
def quad(name, z):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-2,-2,z),(2,-2,z),(2,2,z),(-2,2,z)], [], [(0,1,2,3)])
    mesh.update()
    uv = mesh.uv_layers.new(name='UVMap')
    for loop, value in zip(uv.data, [(0,0),(1,0),(1,1),(0,1)]):
        loop.uv = value
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    shader = tree.nodes.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Base Color'].default_value = color
    shader.inputs['Roughness'].default_value = .7
    shader.inputs['Emission Color'].default_value = color
    shader.inputs['Emission Strength'].default_value = 1
    tree.links.new(shader.outputs['BSDF'], out.inputs['Surface'])
    return mat, shader

back = quad('SmokeBack', 0)
back.data.materials.append(material('SmokeBlue', (0,0,1,1))[0])
front = quad('SmokeFront', .1)
mat, shader = material('SmokeRedCutout', (1,0,0,1))
front.data.materials.append(mat)
img = bpy.data.images.new('SmokeMask', width=2, height=1, alpha=True)
img.pixels[:] = [1,1,1,1, 1,1,1,0]
img.pack()
tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = img
tex.interpolation = 'Closest'
uv = mat.node_tree.nodes.new('ShaderNodeUVMap')
uv.uv_map = 'UVMap'
mat.node_tree.links.new(uv.outputs['UV'], tex.inputs['Vector'])
mat.node_tree.links.new(tex.outputs['Alpha'], shader.inputs['Alpha'])
cam = bpy.data.objects.new('SmokeCamera', bpy.data.cameras.new('SmokeCamera'))
scene.collection.objects.link(cam)
cam.location = (0,0,5)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 3
scene.camera = cam
native = root / 'smoke.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(native), compress=True)
assert native.is_file() and native.stat().st_size > 0
bpy.ops.wm.open_mainfile(filepath=str(native), load_ui=False)
scene = bpy.context.scene
assert scene.render.engine == 'CYCLES' and scene.camera.name == 'SmokeCamera'
assert bpy.data.images['SmokeMask'].packed_file is not None
assert len(bpy.data.objects['SmokeFront'].data.uv_layers) == 1
png = root / 'smoke.png'
scene.render.filepath = str(png)
bpy.ops.render.render(write_still=True)
with Image.open(png) as opened:
    assert opened.size == (96,64)
    pixels = opened.convert('RGB')
    for x0, channel in [(16,0),(68,2)]:
        samples = [pixels.getpixel((x,y)) for x in range(x0,x0+8) for y in range(28,36)]
        good = sum(p[channel] > 100 and p[channel] > 2*p[2-channel] for p in samples)
        assert good >= 60, (x0, good)
print('TWO_BPY_NATIVE_ALPHA_RENDER_PASS', flush=True)
'''


class NativeAlphaRenderSmokeTest(unittest.TestCase):
    def test_save_reopen_and_render(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(
                [sys.executable, '-I', '-c', WORKER, work],
                cwd=work, capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-6000:])
            self.assertIn('TWO_BPY_NATIVE_ALPHA_RENDER_PASS', result.stdout)
            self.assertTrue(Path(work, 'smoke.blend').is_file())
            self.assertTrue(Path(work, 'smoke.png').is_file())
