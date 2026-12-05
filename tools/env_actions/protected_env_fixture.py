"""Synthetic public qualification only, actual Blender 5.3.0 edit and reopen."""
import bpy, sys, json, hashlib
from pathlib import Path
root=Path(sys.argv[sys.argv.index("--")+1])
assert tuple(bpy.app.version)==(5,3,0)
root.mkdir(parents=True,exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
o=bpy.context.object
o.name="synthetic_transport_fixture"
src=root/"source.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(src))
s=hashlib.sha256(src.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(src))
o=bpy.data.objects["synthetic_transport_fixture"]
o.scale=(1.25,0.75,1.5)
bpy.context.view_layer.update()
bpy.context.scene.render.image_settings.file_format="PNG"
out=root/"candidate.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(out))
bpy.ops.wm.open_mainfile(filepath=str(out))
assert tuple(bpy.data.objects["synthetic_transport_fixture"].scale)==(1.25,0.75,1.5)
assert hashlib.sha256(src.read_bytes()).hexdigest()==s
(root/"receipt.json").write_text(json.dumps({"blender":bpy.app.version_string,"source_sha256":s,
"candidate_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"save_reopen":"PASS",
"scope":"SYNTHETIC_PUBLIC_FIXTURE_NOT_PRODUCTION"}))
print("NATIVE_FIXTURE_SAVE_REOPEN_PASS")
