"""Read-only dependency inspection candidate, not a production preflight or approval."""
import hashlib, json, re, sys
from pathlib import Path


def need(ok, code):
    if not ok:
        raise ValueError(code)


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inventory(data, paths):
    images = []
    external = set()
    holds = []
    seen = set()
    for img in data.images:
        need(img.name not in seen, 'DUPLICATE_IMAGE_NAME')
        seen.add(img.name)
        packed = bool(img.packed_file)
        linked = bool(img.library)
        source = img.source
        path = img.filepath
        images.append(dict(name=img.name, stored_path=path, source=source, packed=packed, linked=linked))
        if linked:
            holds.append('LINKED_IMAGE:' + img.name)
        if source == 'FILE' and not packed:
            if path:
                external.add(path)
            else:
                holds.append('EMPTY_FILE_PATH:' + img.name)
        elif source not in ('FILE', 'GENERATED', 'VIEWER'):
            holds.append('UNSUPPORTED_IMAGE_SOURCE:' + img.name)
    libraries = [dict(name=lib.name, stored_path=lib.filepath) for lib in data.libraries]
    if libraries:
        holds.append('LINKED_LIBRARIES')
    paths = sorted(set(paths))
    unclassified = sorted(set(paths) - external)
    missing = sorted(external - set(paths))
    if unclassified:
        holds.append('UNCLASSIFIED_BLEND_PATHS')
    if missing:
        holds.append('IMAGE_PATH_NOT_IN_BLEND_PATHS')
    return dict(images=images, libraries=libraries, reported_blend_paths=paths,
                external_image_paths=sorted(external), unclassified_paths=unclassified,
                missing_from_blend_paths=missing, holds=holds, status='INVENTORY_ONLY_NOT_PREFLIGHT')


def inventory_native(expected, output):
    import bpy
    need(tuple(bpy.app.version) == (5, 3, 0), 'BLENDER_VERSION')
    need(re.fullmatch('[0-9a-f]{64}', expected), 'SOURCE_PIN')
    need(bool(bpy.data.filepath), 'NO_SOURCE')
    source = Path(bpy.data.filepath).resolve(strict=True)
    need(source.name == 'source.blend' and sha(source) == expected, 'SOURCE_SHA')
    report = inventory(bpy.data, bpy.utils.blend_paths(absolute=False, packed=False, local=False))
    report['blend_paths_packed_true'] = sorted(set(bpy.utils.blend_paths(absolute=False, packed=True, local=False)))
    need(sha(source) == expected, 'SOURCE_CHANGED')
    report.update(source_sha256=expected, blender=bpy.app.version_string,
                  limitations='Raw API paths only; no external file read, binding, dependency qualification, geometry evaluation, render or save. Both packed flags recorded; native API behavior requires fixture qualification.')
    with open(output, 'x') as f:
        json.dump(report, f, indent=2, allow_nan=False)


import hashlib
import re
from pathlib import Path


def plan_bindings(images, libraries, work, mappings, dependencies):
    root = Path(work).resolve(strict=True)
    need(not libraries, 'LINKED_LIBRARIES_UNQUALIFIED')
    need(type(mappings) is list and type(dependencies) is dict, 'CONTRACT_TYPE')
    index = {}
    for entry in mappings:
        need(type(entry) is dict and set(entry) == {'name','stored_path','target'}, 'MAP_FIELDS')
        name, stored, target = (entry[k] for k in ('name','stored_path','target'))
        need(all(isinstance(v,str) and v and '\x00' not in v for v in (name,stored,target)), 'MAP_VALUE')
        need(name not in index, 'DUPLICATE_IMAGE_MAP')
        need(re.fullmatch(r'dependencies/[A-Za-z0-9][A-Za-z0-9._/-]*', target) and all(p not in ('','.','..') for p in target.split('/')), 'TARGET_PATH')
        need(isinstance(dependencies.get(target),str) and re.fullmatch(r'[0-9a-f]{64}',dependencies[target]), 'TARGET_UNPINNED')
        index[name] = entry
    used = set(); plan = []; seen = set(); verified = {}
    for img in images:
        need(img.name not in seen, 'DUPLICATE_IMAGE_NAME'); seen.add(img.name)
        need(img.source in ('FILE','GENERATED','VIEWER'), 'IMAGE_SOURCE_UNQUALIFIED')
        if img.source != 'FILE' or img.packed_file:
            need(img.name not in index, 'UNEXPECTED_MAP_FOR_INTERNAL_IMAGE')
            continue
        need(not img.library, 'LINKED_IMAGE_UNQUALIFIED')
        need(img.name in index, 'UNMAPPED_EXTERNAL_IMAGE')
        entry = index[img.name]
        need(img.filepath == entry['stored_path'], 'STORED_PATH_DRIFT')
        target = entry['target']; raw = root / target
        need(all(not (root.joinpath(*Path(target).parts[:i])).is_symlink() for i in range(1,len(Path(target).parts)+1)), 'SYMLINK_DEPENDENCY')
        path = raw.resolve(strict=True)
        need(path.is_relative_to(root) and path.is_file(), 'TARGET_OUTSIDE_WORK')
        if target not in verified:
            with path.open('rb') as f:
                verified[target] = hashlib.file_digest(f,'sha256').hexdigest()
        need(verified[target] == dependencies[target], 'TARGET_SHA_DRIFT')
        plan.append((img,str(path))); used.add(img.name)
    need(used == set(index), 'UNUSED_MAPPING')
    return plan


def apply_bindings(plan):
    """Call only after complete plan validation, within the same offline Blender process."""
    previous = [(img,img.filepath) for img,_ in plan]
    try:
        for img,path in plan:
            img.filepath = path
    except Exception:
        for img,old in previous:
            img.filepath = old
        raise
    return previous


import hashlib, json, math, re, struct, sys
from collections import Counter
from pathlib import Path

H = 25.0

def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def pinned_json(path, expected):
    raw = Path(path).read_bytes()
    need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == expected, 'JSON_BLOB_MISMATCH')
    return json.loads(raw)

def classify(x, y, ray, near, bounds, edge):
    hit = ray(x, y)
    if hit is not None:
        z, nz, _ = hit
        if z*H <= 17.5:
            return 'seaward_exposure'
        return 'meadow' if nz > .7 else 'edge_skirt'
    x0,x1,y0,y1 = bounds
    if not (x0 <= x <= x1 and y0 <= y <= y1) or near(x,y)*H > 1:
        return 'outside_meadow'
    ex = edge(round(y,3))
    if ex is None:
        return 'unmeasurable'
    return 'seaward_exposure' if x > ex else 'real_defect_hole'

def samples(paired):
    result=[]
    for group, count in [('removed',36),('added',66)]:
        faces=paired[group+'_faces']
        need(len(faces)==count and len({f['face'] for f in faces})==count,'FACE_COUNT')
        for f in faces:
            need(len(f['xy_H'])==3,'TRIANGLE')
            for label,xy in zip(('v0','v1','v2','c'),f['xy_H']+[f['centroid_xy_H']]):
                need(len(xy)==2 and all(math.isfinite(x) for x in xy),'INVALID_XY')
                result.append((group,f['face'],label,xy))
    need(len(result)==408 and len({(f,k) for _,f,k,_ in result})==408,'SAMPLE_IDENTITY')
    return result

def contract(path):
    c = json.loads(Path(path).read_bytes())
    need(set(c) == {'mode','source_sha256','scenic_object','paired_blob','audit_blob'},'CONTRACT_FIELDS')
    need(c['mode'] in ('baseline','candidate'),'SOURCE_MODE')
    for k,n in [('source_sha256',64),('paired_blob',40),('audit_blob',40)]:
        need(isinstance(c[k],str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',c[k]),'CONTRACT_PIN')
    need(isinstance(c['scenic_object'],str) and 0<len(c['scenic_object'])<=128,'OBJECT_NAME')
    return c

def scenic_native(contract_path, output):
    import bpy
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    need(tuple(bpy.app.version)==(5,3,0),'BLENDER_VERSION')
    c=contract(contract_path); mode=c['mode']
    need(bool(bpy.data.filepath),'SOURCE_MODE')
    src=Path(bpy.data.filepath).resolve(); before=digest(src)
    need(src.name=='source.blend' and before==c['source_sha256'],'SOURCE_SHA')
    work=src.parent
    need(Path(contract_path).resolve()==work/'geometry-qa.json','CONTRACT_PATH')
    paired=pinned_json(work/'dependencies/paired.json',c['paired_blob'])
    audit=pinned_json(work/'dependencies/audit.json',c['audit_blob'])
    need(audit['station_count']==125 and len(audit['cover_fail'])==3,'STATIONS')
    obj=bpy.data.objects[c['scenic_object']]; dg=bpy.context.evaluated_depsgraph_get()
    evaluated=obj.evaluated_get(dg); mesh=evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        vertices=[tuple(evaluated.matrix_world@v.co) for v in mesh.vertices]
        triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    finally:
        evaluated.to_mesh_clear()
    need(vertices and triangles,'EMPTY_SCENIC')
    need(all(math.isfinite(x) for v in vertices for x in v),'NONFINITE_SCENIC')
    fp=hashlib.sha256(struct.pack('<QQ',len(vertices),len(triangles)))
    for v in vertices: fp.update(struct.pack('<ddd',*v))
    for t in triangles: fp.update(struct.pack('<III',*t))
    tree=BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
    xy_vertices=np.asarray(vertices,dtype=np.float64)[:,:2]
    bounds=(min(v[0] for v in vertices),max(v[0] for v in vertices),min(v[1] for v in vertices),max(v[1] for v in vertices))
    def ray(x,y):
        p,n,i,d=tree.ray_cast(Vector((x,y,5)),Vector((0,0,-1)),20)
        return None if p is None else (float(p.z),float(n.z),i)
    def near(x,y): return float(np.sqrt(np.min(np.sum((xy_vertices-[x,y])**2,axis=1))))
    x0,x1=paired['x_extent_H'][0]
    need(paired['x_extent_H'][0]==paired['x_extent_H'][1],'X_EXTENT_DRIFT')
    cache={}
    def edge(y):
        if y not in cache:
            valid=[]
            for x in np.arange(x0,x1+.08,.004):
                hit=ray(x,y)
                if hit and hit[0]*H>17.5 and hit[1]>.7: valid.append(float(x))
            cache[y]=max(valid) if valid else None
        return cache[y]
    rows=[dict(group=g,face=f,kind=k,xy=xy,classification=classify(*xy,ray,near,bounds,edge)) for g,f,k,xy in samples(paired)]
    stations=[]
    for s in audit['cover_fail']:
        x,y=s['probe_x_H'],s['y_H']; hit=ray(x,y)
        cover=None if hit is None else (hit[0]-s['top_z_H'])*H
        stations.append(dict(x=x,y=y,hit=hit,cover_same_xy_m=cover,old_edge_cover_m=s['cover_m'],within_band=hit is not None and hit[1]>.7 and hit[0]*H>17.5 and .8<=cover<=1.2))
    need(digest(src)==before,'SOURCE_CHANGED')
    report=dict(mode=mode,source_sha256=before,scenic_fingerprint=fp.hexdigest(),vertices=len(vertices),triangles=len(triangles),sample_counts={g:dict(Counter(r['classification'] for r in rows if r['group']==g)) for g in ('removed','added')},rows=rows,stations=stations,limitations='Only changed sample identities; stored OBJ rock heights and rounded XY; nearest vertex uses float64 brute-force rather than scipy cKDTree. Compare two native fingerprints and historical counts before attribution. No geometry change or G2/G4 verdict.')
    with open(output,'x') as f: json.dump(report,f,indent=2,allow_nan=False)

def fixture():
    import bpy, tempfile, struct, zlib
    inp,out=map(Path,sys.argv[sys.argv.index("--")+1:][:2])
    need(json.loads((inp/"source").read_bytes())["schema"]=="two-env-qual-fixture/1","FIXTURE_ONLY")
    out.mkdir(parents=True)
    work=inp/"scenic_fixture";work.mkdir()
    deps=work/"dependencies";deps.mkdir()
    def chunk(k,v):
        return struct.pack(">I",len(v))+k+v+struct.pack(">I",zlib.crc32(k+v)&0xffffffff)
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(bytes([0,120,100,80])))+chunk(b"IEND",b"")
    (deps/"original.png").write_bytes(png)
    (deps/"replacement.png").write_bytes(png)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img=bpy.data.images.load(str(deps/"original.png"));img.name="synthetic_external";img.use_fake_user=True
    img.filepath="//dependencies/original.png"
    mesh=bpy.data.meshes.new("fixture_mesh")
    mesh.from_pydata([(0,0,.9),(2,0,.9),(2,2,.9),(0,2,.9)],[],[(0,1,2),(0,2,3)])
    mesh.update()
    obj=bpy.data.objects.new("fixture_scenic",mesh);bpy.context.scene.collection.objects.link(obj)
    source=work/"source.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source),relative_remap=False)
    original=digest(source)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    inv=inventory(bpy.data,bpy.utils.blend_paths(absolute=False,packed=False,local=False))
    need(not inv["holds"],"INVENTORY_HOLD")
    img=bpy.data.images["synthetic_external"]; old=img.filepath
    mapping=[dict(name=img.name,stored_path=old,target="dependencies/replacement.png")]
    hashes={"dependencies/replacement.png":digest(deps/"replacement.png")}
    tests={}
    def test(name,condition):
        tests[name]=bool(condition)
        need(condition,name)
    def reject(name, maps, hashes):
        try: plan_bindings(bpy.data.images,bpy.data.libraries,work,maps,hashes)
        except (ValueError,FileNotFoundError):
            test(name,img.filepath==old)
        else: raise RuntimeError("UNSAFE_ACCEPTED:"+name)
    reject("missing_mapping",[],hashes)
    reject("wrong_hash",mapping,{"dependencies/replacement.png":"0"*64})
    reject("stored_path_drift",[dict(mapping[0],stored_path="//wrong.png")],hashes)
    reject("duplicate_mapping",mapping+mapping,hashes)
    reject("traversal",[dict(mapping[0],target="dependencies/../original.png")],hashes)
    plan=plan_bindings(bpy.data.images,bpy.data.libraries,work,mapping,hashes)
    test("plan_read_only",img.filepath==old and len(plan)==1)
    previous=apply_bindings(plan)
    img.reload()
    test("bound_image_loaded",tuple(img.size)==(1,1) and img.filepath==str((deps/"replacement.png").resolve()))
    test("source_after_binding",digest(source)==original)
    # Synthetic station and face IDs, not production evidence. The 408 sample records use distinct faces.
    paired={}
    for group,n,offset in (("removed",36,0),("added",66,36)):
        paired[group+"_faces"]=[]
        for i in range(n):
            x=.1+(i%10)*.1;y=.1+(i//10)*.1
            paired[group+"_faces"].append(dict(face=i+offset,xy_H=[[x,y],[x+.01,y],[x,y+.01]],centroid_xy_H=[x+.01/3,y+.01/3]))
    paired["x_extent_H"]=[[0,2],[0,2]]
    audit={"station_count":125,"cover_fail":[dict(probe_x_H=.5,y_H=.5+i*.1,top_z_H=.864,cover_m=.7) for i in range(3)]}
    def json_pin(path,value):
        raw=json.dumps(value,allow_nan=False).encode()
        path.write_bytes(raw)
        return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    pb=json_pin(deps/"paired.json",paired);ab=json_pin(deps/"audit.json",audit)
    cfg=work/"geometry-qa.json"
    cfg.write_text(json.dumps(dict(mode="candidate",source_sha256=original,scenic_object="fixture_scenic",paired_blob=pb,audit_blob=ab)))
    scenic_native(cfg,out/"scenic_fixture.json")
    report=json.loads((out/"scenic_fixture.json").read_bytes())
    test("all_sample_ids",len(report["rows"])==408 and len({(x["face"],x["kind"]) for x in report["rows"]})==408)
    test("classification",report["sample_counts"]=={"removed":{"meadow":144},"added":{"meadow":264}})
    # The BVH uses float32 vectors. A synthetic ray from z=5 has float32
    # spacing 2**-21 H; allow four such ULPs for the fixture arithmetic only.
    # Retain the actual production band and report the old fixture criterion.
    expected_cover=(.9-.864)*H
    fixture_numeric_bound=4*2**-21*H
    print("CLIFF_SYNTHETIC_STATION_VALUES",json.dumps(dict(stations=report["stations"],
          expected=expected_cover,old_fixture_tolerance=.00001,
          fixture_numeric_bound=fixture_numeric_bound),sort_keys=True),flush=True)
    test("three_same_xy_stations",len(report["stations"])==3 and all(
        x["within_band"] and abs(x["cover_same_xy_m"]-expected_cover)<=fixture_numeric_bound
        for x in report["stations"]))
    # A separate exactly representable plane/rock-height pair verifies the
    # same native BVH arithmetic without decimal source-coordinate rounding.
    scene_obj=bpy.data.objects["fixture_scenic"]
    for vertex in scene_obj.data.vertices:
        vertex.co.z=.875
    scene_obj.data.update()
    bpy.context.view_layer.update()
    exact_audit=dict(audit,cover_fail=[dict(s,top_z_H=.83984375) for s in audit["cover_fail"]])
    exact_ab=json_pin(deps/"audit.json",exact_audit)
    exact_cfg=json.loads(cfg.read_text())
    exact_cfg["audit_blob"]=exact_ab
    cfg.write_text(json.dumps(exact_cfg))
    scenic_native(cfg,out/"scenic_exact_binary_fixture.json")
    exact_report=json.loads((out/"scenic_exact_binary_fixture.json").read_bytes())
    exact_expected=(.875-.83984375)*H
    print("CLIFF_SYNTHETIC_BINARY_STATIONS",json.dumps(dict(stations=exact_report["stations"],
          expected=exact_expected),sort_keys=True),flush=True)
    test("binary_exact_stations",len(exact_report["stations"])==3 and all(
        x["within_band"] and abs(x["cover_same_xy_m"]-exact_expected)<=.00001
        for x in exact_report["stations"]))
    test("evaluated_mesh",report["vertices"]==4 and report["triangles"]==2)
    for image,path in previous:
        image.filepath=path;image.reload()
    test("source_and_path_restored",digest(source)==original and img.filepath==old)
    (out/"fixture_summary.json").write_text(json.dumps(dict(scope="synthetic only",checks=tests,source_sha256=original,status="PASS"),indent=2))
    print("CLIFF_SCENIC_BINDING_FIXTURE_PASS",json.dumps(tests,sort_keys=True))

if __name__=="__main__":
    fixture()
