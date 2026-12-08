"""Bounded Blender Corrective Smooth experiment on the validated A-prime rig.
No change to skin weights, geometry source, or accepted thresholds.
Temporary candidate only; not a production acceptance gate.
"""
import hashlib
import json
from pathlib import Path


def compare_corrective(objects,capture,weights,baseline,baseline_coords,output):
    import bpy
    import numpy as np
    r,o=objects()
    name='HQ_JointCorrective'
    assert o.vertex_groups.get(name) is None
    mask=o.vertex_groups.new(name=name)
    coords=np.asarray([tuple(v.co) for v in o.data.vertices],dtype=np.float64)
    amount=np.zeros(len(coords))
    pairs=[('upper_arm.'+s,'forearm.'+s,.095) for s in ('L','R')]
    pairs += [('thigh.'+s,'shin.'+s,.12) for s in ('L','R')]
    for upper,lower,radius in pairs:
        center=np.asarray(r.data.bones[lower].head_local,dtype=np.float64)
        t=np.clip(1-np.linalg.norm(coords-center,axis=1)/radius,0,1)
        pair=np.asarray([sum(w for n,w in row if n in (upper,lower)) for row in weights])
        amount=np.maximum(amount,t*t*(3-2*t)*np.clip((pair-.5)*2,0,1))
    assert np.any(amount>0) and np.any(amount==0)
    for i in np.flatnonzero(amount>0): mask.add([int(i)],float(amount[i]),'REPLACE')
    mod=o.modifiers.new('HQ_LocalCorrective','CORRECTIVE_SMOOTH')
    mod.vertex_group=name; mod.rest_source='ORCO'; mod.smooth_type='LENGTH_WEIGHTED'
    keys=('area_warnings','edge_warnings','collapsed')
    def counts(stats): return [[int(s[k]) for k in keys] for s in stats]
    old=np.asarray(counts(baseline))
    def inspect():
        ww,nn,ee,ss,pp=capture(aux=(name,))
        assert ww==weights
        assert [(p['joint'],p['side'],p['relative_deg']) for p in ss]==[(p['joint'],p['side'],p['relative_deg']) for p in baseline]
        per=np.asarray(counts(ss))
        delta=np.asarray([np.linalg.norm(a-b,axis=1) for a,b in zip(pp,baseline_coords)])
        mx=float(delta.max()); outside=float(delta[:,amount==0].max())
        # Each type of warning must be non-increasing for every pose.
        # Also reject more extreme min/max strain, beyond 1% relative numerical allowance.
        worse=[]
        for a,b in zip(ss,baseline):
            if any(a[k]<b[k]*.99 for k in ('min_area_ratio','min_edge_ratio')) or any(a[k]>b[k]*1.01 for k in ('max_area_ratio','max_edge_ratio')):
                worse.append((a['joint'],a['side'],a['relative_deg']))
        eligible=bool((per<=old).all() and per.sum()<old.sum() and not per[:,2].any() and mx<=.03 and outside<=1e-6 and not worse)
        return dict(warnings=int(per.sum()),per_pose=per.tolist(),neutral_error_m=nn,max_correction_m=mx,outside_mask_m=outside,worse_extrema=worse,eligible=eligible),ss,pp
    trials=[]; best=None
    for factor,iterations in ((.35,4),(.6,8),(.85,12)):
        mod.factor=factor; mod.iterations=iterations
        try:
            metrics,_,_=inspect()
            result=dict(factor=factor,iterations=iterations,**metrics)
        except (AssertionError,RuntimeError,ValueError) as exc:
            result=dict(factor=factor,iterations=iterations,eligible=False,error_type=type(exc).__name__,reason=str(exc)[:120])
        trials.append(result)
        if result['eligible'] and (best is None or (result['warnings'],result['max_correction_m'])<(best['warnings'],best['max_correction_m'])): best=result
    q=dict(baseline_warnings=int(old.sum()),mask_vertices=int(np.count_nonzero(amount)),trials=trials,selected=best,verdict='HOLD')
    if best is None:
        o.modifiers.remove(mod); o.vertex_groups.remove(mask)
        _,_,_,ss,pp=capture()
        assert counts(ss)==old.tolist()
        assert max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(pp,baseline_coords))<1e-6
    else:
        mod.factor=best['factor']; mod.iterations=best['iterations']
        metrics,ss,pp=inspect()
        assert metrics['eligible'] and metrics['per_pose']==best['per_pose']
        output=Path(output); assert not output.exists()
        bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
        digest=hashlib.sha256(output.read_bytes()).hexdigest()
        bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
        replay_metrics,ss2,pp2=inspect()
        replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(pp,pp2))
        assert replay<1e-6 and replay_metrics['eligible'] and replay_metrics['per_pose']==metrics['per_pose']
        q.update(verdict='LIMITED_PASS' if best['warnings']==0 else 'HOLD',poses=ss2,native_sha256=digest,replay_error_m=replay)
    print('TWO_HQ_APRIME_CORRECTIVE '+json.dumps(q,allow_nan=False),flush=True)
