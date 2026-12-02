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
  # Journal only captures that passed post-focus and OCR. Never include raw logs.
  python3 - "$1" <<'PY'
import hashlib,json,pathlib,re,sys
n=sys.argv[1]
assert re.fullmatch(r'(body|camera)-[a-z0-9-]+',n)
ev=pathlib.Path('evidence')
def digest(p):
    assert p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=8*1024*1024
    return hashlib.sha256(p.read_bytes()).hexdigest()
record=dict(shot=n,png=digest(ev/(n+'.png')),ocr=digest(ev/(n+'.txt')))
with (ev/'verified-captures.jsonl').open('a',encoding='utf-8') as f:
    f.write(json.dumps(record,sort_keys=True)+'\n')
PY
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
  # Vision on hosted Apple Silicon may emit this exact driver diagnostic.
  # Only exit 2 with a single allowlisted reason after removing that line is recoverable.
  reason="$(sed '/^IOServiceMatchingfailed for: AppleM2ScalerParavirtDriver$/d' evidence/body-row-reason.txt)"
  if test "$rc" != 2; then reason=ROW_UNEXPECTED_EXIT; fi
  case "$reason" in
    ROW_LABEL_ABSENT|ROW_LABEL_AMBIGUOUS|ROW_VALUE_ABSENT|ROW_VALUE_AMBIGUOUS|ROW_VALUE_OUTSIDE_PROBE_RANGE|ROW_ARGS|ROW_AGREEMENT_FAILED|ROW_IMAGE_INVALID|ROW_VISION_ERROR) ;;
    *) reason=ROW_UNEXPECTED_EXIT ;;
  esac
  printf '%s\n' "$reason" > evidence/body-row-reason.txt
  printf '%s\t%s\t%s\n' "$1" "$rc" "$reason" >> evidence/body-locator-attempts.tsv
  return "$rc"
}
# Infer direction from observed neighbors. External 2.14 labels are hints, not geometry.
# A reversible GUI command can fail without making the document unsafe.
# The next step is a fresh capture, not an unconditional retry or mutation.
nav_command() {
  local rc=0
  "$@" > /dev/null || rc=$?
  printf '%s\t%s\t%s\n' "$current" "$action" "$rc" >> evidence/body-nav-actions.tsv
  return "$rc"
}
panel_scroll() {
  local base="$1" index="$2" i shot action ticks current prior motion
  local files=()
  for ((i=index; i>=0 && i>=index-2; i--)); do
    if test "$i" = 0; then shot="$base"; else shot="$base-$i"; fi
    files+=("evidence/$shot.txt")
  done
  action=$(python3 "$nav" "${files[@]}") || return 1
  if test "$index" = 0; then current="$base"; else current="$base-$index"; fi
  if ! python3 "$nav" --editor-safe "evidence/$current.txt"; then
    printf '%s\n' HOLD_UNSAFE_SCREEN > evidence/body-nav-reason.txt
    return 1
  fi
  # Same labels alone cannot prove that scrolling failed. Compare actual boxes
  # before escalating, without allowing a coordinate hint to authorize edits.
  case "$action" in
    SCROLL_DOWN_4|SCROLL_UP_4|HOLD_SCROLL_NO_PROGRESS)
      if test "$index" -gt 0; then
        if test "$index" = 1; then prior="$base"; else prior="$base-$((index-1))"; fi
        if ! motion=$(python3 "$(dirname "$nav")/morwen_public_recovery_clean_panel_motion.py" "$row" "evidence/$prior.png" "evidence/$current.png" 2>/dev/null); then
          motion=PANEL_OBSERVATION_INVALID
        fi
        case "$motion" in
          PANEL_ANCHORS_STATIONARY|PANEL_ANCHORS_MOVED_UP|PANEL_ANCHORS_MOVED_DOWN|PANEL_INSUFFICIENT_ANCHORS|PANEL_INCONSISTENT_MOTION|PANEL_MOTION_UNCERTAIN|PANEL_OBSERVATION_INVALID) ;;
          *) motion=PANEL_OBSERVATION_INVALID ;;
        esac
        printf '%s\t%s\n' "$current" "$motion" >> evidence/body-panel-motion.tsv
        action=$(python3 "$nav" --motion "$action" "evidence/$current.txt" "$motion") || return 1
      fi ;;
  esac
  case "$action" in
    HOLD_*) action=$(python3 "$nav" --recover "$action" "evidence/$current.txt" ${recovery_history[@]+"${recovery_history[@]}"} ) || return 1 ;;
  esac
  printf '%s\n' "$action" > evidence/body-nav-reason.txt
  case "$action" in
    ADAPT_*)
      recovery_history+=("$action")
      ensure_focus || return 1
      case "$action" in
        ADAPT_HOVER_DOWN|ADAPT_HOVER_UP)
          # Alternate point inside the observed 1024x768 Parameters list,
          # clear of numeric fields. No click or unqualified drag.
          if nav_command "$gui" move 0.80 0.74; then
            sleep 2
            frontmost || return 1
            ticks=-4; if test "$action" = ADAPT_HOVER_UP; then ticks=4; fi
            nav_command "$gui" scroll 0.80 0.74 "$ticks" 0 || true
          fi ;;
        ADAPT_BODY_SHORTCUT) nav_command "$gui" vroid-shortcut body || true ;;
        ADAPT_BODY_MOUSE)
          # Existing exact-label click helper, fresh screenshot, editor anchor.
          nav_command "$gui" click-label "evidence/$current.png" Body model.vroid || true ;;
        ADAPT_PANEL_TOGGLE) nav_command "$gui" vroid-shortcut parameter-panel || true ;;
        ADAPT_REOBSERVE) nav_command true ;;
        ADAPT_CLEAR_HOVER) nav_command "$gui" move 0.50 0.18 || true ;;
        *) return 1 ;;
      esac
      sleep 3
      return 0 ;;
  esac
  case "$action" in
    SCROLL_DOWN_2) ticks=-2 ;;
    SCROLL_UP_2) ticks=2 ;;
    SCROLL_DOWN_4) ticks=-4 ;;
    SCROLL_UP_4) ticks=4 ;;
    *) return 1 ;;
  esac
  ensure_focus || return 1
  # Independent QA located the nested Parameters list below color controls.
  nav_command "$gui" scroll 0.76 0.83 "$ticks" 0 || true
  sleep 2
}
body_panel() {
  recovery_history=()
  stage BODY_PANEL_FOCUS
  ensure_focus
  "$gui" vroid-shortcut body
  sleep 2
  "$gui" vroid-shortcut front
  sleep 2
  # Inspect first: do not scroll a usable panel away.
  capture "$1"
  body_anchor "$1"
}
# Observe after one camera operation; return similarity is not a verified angle.
camera_observe() {
  cmp "$doc" evidence/body-candidate.vroid
  test "$(cat evidence/body-stage.txt)" = BODY_FIRST_MORPH_SAVED_REOPENED
  # Use distinct names, never overwrite the body completion evidence.
  stage() { printf '%s\n' "$1" > evidence/camera-stage.txt; }
  stage CAMERA_START
  test ! -e evidence/camera-observations.tsv
  test ! -L evidence/camera-observations.tsv
  capture camera-before-front
  body_anchor camera-before-front
  frontmost
  "$gui" vroid-shortcut front
  sleep 1
  capture camera-view-0
  body_anchor camera-view-0
  printf '0\tINITIAL_UNVERIFIED\t0\t0\n' > evidence/camera-observations.tsv
  local i=0 prev=0 departed=0 delta origin decision
  local started=$SECONDS
  # Limits are budgets, not pose predictions. No target direction is inferred.
  while (( i < 32 && SECONDS-started < 240 )); do
    i=$((i+1))
    stage CAMERA_MOVE
    frontmost
    "$gui" vroid-shortcut turn-left
    sleep 1
    capture "camera-view-$i"
    body_anchor "camera-view-$i"
    stage CAMERA_COMPARE
    delta=$("$row" --compare-viewport "evidence/camera-view-$prev.png" "evidence/camera-view-$i.png")
    origin=$("$row" --compare-viewport evidence/camera-view-0.png "evidence/camera-view-$i.png")
    decision=$(python3 - "$delta" "$origin" "$departed" <<'PY'
import math,sys
d,o=map(float,sys.argv[1:3]); departed=int(sys.argv[3])
assert all(math.isfinite(x) and 0<=x<=1 for x in (d,o)) and departed in (0,1)
# Provisional central viewport thresholds: movement evidence only.
if d<0.004: print("HOLD_NO_CHANGE")
elif departed and o<0.006: print("RETURN_SIMILAR_UNVERIFIED")
elif o>=0.018: print("CHANGED_DEPARTED")
else: print("CHANGED")
PY
)
    printf '%s\t%s\t%s\t%s\n' "$i" "$decision" "$delta" "$origin" >> evidence/camera-observations.tsv
    case "$decision" in
      HOLD_NO_CHANGE|RETURN_SIMILAR_UNVERIFIED) stage "$decision"; cmp "$doc" evidence/body-candidate.vroid; return 0 ;;
      CHANGED_DEPARTED) departed=1 ;;
      CHANGED) ;;
      *) exit 1 ;;
    esac
    prev=$i
  done
  stage HOLD_OBSERVATION_BUDGET
  cmp "$doc" evidence/body-candidate.vroid
}
if test "${1:-}" = --observe-camera; then
  camera_observe
  exit 0
fi
test "$#" = 0
cmp "$doc" evidence/model.vroid
test "$(cat evidence/clean-start-status.txt)" = FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED
cp evidence/model.vroid evidence/standard-before-body.vroid
test ! -e evidence/body-candidate.vroid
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
# Re-observe immediately before mutation; a stale location is not authority.
capture body-pre-edit
body_anchor body-pre-edit
stage BODY_HEAD_SIZE_EDIT
# A successful row locator is not evidence that the editor has no modal.
# This guard precedes the first click and any parameter mutation.
python3 "$nav" --editor-safe evidence/body-pre-edit.txt
hit=$(locate body-pre-edit)
read -r fresh fx fy <<< "$hit"
python3 - "$before" "$x" "$y" "$fresh" "$fx" "$fy" <<'PY'
import math,sys
v,x,y,w,a,b=sys.argv[1:]
assert v==w
x,y,a,b=map(float,(x,y,a,b))
assert all(math.isfinite(z) for z in (x,y,a,b))
assert .90<a<1 and 0<b<1 and abs(a-x)*1024<=6 and abs(b-y)*768<=6
PY
# Reversible, observed input attempts on the detached document only.
# Keep the working scroll navigation unchanged.
input_trace() { printf '%s\t%s\n' "$1" "$2" >> evidence/body-input-actions.tsv; }
same_row() {
  local observed vx vy
  read -r observed vx vy <<< "$1"
  python3 - "$observed" "$2" "$vx" "$vy" "$fx" "$fy" <<'PY'
import math,sys,re
value,expected,x,y,fx,fy=sys.argv[1:]
assert re.fullmatch(r'-?\d+\.\d{3}',value) and (expected=='ANY' or value==expected)
x,y,fx,fy=map(float,(x,y,fx,fy))
assert all(map(math.isfinite,(x,y,fx,fy))) and .90<x<1 and 0<y<1
assert abs(x-fx)*1024<=6 and abs(y-fy)*768<=6
PY
}
input_observe() {
  local shot="$1"
  capture "$shot"
  body_anchor "$shot"
  stage BODY_HEAD_SIZE_EDIT
  python3 "$nav" --editor-safe "evidence/$shot.txt"
}
# Do not use this function as an if condition: capture failures must stay fatal.
focus_field() {
  local prefix="$1" baseline shot method seen result
  field_focused=0
  frontmost
  "$gui" move "$fx" "$fy"
  sleep 1
  baseline="$prefix-hover"
  input_observe "$baseline"
  seen=$(locate "$baseline")
  same_row "$seen" "$before"
  for method in click double-click; do
    shot="$prefix-focus"
    if test "$method" = double-click; then shot="$prefix-focus-2"; fi
    frontmost
    "$gui" "$method" "$fx" "$fy"
    sleep 0.5
    frontmost
    "$gui" key 0 cmd
    sleep 0.5
    input_observe "$shot"
    result=$("$row" --field-focus "evidence/$baseline.png" "evidence/$shot.png" "$fy")
    case "$result" in FIELD_LOCAL_CHANGE|FIELD_FOCUS_UNCONFIRMED) ;; *) exit 1;; esac
    input_trace "$method" "$result"
    if test "$result" = FIELD_LOCAL_CHANGE; then
      # Visual evidence is provisional; require the same uniquely located row.
      if seen=$(locate "$shot") && same_row "$seen" "$before"; then
        field_focused=1
        return 0
      fi
      # A moved/ambiguous row is not safe to click again using old coordinates.
      return 0
    fi
    seen=$(locate "$shot")
    same_row "$seen" "$before"
  done
}
focus_field body-edit
if test "$field_focused" != 1; then
  input_trace STOP HOLD_FIELD_NOT_FOCUSED
  exit 1
fi
# Send actual virtual keys, never the unqualified multi-character Unicode event.
keycodes=$(python3 - "$target" <<'PY'
import re,sys
s=sys.argv[1]
assert re.fullmatch(r'-?\d+\.\d{3}',s)
codes=dict(zip('0123456789.-',(29,18,19,20,21,23,22,26,28,25,47,27)))
print(' '.join(str(codes[c]) for c in s))
PY
)
for code in $keycodes; do
  frontmost
  "$gui" key "$code"
  sleep 0.15
done
input_observe body-edit-typed
typed=$(locate body-edit-typed)
same_row "$typed" ANY
if same_row "$typed" "$target"; then
  input_trace KEYS TARGET_VISIBLE
else
  input_trace KEYS TARGET_MISMATCH
  # Escape only after a safe observed editor and the same row. Confirm
  # cancellation restored the original value before a distinct paste attempt.
  frontmost
  "$gui" vroid-shortcut cancel
  sleep 1
  input_observe body-edit-cancel
  canceled=$(locate body-edit-cancel)
  same_row "$canceled" "$before"
  input_trace CANCEL ORIGINAL_VISIBLE
  focus_field body-edit-paste
  if test "$field_focused" != 1; then
    input_trace STOP HOLD_FIELD_NOT_FOCUSED
    exit 1
  fi
  printf '%s' "$target" | pbcopy
  frontmost
  "$gui" key 9 cmd
  sleep 0.5
  input_observe body-edit-pasted
  pasted=$(locate body-edit-pasted)
  same_row "$pasted" ANY
  if ! same_row "$pasted" "$target"; then
    input_trace PASTE TARGET_MISMATCH
    exit 1
  fi
  input_trace PASTE TARGET_VISIBLE
fi
frontmost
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
  case "$(cat evidence/body-row-reason.txt)" in ROW_IMAGE_INVALID|ROW_VISION_ERROR|ROW_UNEXPECTED_EXIT|ROW_ARGS) exit 1 ;; esac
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
# Native success is independent of camera observation/angle classification.
cmp "$doc" evidence/body-candidate.vroid
stage BODY_FIRST_MORPH_SAVED_REOPENED
