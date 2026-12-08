"""Synthetic contact-cycle fixture, no character assets or canon measurements."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCHEDULE = r'''
import math
N=96
STRIDE=.32
STANCE=64
CANE_LENGTH=.84
TILT=.12

def track(n, offset, lead, lift):
    cycle, p=divmod(n+offset,N)
    y=STRIDE*(cycle-offset/N)+lead
    if p<=STANCE:
        return y,0.,True
    t=(p-STANCE)/(N-STANCE)
    return y+STRIDE*t*t*(3-2*t),lift*math.sin(math.pi*t)**2,False

def targets(n):
    return {'L':track(n,0,.11,.065),'R':track(n,48,.11,.065),'C':track(n,0,.18,.055)}
'''

WORKER = SCHEDULE + r'''
import hashlib, json, sys
from pathlib import Path
import bpy
from mathutils import Vector
root=Path(sys.argv[1])
assert bpy.app.version_string=='5.3.0'
assert bpy.app.build_hash.decode()=='02f0899d78e3'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.frame_start=1
scene.frame_end=N+1
scene.render.fps=48
arm=bpy.data.armatures.new('ContactBones')
rig=bpy.data.objects.new('ContactRig',arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')

def chain(name,a,b,c):
    u=arm.edit_bones.new(name+'_upper');u.head=a;u.tail=b
    v=arm.edit_bones.new(name+'_lower');v.head=b;v.tail=c;v.parent=u;v.use_connect=True
for name,x in [('L',-.12),('R',.12)]:
    chain(name,(x,0,.90),(x,.17,.47),(x,0,.08))
chain('H',(.27,0,1.28),(.34,-.12,1.01),(.36,0,.75))
bpy.ops.object.mode_set(mode='OBJECT')

def empty(name):
    o=bpy.data.objects.new(name,None);scene.collection.objects.link(o);return o
feet={name:empty('Target_'+name) for name in ('L','R')}
cane=empty('RigidCane')
cane.rotation_mode='QUATERNION'
cane.rotation_quaternion=Vector((0,-TILT,math.sqrt(CANE_LENGTH**2-TILT**2))).to_track_quat('Z','Y')
hand=empty('GripTarget');hand.parent=cane;hand.location=(0,0,CANE_LENGTH)
for name,target in [('L',feet['L']),('R',feet['R']),('H',hand)]:
    p=rig.pose.bones[name+'_lower'];ik=p.constraints.new('IK');ik.target=target
    ik.chain_count=2;ik.use_stretch=False;ik.iterations=128
    for suffix in ('upper','lower'):rig.pose.bones[name+'_'+suffix].ik_stretch=0
for n in range(N+1):
    frame=n+1;data=targets(n)
    rig.location=(0,STRIDE*n/N,0);rig.keyframe_insert(data_path='location',frame=frame)
    for name,x in [('L',-.12),('R',.12)]:
        y,z,_=data[name];feet[name].location=(x,y,.08+z);feet[name].keyframe_insert(data_path='location',frame=frame)
    y,z,_=data['C'];cane.location=(.36,y,z);cane.keyframe_insert(data_path='location',frame=frame)

def samples():
    scene=bpy.context.scene;rows=[]
    for n in range(N+1):
        scene.frame_set(n+1);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
        def ev(name):return bpy.data.objects[name].evaluated_get(dg)
        r=ev('ContactRig');c=ev('RigidCane');h=ev('GripTarget');data=targets(n)
        p={};errors=[];length_errors=[]
        for name,t in [('L','Target_L'),('R','Target_R'),('H','GripTarget')]:
            lower=r.pose.bones[name+'_lower'];tail=r.matrix_world@lower.tail
            errors.append((tail-ev(t).matrix_world.translation).length);p[name]=list(tail)
            for suffix in ('upper','lower'):
                b=r.pose.bones[name+'_'+suffix];length_errors.append(abs((b.tail-b.head).length-b.bone.length))
        p['C']=list(c.matrix_world.translation)
        assert max(errors)<.005,(n,errors)
        assert max(length_errors)<.0001,(n,length_errors)
        cane_error=abs((h.matrix_world.translation-c.matrix_world.translation).length-CANE_LENGTH)
        assert cane_error<.0001,(n,cane_error)
        assert data['L'][2] or data['R'][2]
        assert p['L'][2]>=.075 and p['R'][2]>=.075 and p['C'][2]>=-1e-6
        assert abs(p['C'][2]-data['C'][1])<1e-5
        for name in ('L','R'):
            assert abs(p[name][2]-(.08+data[name][1]))<.005
        rows.append(dict(points=p,ik=max(errors),bone=max(length_errors),cane=cane_error))
    return rows

def validate(rows):
    slips=[];pairs=0
    for n in range(1,N+1):
        for name,off in [('L',0),('R',48),('C',0)]:
            a,b=track(n-1,off,0,0),track(n,off,0,0)
            if a[2] and b[2] and abs(a[0]-b[0])<1e-9:
                slips.append((Vector(rows[n]['points'][name])-Vector(rows[n-1]['points'][name])).length);pairs+=1
    assert max(slips)<.005
    seam=max((Vector(rows[-1]['points'][name])-Vector(rows[0]['points'][name])-Vector((0,STRIDE,0))).length for name in ('L','R','H','C'))
    assert seam<.005,seam
    return dict(samples=len(rows),stance_pairs=pairs,max_ik_m=max(r['ik'] for r in rows),max_bone_m=max(r['bone'] for r in rows),max_cane_length_m=max(r['cane'] for r in rows),max_stance_step_m=max(slips),cycle_position_error_m=seam)
first=samples();result=validate(first)
native=root/'contact.blend';bpy.ops.wm.save_as_mainfile(filepath=str(native),compress=True)
sha=hashlib.sha256(native.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(native),load_ui=False)
second=samples();validate(second)
reopen=max((Vector(a['points'][k])-Vector(b['points'][k])).length for a,b in zip(first,second) for k in a['points'])
assert reopen<.0001
assert hashlib.sha256(native.read_bytes()).hexdigest()==sha
result.update(status='PASS',build=bpy.app.build_hash.decode(),reopen_m=reopen,native_sha256=sha,native_bytes=native.stat().st_size,scope='synthetic sampled flat-floor contact only')
# Separate disposable grip-pivot exercise after the saved walking fixture was reopened.
# Rotate the cane about the unchanged grip; compare evaluated native joint and rigid object.
from mathutils import Quaternion
scene=bpy.context.scene;scene.frame_set(1);bpy.context.view_layer.update()
c=bpy.data.objects['RigidCane'];h=bpy.data.objects['GripTarget'];r=bpy.data.objects['ContactRig']
grip=h.matrix_world.translation.copy()
base_q=c.rotation_quaternion.copy()
base_tip=c.matrix_world.translation.copy()
c.animation_data_clear()
pivot_samples=[]
for i in range(17):
    angle=math.radians(3)*(1-math.cos(2*math.pi*i/16))/2
    c.rotation_quaternion=Quaternion((1,0,0),angle)@base_q
    c.location=grip-c.rotation_quaternion@Vector((0,0,CANE_LENGTH))
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    tip=c.evaluated_get(dg).matrix_world.translation.copy()
    actual_grip=h.evaluated_get(dg).matrix_world.translation.copy()
    er=r.evaluated_get(dg)
    wrist=er.matrix_world@er.pose.bones['H_lower'].tail
    gerr=(actual_grip-grip).length
    herr=(wrist-grip).length
    cerr=abs((tip-actual_grip).length-CANE_LENGTH)
    assert gerr<.0001 and herr<.005 and cerr<.0001
    # Signed angle in the projected y/z plane, using the actual evaluated shaft.
    a=base_tip-grip;b=tip-actual_grip
    measured=math.atan2(a.y*b.z-a.z*b.y,a.y*b.y+a.z*b.z)
    assert abs(measured-angle)<.0001
    pivot_samples.append(dict(frame=i,angle_rad=measured,grip_error_m=gerr,wrist_error_m=herr,length_error_m=cerr,tip_delta_m=list(tip-base_tip)))
assert (Vector(pivot_samples[0]['tip_delta_m'])-Vector(pivot_samples[-1]['tip_delta_m'])).length<.0001
result['grip_pivot']=pivot_samples
print('TWO_NATIVE_GRIP_PIVOT '+json.dumps(pivot_samples,sort_keys=True,separators=(',',':')),flush=True)
(root/'qa.json').write_text(json.dumps(result,sort_keys=True))
print('TWO_SYNTHETIC_CANE_CONTACT_PASS '+json.dumps(result,sort_keys=True),flush=True)
'''


class SyntheticCaneContactTest(unittest.TestCase):
    def test_schedule_and_syntax(self):
        compile(WORKER,'<worker>','exec')
        ns={};exec(SCHEDULE,ns)
        t=ns['targets'];n=ns['N'];stride=ns['STRIDE']
        for i in range(n+1):
            self.assertTrue(t(i)['L'][2] or t(i)['R'][2])
            for y,z,planted in t(i).values():
                self.assertGreaterEqual(z,0)
                if planted:self.assertEqual(z,0)
        for k,(y,z,c) in t(0).items():
            self.assertAlmostEqual(t(n)[k][0]-y,stride)
            self.assertAlmostEqual(t(n)[k][1],z)
            self.assertEqual(t(n)[k][2],c)

    def test_native_cane_contact_reopen(self):
        with tempfile.TemporaryDirectory() as work:
            p=subprocess.run([sys.executable,'-I','-c',WORKER,work],cwd=work,capture_output=True,text=True,timeout=120)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-9000:])
            self.assertIn('TWO_SYNTHETIC_CANE_CONTACT_PASS',p.stdout)
            self.assertTrue(Path(work,'contact.blend').is_file())
            self.assertEqual(json.loads(Path(work,'qa.json').read_text())['status'],'PASS')
            print(p.stdout[-4000:],flush=True)
