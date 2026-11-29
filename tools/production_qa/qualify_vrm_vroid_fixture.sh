#!/usr/bin/env bash
# Qualification only: disposable fresh stock model, no native inputs or exports.
# Install and initial new-Fem sequence from successful run 44739188274.
set -euo pipefail
umask 077
test "${GITHUB_EVENT_NAME:-}" = pull_request
test "$#" -eq 2
gui_source="$1"
fixture_py="$2"
test "$(git hash-object "$gui_source")" = 025f55ba45c67369f52d99f32be5b7b679b29f7c
test ! -e "$HOME/Documents/model.vroid"
test ! -e "$HOME/Documents/Morwen-resume.vroid"
work=$(mktemp -d "$RUNNER_TEMP/two-vroid-fixture.XXXXXX")
cd "$work"
mkdir evidence
swiftc "$gui_source" -o "$work/two-gui"
set -euo pipefail
curl --fail --location --proto '=https' --max-time 420 --output "$RUNNER_TEMP/vroid.dmg" 'https://download.vroid.com/dist/2cbXSb76Bf/VRoidStudio-v2.16.0-mac.dmg'
shasum -a 256 "$RUNNER_TEMP/vroid.dmg" | tee evidence/dmg-sha256.txt
echo "d3d8900b6397e9ed7cea640c679b07dfff011eb9fc393533e26419f5fcf546f6  $RUNNER_TEMP/vroid.dmg" | shasum -a 256 -c
hdiutil verify "$RUNNER_TEMP/vroid.dmg" > evidence/dmg-verify.txt 2>&1
mkdir -p "$RUNNER_TEMP/vroid-mount"
hdiutil attach -readonly -nobrowse -mountpoint "$RUNNER_TEMP/vroid-mount" "$RUNNER_TEMP/vroid.dmg"
app="$(find "$RUNNER_TEMP/vroid-mount" -maxdepth 2 -name '*.app' -print -quit)"
test -n "$app"
codesign --verify --deep --strict "$app" > evidence/signature-verify.txt 2>&1
codesign -dv --verbose=4 "$app" > evidence/signature-details.txt 2>&1
spctl --assess --type execute -vv "$app" > evidence/gatekeeper.txt 2>&1
ditto "$app" "$RUNNER_TEMP/VRoidStudio.app"
hdiutil detach "$RUNNER_TEMP/vroid-mount"
set -euo pipefail
app="$RUNNER_TEMP/VRoidStudio.app"
/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$app/Contents/Info.plist" > evidence/version.txt
exe="$(/usr/libexec/PlistBuddy -c 'Print CFBundleExecutable' "$app/Contents/Info.plist")"
file "$app/Contents/MacOS/$exe" > evidence/binary.txt
test "$(uname -m)" = arm64
# LaunchServices registers the app with the GUI session.
stat -f '%Su' /dev/console > evidence/console-user.txt
open -a "$app" --args -logFile "$RUNNER_TEMP/vroid-player.log"
sleep 15
osascript -e "tell application id \"net.pixiv.vroid.macosx\" to activate" > evidence/activate.txt 2>&1 || true
sleep 45
screencapture -x evidence/screen-60s.png || true
sleep 30
# Verify the welcome screen text before issuing a bounded input event.
swift -e 'import Cocoa; import CoreGraphics; print(CGPreflightPostEventAccess()); print(CGDisplayPixelsWide(CGMainDisplayID()), CGDisplayPixelsHigh(CGMainDisplayID()))' > evidence/input-access.txt 2>&1
screencapture -x evidence/before-input.png
swift -e 'import Vision; import Foundation; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }' evidence/before-input.png > evidence/welcome-text.txt
if grep -qx true evidence/input-access.txt && grep -qx '1024 768' evidence/input-access.txt && grep -Fxq 'Get Started' evidence/welcome-text.txt; then
  swift -e 'import CoreGraphics; import Foundation; let p = CGPoint(x:512,y:578); let s = CGEventSource(stateID:.combinedSessionState); CGEvent(mouseEventSource:s,mouseType:.mouseMoved,mouseCursorPosition:p,mouseButton:.left)?.post(tap:.cgSessionEventTap); usleep(500000); for t in [CGEventType.leftMouseDown,.leftMouseUp] { if let e = CGEvent(mouseEventSource:s,mouseType:t,mouseCursorPosition:p,mouseButton:.left) { e.setIntegerValueField(.mouseEventClickState,value:1); e.post(tap:.cgSessionEventTap) }; usleep(250000) }'
  sleep 20
  screencapture -x evidence/after-get-started.png
  if cmp -s evidence/before-input.png evidence/after-get-started.png; then
    echo NO_SCREEN_CHANGE > evidence/gui-action.txt
  else
    echo SCREEN_CHANGED_REVIEW_REQUIRED > evidence/gui-action.txt
  fi
else
  echo INPUT_ACCESS_OR_DISPLAY_BLOCKED > evidence/gui-action.txt
fi
# Director explicitly authorized the agreement on 2026-11-20.
if [ -s evidence/after-get-started.png ] && grep -qx true evidence/input-access.txt; then
  swift -e 'import Vision; import Foundation; import CoreGraphics; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); let a = r.results ?? []; let strings = a.compactMap { $0.topCandidates(1).first?.string }; print(strings.joined(separator:" | ")); guard strings.contains(where:{$0.contains("Terms of Use")}), strings.contains(where:{$0.contains("Privacy Policy")}), strings.contains(where:{$0.contains("Guidelines")}), let o = a.first(where:{$0.topCandidates(1).first?.string == "Agree"}) else { print("AGREEMENT_SCREEN_NOT_VERIFIED"); exit(0) }; let p = CGPoint(x:o.boundingBox.midX * CGFloat(CGDisplayPixelsWide(CGMainDisplayID())),y:(1-o.boundingBox.midY)*CGFloat(CGDisplayPixelsHigh(CGMainDisplayID()))); let s = CGEventSource(stateID:.combinedSessionState); CGEvent(mouseEventSource:s,mouseType:.mouseMoved,mouseCursorPosition:p,mouseButton:.left)?.post(tap:.cgSessionEventTap); usleep(500000); for t in [CGEventType.leftMouseDown,.leftMouseUp] { if let e = CGEvent(mouseEventSource:s,mouseType:t,mouseCursorPosition:p,mouseButton:.left) { e.setIntegerValueField(.mouseEventClickState,value:1); e.post(tap:.cgSessionEventTap) }; usleep(250000) }; print("AGREEMENT_CLICK_SENT_REVIEW_REQUIRED")' evidence/after-get-started.png > evidence/agreement-status.txt
  sleep 25
  screencapture -x evidence/after-agreement.png
fi
cat > "$RUNNER_TEMP/vroid-click.swift" <<'SWIFT'
import Vision
import Foundation
import CoreGraphics
let r = VNRecognizeTextRequest()
try VNImageRequestHandler(url: URL(fileURLWithPath: CommandLine.arguments[1])).perform([r])
let a = r.results ?? []
let labels = a.compactMap { $0.topCandidates(1).first?.string }
print(labels.joined(separator:" | "))
guard labels.contains(where:{$0.contains(CommandLine.arguments[3])}), let o = a.first(where:{$0.topCandidates(1).first?.string == CommandLine.arguments[2]}) else { print("SCREEN_NOT_VERIFIED"); exit(2) }
let d = CGDisplayBounds(CGMainDisplayID())
let offset: CGFloat = CommandLine.arguments[2] == "Fem" ? -116 : 0
let p = CGPoint(x:d.minX + o.boundingBox.midX*d.width,y:d.minY+(1-o.boundingBox.midY)*d.height+offset*d.height/768)
let s = CGEventSource(stateID:.combinedSessionState)
CGEvent(mouseEventSource:s,mouseType:.mouseMoved,mouseCursorPosition:p,mouseButton:.left)?.post(tap:.cgSessionEventTap)
usleep(500000)
for t in [CGEventType.leftMouseDown,.leftMouseUp] { if let e = CGEvent(mouseEventSource:s,mouseType:t,mouseCursorPosition:p,mouseButton:.left) { e.setIntegerValueField(.mouseEventClickState,value:1); e.post(tap:.cgSessionEventTap) }; usleep(250000) }
SWIFT
if [ -s evidence/after-agreement.png ] && grep -qx true evidence/input-access.txt; then
  if swift "$RUNNER_TEMP/vroid-click.swift" evidence/after-agreement.png Skip 'Welcome to VRoid Studio' > evidence/skip-status.txt; then
    sleep 5
    screencapture -x evidence/home.png
    if swift "$RUNNER_TEMP/vroid-click.swift" evidence/home.png New 'Sample Models' > evidence/new-status.txt; then
      sleep 15
      screencapture -x evidence/new-model.png
    fi
  fi
fi
if [ -s evidence/new-model.png ] && grep -qx true evidence/input-access.txt; then
  if swift "$RUNNER_TEMP/vroid-click.swift" evidence/new-model.png Fem 'Select a base to start with' > evidence/fem-status.txt; then
    sleep 45
    screencapture -x evidence/fem-editor.png
    swift -e 'import Vision; import Foundation; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }' evidence/fem-editor.png > evidence/fem-editor-text.txt
    if grep -Fq "Select a base to start with" evidence/fem-editor-text.txt; then echo SELECTION_STILL_OPEN > evidence/fem-result.txt; else echo EDITOR_REVIEW_REQUIRED > evidence/fem-result.txt; fi
  fi
fi

test -s evidence/fem-editor-text.txt
grep -Fq 'Untitled*' evidence/fem-editor-text.txt
grep -Fxq 'Face Sets' evidence/fem-editor-text.txt
grep -qx EDITOR_REVIEW_REQUIRED evidence/fem-result.txt
"$RUNNER_TEMP/two-vroid-fixture-venv/bin/python" "$fixture_py" "$work/two-gui" "$work"
# No save, export, artifact upload or private transport.
