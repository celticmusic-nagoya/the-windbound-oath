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
nav="$(dirname "${BASH_SOURCE[0]}")/morwen_public_recovery_clean_panel_nav.py"
doc="$HOME/Documents/model.vroid"
test -s "$doc"
cmp "$doc" evidence/model.vroid
test "$(cat evidence/clean-start-status.txt)" = FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED
cp evidence/model.vroid evidence/standard-before-body.vroid
test ! -e evidence/body-candidate.vroid
stage() { printf '%s\n' "$1" > evidence/body-stage.txt; }
frontmost() {
  swift -e 'import AppKit; print(NSWorkspace.shared.frontmostApplication?.bundleIdentifier ?? "")' | grep -Fxq net.pixiv.vroid.macosx
}
ensure_focus() {
  if ! frontmost; then
    osascript -e 'tell application id "net.pixiv.vroid.macosx" to activate' || true
    sleep 5
    frontmost || return 1
  fi
}
capture() {
  stage "CAPTURE_FOCUS_$1"
  ensure_focus
  stage "CAPTURE_SHOT_$1"
  local png="evidence/$1.png" fallback="evidence/$1-fallback.png"
  test ! -e "$png"
  test ! -L "$png"
  if ! "$gui" screenshot "$png" || ! test -s "$png"; then
    # Distinct qualified native screenshot route, once; never reuse stale bytes.
    stage "CAPTURE_FALLBACK_$1"
    test ! -e "$fallback"
    test ! -L "$fallback"
    frontmost
    screencapture -x "$fallback"
    test -s "$fallback"
    mv -f "$fallback" "$png"
  fi
  stage "CAPTURE_POST_FOCUS_$1"
  frontmost
  stage "CAPTURE_OCR_$1"
  swift -e 'import Vision; import Foundation; let r = VNRecognizeTextRequest(); try VNImageRequestHandler(url:URL(fileURLWithPath:CommandLine.arguments[1])).perform([r]); for o in r.results ?? [] { print(o.topCandidates(1).first?.string ?? "") }' "$png" > "evidence/$1.txt"
  test -s "evidence/$1.txt"
}
body_anchor() {
  stage "CAPTURE_CHECK_$1"
  grep -Fq 'Body' "evidence/$1.txt"
  grep -Fq 'model.vroid' "evidence/$1.txt"
  ! grep -Fxq Cancel "evidence/$1.txt" || exit 1
}
locate() {
  local rc=0 reason
  if "$row" "evidence/$1.png" '^Head Size$' 2> evidence/body-row-reason.txt; then
    printf '%s\t0\tROW_OK\n' "$1" >> evidence/body-locator-attempts.tsv
    return 0
  else
    rc=$?
  fi
  reason="$(cat evidence/body-row-reason.txt)"
  case "$reason" in
    ROW_LABEL_ABSENT|ROW_LABEL_AMBIGUOUS|ROW_VALUE_ABSENT|ROW_VALUE_AMBIGUOUS|ROW_VALUE_OUTSIDE_PROBE_RANGE|ROW_ARGS|ROW_AGREEMENT_FAILED|ROW_IMAGE_INVALID|ROW_VISION_ERROR) ;;
    *) reason=ROW_UNEXPECTED_EXIT ;;
  esac
  printf '%s\n' "$reason" > evidence/body-row-reason.txt
  printf '%s\t%s\t%s\n' "$1" "$rc" "$reason" >> evidence/body-locator-attempts.tsv
  return "$rc"
}
# Infer direction from observed neighbors. External 2.14 labels are hints, not geometry.
panel_scroll() {
  local base="$1" index="$2" i shot action ticks
  local files=()
  for ((i=index; i>=0 && i>=index-2; i--)); do
    if test "$i" = 0; then shot="$base"; else shot="$base-$i"; fi
    files+=("evidence/$shot.txt")
  done
  action=$(python3 "$nav" "${files[@]}") || return 1
  printf '%s\n' "$action" > evidence/body-nav-reason.txt
  case "$action" in
    SCROLL_DOWN_2) ticks=-2 ;;
    SCROLL_UP_2) ticks=2 ;;
    SCROLL_DOWN_4) ticks=-4 ;;
    SCROLL_UP_4) ticks=4 ;;
    *) return 1 ;;
  esac
  ensure_focus || return 1
  "$gui" scroll 0.89 0.60 "$ticks" 0 || return 1
  sleep 1
}
body_panel() {
  ensure_focus
  "$gui" vroid-shortcut body
  sleep 2
  "$gui" vroid-shortcut front
  sleep 2
  # Inspect first: do not scroll a usable panel away.
  capture "$1"
  body_anchor "$1"
}
body_panel body-before
# One bounded numeric sensitivity probe; not a calibrated anatomical correction.
hit=""
cp evidence/body-before.png evidence/body-before-0.png
for i in 0 1 2 3 4 5 6 7 8; do
  stage BODY_HEAD_SIZE_LOCATE
  if hit=$(locate "body-before-$i"); then break; fi
  case "$(cat evidence/body-row-reason.txt)" in ROW_IMAGE_INVALID|ROW_VISION_ERROR|ROW_UNEXPECTED_EXIT|ROW_ARGS) exit 1 ;; esac
  if test "$i" = 8; then hit=""; break; fi
  panel_scroll body-before "$i" || exit 1
  capture "body-before-$((i+1))"
  body_anchor "body-before-$((i+1))"
done
test -n "$hit"
read -r before x y <<< "$hit"
stage BODY_HEAD_SIZE_EDIT
target=$(python3 - "$before" "$x" "$y" <<'PY'
from decimal import Decimal
import sys,re
assert re.fullmatch(r'-?\d+\.\d{3}',sys.argv[1])
x=Decimal(sys.argv[1])
assert x.is_finite() and -1<=x<=1
assert .90<float(sys.argv[2])<1 and 0<float(sys.argv[3])<1
v=x+Decimal('0.050')
assert v<=1
print(f'{v:.3f}')
PY
)
# One edit only. If focus changed after locating, discard coordinates rather than click.
frontmost
"$gui" click "$x" "$y"
frontmost
"$gui" key 0 cmd
"$gui" text "$target"
"$gui" key 36
sleep 2
capture body-head-after
body_anchor body-head-after
stage BODY_HEAD_SIZE_READBACK
hit=$(locate body-head-after)
read -r after _ _ <<< "$hit"
python3 - "$before" "$after" "$target" <<'PY'
import sys,json,re
assert all(re.fullmatch(r'-?\d+\.\d{3}',v) for v in sys.argv[1:])
a,b,t=map(float,sys.argv[1:])
assert abs(b-t)<=.001 and .049<=b-a<=.051
open('evidence/body-morph.json','x').write(json.dumps(dict(control='Head Size',before=a,after=b,source='new standard VRoid',goal='6.25 anatomical heads; measurement and fit pending',status='FIRST_NATIVE_MORPH_NOT_ADOPTED'),indent=2))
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
  stage BODY_REOPEN_VALUE
  if hit=$(locate "$shot"); then break; fi
  if test "$i" = 8; then hit=""; break; fi
  panel_scroll body-reopened-panel "$i" || exit 1
  capture "body-reopened-panel-$((i+1))"
  body_anchor "body-reopened-panel-$((i+1))"
done
test -n "$hit"
read -r reopened _ _ <<< "$hit"
python3 - "$reopened" <<'PY'
import json,sys,pathlib,re
assert re.fullmatch(r'-?\d+\.\d{3}',sys.argv[1])
p=pathlib.Path('evidence/body-morph.json')
d=json.loads(p.read_text()); assert abs(float(sys.argv[1])-d['after'])<=.001
d['reopened']=float(sys.argv[1]); d['status']='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED'
p.write_text(json.dumps(d,indent=2))
PY
# Real four views, retained only in the isolated workspace (no raw public output).
"$gui" vroid-shortcut front
sleep 1
capture body-view-front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-left
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-right; done
sleep 1
capture body-view-right
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do "$gui" vroid-shortcut turn-left; done
sleep 1
capture body-view-back
cmp "$doc" evidence/body-candidate.vroid
stage BODY_FIRST_MORPH_SAVED_REOPENED
