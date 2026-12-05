"""P04-B synthetic foot roll candidate; reuse pinned P04-A worker.
No private art, native publication, external dependencies, or new workflow.
"""
import hashlib,inspect,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_walk as p04a

BASE_SHA='c37631c62a271a1522a8c9be5f97f8b22c70096ae915c421ca975e786215b8a2'
HEEL=6.;TOE=8.
def pitch_track(t,side):
    p=(t+(.5 if side=='R' else 0.))%1.
    def smooth(u):
        u=max(0.,min(1.,u));return u*u*(3-2*u)
    if p<.15:return math.radians(-HEEL*(1-smooth(p/.15)))
    if p<.45:return 0.
    if p<.625:return math.radians(TOE*smooth((p-.45)/.175))
    return math.radians(TOE-(TOE+HEEL)*smooth((p-.625)/.375))

SETUP=r'''
    from mathutils import Matrix
    foot_ids={};pivot_ids={};ankle_rest={}
    for side,sign in [('L',1),('R',-1)]:
        foot_ids[side]=[i for i,v in enumerate(rest) if sign*v.x>.035 and v.z<.075]
        ankle_rest[side]=Vector((sign*.105,0,.09))
        # Choose measured low-surface extremes, not guessed shoe dimensions.
        # The full lower-foot set is used separately for floor clearance.
        pivot_ids[side]={'heel':max(sole_ids[side],key=lambda i:rest[i].y),'toe':min(sole_ids[side],key=lambda i:rest[i].y)}
        assert pivot_ids[side]['heel']!=pivot_ids[side]['toe']
    def roll_target(t,side):
        target,stance,lift=foot_track(t,side);target=Vector(target)
        pitch=pitch_track(t,side);R=Matrix.Rotation(pitch,3,'X')
        region='heel' if pitch<-1e-7 else 'toe' if pitch>1e-7 else 'flat'
        pivot_id=pivot_ids[side]['heel' if region=='heel' else 'toe']
        pivot=rest[pivot_id]-ankle_rest[side]
        # Horizontal anchor remains fixed around the selected low sole point.
        correction=pivot-R@pivot
        # Solve the full sampled lower-foot envelope against the flat floor.
        correction.z=rest_z[side]-(target.z-lift+min((R@(rest[j]-ankle_rest[side])).z for j in foot_ids[side]))
        anchor=target+pivot
        return target+correction,stance,lift,pitch,region,pivot_id,anchor
    def level_feet(t):
        for side in ('L','R'):
            rr,_=evaluated();pb=rr.pose.bones['foot.'+side];parent=pb.parent
            base=parent.matrix@parent.bone.matrix_local.inverted()@pb.bone.matrix_local
            desired=Matrix.Rotation(pitch_track(t,side),4,'X')@pb.bone.matrix_local
            desired.translation=pb.head
            basis=base.inverted()@desired
            rig.pose.bones['foot.'+side].rotation_euler=basis.to_euler('XYZ')
            bpy.context.view_layer.update()
'''
CAPTURE=r'''
    def capture_walk():
        local=[];metrics=[];prev={};slips=[];support_pairs=0;pole_dots=[];pivot_errors=[];heel_toe=[];flat_slips=[]
        for i,ex in enumerate(expected):
            scene.frame_set(i+1);rr,vs=evaluated();local.append(vs);world=world_points(vs,rr)
            assert any(x[1] for x in ex.values()),i
            for side,(target,stance,lift,pitch,region,pivot_id,anchor) in ex.items():
                foot=rr.pose.bones['foot.'+side];ankle=rr.matrix_world@foot.head
                desired=Matrix.Rotation(pitch,4,'X')@foot.bone.matrix_local
                angle=foot.matrix.to_quaternion().rotation_difference(desired.to_quaternion()).angle
                angle=min(angle,abs(math.tau-angle));error=(ankle-Vector(target)).length
                band=[world[j] for j in foot_ids[side]];low=min(p.z for p in band)
                pivot=world[pivot_id];horizontal=math.hypot(pivot.x-anchor.x,pivot.y-anchor.y)
                u,l,t0,p=CHAINS['leg.'+side];bu=rr.pose.bones[u];bl=rr.pose.bones[l]
                a=bu.head;axis=(bl.tail-a).normalized();bend=bl.head-a;direction=rr.matrix_world.inverted()@bpy.data.objects['Pole.leg.'+side].matrix_world.translation-a
                bend-=axis*bend.dot(axis);direction-=axis*direction.dot(axis);dot=bend.normalized().dot(direction.normalized());pole_dots.append(dot)
                assert dot>.995,(i,side,'pole',dot)
                assert error<.001,(i,side,'ankle',error)
                assert angle<.01,(i,side,'orientation',angle)
                if stance:
                    pivot_errors.append(horizontal)
                    if region!='flat':
                        h=world[pivot_ids[side]['heel']].z;toe=world[pivot_ids[side]['toe']].z
                        heel_toe.append(dict(side=side,region=region,pitch_deg=math.degrees(pitch),heel_minus_toe_m=h-toe,pivot_height_m=pivot.z-ground))
                    if side in prev and prev[side][0] and prev[side][1]==pivot_id and prev[side][2]==region:
                        # Measure the same actual surface point while its world anchor is fixed.
                        if (anchor-prev[side][3]).length<1e-6:
                            slip=math.hypot(pivot.x-prev[side][4].x,pivot.y-prev[side][4].y)
                            slips.append(slip);support_pairs+=1
                            if region=='flat':flat_slips.append(slip)
                prev[side]=(stance,pivot_id,region,anchor,pivot)
                metrics.append(dict(frame=i+1,side=side,stance=stance,lift_m=lift,pitch_deg=math.degrees(pitch),region=region,ankle_error_m=error,orientation_rad=angle,sole_min_m=low,sole_delta_m=low-rest_z[side],pivot_horizontal_m=horizontal))
        return local,metrics,slips,support_pairs,pole_dots,pivot_errors,heel_toe,flat_slips
    first,metrics,slips,pairs,pole_dots,pivot_errors,heel_toe,flat_slips=capture_walk()
    stance=[r for r in metrics if r['stance']];swing=[r for r in metrics if not r['stance']]
    max_ground=max(abs(r['sole_delta_m']) for r in stance)
    max_pen=max(0.,ground-min(r['sole_min_m'] for r in metrics))
    peak={s:max(r['sole_delta_m'] for r in swing if r['side']==s) for s in ('L','R')}
    signed={s:{reg:max(((-1 if reg=='heel' else 1)*r['heel_minus_toe_m'] for r in heel_toe if r['side']==s and r['region']==reg),default=0.) for reg in ('heel','toe')} for s in ('L','R')}
    print('P04B_DIAGNOSTIC '+json.dumps(dict(stance_error_m=max_ground,penetration_m=max_pen,slip_m=max(slips,default=-1),pivot_m=max(pivot_errors),pairs=pairs,peak=peak,heel_toe=signed,lower_foot_vertices={s:len(v) for s,v in foot_ids.items()})),flush=True)
    assert pairs>=12 and flat_slips
    assert max_ground<.005 and max_pen<.005,(max_ground,max_pen)
    assert max(slips)<.005 and max(pivot_errors)<.005,(max(slips),max(pivot_errors))
    assert min(peak.values())>.035,peak
    assert all(v>.001 for d in signed.values() for v in d.values()),signed
    # Half-frame playback: interpolate baked controls, inspect actual lower-foot envelope.
    half_pen=[];half_contact=[]
    for i in range(STEPS):
        scene.frame_set(i+1,subframe=.5);rr,vs=evaluated();world=world_points(vs,rr)
        lows={s:min(world[j].z for j in foot_ids[s]) for s in ('L','R')}
        half_pen.append(max(0.,ground-min(lows.values())))
        for s in ('L','R'):
            if foot_track((i+.5)/STEPS,s)[1]:half_contact.append(abs(lows[s]-rest_z[s]))
    print('P04B_HALF_DIAGNOSTIC '+json.dumps(dict(pen=max(half_pen),contact=max(half_contact))),flush=True)
    assert max(half_pen)<.008 and max(half_contact)<.008,(max(half_pen),max(half_contact))
'''
def replace_once(s,old,new):
    assert s.count(old)==1,old[:100];return s.replace(old,new)

def worker_source():
    base=Path(p04a.__file__).read_bytes();assert hashlib.sha256(base).hexdigest()==BASE_SHA
    s=p04a.worker_source()
    s=f'HEEL={HEEL!r}\nTOE={TOE!r}\n'+inspect.getsource(pitch_track)+'\n'+s
    a=s.index('    def level_feet():');b=s.index('    rows=[];states=[];',a)
    s=s[:a]+SETUP+s[b:]
    s=replace_once(s,'world,stance,lift=foot_track(t,side);key=', 'world,stance,lift,_,_,_,_=roll_target(t,side);key=')
    s=replace_once(s,'bpy.context.view_layer.update();level_feet();rr,vs=evaluated()', 'bpy.context.view_layer.update();level_feet(t);rr,vs=evaluated()')
    s=replace_once(s,'expected.append({side:foot_track(t,side)', 'expected.append({side:roll_target(t,side)')
    a=s.index('    def capture_walk():');b=s.index('    bake=max((a-b).length for aa,bb in zip(meshes,first)',a)
    s=s[:a]+CAPTURE+s[b:]
    s=replace_once(s,'second,metrics2,slips2,pairs2,pole_dots2=capture_walk()', 'second,metrics2,slips2,pairs2,pole_dots2,_,_,_=capture_walk()')
    s=replace_once(s,"scope='synthetic flat-foot walking fixture; sampled sole band, no heel toe roll, anatomical collision or art qualification',", "scope='synthetic heel/toe foot roll; lower foot sampled floor and horizontal pivot; no independent toe flex, anatomy or art qualification',heel_deg=HEEL,toe_deg=TOE,lower_foot_vertices={k:len(v) for k,v in foot_ids.items()},heel_toe_separation_m=signed,pivot_horizontal_m=max(pivot_errors),half_frames=len(half_pen),half_penetration_m=max(half_pen),half_stance_height_m=max(half_contact),")
    s=s.replace('plain_walk_P04A.blend','plain_walk_P04B.blend').replace('TWO_PLAIN_RIG_P04A','TWO_PLAIN_RIG_P04B').replace("out/'p04a.json'","out/'p04b.json'")
    compile(s,'P04B generated worker','exec');return s

class PlainWalkRollTest(unittest.TestCase):
    def test_pitch(self):
        for side in ('L','R'):
            self.assertAlmostEqual(pitch_track(0,side),pitch_track(1,side))
            angles=[math.degrees(pitch_track(i/96,side)) for i in range(97)]
            self.assertLessEqual(max(angles),TOE+1e-8);self.assertGreaterEqual(min(angles),-HEEL-1e-8)
            self.assertTrue(min(angles)<-5 and max(angles)>7)
    def test_native_roll(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source());out=root/'out'
            p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-20000:]);q=json.loads((out/'p04b.json').read_text())
            self.assertEqual(q['status'],'PASS');self.assertEqual(q['half_frames'],24);self.assertEqual(q['ankle_checks'],50)
            print('TWO_PLAIN_RIG_P04B '+json.dumps(q,separators=(',',':')),flush=True)
