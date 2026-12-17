# Harness / context standard R02 — numeric QA supplement candidate

PR #759 and director instruction of 2026-12-17. Documentation/test contract only; no new implementation or runtime PASS claimed. Retain all applicable existing gates and lane tolerances.

| Check | Raw evidence | Automatic verdict |
| --- | --- | --- |
| Grounding | Actual support-foot/contact point per frame, ground transform, signed residual and units | Compare with registered lane tolerance; bbox bottom is not contact. Missing contact or tolerance: NOT_RUN. |
| Entrance visibility | Camera transform, entrance ID mask, visible / reference pixels and occluders | Ratio >= 0.90; zero denominator or missing mask: NOT_RUN. |
| Reachability | Actual collision/nav, spawn/target IDs, permitted paths and blocking reason | All required targets reachable by normal operation; missing route or target contract: NOT_RUN. |
| Coordinate reproducibility | Fixed candidate identity, camera/transform/seed, expected and independently reloaded coordinates | Compare per-axis residual to registered tolerance in same coordinate system; missing expected values/tolerance: NOT_RUN. |
| SAVE compatibility | Actual normal operation, schema/fixtures, staged SAVE/LOAD, restored scene/flags/quest/position/inventory | Compare expected semantics and required fields; no hidden migration or stubs; missing runtime: NOT_RUN. |

Record process ID, source/output identities, environment, method, units, threshold source, raw values, PASS/FAIL/NOT_RUN, and negative control in authorized private receipts. Negative examples must fail the relevant classifier. Self-QA is not independent QA. Never invent thresholds. Independent visual QA handles identity and art; visual FAIL overrides numeric PASS. Correct evidenced defects and rerun affected/regression checks on the new candidate.

Real-game connection first; production-line reuse of qualified building kits, sword layers and clothing parts. Automate private preservation and byte/SHA re-acquisition and receipt readback; no restricted evidence in public files, branches, PRs or logs. Operator verifies GPT-6.2 + High before new chat; Chat route only. No guessed canon. Report conclusion/evidence/NOT_RUN/next; handoff five fields only, private evidence references confined to authorized private records.

## Preserved PR #759 text (original standard)

## Harness / context standard R02 (director-approved 2026-12-17)

Decision `HARNESS-CONTEXT-STANDARD-R02-20261217`. Prevent context rot; stable harness engineering and proactive loops are the baseline. GitHub is the sole normative source; Notion is human-facing organization/sharing. Single writer: next instructions only from the assigned side chat, main chat aggregates/reports, main substitutes only when a lane stalls.

- Before work, inspect canon materials in actual form (formal designs, scenario text, settings, event CG). Do not proceed on text summaries alone. Attach reference materials to production instructions and prioritize them over text; if attachment is impossible, state so and do not let the producer guess. Use existing assets/motions/implementations as the baseline and request diffs only. Candidates that differ from canon are rejected and do not advance.
- md optimization in 3 layers: always-read summary (current state, latest process ID, next process, NOT_RUN only), lane detail (one-line decision ledger), history (evidence, locator, bytes, SHA-256, retrieval match; do not paste into always-read). Instruction target ~800 chars; no pasted history, continue from canon diffs. Handoff is 5 items only: current state, latest process ID, preservation locator/SHA, next process, NOT_RUN.
- Completion = generation + private preservation + locator/bytes/SHA-256 + retrieval match + record readback; otherwise PARTIAL. Reported numbers are "reported values" until retrieval-verified. Report form: conclusion / evidence / NOT_RUN / next process. GitHub writes: 1 round = 1 comment. Visual FAIL takes priority over numeric PASS. Independent QA in a separate chat from production, with negative-example proof.
- Browser operation: if windows proliferate, cool down by own judgment and optimize the environment. Close unneeded/duplicate/human-confirmation-loop-stalled windows, record the restart point, reopen only what is needed. Keep important in-progress tasks. Artifacts are handoff-only, never preservation destinations.
- Loop: on report, do not ask for confirmation; verify deliverable/preservation/SHA and issue the next instruction. Stop only for formal adoption/publication/cost decisions, store-fact decisions, or the same process HOLD/BLOCKED twice consecutively. Locks limited to same-original/same-file concurrent writes, SAVE-compatibility breakage, and formal adoption/integration/publication/cost/permission decisions.

## Preserved prior always-read safeguards

### Always-read summary
- Pin current main, owner branch and relevant evidence to immutable revisions. Read this summary first, then retrieve the same-main-revision index, Registry, Rules and mandatory prework sources; read applicable lane detail and existing gate requirements before work. Reuse verified findings at the same revision.
- Preserve originals and every required generated deliverable in authorized durable storage. Completion requires locator, byte count, SHA-256 and matching independent retrieval; a temporary attachment or library entry alone is insufficient. Keep restricted evidence in restricted destinations.
- Reuse the existing owner PR per related lane; check Registry, ownership and HEAD before writing. Avoid duplicate PRs and overlapping writers. Preserve history and unique evidence; cleanup requires verified successor bytes and applicable deletion approval.
- Lock only the conflicting write scope and duration; prepare and validate outside the lock. Retain single-writer, STOP_ACK, CAS and fencing requirements; no forced reclaim. Continue independent work.
- Keep design, technical, independent QA, canon, rights, SAVE, publication, cost and adoption gates. Report NOT_RUN separately from PASS.

Detail and decision ledger: [scoped policy detail](docs/policy/COMMON_POLICY_CONSOLIDATION_DETAIL.md). Existing technical sections remain applicable by reference; do not read unrelated history routinely.
