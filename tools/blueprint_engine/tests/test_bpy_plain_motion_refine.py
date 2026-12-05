"""P04-E2: isolated idle refinement and hip-flexion deformation candidates.
Preserve D3 walking and P04-E baseline; no seat, character art or native publication.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_motion_library as base
from . import test_bpy_plain_deformation_repair as repair

LABELS=['idle_refined','crouch_shallow','crouch_medium','sit_deep_corrective']
def worker_source():
    s=base.worker_source()
    replace=repair.replace_once
    s=replace(s,"if label=='idle':","if label=='idle_refined':")
    s=replace(s,"root=Vector((.004*math.sin(phase),.003*math.sin(phase),-.035+.003*math.cos(phase)))","root=Vector((.002*math.sin(phase),.0015*math.sin(phase),-.035+.002*math.cos(phase)))")
    s=replace(s,"[1.5*math.sin(phase),0,0]","[.6*math.sin(phase),0,0]")
    s=replace(s,"[1.2*math.cos(phase),0,0]","[.5*math.cos(phase),0,0]")
    s=replace(s,"root=Vector((0,.13*wave,-.065-.21*wave))",'''depth={'crouch_shallow':.10,'crouch_medium':.15,'sit_deep_corrective':.21}[label]
            root=Vector((0,.13*wave*(depth/.21),-.065-depth*wave))''')
    s=replace(s,"d['fk_deg']['upper_arm.'+side]=[(-8 if label=='ready' else 3)*wave,0,0]","d['fk_deg']['upper_arm.'+side]=[(.8 if label=='idle_refined' else 3)*wave,0,0]")
    s=replace(s,"d['fk_deg']['forearm.'+side]=[12*wave,0,0]","d['fk_deg']['forearm.'+side]=[(1.5 if label=='idle_refined' else 12)*wave,0,0]")
    s=replace(s,"    library=[]\n    for label,count in [('idle',25),('ready',25),('sit_prep',49)]:",'''    # Isolate a post-skin corrective-smooth experiment on pelvis/upper thighs.
    # This is a non-deforming modifier mask, not an extra skin-bone influence.
    # Recreate only in the deep candidate; earlier walking and shallow clips untouched.
    mask_name='P04E2_hip_corrective_mask'
    def configure_corrective(enabled):
        old=obj.modifiers.get('P04E2_hip_corrective')
        if old:obj.modifiers.remove(old)
        vg=obj.vertex_groups.get(mask_name)
        if vg:obj.vertex_groups.remove(vg)
        if not enabled:return
        vg=obj.vertex_groups.new(name=mask_name)
        def smoothstep(x):
            x=max(0.,min(1.,x));return x*x*(3-2*x)
        for v in obj.data.vertices:
            z=v.co.z;x=abs(v.co.x)
            amount=smoothstep((z-.48)/.24)*smoothstep((1.20-z)/.22)*smoothstep((.38-x)/.16)
            if amount>1e-6:vg.add([v.index],amount,'REPLACE')
        mod=obj.modifiers.new('P04E2_hip_corrective','CORRECTIVE_SMOOTH')
        mod.vertex_group=mask_name;mod.factor=.65;mod.iterations=12
        mod.use_only_smooth=False;mod.rest_source='ORCO'
        bpy.context.view_layer.update()
    library=[]
    for label,count in [('idle_refined',25),('crouch_shallow',49),('crouch_medium',49),('sit_deep_corrective',49)]:''')
    s=replace(s,"        poles={};states=[];original=[]","        configure_corrective(label=='sit_deep_corrective')\n        poles={};states=[];original=[]")
    s=replace(s,"        q['geometry_verdict']='PASS'",'''        q['hip_corrective']=obj.modifiers.get('P04E2_hip_corrective') is not None
        q['geometry_verdict']='PASS' ''')
    s=replace(s,"        q['verdict']='PASS' if all(q[k]=='PASS' for k in ('geometry_verdict','contact_verdict','continuity_verdict')) else 'HOLD'","        q['idle_amplitude_verdict']='PASS' if label!='idle_refined' or movement<.03 else 'HOLD'\n        q['verdict']='PASS' if all(q[k]=='PASS' for k in ('geometry_verdict','contact_verdict','continuity_verdict','idle_amplitude_verdict')) else 'HOLD'")
    compile(s,'P04E2 worker','exec');return s

class MotionRefineTest(unittest.TestCase):
    def test_native_refinement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source());out=root/'out'
            p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-24000:])
            rows=json.loads((out/'motion_library.json').read_text())
            self.assertEqual([q['label'] for q in rows],LABELS)
            for q in rows:
                self.assertEqual(q['samples'],2*q['frames']-1)
                self.assertIn(q['verdict'],('PASS','HOLD'))
                self.assertEqual(q['hip_corrective'],q['label']=='sit_deep_corrective')
                f=out/('motion_'+q['label']+'.blend')
                self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),q['native_sha256'])
                print('TWO_PLAIN_RIG_P04E2 '+json.dumps(q,separators=(',',':')),flush=True)
