#!/usr/bin/env bash
# Static audit of notarized publisher bundle. Never execute any bundle code.
# No input events, agreement acceptance, ad manipulation, asset or public screenshot.
set -euo pipefail
umask 077
test "$GITHUB_EVENT_NAME" = pull_request
test "$(uname -s)" = Darwin
root="$(mktemp -d "$RUNNER_TEMP/two-vroid217-ui.XXXXXX")"
mount="$root/mount"
mkdir "$mount"
attached=0
cleanup() {
  if [ "$attached" = 1 ]; then hdiutil detach "$mount" >/dev/null || true; fi
}
trap cleanup EXIT
test ! -e "$HOME/Documents/Morwen-resume.vroid"
test ! -e "$HOME/Documents/model.vroid"
url='https://download.vroid.com/dist/OmXpG14ctq/VRoidStudio-v2.17.0-mac.dmg'
curl --fail --silent --show-error --proto '=https' --max-time 300 \
  --max-filesize 1600000000 "$url" -o "$root/VRoid217.dmg"
echo "ee112b021da9ab40912ff399b933c9021e99bb0320c9a40ec3c81d8cdcbd90a9  $root/VRoid217.dmg" | shasum -a 256 -c
hdiutil verify "$root/VRoid217.dmg" > "$root/verify.log" 2>&1
hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$root/VRoid217.dmg" > "$root/attach.log" 2>&1
attached=1
app="$mount/VRoidStudio.app"
test -d "$app"
test ! -L "$app"
codesign --verify --deep --strict "$app"
spctl --assess --type execute -vv "$app"
codesign -dv --verbose=4 "$app" > "$root/signature.log" 2>&1
grep -Fxq 'TeamIdentifier=Q76D8M83GL' "$root/signature.log"
grep -Fxq 'Identifier=net.pixiv.vroid.macosx' "$root/signature.log"
grep -Fxq 'Authority=Developer ID Application: Pixiv Inc. (Q76D8M83GL)' "$root/signature.log"
python3 - "$app" <<'PY'
import pathlib, plistlib, sys
p=pathlib.Path(sys.argv[1])
d=plistlib.loads((p/"Contents/Info.plist").read_bytes())
assert d["CFBundleIdentifier"]=="net.pixiv.vroid.macosx"
assert d["CFBundleShortVersionString"]=="2.17.0"
PY
# Read the mounted signed package in place. No installation or launch.
python3 - "$app" <<'PY'
import pathlib, plistlib, re, subprocess, sys
app=pathlib.Path(sys.argv[1])
contents=app/"Contents"
info=plistlib.loads((contents/"Info.plist").read_bytes())
exe_name=info["CFBundleExecutable"]
assert exe_name == pathlib.Path(exe_name).name
exe=contents/"MacOS"/exe_name
assert exe.is_file() and not exe.is_symlink()
def run(*args):
    return subprocess.check_output(args, text=True, timeout=20, stderr=subprocess.STDOUT)
def rel(p):
    return str(p.relative_to(app))
print("VROID217_STATIC_HOST",run("sw_vers","-productVersion").strip(),run("uname","-m").strip())
print("VROID217_STATIC_MIN_OS",info.get("LSMinimumSystemVersion","UNSET"))
print("VROID217_STATIC_ENTRY",exe_name,run("file","-b",str(exe)).strip())
# Check direct arm64 Mach-O load commands and runtime paths; system shared cache
# libraries are not necessarily individual filesystem files.
def dependencies(p):
    archs=run("lipo","-archs",str(p)).strip().split()
    print("VROID217_BINARY",rel(p),"ARCH",",".join(archs))
    if "arm64" not in archs:
        print("VROID217_ARM64_ABSENT",rel(p))
        return
    load=run("otool","-arch","arm64","-l",str(p))
    rpaths=re.findall(r"(?m)^\s*cmd LC_RPATH\s*\n\s*cmdsize \d+\s*\n\s*path (.+?) \(offset \d+\)",load)
    for v in re.findall(r"(?m)^\s*minos ([0-9.]+)",load):
        print("VROID217_BINARY_MIN_OS",rel(p),v)
    for rp in rpaths:
        print("VROID217_RPATH",rel(p),rp)
    def expand(x):
        if x.startswith("@loader_path/"):
            return p.parent/x[len("@loader_path/"):]
        if x.startswith("@executable_path/"):
            return exe.parent/x[len("@executable_path/"):]
        if x.startswith("/"):
            return pathlib.Path(x)
        return None
    for dep in run("otool","-arch","arm64","-L",str(p)).splitlines()[1:]:
        name=dep.strip().split(" (compatibility version",1)[0]
        if not name: continue
        if name.startswith(("/usr/lib/","/System/Library/")):
            state="SYSTEM_SHARED_CACHE_NOT_RESOLVED"
        elif name.startswith("@rpath/"):
            candidates=[q/name[len("@rpath/"):] for rp in rpaths if (q:=expand(rp)) is not None]
            state="LOCAL_PRESENT" if any(q.is_file() for q in candidates) else "RPATH_CONTEXT_REVIEW"
        else:
            q=expand(name)
            state="LOCAL_PRESENT" if q is not None and q.is_file() else "PATH_REVIEW"
        print("VROID217_LOAD_DEP",rel(p),name,state)
# Bounded inventory; no recursive execution or disassembly of application logic.
dependencies(exe)
unity=list(contents.rglob("UnityPlayer.dylib"))
print("VROID217_UNITY_LIBRARY_COUNT",len(unity))
for p in unity:
    assert p.is_file()
    dependencies(p)
plugins=[p for p in contents.rglob("*.dylib") if p.is_file() and not p.is_symlink() and p not in unity]
print("VROID217_DYLIB_COUNT",len(plugins))
assert len(plugins)<=300, "inventory bound exceeded"
for p in plugins:
    try:
        archs=run("lipo","-archs",str(p)).strip().split()
        if "arm64" not in archs:
            print("VROID217_PLUGIN_ARM64_ABSENT",rel(p),",".join(archs))
    except subprocess.CalledProcessError:
        print("VROID217_PLUGIN_FORMAT_REVIEW",rel(p))
print("VROID217_STATIC_AUDIT_COMPLETE_NOT_LAUNCHED")
PY
