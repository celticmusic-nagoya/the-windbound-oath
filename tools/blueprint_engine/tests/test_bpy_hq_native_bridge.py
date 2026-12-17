"""H2-C: generic native armature bridge, synthetic fixture regression only.
Real assets must use a separately qualified input/output route. No network.
"""
import hashlib
import json
import subprocess
import sys
import math
import tempfile
import unittest
from pathlib import Path


def validate_spec(bones):
    by = {b['name']: b for b in bones}
    if len(by) != len(bones) or sum(b['parent'] is None for b in bones) != 1:
        raise ValueError('duplicate bone or root count')
    for b in bones:
        if any(len(b[k]) != 3 or not all(map(math.isfinite, b[k])) for k in ('head_m', 'tail_m')):
            raise ValueError('invalid endpoint')
        if math.dist(b['head_m'], b['tail_m']) < .0001 or type(b['deform']) is not bool:
            raise ValueError('invalid bone')
        seen = {b['name']}
        p = b['parent']
        while p is not None:
            if p not in by or p in seen:
                raise ValueError('missing parent or cycle')
            seen.add(p)
            p = by[p]['parent']
    return by


def native_bridge(coords, faces, bones, output):
    """Build and reopen rest mesh/armature. No automatic skinning or IK claim."""
    by = validate_spec(bones)
    if not coords or not faces or any(len(v) != 3 or not all(map(math.isfinite, v)) for v in coords):
        raise ValueError('invalid coordinates')
    if any(len(f) < 3 or len(set(f)) != len(f) or min(f) < 0 or max(f) >= len(coords) for f in faces):
        raise ValueError('invalid faces')
    import bpy
    from mathutils import Vector
    if bpy.app.version_string != '5.3.0' or bpy.app.build_hash.decode() != '02f0899d78e3':
        raise RuntimeError('unqualified bpy')
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    mesh = bpy.data.meshes.new('HQ_Body')
    mesh.from_pydata(coords, [], faces)
    mesh.update()
    if mesh.validate(verbose=False):
        raise ValueError('native mesh repaired unexpectedly')
    obj = bpy.data.objects.new('HQ_Body', mesh)
    scene.collection.objects.link(obj)
    arm = bpy.data.armatures.new('HQ_Skeleton')
    rig = bpy.data.objects.new('HQ_Rig', arm)
    scene.collection.objects.link(rig)
    rig.show_in_front = True
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in bones:
        e = arm.edit_bones.new(b['name'])
        e.head = b['head_m']; e.tail = b['tail_m']; e.use_deform = b['deform']
        # Explicit roll reference if supplied; otherwise default is provisional.
        if 'roll_reference' in b:
            ref = Vector(b['roll_reference'])
            if not all(map(math.isfinite, ref)) or ref.cross(e.tail-e.head).length < 1e-8:
                raise ValueError('invalid roll reference')
            e.align_roll(ref)
    for b in bones:
        if b['parent']:
            e = arm.edit_bones[b['name']]
            e.parent = arm.edit_bones[b['parent']]
            e.use_connect = (e.head-e.parent.tail).length < 1e-7
    bpy.ops.object.mode_set(mode='OBJECT')
    def inspect():
        a = bpy.data.objects['HQ_Rig'].data
        m = bpy.data.objects['HQ_Body'].data
        if set(a.bones.keys()) != set(by) or len(m.vertices) != len(coords):
            raise RuntimeError('inventory mismatch')
        if [tuple(p.vertices) for p in m.polygons] != [tuple(f) for f in faces]:
            raise RuntimeError('mesh connectivity mismatch')
        err = max(math.dist(v.co, c) for v,c in zip(m.vertices, coords))
        frames = {}
        for name,b in by.items():
            n = a.bones[name]
            if (n.parent.name if n.parent else None) != b['parent'] or n.use_deform != b['deform']:
                raise RuntimeError('hierarchy/deform mismatch')
            err = max(err, math.dist(n.head_local,b['head_m']), math.dist(n.tail_local,b['tail_m']))
            frames[name] = tuple(tuple(row) for row in n.matrix_local)
        if err > 1e-6:
            raise RuntimeError('rest coordinate mismatch')
        return err,frames
    pre,frames = inspect()
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(output), load_ui=False)
    post,again = inspect()
    delta = max(abs(a-b) for n in frames for r,s in zip(frames[n],again[n]) for a,b in zip(r,s))
    if delta > 1e-6:
        raise RuntimeError('rest frame replay mismatch')
    return dict(vertices=len(coords), faces=len(faces), bones=len(bones), pre_error_m=pre,
                post_error_m=post, matrix_error=delta, native_sha256=digest,
                scope='rest mesh and armature only; skin/IK/FK/visual NOT_RUN')


def fixture(path):
    # Original cube and two bones: no external body data.
    coords = [(0,0,0),(.1,0,0),(.1,.1,0),(0,.1,0),(0,0,.1),(.1,0,.1),(.1,.1,.1),(0,.1,.1)]
    faces = [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    bones = [dict(name='root',parent=None,head_m=(0,0,0),tail_m=(0,0,.05),deform=False),
             dict(name='segment',parent='root',head_m=(0,0,.05),tail_m=(.02,0,.1),deform=True,roll_reference=(0,1,0))]
    q = native_bridge(coords,faces,bones,path)
    try:
        native_bridge(coords,faces,bones,path)
    except FileExistsError:
        q['overwrite_rejected'] = True
    else:
        raise RuntimeError('overwrite not rejected')
    print('TWO_HQ_NATIVE_BRIDGE '+json.dumps(q,allow_nan=False),flush=True)


class HQNativeBridgeTest(unittest.TestCase):
    def test_native_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'fixture.blend'
            p = subprocess.run([sys.executable,'-I',__file__,str(path)],capture_output=True,text=True,timeout=60)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-12000:])
            row = next(line for line in p.stdout.splitlines() if line.startswith('TWO_HQ_NATIVE_BRIDGE '))
            q = json.loads(row.split(' ',1)[1])
            self.assertEqual((q['vertices'],q['faces'],q['bones']),(8,6,2))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),q['native_sha256'])
            self.assertTrue(q['overwrite_rejected'])
            print(row,flush=True)

    def test_invalid_hierarchy(self):
        with self.assertRaises(ValueError):
            validate_spec([dict(name='root',parent='missing',head_m=(0,0,0),tail_m=(0,0,1),deform=False)])


if __name__ == '__main__':
    fixture(Path(sys.argv[1]))
