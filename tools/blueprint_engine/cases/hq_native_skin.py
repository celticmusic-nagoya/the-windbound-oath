"""P01-HQ first native skin candidate. In-run only, no asset publication."""
import hashlib
import json
import math
from pathlib import Path


def qualify_skin(output):
    import bpy
    import numpy as np
    from mathutils import Vector, Quaternion
    from blueprint_engine.cases.hq_strain_localize import analyze
    output=Path(output)
    if output.exists(): raise FileExistsError(output)
    rig=bpy.data.objects['HQ_Rig']; obj=bpy.data.objects['HQ_Body']
    names=set(b.name for b in rig.data.bones if b.use_deform)
    assert len(names)==87 and len(obj.data.vertices)==13380
    pairs=[('upper_arm.'+s,'forearm.'+s) for s in ('L','R')]+[('thigh.'+s,'shin.'+s) for s in ('L','R')]
    def active(o,others=()):
        bpy.ops.object.select_all(action='DESELECT')
        for x in (*others,o): x.select_set(True)
        bpy.context.view_layer.objects.active=o
    active(rig)
    refs={}
    for a,b in pairs:
        u=rig.data.bones[a]; v=rig.data.bones[b]
        normal=(u.tail_local-u.head_local).cross(v.tail_local-v.head_local)
        assert normal.length>1e-8
        refs[a]=normal.normalized(); refs[b]=normal.normalized()
    bpy.ops.object.mode_set(mode='EDIT')
    for n,axis in refs.items(): rig.data.edit_bones[n].align_roll(axis)
    bpy.ops.object.mode_set(mode='OBJECT')
    roll_error=max((rig.data.bones[n].matrix_local.to_3x3()@Vector((0,0,1))-axis).length for n,axis in refs.items())
    assert roll_error<1e-5
    active(rig,(obj,))
    result=bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    assert 'FINISHED' in result
    def objects(): return bpy.data.objects['HQ_Rig'],bpy.data.objects['HQ_Body']
    def weights(o):
        rows=[]
        for v in o.data.vertices:
            raw=[(o.vertex_groups[g.group].name,float(g.weight)) for g in v.groups]
            if any(not math.isfinite(w) or not 0<=w<=1 or n not in names|{'HQ_JointCorrective'} for n,w in raw): raise RuntimeError('invalid raw weight')
            row=sorted((n,w) for n,w in raw if n in names and w>0)
            if not row: raise RuntimeError('unbound weight')
            rows.append(row)
        return rows
    rows=weights(obj)
    raw_error=max(abs(sum(w for n,w in row)-1) for row in rows)
    for i,row in enumerate(rows):
        total=sum(w for n,w in row)
        for n,w in row: obj.vertex_groups[n].add([i],w/total,'REPLACE')
    def check_weights(o):
        rr=weights(o); err=max(abs(sum(w for n,w in row)-1) for row in rr)
        assert err<1e-6
        assert len([m for m in o.modifiers if m.type=='ARMATURE' and m.object==objects()[0]])==1
        return rr,err
    def eval_coords():
        r,o=objects(); bpy.context.view_layer.update()
        ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); mesh=ev.to_mesh()
        try: return np.asarray([tuple(ev.matrix_world@v.co) for v in mesh.vertices],dtype=np.float64)
        finally: ev.to_mesh_clear()
    def reset():
        r,_=objects()
        for b in r.pose.bones: b.rotation_mode='XYZ'; b.rotation_euler=(0,0,0)
    def capture():
        r,o=objects(); rr,err=check_weights(o); reset()
        rest=eval_coords(); basis=np.asarray([tuple(v.co) for v in o.data.vertices]); assert rest.shape==basis.shape==(13380,3)
        neutral=float(np.max(np.linalg.norm(rest-basis,axis=1))); assert neutral<1e-6
        edges=np.asarray([tuple(e.vertices) for e in o.data.edges]); fs=np.asarray([tuple(p.vertices) for p in o.data.polygons]); ts=np.concatenate([fs[:,[0,1,2]],fs[:,[0,2,3]]])
        def measures(p):
            a,b,c=p[ts[:,0]],p[ts[:,1]],p[ts[:,2]]
            return np.linalg.norm(np.cross(b-a,c-a),axis=1)/2,np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
        ar0,ed0=measures(rest); assert np.min(ar0)>1e-12 and np.min(ed0)>1e-8
        stats=[]; poses=[]
        # Retain the four original +30 degree probes and extend to larger bends.
        # Shoulder/hip axes are provisional world-space anatomical probes.
        probes=[(lower,(0,0,1),angle,'local') for upper,lower in pairs for angle in (30,60,90)]
        for side,sign in (('L',1),('R',-1)):
            probes.extend(('upper_arm.'+side,(0,-sign,0),angle,'world') for angle in (30,60))
            probes.extend(('thigh.'+side,(-1,0,0),angle,'world') for angle in (30,60))
        assert len(probes)==20
        for bone,axis,angle,space in probes:
            reset(); pb=r.pose.bones[bone]; axis=Vector(axis)
            if space=='world': axis=pb.bone.matrix_local.to_3x3().transposed()@axis
            pb.rotation_mode='QUATERNION'; pb.rotation_quaternion=Quaternion(axis.normalized(),math.radians(angle))
            p=eval_coords(); assert np.isfinite(p).all()
            d=np.linalg.norm(p-rest,axis=1); ar,ed=measures(p); a=ar/ar0; e=ed/ed0
            maxmove=float(d.max()); assert maxmove>.005
            stats.append(dict(bone=bone,angle_deg=angle,axis_space=space,max_move_m=maxmove,min_area_ratio=float(a.min()),max_area_ratio=float(a.max()),min_edge_ratio=float(e.min()),max_edge_ratio=float(e.max()),area_warnings=int(np.count_nonzero((a<.1)|(a>4))),edge_warnings=int(np.count_nonzero((e<.25)|(e>3))),collapsed=int(np.count_nonzero(ar<=1e-12))))
            if stats[-1]['area_warnings'] or stats[-1]['edge_warnings'] or stats[-1]['collapsed']:
                diag=analyze(rest,p,ts,edges,rr)
                assert all(diag[k]==stats[-1][k] for k in ('area_warnings','edge_warnings','collapsed'))
                stats[-1]['affected_vertices']=diag['affected_vertices']; stats[-1]['regions']=diag['regions']
                stats[-1]['largest_regions']=diag['components'][:3]
            poses.append(p)
        reset(); bpy.context.view_layer.update()
        return rr,err,neutral,stats,poses
    # First candidate: native heat weights and dual quaternion deformation.
    mods=[m for m in obj.modifiers if m.type=='ARMATURE' and m.object==rig]
    assert len(mods)==1; mods[0].use_deform_preserve_volume=True
    w0,err0,neutral0,stats0,p0=capture()
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    digest=hashlib.sha256(output.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
    w1,err1,neutral1,stats1,p1=capture()
    assert w0==w1
    replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(p0,p1)); assert replay<1e-6
    warnings=sum(s['area_warnings']+s['edge_warnings']+s['collapsed'] for s in stats0+stats1)
    q=dict(vertices=len(w1),deform_bones=len(names),weighted_bones=len({n for row in w1 for n,w in row}),unbound_vertices=0,raw_weight_error=raw_error,normalized_weight_error=max(err0,err1),max_influences=max(map(len,w1)),roll_axes=len(refs),roll_error=roll_error,neutral_error_m=max(neutral0,neutral1),pose_reopen_error_m=replay,poses=stats1,native_sha256=digest,technical_binding='PASS',strain_probe='PASS' if warnings==0 else 'HOLD',scope='20 isolated FK probes, provisional axes/angles; no IK/FK switching, global intersections, visual or motion acceptance')
    print('TWO_HQ_NATIVE_SKIN '+json.dumps(q,allow_nan=False),flush=True)
    # Preserve the original baseline file and metrics. Only change a local modifier.
    r,o=objects()
    mask=o.vertex_groups.new(name='HQ_JointCorrective')
    coords=np.asarray([tuple(v.co) for v in o.data.vertices],dtype=np.float64)
    amount=np.zeros(len(coords))
    for upper,lower in pairs:
        center=np.asarray(r.data.bones[lower].head_local,dtype=np.float64)
        radius=.095 if lower.startswith('forearm') else .12
        t=np.clip(1-np.linalg.norm(coords-center,axis=1)/radius,0,1)
        pair=np.asarray([sum(w for n,w in row if n in (upper,lower)) for row in w1])
        amount=np.maximum(amount,t*t*(3-2*t)*np.clip((pair-.5)*2,0,1))
    for i in np.flatnonzero(amount>0): mask.add([int(i)],float(amount[i]),'REPLACE')
    mod=o.modifiers.new('HQ_LocalCorrective','CORRECTIVE_SMOOTH')
    mod.vertex_group=mask.name; mod.rest_source='ORCO'; mod.smooth_type='LENGTH_WEIGHTED'
    def counts(s): return sum(s[k] for k in ('area_warnings','edge_warnings','collapsed'))
    baseline=[counts(s) for s in stats1]
    trials=[]; best=None
    for factor,iterations in ((.35,4),(.6,8),(.85,12)):
        mod.factor=factor; mod.iterations=iterations
        try:
            ww,ee,nn,ss,pp=capture()
            assert ww==w1
            diff=np.asarray([np.linalg.norm(a-b,axis=1) for a,b in zip(pp,p1)])
            delta=float(diff.max()); outside=float(diff[:,amount==0].max())
            per=[counts(s) for s in ss]
            eligible=(all(a<=b for a,b in zip(per,baseline)) and sum(per)<sum(baseline) and delta<=.03 and outside<=1e-6 and not any(s['collapsed'] for s in ss))
            result=dict(factor=factor,iterations=iterations,warnings=sum(per),per_pose=per,neutral_error_m=nn,max_correction_m=delta,outside_mask_m=outside,eligible=eligible,min_area_ratio=min(s['min_area_ratio'] for s in ss),min_edge_ratio=min(s['min_edge_ratio'] for s in ss))
            if eligible and (best is None or (sum(per),delta)<(best['warnings'],best['max_correction_m'])): best=result
        except (AssertionError,RuntimeError,ValueError) as exc:
            result=dict(factor=factor,iterations=iterations,eligible=False,error_type=type(exc).__name__)
        trials.append(result)
    if best is None:
        o.modifiers.remove(mod); o.vertex_groups.remove(mask); reset()
        result=dict(verdict='HOLD',baseline_warnings=sum(baseline),trials=trials,selected=None)
    else:
        mod.factor=best['factor']; mod.iterations=best['iterations']
        ww,ee,nn,ss,pp=capture(); assert ww==w1 and [counts(s) for s in ss]==best['per_pose']
        candidate=output.with_name('corrected_candidate.blend'); assert not candidate.exists()
        bpy.ops.wm.save_as_mainfile(filepath=str(candidate),compress=True)
        cd=hashlib.sha256(candidate.read_bytes()).hexdigest()
        bpy.ops.wm.open_mainfile(filepath=str(candidate),load_ui=False)
        w2,e2,n2,s2,p2=capture(); assert w2==w1 and [counts(s) for s in s2]==best['per_pose']
        rep=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(pp,p2)); assert rep<1e-6
        result=dict(verdict='PASS' if best['warnings']==0 else 'HOLD',baseline_warnings=sum(baseline),trials=trials,selected=best,poses=s2,reopen_error_m=rep,native_sha256=cd)
    print('TWO_HQ_LOCAL_CORRECTIVE '+json.dumps(result,allow_nan=False),flush=True)
    return q
