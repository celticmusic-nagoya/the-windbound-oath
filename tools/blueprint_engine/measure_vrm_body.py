"""Read-only anatomical landmark measurement on a qualified VRM-derived .blend.

Run in qualified Blender: blender -b --python-exit-code 1 --python measure_vrm_body.py --
  NATIVE.blend SPEC.json NEW.json
Two steps: inventory skin/material/bone/vertex candidates, then use exact reviewed
vertex references on the identical hashed blend. No automatic anatomy inference,
source edit, export, authorization, or D4/G2 approval. World Z up, metres.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

TARGET = 6.25
LIMITS = (6.2, 6.3)
ROLES = ("crown", "chin", "left_sole", "right_sole")
BONES = ("head", "neck", "upper_chest", "hips", "left_upper_leg", "right_upper_leg",
         "left_lower_leg", "right_lower_leg", "left_foot", "right_foot",
         "left_toes", "right_toes", "left_upper_arm", "right_upper_arm",
         "left_lower_arm", "right_lower_arm", "left_hand", "right_hand")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(value):
    need(type(value) in (int, float) and math.isfinite(value), "nonfinite or nonnumeric value")
    return float(value)


def point(value):
    need(isinstance(value, (tuple, list)) and len(value) == 3, "expected xyz point")
    return tuple(number(x) for x in value)


def ratio_measure(points, uncertainty):
    """Conservative independent vertical landmark error bounds in metres."""
    need(set(points) == set(ROLES) == set(uncertainty), "four named anatomical landmarks required")
    p = {k: point(v) for k, v in points.items()}
    u = {k: number(v) for k, v in uncertainty.items()}
    need(all(0 <= v <= .02 for v in u.values()), "uncertainty outside bounded measurement scope")
    c, j = p["crown"][2], p["chin"][2]
    l, r = p["left_sole"][2], p["right_sole"][2]
    s = min(l, r)
    sl = min(l-u["left_sole"], r-u["right_sole"])
    sh = min(l+u["left_sole"], r+u["right_sole"])
    cl, ch, jl, jh = c-u["crown"], c+u["crown"], j-u["chin"], j+u["chin"]
    need(cl > jh > sh and c > j > max(l, r), "ambiguous vertical landmark ordering")
    need(abs(l-r) <= .01, "sole heights inconsistent with neutral level stance")
    h, height = c-j, c-s
    need(.08 <= h <= .5 and .5 <= height <= 2.5, "outside human-scale measurement scope")
    # Exact extrema for R=(c-s)/(c-j), for c>j>s: decreasing in c,s, increasing in j.
    lower, upper = (ch-sh)/(ch-jl), (cl-sl)/(cl-jh)
    need(math.isfinite(lower) and math.isfinite(upper) and lower <= upper, "invalid ratio interval")
    status = ("WITHIN_NUMERIC_BAND" if LIMITS[0] <= lower and upper <= LIMITS[1]
              else "OUTSIDE_NUMERIC_BAND" if upper < LIMITS[0] or lower > LIMITS[1]
              else "UNCERTAINTY_OVERLAPS_BAND")
    return dict(head_m=h, height_m=height, ratio=height/h, ratio_interval=[lower, upper],
                target=TARGET, limits=list(LIMITS), numerical_status=status,
                sole_difference_m=abs(l-r), head_fraction=h/height,
                landmark_review="REQUIRED", D4="NOT_ASSESSED")


def response_pair(standard, candidate, v0=0.0, v1=.05):
    """Two measured points, no extrapolated edit command or claimed linear model."""
    r0, r1 = number(standard["ratio"]), number(candidate["ratio"])
    a, b = number(v0), number(v1)
    need(-1 <= a < b <= 1 and r0 > 0 and r1 > 0, "invalid sensitivity pair")
    l0, h0 = map(number, standard["ratio_interval"])
    l1, h1 = map(number, candidate["ratio_interval"])
    need(0 < l0 <= r0 <= h0 and 0 < l1 <= r1 <= h1, "invalid ratio interval")
    slope = (r1-r0)/(b-a)
    interval = [(l1-h0)/(b-a), (h1-l0)/(b-a)]
    monotone = interval[0] > 0 or interval[1] < 0
    bracketed = min(r0,r1) <= TARGET <= max(r0,r1)
    estimate = a+(TARGET-r0)/slope if monotone and bracketed and slope else None
    return dict(slope=slope, slope_interval=interval, interpolation_only=estimate,
                bracketed=bracketed, direction_resolved=monotone,
                next_edit_authorized=False, qualification="REVIEW_REQUIRED")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(bpy):
    rigs = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    need(len(rigs)==1, "expected one imported VRM rig")
    rig = rigs[0]
    need(rig.data.pose_position == "REST" or all(
        all(abs(b.matrix_basis[i][j]-(i==j)) <= 1e-6 for i in range(4) for j in range(4))
        for b in rig.pose.bones), "nonneutral pose")
    need(abs(bpy.context.scene.unit_settings.scale_length-1) <= 1e-6, "metre scale not established")
    human = rig.data.vrm_addon_extension.vrm1.humanoid.human_bones
    bones = {}
    for name in BONES:
        binding = getattr(human, name, None)
        bone_name = binding.node.bone_name if binding else ""
        if bone_name in rig.data.bones:
            bones[name] = point(tuple(rig.matrix_world @ rig.data.bones[bone_name].head_local))
    need(all(k in bones for k in ("head","hips","left_foot","right_foot",
                                    "left_upper_arm","right_upper_arm")), "missing humanoid reference bones")
    head, hips = bones["head"], bones["hips"]
    need(head[2]>hips[2] and abs(head[0]-hips[0])<.03 and abs(head[1]-hips[1])<.1,
         "unqualified upright axes")
    need(bones["left_upper_arm"][0]*bones["right_upper_arm"][0]<0, "unqualified lateral axes")
    objs = {}
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mesh = obj.data
        if mesh.shape_keys:
            need(all(abs(k.value)<=1e-7 for k in mesh.shape_keys.key_blocks[1:]), "nonzero expression")
        # The imported rest/basis world mesh is the measurement space, not posed geometry.
        bymat = {}
        for poly in mesh.polygons:
            slot = obj.material_slots[poly.material_index]
            need(slot.material is not None, "unassigned material")
            bymat.setdefault(slot.material.name, set()).update(poly.vertices)
        coords = {i: point(tuple(obj.matrix_world @ mesh.vertices[i].co))
                  for indices in bymat.values() for i in indices}
        objs[obj.name] = (bymat, coords)
    need(objs, "no mesh geometry")
    return objs, bones


def inventory(objs, bones):
    """Material groups and extents are candidate evidence, not anatomical labels."""
    out = {}
    for name,(groups,coords) in sorted(objs.items()):
        out[name] = {}
        for material,indices in sorted(groups.items()):
            if not indices:
                continue
            lo = min(indices,key=lambda i:(coords[i][2],i))
            hi = max(indices,key=lambda i:(coords[i][2],-i))
            out[name][material] = dict(count=len(indices),
                bounds=[[min(coords[i][a] for i in indices) for a in range(3)],
                        [max(coords[i][a] for i in indices) for a in range(3)]],
                lowest=dict(vertex=lo,xyz=coords[lo]), highest=dict(vertex=hi,xyz=coords[hi]))
    return dict(material_regions=out, humanoid_bone_heads_m=bones,
                status="INVENTORY_NOT_ANATOMICAL_MEASUREMENT")


def resolve_landmarks(objs, bones, selections):
    need(set(selections)==set(ROLES), "four explicit reviewed vertex selections required")
    points, uncertainty = {}, {}
    for role, item in selections.items():
        need(set(item)=={"object","material","vertex","uncertainty_m","review_ref"},
             "landmark selector schema")
        need(isinstance(item["review_ref"],str) and bool(item["review_ref"].strip()),"review evidence required")
        name, material, idx = item["object"],item["material"],item["vertex"]
        need(name in objs and type(idx) is int and idx>=0, "invalid object or vertex")
        groups,coords = objs[name]
        need(material in groups and idx in groups[material], "vertex not in selected material")
        # This is a guard, not semantic proof. Independent review must verify
        # exposed scalp/chin/bare sole and exclude hair, shoes and clothing.
        need("SKIN" in material.upper() and not any(x in material.upper() for x in ("HAIR","SHOE","CLOTH")),
             "landmark requires explicitly selected skin material")
        points[role] = coords[idx]
        uncertainty[role] = item["uncertainty_m"]
    l,r = points["left_sole"],points["right_sole"]
    lf,rf = bones["left_foot"],bones["right_foot"]
    need((l[0]-r[0])*(lf[0]-rf[0])>0 and l[2]<lf[2] and r[2]<rf[2],
         "sole side or location inconsistent with foot bones")
    need(points["crown"][2]>bones["head"][2] and abs(points["chin"][0]-bones["head"][0])<=.02,
         "crown or chin inconsistent with head")
    return points,uncertainty


def main(argv):
    import bpy
    native, spec_path, out = map(Path, argv)
    spec = json.loads(spec_path.read_text())
    need(native.is_file() and not native.is_symlink() and native.suffix==".blend", "regular blend required")
    before = digest(native)
    need(before==spec.get("source_sha256"), "source SHA mismatch")
    need(not out.exists() and not out.is_symlink(), "refuse output replacement")
    need(spec.get("mode") in ("inventory","measure"), "unsupported mode")
    try:
        bpy.ops.wm.open_mainfile(filepath=str(native.resolve()),load_ui=False)
        objs,bones=collect(bpy)
        result=inventory(objs,bones)
        if spec["mode"]=="measure":
            points,u=resolve_landmarks(objs,bones,spec["landmarks"])
            result.update(status="REVIEW_REQUIRED",landmarks_m=points,uncertainty_m=u,
                          selectors=spec["landmarks"],measurement=ratio_measure(points,u))
        result.update(source_sha256=before,coordinate_system="Blender world XYZ; Z up; metres",
                      geometry_basis="imported VRM rest/basis",bpy_version=bpy.app.version_string)
    finally:
        need(digest(native)==before,"source changed during read-only measurement")
    with out.open("x",encoding="utf-8") as f:
        json.dump(result,f,sort_keys=True,indent=2,allow_nan=False)


if __name__=="__main__":
    main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:])
