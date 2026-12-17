"""Apply a fully validated A-prime plan to a disposable native candidate.
No bpy import: expects Blender-compatible mesh/armature objects. Caller owns
verified source pins, isolated candidate lifecycle, save/reopen and pose QA.
Any exception after first write invalidates the entire disposable candidate.
"""
import math
from .hq_finger_repair import plan, validate_row, verify_readback, require


def raw_rows(obj):
    groups = obj.vertex_groups
    return [tuple((groups[g.group].name, float(g.weight)) for g in v.groups)
            for v in obj.data.vertices]


def check_mesh(obj, vertices, faces):
    require(len(obj.data.vertices)==len(vertices), 'mesh inventory')
    require(all(v.index==i and math.dist(v.co, vertices[i])<1e-6
                for i,v in enumerate(obj.data.vertices)), 'mesh index/coordinate mismatch')
    require([tuple(p.vertices) for p in obj.data.polygons]==[tuple(f) for f in faces],
            'mesh topology mismatch')


def apply_candidate(obj, rig, vertices, faces, reference_rows, reference_bones):
    """Plan all rows before writing; return aggregate evidence only.
    Do not call on a protected original. No implicit recovery or save.
    """
    check_mesh(obj, vertices, faces)
    names={b.name for b in rig.data.bones}
    deform={b.name for b in rig.data.bones if b.use_deform}
    endpoints={b.name:(tuple(b.head_local),tuple(b.tail_local)) for b in rig.data.bones}
    ref={n:(b['head'],b['tail']) for n,b in reference_bones.items()}
    raw=raw_rows(obj)
    planned, repaired, report=plan(raw,reference_rows,names,deform,endpoints,ref)
    repaired_set=set(repaired)
    needed={n for row in planned for n,_ in row}
    require(needed<=deform, 'unknown planned group')
    groups=obj.vertex_groups
    # Complete validation above: no writes until this point.
    for n in sorted(needed):
        if groups.get(n) is None:
            groups.new(name=n)
    for i,row in enumerate(planned):
        if i in repaired_set:
            # Full-row replacement, including obsolete zero memberships.
            for name,_ in raw[i]:
                groups[name].remove([i])
        for name,w in row:
            groups[name].add([i],w,'REPLACE')
    observed_raw=raw_rows(obj)
    observed=[validate_row(row,names,deform) for row in observed_raw]
    report['readback_max_error']=verify_readback(planned,observed)
    report['unaffected_readback_max_error']=verify_readback(
        [row for i,row in enumerate(planned) if i not in repaired_set],
        [row for i,row in enumerate(observed) if i not in repaired_set])
    require(all(set(n for n,_ in observed_raw[i])==set(n for n,_ in planned[i])
                for i in repaired), 'obsolete repaired membership')
    check_mesh(obj,vertices,faces)
    report['unchanged_topology']=True
    return report
