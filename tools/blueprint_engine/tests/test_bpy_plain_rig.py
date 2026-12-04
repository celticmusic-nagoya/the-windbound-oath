"""P01: generic procedural mannequin, not a character or canonical dimensions.
Run with pinned bpy: python -I test_bpy_plain_rig.py NEW_OUTPUT_DIRECTORY
CI tests use temporary output. No network or private input.
"""
import hashlib, json, math, subprocess, sys, tempfile, unittest
from pathlib import Path

# Fixed synthetic specification. X side, -Y forward, Z up, meters.
BONES=[('root',None,(0,0,0),(0,0,.15)),('pelvis','root',(0,0,.88),(0,0,1.00)),('spine','pelvis',(0,0,1.00),(0,0,1.17)),('chest','spine',(0,0,1.17),(0,0,1.36)),('neck','chest',(0,0,1.36),(0,0,1.45)),('head','neck',(0,0,1.45),(0,0,1.66))]
CHAINS={}
for side,s in [('L',1),('R',-1)]:
    sh=(s*.17,0,1.32); el=(s*.39,.04,1.13); wr=(s*.58,0,.96); ha=(s*.65,0,.90)
    hi=(s*.105,0,.9); kn=(s*.105,-.065,.48); an=(s*.105,0,.09); to=(s*.105,-.16,.04); tip=(s*.105,-.23,.04)
    BONES += [(f'clavicle.{side}','chest',(0,0,1.32),sh),(f'upper_arm.{side}',f'clavicle.{side}',sh,el),(f'forearm.{side}',f'upper_arm.{side}',el,wr),(f'hand.{side}',f'forearm.{side}',wr,ha),(f'thigh.{side}','pelvis',hi,kn),(f'shin.{side}',f'thigh.{side}',kn,an),(f'foot.{side}',f'shin.{side}',an,to),(f'toe.{side}',f'foot.{side}',to,tip)]
    CHAINS[f'arm.{side}']=(f'upper_arm.{side}',f'forearm.{side}',wr,(s*.39,.65,1.1))
    CHAINS[f'leg.{side}']=(f'thigh.{side}',f'shin.{side}',an,(s*.105,-.65,.48))


def build(out):
    import bpy
    from mathutils import Vector
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    assert bpy.app.version_string=='5.3.0' and bpy.app.build_hash.decode()=='02f0899d78e3'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    arm=bpy.data.armatures.new('PlainSkeleton');rig=bpy.data.objects.new('PlainRig',arm);scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True);rig.show_in_front=True
    bpy.ops.object.mode_set(mode='EDIT')
    for name,parent,a,b in BONES:
        e=arm.edit_bones.new(name);e.head=a;e.tail=b
        if parent:
            e.parent=arm.edit_bones[parent]
            if (e.head-e.parent.tail).length<1e-7:e.use_connect=True
        e.use_deform=name!='root'
    bpy.ops.object.mode_set(mode='OBJECT')
    specs={n:(Vector(a),Vector(b)) for n,p,a,b in BONES}
    # Closed ring meshes; adjacent bones blend across joints. Separate overlapping
    # shells at shoulder/hip/neck, deliberately not a welded production human.
    verts=[];faces=[];weights=[];shells=[]
    def tube(label,rings):
        # each ring: center, tangent, radius1, radius2, weights
        start=len(verts);segments=16
        for pos,t,r1,r2,w in rings:
            pos=Vector(pos);t=Vector(t).normalized();ref=Vector((0,1,0)) if abs(t.y)<.95 else Vector((0,0,1));u=t.cross(ref).normalized();v=t.cross(u).normalized()
            for i in range(segments):
                a=2*math.pi*i/segments;verts.append(tuple(pos+u*r1*math.cos(a)+v*r2*math.sin(a)));weights.append(w.copy())
        for j in range(len(rings)-1):
            for i in range(segments):
                a=start+j*segments+i;b=start+j*segments+(i+1)%segments
                faces.append((a,b,b+segments,a+segments))
        faces.append(tuple(start+i for i in reversed(range(segments))))
        last=start+(len(rings)-1)*segments;faces.append(tuple(last+i for i in range(segments)))
        shells.append((label,start,len(verts)))
    def along_chain(label,n1,n2,n3,radii):
        a,b=specs[n1];_,c=specs[n2];_,d=specs[n3];t1=(b-a).normalized();t2=(c-b).normalized();t3=(d-c).normalized()
        r0,rj,rend=radii
        rings=[]
        def ring(p,t,r,w):rings.append((p,t,r,r*.88,w))
        ring(a-t1*.025,t1,r0,{n1:1})
        ring(a.lerp(b,.65),t1,r0*.87,{n1:1})
        ring(a.lerp(b,.88),t1,rj,{n1:.8,n2:.2})
        ring(b,(t1+t2).normalized(),rj,{n1:.5,n2:.5})
        ring(b.lerp(c,.14),t2,rj,{n1:.2,n2:.8})
        ring(b.lerp(c,.68),t2,rj*.85,{n2:1})
        ring(b.lerp(c,.9),t2,rend,{n2:.8,n3:.2})
        ring(c,(t2+t3).normalized(),rend,{n2:.35,n3:.65})
        ring(c.lerp(d,.65),t3,rend*.9,{n3:1})
        ring(d,t3,rend*.65,{n3:1})
        tube(label,rings)
    z=(0,0,1)
    tube('trunk',[((0,0,h),z,rx,ry,w) for h,rx,ry,w in [(.84,.12,.09,{'pelvis':1}),(.91,.18,.115,{'pelvis':1}),(.99,.145,.10,{'pelvis':.6,'spine':.4}),(1.08,.135,.095,{'spine':1}),(1.18,.16,.105,{'spine':.5,'chest':.5}),(1.29,.19,.11,{'chest':1}),(1.36,.075,.064,{'chest':.6,'neck':.4}),(1.43,.058,.055,{'neck':1})]])
    tube('head',[((0,0,h),z,rx,ry,{'head':1}) for h,rx,ry in [(1.425,.038,.04),(1.45,.065,.06),(1.50,.09,.077),(1.58,.096,.084),(1.65,.075,.07),(1.685,.02,.025)]])
    for side in ['L','R']:
        along_chain('arm.'+side,'upper_arm.'+side,'forearm.'+side,'hand.'+side,(.057,.044,.037))
        along_chain('leg.'+side,'thigh.'+side,'shin.'+side,'foot.'+side,(.087,.058,.043))
        # Toe shell uses toe and foot; not separate digit joints.
        a,b=specs['toe.'+side];t=(b-a).normalized();tube('toe.'+side,[(a-t*.025,t,.045,.033,{'foot.'+side:.5,'toe.'+side:.5}),(a,t,.046,.033,{'toe.'+side:1}),(b,t,.026,.023,{'toe.'+side:1})])
    mesh=bpy.data.meshes.new('PlainSkin');mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new('PlainBody',mesh);scene.collection.objects.link(obj)
    mat=bpy.data.materials.new('NeutralClay');mat.diffuse_color=(.48,.54,.60,1);obj.data.materials.append(mat)
    for p in mesh.polygons:p.use_smooth=True
    for n,_,_,_ in BONES:
        if n!='root':obj.vertex_groups.new(name=n)
    for i,w in enumerate(weights):
        for n,val in w.items():obj.vertex_groups[n].add([i],val,'REPLACE')
    mod=obj.modifiers.new('Skin','ARMATURE');mod.object=rig;mod.use_vertex_groups=True;mod.use_deform_preserve_volume=True
    # FK = direct pose rotations; IK = real two-bone constraints with pole targets.
    # A single rig property drives each constraint influence. No snap/match yet.
    def empty(name,pos):
        e=bpy.data.objects.new(name,None);scene.collection.objects.link(e);e.location=pos;e.empty_display_type='SPHERE';e.empty_display_size=.035;return e
    for key,(upper,lower,target,pole) in CHAINS.items():
        tgt=empty('Target.'+key,target);pl=empty('Pole.'+key,pole)
        p=rig.pose.bones[lower];ik=p.constraints.new('IK');ik.name='IK.'+key;ik.target=tgt;ik.pole_target=pl;ik.chain_count=2;ik.use_stretch=False;ik.iterations=128
        for n in (upper,lower):rig.pose.bones[n].ik_stretch=0
        prop='IK_'+key.replace('.','_');rig[prop]=0.;rig.id_properties_ui(prop).update(min=0.,max=1.)
        d=ik.driver_add('influence').driver;d.type='SCRIPTED';d.expression='mode';v=d.variables.new();v.name='mode';v.type='SINGLE_PROP';v.targets[0].id=rig;v.targets[0].data_path='["'+prop+'"]'
    # Structural and actual evaluated weight audit.
    assert len(arm.bones)==22 and len(CHAINS)==4
    assert all((arm.bones[n].parent.name if arm.bones[n].parent else None)==p for n,p,_,_ in BONES)
    edge_counts={}
    for p in mesh.polygons:
        assert p.area>1e-9
        for e in p.edge_keys:edge_counts[e]=edge_counts.get(e,0)+1
    assert all(n==2 for n in edge_counts.values())
    assert len(mesh.vertices)==len(weights)
    blended=0
    for v in mesh.vertices:
        assert v.groups and abs(sum(g.weight for g in v.groups)-1)<1e-6
        assert all(g.weight>0 and obj.vertex_groups[g.group].name in specs for g in v.groups)
        blended+=len(v.groups)>1
    assert blended>0
    def set_mode(mode):
        for k in CHAINS:rig['IK_'+k.replace('.','_')]=float(mode)
        rig.update_tag();bpy.context.view_layer.update()
    def evaluated():
        bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();r=rig.evaluated_get(dg);o=obj.evaluated_get(dg);m=o.to_mesh()
        try:vs=[Vector(v.co) for v in m.vertices];assert all(math.isfinite(c) for v in vs for c in v)
        finally:o.to_mesh_clear()
        return r,vs
    set_mode(0);r,rest=evaluated();assert max((v-Vector(p)).length for v,p in zip(rest,verts))<1e-5
    for key,(u,l,t,p) in CHAINS.items():
        rig.pose.bones[u].rotation_mode='XYZ';rig.pose.bones[l].rotation_mode='XYZ';rig.pose.bones[u].rotation_euler.x=.18;rig.pose.bones[l].rotation_euler.x=.30
    r,fk=evaluated();assert max((a-b).length for a,b in zip(fk,rest))>.02
    for key,(u,l,t,p) in CHAINS.items():
        assert r.pose.bones[l].constraints[0].influence<1e-6
        assert (r.pose.bones[l].tail-arm.bones[l].tail_local).length>.01
        rig.pose.bones[u].rotation_euler=(0,0,0);rig.pose.bones[l].rotation_euler=(0,0,0)
    # Different reachable target positions for all four chains.
    for key,(u,l,t,p) in CHAINS.items():
        e=bpy.data.objects['Target.'+key];e.location=Vector(t)+Vector((0,-.05,.055))
    set_mode(1)
    def pole_alignment(r,u,l,pole):
        a=r.pose.bones[u].head;pb=r.pose.bones[l];axis=(pb.tail-a).normalized();bend=pb.head-a;direction=Vector(pole)-a
        bend=bend-axis*bend.dot(axis);direction=direction-axis*direction.dot(axis)
        assert bend.length>1e-5 and direction.length>1e-5
        return bend.normalized().dot(direction.normalized())
    def calibrate(key):
        u,l,t,p=CHAINS[key];ik=rig.pose.bones[l].constraints[0];pole=bpy.data.objects['Pole.'+key].location.copy()
        def score(angle):
            ik.pole_angle=(angle+math.pi)%(2*math.pi)-math.pi
            bpy.context.view_layer.update();r=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
            return pole_alignment(r,u,l,pole)
        step=math.tau/32;best=max(((score(i*step),i*step) for i in range(32)),key=lambda v:v[0])
        for _ in range(4):
            step/=4;center=best[1];best=max(((score(center+i*step),center+i*step) for i in range(-4,5)),key=lambda v:v[0])
        assert score(best[1])>.999, (key,best)
        return ik.pole_angle
    angles={key:calibrate(key) for key in CHAINS}
    def check_ik():
        r,iv=evaluated();errs=[];length_errors=[];pole_dots=[];flex=[]
        for key,(u,l,t,p) in CHAINS.items():
            pb=r.pose.bones[l];assert pb.constraints[0].influence>.999999
            target=bpy.data.objects['Target.'+key].matrix_world.translation
            errs.append((r.matrix_world@pb.tail-target).length)
            for n in (u,l):
                b=r.pose.bones[n];length_errors.append(abs((b.tail-b.head).length-b.bone.length))
            pole_dots.append(pole_alignment(r,u,l,bpy.data.objects['Pole.'+key].location))
            flex.append(math.degrees((r.pose.bones[u].tail-r.pose.bones[u].head).angle(pb.tail-pb.head)))
        assert max(errs)<.005,errs
        assert max(length_errors)<.0001,length_errors
        assert min(pole_dots)>.995,pole_dots
        assert all(1<f<155 for f in flex),flex
        return r,iv,errs,length_errors,pole_dots,flex
    r,iv,errs,length_errors,pole_dots,flex=check_ik()
    assert max((a-b).length for a,b in zip(iv,rest))>.02
    # Independently vary all target positions while keeping calibrated pole angles.
    for key,(u,l,t,p) in CHAINS.items():bpy.data.objects['Target.'+key].location=Vector(t)+Vector((0,-.025,.025))
    r2,iv2,e2,l2,d2,f2=check_ik();errs+=e2;length_errors+=l2;pole_dots+=d2;flex+=f2
    # IK to FK match: copy evaluated matrices before disabling constraint.
    matched={n:r2.pose.bones[n].matrix.copy() for u,l,t,p in CHAINS.values() for n in (u,l)}
    set_mode(0)
    for key,(u,l,t,p) in CHAINS.items():
        rig.pose.bones[u].matrix=matched[u];bpy.context.view_layer.update()
        rig.pose.bones[l].matrix=matched[l];bpy.context.view_layer.update()
    rf,vf=evaluated()
    fk_match=max((a-b).length for a,b in zip(vf,iv2));assert fk_match<.0001,fk_match
    # FK to IK match: solve target and plane from the actual FK pose, not rest.
    expected={}
    for key,(u,l,t,p) in CHAINS.items():
        a=rf.pose.bones[u].head.copy();j=rf.pose.bones[l].head.copy();b=rf.pose.bones[l].tail.copy();axis=(b-a).normalized();bend=j-a-axis*(j-a).dot(axis)
        expected[key]=(j,b);bpy.data.objects['Target.'+key].location=b;bpy.data.objects['Pole.'+key].location=j+bend.normalized()*.35
        rig.pose.bones[u].rotation_euler=(0,0,0);rig.pose.bones[l].rotation_euler=(0,0,0)
    set_mode(1)
    for key in CHAINS:calibrate(key)
    rm,vm=evaluated();ik_match=max((getattr(rm.pose.bones[l],part)-expected[key][i]).length for key,(u,l,t,p) in CHAINS.items() for i,part in enumerate(('head','tail')))
    assert ik_match<.0001,ik_match
    ik_match_skin=max((a-b).length for a,b in zip(vf,vm))
    # Restore controls for the normal fixture animation; roll matching remains a diagnostic.
    for key,(u,l,t,p) in CHAINS.items():
        bpy.data.objects['Pole.'+key].location=p;rig.pose.bones[l].constraints[0].pole_angle=angles[key]
    # Actual FK and IK animation controls; deliberately discrete mode switch.
    for frame,mode in [(1,0),(12,0),(24,1),(36,1)]:
        set_mode(mode)
        for key,(u,l,t,p) in CHAINS.items():
            prop='IK_'+key.replace('.','_');rig.keyframe_insert(data_path='["'+prop+'"]',frame=frame)
            for n,ang in [(u,.18),(l,.30)]:
                pb=rig.pose.bones[n];pb.rotation_euler.x=ang if frame==12 else 0;pb.keyframe_insert(data_path='rotation_euler',frame=frame)
            e=bpy.data.objects['Target.'+key];e.location=Vector(t)+Vector((0,-.05,.055 if frame==24 else .025 if frame==36 else 0));e.keyframe_insert(data_path='location',frame=frame)
    # Blender 5 layered action API: set switch curves to CONSTANT, if available.
    action=rig.animation_data.action
    curves=[]
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    switches=[f for f in curves if f.data_path.startswith('["IK_')];assert len(switches)==4
    for f in switches:
        for k in f.keyframe_points:k.interpolation='CONSTANT'
    scene.frame_start=1;scene.frame_end=36;scene.render.fps=24
    def capture():
        rows=[]
        for frame in (1,12,18,24,36):
            scene.frame_set(frame);r,vs=evaluated();mode=0 if frame<24 else 1
            assert all(abs(r.pose.bones[l].constraints[0].influence-mode)<1e-6 for u,l,t,p in CHAINS.values())
            rows.append([list(v) for v in vs])
        return rows
    first=capture();scene.frame_set(24)
    # Three small actual native renders using neutral material and ortho camera.
    cam=bpy.data.objects.new('ReviewCamera',bpy.data.cameras.new('ReviewCamera'));scene.collection.objects.link(cam);cam.location=(2.5,-5,2.0);cam.rotation_euler=(Vector((0,0,.85))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.0;scene.camera=cam
    for name,loc,power in [('Key',(2,-3,4),650),('Fill',(-3,-1,2),350)]:
        light=bpy.data.objects.new(name,bpy.data.lights.new(name,'AREA'));scene.collection.objects.link(light);light.location=loc;light.rotation_euler=(Vector((0,0,.8))-light.location).to_track_quat('-Z','Y').to_euler();light.data.energy=power;light.data.shape='DISK';light.data.size=3
    scene.render.engine='CYCLES';scene.cycles.samples=8;scene.render.resolution_x=192;scene.render.resolution_y=192;scene.render.resolution_percentage=100;scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    native=out/'plain_rig_P01.blend';bpy.ops.wm.save_as_mainfile(filepath=str(native),compress=True);sha=hashlib.sha256(native.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(native),load_ui=False);scene=bpy.context.scene;rig=bpy.data.objects['PlainRig'];obj=bpy.data.objects['PlainBody'];second=capture()
    reopen=max((Vector(a)-Vector(b)).length for row1,row2 in zip(first,second) for a,b in zip(row1,row2));assert reopen<1e-5
    from PIL import Image
    renders=[]
    for frame in (1,12,24):
        scene.frame_set(frame);path=out/f'pose_{frame:02d}.png';scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        im=Image.open(path).convert('RGBA');assert im.size==(192,192);alpha=im.getchannel('A');assert alpha.getbbox() and alpha.getextrema()==(0,255)
        renders.append(hashlib.sha256(path.read_bytes()).hexdigest())
    assert len(set(renders))==3
    result=dict(status='PASS',scope='generic disconnected closed-shell mannequin; no anatomy fit, fingers, full joint limits, general IK/FK snap or character art',bones=len(BONES),ik_chains=len(CHAINS),vertices=len(verts),faces=len(faces),shells=len(shells),weighted_vertices=len(weights),blended_vertices=blended,max_ik_m=max(errs),max_bone_m=max(length_errors),pole_direction_dots=pole_dots,flex_deg=flex,fk_match_skin_m=fk_match,ik_match_joint_m=ik_match,ik_match_skin_m=ik_match_skin,reopen_m=reopen,native_bytes=native.stat().st_size,native_sha256=sha,renders=renders)
    (out/'qa.json').write_text(json.dumps(result,indent=2));print('TWO_PLAIN_RIG_P01 '+json.dumps(result,separators=(',',':')),flush=True)

class PlainRigTest(unittest.TestCase):
    def test_blueprint(self):
        self.assertEqual(len(BONES),22);self.assertEqual(len({n for n,p,a,b in BONES}),22)
        seen=set()
        for n,p,a,b in BONES:
            self.assertTrue(p is None or p in seen);self.assertNotEqual(a,b);seen.add(n)
        self.assertEqual(len(CHAINS),4)
    def test_native(self):
        with tempfile.TemporaryDirectory() as root:
            out=Path(root)/'output';p=subprocess.run([sys.executable,'-I',str(Path(__file__).resolve()),str(out)],capture_output=True,text=True,timeout=180)
            self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-9000:]);self.assertTrue((out/'plain_rig_P01.blend').is_file());self.assertEqual(json.loads((out/'qa.json').read_text())['status'],'PASS');print('\n'.join(l for l in p.stdout.splitlines() if l.startswith('TWO_PLAIN_RIG_P01 ')),flush=True)

if __name__=='__main__':
    if len(sys.argv)==2 and not sys.argv[1].startswith('-'):build(sys.argv[1])
    else:unittest.main()
