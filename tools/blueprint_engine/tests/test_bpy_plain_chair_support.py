"""P04-F3: bounded support-aware chair motion trials, synthetic only."""
import hashlib,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_chair_corrective as f2
from . import test_bpy_plain_deformation_repair as repair

SCHEDULE='''
def support_schedule(wave):
    return wave**2, wave**6*(1-wave)**2/(.75**6*.25**2)
'''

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
        for lean in (-30,30):worker_source(lean)

    def test_native_support_trials(self):
        for lean in (-30,30):
            with self.subTest(lean=lean),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(lean));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-24000:])
                q=json.loads((out/'motion_library.json').read_text())[0]
                self.assertEqual(q['samples'],145);self.assertEqual(q['chair_parts'],6)
                self.assertEqual(q['lean_trial_deg'],lean)
                self.assertTrue(math.isfinite(q['min_support_margin_m']))
                self.assertEqual(q['f3_verdict'],'PASS' if q['verdict']=='PASS' and q['min_support_margin_m']>=0 else 'HOLD')
                self.assertEqual(hashlib.sha256((out/'motion_chair_sit.blend').read_bytes()).hexdigest(),q['native_sha256'])
                print('TWO_PLAIN_RIG_P04F3 '+json.dumps(q,separators=(',',':')),flush=True)
