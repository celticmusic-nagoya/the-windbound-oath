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
        snap_neutral_controls()
    def control_positions(re,key,u,l):
        a,b=re.pose.bones[u],re.pose.bones[l]
        start,mid,tip=a.head.copy(),b.head.copy(),b.tail.copy()
        axis=(tip-start).normalized()
        normal=mid-start-axis*(mid-start).dot(axis)
        require(normal.length>1e-5,'degenerate control plane '+key)
        return re.matrix_world@tip,re.matrix_world@(mid+normal.normalized()*.3)
    def snap_neutral_controls():
        r,_=objects()
        update()
        re=r.evaluated_get(bpy.context.evaluated_depsgraph_get())
        positions=[(key,*control_positions(re,key,u,l)) for key,u,l in chains]
        for key,target,pole in positions:
            bpy.data.objects['HQ_Target_'+key].location=target
            bpy.data.objects['HQ_Pole_'+key].location=pole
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
        bpy.data.objects['HQ_Target_'+key].location=re.matrix_world@tip
        bpy.data.objects['HQ_Pole_'+key].location=re.matrix_world@(mid+normal.normalized()*.3)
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
    def neutral_probe():
        # Read existing controls before any regeneration. All four IK chains
        # must be disabled and body at rest. Enable stored controls together.
        r,o=objects(); re,before=evaluated()
        neutral=float(np.max(np.linalg.norm(before-rest,axis=1)))
        require(neutral<1e-6,'stored body not neutral')
        expected=[]; anchor_error=0.; positions=[]
        for key,u,l in chains:
            c=constraint(r,key,l)
            require(c.influence==0 and c.target is not None and c.pole_target is not None,'stored control state')
            t,p=control_positions(re,key,u,l)
            actual_t=c.target.matrix_world.translation.copy()
            actual_p=c.pole_target.matrix_world.translation.copy()
            anchor_error=max(anchor_error,(actual_t-t).length,(actual_p-p).length)
            positions.append((actual_t,actual_p))
            a,b=re.pose.bones[u],re.pose.bones[l]
            expected.append((key,u,l,(a.head.copy(),b.head.copy(),b.tail.copy())))
        require(anchor_error<1e-6,'stored target/pole mismatch')
        for key,u,l in chains: constraint(r,key,l).influence=1
        re,enabled=evaluated()
        joint=max(endpoint_error(re,u,l,anchors) for key,u,l,anchors in expected)
        delta=float(np.max(np.linalg.norm(enabled-before,axis=1)))
        stats=strain(enabled)
        for (key,u,l),(t,p) in zip(chains,positions):
            c=constraint(r,key,l)
            require((c.target.matrix_world.translation-t).length<1e-6 and (c.pole_target.matrix_world.translation-p).length<1e-6,'controls moved during enable')
            c.influence=0
        _,disabled=evaluated()
        recovery=float(np.max(np.linalg.norm(disabled-before,axis=1)))
        return dict(control_error_m=anchor_error,neutral_error_m=neutral,simultaneous_anchor_error_m=joint,enable_mesh_jump_m=delta,disable_mesh_error_m=recovery,strain=stats,passed=bool(joint<.001 and delta<.001 and recovery<1e-6 and not any(stats.values())))
    def displaced_probe():
        # Targets set geometrically from rest, not from an FK solution.
        # Pull in toward the shoulder/hip and add lateral offset within reach.
        out=[]; frames=[]
        for inward,lateral,simultaneous in ((.015,.005,False),(.03,.01,True),(.06,-.015,True)):
            sets=[chains] if simultaneous else [[ch] for ch in chains]
            for selected in sets:
                reset(); r,_=objects(); re,_=evaluated()
                expected=[]
                for key,u,l in selected:
                    a,b=re.pose.bones[u],re.pose.bones[l]
                    start=re.matrix_world@a.head; mid=re.matrix_world@b.head; tip=re.matrix_world@b.tail
                    axis=(tip-start).normalized()
                    bend=mid-start-axis*(mid-start).dot(axis); require(bend.length>1e-5,'target plane')
                    side=axis.cross(bend).normalized()
                    target=tip-inward*axis+lateral*side
                    lengths=(a.length,b.length)
                    distance=(target-start).length
                    require(abs(lengths[0]-lengths[1])<distance<sum(lengths)-1e-5,'unreachable selected target')
                    c=constraint(r,key,l)
                    c.target.location=target
                    c.pole_target.location=mid+bend.normalized()*.3
                    expected.append((key,u,l,target,tuple(lengths)))
                for key,u,l in selected: constraint(r,key,l).influence=1
                re,p=evaluated()
                target_error=max((re.matrix_world@re.pose.bones[l].tail-t).length for key,u,l,t,lengths in expected)
                length_error=max(abs((re.pose.bones[n].tail-re.pose.bones[n].head).length-ll) for key,u,l,t,lengths in expected for n,ll in zip((u,l),lengths))
                displacement=float(np.max(np.linalg.norm(p-rest,axis=1)))
                s=strain(p)
                out.append(dict(chains=[x[0] for x in selected],inward_m=inward,lateral_m=lateral,target_error_m=target_error,length_error_m=length_error,mesh_move_m=displacement,strain=s,technical_pass=bool(target_error<.001 and length_error<1e-5 and displacement>.001 and s['collapsed']==0)))
                frames.append(p)
        reset()
        return out,frames
    rows,p=check()
    displaced,displaced_frames=displaced_probe()
    neutral_before=neutral_probe()
    # Store native controls at neutral and exercise immediately after reload.
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    sha=hashlib.sha256(output.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
    neutral_after=neutral_probe()
    rows2,p2=check()
    displaced2,displaced_frames2=displaced_probe()
    displaced_replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(displaced_frames,displaced_frames2))
    require(displaced_replay<1e-6,'displaced replay mismatch')
    replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(p,p2))
    require(replay<1e-6,'IK replay mismatch')
    count=sum(x['pass'] for x in rows2)
    displaced_pass=sum(x['technical_pass'] for x in displaced2)
    qualified=(count==len(rows2) and all(x['pass'] for x in rows) and neutral_before['passed'] and neutral_after['passed'] and displaced_pass==len(displaced2) and all(x['technical_pass'] for x in displaced))
    q=dict(chains=4,controls=8,calibration_m=calibration,probes=len(rows2),passed=count,rows=rows2,replay_error_m=replay,neutral_before=neutral_before,neutral_after=neutral_after,displaced_probes=displaced2,displaced_passed=displaced_pass,displaced_replay_error_m=displaced_replay,native_sha256=sha,verdict='LIMITED_PASS' if qualified else 'HOLD',scope='neutral immediate simultaneous enable, FK-derived snap/bakeback, bounded displaced targets; not general reach, root/contact, animation, collision or visual acceptance')
    print('TWO_HQ_NATIVE_IK '+json.dumps(q,allow_nan=False),flush=True)
    if not qualified: bpy.ops.wm.open_mainfile(filepath=str(baseline_path),load_ui=False)
