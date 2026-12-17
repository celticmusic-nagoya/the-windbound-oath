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

## Standing parallel production and resident independent QA

- Skeleton lane owns functional structure, normal controls, collision/navigation, layout and SAVE interfaces. Dedicated art-only lane works in parallel on visuals against the fixed skeleton and registered references, using separate bounded files or disposable candidates. No same-file concurrent writer; keep skeleton acceptance thresholds and controls intact. Art integration must rerun applicable skeleton, gameplay and SAVE regressions. Do not use parallelism to bypass scope freezes or approval boundaries.
- Candidate event: immediately open/dispatch a fresh independent QA chat, after operator verifies GPT-6.2 and High shown, with immutable candidate identity, actual reference material, applicable thresholds, and the bounded QA checklist. Production may continue non-conflicting work while judgment proceeds. The maker may run self-checks for correction but never judge their own candidate for acceptance. Separate producer, independent reviewer, and Hirano formal adoption. Resident QA is a required operating arrangement, not a claim that a service or scheduler is already running.
- Review exact re-acquired bytes, not the maker's claimed values. Inspect canon first; references outrank prose. Numerical automation covers grounding, visibility, reachability and coordinate reproducibility; independent visual judgment covers identity/art and visual FAIL overrides numeric PASS. Real-game connection first; reuse proven production-line methods.
- A failed candidate or missing required evidence is not advanced. Independent QA sends a bounded fix instruction immediately, preserving failed inputs and evidence. If the same cause fails twice, reassess the method under existing causal retry rules. No unauthorized scope expansion or formal adoption.

## Preservation audit gate

PRESERVED requires all four conjunctive conditions on the exact artifact:
1. Authorized durable non-public destination and stable reference.
2. Actual measured byte count (capacity).
3. Full measured SHA-256 before preservation.
4. Actual bytes independently re-acquired from that destination, re-measured and matching both original capacity and full SHA-256.

A provider checksum, reported value, screenshot, successful upload message, or Library-only/temporary attachment is not actual-byte re-acquisition. Library-only = NOT_PRESERVED. A missing/mismatched condition is NOT_PRESERVED and a rejection candidate (use PRESERVATION_INSUFFICIENT); distinguish each unrun check as NOT_RUN. Preserve original/failed evidence, repair the authorized preservation route, then re-acquire and read back the private receipt. Automate this audit where possible. Never disclose restricted evidence identities, byte counts or hashes in public repository content.

## Standard rejection reasons and immediate fix instructions

Use one or more reason codes, exact failed observation and expected condition. Missing evidence remains NOT_RUN at the test level; overall candidate is held/rejected for insufficient required proof rather than awarded PASS.

| Code | Reject / hold trigger | Immediate bounded correction |
| --- | --- | --- |
| PRESERVATION_INSUFFICIENT | Any required preservation condition absent/mismatched; Library-only | Preserve exact original bytes in authorized durable storage; independently re-acquire and compare capacity/full SHA; read back receipt. |
| CANON_DEVIATION | Actual asset contradicts attached canon, or required canon missing | Retrieve and attach actual canon; correct only observed deviation; no guessed design. |
| GROUNDING | Support contact residual exceeds registered tolerance, or contact evidence missing | Correct support-foot anchor/transform; rerun all relevant frames with raw residuals and negative control. |
| VISIBILITY | Entrance visibility below 0.90 or required mask missing | Correct occlusion/camera within approved scope; recapture ID mask and recalculate ratio. |
| REACHABILITY | Required route blocked or normal-operation traversal unproven | Correct evidenced collision/nav defect; rerun all required normal routes. |
| COORDINATE_REPRODUCIBILITY | Reloaded coordinates exceed registered tolerance or expected values unavailable | Restore fixed transforms/state; rerun independent reload and compare per-axis raw residuals. |
| SAVE | State loss, incompatible schema or failed/unproven required roundtrip | Correct affected persistence path without unauthorized migration; rerun staged SAVE/LOAD and regression. |
| IDENTITY_ART | Independent reference comparison finds identity or art defect | Art-only targeted correction using attached references; compare matched views and rerun affected skeleton/runtime regression. |

Use this compact fix template in the authorized owner route (not public evidence):
- REJECT/HOLD: reason code(s); candidate/process identity; exact evidence and observed vs expected; NOT_RUN.
- FIX NOW: bounded affected files/parts and correction; preserve original/failure; actual canon reference attached; unchanged baseline and protected interfaces.
- RE-QA: required raw measurements, applicable thresholds, negative control, independent visual/runtime regression; fresh candidate, preservation audit and receipt readback; independent QA chat immediately on delivery.

Unknown thresholds or missing evidence are not guessed; retrieve the applicable contract or report the exact blocker. Report conclusion/evidence/NOT_RUN/next. Handoff only state/process ID/preservation reference+SHA/next/NOT_RUN. Do not claim background dispatch, actual measurement, or independent QA without execution evidence.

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
