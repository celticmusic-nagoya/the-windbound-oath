"""Qualify exact MAP-CODEX public discovery candidate on Blender 5.3.0.
Synthetic input only. Never reads production bytes or enables protected execution.
"""
import bpy, hashlib, json, struct, subprocess, sys, wave, zlib
from pathlib import Path

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def png(p):
    def chunk(k,v):
        return struct.pack(">I",len(v))+k+v+struct.pack(">I",zlib.crc32(k+v)&0xffffffff)
    p.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
        +chunk(b"IDAT",zlib.compress(bytes([0,120,100,80])))+chunk(b"IEND",b""))

def main():
    need(tuple(bpy.app.version)==(5,3,0),"RUNTIME")
    inp,out=map(Path,sys.argv[sys.argv.index("--")+1:][:2])
    need(json.loads((inp/"source").read_bytes())["schema"]=="two-env-qual-fixture/1","SYNTHETIC_ONLY")
    candidate=Path(__file__).parent/"fixtures/protected_env_native_codex_candidate.py"
    raw=candidate.read_bytes()
    need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="34d2d84eeca961db849eea18a066286a68b84ca8","CANDIDATE_BLOB")
    need(digest(candidate)=="748f81431aae6b5ec02f45ca9a150cc113bc6bcfa73c3299756463d6f8f286da","CANDIDATE_SHA")
    out.mkdir(parents=True)
    work=inp/"discovery_candidate";work.mkdir()
    deps=work/"dependencies";deps.mkdir()
    for name in ("external","packed"):
        png(deps/(name+".png"))
    with wave.open(str(deps/"unclassified.wav"),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b"\0"*160)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    bpy.context.object.name="F01 aftermath | ash floor synthetic"
    img=bpy.data.images.load(str(deps/"external.png"));img.name="fixture_external";img.use_fake_user=True
    img.filepath="//dependencies/external.png"
    packed=bpy.data.images.load(str(deps/"packed.png"));packed.name="fixture_packed";packed.pack();packed.use_fake_user=True
    packed.filepath="//dependencies/packed.png"
    gen=bpy.data.images.new("fixture_generated",1,1);gen.use_fake_user=True
    source=work/"source.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source),relative_remap=False)
    clean_sha=digest(source)
    tests={}
    def test(name,value):
        tests[name]=bool(value)
        need(value,name)
    def run(source,mode,output,arg,ok,reason=None):
        cmd=[bpy.app.binary_path,"-b","--factory-startup","--disable-autoexec",str(source),
             "--python-exit-code","1","--python",str(candidate),"--",mode,str(output),str(arg)]
        r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
        if (r.returncode==0)!=ok or (reason and reason not in r.stdout):
            print(r.stdout,flush=True)
            raise RuntimeError("CANDIDATE_UNEXPECTED_EXIT:"+mode)
        return r
    def inv(source,expected,name):
        output=out/name
        run(source,"inventory",output,expected,True)
        return json.loads(output.read_bytes())
    clean=inv(source,clean_sha,"clean_inventory.json")
    test("inventory_only",clean["status"]=="INVENTORY_ONLY_NOT_PREFLIGHT" and not clean["holds"])
    test("external_and_packed",clean["external_image_paths"]==["//dependencies/external.png"]
         and "//dependencies/packed.png" not in clean["reported_blend_paths"]
         and "//dependencies/packed.png" in clean["blend_paths_packed_true"])
    test("generated",any(i["name"]=="fixture_generated" and i["source"]=="GENERATED" for i in clean["images"]))
    wrong=out/"wrong.json"
    run(source,"inventory",wrong,"0"*64,False,"SOURCE_SHA")
    test("wrong_source_hash_no_output",not wrong.exists())
    run(source,"inventory",out/"clean_inventory.json",clean_sha,False,"FileExistsError")
    test("existing_output_unchanged",json.loads((out/"clean_inventory.json").read_bytes())==clean)
    (work/"dependencies.json").write_text(json.dumps({"dependencies/external.png":digest(deps/"external.png")}))
    run(source,"preflight",out/"clean_preflight.json",work,True)
    run(source,"reopen",out/"clean_reopen.json",work,True)
    test("legacy_preflight_reopen",all(json.loads((out/n).read_bytes())["status"]=="PASS"
         for n in ("clean_preflight.json","clean_reopen.json")))
    (work/"dependencies.json").write_text(json.dumps({"dependencies/external.png":"0"*64}))
    wrong_dep=out/"wrong_dep.json"
    run(source,"preflight",wrong_dep,work,False,"DEPENDENCY_SHA")
    test("legacy_bad_hash_rejected",not wrong_dep.exists())
    test("clean_native_unchanged",digest(source)==clean_sha)
    # Deliberate separate synthetic source containing a non-image dependency.
    sound=bpy.data.sounds.load(str(deps/"unclassified.wav"));sound.use_fake_user=True
    sound.filepath="//dependencies/unclassified.wav"
    dirty_dir=inp/"discovery_audio";dirty_dir.mkdir()
    dirty=dirty_dir/"source.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(dirty),relative_remap=False)
    dirty_sha=digest(dirty)
    observed=inv(dirty,dirty_sha,"audio_inventory.json")
    test("unclassified_audio_hold","UNCLASSIFIED_BLEND_PATHS" in observed["holds"]
         and "//dependencies/unclassified.wav" in observed["unclassified_paths"])
    test("audio_native_unchanged",digest(dirty)==dirty_sha and digest(source)==clean_sha)
    test("candidate_exact_bytes",digest(candidate)=="748f81431aae6b5ec02f45ca9a150cc113bc6bcfa73c3299756463d6f8f286da")
    result=dict(scope="synthetic candidate CLI only; protected route NOT_RUN",blender=bpy.app.version_string,
                candidate_sha256=digest(candidate),checks=tests,status="PASS")
    (out/"candidate_qualification.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("CODEX_DISCOVERY_530_FIXTURE_PASS",json.dumps(tests,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
