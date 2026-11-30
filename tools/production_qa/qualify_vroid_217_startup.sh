#!/usr/bin/env bash
# Qualified publisher bytes only. Isolated runner, read-only UI observations.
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
ditto "$app" "$root/VRoidStudio.app"
hdiutil detach "$mount"
attached=0
app="$root/VRoidStudio.app"
codesign --verify --deep --strict "$app"
cat > "$root/observe.swift" <<'SWIFT'
import AppKit
import CoreGraphics
import Vision
import Foundation

let bundle = "net.pixiv.vroid.macosx"
let apps = NSRunningApplication.runningApplications(withBundleIdentifier: bundle)
let expected = URL(fileURLWithPath: CommandLine.arguments[1]).standardizedFileURL.resolvingSymlinksInPath()
let live = apps.filter { !$0.isTerminated && $0.bundleURL?.standardizedFileURL.resolvingSymlinksInPath() == expected }
let front = NSWorkspace.shared.frontmostApplication
let foreground = live.count == 1 && front?.processIdentifier == live[0].processIdentifier
print("VROID217_BUNDLE_COUNT \(apps.count) PROCESS_COUNT \(live.count) FOREGROUND \(foreground ? 1 : 0) INPUT_ACCESS \(CGPreflightPostEventAccess() ? 1 : 0)")
guard foreground else { exit(3) }
if CommandLine.arguments.count == 2 { exit(0) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
try VNImageRequestHandler(url: URL(fileURLWithPath: CommandLine.arguments[2])).perform([req])
let rows = (req.results ?? []).compactMap { r -> (String, CGRect)? in
    guard let s = r.topCandidates(1).first?.string else { return nil }
    return (s.trimmingCharacters(in: .whitespacesAndNewlines).lowercased(), r.boundingBox)
}
let bounds = CGDisplayBounds(CGMainDisplayID())
print("VROID217_DISPLAY \(Int(bounds.width)) \(Int(bounds.height)) OCR_ROWS \(rows.count)")
let labels = [("get_started","get started"), ("welcome","welcome to vroid studio"), ("sample_models","sample models"), ("new","new"), ("terms","terms of use"), ("privacy","privacy policy"), ("agree","agree"), ("ad","advertisement"), ("remove_ads","remove ads"), ("premium","pixiv premium"), ("face","face"), ("hairstyle","hairstyle"), ("body","body"), ("outfit","outfit")]
for (name, label) in labels {
    let hits = rows.filter { $0.0 == label }
    print("VROID217_ANCHOR \(name) COUNT \(hits.count)")
    if hits.count == 1 {
        let b = hits[0].1
        print(String(format:"VROID217_LOCATOR %@ %.4f %.4f %.4f %.4f", name, Double(b.minX), Double(1-b.maxY), Double(b.width), Double(b.height)))
    }
}
let texts = Set(rows.map { $0.0 })
if texts.contains("get started") || texts.contains("welcome to vroid studio") || (texts.contains("sample models") && texts.contains("new")) || (texts.contains("agree") && (texts.contains("terms of use") || texts.contains("privacy policy"))) {
    print("VROID217_RECOGNIZED_STARTUP_UI")
} else {
    print("VROID217_UNRECOGNIZED_UI_NO_INPUT")
    exit(4)
}
SWIFT
swiftc "$root/observe.swift" -o "$root/observe"
# Causal change: launch the exact verified executable as an owned child.
# The previous LaunchServices open returned zero but no verified process was observed.
# Keep raw process/player logs local; emit only finite diagnostic categories.
python3 - "$root" "$app" <<'PY'
import pathlib, plistlib, re, subprocess, sys, time
root, app = map(pathlib.Path, sys.argv[1:])
info = plistlib.loads((app/"Contents/Info.plist").read_bytes())
name = info["CFBundleExecutable"]
assert name == pathlib.Path(name).name
exe = app/"Contents/MacOS"/name
assert exe.is_file() and not exe.is_symlink()
print("VROID217_EXECUTABLE_ARCH", subprocess.check_output(["lipo","-archs",str(exe)], text=True, timeout=10).strip(), flush=True)
print("VROID217_HOST_ARCH", subprocess.check_output(["uname","-m"], text=True, timeout=10).strip(), flush=True)
patterns = {
    "graphics": r"Metal|graphics device|GfxDevice|GPU",
    "crash": r"crash|SIGSEGV|SIGABRT|fatal error",
    "dependency": r"dyld|Library not loaded|bad CPU type|architecture",
    "license": r"licen[cs]e|terms of use",
    "network": r"network|connection|HTTP|TLS",
    "unity": r"Unity|Initialize engine",
}
def diagnostics():
    data = ""
    for filename in ("player.log", "process.log"):
        file = root/filename
        if file.is_file():
            with file.open("rb") as f:
                f.seek(max(0,file.stat().st_size-1024*1024))
                data += f.read().decode(errors="replace")
            print("VROID217_LOG_BYTES", filename, file.stat().st_size, flush=True)
    for label, pattern in patterns.items():
        print("VROID217_DIAGNOSTIC", label, int(bool(re.search(pattern,data,re.I))), flush=True)
with (root/"process.log").open("wb") as out:
    try:
        p = subprocess.Popen([str(exe), "-logFile", str(root/"player.log")],
                             cwd=exe.parent, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    except OSError as e:
        print("VROID217_EXEC_ERROR_ERRNO", e.errno, flush=True)
        diagnostics()
        raise SystemExit(1)
    print("VROID217_CHILD_STARTED", flush=True)
    recognized=0
    try:
        for delay in (10, 15, 25, 30, 30):
            time.sleep(delay)
            code=p.poll()
            print("VROID217_CHILD_ALIVE", int(code is None), flush=True)
            if code is not None:
                print("VROID217_CHILD_EXIT", code, flush=True)
                diagnostics()
                raise SystemExit(1)
            if subprocess.run([str(root/"observe"),str(app)],timeout=15).returncode == 0:
                subprocess.run(["screencapture","-x",str(root/"screen.png")],check=True,timeout=15)
                if subprocess.run([str(root/"observe"),str(app),str(root/"screen.png")],timeout=20).returncode == 0:
                    recognized+=1
                else:
                    recognized=0
                if recognized>=2:
                    print("VROID217_STARTUP_UI_TWO_OBSERVATIONS_PASS_NO_INPUT",flush=True)
                    raise SystemExit(0)
            else:
                recognized=0
        diagnostics()
        print("VROID217_STARTUP_UI_HOLD_NO_INPUT",flush=True)
        raise SystemExit(1)
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)
PY
