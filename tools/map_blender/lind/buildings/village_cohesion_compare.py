"""BUILD x HOME village material-cohesion comparison (TWO-MAP-COMPLETION-20261210 §2B, MAP-HQ #356 7577444532).

Same scene, same camera and light: HOME (exact #355 candidate, CC0 textures packed by the qualified HOME
restore) + BUILD kit inn / shop / house_a / house_b (exact kit generator, peaceful state).
  A  = kit materials as generated (wall: yellow_stone_wall tinted warm; slate from kit config)
  B  = kit limestone / slate family aligned to the measured HOME albedo, keeping each building's own
       relative deviation (no single flat colour), its silhouette, stone pattern scale, weathering,
       roof geometry, doors/anchors/collision and transforms unchanged. Only a per-building, per-family
       linear multiply is inserted in front of Base Color of the kit's own materials.
Albedo is measured from flat emission renders (Base Color routed to emission, black world) with
per-building and per-material-family masks; colour distance is CIE76 delta E in Lab (D65).
Comparison lineup positions are local and non-canonical. Technical evidence only (no G2/adoption).
Kit defaults (kit_materials.py) are not modified. Native .blend is not uploaded.
"""
import hashlib,json,math,os,sys,urllib.request
from pathlib import Path
HERE=Path(__file__).resolve().parent
OUT=Path(sys.argv[sys.argv.index("--")+1]);HOME_BLEND=Path(sys.argv[sys.argv.index("--")+2]);HOME_LEDGER=Path(sys.argv[sys.argv.index("--")+3]);HOME_TOOLS=Path(sys.argv[sys.argv.index("--")+4])
SMOKE=os.environ.get("BUILD_COHESION_SMOKE")=="1"
TEX=OUT/"tex";TEX.mkdir(parents=True,exist_ok=False)
os.environ["LIND_BUILD_TEX"]=str(TEX)       # kit_materials resolves TEX_DIR at import
# yellow_stone_wall: Poly Haven CC0-1.0 (author Son Nguyen), PR #309 ledger id ph_yellow_stone_wall; 1k PNG bytes pinned here.
KIT_TEX={"yellow_stone_wall_diff_1k.png":"2100bac0e46a9f7924d61227210e5c9345db61e7ac2c97fc06d7faa2825dcc99",
         "yellow_stone_wall_rough_1k.png":"46cf0d1b5ee6b763c73643284253bceb2025cdbe8d612499ad02dca7653f2ffc",
         "yellow_stone_wall_nor_gl_1k.png":"bb5ac423049296a0329609cafa739dd78417111341f700d0da01c4b90f973876"}
def fetch(url,name,sha):
    with urllib.request.urlopen(url,timeout=60) as r:data=r.read(20*1024*1024+1)
    assert len(data)<=20*1024*1024 and hashlib.sha256(data).hexdigest()==sha,("TEXTURE_SHA_MISMATCH",name)
    (TEX/name).write_bytes(data);return dict(name=name,sha256=sha,bytes=len(data))
texrows=[fetch("https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/yellow_stone_wall/"+n,n,s) for n,s in KIT_TEX.items()]
led=json.loads(HOME_LEDGER.read_text());assert led["license"]=="CC0-1.0"
for n,v in led["files"].items():
    a=n.split("_diff_")[0] if "_diff_" in n else n.split("_nor_gl_")[0] if "_nor_gl_" in n else n.split("_rough_")[0]
    texrows.append(fetch(led["url_template"].format(asset=a,file=n),n,v["sha256"]))
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HOME_TOOLS))
import build_village_buildings as kit
import restore_home_textures_lod_input as homepack
KIT_KEYS=("inn","shop","house_a","house_b")
FAMILIES={"WALL":"MAT_STONE_RUBBLE_LIMESTONE_A","QUOIN":"MAT_STONE_QUOIN_DRESSED_A","SLATE":"MAT_SLATE_BLUEGRAY_A","TIMBER":"MAT_TIMBER_OAK_WEATHERED_A","DOOR":"MAT_DOOR_PLANK_A"}
ALIGN=("WALL","QUOIN","SLATE")   # HQ scope: limestone / slate family; timber/door measured only
RES=(800,400) if SMOKE else (1600,800);SPP=4 if SMOKE else 48;ASPP=2 if SMOKE else 8
def log(k,d):print(k,json.dumps(d),flush=True)
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def lin2lab(rgb):
    M=np.array([[.4124,.3576,.1805],[.2126,.7152,.0722],[.0193,.1192,.9505]]);xyz=rgb@M.T/np.array([.95047,1.,1.08883])
    f=np.where(xyz>.008856,np.cbrt(xyz),7.787*xyz+16/116);return np.stack([116*f[...,1]-16,500*(f[...,0]-f[...,1]),200*(f[...,1]-f[...,2])],-1)
def to_lin(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def family(m):
    if m is None:return None
    base=m.name.split(".")[0]
    return next((k for k,v in FAMILIES.items() if base==v),None)
def main():
    # 1) HOME: exact source, qualified texture restore/pack (temporary candidate)
    cand=homepack.run(HOME_BLEND,HOME_LEDGER,OUT/"home",render_views=False)
    # 2) kit lineup (existing lineup spacing rule), HOME first
    kit.reset_scene();cfg,info=kit.kit_config.load_config(kit.REPO)
    diag=Vector((math.cos(math.radians(-45)),math.sin(math.radians(-45)),0));pos=0.0;prev=0.0
    groups={};mats={}
    r_home=.5*math.hypot(9.7,7.5)*.82;home_off=diag*0.0;pos=r_home;prev=r_home
    for bk in KIT_KEYS:
        sp=kit.kit_config.BUILDINGS[bk];r=.5*math.hypot(sp["w"],sp["d"])*.82;pos+=prev+r+1.0
        B=kit.Building(bk,cfg,"peaceful",offset=tuple(diag*pos));B.build();objs=B.emit();prev=r
        groups[bk]=[o for o in objs if o.type=="MESH"];mats[bk]=set(m for o in groups[bk] for m in o.data.materials if m)
    with bpy.data.libraries.load(str(cand),link=False) as (src,dst):dst.objects=[n for n in src.objects if n.startswith("GEO_AIDANHOUSE_")]
    home=[o for o in dst.objects if o and o.type=="MESH"]
    for o in home:bpy.context.scene.collection.objects.link(o);o.location=tuple(home_off)
    groups["HOME"]=home;mats["HOME"]=set(m for o in home for m in o.data.materials if m)
    allm=[o for g in groups.values() for o in g]
    kit.setup_render(cfg,*RES,SPP);kit.add_lighting("peaceful");sc=bpy.context.scene
    sc.render.threads_mode="AUTO";sc.view_settings.view_transform="Standard";sc.view_settings.look="None"
    cam_info=kit.frame_camera(cfg,allm,*RES,margin=1.04)
    gr=[o for o in sc.objects if o.name.startswith("STG_ground")]
    log("COHESION_SCENE",dict(kit_keys=KIT_KEYS,tris={k:sum(len(p.vertices)-2 for o in g for p in o.data.polygons) for k,g in groups.items()},
                              textures=texrows,home_candidate_sha256=sha(cand),kit_contract=info.get("home_contract_sha256")))
    (OUT/"render").mkdir()
    def render(name,spp=None):
        sc.cycles.samples=spp or SPP;p=OUT/"render"/(name+".png");sc.render.filepath=str(p);bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(str(p),check_existing=False);w,h=im.size;a=np.empty(w*h*4,np.float32);im.pixels.foreach_get(a);bpy.data.images.remove(im)
        return a.reshape(h,w,4),sha(p)
    def albedo_pass(tag):
        """Flat Base Color emission + masks; returns per building/family mean linear albedo."""
        world=sc.world.node_tree.nodes["Background"];wv=(tuple(world.inputs[0].default_value),world.inputs[1].default_value);world.inputs[1].default_value=0
        hidden={o.name:o.hide_render for o in sc.objects}
        for o in sc.objects:
            if o.type=="LIGHT" or o.name.startswith("STG_"):o.hide_render=True
        states=[]
        def reroute(fn):
            for m in {m for o in allm for m in o.data.materials if m}:
                t=m.node_tree;out=next((n for n in t.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output),None)
                if out is None:continue
                old=out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
                em=t.nodes.new("ShaderNodeEmission");fn(m,t,em);t.links.new(em.outputs[0],out.inputs["Surface"]);states.append((t,out,old,em))
        def restore():
            for t,out,old,em in states:
                t.nodes.remove(em)
                if old is not None:t.links.new(old,out.inputs["Surface"])
            states.clear()
        def base_to_em(m,t,em):
            bs=next((n for n in t.nodes if n.type=="BSDF_PRINCIPLED"),None)
            if bs is None:em.inputs["Color"].default_value=(0,0,0,1);return
            s=bs.inputs["Base Color"]
            if s.is_linked:t.links.new(s.links[0].from_socket,em.inputs["Color"])
            else:em.inputs["Color"].default_value=s.default_value
        reroute(base_to_em);alb,_=render("ALBEDO_"+tag,ASPP);restore();A=to_lin(alb[...,:3])
        fam_mask={}
        for f in FAMILIES:
            reroute(lambda m,t,em,f=f:em.inputs["Color"].__setattr__("default_value",(1,1,1,1) if family(m)==f else (0,0,0,1)))
            img,_=render("MASKF_%s_%s"%(f,tag),1);restore();fam_mask[f]=img[...,0]>.5
        reroute(lambda m,t,em:em.inputs["Color"].__setattr__("default_value",(1,1,1,1)))
        bmask={}
        for b,objs in groups.items():
            for o in allm:o.hide_render=o not in objs
            img,_=render("MASKB_%s_%s"%(b,tag),1);bmask[b]=img[...,0]>.5
        for o in allm:o.hide_render=False
        restore()
        for o in sc.objects:
            if o.name in hidden:o.hide_render=hidden[o.name]
        world.inputs[0].default_value=wv[0];world.inputs[1].default_value=wv[1]
        res={}
        for b in groups:
            res[b]={}
            for f in FAMILIES:
                m=bmask[b]&fam_mask[f]
                if m.sum()>=50:res[b][f]=dict(pixels=int(m.sum()),mean=A[m].mean(0).tolist(),lab=lin2lab(A[m].mean(0)).tolist())
        return res
    def de(a,b):return float(np.linalg.norm(np.array(a)-np.array(b)))
    def report(res,tag):
        rows={}
        for f in FAMILIES:
            if f not in res["HOME"]:continue
            labs={b:res[b][f]["lab"] for b in KIT_KEYS if f in res[b]}
            rows[f]=dict(dE_to_HOME={b:de(l,res["HOME"][f]["lab"]) for b,l in labs.items()},
                         kit_spread_dE=max([de(labs[a],labs[b]) for a in labs for b in labs] or [0]))
        log("COHESION_ALBEDO",dict(variant=tag,per_building=res,summary=rows));return rows
    resA=albedo_pass("A");sumA=report(resA,"A");litA,shaA=render("LIT_A")
    # B: per-building per-family multiply = HOME mean * (building / kit-mean) / building  (keeps relative deviation)
    applied={}
    for f in ALIGN:
        if f not in resA["HOME"]:continue
        kitb={b:np.array(resA[b][f]["mean"]) for b in KIT_KEYS if f in resA[b]}
        if not kitb:continue
        kmean=np.mean(list(kitb.values()),0);home_m=np.array(resA["HOME"][f]["mean"])
        for b,v in kitb.items():
            mul=(home_m*(v/kmean))/v;applied.setdefault(b,{})[f]=mul.tolist()
            for m in mats[b]:
                if family(m)!=f:continue
                t=m.node_tree;bs=next(n for n in t.nodes if n.type=="BSDF_PRINCIPLED");s=bs.inputs["Base Color"]
                mx=t.nodes.new("ShaderNodeMix");mx.data_type="RGBA";mx.blend_type="MULTIPLY";mx.inputs["Factor"].default_value=1;mx.name="COHESION_B_MULTIPLY"
                mx.inputs["B"].default_value=(*mul.tolist(),1)
                if s.is_linked:t.links.new(s.links[0].from_socket,mx.inputs["A"])
                else:mx.inputs["A"].default_value=s.default_value
                t.links.new(mx.outputs["Result"],s)
    log("COHESION_B_MULTIPLIERS",applied)
    resB=albedo_pass("B");sumB=report(resB,"B");litB,shaB=render("LIT_B")
    # street-level view along the lineup (same for A/B is not possible after edit; B only, A from lineup)
    summary=dict(scope="BUILD_HOME_COHESION_COMPARISON_NOT_G2_NOT_ADOPTION",smoke=SMOKE,render=dict(res=RES,spp=SPP,albedo_spp=ASPP,view="Standard"),
                 camera=cam_info,textures=texrows,home_blend_sha256=sha(HOME_BLEND),kit_contract=info.get("home_contract_sha256"),
                 lit=dict(A=shaA,B=shaB),albedo=dict(A=resA,B=resB),summary=dict(A=sumA,B=sumB),multipliers_B=applied,
                 unchanged=["silhouette","stone pattern scale/UV","weathering/soot nodes","roof geometry","doors/anchors/collision","transforms","kit_materials.py defaults"],
                 lineup_positions="local comparison only, not canonical")
    work=OUT/"COHESION_B_UNAPPROVED.blend";bpy.ops.wm.save_as_mainfile(filepath=str(work),compress=True);summary["work_blend_sha256"]=sha(work)
    bpy.ops.wm.open_mainfile(filepath=str(work),load_ui=False,use_scripts=False)
    n=sum(1 for m in bpy.data.materials if m.node_tree and "COHESION_B_MULTIPLY" in m.node_tree.nodes);summary["reopen_b_multiply_nodes"]=n;assert n>0
    (OUT/"COHESION_SUMMARY.json").write_text(json.dumps(summary,indent=1));print("COHESION_COMPLETE",flush=True)
main()
