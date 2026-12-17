"""P03-C: strict native import of the P03-B editor timeline (synthetic only).
Module CLI: python -m blueprint_engine.tests.test_bpy_pose_timeline_import INPUT.json NEW_OUT_DIR
Supports 24fps/25-frame clips with fixed IK/FK modes; rejects mode transitions.
"""
import copy,hashlib,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_pose_packets as p03

import zlib,base64
EDITOR_EXPORT=zlib.decompress(base64.b64decode(b'eNrtnV1vskgUx+/7KRqvC8+ceZ/9AJtsdq+82pc8MShDNVUxQJ/Npul338GntoIo0g6V1ONFU6bDGeb4B+bn30Ofbm5vR/lsblfR6JfbUfFvGm6W0WIdFIuVXS7W9huM7so+ySZ3HSjfbth1PEmyaGXLJrFterD/lR3+cb/f3j5tf5Z7vXSCu13LJs3Lhl2PI6OXvV5G3vVKH7NZdc8yGoFJPo+okOX+KibU0kjMIgMqEnFMYh4lhExtNIMESKKFsNPIEC2mXNqpMERJnWgzjbRSkdobbxub7sWmTGvKiKWcRIlJQArNp8C5cPupSCYQy4harqySUlKTWMMtU1Mjp24PyejoNfTz3qwe14uiTNtoZQub5d9ie59Zm+9PPEuLqFik60maxTYr+/7519/7HZKHidutnpksTYvX92P3IncnN/e2vldTYZc/Frm3cPnGCctbNCef3N9U13b24C3Y3Eaxv3kuox+L2dKGf3gL+bjZ2GwSZSuPMZM0s80R5XuzGK1jjwdYzBf3c4/x8vli7TV/aeFztqlPwbxqcNyDBsfeNTj2q8GxZw2O/Wpw7FeDY68a/FC0xnvnbO5WCnn9vre79DxVoo1WaVzecUa//j6qjjMqouzeFpPVwfG5YwiFvqu3HTSERlaavtcG2KRLeyQ8M4fRpKi3QQjVAfa2niuJXtr7U5P/rdvkgYgzZg8gTeX13mQ0DBc0pYOEXJ+Zj901wIcYgp7VEPQjh7EnOQSfrIfAlyAarx3l6nhSZNE6X/5cXNcPoTKxyoY7BEIVqbzYTX3on8O+DHmAQxxxCHGoBYdoCBQYJYwzIYzklCMfDYmPhLsSSS3c+2K4caeDd1zSoaaaUwWUKy7BID0hPXWip8CzRA9HYCEoEIpqJahgGhCuEK4Qrs6aPDFSAFegJRVKAmeHB0tASeXWT0ZQIyWTWjetto1bIIBbdwki3PINkL6+Kn0B41pQDUxxdy0X8qKCuTSehYToSjpUndFO5mILcdVEUNoR4hRCHEJcC8QxZLYhMZt/SAOCWIZY1g3L/HMYRfBC8ELwOhO8mlCLNixbgQqkqS9LUzWXqm9NXB6YgB4QkKi3MNERgt7WP0hBSEFnWllIRYN2sgCtLGSmgVtZ0LeXRYxCqEKoQqjqy81qmA8wsn+Wc6Qv9LJ6l8vwnCxosbJM/e+cVG+OvCvEMYQ4hLg2KyuUihlOmFGcUyJcAgOQSHJDIjkTKqNAcWYYKHdCyA+8RSfquMLqt58BcQ5xrhvO9SHUccMHG+bUh7xIdEh0SHTnMxQLiQRZGidKS800cydt0zfMGENw+6rg9vmquDCfQcgdeCkJQhtHI5SZ+vyC1gxsGY19rGTs7faIjIaMdoTRgrrTBgIBbUiAVvcxlPJOZ/WanHdLAPHsWvHMt0jHbYaw1khmSGZIZueRWZt50mAZKI1u29VCW6s5+6mCuTDPBYeGm6ycQW258GK4GYQ5hLk2mMOvSQ6L3fxXj1FEM0SzTmjmv3bsYxWMyF7IXlfFXi1lQwHWkl0hX7HeZTAAaqrWj/kpH6MUQQhBqKurhWA0aFNLv9tyOtvVOrjkIjohOnVztT6u0lZby+BzORCtEK36s7UMPhARba0utpb5qg9EbLC1FDttaxnfD0R840GEOYS5YzCnQsaV1kQZrjV3Zx+WkQ0O6CA0wnB3P1ZaMndxFe498s90XstzEOmuEOn60Om433pHpDqkuusuIwtkCJRRxoxxa1TpVlJHKobwH4tdCcldXiSXpjcaGmZAUAbKCCa5UvXptuaj0/8luylbnm/+ByWcxLs='))

HELPERS=r'''
def timeline_decode(raw, pose_decode):
    if len(raw)>262144:raise ValueError('timeline size')
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('duplicate field')
            out[k]=v
        return out
    d=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('nonfinite')))
    if type(d) is not dict or set(d)!={'schema','fps','end_frame','keys'} or d['schema']!='two.plain-timeline/1' or type(d['fps']) is not int or d['fps']!=24 or type(d['end_frame']) is not int or d['end_frame']!=25:raise ValueError('timeline header')
    rows=d['keys']
    if type(rows) is not list or not 1<=len(rows)<=25:raise ValueError('key count')
    last=0;prev=None
    for row in rows:
        if type(row) is not dict or set(row)!={'frame','pose'} or type(row['frame']) is not int or not last<row['frame']<=25:raise ValueError('key order')
        p=pose_decode(json.dumps(row['pose'],allow_nan=False).encode())
        if prev:
            if any(prev['chains'][k]['mode']!=p['chains'][k]['mode'] for k in p['chains']):raise ValueError('mode transition unsupported')
            if any(abs(a-b)>180 for n,v in p['fk_deg'].items() for a,b in zip(v,prev['fk_deg'][n])):raise ValueError('ambiguous angular interpolation')
        prev=p;last=row['frame']
    return d

def timeline_sample(d,frame,pose_decode):
    rows=d['keys']
    if frame<=rows[0]['frame']:return copy.deepcopy(rows[0]['pose'])
    if frame>=rows[-1]['frame']:return copy.deepcopy(rows[-1]['pose'])
    for a,b in zip(rows,rows[1:]):
        if a['frame']<=frame<=b['frame']:break
    t=(frame-a['frame'])/(b['frame']-a['frame']);p=copy.deepcopy(a['pose']);q=b['pose']
    mix=lambda x,y:[v+(w-v)*t for v,w in zip(x,y)]
    p['root_translation_m']=mix(p['root_translation_m'],q['root_translation_m'])
    for n in p['fk_deg']:p['fk_deg'][n]=mix(p['fk_deg'][n],q['fk_deg'][n])
    for k in p['chains']:
        for field in ('target_m','pole_m'):p['chains'][k][field]=mix(p['chains'][k][field],q['chains'][k][field])
    return pose_decode(json.dumps(p,allow_nan=False).encode())
'''
exec(HELPERS)

EXTRA=r'''
    # Fresh isolated scene produced by the pinned predecessor. Import input bytes,
    # validate every integer-frame pose before creating the imported clip action.
    import copy
    results=[]
    def clear_actions():
        if rig.animation_data:rig.animation_data.action=None
        for key in CHAINS:
            for prefix in ('Target.','Pole.'):
                o=bpy.data.objects[prefix+key]
                if o.animation_data:o.animation_data.action=None
    for label,raw in TIMELINES:
        d=timeline_decode(raw,decode)
        clear_actions();scene.frame_set(1)
        samples=[];records=[];targets=[];errors=[]
        for frame in range(1,26):
            pose=timeline_sample(d,frame,decode)
            vs,err=apply_packet(encode(pose))
            samples.append(vs);records.append(read_controls());errors+=err
            targets.append({k:Vector(c['target_m'])+Vector(pose['root_translation_m']) for k,c in pose['chains'].items() if c['mode']=='IK'})
        # Use baked integer samples, not interpolating pole angles between sparse keys.
        for frame,state in enumerate(records,1):
            restore_controls(state)
            rig.keyframe_insert(data_path='location',frame=frame)
            for pb in rig.pose.bones:pb.keyframe_insert(data_path='rotation_euler',frame=frame)
            for key,(u,l,t,p) in CHAINS.items():
                rig.keyframe_insert(data_path='["IK_'+key.replace('.','_')+'"]',frame=frame)
                rig.pose.bones[l].constraints[0].keyframe_insert(data_path='pole_angle',frame=frame)
                for prefix in ('Target.','Pole.'):
                    bpy.data.objects[prefix+key].keyframe_insert(data_path='location',frame=frame)
        def linear(action):
            for layer in action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for f in bag.fcurves:
                            for k in f.keyframe_points:k.interpolation='CONSTANT' if f.data_path.startswith('["IK_') else 'LINEAR'
        linear(rig.animation_data.action)
        for key in CHAINS:
            for prefix in ('Target.','Pole.'):linear(bpy.data.objects[prefix+key].animation_data.action)
        scene.frame_start=1;scene.frame_end=25;scene.render.fps=24
        def capture_import():
            meshes=[];errs=[]
            for frame in range(1,26):
                scene.frame_set(frame);rr,vs=evaluated();meshes.append(vs)
                for key,world in targets[frame-1].items():
                    u,l,t,p=CHAINS[key];pb=rr.pose.bones[l]
                    assert pb.constraints[0].influence>.999999
                    errs.append((rr.matrix_world@pb.tail-world).length)
            return meshes,errs
        baked,bake_err=capture_import()
        mesh_error=max((a-b).length for aa,bb in zip(samples,baked) for a,b in zip(aa,bb))
        assert mesh_error<.0001,(label,mesh_error)
        assert max(errors+bake_err,default=0)<.005
        path=out/(label+'.blend');bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
        scene=bpy.context.scene;rig=bpy.data.objects['PlainRig'];obj=bpy.data.objects['PlainBody']
        reopened,reopen_err=capture_import()
        delta=max((a-b).length for aa,bb in zip(baked,reopened) for a,b in zip(aa,bb))
        assert delta<1e-5,(label,delta)
        loop=max((a-b).length for a,b in zip(baked[0],baked[-1]))
        results.append(dict(label=label,input_sha256=hashlib.sha256(raw).hexdigest(),input_keys=len(d['keys']),frames=25,vertex_samples=25*len(baked[0]),max_bake_mesh_m=mesh_error,max_ik_m=max(errors+bake_err+reopen_err,default=0),ik_checks=len(bake_err),loop_mesh_m=loop,reopen_m=delta,native_bytes=path.stat().st_size,native_sha256=sha))
    report=dict(status='PASS',scope='fixed-mode 25-frame timeline import; integer-frame bake; no subframe, arbitrary mode transition, sole contact or walk qualification',clips=results)
    (out/'p03c.json').write_text(json.dumps(report,sort_keys=True))
    print('TWO_PLAIN_RIG_P03C '+json.dumps(report,separators=(',',':')),flush=True)
'''

def worker_source(inputs):
    s=p03.worker_source();anchor="\nif __name__=='__main__':build(sys.argv[1])"
    assert s.count(anchor)==1
    s='import copy,json\n'+HELPERS+'\nTIMELINES='+repr(inputs)+'\n'+s.replace(anchor,'\n'+EXTRA+anchor)
    compile(s,'P03C generated worker','exec');return s

def pose_namespace():
    ns={'__name__':'packet'};exec(p03.PACKET_SOURCE,ns);return ns

def test_inputs():
    ns=pose_namespace();d=timeline_decode(EDITOR_EXPORT,ns['decode'])
    assert hashlib.sha256(EDITOR_EXPORT).hexdigest()=='f3b23135f60bc964cffcbdb7a5b48b7aa817d436f47870cf4e020565b110b4d6'
    a=ns['neutral']();b=copy.deepcopy(a);b['fk_deg']['spine']=[12,0,0];b['fk_deg']['head']=[0,15,0];b['root_translation_m']=[.05,0,0]
    other={'schema':'two.plain-timeline/1','fps':24,'end_frame':25,'keys':[{'frame':3,'pose':a},{'frame':14,'pose':b},{'frame':22,'pose':a}]}
    return [('editor_weight_shift',EDITOR_EXPORT),('sparse_fk',json.dumps(other,allow_nan=False).encode())]

class PoseTimelineImportTest(unittest.TestCase):
    def test_strict_timeline(self):
        ns=pose_namespace();decode=ns['decode'];raw=test_inputs()[0][1];d=timeline_decode(raw,decode)
        for frame in range(1,26):timeline_sample(d,frame,decode)
        edits=[lambda x:x.update(fps=True),lambda x:x.update(end_frame=26),lambda x:x.update(keys=[]),lambda x:x['keys'][1].update(frame=1),lambda x:x['keys'][0].update(frame=True),lambda x:x['keys'][0]['pose']['source'].update(p01_sha256='0'*64),lambda x:x['keys'][1]['pose']['chains']['leg.L'].update(mode='FK'),lambda x:x['keys'][0]['pose']['fk_deg'].update(head=[90,0,0])]
        for edit in edits:
            bad=copy.deepcopy(d);edit(bad)
            with self.assertRaises(ValueError):timeline_decode(json.dumps(bad).encode(),decode)
        for bad in (b'{"fps":24,"fps":24}',b'{"fps":NaN}',b' '*262145):
            with self.assertRaises(ValueError):timeline_decode(bad,decode)
    def test_native_editor_export(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);worker=root/'worker.py';worker.write_text(worker_source(test_inputs()))
            out=root/'out';p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-16000:]);q=json.loads((out/'p03c.json').read_text());self.assertEqual(q['status'],'PASS');self.assertEqual(len(q['clips']),2)
            self.assertEqual(q['clips'][0]['input_sha256'],hashlib.sha256(EDITOR_EXPORT).hexdigest());print('TWO_PLAIN_RIG_P03C '+json.dumps(q,separators=(',',':')),flush=True)

if __name__=='__main__':
    if len(sys.argv)==3:
        raw=Path(sys.argv[1]).read_bytes();ns=pose_namespace();timeline_decode(raw,ns['decode'])
        out=Path(sys.argv[2]).resolve()
        if out.exists():raise ValueError('output must be new')
        with tempfile.TemporaryDirectory() as temp:
            worker=Path(temp)/'worker.py';worker.write_text(worker_source([('imported_timeline',raw)]))
            subprocess.run([sys.executable,'-I',str(worker),str(out)],check=True,timeout=480)
    else:unittest.main()
