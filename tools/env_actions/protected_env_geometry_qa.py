"""Read-only native environment QA: actual evaluated world-space triangles.
Synthetic selftest on hosted Blender; real source/candidate usage requires reviewed
private profile and owner scope. No mesh edit, save, network or publication.
"""
from array import array
from contextlib import contextmanager
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def require(ok, message):
    if not ok:
        raise ValueError(message)


def world_triangles(obj, dg, selected=None):
    """Use Blender's evaluated loop triangles, never an invented triangle fan.
    Vertex-index selection is permitted only when evaluated topology matches source.
    """
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        require(mesh is not None, "missing evaluated mesh")
        if selected is not None:
            original = obj.data
            require(len(mesh.vertices)==len(original.vertices)
                    and len(mesh.polygons)==len(original.polygons)
                    and all(tuple(a.vertices)==tuple(b.vertices)
                            for a,b in zip(mesh.polygons,original.polygons)),
                    "evaluated topology cannot be mapped to leaf indices")
        mesh.calc_loop_triangles()
        verts = [ev.matrix_world @ v.co for v in mesh.vertices]
        polys = [tuple(t.vertices) for t in mesh.loop_triangles
                 if selected is None or all(i in selected for i in t.vertices)]
        if selected is not None:
            require(not any(any(i in selected for i in t.vertices)
                            and not all(i in selected for i in t.vertices)
                            for t in mesh.loop_triangles), "selection crosses triangle boundary")
        require(bool(polys), "empty triangle set")
        used = sorted(set(i for tri in polys for i in tri))
        remap = {i:j for j,i in enumerate(used)}
        return [verts[i] for i in used], [tuple(remap[i] for i in tri) for tri in polys]
    finally:
        ev.to_mesh_clear()


def bvh(data):
    verts, tris = data
    return BVHTree.FromPolygons(verts, tris, all_triangles=True, epsilon=0.0)


def contact(a,b):
    """Intersections, not a percentage rank or fabricated signed distance.
    BVH overlap is triangulated surface intersection evidence, not welded topology.
    The vertex samples are diagnostic upper bounds, not exact surface distance.
    """
    av,at=a; bv,bt=b
    x,y=bvh(a),bvh(b)
    pairs=x.overlap(y)
    ds=[y.find_nearest(v)[3] for v in av]+[x.find_nearest(v)[3] for v in bv]
    require(all(d is not None and math.isfinite(d) for d in ds),"invalid nearest sample")
    return {"triangle_pairs":len(pairs),"a_contact_triangles":len({i for i,j in pairs}),
            "b_contact_triangles":len({j for i,j in pairs}),"sample_min_distance_m":min(ds),
            "surface_intersection":bool(pairs),"welded_topology":"NOT_TESTED"}


def forest_report(scene, contract):
    dg=bpy.context.evaluated_depsgraph_get()
    objs=bpy.data.objects
    leaf=objs.get(contract["leaf_object"]); stem=objs.get(contract["stem_object"])
    connector=objs.get(contract["connector_object"])
    require(all(o and o.type=="MESH" for o in (leaf,stem,connector)),"target mesh missing")
    selected=set(contract["leaf_vertex_indices"])
    require(len(selected)==len(contract["leaf_vertex_indices"]) and
            all(type(i) is int and 0<=i<len(leaf.data.vertices) for i in selected),"invalid leaf index")
    ld=world_triangles(leaf,dg,selected)
    sd=world_triangles(stem,dg); cd=world_triangles(connector,dg)
    stem_contact=contact(cd,sd); leaf_contact=contact(cd,ld)
    stones=[]
    require(isinstance(contract["stone_objects"],list) and contract["stone_objects"],"stone inventory missing")
    for name in contract["stone_objects"]:
        ob=objs.get(name)
        require(ob and ob.type=="MESH","stone missing")
        rd=world_triangles(ob,dg)
        stones.append({"object":name,"connector":contact(cd,rd),"leaf":contact(ld,rd)})
    # A positive surface intersection with stone is a defect. Absence is not proof
    # against complete containment in a closed solid; do not claim full clearance.
    state=("SURFACE_CONTACT_OBSERVED" if stem_contact["surface_intersection"] and leaf_contact["surface_intersection"]
           and not any(x["connector"]["surface_intersection"] or x["leaf"]["surface_intersection"] for x in stones)
           else "HOLD")
    return {"state":state,"leaf_triangles":len(ld[1]),"stem_triangles":len(sd[1]),
            "connector_triangles":len(cd[1]),"stem_contact":stem_contact,"leaf_contact":leaf_contact,
            "stone_tests":stones,"closed_solid_containment":"NOT_TESTED","G2":"NOT_RUN","LOD":"NOT_RUN"}


def socket_default(socket):
    value = getattr(socket, "default_value", None)
    if isinstance(value, bpy.types.ID):
        return [value.bl_rna.identifier, value.name_full, value.library.filepath if value.library else None]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if hasattr(value, "__len__"):
        return list(value)
    return None


def node_tree_record(tree, cache):
    if tree in cache:
        return cache[tree]
    nodes = []
    for node in sorted(tree.nodes, key=lambda item: item.name):
        record = {
            "name": node.name, "type": node.bl_idname, "mute": node.mute,
            "inputs": [(socket.identifier, socket_default(socket)) for socket in node.inputs],
            "outputs": [(socket.identifier, socket_default(socket)) for socket in node.outputs],
            "settings": {key: getattr(node, key) for key in (
                "operation", "blend_type", "distribution", "interpolation", "projection",
                "extension", "is_active_output", "target",
            ) if hasattr(node, key)},
        }
        image = getattr(node, "image", None)
        if image is not None:
            record["image"] = [image.name_full, image.source, image.filepath_raw,
                               image.library.filepath if image.library else None,
                               image.colorspace_settings.name, image.alpha_mode, bool(image.packed_file)]
        group = getattr(node, "node_tree", None)
        if group is not None:
            record["group"] = node_tree_record(group, cache)
        nodes.append(record)
    links = sorted((link.from_node.name, link.from_socket.identifier,
                    link.to_node.name, link.to_socket.identifier, link.is_muted,
                    link.multi_input_sort_id)
                   for link in tree.links)
    cache[tree] = [nodes, links]
    return cache[tree]


def datablock_fields(data, fields):
    result = {}
    for field in fields:
        if hasattr(data, field):
            value = getattr(data, field)
            result[field] = list(value) if hasattr(value, "__len__") and not isinstance(value, str) else value
    return result


def hash_mesh(obj,dg,appearance_cache=None):
    """Fingerprint evaluated geometry and the recorded appearance fields."""
    if appearance_cache is None:
        appearance_cache = {}
    h=hashlib.sha256()
    def put(value):
        raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        h.update(struct.pack("<Q",len(raw)));h.update(raw)
    put([obj.type,[[float(v) for v in row] for row in obj.matrix_world],
         obj.hide_render,obj.hide_viewport, sorted(c.name for c in obj.users_collection)])
    if obj.type=="MESH":
        ev=obj.evaluated_get(dg); m=ev.to_mesh()
        try:
            put([len(m.vertices),len(m.edges),len(m.polygons),len(m.loops)])
            for v in m.vertices: put(tuple(float(x) for x in ev.matrix_world @ v.co))
            for e in m.edges: put(tuple(e.vertices))
            for f in m.polygons: put([tuple(f.vertices),f.material_index,f.use_smooth])
            for slot in ev.material_slots:
                material = slot.material
                if material is not None and material not in appearance_cache:
                    appearance_cache[material] = [
                        material.name_full,
                        material.library.filepath if material.library else None,
                        list(material.diffuse_color), material.use_nodes,
                        node_tree_record(material.node_tree, appearance_cache) if material.node_tree else None,
                    ]
                put(appearance_cache.get(material))
            for layer in m.uv_layers:
                put(layer.name)
                for uv in layer.data:put(tuple(float(x) for x in uv.uv))
        finally:ev.to_mesh_clear()
    elif obj.type == "CAMERA":
        data = obj.evaluated_get(dg).data
        put(datablock_fields(data, ("type", "lens", "ortho_scale", "shift_x", "shift_y",
                                    "clip_start", "clip_end", "sensor_fit", "sensor_width", "sensor_height")))
    elif obj.type == "LIGHT":
        data = obj.evaluated_get(dg).data
        put(datablock_fields(data, ("type", "energy", "color", "shadow_soft_size", "angle",
                                    "shape", "size", "size_y", "spot_size", "spot_blend", "use_shadow")))
        if data.node_tree is not None:
            put(node_tree_record(data.node_tree, appearance_cache))
    return h.hexdigest()


LAYER_FLAGS = ("exclude", "hide_viewport", "holdout", "indirect_only")


def layer_paths(node, parents=()):
    path = (*parents, node)
    yield path
    for child in node.children:
        yield from layer_paths(child, path)


def effective_path(path):
    excluded = any(node.exclude for node in path)
    return {
        "render": not excluded and not any(node.collection.hide_render for node in path),
        "viewport": not excluded and not any(
            node.hide_viewport or node.collection.hide_viewport for node in path
        ),
        "holdout": any(node.holdout for node in path),
        "indirect_only": any(node.indirect_only for node in path),
    }


def layer_snapshot(scene, peaceful):
    result = {}
    for layer in scene.view_layers:
        paths = list(layer_paths(layer.layer_collection))
        result[layer.name] = {
            "use": layer.use,
            "paths": [
                {
                    "collections": [node.collection.name for node in path],
                    "flags": {flag: getattr(path[-1], flag) for flag in LAYER_FLAGS},
                    "effective": effective_path(path),
                }
                for path in sorted(paths, key=lambda path: tuple(node.collection.name for node in path))
            ],
            "peaceful": {
                "in_layer": peaceful.name in layer.objects,
                "hidden": peaceful.hide_get(view_layer=layer) if peaceful.name in layer.objects else None,
            },
        }
    return result


def collection_snapshot():
    """Record collection flags and hierarchy, including scene root links."""
    return {
        "collections": {
            c.name: {
                "hide_render": c.hide_render,
                "hide_viewport": c.hide_viewport,
                "children": sorted(child.name for child in c.children),
            }
            for c in bpy.data.collections
        },
        "scene_roots": {
            scene.name: sorted(child.name for child in scene.collection.children)
            for scene in bpy.data.scenes
        },
    }


def floor_stations(contract):
    stations = contract["interior_probes"]
    require(isinstance(stations, dict) and len(stations) >= 5, "insufficient hollow stations")
    require(all(isinstance(name, str) and name and isinstance(xy, (list, tuple))
                and len(xy) == 2 and all(type(v) in (int, float) and math.isfinite(v) for v in xy)
                for name, xy in stations.items()), "invalid hollow station")
    # Blender's vectors store float32. Reject sites that collapse to the same ray origin.
    require(len({tuple(Vector(xy)) for xy in stations.values()}) == len(stations),
            "duplicate hollow station coordinates")
    return {name: list(xy) for name, xy in stations.items()}


def expected_parts(contract):
    names = contract["expected_new_objects"]
    require(isinstance(names, list) and all(isinstance(name, str) and name for name in names)
            and len(set(names)) == len(names), "invalid new object inventory")
    return set(names)


def village_snapshot(contract):
    dg=bpy.context.evaluated_depsgraph_get()
    target=bpy.data.objects.get(contract["aftermath_object"])
    peaceful=bpy.data.objects.get(contract["peaceful_object"])
    require(target and peaceful and target!=peaceful and target.type=="MESH","village objects missing")
    tree=bvh(world_triangles(target,dg))
    probes={}
    stations = floor_stations(contract)
    for name, xy in stations.items():
        origin=Vector((xy[0],xy[1],contract["ray_start_z"]))
        loc,_,_,_=tree.ray_cast(origin,Vector((0,0,-1)),contract["ray_length"])
        probes[name] = None if loc is None else float(loc.z)
    appearance_cache = {}
    return {"objects":{o.name:hash_mesh(o,dg,appearance_cache) for o in bpy.data.objects},
            "target":target.name,"peaceful":peaceful.name,"interior_ray_hit_z":probes, "floor_stations":stations,
            "collection_state":collection_snapshot(),
            "scene":bpy.context.scene.name, "active_view_layer":bpy.context.view_layer.name,
            "view_layers":layer_snapshot(bpy.context.scene, peaceful)}


def compare_village(before,after,contract):
    target=contract["aftermath_object"]
    expected = expected_parts(contract)
    require(before["target"]==after["target"]==target and
            before["peaceful"]==after["peaceful"]==contract["peaceful_object"],"identity drift")
    old,new=before["objects"],after["objects"]
    require(target in old and target in new and old[target]!=new[target],"no target delta")
    missing=set(old)-set(new)
    changed=sorted(k for k in old if k in new and old[k]!=new[k] and k!=target)
    added=sorted(set(new)-set(old))
    bad_added=sorted(set(added)-expected)
    absent_added=sorted(expected-set(added))
    lo,hi=contract["floor_hit_range"]
    before_hits=before["interior_ray_hit_z"]; after_hits=after["interior_ray_hit_z"]
    stations = floor_stations(contract)
    require(before_hits.keys() == after_hits.keys() == stations.keys()
            and before["floor_stations"] == after["floor_stations"] == stations, "station identity drift")
    floor=lambda z:z is not None and lo<=z<=hi
    b=sum(floor(z) for z in before_hits.values()); a=sum(floor(z) for z in after_hits.values())
    minimum=contract["minimum_floor_hits"]
    require(type(minimum) is int and 1<=minimum<=len(after_hits),"invalid probe minimum")
    collections_changed=before["collection_state"]!=after["collection_state"]
    layers_changed = any(before[key] != after[key] for key in ("scene", "active_view_layer", "view_layers"))
    ok = (not missing and not changed and not bad_added and not collections_changed
          and not absent_added and not layers_changed and a >= minimum and a > b)
    return {"state":"LOCAL_HOLLOW_QA_PASS" if ok else "HOLD","missing_objects":sorted(missing),
            "changed_protected_objects":changed,"unexpected_new_objects":bad_added,"missing_expected_new_objects":absent_added,
            "added_objects":added,"collection_state_changed":collections_changed,"view_layer_state_changed":layers_changed,
            "floor_hits_before":b,"floor_hits_after":a,
            "total_probes":len(after_hits),"collision":"NOT_RUN","scene_32_views":"NOT_RUN","G2":"NOT_RUN"}


@contextmanager
def phase_visibility(scene, phase, peaceful, aftermath, parts, hidden):
    phase_objects = [peaceful, aftermath, *parts, *hidden]
    approved = set(phase_objects)
    collections = list(aftermath.users_collection)
    initial_objects = {obj: obj.hide_render for obj in phase_objects}
    initial_collections = {col: col.hide_render for col in collections}
    layers = [layer for layer in scene.view_layers if layer.use]
    require(bool(layers), "no enabled render view layer")
    is_aftermath = phase == "aftermath"
    shown = [aftermath, *parts] if is_aftermath else [peaceful]
    try:
        for col in collections:
            require(all(obj in approved for obj in col.objects), "unreviewed phase collection member")
            if col.hide_render and is_aftermath:
                require(all(obj in approved for obj in col.all_objects), "unreviewed phase collection descendant")
                col.hide_render = False
        for obj in phase_objects:
            obj.hide_render = obj not in shown
        for layer in layers:
            paths = [(path[-1].collection, effective_path(path)) for path in layer_paths(layer.layer_collection)]
            for obj in shown:
                require(any(obj.name in col.objects and state["render"]
                            and not state["holdout"] and not state["indirect_only"]
                            for col, state in paths), "phase target has no direct render path")
        yield
    finally:
        for obj, value in initial_objects.items():
            obj.hide_render = value
        for col, value in initial_collections.items():
            col.hide_render = value


def render_village(contract,out,label, *, denoise=True):
    """Registered cameras supplied by reviewed private profile. No scene save."""
    scene=bpy.context.scene
    require(label in ("before","after") and len(contract["views"])==2,"camera registry")
    scene.render.engine="CYCLES";scene.cycles.samples=8;scene.cycles.use_denoising=denoise
    scene.render.resolution_x=640;scene.render.resolution_y=360;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    p=bpy.data.objects[contract["peaceful_object"]]; a=bpy.data.objects[contract["aftermath_object"]]
    parts = [bpy.data.objects.get(name) for name in sorted(expected_parts(contract))]
    require(all((obj is None if label == "before" else obj is not None) for obj in parts),
            "phase addition inventory mismatch")
    parts = [] if label == "before" else parts
    hidden=[bpy.data.objects.get(n) for n in contract["phase_hidden_objects"]]
    require(all(o and o not in (a,p) and o not in parts for o in hidden),"phase visibility inventory")
    previous_camera = scene.camera
    previous_filepath = scene.render.filepath
    try:
        for phase in ("peaceful","aftermath"):
            with phase_visibility(scene, phase, p, a, parts, hidden):
                for i,v in enumerate(contract["views"]):
                    camera=bpy.data.cameras.new("registered_QA");camera.lens=float(v["lens_mm"])
                    obj=bpy.data.objects.new("registered_QA",camera);scene.collection.objects.link(obj)
                    try:
                        obj.location=Vector(v["location"]);obj.rotation_euler=(Vector(v["target"])-obj.location).to_track_quat("-Z","Y").to_euler()
                        scene.camera=obj
                        dest=out/(f"{label}_{phase}_{i}.png")
                        require(not dest.exists(),"render already exists")
                        scene.render.filepath=str(dest)
                        bpy.ops.render.render(write_still=True)
                        require(dest.is_file() and dest.stat().st_size>0,"render missing")
                    finally:
                        bpy.data.objects.remove(obj, do_unlink=True)
                        bpy.data.cameras.remove(camera)

    finally:
        scene.camera = previous_camera
        scene.render.filepath = previous_filepath


def selftest():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    def cube(name,loc,scale):
        bpy.ops.mesh.primitive_cube_add(size=2,location=loc)
        o=bpy.context.object;o.name=name;o.scale=scale;return o
    def plane(name,z):
        bpy.ops.mesh.primitive_plane_add(size=2,location=(0,0,z))
        o=bpy.context.object;o.name=name;return o
    stem=cube("stem",(0,0,0),(0.2,0.2,0.5))
    leaf=plane("leaf",0.8)
    connector=cube("connector",(0,0,0.65),(0.08,0.08,0.25))
    stone=cube("stone",(3,0,0),(0.5,0.5,0.5))
    contract={"leaf_object":"leaf","stem_object":"stem","connector_object":"connector",
              "leaf_vertex_indices":list(range(4)),"stone_objects":["stone"]}
    bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="SURFACE_CONTACT_OBSERVED"
    connector.location.z=1.4;bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="HOLD"
    connector.location.z=0.65;stone.location=(0,0,0.85);bpy.context.view_layer.update()
    assert forest_report(bpy.context.scene,contract)["state"]=="HOLD"
    # Topology-changing evaluation must never be indexed as the original leaf.
    mod=leaf.modifiers.new("subdivide","SUBSURF");mod.levels=1
    bpy.context.view_layer.update()
    try:forest_report(bpy.context.scene,contract)
    except ValueError:pass
    else:raise AssertionError("topology change accepted")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    target=cube("burnt",(0,0,1),(1,1,1))
    peaceful=cube("peaceful",(4,0,1),(1,1,1))
    c={"aftermath_object":"burnt","peaceful_object":"peaceful","expected_new_objects":[],
       "interior_probes":{"F01":[-0.5,-0.5],"F02":[-0.5,0.5],"F03":[0,0],"F04":[0.5,-0.5],"F05":[0.5,0.5]},
       "ray_start_z":4,"ray_length":8,"floor_hit_range":[-0.01,0.05],"minimum_floor_hits":5}
    parent=bpy.data.collections.new("fixture parent")
    bpy.context.scene.collection.children.link(parent)
    child=bpy.data.collections.new("fixture child")
    parent.children.link(child)
    for collection in list(peaceful.users_collection):
        collection.objects.unlink(peaceful)
    child.objects.link(peaceful)
    material = bpy.data.materials.new("protected material")
    material.use_nodes = True
    peaceful.data.materials.append(material)
    shader = material.node_tree.nodes.get("Principled BSDF")
    roughness = shader.inputs["Roughness"]
    texture = material.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.new("fixture image", width=4, height=4)
    texture.image.filepath_raw = "//fixture-original.png"
    camera = bpy.data.objects.new("protected camera", bpy.data.cameras.new("camera fixture"))
    light = bpy.data.objects.new("protected light", bpy.data.lights.new("light fixture", "POINT"))
    for obj in (camera, light):
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update();before=village_snapshot(c)
    target.scale.z=0.01;target.location.z=0.01;bpy.context.view_layer.update()
    after=village_snapshot(c)
    assert compare_village(before,after,c)["state"]=="LOCAL_HOLLOW_QA_PASS"
    for flag in ("hide_render", "hide_viewport"):
        setattr(parent,flag,True)
        bpy.context.view_layer.update()
        report=compare_village(before,village_snapshot(c),c)
        assert report["state"]=="HOLD" and report["collection_state_changed"]
        setattr(parent,flag,False)
    parent.children.unlink(child)
    bpy.context.scene.collection.children.link(child)
    bpy.context.view_layer.update()
    report=compare_village(before,village_snapshot(c),c)
    assert report["state"]=="HOLD" and report["collection_state_changed"]
    bpy.context.scene.collection.children.unlink(child)
    parent.children.link(child)
    bpy.context.view_layer.update()
    assert compare_village(before,village_snapshot(c),c)["state"]=="LOCAL_HOLLOW_QA_PASS"
    for owner, field, protected in ((roughness, "default_value", peaceful),
                                    (camera.data, "lens", camera), (light.data, "energy", light)):
        value = getattr(owner, field)
        setattr(owner, field, value + 0.1)
        bpy.context.view_layer.update()
        report = compare_village(before, village_snapshot(c), c)
        assert report["state"] == "HOLD" and report["changed_protected_objects"] == [protected.name]
        setattr(owner, field, value)
        bpy.context.view_layer.update()
        assert compare_village(before, village_snapshot(c), c)["state"] == "LOCAL_HOLLOW_QA_PASS"
    texture.image.filepath_raw = "//fixture-changed.png"
    report = compare_village(before, village_snapshot(c), c)
    assert report["state"] == "HOLD" and report["changed_protected_objects"] == [peaceful.name]
    texture.image.filepath_raw = "//fixture-original.png"
    assert compare_village(before, village_snapshot(c), c)["state"] == "LOCAL_HOLLOW_QA_PASS"
    link = material.node_tree.links[0]
    from_socket, to_socket = link.from_socket, link.to_socket
    material.node_tree.links.remove(link)
    bpy.context.view_layer.update()
    report = compare_village(before, village_snapshot(c), c)
    assert report["state"] == "HOLD" and report["changed_protected_objects"] == [peaceful.name]
    material.node_tree.links.new(from_socket, to_socket)
    bpy.context.view_layer.update()
    assert compare_village(before, village_snapshot(c), c)["state"] == "LOCAL_HOLLOW_QA_PASS"
    print("C6H_PROTECTED_APPEARANCE_PASS")
    other_layer = bpy.context.scene.view_layers.new("Alternate")
    before["view_layers"] = layer_snapshot(bpy.context.scene, peaceful)
    for flag in LAYER_FLAGS:
        layer_parent = other_layer.layer_collection.children[parent.name]
        setattr(layer_parent, flag, True)
        report = compare_village(before, village_snapshot(c), c)
        assert report["state"] == "HOLD" and report["view_layer_state_changed"], flag
        setattr(layer_parent, flag, False)
        assert compare_village(before, village_snapshot(c), c)["state"] == "LOCAL_HOLLOW_QA_PASS", flag
    other_layer.use = False
    assert compare_village(before, village_snapshot(c), c)["view_layer_state_changed"]
    other_layer.use = True
    peaceful.hide_set(True, view_layer=other_layer)
    assert compare_village(before, village_snapshot(c), c)["state"] == "HOLD"
    peaceful.hide_set(False, view_layer=other_layer)
    assert compare_village(before, village_snapshot(c), c)["state"] == "LOCAL_HOLLOW_QA_PASS"
    peaceful.location.x+=0.1;bpy.context.view_layer.update()
    assert compare_village(before,village_snapshot(c),c)["state"]=="HOLD"
    peaceful.location.x-=0.1;bpy.context.view_layer.update()
    duplicate = dict(c, interior_probes=dict(c["interior_probes"], F02=c["interior_probes"]["F01"]))
    try:
        village_snapshot(duplicate)
    except ValueError as exc:
        assert str(exc) == "duplicate hollow station coordinates"
    else:
        raise AssertionError("duplicate floor station accepted")
    drifted = dict(c, interior_probes=dict(c["interior_probes"]))
    drifted["interior_probes"]["F06"] = drifted["interior_probes"].pop("F05")
    try:
        compare_village(before, village_snapshot(c), drifted)
    except ValueError as exc:
        assert str(exc) == "station identity drift"
    else:
        raise AssertionError("floor station identity drift accepted")
    part = cube("aftermath-unexpected",(9,0,0),(1,1,1))
    bpy.context.view_layer.update()
    assert compare_village(before,village_snapshot(c),c)["unexpected_new_objects"] == [part.name]
    expected = dict(c, expected_new_objects=["aftermath-reviewed"])
    assert compare_village(before,village_snapshot(c),expected)["state"] == "HOLD"
    part.name = "aftermath-reviewed"
    assert compare_village(before,village_snapshot(c),expected)["state"] == "LOCAL_HOLLOW_QA_PASS"
    print("C6H_STATION_AND_ADDITION_INVENTORY_PASS")
    print("ENV_EVALUATED_GEOMETRY_SELFTEST_PASS (collection hierarchy, four View Layer flags, use, object visibility, restoration)")

def render_fixture(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    # Explicit phase-only collection. The peaceful object lives separately.
    col=bpy.data.collections.new("raid-fixture");scene.collection.children.link(col)
    bpy.ops.mesh.primitive_cube_add(size=2)
    a=bpy.context.object;a.name="burnt";a.scale.z=.4
    for c in list(a.users_collection):c.objects.unlink(a)
    col.objects.link(a)
    bpy.ops.mesh.primitive_cube_add(size=2)
    p=bpy.context.object;p.name="peaceful";p.scale.z=1.0
    scene.world=bpy.data.worlds.new("fixture world");scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.65,.65,.65,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=1
    c={"aftermath_object":"burnt","peaceful_object":"peaceful","expected_new_objects":[],
       "phase_hidden_objects":[],"views":[{"location":[4,-6,4],"target":[0,0,0],"lens_mm":35},
                                         {"location":[-4,-6,3],"target":[0,0,0],"lens_mm":35}]}
    scene.render.film_transparent = True
    col.hide_render = True
    before_flags = (col.hide_render, p.hide_render, a.hide_render)
    child = bpy.data.collections.new("unreviewed descendant")
    col.children.link(child)
    bpy.ops.mesh.primitive_cube_add(size=1)
    unrelated = bpy.context.object
    child.objects.link(unrelated)
    try:
        with phase_visibility(scene, "aftermath", p, a, [], []):
            raise AssertionError("unrelated descendant exposed")
    except ValueError as exc:
        assert str(exc) == "unreviewed phase collection descendant"
    assert before_flags == (col.hide_render, p.hide_render, a.hide_render)
    bpy.data.objects.remove(unrelated, do_unlink=True)
    bpy.data.collections.remove(child)
    layer_col = bpy.context.view_layer.layer_collection.children[col.name]
    layer_col.exclude = True
    try:
        with phase_visibility(scene, "aftermath", p, a, [], []):
            raise AssertionError("excluded target accepted")
    except ValueError as exc:
        assert str(exc) == "phase target has no direct render path"
    assert before_flags == (col.hide_render, p.hide_render, a.hide_render) and layer_col.exclude
    layer_col.exclude = False
    out.mkdir(parents=True,exist_ok=False)
    render_village(c,out,"before",denoise=False)
    a.scale.z=.15
    render_village(c,out,"after",denoise=False)
    assert before_flags == (col.hide_render, p.hide_render, a.hide_render)
    names={f.name for f in out.iterdir()}
    assert names=={f"{l}_{p}_{i}.png" for l in ("before","after") for p in ("peaceful","aftermath") for i in range(2)}
    for i in range(2):
        def digest(name):
            data=(out/name).read_bytes();assert data.startswith(b"\x89PNG\r\n\x1a\n")
            return hashlib.sha256(data).hexdigest()
        assert digest(f"before_aftermath_{i}.png")!=digest(f"after_aftermath_{i}.png")
        def pixels(label):
            image = bpy.data.images.load(str(out / f"{label}_peaceful_{i}.png"), check_existing=False)
            try:
                values = array("f", [0.0]) * len(image.pixels)
                image.pixels.foreach_get(values)
                return values
            finally:
                bpy.data.images.remove(image)
        before, after = pixels("before"), pixels("after")
        # Transparent background makes loss of the peaceful silhouette observable.
        assert 0 < sum(a > 0.99 for a in before[3::4]) < len(before) // 4
        assert before[3::4] == after[3::4], "peaceful silhouette changed"
        assert max(abs(a - b) for a, b in zip(before, after)) <= 1 / 255, "peaceful pixels changed"
    print("ENV_REGISTERED_RENDER_FIXTURE_PASS 8 (peaceful alpha exact, pixel tolerance 1/255, phase restored)")


def main():
    args=sys.argv[sys.argv.index("--")+1:]
    if args==["selftest"]:selftest();return
    if len(args)==2 and args[0]=="render-fixture":render_fixture(Path(args[1]));return
    mode,contract_file,outfile=args[:3]
    c=json.loads(Path(contract_file).read_text());out=Path(outfile)
    if mode=="forest":report=forest_report(bpy.context.scene,c)
    elif mode=="village-snapshot":report=village_snapshot(c)
    elif mode=="village-compare":report=compare_village(json.loads(Path(args[3]).read_text()),json.loads(Path(args[4]).read_text()),c)
    elif mode=="village-render":
        render_village(c,out,args[3]);return
    else:raise ValueError("unknown QA mode")
    with out.open("x") as f:json.dump(report,f,indent=2,allow_nan=False)


if __name__=="__main__":main()
