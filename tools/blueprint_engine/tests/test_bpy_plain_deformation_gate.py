"""P04-D3: qualify the exact combined repair across all walk profiles.

Public-safe synthetic fixture only. All integer and half-frame mesh checks.
No native output publication or workflow changes.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_deformation_repair as repair

BASE_SHA='9b4fdb48021c0c39f6356b84e869facb111fc2cd10ed6ade18ad458ad9e01a60'
PROFILES={'slow':(.32,), 'normal':(.42,), 'fast':(.56,), 'transition':(.32,.42,.56)}

def worker_source(profile):
    assert hashlib.sha256(Path(repair.__file__).read_bytes()).hexdigest()==BASE_SHA
    s=repair.worker_source(profile,True,True)
    old="""    times=[float(i) for i in range(1,STEPS+2,2)]
    if STEPS>24 or STRIDE>.5:times += [i+.5 for i in range(1,STEPS+1,2)]"""
    new="""    # Full integer/half-frame coverage for every profile.
    times=[1+i*.5 for i in range(2*STEPS+1)]
    assert len(times)==2*STEPS+1"""
    s=repair.replace_once(s,old,new)
    # Report native geometry and weights independently after reload.
    s=repair.replace_once(s,"    summary.update(rest_change_m=",'''    counts=[len(v.groups) for v in obj.data.vertices]
    weight_error=max(abs(sum(g.weight for g in v.groups)-1.) for v in obj.data.vertices)
    assert min(counts)>=1 and max(counts)<=4 and weight_error<1e-6
    assert all(math.isfinite(g.weight) and g.weight>0 for v in obj.data.vertices for g in v.groups)
    summary.update(vertex_count=len(counts),max_influences=max(counts),blended_vertices=sum(c>1 for c in counts),max_weight_sum_error=weight_error)
    summary.update(rest_change_m=''')
    compile(s,'P04D3 full deformation gate','exec')
    return s

class PlainDeformationGateTest(unittest.TestCase):
    def test_repaired_profiles(self):
        for label,profile in PROFILES.items():
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(profile));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-22000:])
                a=json.loads((out/'deformation_audit.json').read_text())['summary']
                c=json.loads((out/'p04c.json').read_text())
                self.assertEqual(a['samples'],48*len(profile)+1)
                self.assertEqual(a['vertex_count'],16898)
                self.assertEqual(a['triangles'],33792)
                self.assertTrue(a['repair_geometry'] and a['repair_weights'])
                # Evaluate all native contacts with the original gates intact.
                self.assertEqual(c['status'],'PASS')
                native=out/'plain_walk_P04C.blend'
                self.assertEqual(hashlib.sha256(native.read_bytes()).hexdigest(),c['native_sha256'])
                self.assertEqual(native.stat().st_size,c['native_bytes'])
                # Always emit the actual evidence before the hard geometry gate.
                report=dict(label=label,geometry=a,contact={k:c[k] for k in ('frames','half_frames','support_pairs','ankle_checks','toe_checks','max_sole_slip_m','pivot_horizontal_m','max_floor_penetration_m','half_penetration_m','half_stance_height_m','max_ankle_error_m','loop_local_mesh_m','reopen_m','native_bytes','native_sha256')})
                print('TWO_PLAIN_RIG_P04D3 '+json.dumps(report,separators=(',',':')),flush=True)
                self.assertEqual(a['geometry_verdict'],'PASS',report)
                self.assertEqual(a['baseline_pairs']+a['max_pairs']+a['max_strict_pairs']+a['area_warn']+a['edge_warn']+a['collapsed'],0,report)
                self.assertLess(c['half_penetration_m'],.008)
                self.assertLess(c['max_sole_slip_m'],.005)
                self.assertLess(c['reopen_m'],1e-5)
