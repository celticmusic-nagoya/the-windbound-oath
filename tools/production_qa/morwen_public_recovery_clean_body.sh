#!/usr/bin/env bash
# Detached first actual body morph on a newly created VRoid document.
# No legacy assets or parameters; no protected write or public native upload.
set -euo pipefail
umask 077
test "$RUNNER_OS" = macOS
test -z "${DEST_TOKEN:-}${GH_TOKEN:-}${GITHUB_TOKEN:-}"
case "$(pwd -P)" in "$RUNNER_TEMP"/morwen-clean-*) ;; *) exit 1;; esac
gui="$RUNNER_TEMP/two-gui"
row="$RUNNER_TEMP/clean-body-row"
doc="$HOME/Documents/model.vroid"
test -s "$doc"
cmp "$doc" evidence/model.vroid
test "$(cat evidence/clean-start-status.txt)" = FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED
cp evidence/model.vroid evidence/standard-before-body.vroid
test ! -e evidence/body-candidate.vroid
stage() { printf '%s\n' "$1" > evidence/body-stage.txt; }
capture() {
  stage "CAPTURE_$1"
  swift -e 'import AppKit; print(NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "")' | grep -Fxq net.pixiv.vroid.macosx
  "$gui" screenshot "evidence/$1.png"
  swift -e 'import Vision; import Foundation; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }' "evidence/$1.png" > "evidence/$1.txt"
}
body_panel() {
  "$gui" vroid-shortcut body
  sleep 2
  "$gui" vroid-shortcut front
  sleep 2
  "$gui" scroll 0.89 0.60 100 0
  sleep 1
  capture "$1"
  grep -Fq 'Body' "evidence/$1.txt"
  grep -Fq 'model.vroid' "evidence/$1.txt"
  ! grep -Fxq Cancel "evidence/$1.txt" || exit 1
}
body_panel body-before
# One bounded numeric sensitivity probe; not a calibrated anatomical correction.
# This is a sensitivity/authoring step, not a verified 6.25-head fit.
# The exact delta is new; no old parameters, body geometry or old measurements.
stage BODY_HEAD_SIZE_LOCATE
hit=""
cp evidence/body-before.png evidence/body-before-0.png
for i in 0 1 2 3 4 5 6 7 8; do
  if hit=$("$row" "evidence/body-before-$i.png" '^Head Size); then break; fi
  if test "$i" = 8; then hit=""; break; fi
  "$gui" scroll 0.89 0.60 -2 0
  sleep 1
  capture "body-before-$((i+1))"
done
test -n "$hit"
read -r before x y <<< "$hit"
stage BODY_HEAD_SIZE_EDIT
target=$(python3 - "$before" <<'PY'
from decimal import Decimal
import sys
x=Decimal(sys.argv[1])
assert x.is_finite() and -1<=x<=1
v=x+Decimal('0.050')
assert v<=1
print(f'{v:.3f}')
PY
)
"$gui" click "$x" "$y"
"$gui" key 0 cmd
"$gui" text "$target"
"$gui" key 36
sleep 2
capture body-head-after
hit=$("$row" evidence/body-head-after.png '^Head Size$')
read -r after _ _ <<< "$hit"
python3 - "$before" "$after" "$target" <<'PY'
import sys, json
a,b,t=map(float,sys.argv[1:])
assert abs(b-t)<=.001 and .049<=b-a<=.051
open('evidence/body-morph.json','w').write(json.dumps(dict(control='Head Size',before=a,after=b,source='new standard VRoid',goal='6.25 anatomical heads; measurement and fit pending',status='FIRST_NATIVE_MORPH_NOT_ADOPTED'),indent=2))
PY
stage BODY_SAVE
"$gui" click 0.02734375 0.10026042
sleep 3
capture body-save-menu
grep -Fq 'Save As' evidence/body-save-menu.txt
grep -Fxq Save evidence/body-save-menu.txt
swift "$RUNNER_TEMP/vroid-click.swift" evidence/body-save-menu.png Save 'Save As' > evidence/body-save-action.txt
sleep 8
capture body-saved
grep -Fq model.vroid evidence/body-saved.txt
! grep -Fq 'model.vroid*' evidence/body-saved.txt || exit 1
python3 - "$doc" <<'PY'
import hashlib,sys,zipfile,pathlib
p=pathlib.Path(sys.argv[1]); a=pathlib.Path('evidence/standard-before-body.vroid')
assert p.is_file() and not p.is_symlink() and p.read_bytes()!=a.read_bytes()
with zipfile.ZipFile(a) as x,zipfile.ZipFile(p) as y:
    assert x.testzip() is None and y.testzip() is None
    assert set(x.namelist())==set(y.namelist())
    assert x.read('v1model/data.bin')!=y.read('v1model/data.bin')
with pathlib.Path('evidence/body-candidate.vroid').open('xb') as o: o.write(p.read_bytes())
PY
stage BODY_REOPEN
"$gui" click 0.02734375 0.10026042
sleep 2
capture body-reopen-menu
grep -Fq 'Save As' evidence/body-reopen-menu.txt
"$gui" click-label evidence/body-reopen-menu.png 'Back to model selection' 'Save As'
sleep 6
capture body-home
grep -Fq 'Recently Edited' evidence/body-home.txt
swift "$RUNNER_TEMP/vroid-clean-home-click.swift" evidence/body-home.png Open
sleep 4
capture body-open
grep -Fq Documents evidence/body-open.txt
grep -Fq Cancel evidence/body-open.txt
"$gui" click-label evidence/body-open.png model.vroid Cancel
sleep 2
capture body-open-selected
grep -Fq model.vroid evidence/body-open-selected.txt
grep -Fq Cancel evidence/body-open-selected.txt
"$gui" key 36
sleep 35
capture body-reopened
grep -Fq model.vroid evidence/body-reopened.txt
! grep -Fq 'model.vroid*' evidence/body-reopened.txt || exit 1
cmp "$doc" evidence/body-candidate.vroid
body_panel body-reopened-panel
hit=""
for i in 0 1 2 3 4 5 6 7 8; do
  if test "$i" = 0; then shot=body-reopened-panel; else shot=body-reopened-panel-$i; fi
  if hit=$("$row" "evidence/$shot.png" '^Head Size$'); then break; fi
  if test "$i" = 8; then hit=""; break; fi
  "$gui" scroll 0.89 0.60 -2 0
  sleep 1
  capture "body-reopened-panel-$((i+1))"
done
test -n "$hit"
read -r reopened _ _ <<< "$hit"
python3 - "$reopened" <<'PY'
import json,sys,pathlib
p=pathlib.Path('evidence/body-morph.json')
d=json.loads(p.read_text()); assert abs(float(sys.argv[1])-d['after'])<=.001
d['reopened']=float(sys.argv[1]); d['status']='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED'
p.write_text(json.dumps(d,indent=2))
PY
# Real four views, retained only in the isolated workspace (no raw public output).
"$gui" vroid-shortcut front
sleep 1
capture body-view-front
for n in 1 2 3; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-left
"$gui" vroid-shortcut front
for n in 1 2 3; do "$gui" vroid-shortcut turn-right; done
sleep 1
capture body-view-right
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-back
cmp "$doc" evidence/body-candidate.vroid
stage BODY_FIRST_MORPH_SAVED_REOPENED
 2> evidence/body-row-reason.txt); then break; fi
  if test "$i" = 8; then hit=""; break; fi
  "$gui" scroll 0.89 0.60 -2 0
  sleep 1
  capture "body-before-$((i+1))"
done
test -n "$hit"
read -r before x y <<< "$hit"
stage BODY_HEAD_SIZE_EDIT
target_x=$(python3 - "$x" <<'PY'
import sys
x=float(sys.argv[1]); assert .72<=x<=.981
# Small positive movement, well within the track; no out-of-range numerical input.
assert x+.025<=.972
print(x+.025)
PY
)
"$gui" slider "$x" "$y" "$target_x" "$y" 0.5
sleep 2
capture body-head-after
hit=$("$row" evidence/body-head-after.png '^Head Size$')
read -r after _ _ <<< "$hit"
python3 - "$before" "$after" <<'PY'
import sys, json
a,b=map(float,sys.argv[1:])
assert b>a and b-a<=0.75
open('evidence/body-morph.json','w').write(json.dumps(dict(control='Head Size',before=a,after=b,source='new standard VRoid',goal='6.25 anatomical heads; measurement and fit pending',status='FIRST_NATIVE_MORPH_NOT_ADOPTED'),indent=2))
PY
stage BODY_SAVE
"$gui" click 0.02734375 0.10026042
sleep 3
capture body-save-menu
grep -Fq 'Save As' evidence/body-save-menu.txt
grep -Fxq Save evidence/body-save-menu.txt
swift "$RUNNER_TEMP/vroid-click.swift" evidence/body-save-menu.png Save 'Save As' > evidence/body-save-action.txt
sleep 8
capture body-saved
grep -Fq model.vroid evidence/body-saved.txt
! grep -Fq 'model.vroid*' evidence/body-saved.txt || exit 1
python3 - "$doc" <<'PY'
import hashlib,sys,zipfile,pathlib
p=pathlib.Path(sys.argv[1]); a=pathlib.Path('evidence/standard-before-body.vroid')
assert p.is_file() and not p.is_symlink() and p.read_bytes()!=a.read_bytes()
with zipfile.ZipFile(a) as x,zipfile.ZipFile(p) as y:
    assert x.testzip() is None and y.testzip() is None
    assert set(x.namelist())==set(y.namelist())
    assert x.read('v1model/data.bin')!=y.read('v1model/data.bin')
with pathlib.Path('evidence/body-candidate.vroid').open('xb') as o: o.write(p.read_bytes())
PY
stage BODY_REOPEN
"$gui" click 0.02734375 0.10026042
sleep 2
capture body-reopen-menu
grep -Fq 'Save As' evidence/body-reopen-menu.txt
"$gui" click-label evidence/body-reopen-menu.png 'Back to model selection' 'Save As'
sleep 6
capture body-home
grep -Fq 'Recently Edited' evidence/body-home.txt
swift "$RUNNER_TEMP/vroid-clean-home-click.swift" evidence/body-home.png Open
sleep 4
capture body-open
grep -Fq Documents evidence/body-open.txt
grep -Fq Cancel evidence/body-open.txt
"$gui" click-label evidence/body-open.png model.vroid Cancel
sleep 2
capture body-open-selected
grep -Fq model.vroid evidence/body-open-selected.txt
grep -Fq Cancel evidence/body-open-selected.txt
"$gui" key 36
sleep 35
capture body-reopened
grep -Fq model.vroid evidence/body-reopened.txt
! grep -Fq 'model.vroid*' evidence/body-reopened.txt || exit 1
cmp "$doc" evidence/body-candidate.vroid
body_panel body-reopened-panel
hit=""
for i in 0 1 2 3 4 5 6 7 8; do
  if test "$i" = 0; then shot=body-reopened-panel; else shot=body-reopened-panel-$i; fi
  if hit=$("$row" "evidence/$shot.png" '^Head Size$'); then break; fi
  if test "$i" = 8; then hit=""; break; fi
  "$gui" scroll 0.89 0.60 -2 0
  sleep 1
  capture "body-reopened-panel-$((i+1))"
done
test -n "$hit"
read -r reopened _ _ <<< "$hit"
python3 - "$reopened" <<'PY'
import json,sys,pathlib
p=pathlib.Path('evidence/body-morph.json')
d=json.loads(p.read_text()); assert abs(float(sys.argv[1])-d['after'])<=.001
d['reopened']=float(sys.argv[1]); d['status']='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED'
p.write_text(json.dumps(d,indent=2))
PY
# Real four views, retained only in the isolated workspace (no raw public output).
"$gui" vroid-shortcut front
sleep 1
capture body-view-front
for n in 1 2 3; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-left
"$gui" vroid-shortcut front
for n in 1 2 3; do "$gui" vroid-shortcut turn-right; done
sleep 1
capture body-view-right
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-back
cmp "$doc" evidence/body-candidate.vroid
stage BODY_FIRST_MORPH_SAVED_REOPENED
