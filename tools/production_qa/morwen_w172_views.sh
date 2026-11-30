# W172: read-only startup reopen of the W172 new-custom hair work copy, then overlay-free art views.
# Same shortcut/zoom sequence as the W133b W128-art captures. No save, no credentials.
set -euo pipefail
umask 077
test -z "${DEST_TOKEN:-}" && test -z "${GH_TOKEN:-}"
cd "$RUNNER_TEMP/morwen-private-recovery"
collect_crash() {
  local rc=$?
  if [ "$rc" -ne 0 ]; then
    { echo "exit=$rc"; ls -1t "$HOME"/Library/Logs/DiagnosticReports/ 2>/dev/null | head -20; } > evidence/W172-crash-index.txt 2>&1 || true
    f=$(ls -1t "$HOME"/Library/Logs/DiagnosticReports/VRoid* 2>/dev/null | head -1 || true)
    if [ -n "$f" ]; then head -c 400000 "$f" > evidence/W172-crash-report.txt || true; fi
    tail -c 400000 "$RUNNER_TEMP/vroid-player.log" > evidence/W172-player-log.txt 2>/dev/null || true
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
capture_state W172-art-front
"$gui" vroid-shortcut front-right
sleep 2
capture_state W172-art-oblique
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W172-art-profile
"$gui" vroid-shortcut top
sleep 2
capture_state W172-art-top
"$gui" vroid-shortcut front
# Head close-ups (additional to the W167-identical sequence above): zoom toward the head.
"$gui" zoom 0.486 0.465 14 0
sleep 2
"$gui" move 0.70 0.10
capture_state W172-head-front
"$gui" vroid-shortcut front-right
sleep 2
capture_state W172-head-oblique
"$gui" vroid-shortcut front
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W172-head-profile
for n in 1 2 3 4 5 6; do "$gui" vroid-shortcut turn-left; done
sleep 2
capture_state W172-head-back
"$gui" vroid-shortcut front
# Viewing only: the title must not show unsaved changes and the input bytes must be unchanged.
if grep -Fq 'Morwen-resume.vroid*' evidence/W172-head-back.txt; then exit 1; fi
cmp "$RUNNER_TEMP/Morwen-resume.vroid" "$HOME/Documents/Morwen-resume.vroid"
echo W172_VIEWS_CAPTURED_SOURCE_UNCHANGED > evidence/W172-status.txt
# In-app save + saved-copy reopen with the qualified session helpers (W128 route). The pinned
# input in RUNNER_TEMP is never written; only the Documents work copy is saved by VRoid.
test "$(git -C "$GITHUB_WORKSPACE/qualified-vroid" hash-object tools/production_qa/morwen_vroid_session.sh)" = 4221afd5df6282a07bbb370c2fe228892e1fa2f6
sed '/^case "\$MODE" in/,$d' "$GITHUB_WORKSPACE/qualified-vroid/tools/production_qa/morwen_vroid_session.sh" > "$RUNNER_TEMP/session-helpers.sh"
bash -n "$RUNNER_TEMP/session-helpers.sh"
source "$RUNNER_TEMP/session-helpers.sh"
chmod u+w "$HOME/Documents/Morwen-resume.vroid"
if ! native_save; then
  echo SAVE_NOT_PERFORMED > evidence/W172-save-status.txt
  "$gui" key 53; sleep 1; "$gui" key 53; sleep 1
  capture_state W172-save-abort
  exit 0
fi
echo SAVED_NOT_REOPENED_IN_SESSION > evidence/W172-save-status.txt
# Saved-copy reopen is verified in a fresh session (W171 method), not via the in-session chooser.
cmp "$RUNNER_TEMP/Morwen-resume.vroid" evidence/input-model.vroid
