"""Native two-bone IK/FK qualification on repaired A-prime.
Blender built-in IK, no addon or new source material. Disposable candidate.
"""
import hashlib
import json
import math
from pathlib import Path


def require(ok,msg):
    if not ok: raise RuntimeError(msg)


def qualify(baseline_path,output,weights):
    import bpy
    import numpy as np
    from mathutils import Vector,Quaternion
    from .hq_reference_benchmark import read_weights
    baseline_path=Path(baseline_path); output=Path(output)
    require(baseline_path.is_file() and not output.exists(),'paths')
    chains=[(kind+'.'+s,u+'.'+s,l+'.'+s) for s in ('L','R') for kind,u,l in (('arm','upper_arm','forearm'),('leg','thigh','shin'))]
    def objects(): return bpy.data.objects['HQ_Rig'],bpy.data.objects['HQ_Body']
    def update(): bpy.context.view_layer.update()
    def evaluated():
        update()
        r,o=objects(); dg=bpy.context.evaluated_depsgraph_get()
        re=r.evaluated_get(dg); ev=o.evaluated_get(dg); mesh=ev.to_mesh()
        try: p=np.asarray([tuple(ev.matrix_world@v.co) for v in mesh.vertices],dtype=np.float64)
        finally: ev.to_mesh_clear()
        require(p.shape==(13380,3) and np.isfinite(p).all(),'evaluated vertices')
        return re,p
    def constraint(r,key,lower): return r.pose.bones[lower].constraints['HQ_IK_'+key]
    def reset():
        r,_=objects()
        for key,u,l in chains:
            constraint(r,key,l).influence=0
        for pb in r.pose.bones:
            pb.rotation_mode='QUATERNION'; pb.rotation_quaternion=(1,0,0,0)
            pb.location=(0,0,0); pb.scale=(1,1,1)
        update()
    def empty(n,position):
        require(bpy.data.objects.get(n) is None,'control name collision')
        obj=bpy.data.objects.new(n,None); bpy.context.scene.collection.objects.link(obj)
        obj.empty_display_type='SPHERE'; obj.empty_display_size=.035; obj.location=position
        return obj
    r,o=objects()
    require(not any(pb.constraints for pb in r.pose.bones),'unexpected prior constraints')
    for key,u,l in chains:
        a,b=r.data.bones[u],r.data.bones[l]
        start,mid,tip=a.head_local,b.head_local,b.tail_local
        direction=(tip-start).normalized()
        normal=mid-start-direction*(mid-start).dot(direction)
        require(normal.length>1e-5,'straight chain')
        target=empty('HQ_Target_'+key,tip)
        pole=empty('HQ_Pole_'+key,mid+normal.normalized()*.3)
        c=r.pose.bones[l].constraints.new('IK'); c.name='HQ_IK_'+key
        c.target=target; c.pole_target=pole; c.chain_count=2
        c.use_tail=True; c.use_stretch=False; c.iterations=128; c.influence=0
        for n in (u,l): r.pose.bones[n].ik_stretch=0
    reset()
    rest_r,rest=evaluated()
    basis=np.asarray([tuple(v.co) for v in o.data.vertices],dtype=np.float64)
    require(float(np.max(np.linalg.norm(rest-basis,axis=1)))<1e-6,'neutral drift')
    edges=np.asarray([tuple(e.vertices) for e in o.data.edges]); fs=np.asarray([tuple(p.vertices) for p in o.data.polygons])
    triangles=np.concatenate([fs[:,[0,1,2]],fs[:,[0,2,3]]])
    def metrics(p):
        a,b,c=(p[triangles[:,i]] for i in range(3))
        return np.linalg.norm(np.cross(b-a,c-a),axis=1)/2,np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
    a0,e0=metrics(rest); require(a0.min()>1e-12 and e0.min()>1e-8,'rest degeneracy')
    def strain(p):
        a,e=metrics(p); ar=a/a0; er=e/e0
        return dict(area=int(np.count_nonzero((ar<.1)|(ar>4))),edge=int(np.count_nonzero((er<.25)|(er>3))),collapsed=int(np.count_nonzero(a<=1e-12)))
    def pose(key,u,l,upper,lower):
        r,_=objects(); reset()
        r.pose.bones[u].rotation_quaternion=Quaternion((0,0,1),math.radians(upper))
        r.pose.bones[l].rotation_quaternion=Quaternion((0,0,1),math.radians(lower))
        re,p=evaluated()
        a,b=re.pose.bones[u],re.pose.bones[l]
        start,mid,tip=a.head.copy(),b.head.copy(),b.tail.copy()
        direction=(tip-start).normalized(); normal=mid-start-direction*(mid-start).dot(direction)
        require(normal.length>1e-5,'degenerate FK target')
        bpy.data.objects['HQ_Target_'+key].location=tip
        bpy.data.objects['HQ_Pole_'+key].location=mid+normal.normalized()*.3
        return re,p,(start,mid,tip),{n:re.pose.bones[n].matrix.copy() for n in (u,l)}
    def endpoint_error(re,u,l,anchors):
        a,b=re.pose.bones[u],re.pose.bones[l]
        return max((a.head-anchors[0]).length,(b.head-anchors[1]).length,(b.tail-anchors[2]).length)
    def calibrate(key,u,l):
        r,_=objects(); _,p,anchors,mat=pose(key,u,l,0,30)
        c=constraint(r,key,l); c.influence=1
        # Calibrate the pole angle against the existing FK joint plane, not geometry guesses.
        def score(angle):
            c.pole_angle=(angle+math.pi)%(2*math.pi)-math.pi
            update(); re=r.evaluated_get(bpy.context.evaluated_depsgraph_get())
            return endpoint_error(re,u,l,anchors)
        step=math.tau/24
        best=min((score(k*step),k*step) for k in range(24))
        for _ in range(5):
            step/=4
            best=min((score(best[1]+k*step),best[1]+k*step) for k in range(-4,5))
        c.pole_angle=(best[1]+math.pi)%(2*math.pi)-math.pi
        c.influence=0; update()
        return float(best[0])
    calibration={key:calibrate(key,u,l) for key,u,l in chains}
    def check():
        r,o=objects(); reset()
        rr,err=read_weights(r,o); require(rr==weights,'weights changed')
        require([tuple(p.vertices) for p in o.data.polygons]==[tuple(x) for x in fs],'topology changed')
        report=[]; frames=[]
        for key,u,l in chains:
            for upper,lower in ((0,15),(0,30),(0,60),(15,30),(-15,45)):
                r,o=objects()
                _,fk,anchors,mat=pose(key,u,l,upper,lower)
                c=constraint(r,key,l); c.influence=1
                re,ik=evaluated()
                ep=endpoint_error(re,u,l,anchors)
                md=max((re.pose.bones[n].matrix.to_quaternion().rotation_difference(mat[n].to_quaternion()).angle for n in (u,l)))
                # Bake evaluated matrices back to FK, parent before child.
                baked={n:re.pose.bones[n].matrix.copy() for n in (u,l)}
                c.influence=0; update()
                for n in (u,l):
                    r.pose.bones[n].matrix=baked[n]; update()
                fr,back=evaluated()
                snap=float(np.max(np.linalg.norm(ik-fk,axis=1)))
                backerr=float(np.max(np.linalg.norm(back-ik,axis=1)))
                fk_s,ik_s=strain(fk),strain(ik)
                result=dict(chain=key,upper_deg=upper,lower_deg=lower,anchor_error_m=ep,rotation_difference_deg=math.degrees(min(md,abs(math.tau-md))),fk_to_ik_mesh_m=snap,ik_to_fk_mesh_m=backerr,fk_strain=fk_s,ik_strain=ik_s)
                result['pass']=bool(ep<.001 and snap<.001 and backerr<1e-5 and all(ik_s[k]<=fk_s[k] for k in fk_s))
                report.append(result); frames.append(ik)
        reset(); return report,frames
    rows,p=check()
    # Store native controls at neutral and exercise after reload.
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    sha=hashlib.sha256(output.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
    rows2,p2=check()
    replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(p,p2))
    require(replay<1e-6,'IK replay mismatch')
    count=sum(x['pass'] for x in rows2)
    q=dict(chains=4,controls=8,calibration_m=calibration,probes=len(rows2),passed=count,rows=rows2,replay_error_m=replay,native_sha256=sha,verdict='LIMITED_PASS' if count==len(rows2) else 'HOLD',scope='FK-derived isolated two-bone IK targets and matrix bake-back; not arbitrary target, planted foot, animation, collision or visual acceptance')
    print('TWO_HQ_NATIVE_IK '+json.dumps(q,allow_nan=False),flush=True)
    if count!=len(rows2): bpy.ops.wm.open_mainfile(filepath=str(baseline_path),load_ui=False)
