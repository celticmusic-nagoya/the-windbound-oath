"""Shared env route qualification (TWO-ENV-P9-R2): build a PUBLIC fixture (bedded wall with a re-entrant gully and an
overhang, two suns, CC0 Poly Haven coastal_cliff_04 1k diffuse) and run the exact cliff dark-band diagnostic and band
attribution used for #421 on it. Output is public-safe (fixture only).
Args after --: IN_DIR OUT_DIR   (IN_DIR/source = fixture_spec.json, IN_DIR/in/... = pinned inputs)"""
import bpy, bmesh, json, math, subprocess, sys, hashlib
from pathlib import Path
from mathutils import Vector, Euler

IN, OUT = (Path(p) for p in sys.argv[sys.argv.index("--") + 1:][:2])
spec = json.loads((IN / "source").read_text())
OUT.mkdir(parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
w = spec["wall"]
bm = bmesh.new()
nx, nz = 96, 48
grid = {}
for i in range(nx + 1):
    for j in range(nz + 1):
        x = -w["length"] / 2 + w["length"] * i / nx
        z = w["height"] * j / nz
        bed = math.sin(z / w["height"] * w["beds"] * math.pi) * 0.25          # alternating hard/soft beds
        gully = -w["gully_depth"] * math.exp(-((x - w["gully_x"]) / w["gully_width"]) ** 2)
        over = 1.2 * max(0.0, (z - 0.6 * w["height"]) / w["height"]) * math.exp(-((x - w["overhang_x"]) / 3.0) ** 2) * 3
        grid[i, j] = bm.verts.new((x, -(bed + gully + over), z))
for i in range(nx):
    for j in range(nz):
        bm.faces.new([grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]])
me = bpy.data.meshes.new("QualWall"); bm.to_mesh(me); bm.free()
wall = bpy.data.objects.new("CJ_qual_wall", me); sc.collection.objects.link(wall)
uv = me.uv_layers.new()
for lp in me.loops:
    v = me.vertices[lp.vertex_index].co
    uv.data[lp.index].uv = (v.x / 8.0, v.z / 8.0)
mat = bpy.data.materials.new("qual_rock"); mat.use_nodes = True
nt = mat.node_tree; tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str((IN / spec["texture"]).resolve()))
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
me.materials.append(mat)
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0)); bpy.context.object.name = "Sea level"
for s in spec["suns"]:
    ld = bpy.data.lights.new(s["name"], "SUN"); ld.energy = s["energy"]
    lo = bpy.data.objects.new(s["name"], ld); sc.collection.objects.link(lo)
    lo.rotation_euler = Euler([math.radians(a) for a in s["rot_deg"]])
world = bpy.data.worlds.new("qual sky"); world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.4, 0.55, 1); sc.world = world
c = spec["camera"]; cd = bpy.data.cameras.new(c["name"]); cd.lens = c["lens"]
co = bpy.data.objects.new(c["name"], cd); sc.collection.objects.link(co); co.location = c["loc"]
co.rotation_euler = (Vector(c["look"]) - Vector(c["loc"])).to_track_quat("-Z", "Y").to_euler(); sc.camera = co
fixture = OUT / "qual_fixture.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(fixture))
digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
root = Path(__file__).resolve().parents[3]
diag = root / "tools/map_blender/lind/dark_band_diagnose.py"
subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(diag), "--",
                str(fixture), str(OUT / "diag"), "--sha256", digest, "--camera", c["name"], "--res", "320", "180",
                "--samples", "8"], check=True)
band = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                       str(root / "tools/map_blender/lind/analyze_band.py"), "--", str(OUT / "diag"), c["name"]],
                      check=True, capture_output=True, text=True).stdout
band = band[band.index("{"):band.rindex("}") + 1]
(OUT / "band_attribution.json").write_text(band)
print("QUAL_DONE", digest)
