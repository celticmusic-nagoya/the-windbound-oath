#!/usr/bin/env bash
# Operation candidate only: existing reviewed worker must check owner/fence and
# supply the signed VRoid 2.16.0 app + qualified two-gui. No launcher/transport.
# No legacy native source, imported texture, or old candidate parameter is read.
set -euo pipefail
umask 077
: "${RUNNER_TEMP:?}" "${GITHUB_WORKSPACE:?}" "${HOME:?}"
test "${GITHUB_ACTIONS:-}" = true
test "${RUNNER_OS:-}" = macOS
test -z "${DEST_TOKEN:-}${GH_TOKEN:-}${GITHUB_TOKEN:-}"
case "$(pwd -P)" in "$RUNNER_TEMP"/morwen-clean-*) ;; *) exit 1 ;; esac
app="$RUNNER_TEMP/VRoidStudio.app"
gui="$RUNNER_TEMP/two-gui"
docs="$HOME/Documents"
source_file="$docs/model.vroid"
startup="$GITHUB_WORKSPACE/tools/production_qa/morwen_public_recovery_startup.sh"
# The immutable prefix is the established install/launch/home-control procedure;
# exclude EVERYTHING from its old-source boundary onward.
test "$(git hash-object "$startup")" = abdb65aeebc9ade3bbebaba7dabb5599d7d1d55c
test -x "$gui"
test -d "$app"
test -d "$docs"
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$app/Contents/Info.plist")" = 2.16.0
codesign --verify --deep --strict "$app"
test ! -e evidence
test ! -L evidence
mkdir evidence
no_legacy_files() {
  local found
  found="$(find "$docs" "$RUNNER_TEMP" -path "$app" -prune -o -type f \( -iname '*.vroid' -o -iname '*.vroidcustomitem' -o -iname '*.vrm' -o -iname '*.blend' -o -iname '*.xwear' \) -print -quit)"
  test -z "$found"
}
no_legacy_files
prefix="$RUNNER_TEMP/morwen-clean-home.sh"
test ! -e "$prefix"
test ! -L "$prefix"
test "$(grep -Fc '# Preserve immutable input before attempting any GUI action.' "$startup")" = 1
sed '/^# Preserve immutable input before attempting any GUI action\.$/,$d' "$startup" > "$prefix"
bash -n "$prefix"
# The pinned prefix does not restore or load a native model.
stage() { printf '%s\n' "$1" > evidence/qualification-stage.txt; }
stage STARTUP_PREFIX
bash "$prefix"
stage INPUT_ACCESS
grep -Fxq true evidence/input-access.txt
stage DISPLAY_SIZE
grep -Fxq '1024 768' evidence/input-access.txt
# AppKit's exact bundle ID avoids ambiguous process names and AppleEvents
# permissions. Reuse the signed app's existing activation method only once.
frontmost() {
  swift -e 'import AppKit; print(NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "")' | grep -Fxq net.pixiv.vroid.macosx
}
capture() {
  stage "FOCUS_$1"
  if ! frontmost; then
    osascript -e 'tell application id "net.pixiv.vroid.macosx" to activate' || true
    sleep 5
    frontmost || return 1
  fi
  stage "CAPTURE_$1"
  "$gui" screenshot "evidence/$1.png"
  stage "OCR_$1"
  # Qualified startup uses one Vision observation per line. two-gui ocr
  # joins labels with " | ", incompatible with the exact-line guards.
  swift -e 'import Vision; import Foundation; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }' "evidence/$1.png" > "evidence/$1.txt"
  stage "CHECK_$1"
}
label() { grep -Fxq "$2" "evidence/$1.txt"; }
contains() { grep -Fq "$2" "evidence/$1.txt"; }
click() { swift "$RUNNER_TEMP/vroid-click.swift" "evidence/$1.png" "$2" "$3" > "evidence/$1-action.txt"; }
# Home-specific range locator. Vision can report a combined "New Open" row.
# Never click the centre of that combined row; resolve the unique word box.
cat > "$RUNNER_TEMP/vroid-clean-home-click.swift" <<'SWIFT'
import Foundation
import AppKit
import CoreGraphics
import Vision
func reject() -> Never { exit(2) }
guard CommandLine.arguments.count == 3,
      ["New","Open"].contains(CommandLine.arguments[2]),
      NSWorkspace.shared.frontmostApplication?.bundleIdentifier == "net.pixiv.vroid.macosx",
      CGPreflightPostEventAccess() else { reject() }
let target = CommandLine.arguments[2]
let r = VNRecognizeTextRequest()
r.recognitionLevel = .accurate
try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r])
let obs = r.results ?? []
let labels = obs.compactMap { $0.topCandidates(1).first?.string }
guard labels.contains(where: { $0.contains("Sample Models") || $0.contains("Recently Edited") }),
      !labels.contains(where: { $0.contains("Select a base to start with") || $0.contains("Welcome to VRoid Studio") || $0.contains("Save As:") || $0 == "Cancel" }) else { reject() }
var boxes: [CGRect] = []
for o in obs {
    guard let candidate = o.topCandidates(1).first else { continue }
    let text = candidate.string
    let normalized = text.replacingOccurrences(of:"•",with:" ").split(whereSeparator:{$0.isWhitespace}).joined(separator:" ")
    if text.trimmingCharacters(in:.whitespacesAndNewlines) == target {
        boxes.append(o.boundingBox)
    } else if [target, "New Open"].contains(normalized),
              let range = text.range(of:target),
              let box = try candidate.boundingBox(for:range) {
        boxes.append(box.boundingBox)
    }
}
guard boxes.count == 1, let box = boxes.first, !box.isEmpty,
      box.minX >= 0, box.maxX <= 1, box.minY >= 0, box.maxY <= 1 else { reject() }
let d = CGDisplayBounds(CGMainDisplayID())
guard d.width == 1024, d.height == 768,
      let s = CGEventSource(stateID:.combinedSessionState) else { reject() }
let p = CGPoint(x:d.minX+box.midX*d.width,y:d.minY+(1-box.midY)*d.height)
for t in [CGEventType.mouseMoved,.leftMouseDown,.leftMouseUp] {
    guard let e = CGEvent(mouseEventSource:s,mouseType:t,mouseCursorPosition:p,mouseButton:.left) else { reject() }
    e.setIntegerValueField(.mouseEventClickState,value:1)
    e.post(tap:.cgSessionEventTap)
    usleep(250000)
}
SWIFT
home_click() {
  stage "HOME_$2"
  swift "$RUNNER_TEMP/vroid-clean-home-click.swift" "evidence/$1.png" "$2" > "evidence/$1-action.txt"
}

capture clean-home
if contains clean-home 'Welcome to VRoid Studio'; then
  label clean-home Skip
  click clean-home Skip 'Welcome to VRoid Studio'
  sleep 5
  capture clean-home-ready
else
  cp evidence/clean-home.png evidence/clean-home-ready.png
  cp evidence/clean-home.txt evidence/clean-home-ready.txt
fi
stage HOME_READY_ANCHOR
if ! contains clean-home-ready 'Sample Models' && ! contains clean-home-ready 'Recently Edited'; then exit 1; fi
no_legacy_files
if test "${MORWEN_RESUME_STANDARD:-}" = 1; then
  stage RESTORE_CHECKPOINT
  python3 - "$source_file" <<'PY'
import hashlib,json,pathlib,sys
p=pathlib.Path(sys.argv[1])
r=pathlib.Path('restored-standard.bin')
m=json.loads(pathlib.Path('standard-private-receipt.json').read_text())
assert m['source_run']=='46773558308' and m['stage']=='standard'
assert r.is_file() and not r.is_symlink() and not p.exists() and not p.is_symlink()
data=r.read_bytes()
assert hashlib.sha256(data).hexdigest()==m['native_sha256']
for dest in (p,pathlib.Path('evidence/model.vroid')):
    with dest.open('xb') as f: f.write(data)
    assert dest.read_bytes()==data
PY
  home_click clean-home-ready Open
  sleep 4
  capture clean-open-dialog
  contains clean-open-dialog Documents
  contains clean-open-dialog Cancel
  "$gui" click-label evidence/clean-open-dialog.png model.vroid Cancel
  sleep 2
  capture clean-open-selected
  contains clean-open-selected model.vroid
  contains clean-open-selected Cancel
  "$gui" key 36
  sleep 35
  capture clean-reopened-editor
  contains clean-reopened-editor model.vroid
  label clean-reopened-editor 'Face Sets'
  ! contains clean-reopened-editor 'model.vroid*' || exit 1
  ! contains clean-reopened-editor Cancel || exit 1
  cmp "$source_file" evidence/model.vroid
  printf '%s\n' FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED > evidence/clean-start-status.txt
  exit 0
fi
home_click clean-home-ready New
sleep 15
capture clean-base-choice
contains clean-base-choice 'Select a base to start with'
label clean-base-choice Fem
# Fem's offset is in the exact pinned historical vroid-click.swift helper.
click clean-base-choice Fem 'Select a base to start with'
sleep 45
capture clean-new-editor
contains clean-new-editor 'Untitled*'
label clean-new-editor 'Face Sets'
! contains clean-new-editor 'Select a base to start with' || exit 1
no_legacy_files
# Same observed editor hamburger and save dialog as successful run 44733016182.
"$gui" click 0.02734375 0.10026042
sleep 5
capture clean-save-menu
contains clean-save-menu 'Save As'
label clean-save-menu Save
click clean-save-menu Save 'Save As'
sleep 5
capture clean-save-dialog
label clean-save-dialog model
label clean-save-dialog Documents
contains clean-save-dialog 'Save As:'
label clean-save-dialog Save
test ! -e "$source_file"
test ! -L "$source_file"
click clean-save-dialog Save 'Save As:'
sleep 15
test -s "$source_file"
test ! -L "$source_file"
# Snapshot exactly the new GUI output; no overwrite, no inferred native structure.
python3 - "$source_file" <<'PY'
import hashlib,json,pathlib,shutil,sys,zipfile
p=pathlib.Path(sys.argv[1]); out=pathlib.Path('evidence/model.vroid')
with zipfile.ZipFile(p) as z:
    assert z.testzip() is None
    assert len(z.namelist())==len(set(z.namelist()))
    assert 'v1model/data.bin' in z.namelist() and z.getinfo('v1model/data.bin').file_size>0
    members={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
with p.open('rb') as src,out.open('xb') as dst: shutil.copyfileobj(src,dst)
assert out.read_bytes()==p.read_bytes()
pathlib.Path('evidence/new-native.json').write_text(json.dumps({'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'members':members,'status':'FRESH_SAVE_REOPEN_PENDING'},indent=2)+'\n')
PY
capture clean-saved-editor
contains clean-saved-editor 'model.vroid'
! contains clean-saved-editor 'model.vroid*' || exit 1
"$gui" click 0.02734375 0.10026042
sleep 2
capture clean-reopen-menu
contains clean-reopen-menu 'Save As'
label clean-reopen-menu 'Back to model selection'
"$gui" click-label evidence/clean-reopen-menu.png 'Back to model selection' 'Save As'
sleep 6
capture clean-reopen-home
stage HOME_REOPEN_ANCHOR
contains clean-reopen-home 'Recently Edited'
home_click clean-reopen-home Open
sleep 4
capture clean-open-dialog
contains clean-open-dialog Documents
contains clean-open-dialog Cancel
"$gui" click-label evidence/clean-open-dialog.png model.vroid Cancel
sleep 2
capture clean-open-selected
contains clean-open-selected model.vroid
contains clean-open-selected Cancel
"$gui" key 36
sleep 35
capture clean-reopened-editor
contains clean-reopened-editor model.vroid
label clean-reopened-editor 'Face Sets'
! contains clean-reopened-editor 'model.vroid*' || exit 1
! contains clean-reopened-editor Cancel || exit 1
cmp "$source_file" evidence/model.vroid
printf '%s\n' FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED > evidence/clean-start-status.txt
# Do not export, adopt, publish, or claim a character was finished. Existing
# private preservation and independent QA receive evidence after GUI exits.
