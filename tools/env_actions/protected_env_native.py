"""Reviewed native dependency preflight and reopen. Private output only."""
import bpy,hashlib,json,sys
from pathlib import Path
mode,output,work=sys.argv[sys.argv.index("--")+1:]
work=Path(work).resolve()
expected=json.loads((work/"dependencies.json").read_text())
assert tuple(bpy.app.version)==(5,3,0)
assert mode in ("preflight","reopen")
def verify(path):
    # Relative Blender paths must resolve to an explicitly restored dependency.
    f=Path(path).resolve()
    assert f.is_relative_to(work) and f.is_file(),"DEPENDENCY_OUTSIDE_WORK_OR_MISSING"
    k=f.relative_to(work).as_posix()
    assert k in expected,"UNPINNED_EXTERNAL_DEPENDENCY"
    with f.open("rb") as inp:
        assert hashlib.file_digest(inp,"sha256").hexdigest()==expected[k],"DEPENDENCY_SHA"
    return k
used=set()
for img in bpy.data.images:
    if img.source=="FILE" and not img.packed_file:
        used.add(verify(bpy.path.abspath(img.filepath,library=img.library)))
    elif img.source in ("MOVIE","SEQUENCE","TILED"):
        # Multi-file dependencies require an independently reviewed adapter.
        assert False,"UNQUALIFIED_MULTIFILE_DEPENDENCY"
for lib in bpy.data.libraries:
    used.add(verify(bpy.path.abspath(lib.filepath,library=lib.parent)))
assert len(bpy.data.objects)>0
if mode=="reopen":
    assert any(o.name.startswith("F01 aftermath | ash floor") for o in bpy.data.objects)
with open(output,"x") as f:
    json.dump({"mode":mode,"blender":bpy.app.version_string,"objects":len(bpy.data.objects),
               "verified_dependencies":len(used),"status":"PASS"},f)
