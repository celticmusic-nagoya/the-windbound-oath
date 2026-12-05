"""Synthetic fixture only: generate, edit restored bytes, and verify native reopen."""
import bpy,sys
from pathlib import Path
mode,src,dest=sys.argv[sys.argv.index("--")+1:]
assert tuple(bpy.app.version)==(5,3,0)
name="synthetic_transport_fixture"
if mode=="seed":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    bpy.context.object.name=name
    image = bpy.data.images.new("synthetic external image", width=1, height=1)
    image.source = "FILE"
    image.filepath = "//synthetic-missing-texture.png"
    image.use_fake_user = True
    sound = bpy.data.sounds.load("//synthetic-missing-audio.wav", check_existing=False)
    sound.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=src,compress=False)
elif mode=="edit":
    bpy.ops.wm.open_mainfile(filepath=src,load_ui=False)
    assert tuple(bpy.data.objects[name].scale)==(1.0,1.0,1.0)
    assert not Path(dest).exists()
    bpy.data.objects[name].scale=(1.25,0.75,1.5)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=dest,compress=False)
elif mode=="verify":
    bpy.ops.wm.open_mainfile(filepath=src,load_ui=False)
    assert tuple(bpy.data.objects[name].scale)==(1.25,0.75,1.5)
    print("NATIVE_FIXTURE_REOPEN_PASS")
else:raise ValueError("unknown fixture operation")
