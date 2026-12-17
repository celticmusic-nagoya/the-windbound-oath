"""P04-F2: repaired chair interaction, native corrective and support diagnostics.
Same synthetic R01 chair dimensions, no protected data or binary publication.
Two isolated posterior offsets; original F1 and E2 evidence stays immutable.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_chair_contact as chair
from . import test_bpy_plain_motion_refine as refine
from . import test_bpy_plain_deformation_repair as repair

def git_blob(path):
    b=Path(path).read_bytes()
    return hashlib.sha1(('blob %d'%len(b)).encode()+b'\x00'+b).hexdigest()

DIAGNOSTICS=r'''
    def support_review(world,rr):
        # Uniform-density volume centroid is a geometric proxy, NOT human COM.
        # Convex hull of measured near-contact skin points, not force/pressure.
        v=np.asarray([tuple(p) for p in world],dtype=float);tv=v[tr]
        origin=v.mean(axis=0);a,b,c=(tv[:,i]-origin for i in range(3))
        vol6=np.einsum('ij,ij->i',a,np.cross(b,c));total=float(vol6.sum())
        assert abs(total)>1e-6 and np.isfinite(total)
        center=origin+((a+b+c)*vol6[:,None]).sum(axis=0)/(4*total)
        ids=set()
        for side in ('L','R'):
            ids.update(i for i in foot_ids[side] if abs(v[i,2]-ground)<.003)
        lo,hi=bounds['Seat']
        seat_ids=[i for i in np.flatnonzero(np.all((v[:,:2]>=lo[:2]+.002)&(v[:,:2]<=hi[:2]-.002),axis=1)&(np.abs(v[:,2]-hi[2])<=.003)) if names[i] in ('pelvis','thigh.L','thigh.R')]
        ids.update(seat_ids)
        pts=sorted(set((float(v[i,0]),float(v[i,1])) for i in ids))
        def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
        def half(seq):
            h=[]
            for p in seq:
                while len(h)>=2 and cross(h[-2],h[-1],p)<=0:h.pop()
                h.append(p)
            return h
        hull=half(pts)[:-1]+half(reversed(pts))[:-1]
        margin=-1.
        if len(hull)>=3:
            margin=min(cross(a,b,center[:2])/math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(hull,hull[1:]+hull[:1]))
        knee={}
        for side in ('L','R'):
            upper=rr.pose.bones['thigh.'+side];lower=rr.pose.bones['shin.'+side]
            knee[side]=math.degrees((upper.tail-upper.head).angle(lower.tail-lower.head))
        return dict(volume_m3=abs(total)/6,centroid_m=center.tolist(),support_margin_m=float(margin),hull_points=len(hull),knee_flex_deg=knee)
'''
def worker_source(offset):
    assert git_blob(chair.__file__)=='4b791609d8335c7cab2abf90f94865c2761ed45f'
    assert git_blob(refine.__file__)=='0f37c6958906deb94e4fecdc06cab8edf7869af3'
    s=chair.worker_source();e=refine.worker_source()
    # Reuse exact native corrective modifier that passed the 21cm E2 trial.
    a=e.index("    mask_name='P04E2_hip_corrective_mask'")
    b=e.index('    library=[]',a)
    corrective=e[a:b]
    marker='    # Actual editable chair meshes; synthetic, fixed dimensions in meters.'
    s=repair.replace_once(s,marker,corrective+"    configure_corrective(True)\n"+marker)
    s=repair.replace_once(s,'root=Vector((0,.27*wave,-.035+(seat_end_z+.035)*wave))',
                          'root=Vector((0,'+repr(offset)+'*wave,-.035+(seat_end_z+.035)*wave))')
    s=repair.replace_once(s,'    seat_end_z=-.32',DIAGNOSTICS+'    seat_end_z=-.32')
    s=repair.replace_once(s,"            row['chair']=chair_review(world)","            row['chair']=chair_review(world)\n            row['support']=support_review(world,rr)\n            row['strict_regions']=dict(Counter(pair_label(p) for p in strict_hits(vs,hits)))")
    s=repair.replace_once(s,"        q['chair_verdict']='PASS'",'''        q.update(hip_corrective=obj.modifiers.get('P04E2_hip_corrective') is not None,posterior_offset_m=POSTERIOR_OFFSET,seat_dwell_support_margin_m=min(r['support']['support_margin_m'] for r in allrows if .4<=(r['frame']-1)/(count-1)<=.6),min_support_margin_m=min(r['support']['support_margin_m'] for r in allrows),max_knee_flex_deg=max(a for r in allrows for a in r['support']['knee_flex_deg'].values()),worst_strict_regions=max(allrows,key=lambda r:r['strict'])['strict_regions'])
        q['chair_verdict']='PASS' ''')
    s='POSTERIOR_OFFSET='+repr(offset)+'\n'+s
    compile(s,'P04F2 worker','exec');return s

class ChairCorrectiveTest(unittest.TestCase):
    def test_native_corrected_chair(self):
        for offset in (.27,.23):
            with self.subTest(offset=offset),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(offset));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-24000:])
                q=json.loads((out/'motion_library.json').read_text())[0]
                self.assertEqual(q['samples'],145);self.assertEqual(q['chair_parts'],6)
                self.assertTrue(q['hip_corrective'])
                self.assertEqual(q['posterior_offset_m'],offset)
                self.assertIn(q['verdict'],('PASS','HOLD'))
                self.assertEqual(hashlib.sha256((out/'motion_chair_sit.blend').read_bytes()).hexdigest(),q['native_sha256'])
                print('TWO_PLAIN_RIG_P04F2 '+json.dumps(q,separators=(',',':')),flush=True)
