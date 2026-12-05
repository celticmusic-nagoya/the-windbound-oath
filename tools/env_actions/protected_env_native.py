"""Reviewed native dependency preflight and reopen. Private output only."""
import bpy,hashlib,json,re,sys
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



def main():
    mode, output, argument = sys.argv[sys.argv.index("--") + 1:]
    if mode == "inventory":
        inventory_native(argument, output)
        return
    preflight(mode, output, argument)


def preflight(mode, output, work):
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


if __name__ == "__main__":
    main()
