"""Synthetic two-bone IK and skinning probe; no production asset or credentials."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WORKER = r'''
import json, sys, hashlib
from pathlib import Path
import bpy
from mathutils import Vector

root = Path(sys.argv[1])
assert bpy.app.version_string == '5.3.0'
assert bpy.app.build_hash.decode() == '02f0899d78e3'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
arm = bpy.data.armatures.new('ProbeSkeleton')
rig = bpy.data.objects.new('ProbeRig', arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
thigh = arm.edit_bones.new('thigh')
thigh.head = (0,0,1.1)
thigh.tail = (0,.18,.65)
shin = arm.edit_bones.new('shin')
shin.head = thigh.tail
shin.tail = (0,0,.2)
shin.parent = thigh
shin.use_connect = True
bpy.ops.object.mode_set(mode='OBJECT')
target = bpy.data.objects.new('ProbeTarget', None)
scene.collection.objects.link(target)
ik = rig.pose.bones['shin'].constraints.new('IK')
ik.target = target
ik.chain_count = 2
ik.use_stretch = False
ik.iterations = 128
for name in ('thigh','shin'):
    rig.pose.bones[name].ik_stretch = 0
points = ((-.05,0,.2),(.05,0,.2),(0,0,.32))
mesh = bpy.data.meshes.new('ProbeMesh')
mesh.from_pydata(points, [], [(0,1,2)])
mesh.update()
obj = bpy.data.objects.new('ProbeSkin', mesh)
scene.collection.objects.link(obj)
vg = obj.vertex_groups.new(name='shin')
vg.add([0,1,2], 1.0, 'REPLACE')
mod = obj.modifiers.new('ProbeArmature', 'ARMATURE')
mod.object = rig
mod.use_vertex_groups = True
for frame, loc in ((1,(0,.18,.3)),(12,(0,-.15,.35))):
    target.location = loc
    target.keyframe_insert(data_path='location', frame=frame)

def sample(frame):
    scene = bpy.context.scene
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    rig = bpy.data.objects['ProbeRig'].evaluated_get(deps)
    target = bpy.data.objects['ProbeTarget'].evaluated_get(deps)
    skin = bpy.data.objects['ProbeSkin'].evaluated_get(deps)
    p = rig.pose.bones['shin']
    err = (rig.matrix_world @ p.tail - target.matrix_world.translation).length
    assert err < .005, ('IK residual', frame, err)
    for name in ('thigh','shin'):
        bone = rig.pose.bones[name]
        assert abs((bone.tail-bone.head).length-bone.bone.length)<.0001
    transform = p.matrix @ p.bone.matrix_local.inverted()
    ev = skin.to_mesh()
    try:
        verts = [tuple(v.co) for v in ev.vertices]
        residual = max((Vector(v)-transform @ Vector(src)).length for v,src in zip(verts,points))
        assert len(verts)==3 and residual < .0001, ('skin residual', residual)
    finally:
        skin.to_mesh_clear()
    return dict(frame=frame, ik_error_m=err, skin_error_m=residual, verts=verts)

before = [sample(f) for f in (1,12)]
assert (Vector(before[0]['verts'][0])-Vector(before[1]['verts'][0])).length > .05
native = root/'pose_probe.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(native), compress=True)
assert native.stat().st_size > 0
sha = hashlib.sha256(native.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(native), load_ui=False)
assert bpy.data.objects['ProbeRig'].data.bones['shin'].parent.name == 'thigh'
assert bpy.data.objects['ProbeRig'].pose.bones['shin'].constraints[0].chain_count == 2
assert bpy.data.objects['ProbeTarget'].animation_data.action is not None
assert bpy.data.objects['ProbeSkin'].modifiers[0].object.name == 'ProbeRig'
after = [sample(f) for f in (1,12)]
for a,b in zip(before,after):
    assert max((Vector(v)-Vector(w)).length for v,w in zip(a['verts'],b['verts'])) < .0001
assert hashlib.sha256(native.read_bytes()).hexdigest() == sha
report = dict(status='PASS', build=bpy.app.build_hash.decode(), native_sha256=sha, native_bytes=native.stat().st_size, before=before, after=after, scope='synthetic fixture only')
(root/'qa.json').write_text(json.dumps(report,sort_keys=True))
print('TWO_SYNTHETIC_POSE_RIG_PASS '+json.dumps(report,sort_keys=True), flush=True)
'''


class SyntheticPoseRigTest(unittest.TestCase):
    def test_worker_syntax(self):
        compile(WORKER, '<pose_worker>', 'exec')

    def test_native_ik_skinning_animation_reopen(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([sys.executable, '-I', '-c', WORKER, work], cwd=work, capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, (result.stdout+result.stderr)[-9000:])
            self.assertIn('TWO_SYNTHETIC_POSE_RIG_PASS', result.stdout)
            self.assertTrue(Path(work,'pose_probe.blend').is_file())
            report = json.loads(Path(work,'qa.json').read_text())
            self.assertEqual(report['status'], 'PASS')
            self.assertEqual(len(report['after']), 2)
            print(result.stdout[-5000:], flush=True)
