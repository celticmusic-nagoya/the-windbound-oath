"""Angle-driven joint-local corrective candidate, original Blender API glue.
Reuse validated A-prime and native Corrective Smooth; no external code/assets.
Baseline retained; all files ephemeral; no private geometry in logs.
"""
import hashlib
import json
import math
from pathlib import Path

def require(ok,reason):
    if not ok: raise RuntimeError(reason)

def strength(angle,moderate):
    # Cosine ramps have zero first derivative at activation boundaries.
    t=min(max((angle-(60 if moderate else 30))/(30 if moderate else 60),0),1)
    return (.3 if moderate else .425)*(1-math.cos((math.pi if moderate else 2*math.pi)*t))

def expression(moderate):
    # Blender simple driver expression, radians of signed local Z rotation.
    if moderate: return '0.3*(1-cos(pi*min(max((a-pi/3)/(pi/6),0),1)))'
    return '0.425*(1-cos(2*pi*min(max((a-pi/6)/(pi/3),0),1)))'

def qualify(baseline_path,output,weights):
    import bpy
    import numpy as np
    from mathutils import Quaternion,Vector
    from .hq_reference_benchmark import read_weights
    baseline_path=Path(baseline_path); output=Path(output)
    require(baseline_path.is_file() and not output.exists(),'candidate paths')
    def objects(): return bpy.data.objects['HQ_Rig'],bpy.data.objects['HQ_Body']
    r,o=objects()
    base=np.asarray([tuple(v.co) for v in o.data.vertices],dtype=np.float64)
    edges=np.asarray([tuple(e.vertices) for e in o.data.edges])
    fs=np.asarray([tuple(p.vertices) for p in o.data.polygons])
    triangles=np.concatenate([fs[:,[0,1,2]],fs[:,[0,2,3]]])
    pairs=[(kind+'.'+s,upper+'.'+s,lower+'.'+s,radius) for s in ('L','R') for kind,upper,lower,radius in (('elbow','upper_arm','forearm',.095),('knee','thigh','shin',.12))]
    masks={}; specs=[]
    for key,upper,lower,radius in pairs:
        center=np.asarray(r.data.bones[lower].head_local,dtype=np.float64)
        t=np.clip(1-np.linalg.norm(base-center,axis=1)/radius,0,1)
        pair=np.asarray([sum(w for n,w in row if n in (upper,lower)) for row in weights])
        amount=t*t*(3-2*t)*np.clip((pair-.5)*2,0,1)
        name='HQ_AngleMask_'+key
        require(np.any(amount>0) and np.any(amount==0),'empty or global mask')
        masks[name]=amount
        specs.append((key,lower,name,False,12))
        if key.startswith('knee'): specs.append((key,lower,name,True,8))
    require(np.max(sum((a>0).astype(int) for a in masks.values()))==1,'joint mask overlap')
    def reset(r):
        for b in r.pose.bones:
            b.rotation_mode='QUATERNION'; b.rotation_quaternion=(1,0,0,0)
    def evaluated(o):
        bpy.context.view_layer.update()
        ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m=ev.to_mesh()
        try: return np.asarray([tuple(ev.matrix_world@v.co) for v in m.vertices],dtype=np.float64),ev
        finally: ev.to_mesh_clear()
    def metrics(p):
        a,b,c=(p[triangles[:,i]] for i in range(3))
        return np.linalg.norm(np.cross(b-a,c-a),axis=1)/2,np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
    # 18 angles per joint plus 8 combined samples, 8 isolated upper-joint probes.
    poses=[(key+':'+str(deg),{lower:deg},{}) for key,upper,lower,radius in pairs for deg in range(5,91,5)]
    for deg in (30,45,60,75,90):
        poses.append(('bilateral:'+str(deg),{lower:deg for _,_,lower,_ in pairs},{}))
    for deg in (30,60,90):
        poses.append(('diagonal:'+str(deg),{'forearm.L':deg,'shin.R':deg},{}))
    for s,sign in (('L',1),('R',-1)):
        for angle in (30,60):
            poses.append(('shoulder.'+s+':'+str(angle),{}, {'upper_arm.'+s:((0,-sign,0),angle)}))
            poses.append(('hip.'+s+':'+str(angle),{}, {'thigh.'+s:((-1,0,0),angle)}))
    # Actual distal finger FK is a separate check, not a hand-grip certification.
    for s in ('L','R'):
        for angle in (15,30):
            poses.append(('finger.'+s+':'+str(angle),{'finger.2.3.'+s:angle},{}))
    require(len(poses)==92,'pose inventory')
    def capture(with_driver):
        r,o=objects(); reset(r); rest,_=evaluated(o)
        rr,err=read_weights(r,o,aux=tuple(masks) if with_driver else ())
        require(rr==weights,'skin weights changed')
        require(rest.shape==base.shape and np.isfinite(rest).all(),'rest inventory')
        require([tuple(p.vertices) for p in o.data.polygons]==fs.tolist() or [tuple(p.vertices) for p in o.data.polygons]==[tuple(x) for x in fs],'topology')
        neutral=float(np.max(np.linalg.norm(rest-base,axis=1))); require(neutral<1e-6,'neutral error')
        ar0,ed0=metrics(rest); require(ar0.min()>1e-12 and ed0.min()>1e-8,'degenerate rest')
        all_rows=[]; frames=[]; driver_err=0.
        for label,lower,upper in poses:
            reset(r)
            for n,deg in lower.items():
                r.pose.bones[n].rotation_quaternion=Quaternion((0,0,1),math.radians(deg))
            for n,(axis,deg) in upper.items():
                pb=r.pose.bones[n]; local=pb.bone.matrix_local.to_3x3().transposed()@Vector(axis)
                pb.rotation_quaternion=Quaternion(local.normalized(),math.radians(deg))
            p,ev=evaluated(o); require(np.isfinite(p).all(),'nonfinite pose')
            if with_driver:
                for key,bone,mask,moderate,iterations in specs:
                    mod=ev.modifiers['HQ_Angle_'+key+('_moderate' if moderate else '_strong')]
                    driver_err=max(driver_err,abs(float(mod.factor)-strength(lower.get(bone,0),moderate)))
                require(driver_err<1e-5,'driver angle mismatch')
            ar,ed=metrics(p); a=ar/ar0; e=ed/ed0
            move=np.linalg.norm(p-rest,axis=1)
            require(float(move.max())>1e-4,'no pose movement')
            row=dict(pose=label,area=int(np.count_nonzero((a<.1)|(a>4))),edge=int(np.count_nonzero((e<.25)|(e>3))),collapsed=int(np.count_nonzero(ar<=1e-12)),min_area=float(a.min()),max_area=float(a.max()),min_edge=float(e.min()),max_edge=float(e.max()))
            if label.startswith('finger.'):
                bone=next(iter(lower)); affected=np.asarray([any(n==bone and w>0 for n,w in row) for row in weights])
                require(affected.any(),'finger missing weights')
                row['finger_max_move_m']=float(move[affected].max())
                row['unweighted_drift_m']=float(move[~affected].max())
                require(row['finger_max_move_m']>1e-4 and row['unweighted_drift_m']<1e-6,'finger leakage')
            all_rows.append(row); frames.append(p)
        reset(r); evaluated(o)
        return all_rows,frames,driver_err,neutral
    prior,prior_p,_,prior_n=capture(False)
    # Native pose-bone transform drivers, stored in candidate .blend.
    for name,amount in masks.items():
        require(o.vertex_groups.get(name) is None,'mask exists')
        group=o.vertex_groups.new(name=name)
        for i in np.flatnonzero(amount>0): group.add([int(i)],float(amount[i]),'REPLACE')
    for key,bone,mask,moderate,iterations in specs:
        mod=o.modifiers.new('HQ_Angle_'+key+('_moderate' if moderate else '_strong'),'CORRECTIVE_SMOOTH')
        mod.vertex_group=mask; mod.rest_source='ORCO'; mod.smooth_type='LENGTH_WEIGHTED'; mod.iterations=iterations; mod.factor=0
        fc=mod.driver_add('factor'); d=fc.driver; d.type='SCRIPTED'
        var=d.variables.new(); var.name='a'; var.type='TRANSFORMS'
        target=var.targets[0]; target.id=r; target.bone_target=bone
        target.transform_type='ROT_Z'; target.transform_space='LOCAL_SPACE'; target.rotation_mode='XYZ'
        d.expression=expression(moderate)
    after,after_p,driver_err,neutral=capture(True)
    def assess(before,poses_before,after,poses_after):
        regress=[]; worse=[]; max_delta=0.; outside=0.; max_step=0.
        for i,(a,b) in enumerate(zip(before,after)):
            require(a['pose']==b['pose'],'pose mismatch')
            if any(b[k]>a[k] for k in ('area','edge','collapsed')): regress.append(a['pose'])
            if any(b[k]<a[k]*.99 for k in ('min_area','min_edge')) or any(b[k]>a[k]*1.01 for k in ('max_area','max_edge')): worse.append(a['pose'])
            active=np.zeros(len(base),dtype=bool)
            for key,bone,mask,moderate,_ in specs:
                if strength(poses[i][1].get(bone,0),moderate)>1e-12: active|=masks[mask]>0
            diff=np.linalg.norm(poses_after[i]-poses_before[i],axis=1)
            max_delta=max(max_delta,float(diff.max()))
            outside=max(outside,float(diff[~active].max()))
            if i and a['pose'].split(':')[0]==before[i-1]['pose'].split(':')[0]:
                step=(poses_after[i]-poses_before[i])-(poses_after[i-1]-poses_before[i-1])
                max_step=max(max_step,float(np.linalg.norm(step,axis=1).max()))
        totals=lambda rr:{k:sum(x[k] for x in rr) for k in ('area','edge','collapsed')}
        old,new=totals(before),totals(after)
        ok=not regress and not worse and not new['collapsed'] and sum(new.values())<sum(old.values()) and max_delta<=.03 and outside<1e-6 and max_step<=.01
        return dict(eligible=bool(ok),baseline=old,candidate=new,regressions=regress,worse_extrema=worse,max_correction_m=max_delta,outside_active_mask_m=outside,max_sample_correction_step_m=max_step)
    report=assess(prior,prior_p,after,after_p)
    # Save and replay even a rejected experiment as ephemeral technical evidence.
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    digest=hashlib.sha256(output.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
    replay,replay_p,replay_driver,replay_n=capture(True)
    replay_err=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(after_p,replay_p))
    require(replay_err<1e-6 and all(tuple(a[k] for k in ('area','edge','collapsed'))==tuple(b[k] for k in ('area','edge','collapsed')) for a,b in zip(after,replay)),'candidate replay')
    q=dict(report,poses=len(poses),drivers=len(specs),max_driver_error=max(driver_err,replay_driver),neutral_error_m=max(neutral,replay_n),replay_error_m=replay_err,native_sha256=digest,mask_vertices=int(sum(np.count_nonzero(a) for a in masks.values())),finger_probes=[x for x in replay if x['pose'].startswith('finger.')],verdict='LIMITED_PASS' if report['eligible'] and not sum(report['candidate'].values()) else 'HOLD',scope='92 discrete FK probes incl 5deg sweep and mixed poses; no IK, visual, intersection or continuous-time proof')
    print('TWO_HQ_ANGLE_CORRECTIVE '+json.dumps(q,allow_nan=False),flush=True)
    if not report['eligible']: bpy.ops.wm.open_mainfile(filepath=str(baseline_path),load_ui=False)
