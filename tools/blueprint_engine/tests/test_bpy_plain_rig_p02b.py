"""P02-B: native FK rotation guards and bounded multi-pose IK/FK matching.
Synthetic mannequin only; P02-A source pinned. No private input or native publication.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_rig_p02 as p02

P02_SHA='2388230e240af9f16584b14457a77a6f1d6a2e47e766629fe94e37b96b240632'
EXTRA=r'''
    # Independent control qualification after P02-A regression and render receipt.
    # Drop action playback, not the driver animation data.
    rig.animation_data.action=None
    for key in CHAINS:
        target=bpy.data.objects['Target.'+key]
        if target.animation_data:target.animation_data.action=None
    scene.frame_set(1)
    set_mode(0)
    for pb in rig.pose.bones:
        pb.rotation_mode='XYZ';pb.rotation_euler=(0,0,0);pb.location=(0,0,0);pb.scale=(1,1,1)
    # Native local-Euler FK rotation guards on trunk and distal controls.
    # These are provisional per-axis guard boxes, not anatomical swing/twist cones.
    guards={'pelvis':(25,20,30),'spine':(30,20,30),'chest':(35,25,35),'neck':(35,35,45),'head':(45,45,60)}
    for side in ('L','R'):
        guards.update({'hand.'+side:(55,35,40),'foot.'+side:(45,25,30),'toe.'+side:(40,10,10)})
    def basis_eval(name):
        rr,_=evaluated();b=rr.pose.bones[name];rest=b.bone.matrix_local
        if b.parent:
            return (b.parent.matrix @ b.parent.bone.matrix_local.inverted() @ rest).inverted() @ b.matrix
        return rest.inverted() @ b.matrix
    guard_errors=[]
    for name,angles in guards.items():
        pb=rig.pose.bones[name];c=pb.constraints.new('LIMIT_ROTATION');c.name='P02B_FK_guard';c.owner_space='LOCAL'
        for axis,deg in zip('xyz',angles):
            setattr(c,'use_limit_'+axis,True);setattr(c,'min_'+axis,-math.radians(deg));setattr(c,'max_'+axis,math.radians(deg))
        for axis,deg in enumerate(angles):
            for sign in (-1,1):
                req=[0.,0.,0.];req[axis]=sign*math.radians(deg+15)
                pb.rotation_euler=req
                got=basis_eval(name).to_euler('XYZ')
                error=abs(got[axis]-sign*math.radians(deg))
                assert error<.002,(name,axis,sign,error,list(got))
                guard_errors.append(error)
            pb.rotation_euler=(0,0,0)
    # Bounded samples use existing calibrated poles and measured chain targets.
    # Do not claim arbitrary FK roll matching from these IK-origin round trips.
    rows=[]
    for i in range(4):
        set_mode(0)
        for key,(u,l,t,p) in CHAINS.items():
            rig.pose.bones[u].rotation_euler=(0,0,0);rig.pose.bones[l].rotation_euler=(0,0,0)
            bpy.data.objects['Pole.'+key].location=p
            bpy.data.objects['Target.'+key].location=Vector(t)+Vector((0,-.02-.008*i,.025+.008*i))
            rig.pose.bones[l].constraints[0].pole_angle=angles_saved[key]
        set_mode(1)
        for k in CHAINS:calibrate(k)
        rr,skin1,er,le,dots,fl=check_ik()
        saved={n:rr.pose.bones[n].matrix.copy() for u,l,t,p in CHAINS.values() for n in (u,l)}
        set_mode(0)
        for key,(u,l,t,p) in CHAINS.items():
            rig.pose.bones[u].matrix=saved[u];bpy.context.view_layer.update()
            rig.pose.bones[l].matrix=saved[l];bpy.context.view_layer.update()
        rf,skin2=evaluated()
        err1=max((a-b).length for a,b in zip(skin1,skin2));assert err1<.0001,err1
        expected={}
        for key,(u,l,t,p) in CHAINS.items():
            a=rf.pose.bones[u].head.copy();j=rf.pose.bones[l].head.copy();b=rf.pose.bones[l].tail.copy()
            axis=(b-a).normalized();bend=j-a-axis*(j-a).dot(axis)
            assert bend.length>1e-5
            expected[key]=(j,b)
            bpy.data.objects['Target.'+key].location=b
            bpy.data.objects['Pole.'+key].location=j+bend.normalized()*.35
            rig.pose.bones[u].rotation_euler=(0,0,0);rig.pose.bones[l].rotation_euler=(0,0,0)
        set_mode(1)
        for key in CHAINS:calibrate(key)
        rm,skin3=evaluated()
        err2=max((getattr(rm.pose.bones[l],part)-expected[key][j]).length for key,(u,l,t,p) in CHAINS.items() for j,part in enumerate(('head','tail')))
        err3=max((a-b).length for a,b in zip(skin2,skin3))
        assert err2<.0001 and err3<.0002,(i,err2,err3)
        rows.append(dict(sample=i,ik_to_fk_skin_m=err1,fk_to_ik_joint_m=err2,fk_to_ik_skin_m=err3))
    # Save separate native candidate and verify evaluated mesh and persisted constraints.
    _,before=evaluated();native2=out/'plain_rig_P02B.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(native2),compress=True)
    sha2=hashlib.sha256(native2.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(native2),load_ui=False)
    scene=bpy.context.scene;rig=bpy.data.objects['PlainRig'];obj=bpy.data.objects['PlainBody']
    _,after=evaluated();delta=max((a-b).length for a,b in zip(before,after))
    assert delta<1e-5
    assert all(rig.pose.bones[n].constraints.get('P02B_FK_guard') is not None for n in guards)
    assert hashlib.sha256(native2.read_bytes()).hexdigest()==sha2
    report=dict(status='PASS',scope='synthetic local FK Euler guards; bounded IK-origin round trips; no general anatomical or arbitrary FK twist qualification',guard_bones=len(guards),guard_cases=len(guard_errors),max_guard_error_deg=math.degrees(max(guard_errors)),snap_samples=rows,chains_per_sample=4,reopen_m=delta,native_bytes=native2.stat().st_size,native_sha256=sha2)
    (out/'p02b.json').write_text(json.dumps(report,sort_keys=True))
    print('TWO_PLAIN_RIG_P02B '+json.dumps(report,separators=(',',':')),flush=True)
'''

def worker_source():
    here=Path(__file__).resolve().parent
    assert hashlib.sha256((here/'test_bpy_plain_rig_p02.py').read_bytes()).hexdigest()==P02_SHA
    s=p02.source(here/'test_bpy_plain_rig.py')
    # Preserve calibrated pole values before the existing capture/reopen.
    anchor='    angles={key:calibrate(key) for key in CHAINS}'
    assert s.count(anchor)==1
    s=s.replace(anchor,anchor+'\n    angles_saved=angles.copy()')
    anchor="\nif __name__=='__main__':build(sys.argv[1])"
    assert s.count(anchor)==1
    s=s.replace(anchor,'\n'+EXTRA+anchor)
    compile(s,'p02b generated worker','exec')
    return s

class PlainRigP02BTest(unittest.TestCase):
    def test_native_guards_and_snap(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);worker=root/'worker.py';worker.write_text(worker_source())
            out=root/'out';p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=240)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-12000:])
            q=json.loads((out/'p02b.json').read_text());self.assertEqual(q['status'],'PASS')
            self.assertEqual(q['guard_cases'],66);self.assertEqual(len(q['snap_samples']),4)
            self.assertTrue((out/'plain_rig_P02B.blend').is_file())
            print('TWO_PLAIN_RIG_P02B '+json.dumps(q,separators=(',',':')),flush=True)
