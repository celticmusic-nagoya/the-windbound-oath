"""P04-C synthetic toe articulation and speed profiles; P04-B pinned.
Native output temporary only. No private input, workflow changes or publication.
"""
import hashlib,inspect,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_walk_roll as p04b
BASE_SHA='420072405519315bb745cb41b948a3597d4a9e2c4e0e2ba258fc9acfe2c0e2e6'
PROFILES={'slow':(.32,), 'normal':(.42,), 'fast':(.56,), 'transition':(.32,.42,.56)}
DUTY=.625

def speed_at(t,profile):
    i=math.floor(t);u=t-i;a=profile[i%len(profile)];b=profile[(i+1)%len(profile)]
    return a+(b-a)*(1-math.cos(math.pi*u))*.5

def travel(t,profile):
    # Exact periodic primitive; valid also before frame 1 and after clip end.
    n=len(profile);cycles=math.floor(t/n);q=t-cycles*n;i=math.floor(q);u=q-i
    a=profile[i%n];b=profile[(i+1)%n]
    return cycles*sum(profile)+sum((profile[j]+profile[(j+1)%n])*.5 for j in range(i))+a*u+(b-a)*.5*(u-math.sin(math.pi*u)/math.pi)

def track(t,side,profile):
    phase=.5 if side=='R' else 0.;q=t+phase;k=math.floor(q+1e-10);p=q-k;touch=k-phase
    def anchor(s):return -travel(s,profile)-DUTY*.5*speed_at(s,profile)
    if p<DUTY: y=anchor(touch);lift=0.;stance=True
    else:
        u=(p-DUTY)/(1-DUTY);w=u*u*(3-2*u);y=(1-w)*anchor(touch)+w*anchor(touch+1);lift=.055*math.sin(math.pi*u)**2;stance=False
    return ((.105 if side=='L' else -.105),y,.09+lift),stance,lift

TOE_CONTROL=r'''
    def articulate(t):
        # Independent toe joint counter-rotation relative to the foot. Keep
        # existing native local rotation guards; actual pose checked below.
        for side in ('L','R'):
            rr,_=evaluated();pb=rr.pose.bones['toe.'+side];parent=pb.parent
            base=parent.matrix@parent.bone.matrix_local.inverted()@pb.bone.matrix_local
            pitch=pitch_track(t,side);flex=.75*max(0.,pitch)
            desired=Matrix.Rotation(pitch-flex,4,'X')@pb.bone.matrix_local
            desired.translation=pb.head
            rig.pose.bones['toe.'+side].rotation_euler=(base.inverted()@desired).to_euler('XYZ')
            bpy.context.view_layer.update()
    def correct_contact(t,ex):
        # Measure actual deformed surface, not a rigid prediction of toe skin.
        # Shift the leg target, then recompute foot and toe orientation.
        for attempt in range(4):
            rr,vs=evaluated();world=world_points(vs,rr);largest=0.
            for side,(_,stance,lift,pitch,region,pivot_id,anchor) in ex.items():
                pivot=world[pivot_id];low=min(world[j].z for j in foot_ids[side]);want=rest_z[side]+lift
                delta=Vector((anchor.x-pivot.x,anchor.y-pivot.y,want-low))
                largest=max(largest,delta.length)
                bpy.data.objects['Target.leg.'+side].location+=delta
            bpy.context.view_layer.update();level_feet(t);articulate(t)
            if largest<1e-6:break
    toe_checks=[]
'''

def worker_source(profile):
    assert hashlib.sha256(Path(p04b.__file__).read_bytes()).hexdigest()==BASE_SHA
    s=p04b.worker_source();replace=p04b.replace_once
    # Replace only the original track definition, preserving its call contract.
    a=s.index('def foot_track(t,side):');b=s.index('\n',s.index('return ((.105',a))
    header='PROFILE='+repr(tuple(profile))+'\n'+inspect.getsource(speed_at)+'\n'+inspect.getsource(travel)+'\n'+inspect.getsource(track)+'\n'
    s=s[:a]+header+'def foot_track(t,side):return track(t,side,PROFILE)\n'+s[b:]
    s=replace(s,'STRIDE=0.42','STRIDE='+repr(sum(profile)))
    s=replace(s,'STEPS=24','STEPS='+str(24*len(profile)))
    s=replace(s,'t=i/STEPS;a=math.tau*t;root=Vector((.012*math.sin(a),-STRIDE*t,','t=i/FPS;a=math.tau*t;root=Vector((.012*math.sin(a),-travel(t,PROFILE),')
    s=replace(s,'foot_track((i+.5)/STEPS,s)','foot_track((i+.5)/FPS,s)')
    s=replace(s,'    rows=[];states=[];',TOE_CONTROL+'    rows=[];states=[];')
    s=replace(s,'bpy.context.view_layer.update();level_feet(t);rr,vs=evaluated()', '''bpy.context.view_layer.update();level_feet(t);articulate(t)
        ex={side:roll_target(t,side) for side in ('L','R')}
        correct_contact(t,ex);rr,vs=evaluated()''')
    s=replace(s,'expected.append({side:roll_target(t,side) for side in (\'L\',\'R\')})', '''expected.append({side:(bpy.data.objects['Target.leg.'+side].location.copy(),*ex[side][1:]) for side in ('L','R')})''')
    s=replace(s,"assert angle<.01,(i,side,'orientation',angle)",'''assert angle<.01,(i,side,'orientation',angle)
                toe=rr.pose.bones['toe.'+side];flex=.75*max(0.,pitch)
                toe_desired=Matrix.Rotation(pitch-flex,4,'X')@toe.bone.matrix_local
                te=toe.matrix.to_quaternion().rotation_difference(toe_desired.to_quaternion()).angle;te=min(te,abs(math.tau-te))
                assert te<.01,(i,side,'toe orientation',te)
                relative=foot.matrix.to_quaternion().rotation_difference(foot.bone.matrix_local.to_quaternion())
                # Measure relative foot-to-toe orientation against rest, using evaluated matrices.
                local_q=foot.matrix.to_quaternion().inverted()@toe.matrix.to_quaternion()
                rest_q=foot.bone.matrix_local.to_quaternion().inverted()@toe.bone.matrix_local.to_quaternion()
                measured=local_q.rotation_difference(rest_q).angle;measured=min(measured,abs(math.tau-measured))
                assert abs(measured-flex)<.01,(i,side,'toe flex',measured,flex)
                toe_checks.append((measured,te))''')
    s=replace(s,'assert adjacent<.10,adjacent','assert adjacent<.10,adjacent')
    s=replace(s,"report=dict(status='PASS',scope='synthetic heel/toe foot roll;", "report=dict(status='PASS',profile=PROFILE,duration_s=STEPS/FPS,toe_checks=len(toe_checks),max_toe_flex_deg=math.degrees(max(x[0] for x in toe_checks)),max_toe_orientation_error_rad=max(x[1] for x in toe_checks),scope='synthetic heel/toe foot roll;")
    s=s.replace('synthetic heel/toe foot roll; lower foot sampled floor and horizontal pivot; no independent toe flex, anatomy or art qualification','synthetic articulated toe and periodic speed profile; sampled contact only, no anatomy or art qualification').replace('plain_walk_P04B.blend','plain_walk_P04C.blend').replace('TWO_PLAIN_RIG_P04B','TWO_PLAIN_RIG_P04C').replace("out/'p04b.json'","out/'p04c.json'")
    compile(s,'P04C worker','exec');return s

class PlainWalkVariantsTest(unittest.TestCase):
    def test_speed_schedule(self):
        for profile in PROFILES.values():
            n=len(profile)
            for i in range(n*240+1):
                t=i/240;self.assertTrue(any(track(t,s,profile)[1] for s in ('L','R')))
                self.assertAlmostEqual(travel(t+n,profile)-travel(t,profile),sum(profile),places=9)
            for side in ('L','R'):
                self.assertAlmostEqual(track(n,side,profile)[0][1]-track(0,side,profile)[0][1],-sum(profile),places=9)
    def test_native_variants(self):
        for label,profile in PROFILES.items():
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(profile));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-20000:])
                q=json.loads((out/'p04c.json').read_text());self.assertEqual(q['status'],'PASS');self.assertEqual(q['frames'],24*len(profile)+1);self.assertGreater(q['max_toe_flex_deg'],4.)
                print('TWO_PLAIN_RIG_P04C '+json.dumps(dict(label=label,**q),separators=(',',':')),flush=True)
