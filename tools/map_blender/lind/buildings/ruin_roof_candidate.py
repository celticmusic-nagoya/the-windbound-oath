"""Provisional aftermath roof collapse candidate; existing public kit only.
Retains masonry and all non-roof buffers, with no new world placement or native publication.
"""
import copy
import inspect
import json
import math
import sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_village_buildings as kit
import state_fixed_candidate as fixed
import state_render_candidate as render

ORIGINAL=kit.KR.gable_roof
ROOF=("slates","roof_timber","ridge")
SIG=inspect.signature(ORIGINAL)


def collapsed_roof(*args,**kwargs):
    b=SIG.bind(*args,**kwargs)
    b.apply_defaults()
    a=b.arguments
    if a["state"]!="ruin":
        return ORIGINAL(*args,**kwargs)
    # Consume exactly the original RNG sequence in scratch buffers, so downstream
    # openings, props, anchors, etc. retain the legacy ruin generation.
    parts=a["parts"]
    scratch=dict(parts)
    for key in ROOF:
        src=parts[key]
        dst=kit.KG.MeshBuilder(src.name,uv_scale=src.uv_scale)
        dst.M=src.M.copy()
        scratch[key]=dst
    oldstats=a["stats"]
    a["parts"]=scratch
    a["stats"]=copy.deepcopy(oldstats)
    result=ORIGINAL(*b.args,**b.kwargs)
    # No elevated loose slate sheets or floating ridge/batten spans.
    # Broken rafter roots start at the original eave and extend just past the wall plate.
    rc=a["cfg"]["roof"]
    pitch=math.radians(a["pitch_deg"])
    rw,rh=rc["rafter_section"]
    L=a["eave"]+a["s"]/math.cos(pitch)
    x0,x1=a["x0"],a["x1"]
    n=max(2,int(round((x1-x0)/rc["rafter_spacing"]))+1)
    count=0
    if a["rafters"]:
        for sig in a["sides"]:
            up=Vector((0,-sig*math.cos(pitch),math.sin(pitch)))
            normal=Vector((0,sig*math.sin(pitch),math.cos(pitch)))
            start=Vector((0,sig*(a["s"]+a["eave"]*math.cos(pitch)),a["he"]-a["eave"]*math.sin(pitch)))
            for i in range(n):
                x=x0+rw/2+(x1-x0-rw)*i/(n-1)
                h=kit.KR._hash01(x,sig,19)
                if h<.23:
                    continue
                length=min(L*.82,a["eave"]+(L-a["eave"])*(.12+.26*h))
                if length<=a["eave"]:
                    continue
                c=start+up*(length/2)+normal*(rh/2)+Vector((x,0,0))
                if a["skip"] and a["skip"](a["ML"]@c):
                    continue
                kit.KG.box(parts["roof_timber"],c,(rw,length,rh),a["mats"]["charred"],
                           axes=(Vector((1,0,0)),up,normal),rand=h,ML=a["ML"],uv_scale=1.2)
                count+=1
    if oldstats is not None:
        oldstats["rafters"]=oldstats.get("rafters",0)+count
    return result


def capture(key, state, fn, cfg):
    kit.KR.gable_roof=fn
    kit.reset_scene()
    b=kit.Building(key,cfg,state); b.build()
    return ({k:fixed.digest(fixed.snapshot(v,b.mats,False)) for k,v in b.parts.items()},
            {k:len(b.parts[k].faces) for k in ROOF},
            repr((b.anchors,b.collisions,b.fx,b.lights)))


def main(root):
    cfg,info=kit.kit_config.load_config(kit.REPO)
    assert not info["fallback_used"]
    try:
        for key in ("inn","shop","house_a","house_b","house_c","storage"):
            original,old,anchors=capture(key,"ruin",ORIGINAL,cfg)
            candidate,new,after=capture(key,"ruin",collapsed_roof,cfg)
            assert all(original[k]==candidate[k] for k in original if k not in ROOF), key
            assert anchors==after, key
            assert old["slates"]>0 and new["slates"]==0 and new["ridge"]==0, (key,old,new)
            assert 0<new["roof_timber"]<old["roof_timber"], (key,old,new)
            # Both protected phases delegate to the byte-identical old function.
            for state in ("peaceful","burning"):
                assert capture(key,state,ORIGINAL,cfg)==capture(key,state,collapsed_roof,cfg),(key,state)
            print("BUILD_RUIN_ROOF_DELTA",json.dumps(dict(building=key,before_faces=old,after_faces=new,
                  nonroof_unchanged=True,anchors_collision_fx_unchanged=True,protected_states_unchanged=True),
                  sort_keys=True),flush=True)
        kit.KR.gable_roof=collapsed_roof
        render.main(root)
        print("BUILD_RUIN_COLLAPSE_CANDIDATE_PASS",flush=True)
    finally:
        kit.KR.gable_roof=ORIGINAL


if __name__=="__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]))
