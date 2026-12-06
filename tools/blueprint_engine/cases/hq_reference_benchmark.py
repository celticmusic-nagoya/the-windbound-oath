"""A/B benchmark: exact CC0 MPFB body, standard rig and matching weights.
Original data adapter; temporary native files; aggregate numeric logs only.
"""
import hashlib
import json
import math
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from blueprint_engine.cases.hq_native_candidate import parse, topology, bones_from
from blueprint_engine.tests.test_bpy_hq_native_bridge import native_bridge

PINS=(
('d26635e9326e3cca30778fd7b9c00062b03cce09','8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c',1749303),
('85900f3ac30228f403eadb10cb370f2f99f41263','8b949de35c2dd70dbb5094e57a8586c3b9a9f650775a293212581a8f67be6797',126355),
('1328020289b65b019f0881841bf40418c315fef7','154b866774a8c2b055a8e86419f22a87b76c60440fdcb70bcb78345f00924e89',5034981))

def require(ok,reason):
    if not ok: raise RuntimeError(reason)

def blob_id(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def source_space(raw):
    v=[]; groups=defaultdict(set); g=''
    for line in raw.decode('utf-8').splitlines():
        a=line.split()
        if not a: continue
        if a[0]=='v':
            p=tuple(map(float,a[1:])); require(len(p)==3 and all(map(math.isfinite,p)),'vertex'); v.append(p)
        elif a[0]=='g': g=' '.join(a[1:])
        elif a[0]=='f':
            f=tuple(int(t.split('/')[0])-1 for t in a[1:])
            require(len(f)==4 and len(set(f))==4 and min(f)>=0 and max(f)<len(v),'face')
            groups[g].update(f)
    ids=sorted(groups['body']); require(len(v)==19158 and len(ids)==13380,'source inventory')
    floor=min(v[i][1] for i in ids)
    return [(x*.1,-z*.1,(y-floor)*.1) for x,y,z in v],groups,ids

def resolve(points,groups,p):
    s=p['strategy']; require('offset' not in p,'unreviewed offset')
    if s=='CUBE': ids=sorted(groups.get(p['cube_name'],()))
    elif s=='VERTEX': ids=[p['vertex_index']]
    elif s=='MEAN': ids=p['vertex_indices']
    else: raise ValueError('unknown endpoint strategy')
    require(ids and all(type(i) is int and 0<=i<len(points) for i in ids),'endpoint index/group')
    return tuple(sum(points[i][k] for i in ids)/len(ids) for k in range(3))

def reference_spec(raw,rig,weights):
    points,groups,ids=source_space(raw)
    require(weights['license']=='CC0' and weights['version']==110,'weight metadata')
    w=weights['weights']; require(len(rig)==163 and set(w)==set(rig),'rig/group inventory')
    require(sum(not b['parent'] for b in rig.values())==1,'root count')
    bones={}
    for n,b in rig.items():
        require(set(b)=={'head','tail','parent','roll','inherit_scale','rigify','use_connect','use_inherit_rotation','use_local_location'},'unexpected rig field')
        require((b['inherit_scale'],b['use_inherit_rotation'],b['use_local_location'],b['use_connect'])==('FULL',True,True,False),'unsupported hierarchy')
        require(not b['rigify'] and math.isfinite(b['roll']),'unsupported roll')
        seen={n}; p=b['parent']
        while p:
            require(p in rig and p not in seen,'hierarchy'); seen.add(p); p=rig[p]['parent']
        a,c=(resolve(points,groups,b[k]) for k in ('head','tail'))
        require(math.dist(a,c)>1e-4,'degenerate bone')
        bones[n]=dict(head=a,tail=c,parent=b['parent'],roll=b['roll'])
    remap={old:new for new,old in enumerate(ids)}; rows=[[] for _ in ids]; total_entries=0
    for n,pairs in w.items():
        seen=set()
        for i,value in pairs:
            total_entries+=1
            require(type(i) is int and 0<=i<len(points) and i not in seen,'weight index')
            require(math.isfinite(value) and 0<=value<=1,'weight value'); seen.add(i)
            if i in remap and value>0: rows[remap[i]].append((n,value))
    require(total_entries==58388 and all(rows),'weight inventory')
    totals=[sum(w for _,w in row) for row in rows]
    require(max(abs(t-1) for t in totals)<=.00025,'original weight sum')
    normalized=[sorted((n,w/t) for n,w in row) for row,t in zip(rows,totals)]
    require(len({n for row in rows for n,w in row})==124,'active bones')
    return [points[i] for i in ids],bones,normalized,dict(source_weight_min=min(totals),source_weight_max=max(totals),source_entries=total_entries)

def classify_weights(raw,names,deform,normalize=False):
    # Only a single positive deform influence from native automatic heat binding
    # may be exactly one binary32 ULP above 1.0. Reject all other range errors.
    invalid=Counter(); row=[]; corrected=[]; outside=[]
    single=sum(math.isfinite(w) and w>0 for n,w in raw)==1
    if len({n for n,w in raw})!=len(raw): invalid['duplicate_group']+=1
    for n,w in raw:
        if not math.isfinite(w): invalid['nonfinite']+=1
        elif n not in names: invalid['unknown_group']+=1
        elif w<0 or w>1:
            outside.append((n,w))
            if normalize and single and n in deform and w==1+2**-23:
                row.append((n,w)); corrected.append((n,w))
            else: invalid['range']+=1
        elif n not in deform and w>0: invalid['positive_nondeform']+=1
        elif n in deform and w>0: row.append((n,w))
    if not row: invalid['unbound']+=1
    return sorted(row),invalid,corrected,outside

def weight_guard_selftest():
    names={'bone','other','helper'}; deform={'bone','other'}
    eps=2**-23
    cases=[
        ([('bone',1+eps),('helper',0)],True,True,1),
        ([('bone',1+eps)],False,False,0),
        ([('bone',1+2*eps)],True,False,0),
        ([('bone',1+eps),('other',.01)],True,False,0),
        ([('bone',1),('other',-eps)],True,False,0),
        ([('bone',1),('helper',.01)],True,False,0),
        ([('bone',1),('unknown',0)],True,False,0),
        ([('bone',float('nan'))],True,False,0),
        ([('bone',0)],True,False,0),
        ([('bone',1),('bone',0)],True,False,0),
        ([('bone',.75),('other',.25)],False,True,0),
    ]
    for raw,normal,valid,count in cases:
        row,invalid,corrected,outside=classify_weights(raw,names,deform,normal)
        require((not invalid)==valid and len(corrected)==count,'weight guard selftest')
    print('TWO_HQ_WEIGHT_GUARD_SELFTEST '+json.dumps({'passed':len(cases)}),flush=True)

def read_weights(r,o,normalize=False,aux=()):
    names=set(r.data.bones.keys()); deform={b.name for b in r.data.bones if b.use_deform}; rows=[]; invalid=Counter()
    corrected=[]; outside=[]
    for v in o.data.vertices:
        raw=[(o.vertex_groups[g.group].name,float(g.weight)) for g in v.groups]
        auxiliary=[(n,w) for n,w in raw if n in aux]
        require(all(n not in names and math.isfinite(w) and 0<=w<=1 for n,w in auxiliary),'invalid correction mask')
        row,bad,fix,ranges=classify_weights([(n,w) for n,w in raw if n not in aux],names,deform,normalize)
        invalid.update(bad); corrected.extend(fix); outside.extend(ranges); rows.append(row)
    if invalid or outside:
        print('TWO_HQ_WEIGHT_DIAGNOSTIC '+json.dumps(dict(invalid=dict(invalid),outside_count=len(outside),below_zero=sum(w<0 for n,w in outside),above_one=sum(w>1 for n,w in outside),min_outside=min((w for n,w in outside),default=None),max_outside=max((w for n,w in outside),default=None),groups=dict(Counter(n for n,w in outside)),single_ulp_normalize_count=len(corrected)),allow_nan=False),flush=True)
    require(not invalid,'invalid raw weights')
    err=max(abs(sum(w for n,w in row)-1) for row in rows)
    if normalize:
        for i,row in enumerate(rows):
            total=sum(w for n,w in row)
            for n,w in row: o.vertex_groups[n].add([i],w/total,'REPLACE')
        read_weights(r,o,normalize=False)
        return err
    require(err<1e-6,'normalized weight sum')
    return rows,err

def setup_a(v,f,j,path,reference_bones,reference_rows):
    import bpy
    native_bridge(v,f,bones_from(j),path)
    r=bpy.data.objects['HQ_Rig']; o=bpy.data.objects['HQ_Body']
    bpy.ops.object.select_all(action='DESELECT'); r.select_set(True); bpy.context.view_layer.objects.active=r
    refs={}
    for s in ('L','R'):
        for a,b in (('upper_arm.'+s,'forearm.'+s),('thigh.'+s,'shin.'+s)):
            x,y=r.data.bones[a],r.data.bones[b]
            normal=(x.tail_local-x.head_local).cross(y.tail_local-y.head_local).normalized()
            require(normal.length>.99,'bend plane')
            refs[a]=normal; refs[b]=normal
    bpy.ops.object.mode_set(mode='EDIT')
    for n,axis in refs.items(): r.data.edit_bones[n].align_roll(axis)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(True)
    require('FINISHED' in bpy.ops.object.parent_set(type='ARMATURE_AUTO'),'auto bind')
    from .hq_finger_apply import apply_candidate
    report=apply_candidate(o,r,v,f,reference_rows,reference_bones)
    _,err=read_weights(r,o)
    mod=[m for m in o.modifiers if m.type=='ARMATURE' and m.object==r]
    require(len(mod)==1,'modifier count'); mod[0].use_deform_preserve_volume=True
    print('TWO_HQ_REFERENCE_A_PRIME_REPAIR '+json.dumps(dict(report,normalized_weight_error=err),allow_nan=False),flush=True)

def setup_b(v,f,bones,rows):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene; scene.unit_settings.system='METRIC'; scene.unit_settings.scale_length=1
    mesh=bpy.data.meshes.new('ReferenceBody'); mesh.from_pydata(v,[],f); mesh.update()
    require(not mesh.validate(verbose=False),'unexpected mesh repair')
    o=bpy.data.objects.new('ReferenceBody',mesh); scene.collection.objects.link(o)
    arm=bpy.data.armatures.new('ReferenceRig'); r=bpy.data.objects.new('ReferenceRig',arm); scene.collection.objects.link(r)
    bpy.context.view_layer.objects.active=r; r.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    used={n for row in rows for n,w in row}
    for n,b in bones.items():
        e=arm.edit_bones.new(n); e.head=b['head']; e.tail=b['tail']; e.roll=b['roll']; e.use_deform=n in used
    for n,b in bones.items():
        if b['parent']: arm.edit_bones[n].parent=arm.edit_bones[b['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    for n,b in bones.items():
        x=r.data.bones[n]
        require((x.parent.name if x.parent else '')==b['parent'] and max(math.dist(x.head_local,b['head']),math.dist(x.tail_local,b['tail']))<1e-6,'native endpoint/hierarchy')
    for n in sorted(used): o.vertex_groups.new(name=n)
    for i,row in enumerate(rows):
        for n,w in row: o.vertex_groups[n].add([i],w,'REPLACE')
    m=o.modifiers.new('ReferenceSkin','ARMATURE'); m.object=r; m.use_deform_preserve_volume=True
    actual,err=read_weights(r,o)
    require(all([n for n,w in a]==[n for n,w in b] and max(abs(x[1]-y[1]) for x,y in zip(a,b))<1e-6 for a,b in zip(actual,rows)),'reference weight mismatch')

def benchmark(mode,v,f,j,path,expected_bones,expected_used):
    import bpy
    import numpy as np
    from mathutils import Vector,Quaternion
    rname,oname=('HQ_Rig','HQ_Body') if mode=='A-prime' else ('ReferenceRig','ReferenceBody')
    def objects(): return bpy.data.objects[rname],bpy.data.objects[oname]
    def reset(r):
        for b in r.pose.bones: b.rotation_mode='QUATERNION'; b.rotation_quaternion=(1,0,0,0)
    def eval_coords(o):
        bpy.context.view_layer.update(); ev=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=ev.to_mesh()
        try: return np.asarray([tuple(ev.matrix_world@x.co) for x in m.vertices],dtype=np.float64)
        finally: ev.to_mesh_clear()
    def capture(aux=()):
        r,o=objects(); reset(r); rest=eval_coords(o)
        require(rest.shape==(13380,3) and np.isfinite(rest).all(),'rest inventory')
        require([tuple(p.vertices) for p in o.data.polygons]==f,'topology changed')
        rows,err=read_weights(r,o,aux=aux); require(len(r.data.bones)==expected_bones and len({n for row in rows for n,w in row})==expected_used,'active inventory')
        mods=[m for m in o.modifiers if m.type=='ARMATURE' and m.object==r]
        require(len(mods)==1 and mods[0].use_deform_preserve_volume,'skin mode')
        neutral=float(np.max(np.linalg.norm(rest-np.asarray(v),axis=1))); require(neutral<1e-6,'neutral error')
        edges=np.asarray([tuple(e.vertices) for e in o.data.edges]); fs=np.asarray(f); ts=np.concatenate([fs[:,[0,1,2]],fs[:,[0,2,3]]])
        def measures(p):
            a,b,c=(p[ts[:,i]] for i in range(3))
            return np.linalg.norm(np.cross(b-a,c-a),axis=1)/2,np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
        ar0,ed0=measures(rest); require(ar0.min()>1e-12 and ed0.min()>1e-8,'degenerate rest')
        probes=[]
        for s in ('L','R'):
            for kind,marks,custom,standard in (
                ('elbow',('shoulder','elbow','hand'),('upper_arm','forearm','forearm'),('upperarm01','lowerarm01','lowerarm02')),
                ('knee',('upper-leg','knee','ankle'),('thigh','shin','shin'),('upperleg01','lowerleg01','lowerleg02'))):
                a,b,c=(Vector(j['joint-'+s.lower()+'-'+k]) for k in marks)
                axis=(b-a).cross(c-b).normalized()
                names=tuple(n+'.'+s for n in (custom if mode=='A-prime' else standard))
                for angle in (30,60,90): probes.append((kind,s,angle,names,axis,True))
            sign=1 if s=='L' else -1
            for kind,axis,custom,standard in (
                ('shoulder',(0,-sign,0),('upper_arm','forearm','forearm'),('upperarm01','lowerarm01','lowerarm02')),
                ('hip',(-1,0,0),('thigh','shin','shin'),('upperleg01','lowerleg01','lowerleg02'))):
                names=tuple(n+'.'+s for n in (custom if mode=='A-prime' else standard))
                for angle in (30,60): probes.append((kind,s,angle,names,Vector(axis),False))
        out=[]; coords=[]
        for kind,s,angle,names,axis,lower in probes:
            reset(r); bpy.context.view_layer.update()
            up,lo,end=(r.pose.bones[n] for n in names)
            pb=lo if lower else up
            start0=up.head.copy(); mid0=lo.head.copy(); end0=end.tail.copy()
            local=pb.bone.matrix_local.to_3x3().transposed()@axis
            pb.rotation_quaternion=Quaternion(local.normalized(),math.radians(angle))
            p=eval_coords(o); require(np.isfinite(p).all(),'nonfinite pose')
            start,mid,tip=up.head.copy(),lo.head.copy(),end.tail.copy()
            flex=math.degrees((mid-start).angle(tip-mid)); base_flex=math.degrees((mid0-start0).angle(end0-mid0))
            rot=Quaternion(axis,math.radians(angle))
            ideal_mid=mid0 if lower else start0+rot@(mid0-start0)
            ideal_tip=mid0+rot@(end0-mid0) if lower else start0+rot@(end0-start0)
            anchor_error=max((start-start0).length,(mid-ideal_mid).length,(tip-ideal_tip).length)
            require(anchor_error<1e-5,'pose anchor mismatch')
            ar,ed=measures(p); a=ar/ar0; e=ed/ed0; d=np.linalg.norm(p-rest,axis=1)
            require(float(d.max())>.005,'no deformation')
            out.append(dict(joint=kind,side=s,relative_deg=angle,flexion_deg=flex,rest_flexion_deg=base_flex,anchor_error_m=anchor_error,area_warnings=int(np.count_nonzero((a<.1)|(a>4))),edge_warnings=int(np.count_nonzero((e<.25)|(e>3))),collapsed=int(np.count_nonzero(ar<=1e-12)),min_area_ratio=float(a.min()),min_edge_ratio=float(e.min()),max_area_ratio=float(a.max()),max_edge_ratio=float(e.max()),max_move_m=float(d.max())))
            coords.append(p)
        reset(r); bpy.context.view_layer.update()
        return rows,neutral,err,out,coords
    w,n,e,s,p=capture()
    require(not path.exists(),'overwrite')
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    digest=hashlib.sha256(path.read_bytes()).hexdigest(); bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    w2,n2,e2,s2,p2=capture(); require(w==w2,'weight replay')
    replay=max(float(np.max(np.linalg.norm(a-b,axis=1))) for a,b in zip(p,p2)); require(replay<1e-6,'pose replay')
    require(all(tuple(x[k] for k in ('area_warnings','edge_warnings','collapsed'))==tuple(y[k] for k in ('area_warnings','edge_warnings','collapsed')) for x,y in zip(s,s2)),'warning replay')
    result=dict(mode=mode,bones=expected_bones,weighted_bones=expected_used,vertices=len(w2),unbound=0,max_influences=max(map(len,w2)),neutral_error_m=max(n,n2),normalized_weight_error=max(e,e2),replay_error_m=replay,native_sha256=digest,poses=s2,area_warnings=sum(x['area_warnings'] for x in s2),edge_warnings=sum(x['edge_warnings'] for x in s2),collapsed=sum(x['collapsed'] for x in s2),pass_poses=sum(not(x['area_warnings'] or x['edge_warnings'] or x['collapsed']) for x in s2))
    print('TWO_HQ_REFERENCE_RESULT '+json.dumps(result,allow_nan=False),flush=True)
    if mode=='A-prime':
        from .hq_joint_corrective import compare_corrective
        compare_corrective(objects,capture,w2,s2,p2,path.with_name('corrected_candidate.blend'))
    return result

def main(paths):
    weight_guard_selftest()
    import bpy
    require(bpy.app.version_string=='5.3.0' and bpy.app.build_hash.decode()=='02f0899d78e3','runtime pin')
    raw=[Path(p).read_bytes() for p in paths]
    require(len(raw)==3 and all((blob_id(x),hashlib.sha256(x).hexdigest(),len(x))==pin for x,pin in zip(raw,PINS)),'source identity')
    v,f,j,counts=parse(raw[0]); require(counts==(19158,18486,13380,13378,125),'mesh inventory'); topology(v,f)
    vv,bones,rows,meta=reference_spec(raw[0],json.loads(raw[1]),json.loads(raw[2]))
    require(v==vv,'body index mismatch')
    print('TWO_HQ_REFERENCE_INPUT '+json.dumps(meta,allow_nan=False),flush=True)
    with tempfile.TemporaryDirectory(prefix='hq-reference-') as tmp:
        tmp=Path(tmp)
        setup_b(v,f,bones,rows); b=benchmark('B',v,f,j,tmp/'reference.blend',163,124)
        setup_a(v,f,j,tmp/'custom_rest.blend',bones,rows); a=benchmark('A-prime',v,f,j,tmp/'custom_skin.blend',90,87)
        require(len(a['poses'])==len(b['poses'])==20,'pose inventory')
        max_angle=max(abs(x['flexion_deg']-y['flexion_deg']) for x,y in zip(a['poses'],b['poses']))
        require(all((x['joint'],x['side'],x['relative_deg'])==(y['joint'],y['side'],y['relative_deg']) for x,y in zip(a['poses'],b['poses'])) and max_angle<.02,'comparison angle mismatch')
        print('TWO_HQ_REFERENCE_COMPARISON '+json.dumps(dict(A_prime={k:a[k] for k in ('area_warnings','edge_warnings','collapsed','pass_poses')},B={k:b[k] for k in ('area_warnings','edge_warnings','collapsed','pass_poses')},max_flexion_difference_deg=max_angle,scope='isolated FK comparison only; no collision, IK/FK control, visual or adoption verdict'),allow_nan=False),flush=True)

if __name__=='__main__': main(sys.argv[1:])
