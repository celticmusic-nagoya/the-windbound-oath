# W168: read-only startup reopen of the W168 new-custom hair work copy, then overlay-free art views.
# Same shortcut/zoom sequence as the W133b W128-art captures. No save, no credentials.
set -euo pipefail
umask 077
test -z "${DEST_TOKEN:-}" && test -z "${GH_TOKEN:-}"
cd "$RUNNER_TEMP/morwen-private-recovery"
collect_crash() {
  local rc=$?
  if [ "$rc" -ne 0 ]; then
    { echo "exit=$rc"; ls -1t "$HOME"/Library/Logs/DiagnosticReports/ 2>/dev/null | head -20; } > evidence/W168-crash-index.txt 2>&1 || true
    f=$(ls -1t "$HOME"/Library/Logs/DiagnosticReports/VRoid* 2>/dev/null | head -1 || true)
    if [ -n "$f" ]; then head -c 400000 "$f" > evidence/W168-crash-report.txt || true; fi
    tail -c 400000 "$RUNNER_TEMP/vroid-player.log" > evidence/W168-player-log.txt 2>/dev/null || true
  fi
}
trap collect_crash EXIT
bash "$GITHUB_WORKSPACE/tools/production_qa/morwen_public_recovery_startup.sh"
gui="$RUNNER_TEMP/two-gui"
capture_state() {
  "$gui" screenshot "evidence/$1.png" && "$gui" ocr "evidence/$1.png" > "evidence/$1.txt"
}
"$gui" vroid-shortcut front
"$gui" zoom 0.50 0.40 12 0
sleep 2
"$gui" move 0.70 0.10
capture_state W168-art-front
"$gui" vroid-shortcut front-right
sleep 2
capture_state W168-art-oblique
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W168-art-profile
"$gui" vroid-shortcut top
sleep 2
capture_state W168-art-top
"$gui" vroid-shortcut front
# Head close-ups (additional to the W167-identical sequence above): zoom toward the head.
"$gui" zoom 0.486 0.465 14 0
sleep 2
"$gui" move 0.70 0.10
capture_state W168-head-front
"$gui" vroid-shortcut front-right
sleep 2
capture_state W168-head-oblique
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W168-head-profile
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W168-head-back
"$gui" vroid-shortcut front
# Viewing only: the title must not show unsaved changes and the input bytes must be unchanged.
if grep -Fq 'Morwen-resume.vroid*' evidence/W168-head-back.txt; then exit 1; fi
cmp "$RUNNER_TEMP/Morwen-resume.vroid" "$HOME/Documents/Morwen-resume.vroid"
echo W168_VIEWS_CAPTURED_SOURCE_UNCHANGED > evidence/W168-status.txt
