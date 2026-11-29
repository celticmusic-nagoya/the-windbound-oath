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
print("VROID217_PROCESS_COUNT \(live.count) FOREGROUND \(foreground ? 1 : 0) INPUT_ACCESS \(CGPreflightPostEventAccess() ? 1 : 0)")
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
# Only the exact signed bundle is launched. Do not interact with its UI.
open -n -a "$app" --args -logFile "$root/player.log"
echo "VROID217_LAUNCH_REQUESTED"
recognized=0
for delay in 20 20 30 30; do
  sleep "$delay"
  if "$root/observe" "$app"; then
    screencapture -x "$root/screen.png"
    if "$root/observe" "$app" "$root/screen.png"; then
      recognized=$((recognized+1))
    else
      recognized=0
    fi
    if [ "$recognized" -ge 2 ]; then
      echo "VROID217_STARTUP_UI_TWO_OBSERVATIONS_PASS_NO_INPUT"
      exit 0
    fi
  else
    recognized=0
  fi
done
echo "VROID217_STARTUP_UI_HOLD_NO_INPUT"
exit 1
