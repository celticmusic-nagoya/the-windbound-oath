"""P04-A: native synthetic walk cycle, fixed orientation feet and measured sole-band QA.
No character input; uses existing P03-A rig and standard read-only CI.
"""
import hashlib,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_pose_packets as p03

STRIDE=.42
DUTY=.625
FPS=24
STEPS=24

def foot_track(t,side):
    """World-space stance position and C1 swing displacement; -Y is forward."""
    q=t+(.5 if side=='R' else 0.)
    cycle=math.floor(q+1e-10);p=q-cycle
    if p<DUTY:
        swing=0.;lift=0.;stance=True
    else:
        u=(p-DUTY)/(1-DUTY);swing=u*u*(3-2*u);lift=.055*math.sin(math.pi*u)**2;stance=False
    # Remove right foot phase offset from its world anchor to center both tracks.
    y=-STRIDE*(cycle+swing)+STRIDE*(.5 if side=='R' else 0.)-STRIDE*DUTY/2
    return ((.105 if side=='L' else -.105),y,.09+lift),stance,lift

EXTRA=r'''
    # P04-A: generate full cycle of actual evaluated skin, no private art.
    from PIL import Image
    def clear_actions():
        if rig.animation_data:rig.animation_data.action=None
        for key in CHAINS:
            for prefix in ('Target.','Pole.'):
                o=bpy.data.objects[prefix+key]
                if o.animation_data:o.animation_data.action=None
    clear_actions();scene.frame_set(1)
    rest,_=apply_packet(encode(neutral()))
    # Establish actual object parenting, not a manual world-space surrogate.
    obj.parent=rig;obj.matrix_parent_inverse=rig.matrix_world.inverted();bpy.context.view_layer.update()
    rest,_=evaluated()[1],None
    sole_ids={};rest_z={}
    for side,sign in [('L',1),('R',-1)]:
        indices=[i for i,v in enumerate(rest) if sign*v.x>.035 and v.z<.075]
        assert indices
        rest_z[side]=min(rest[i].z for i in indices)
        sole_ids[side]=[i for i in indices if rest[i].z<=rest_z[side]+.004]
        assert len(sole_ids[side])>=5
    ground=min(rest_z.values());assert max(rest_z.values())-ground<.005,rest_z
    def world_points(vs,rr):
        oo=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mw=oo.matrix_world
        assert max(abs(mw[i][j]-rr.matrix_world[i][j]) for i in range(4) for j in range(4))<1e-6
        return [mw@v for v in vs]
    def level_feet():
        # Preserve the evaluated ankle position, replace foot orientation by its rest orientation.
        # Toe FK remains neutral. Existing native rotation constraints stay active.
        for side in ('L','R'):
            rr,_=evaluated();pb=rr.pose.bones['foot.'+side];parent=pb.parent
            base=parent.matrix@parent.bone.matrix_local.inverted()@pb.bone.matrix_local
            desired=pb.bone.matrix_local.copy();desired.translation=pb.head
            basis=base.inverted()@desired
            rig.pose.bones['foot.'+side].rotation_euler=basis.to_euler('XYZ')
            bpy.context.view_layer.update()
    rows=[];states=[];expected=[];meshes=[];fixed_poles={};pose_mats=[]
    for i in range(STEPS+1):
        t=i/STEPS;a=math.tau*t;root=Vector((.012*math.sin(a),-STRIDE*t,-.065+.006*math.cos(2*a)))
        d=neutral();d['root_translation_m']=list(root);d['fk_deg']['spine']=[3*math.sin(a),0,0]
        for side,sign in [('L',1),('R',-1)]:
            d['fk_deg']['upper_arm.'+side]=[14*sign*math.sin(a),0,0]
            d['fk_deg']['forearm.'+side]=[10+5*sign*math.sin(a),0,0]
            world,stance,lift=foot_track(t,side);key='leg.'+side
            d['chains'][key]['mode']='IK';d['chains'][key]['target_m']=list(Vector(world)-root)
        apply_packet(encode(d))
        # Lock each chain's calibration to its first frame, rather than selecting a
        # new angle from near-equal optimization scores on every sample.
        for key,(u,l,t0,p) in CHAINS.items():
            if not key.startswith('leg'):continue
            constraint=rig.pose.bones[l].constraints[0]
            if i==0:fixed_poles[key]=constraint.pole_angle
            else:constraint.pole_angle=fixed_poles[key]
        bpy.context.view_layer.update();level_feet();rr,vs=evaluated()
        states.append(read_controls());meshes.append(vs)
        pose_mats.append({n:rr.pose.bones[n].matrix.to_quaternion().copy() for n in packetns['BONES']})
        expected.append({side:foot_track(t,side) for side in ('L','R')})
    independent_loop=max((a-b).length for a,b in zip(meshes[0],meshes[-1]))
    quat_loop={n:min(q.rotation_difference(pose_mats[-1][n]).angle,abs(math.tau-q.rotation_difference(pose_mats[-1][n]).angle)) for n,q in pose_mats[0].items()}
    print('P04A_LOOP_DIAGNOSTIC '+json.dumps(dict(independent_loop_m=independent_loop,rotation_error_rad=quat_loop,fixed_poles=fixed_poles)),flush=True)
    assert independent_loop<.0001,independent_loop
    # Actual 25-key native clip: no interpolation claim for subframes.
    for frame,state in enumerate(states,1):
        restore_controls(state);rig.keyframe_insert(data_path='location',frame=frame)
        for pb in rig.pose.bones:pb.keyframe_insert(data_path='rotation_euler',frame=frame)
        for key,(u,l,t,p) in CHAINS.items():
            rig.keyframe_insert(data_path='["IK_'+key.replace('.','_')+'"]',frame=frame)
            rig.pose.bones[l].constraints[0].keyframe_insert(data_path='pole_angle',frame=frame)
            for prefix in ('Target.','Pole.'):bpy.data.objects[prefix+key].keyframe_insert(data_path='location',frame=frame)
    def linear(action):
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for f in bag.fcurves:
                        for k in f.keyframe_points:k.interpolation='CONSTANT' if f.data_path.startswith('["IK_') else 'LINEAR'
    linear(rig.animation_data.action)
    for key in CHAINS:
        for prefix in ('Target.','Pole.'):linear(bpy.data.objects[prefix+key].animation_data.action)
    scene.frame_start=1;scene.frame_end=STEPS+1;scene.render.fps=FPS
    def capture_walk():
        local=[];metrics=[];prev={};slips=[];support_pairs=0;pole_dots=[]
        for i,ex in enumerate(expected):
            scene.frame_set(i+1);rr,vs=evaluated();local.append(vs);world=world_points(vs,rr)
            assert any(x[1] for x in ex.values()),i
            for side,(target,stance,lift) in ex.items():
                foot=rr.pose.bones['foot.'+side];ankle=rr.matrix_world@foot.head
                angle=foot.matrix.to_quaternion().rotation_difference(foot.bone.matrix_local.to_quaternion()).angle
                angle=min(angle,abs(math.tau-angle))
                band=[world[j] for j in sole_ids[side]];low=min(p.z for p in band)
                error=(ankle-Vector(target)).length
                u,l,t0,p=CHAINS['leg.'+side];bu=rr.pose.bones[u];bl=rr.pose.bones[l]
                a=bu.head;axis=(bl.tail-a).normalized();bend=bl.head-a;direction=rr.matrix_world.inverted()@bpy.data.objects['Pole.leg.'+side].matrix_world.translation-a
                bend-=axis*bend.dot(axis);direction-=axis*direction.dot(axis)
                dot=bend.normalized().dot(direction.normalized());pole_dots.append(dot)
                assert dot>.995,(i,side,'pole',dot)
                assert error<.001,(i,side,'ankle',error)
                assert angle<.01,(i,side,'orientation',angle)
                if stance and side in prev and prev[side][0]:
                    # Same world-space support target, except exactly at a new cycle anchor.
                    if (Vector(target)-Vector(prev[side][2])).length<1e-6:
                        slip=max((a-b).length for a,b in zip(band,prev[side][1]));slips.append(slip);support_pairs+=1
                prev[side]=(stance,band,target)
                metrics.append(dict(frame=i+1,side=side,stance=stance,lift_m=lift,ankle_error_m=error,orientation_rad=angle,sole_min_m=low,sole_delta_m=low-rest_z[side]))
        return local,metrics,slips,support_pairs,pole_dots
    first,metrics,slips,pairs,pole_dots=capture_walk()
    stance=[r for r in metrics if r['stance']];swing=[r for r in metrics if not r['stance']]
    max_ground=max(abs(r['sole_delta_m']) for r in stance)
    max_pen=max(0.,ground-min(r['sole_min_m'] for r in metrics))
    peak={s:max(r['sole_delta_m'] for r in swing if r['side']==s) for s in ('L','R')}
    assert pairs>20
    # Provisional measured foot-surface checks, not anatomy/terrain collision certification.
    print('P04A_DIAGNOSTIC '+json.dumps(dict(stance_error_m=max_ground,penetration_m=max_pen,slip_m=max(slips),peak_m=peak,ground_m=ground,sole_vertices={s:len(v) for s,v in sole_ids.items()})),flush=True)
    assert max_ground<.005 and max_pen<.005,(max_ground,max_pen)
    assert max(slips)<.005,max(slips)
    assert min(peak.values())>.035,peak
    bake=max((a-b).length for aa,bb in zip(meshes,first) for a,b in zip(aa,bb));assert bake<.0001,bake
    loop=max((a-b).length for a,b in zip(first[0],first[-1]));assert loop<.0001,loop
    adjacent=max((a-b).length for aa,bb in zip(first,first[1:]) for a,b in zip(aa,bb));assert adjacent<.10,adjacent
    scene.frame_set(1);a=rig.location.copy();scene.frame_set(STEPS+1);root_error=(rig.location-a-Vector((0,-STRIDE,0))).length;assert root_error<1e-6
    native=out/'plain_walk_P04A.blend';bpy.ops.wm.save_as_mainfile(filepath=str(native),compress=True)
    digest=hashlib.sha256(native.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(native),load_ui=False)
    scene=bpy.context.scene;rig=bpy.data.objects['PlainRig'];obj=bpy.data.objects['PlainBody']
    second,metrics2,slips2,pairs2,pole_dots2=capture_walk();reopen=max((a-b).length for aa,bb in zip(first,second) for a,b in zip(aa,bb));assert reopen<1e-5
    # Follow root translation with camera for matched native preview poses.
    cam=scene.camera;cam0=cam.location.copy();renders=[]
    for frame in (1,7,13,19):
        scene.frame_set(frame);cam.location=cam0+Vector((0,rig.location.y,0));path=out/f'walk_{frame:02d}.png';scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True);im=Image.open(path).convert('RGBA');assert im.size==(192,192)
        alpha=im.getchannel('A');assert alpha.getbbox() and alpha.getextrema()==(0,255);renders.append(hashlib.sha256(path.read_bytes()).hexdigest())
    assert len(set(renders))==4
    report=dict(status='PASS',scope='synthetic flat-foot walking fixture; sampled sole band, no heel toe roll, anatomical collision or art qualification',frames=STEPS+1,fps=FPS,stride_m=STRIDE,duty=DUTY,vertex_samples=(STEPS+1)*len(first[0]),ankle_checks=len(metrics),stance_checks=len(stance),support_pairs=pairs,sole_band_vertices={s:len(v) for s,v in sole_ids.items()},ground_m=ground,max_ankle_error_m=max(r['ankle_error_m'] for r in metrics),max_foot_orientation_rad=max(r['orientation_rad'] for r in metrics),max_stance_height_m=max_ground,max_floor_penetration_m=max_pen,max_sole_slip_m=max(slips),peak_swing_height_m=peak,bake_m=bake,loop_local_mesh_m=loop,independent_loop_m=independent_loop,max_adjacent_local_mesh_m=adjacent,min_pole_dot=min(pole_dots+pole_dots2),root_error_m=root_error,reopen_m=reopen,native_bytes=native.stat().st_size,native_sha256=digest,renders=renders)
    (out/'p04a.json').write_text(json.dumps(report,sort_keys=True));(out/'contact_samples.json').write_text(json.dumps(metrics,sort_keys=True))
    print('TWO_PLAIN_RIG_P04A '+json.dumps(report,separators=(',',':')),flush=True)
'''

def worker_source():
    import inspect
    s=p03.worker_source();anchor="\nif __name__=='__main__':build(sys.argv[1])"
    assert s.count(anchor)==1
    header='import math\n'+f'STRIDE={STRIDE!r}\nDUTY={DUTY!r}\nFPS={FPS!r}\nSTEPS={STEPS!r}\n'+inspect.getsource(foot_track)+'\n'
    s=header+s.replace(anchor,'\n'+EXTRA+anchor)
    compile(s,'P04A worker','exec');return s

class PlainWalkTest(unittest.TestCase):
    def test_schedule(self):
        for i in range(STEPS+1):
            self.assertTrue(any(foot_track(i/STEPS,s)[1] for s in ('L','R')))
        for s in ('L','R'):
            a=foot_track(0,s)[0];b=foot_track(1,s)[0]
            self.assertAlmostEqual(b[1]-a[1],-STRIDE);self.assertAlmostEqual(a[2],b[2])
    def test_native_walk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source());out=root/'out'
            p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-18000:]);q=json.loads((out/'p04a.json').read_text())
            self.assertEqual(q['status'],'PASS');self.assertEqual(q['ankle_checks'],50);self.assertTrue((out/'plain_walk_P04A.blend').is_file())
            print('TWO_PLAIN_RIG_P04A '+json.dumps(q,separators=(',',':')),flush=True)

if __name__=='__main__':unittest.main()
