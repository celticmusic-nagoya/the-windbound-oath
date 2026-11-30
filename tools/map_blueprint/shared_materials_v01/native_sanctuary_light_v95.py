"""V95 candidate lane: sanctuary stone weathering (moss/damp/grime overlay on existing ruin shaders) + canopy light shafts (local volume).
Built on SHA-locked V94 native; existing node chains kept and extended, no geometry deleted.
Usage: blender -b SRC.blend --python native_sanctuary_light_v95.py -- OUTDIR [--views a,b] [--res 50] [--spp 16] [--before] [--save]
Final defaults = director-review candidate settings. Anchors/views identical to native_forest_floor_v94.py, plus closeup_stone/aerial.
"""
import bpy, sys, json, time, hashlib, math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
argv=sys.argv[sys.argv.index('--')+1:]
scene=bpy.context.scene; cam=scene.camera
EYE = Vector((78.17052459716797, -80.77701568603516, 29.82533073425293))
ALTAR = Vector((93.94316101074219, -93.07432556152344, 30.988130569458008))
A_, B_ = Vector((-205, 140)), Vector((90, -90))
FWD = (ALTAR - EYE).to_2d().normalized(); PERP = Vector((-FWD.y, FWD.x))
C0 = ALTAR.to_2d(); FD = -FWD; FDP = Vector((-FD.y, FD.x))
U = (B_ - A_).normalized(); N_ = Vector((-U.y, U.x)); LEN = (B_ - A_).length
def world_bvh(objs):
    verts=[];polys=[]
    for o in objs:
        mw=o.matrix_world;b=len(verts);verts+=[mw@v.co for v in o.data.vertices];polys+=[[b+i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts,polys)
GROUND=world_bvh([bpy.data.objects[n] for n in ('A3 provisional reconstructed terrain','V58_SCENIC_ONLY_terrain_extension','V77_SCENIC_ONLY_FAR_RELIEF')])
def ground(x,y):
    h=GROUND.ray_cast(Vector((x,y,300)),Vector((0,0,-1)),400); return (h[0].z,h[1]) if h[0] else (None,None)
def meander(a):
    fade=max(0.,min(1.,(LEN-a)/9.0)); return (1.1*math.sin(.23*a)+.5*math.sin(.61*a+1.3))*fade
def eye_at(p2,h=1.7):
    g=ground(p2.x,p2.y)[0]; return Vector((p2.x,p2.y,(g if g is not None else EYE.z-1.7)+h))
gT=max(ground(*(C0+FD*math.cos(q)*r+FDP*math.sin(q)*r))[0] for r in (0,2,4.4) for q in [i*math.tau/12 for i in range(12)])+.32
a_tl=LEN-9; tl=A_+U*a_tl+N_*meander(a_tl); cl=C0+FD*9.0+FDP*7.5
VIEWS={
 'matched':(EYE,ALTAR,22),
 'player_eye':(eye_at(EYE.to_2d()-FWD*12),eye_at(EYE.to_2d()+FWD*14,1.5),28),
 'trail_low':(eye_at(tl,1.05),eye_at(A_+U*(LEN-1)+N_*meander(LEN-1),.6),24),
 'side':(eye_at(C0+PERP*14),ALTAR,24),
 'altar_oblique':(Vector((*(C0+FD*10.5+FDP*3.5),gT+6.2)),Vector((C0.x,C0.y,gT+.9)),24),
 'clearing_low':(eye_at(cl,.9),eye_at(C0+FDP*2.0,.5),26),
 'closeup_stone':(eye_at(C0+FD*3.2+FDP*2.4,1.2),Vector((C0.x+FDP.x*.5,C0.y+FDP.y*.5,gT+1.0)),35),
 'aerial':(Vector((*(C0+FD*38+FDP*20),gT+34)),Vector((C0.x,C0.y,gT)),24),
}
def set_view(n):
    p,t,l=VIEWS[n]; cam.data.type='PERSP'; cam.location=p; cam.rotation_euler=(t-p).to_track_quat('-Z','Y').to_euler(); cam.data.lens=l; cam.data.clip_start=.05; cam.data.clip_end=600
def render(path,res=50,spp=16):
    r=scene.render; r.resolution_percentage=res; scene.cycles.samples=spp; scene.cycles.use_denoising=True; r.film_transparent=False
    r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.filepath=path; bpy.ops.render.render(write_still=True)

out=Path(argv[0]); out.mkdir(parents=True,exist_ok=True)
def opt(k,d): return argv[argv.index(k)+1] if k in argv else d
SEL=opt('--views','matched,altar_oblique,closeup_stone,side').split(','); RES=int(opt('--res','50')); SPP=int(opt('--spp','16'))
LOCK='e369bdbab0c6301c0168a74fb1082ca850e1f8f0f5a5e6ca9bd805cb74898600'
assert bpy.app.version[:3]==(5,3,0)
assert hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()==LOCK
QA={'lane':'V95 sanctuary weathering + canopy shafts','source_sha256':LOCK,'views':SEL,'res':RES,'spp':SPP,'secs':{}}
def rr(tag):
    for v in SEL:
        set_view(v); t=time.time(); render(str(out/f'{tag}_{v}.png'),RES,SPP); QA['secs'][f'{tag}_{v}']=round(time.time()-t,1)
if '--before' in argv: rr('v94')
GT=gT
# ---------------- stone weathering
moss_c=bpy.data.images['moss_tile_basecolor']; moss_n=bpy.data.images['moss_tile_normal']
def weather(mn, amount=1.0):
    m=bpy.data.materials[mn]; nt=m.node_tree; N=nt.nodes; L=nt.links
    bs=next(n for n in N if n.type=='BSDF_PRINCIPLED')
    def node(t,x,y,**kw):
        n=N.new(t); n.location=(x,y); n.label='V95'; [setattr(n,k,v) for k,v in kw.items()]; return n
    def src(sock, default):
        if sock.is_linked: return sock.links[0].from_socket
        c=node('ShaderNodeRGB' if sock.type=='RGBA' else 'ShaderNodeValue',-900,0); c.outputs[0].default_value=default if sock.type!='RGBA' else sock.default_value; return c.outputs[0]
    col0=src(bs.inputs['Base Color'],None); rou0=src(bs.inputs['Roughness'],bs.inputs['Roughness'].default_value)
    nrm0=bs.inputs['Normal'].links[0].from_socket if bs.inputs['Normal'].is_linked else None
    geo=node('ShaderNodeNewGeometry',-1400,-600); sz=node('ShaderNodeSeparateXYZ',-1200,-600); L.new(geo.outputs['Normal'],sz.inputs[0])
    up=node('ShaderNodeMapRange',-1000,-600); up.inputs['From Min'].default_value=.18; up.inputs['From Max'].default_value=.85; L.new(sz.outputs['Z'],up.inputs['Value'])
    pz=node('ShaderNodeSeparateXYZ',-1200,-900); L.new(geo.outputs['Position'],pz.inputs[0])
    bot=node('ShaderNodeMapRange',-1000,-900); bot.inputs['From Min'].default_value=GT-.4; bot.inputs['From Max'].default_value=GT+1.6; bot.inputs['To Min'].default_value=1; bot.inputs['To Max'].default_value=0; L.new(pz.outputs['Z'],bot.inputs['Value'])
    nz=node('ShaderNodeTexNoise',-1200,-1200); nz.inputs['Scale'].default_value=.85; nz.inputs['Detail'].default_value=10; nz.inputs['Roughness'].default_value=.62; L.new(geo.outputs['Position'],nz.inputs['Vector'])
    pa=node('ShaderNodeMapRange',-1000,-1200); pa.inputs['From Min'].default_value=.40; pa.inputs['From Max'].default_value=.60; L.new(nz.outputs['Fac'],pa.inputs['Value'])
    pb=node('ShaderNodeMapRange',-1000,-1450); pb.inputs['From Min'].default_value=.55; pb.inputs['From Max'].default_value=.66; L.new(nz.outputs['Fac'],pb.inputs['Value'])
    m1=node('ShaderNodeMath',-800,-700,operation='MULTIPLY'); L.new(up.outputs[0],m1.inputs[0]); L.new(pa.outputs[0],m1.inputs[1])
    m2=node('ShaderNodeMath',-800,-950,operation='MULTIPLY'); L.new(bot.outputs[0],m2.inputs[0]); L.new(pa.outputs[0],m2.inputs[1])
    m3=node('ShaderNodeMath',-800,-1250,operation='MULTIPLY'); L.new(pb.outputs[0],m3.inputs[0]); m3.inputs[1].default_value=.55
    mx=node('ShaderNodeMath',-600,-800,operation='MAXIMUM'); L.new(m1.outputs[0],mx.inputs[0]); L.new(m2.outputs[0],mx.inputs[1])
    mx2=node('ShaderNodeMath',-450,-900,operation='MAXIMUM'); L.new(mx.outputs[0],mx2.inputs[0]); L.new(m3.outputs[0],mx2.inputs[1])
    # joint/crevice moss from existing engraving height map (platform) and convex-edge wear
    hn=next((n for n in N if n.type=='TEX_IMAGE' and n.name=='V90_Engraving_Height'),None)
    if hn:
        jr=node('ShaderNodeMapRange',-800,-1500); jr.inputs['From Min'].default_value=.45; jr.inputs['From Max'].default_value=.20; L.new(hn.outputs['Color'],jr.inputs['Value'])
        jm=node('ShaderNodeMath',-650,-1500,operation='MULTIPLY'); L.new(jr.outputs[0],jm.inputs[0]); jm.inputs[1].default_value=.9
        mx3=node('ShaderNodeMath',-400,-1000,operation='MAXIMUM'); L.new(mx2.outputs[0],mx3.inputs[0]); L.new(jm.outputs[0],mx3.inputs[1]); mx2=mx3
    mask=node('ShaderNodeMath',-300,-900,operation='MULTIPLY',use_clamp=True); L.new(mx2.outputs[0],mask.inputs[0]); mask.inputs[1].default_value=amount
    # vertical rain streaks: Z-stretched noise darkens vertical faces only
    sm=node('ShaderNodeMapping',-1200,-2000); sm.inputs['Scale'].default_value=(5,5,.35); L.new(geo.outputs['Position'],sm.inputs['Vector'])
    sn=node('ShaderNodeTexNoise',-1000,-2000); sn.inputs['Scale'].default_value=1.4; sn.inputs['Detail'].default_value=4; L.new(sm.outputs[0],sn.inputs['Vector'])
    sr=node('ShaderNodeMapRange',-800,-2000); sr.inputs['From Min'].default_value=.5; sr.inputs['From Max'].default_value=.72; L.new(sn.outputs['Fac'],sr.inputs['Value'])
    vf=node('ShaderNodeMath',-800,-2200,operation='SUBTRACT',use_clamp=True); vf.inputs[0].default_value=1; L.new(up.outputs[0],vf.inputs[1])
    st=node('ShaderNodeMath',-600,-2100,operation='MULTIPLY'); L.new(sr.outputs[0],st.inputs[0]); L.new(vf.outputs[0],st.inputs[1])
    st2=node('ShaderNodeMath',-450,-2100,operation='MULTIPLY'); L.new(st.outputs[0],st2.inputs[0]); st2.inputs[1].default_value=.6
    tc=node('ShaderNodeTexCoord',-1400,-1700); mp=node('ShaderNodeMapping',-1200,-1700); mp.inputs['Scale'].default_value=(1.6,1.6,1.6); L.new(tc.outputs['Object'],mp.inputs['Vector'])
    mc=node('ShaderNodeTexImage',-1000,-1700,image=moss_c,projection='BOX',projection_blend=.35); L.new(mp.outputs[0],mc.inputs[0])
    hs=node('ShaderNodeHueSaturation',-750,-1700); hs.inputs['Saturation'].default_value=1.25; hs.inputs['Value'].default_value=1.05; L.new(mc.outputs['Color'],hs.inputs['Color'])
    # stone: darker, greyer-green, damp at base
    tint=node('ShaderNodeMix',-600,-200,data_type='RGBA',blend_type='MULTIPLY'); tint.inputs['Factor'].default_value=1.0; L.new(col0,tint.inputs['A']); tint.inputs['B'].default_value=(.70,.71,.63,1)
    damp=node('ShaderNodeMix',-450,-250,data_type='RGBA',blend_type='MULTIPLY'); L.new(bot.outputs[0],damp.inputs['Factor']); L.new(tint.outputs['Result'],damp.inputs['A']); damp.inputs['B'].default_value=(.55,.56,.50,1)
    streak=node('ShaderNodeMix',-330,-260,data_type='RGBA',blend_type='MULTIPLY'); L.new(st2.outputs[0],streak.inputs['Factor']); L.new(damp.outputs['Result'],streak.inputs['A']); streak.inputs['B'].default_value=(.34,.35,.30,1)
    fin=node('ShaderNodeMix',-200,-200,data_type='RGBA'); L.new(mask.outputs[0],fin.inputs['Factor']); L.new(streak.outputs['Result'],fin.inputs['A']); L.new(hs.outputs['Color'],fin.inputs['B'])
    L.new(fin.outputs['Result'],bs.inputs['Base Color'])
    rm=node('ShaderNodeMix',-200,-400); L.new(mask.outputs[0],rm.inputs['Factor']); L.new(rou0,rm.inputs['A']); rm.inputs['B'].default_value=.93; L.new(rm.outputs['Result'],bs.inputs['Roughness'])
    # moss pile bump on top of existing normal chain
    h=node('ShaderNodeMath',-450,-1100,operation='MULTIPLY'); L.new(mask.outputs[0],h.inputs[0]); L.new(nz.outputs['Fac'],h.inputs[1])
    bp=node('ShaderNodeBump',-150,-600); bp.inputs['Strength'].default_value=.45; bp.inputs['Distance'].default_value=.02; L.new(h.outputs[0],bp.inputs['Height'])
    if nrm0: L.new(nrm0,bp.inputs['Normal'])
    L.new(bp.outputs['Normal'],bs.inputs['Normal'])
    return mn
QA['weathered']=[weather(n,a) for n,a in (('V90_engraving_V81_ruin_platform',.85),('V90_engraving_V81_ruin_posts',1.0),('V90_engraving_V81_ruin_back',1.0),('V84_baked_V81_ruin_rubble',1.1),('V57_stone_proxy',1.0))]
# ---------------- canopy light shafts: local volume around approach + sanctuary
c=(EYE.to_2d()+ALTAR.to_2d())/2
bpy.ops.mesh.primitive_cube_add(size=1,location=(c.x,c.y,GT+12)); vol=bpy.context.active_object; vol.name='V95_canopy_shaft_volume'; vol.scale=(80,80,30)
vm=bpy.data.materials.new('V95_shaft_volume'); vm.use_nodes=True; vn=vm.node_tree; vn.nodes.remove(vn.nodes['Principled BSDF'])
pv=vn.nodes.new('ShaderNodeVolumePrincipled'); pv.inputs['Density'].default_value=float(opt('--dens','0.02')); pv.inputs['Anisotropy'].default_value=.65; pv.inputs['Color'].default_value=(.92,.96,.88,1)
vn.links.new(pv.outputs[0],vn.nodes['Material Output'].inputs['Volume']); vol.data.materials.append(vm)
vol.visible_shadow=False
for o in bpy.context.scene.objects:
    if o.type=='LIGHT' and o.data.type=='AREA' and o.name!='V57_warm_canopy_opening': o.visible_volume_scatter=False
sun=bpy.data.objects['Sun']; sun.data.energy=float(opt('--sun','9')); sun.data.color=(1.0,.88,.68)
import math
d=(sun.matrix_world.to_3x3()@Vector((0,0,-1))).normalized(); SE=float(opt('--shaft','11000')); shafts=[]
tg=[(C0,0.0),(C0+FDP*6+FD*2,0.3),((EYE.to_2d()+ALTAR.to_2d())/2+PERP*3,0.6),(C0-FDP*7+FD*5,0.9)]
for i,(t2,ph) in enumerate(tg):
    g=ground(t2.x,t2.y)[0] or GT; tgt=Vector((t2.x,t2.y,g)); pos=tgt-d*(float(opt('--shaftlen','14'))*(.6 if i==0 else 1.0))
    ld=bpy.data.lights.new(f'V95_canopy_shaft_{i}','SPOT'); ld.energy=SE*(1-.25*ph); ld.spot_size=math.radians(14); ld.spot_blend=.9; ld.shadow_soft_size=.25; ld.color=(1.0,.86,.62)
    ld.use_nodes=True; ln=ld.node_tree; em=next(n for n in ln.nodes if n.type=='EMISSION')
    tcn=ln.nodes.new('ShaderNodeTexCoord'); mpn=ln.nodes.new('ShaderNodeMapping'); mpn.inputs['Scale'].default_value=(9,9,9); mpn.inputs['Location'].default_value=(i*3.1,i*1.7,0)
    nzn=ln.nodes.new('ShaderNodeTexNoise'); nzn.inputs['Scale'].default_value=1.0; nzn.inputs['Detail'].default_value=6; nzn.inputs['Roughness'].default_value=.55
    mrn=ln.nodes.new('ShaderNodeMapRange'); mrn.inputs['From Min'].default_value=.46; mrn.inputs['From Max'].default_value=.60; mrn.inputs['To Min'].default_value=.05
    ln.links.new(tcn.outputs['Normal'],mpn.inputs['Vector']); ln.links.new(mpn.outputs[0],nzn.inputs['Vector']); ln.links.new(nzn.outputs['Fac'],mrn.inputs['Value']); ln.links.new(mrn.outputs[0],em.inputs['Strength'])
    lo=bpy.data.objects.new(ld.name,ld); bpy.context.scene.collection.objects.link(lo); lo.location=pos; lo.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); shafts.append([round(x,2) for x in pos])
QA['shafts']={'energy':SE,'positions':shafts,'dir':[round(x,3) for x in d]}
QA['volume']={'density':pv.inputs['Density'].default_value,'size':list(vol.scale),'sun_energy':sun.data.energy}
bpy.context.scene.view_settings.exposure=float(opt('--exp','0.55')); QA['exposure']=bpy.context.scene.view_settings.exposure
rr('v95')
if '--save' in argv:
    p=out/'v95_sanctuary_light.blend'; bpy.ops.wm.save_as_mainfile(filepath=str(p),compress=True); QA['native_sha256']=hashlib.sha256(p.read_bytes()).hexdigest(); QA['native_bytes']=p.stat().st_size
json.dump(QA,open(out/'qa_v95.json','w'),indent=1); print('QA',json.dumps(QA))
