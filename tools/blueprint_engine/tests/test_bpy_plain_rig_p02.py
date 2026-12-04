"""P02 candidate: union mesh, transferred weights and bounded IK reach.
Reuses exact P01 source; no character inputs. Run with pinned bpy.
"""
import hashlib,json,math,subprocess,sys,tempfile,unittest
from pathlib import Path

P01_SHA='7d02e2a5ca917a5dd0d4af00beac1f10f855eba9085b46eb590768f89ba877a7'
UNION=r'''
    # P02: native voxel union before attaching the skin modifier.
    from mathutils.kdtree import KDTree
    oldverts=[Vector(v) for v in verts];oldweights=weights[:]
    tree=KDTree(len(oldverts))
    for i,v in enumerate(oldverts):tree.insert(v,i)
    tree.balance()
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
    obj.data.remesh_voxel_size=.012
    obj.data.remesh_voxel_adaptivity=0
    bpy.ops.object.voxel_remesh()
    mesh=obj.data
    # Rebuild groups; inverse distance transfer, four largest influences.
    obj.vertex_groups.clear()
    for n,_,_,_ in BONES:
        if n!='root':obj.vertex_groups.new(name=n)
    verts=[tuple(v.co) for v in mesh.vertices];faces=[tuple(p.vertices) for p in mesh.polygons];weights=[]
    for v in mesh.vertices:
        accum={}
        for _,i,d in tree.find_n(v.co,8):
            k=1/max(d,.002)**2
            for n,w in oldweights[i].items():accum[n]=accum.get(n,0)+w*k
        top=sorted(accum.items(),key=lambda x:(-x[1],x[0]))[:4];total=sum(w for n,w in top)
        w={n:a/total for n,a in top};weights.append(w)
        for n,a in w.items():obj.vertex_groups[n].add([v.index],a,'REPLACE')
    for p in mesh.polygons:p.use_smooth=True
    # All vertices must form one connected, closed surface.
    links=[[] for _ in verts]
    for e in mesh.edges:
        a,b=e.vertices;links[a].append(b);links[b].append(a)
    unseen=set(range(len(verts)));components=[]
    while unseen:
        stack=[unseen.pop()];count=0
        while stack:
            a=stack.pop();count+=1
            for b in links[a]:
                if b in unseen:unseen.remove(b);stack.append(b)
        components.append(count)
    assert len(components)==1,('union disconnected',components)
    assert len(verts)>960
    assert all(1<=len(w)<=4 for w in weights)
    shells=[('union',0,len(verts))]
'''
LIMITS=r'''
    # Target bounds are a controller-level geometric elbow/knee flexion gate.
    # Not anatomical three-axis joint limits, not enforced on arbitrary GUI edits.
    limits={k:(5.,145. if k.startswith('arm') else 125.) for k in CHAINS}
    def bounded_target(key,target):
        u,l,t,p=CHAINS[key];r,_=evaluated();a=r.pose.bones[u].head.copy()
        b1=arm.bones[u].length;b2=arm.bones[l].length
        lo,hi=map(math.radians,limits[key]);near=math.sqrt(b1*b1+b2*b2+2*b1*b2*math.cos(hi));far=math.sqrt(b1*b1+b2*b2+2*b1*b2*math.cos(lo))
        delta=Vector(target)-a;direction=delta.normalized() if delta.length>1e-8 else (Vector(t)-a).normalized()
        return a+direction*max(near,min(far,delta.length))
    limit_rows=[]
    for key,(u,l,t,p) in CHAINS.items():
        r,_=evaluated();a=r.pose.bones[u].head.copy();direction=(Vector(t)-a).normalized()
        for label,requested in [('far',a+direction*3),('near',a+direction*.01)]:
            target=bounded_target(key,requested);bpy.data.objects['Target.'+key].location=target;rr,_=evaluated();bu=rr.pose.bones[u];bl=rr.pose.bones[l]
            flex_deg=math.degrees((bu.tail-bu.head).angle(bl.tail-bl.head));error=(bl.tail-target).length
            assert error<.005,(key,label,error)
            assert limits[key][0]-.3<=flex_deg<=limits[key][1]+.3,(key,label,flex_deg)
            limit_rows.append(dict(chain=key,request=label,flex_deg=flex_deg,ik_error_m=error))
        bpy.data.objects['Target.'+key].location=Vector(t)+Vector((0,-.025,.025))
    r2,iv2,_,_,_,_=check_ik()
'''
DEFORM=r'''
    # Sample face area ratios over actual evaluated poses; not collision/anatomy QA.
    def areas(vs):
        from mathutils import Vector
        result=[]
        for face in faces:
            a=Vector(vs[face[0]]);result.append(sum((Vector(vs[face[j]])-a).cross(Vector(vs[face[j+1]])-a).length*.5 for j in range(1,len(face)-1)))
        return result
    rest_areas=areas(verts);assert min(rest_areas)>1e-10
    ratios=[b/a for row in first for a,b in zip(rest_areas,areas(row))]
    assert all(math.isfinite(v) and v>1e-4 for v in ratios),min(ratios)
    # Report tails rather than certify arbitrary poses from a few samples.
    ratios.sort();area_stats=dict(min=ratios[0],p01=ratios[len(ratios)//100],p99=ratios[len(ratios)*99//100],max=ratios[-1],samples=len(ratios))
'''

def source(path):
    data=Path(path).read_bytes();assert hashlib.sha256(data).hexdigest()==P01_SHA
    s=data.decode();
    for needle,insert in [("    mod=obj.modifiers.new('Skin','ARMATURE')",UNION),("    # IK to FK match: copy evaluated matrices before disabling constraint.",LIMITS),("    first=capture();scene.frame_set(24)",None)]:
        assert s.count(needle)==1,needle
        s=s.replace(needle,needle+'\n'+DEFORM if insert is None else insert+needle)
    s=s.replace('plain_rig_P01.blend','plain_rig_P02.blend').replace('TWO_PLAIN_RIG_P01','TWO_PLAIN_RIG_P02')
    s=s.replace("result=dict(status='PASS',scope='generic disconnected closed-shell mannequin; no anatomy fit, fingers, full joint limits, general IK/FK snap or character art',", "result=dict(status='PASS',scope='voxel union mannequin; controller reach bounds only; no self-intersection, full joint limits or character art',components=components,limit_samples=limit_rows,area_ratios=area_stats,")
    # Native worker only; remove P01 unittest entrypoint but retain explicit build command.
    s=s[:s.index('class PlainRigTest')]+"\nif __name__=='__main__':build(sys.argv[1])\n"
    compile(s,'P02 generated worker','exec');return s

class PlainRigP02Test(unittest.TestCase):
    def test_native_union_and_reach(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);worker=root/'worker.py';worker.write_text(source(Path(__file__).with_name('test_bpy_plain_rig.py')))
            out=root/'out';p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=240)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-9000:]);q=json.loads((out/'qa.json').read_text());self.assertEqual(q['status'],'PASS');self.assertEqual(len(q['components']),1);self.assertEqual(len(q['limit_samples']),8);self.assertTrue((out/'plain_rig_P02.blend').is_file());print('TWO_PLAIN_RIG_P02 '+json.dumps(q,separators=(',',':')),flush=True)

if __name__=='__main__':unittest.main()
