"""Reviewed native preflight/reopen. No private metadata is printed to public logs."""
import bpy,json,sys
from pathlib import Path
mode,output=sys.argv[sys.argv.index("--")+1:]
assert tuple(bpy.app.version)==(5,3,0)
assert mode in ("preflight","reopen")
# Unpacked external assets must be restored by the exact reviewed dependency contract.
missing=[]
for img in bpy.data.images:
    if img.source=="FILE" and not img.packed_file:
        path=Path(bpy.path.abspath(img.filepath,library=img.library)).resolve()
        if not path.is_file():missing.append("image")
for lib in bpy.data.libraries:
    if not Path(bpy.path.abspath(lib.filepath,library=lib.parent)).is_file():missing.append("library")
assert not missing,"UNRESOLVED_NATIVE_DEPENDENCY"
assert len(bpy.data.objects)>0
if mode=="reopen":
    assert any(o.name.startswith("F01 aftermath | ash floor") for o in bpy.data.objects)
with open(output,"x") as f:
    json.dump({"mode":mode,"blender":bpy.app.version_string,"objects":len(bpy.data.objects),"missing_dependencies":len(missing),"status":"PASS"},f)
