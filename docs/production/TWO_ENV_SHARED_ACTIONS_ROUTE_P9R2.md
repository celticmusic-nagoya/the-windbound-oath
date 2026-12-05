# TWO-ENV-P9-R2 — shared environment Actions route (candidate, not adopted)

Owner PRs: #421 cliff, #364 village, #482 forest. Writer: Claude. Status: CANDIDATE, public mode under qualification, protected mode BLOCKED pending approval.

## Survey of existing routes (reused, not duplicated)

| Existing piece | What it proves | Reused for |
|---|---|---|
| `tools/production_qa/install_blender_530.sh` (blob `2c29cda7…` at main 131672cb; branch copies may be stale) | official-SHA Blender 5.3.0 on ubuntu-24.04 | runtime install, unchanged |
| `two-native-edit-cross-run.yml` | private Git transport from a public runner: `TWO_CHECKPOINT_WRITE_TOKEN`, per-repo credential helper, bytes only in `RUNNER_TEMP`, no public artifact | the pattern the protected mode would reuse (not wired) |
| `morwen-public-native-recovery.yml` / `morwen-request-launch.yml` | Morwen-only reviewed profile (asset ID, source SHA, private destination, release readback) | per-request control fields; not used as a bypass |
| `binreg-reusable.yml` + `.binreg/receipts` | SHA before/after, approval_ref, rights, work-branch-only | receipt fields; outputs registered through binreg when published |
| `lind-cliff-area-first.yml` | exact script hash + 5.3.0 run on #421 | per-script blob pin |

## Single shared route

`.github/workflows/two-env-blender-run.yml` + `tools/env_actions/env_run_gate.py`. One request JSON per push (`tools/env_actions/requests/<id>.json`) controls individually: source repo / commit / path / SHA-256 / visibility, extra pinned inputs (Poly Haven CC0 URLs + SHA), owner PR, asset, writer, script path + git blob at the pushed commit, Blender 5.3.0, private destination, public artifact flag. Approvals are read from `main` only. Concurrency group = asset (single writer per asset).

Decisions: `RUN_PUBLIC` (all inputs public and redistributable) · `RUN_PRIVATE` (private source or destination with an exact main-listed approval) · `BLOCKED_*` (nothing downloaded or uploaded). Gate selftest: 17 positive/negative cases.

## Exact approval still required (not requested implicitly, not bypassed)

Protected mode is intentionally not wired. To enable it the director would need to approve, in one reviewed main change:

1. Reuse of the existing `TWO_CHECKPOINT_WRITE_TOKEN` private Git transport for environment assets (read source from and write outputs to `celticmusic-nagoya/the-windbound-oath-handoff`), limited to the three owner PRs.
2. `docs/policy/ENV_PROTECTED_TRANSFER_APPROVALS.json` entries, each exact: asset, owner PR, source path prefix (e.g. `production/claude-env-20261204-P8/cliff_CJ_B6_S1R1/`), destination branch + prefix (e.g. `claude/env-p9-20261205`, `production/claude-env-20261205-P9R2/`), approval comment URL, status.
3. Confirmation that no protected byte, render or log of a protected input becomes a public artifact (the workflow already forbids `public_artifact` for private inputs).

No new credential, permission, visibility change or paid runner is proposed.
