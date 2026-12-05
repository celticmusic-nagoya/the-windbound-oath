"""P04-F3: bounded support-aware chair motion trials, synthetic only."""
import hashlib,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_chair_corrective as f2
from . import test_bpy_plain_deformation_repair as repair

SCHEDULE='''
def support_schedule(wave):
    return wave**2, wave**6*(1-wave)**2/(.75**6*.25**2)
'''

def max_spine_angle(lean):
    ns={};exec(SCHEDULE,ns);f=ns['support_schedule']
    return max(abs(-12*w+lean*f(w)[1]) for w in (i/10000 for i in range(10001)))

def worker_source(lean):
    assert f2.git_blob(f2.__file__)=='88b779f94b79901cbd5eb1e788ad137780151749'
    s=f2.worker_source(.23)
    s='LEAN='+repr(lean)+'\n'+SCHEDULE+s
    s=repair.replace_once(s,'root=Vector((0,0.23*wave,-.035+(seat_end_z+.035)*wave))',
        'posterior,bump=support_schedule(wave)\n            root=Vector((0,.23*posterior,-.035+(seat_end_z+.035)*wave))')
    s=repair.replace_once(s,"d['fk_deg']['spine']=[-12*wave,0,0]",
        "d['fk_deg']['spine']=[-12*wave+LEAN*bump,0,0]")
    s=repair.replace_once(s,"        (out/('motion_'+label+'.json')).write_text",'''        phase_rows=[(r['frame'],r['support']['support_margin_m']) for r in allrows]
        worst=min(phase_rows,key=lambda p:p[1])
        q.update(lean_trial_deg=LEAN,worst_support_frame=worst[0],outside_support_samples=sum(v<0 for _,v in phase_rows[:len(rows)]),support_proxy_verdict='PASS' if worst[1]>=0 else 'HOLD',support_proxy_scope='uniform-density geometry, not dynamic balance')
        q['f3_verdict']='PASS' if q['verdict']=='PASS' and q['support_proxy_verdict']=='PASS' else 'HOLD'
        (out/('motion_'+label+'.json')).write_text''')
    compile(s,'P04F3 worker','exec');return s

class ChairSupportTest(unittest.TestCase):
    def test_schedule(self):
        ns={};exec(SCHEDULE,ns);f=ns['support_schedule']
        self.assertEqual(f(0),(0,0));self.assertEqual(f(1),(1,0))
        self.assertAlmostEqual(f(.75)[1],1)
        for i in range(101):
            w=i/100;p,b=f(w)
            self.assertTrue(0<=p<=w and 0<=b<=1+1e-12)
        # Original -30 failed the native pose guard (spine X +/-30deg).
        # Retain it as an explicit negative control, not another invalid bake.
        self.assertGreater(max_spine_angle(-30),30)
        for lean in (-18,30):
            self.assertLessEqual(max_spine_angle(lean),30)
            worker_source(lean)

    def test_native_support_trials(self):
        # +30 is exercised by the stricter native phase test below.
        for lean in (-18,):
            with self.subTest(lean=lean),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(lean));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                if p.returncode:print('TWO_PLAIN_RIG_P04F3_FAILURE lean='+str(lean)+' '+(p.stdout+p.stderr)[-24000:],flush=True)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-24000:])
                q=json.loads((out/'motion_library.json').read_text())[0]
                self.assertEqual(q['samples'],145);self.assertEqual(q['chair_parts'],6)
                self.assertEqual(q['lean_trial_deg'],lean)
                self.assertTrue(math.isfinite(q['min_support_margin_m']))
                self.assertEqual(q['f3_verdict'],'PASS' if q['verdict']=='PASS' and q['min_support_margin_m']>=0 else 'HOLD')
                self.assertEqual(hashlib.sha256((out/'motion_chair_sit.blend').read_bytes()).hexdigest(),q['native_sha256'])
                print('TWO_PLAIN_RIG_P04F3 '+json.dumps(q,separators=(',',':')),flush=True)


# F4: phase/contact diagnostics, separate from the legacy F3 proxy.
HULL_SOURCE = '''
def hull_metrics(points, center):
    pts=sorted(set((float(p[0]),float(p[1])) for p in points))
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    def half(seq):
        h=[]
        for p in seq:
            while len(h)>=2 and cross(h[-2],h[-1],p)<=0:h.pop()
            h.append(p)
        return h
    hull=half(pts)[:-1]+half(reversed(pts))[:-1]
    edges=list(zip(hull,hull[1:]+hull[:1]))
    area=abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in edges))*.5
    valid=len(hull)>=3 and area>1e-8 and all(math.isfinite(float(x)) for x in center)
    margin=min(cross(a,b,center)/math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in edges) if valid else None
    return dict(valid=valid,area_m2=area,hull=hull,min_signed_line_m=None if margin is None else float(margin))
'''

PHASE_SOURCE = '''
    def phase_review(world,rr,row):
        v=np.asarray([tuple(p) for p in world],dtype=float);tv=v[tr]
        origin=v.mean(axis=0);a,b,c=(tv[:,i]-origin for i in range(3))
        vol6=np.einsum('ij,ij->i',a,np.cross(b,c));total=float(vol6.sum())
        center=origin+((a+b+c)*vol6[:,None]).sum(axis=0)/(4*total)
        assert np.isfinite(center).all()
        feet={side:[i for i in foot_ids[side] if abs(v[i,2]-rest_z[side])<=.003] for side in ('L','R')}
        lo,hi=bounds['Seat']
        seat=[int(i) for i in np.flatnonzero(np.all((v[:,:2]>=lo[:2]+.002)&(v[:,:2]<=hi[:2]-.002),axis=1)&(np.abs(v[:,2]-hi[2])<=.003)) if names[i] in ('pelvis','thigh.L','thigh.R')]
        foot_ids_all=feet['L']+feet['R']
        t=(row['frame']-1)/72
        phase='standing' if t in (0,1) else ('descent' if t<.4 else ('dwell' if t<=.6 else 'rise'))
        # Near-contact is not a measurement of load. Require bilateral seat
        # proximity for the combined diagnostic; retain feet-only independently.
        seat_near=row['chair']['seat']['bilateral'] and abs(row['chair']['seat']['gap_m'])<=.003
        foot=hull_metrics(v[foot_ids_all,:2],center[:2])
        combined=hull_metrics(v[foot_ids_all+seat,:2],center[:2])
        active=combined if seat_near else foot
        return dict(phase=phase,seat_near=seat_near,foot_counts={k:len(x) for k,x in feet.items()},seat_count=len(seat),center_m=center.tolist(),signed_volume_m3=total/6,root_m=list(rr.matrix_world.translation),feet=foot,combined=combined,active=active)
    def phase_summary(rows):
        valid=[r for r in rows if r['phase_support']['active']['valid']]
        worst=min(valid,key=lambda r:r['phase_support']['active']['min_signed_line_m']) if valid else None
        return dict(invalid=len(rows)-len(valid),outside=int(sum(r['phase_support']['active']['min_signed_line_m']<0 for r in valid)),worst=None if worst is None else dict(frame=worst['frame'],**worst['phase_support']))
    def grouped_phase_summary(rows):
        return {phase:phase_summary([r for r in rows if r['phase_support']['phase']==phase])
                for phase in ('standing','descent','dwell','rise')}
'''

def phase_worker_source():
    s=worker_source(30)
    s='import math\n'+HULL_SOURCE+s
    s=repair.replace_once(s,'    seat_end_z=-.32',PHASE_SOURCE+'    seat_end_z=-.32')
    s=repair.replace_once(s,"            row['support']=support_review(world,rr)","            row['support']=support_review(world,rr)\n            row['phase_support']=phase_review(world,rr,row)\n            row['coordinate_sha256']=hashlib.sha256(np.asarray([tuple(p) for p in world],dtype='<f8').tobytes()).hexdigest()")
    for k in ('area_warn','edge_warn','collapsed'):
        s=repair.replace_once(s,"sum(r['"+k+"'] for r in rows)","sum(r['"+k+"'] for r in allrows)")
    s=repair.replace_once(s,"        (out/('motion_'+label+'.json')).write_text",'''        pre=phase_summary(rows);post=phase_summary(rows2)
        mismatch=sum(a['coordinate_sha256']!=b['coordinate_sha256'] for a,b in zip(rows,rows2))
        q.update(phase_pre=pre,phase_post=post,phase_groups_pre=grouped_phase_summary(rows),
                 phase_groups_post=grouped_phase_summary(rows2),all_frame_coordinate_hash_mismatches=mismatch,
                 support_mode_scope='geometric near-contact only; not force or dynamic balance')
        q['phase_proxy_verdict']='PASS' if not (pre['invalid'] or post['invalid'] or pre['outside'] or post['outside']) else 'HOLD'
        q['f4_verdict']='PASS' if q['verdict']=='PASS' and q['phase_proxy_verdict']=='PASS' and mismatch==0 else 'HOLD'
        (out/('motion_'+label+'.json')).write_text''')
    compile(s,'P04F4 worker','exec');return s


# F5: evaluate actual lower-foot contact and standing root before the chair fit.
# Keep the exact F4 diagnostic thresholds and independently refit seat height.
CALIBRATION = '''
    def standing_trial(pitch,shift):
        nonlocal foot_pitch_deg,standing_shift_m
        foot_pitch_deg=pitch;standing_shift_m=shift
        _,vs=solve_motion('chair_sit',0.,{})
        rr,_=evaluated();world=world_points(vs,rr)
        row=dict(frame=1.,chair=chair_review(world))
        support=phase_review(world,rr,row)
        area,lengths,hits=metrics_for(vs);ar=area/base_area;er=lengths/base_edges
        floor=max(0.,ground-min(p.z for p in world))
        pivot=max(math.hypot(world[pivot_ids[k]['toe']].x-rest[pivot_ids[k]['toe']].x,world[pivot_ids[k]['toe']].y-rest[pivot_ids[k]['toe']].y) for k in ('L','R'))
        ankle=max((rr.matrix_world@rr.pose.bones['foot.'+k].head-bpy.data.objects['Target.leg.'+k].matrix_world.translation).length for k in ('L','R'))
        strain=int(np.count_nonzero((ar<.10)|(ar>4.0)))+int(np.count_nonzero((er<.25)|(er>3.0)))
        valid=bool(support['feet']['valid'] and not hits and not strain and not np.any(area<=1e-12) and row['chair']['total']==0 and floor<.005 and pivot<.005 and ankle<.001)
        result=dict(pitch_deg=pitch,standing_shift_m=shift,eligible=valid,feet=support['feet'],centroid_m=support['center_m'],floor_m=floor,pivot_m=pivot,ankle_m=ankle,intersections=len(hits),strain=strain)
        print('TWO_PLAIN_RIG_F5_CALIBRATION '+json.dumps(result,allow_nan=False,separators=(',',':')),flush=True)
        return result
    calibration=[standing_trial(p,0.) for p in (0.,-12.,-8.,-4.,4.,8.,12.)]
    def rank_standing(r):
        return (r['feet']['min_signed_line_m'],r['feet']['area_m2'],-abs(r['pitch_deg']),-abs(r['standing_shift_m']))
    eligible=[r for r in calibration if r['eligible']]
    chosen=max(eligible,key=rank_standing) if eligible else calibration[0]
    calibration.extend(standing_trial(chosen['pitch_deg'],s) for s in (-.04,-.08,-.12))
    eligible=[r for r in calibration if r['eligible']]
    chosen=max(eligible,key=rank_standing) if eligible else calibration[0]
    foot_pitch_deg=chosen['pitch_deg'];standing_shift_m=chosen['standing_shift_m']
'''

def calibrated_worker_source():
    s=phase_worker_source()
    s=repair.replace_once(s,'    def motion_packet(label,t):','    foot_pitch_deg=0.\\n    standing_shift_m=0.\\n    def motion_packet(label,t):'.replace('\\n','\n'))
    s=repair.replace_once(s,'root=Vector((0,.23*posterior,-.035+(seat_end_z+.035)*wave))',
        'root=Vector((0,.23*posterior+standing_shift_m*(1-wave),-.035+(seat_end_z+.035)*wave))')
    s=repair.replace_once(s,'want=pb.bone.matrix_local.copy();want.translation=pb.head',
        "want=Matrix.Rotation(math.radians(foot_pitch_deg),4,'X')@pb.bone.matrix_local;want.translation=pb.head")
    s=repair.replace_once(s,'    seat_end_z=-.32','    seat_end_z=-.32\n'+CALIBRATION)
    s=repair.replace_once(s,"        (out/('motion_'+label+'.json')).write_text",'''        q.update(calibration=calibration,calibration_chosen=chosen,calibration_eligible=bool(eligible))
        q['f5_verdict']='PASS' if q['f4_verdict']=='PASS' and eligible else 'HOLD'
        (out/('motion_'+label+'.json')).write_text''')
    compile(s,'P04F5 worker','exec');return s

class ChairPhaseTest(unittest.TestCase):
    def test_hull_negative_controls(self):
        ns={'math':math};exec(HULL_SOURCE,ns);h=ns['hull_metrics']
        self.assertIsNone(h([(0,0),(1,0),(2,0)],(.5,0))['min_signed_line_m'])
        self.assertIsNone(h([], (0,0))['min_signed_line_m'])
        self.assertAlmostEqual(h([(0,0),(1,0),(1,1),(0,1)],(.5,.5))['min_signed_line_m'],.5)
        self.assertAlmostEqual(h([(0,0),(1,0),(1,1),(0,1)],(2,2))['min_signed_line_m'],-1)
        # Exact regression: numpy comparisons used to leak int64 into JSON.
        import numpy as np
        m=h([(0,0),(1,0),(1,1),(0,1)],np.array([2.,2.]))
        self.assertIs(type(m['min_signed_line_m']),float)
        ns2={};exec(__import__('textwrap').dedent(PHASE_SOURCE),ns2)
        summary=ns2['phase_summary']([{'frame':1.,'phase_support':{'active':{'valid':True,'min_signed_line_m':np.float64(-.3)}}}])
        self.assertIs(type(summary['outside']),int)
        json.dumps(summary,allow_nan=False)
        phase_worker_source();calibrated_worker_source()

    def test_native_phase_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);worker=root/'worker.py';worker.write_text(calibrated_worker_source());out=root/'out'
            p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
            if p.returncode:print('TWO_PLAIN_RIG_P04F5_FAILURE '+(p.stdout+p.stderr)[-24000:],flush=True)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-24000:])
            q=json.loads((out/'motion_library.json').read_text())[0]
            self.assertEqual(q['samples'],145)
            self.assertEqual(q['f4_verdict'],'PASS' if q['verdict']=='PASS' and q['phase_proxy_verdict']=='PASS' and q['all_frame_coordinate_hash_mismatches']==0 else 'HOLD')
            self.assertEqual(hashlib.sha256((out/'motion_chair_sit.blend').read_bytes()).hexdigest(),q['native_sha256'])
            self.assertEqual(len(q['calibration']),10)
            self.assertEqual(q['f5_verdict'],'PASS' if q['f4_verdict']=='PASS' and q['calibration_eligible'] else 'HOLD')
            print('TWO_PLAIN_RIG_P04F5 '+json.dumps(q,separators=(',',':')),flush=True)
