"""Public synthetic fixture only: native dependency discovery and in-memory binding.
No production source, credentials, private paths, native output or production acceptance.
Uses the existing shared environment qualification workflow.
"""
import hashlib, json, struct, sys, wave, zlib
from pathlib import Path
import bpy

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def png(p):
    def chunk(k, v):
        return struct.pack(">I",len(v))+k+v+struct.pack(">I",zlib.crc32(k+v)&0xffffffff)
    p.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,2,0,0,0))
                  +chunk(b"IDAT",zlib.compress(bytes([0,120,100,80])))+chunk(b"IEND",b""))

def inventory():
    images = []
    for img in bpy.data.images:
        images.append(dict(name=img.name, stored_path=img.filepath, source=img.source,
                           packed=bool(img.packed_file), linked=bool(img.library)))
    external = {i["stored_path"] for i in images if i["source"]=="FILE" and not i["packed"]}
    paths = {str(k):sorted(set(bpy.utils.blend_paths(absolute=False, packed=k, local=False)))
             for k in (False,True)}
    return dict(images=images, libraries=[l.name for l in bpy.data.libraries],
                paths=paths, external=sorted(external),
                unclassified=sorted(set(paths["False"])-external),
                missing=sorted(external-set(paths["False"])))

def main():
    need(tuple(bpy.app.version)==(5,3,0),"VERSION")
    inp,out=map(Path,sys.argv[sys.argv.index("--")+1:][:2])
    spec=json.loads((inp/"source").read_bytes())
    need(spec["schema"]=="two-env-qual-fixture/1","PUBLIC_FIXTURE_SOURCE")
    out.mkdir(parents=True)
    work=inp/"synthetic_dependencies"; work.mkdir()
    deps=work/"dependencies"; deps.mkdir()
    for name in ("external","packed","replacement"):
        png(deps/(name+".png"))
    wav=deps/"unclassified.wav"
    with wave.open(str(wav),"wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(b"\0"*160)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    external=bpy.data.images.load(str(deps/"external.png")); external.name="fixture_external"; external.use_fake_user=True
    packed=bpy.data.images.load(str(deps/"packed.png")); packed.name="fixture_packed"; packed.pack(); packed.use_fake_user=True
    gen=bpy.data.images.new("fixture_generated",1,1); gen.use_fake_user=True
    sound=bpy.data.sounds.load(str(wav)); sound.use_fake_user=True
    external.filepath="//dependencies/external.png"
    packed.filepath="//dependencies/packed.png"
    sound.filepath="//dependencies/unclassified.wav"
    source=work/"source.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source),relative_remap=False)
    before=digest(source)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    report=inventory()
    rows={i["name"]:i for i in report["images"]}
    checks={}
    def check(name, value):
        checks[name]=bool(value)
    check("unpacked_reopened",rows["fixture_external"]["source"]=="FILE" and not rows["fixture_external"]["packed"])
    check("packed_reopened",rows["fixture_packed"]["packed"])
    check("generated_reopened",rows["fixture_generated"]["source"]=="GENERATED")
    check("no_linked_library",not report["libraries"])
    check("external_in_unpacked_paths",rows["fixture_external"]["stored_path"] in report["paths"]["False"])
    check("sound_detected",any(p.endswith("unclassified.wav") for p in report["unclassified"]))
    check("unclassified_not_preflight_pass",bool(report["unclassified"]))
    # Binding trial uses identical generated image bytes, not a production substitute.
    image=bpy.data.images["fixture_external"]; old=image.filepath
    target=(deps/"replacement.png").resolve(strict=True)
    check("target_inside_work",target.is_relative_to(work.resolve()))
    check("target_exact_bytes",digest(target)==digest(deps/"external.png"))
    image.filepath=str(target)
    image.reload()
    check("in_memory_path_changed",image.filepath==str(target))
    check("reloaded_image_dimensions",tuple(image.size)==(1,1))
    image.filepath=old
    image.reload()
    check("source_bytes_unchanged",digest(source)==before)
    check("original_path_restored",image.filepath==old)
    # Synthetic filenames are the only paths written to the artifact; no runner absolute paths.
    for row in report["images"]:
        if Path(row["stored_path"]).is_absolute() and not row["stored_path"].startswith("//"):
            row["stored_path"]=Path(row["stored_path"]).name
    def safe(p):
        return Path(p).name if Path(p).is_absolute() and not p.startswith("//") else p
    for field in ("external","unclassified","missing"):
        report[field]=[safe(p) for p in report[field]]
    report["paths"]={k:[safe(p) for p in v] for k,v in report["paths"].items()}
    result=dict(scope="synthetic only; not production preflight",blender=bpy.app.version_string,
                source_sha256=before,source_after_sha256=digest(source),inventory=report,
                checks=checks,status="PASS" if all(checks.values()) else "FAIL")
    (out/"dependency_fixture.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("NATIVE_DEPENDENCY_FIXTURE",json.dumps(checks,sort_keys=True))
    need(all(checks.values()),"FIXTURE_CHECK_FAILED")

if __name__=="__main__":
    main()
