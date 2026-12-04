# Binary registration automation v1 (binreg) — all AI agents, all celticmusic-nagoya production repositories

Decision `BINREG-AUTOMATION-20261202` (director instruction 2026-12-02). Scope: images (PNG/JPG/WebP), video, audio, GLB, VRM, Blender/VRoid originals, ZIP and other binary deliverables in every `celticmusic-nagoya` production repository. Goal: **no manual user upload** unless every safe automatic route below is unavailable.

## 1. Tool and server side

| Piece | Location | Role |
|---|---|---|
| Client CLI (stdlib Python 3.8+) | [`tools/binary_registry/twoput.py`](../../tools/binary_registry/twoput.py) | probe, plan/gate, push (git / api / release), inbox-push (chunked), chunk-out/in, verify, qa |
| Reusable workflow | [`.github/workflows/binreg-reusable.yml`](../../.github/workflows/binreg-reusable.yml) | inbox intake, receipt-branch QA → PR → optional auto-merge, PR QA check |
| TWO caller | [`.github/workflows/binreg.yml`](../../.github/workflows/binreg.yml) | other repos use the 15-line caller in [skill](../agents/skills/binary-registration/SKILL.md#other-repositories) |
| REST proof | [`.github/workflows/binreg-selftest.yml`](../../.github/workflows/binreg-selftest.yml) + `selftest_live.py` | Git Data API, chunked inbox over API, >95 MiB release route; cleans up after itself |
| Agent skill | [`docs/agents/skills/binary-registration/SKILL.md`](../agents/skills/binary-registration/SKILL.md) | agent-neutral operating procedure (also loaded by Claude Code via `.claude/skills`) |
| Capabilities | [`tools/binary_registry/capabilities.json`](../../tools/binary_registry/capabilities.json) | measured per-agent routes; re-measure with `probe --write-test` |

## 2. Route priority (automatic selection)

1. **Authenticated git** (`--transport git`): blobless fetch, `hash-object`, `commit-tree`, non-force push to a work branch. Preferred.
2. **Git Data API** (`--transport api`): `create_blob` (Base64) → `create_tree` → `create_commit` → create/`update_ref` (non-force). Server-returned blob SHA must equal the locally computed git blob SHA.
3. **Chunked inbox** (`inbox-push`, or any agent that can only write small text/Base64 files): parts + `chunks.json` (per-part SHA-256 and final SHA-256) on `binreg/inbox/<id>`; `request.json` last. The Action assembles, verifies, gates and commits. Resume = send only missing/bad parts (`chunk-in` names them).
4. **Release asset** (`dest: release://TAG/NAME`) for files > 95 MiB (GitHub git object limit 100 MiB). Draft release by default; a pointer JSON with SHA-256 is committed. Needs REST write.
5. **Manual upload: last resort only**, after recording which probe checks failed.

`twoput.py probe --repo OWNER/REPO --write-test` measures the current environment and prints `route_order`.

## 3. Mandatory safeguards (unchanged project rules apply on top)

Decision `TWO-PUBLIC-WORKCOPY-20261204`: use qualified free standard GitHub-hosted Actions for actual production; local executable absence is not a blocker. Individually reviewed publication-eligible work copies may enter existing public owner branches; retain exact private masters and restricted material. Require per-copy rights/privacy/embedded-dependency review, existing binreg approval and SHA readback, separate explicit native publication approval where applicable, output exposure checks and existing QA/owner gates. No blanket reclassification, private history migration, visibility change, new cost or permission. See [AGENTS.md](../../AGENTS.md#director-approved-public-work-copies--actions-first-execution-2026-12-04).

- Policy gate runs **before any byte leaves the machine** and again in the Action. Public repositories accept only `approval: approved` or `studio-wip-authorized` (Production Studio standing authorization) with `approval_ref` and `rights`. Unapproved, candidate, private-canon or restricted material goes only to a **private** repository (e.g. `the-windbound-oath-handoff`) or stays local.
- Native/editable originals (`.vroid`, `.blend`, `.psd` …) are blocked in public repositories unless `public_native_approval_ref` records a separate explicit approval.
- Secret patterns, credential file names, unsafe paths and `.github/workflows/` destinations are refused. Tokens are never printed, committed or put in artifacts; Actions use the job token via a job-scoped header only.
- Integrity: SHA-256 + git blob SHA-1 computed before transfer; readback of every committed file (git `cat-file` or REST blob) must match; chunk and final SHA-256 verified on assembly; release assets downloaded back and hashed.
- Dedupe: identical bytes at the same path produce no commit (`ALREADY_REGISTERED`); existing server blobs are not re-uploaded.
- Work branches only (never `main`/`master`/`gh-pages`); non-force pushes; one rebuild retry on a lost race.
- Every registration commits a receipt `.binreg/receipts/<date>-<id>.json` (agent, task, branch, base, dest, size, sha256, git blob, approval, rights). This is the persistent cross-AI handoff record.
- **Auto-merge** only when ALL hold: QA PASS, every new receipt requests `automerge`, every file `approved`, receipt `base` explicitly equals the PR base, and the PR diff contains nothing except receipt-listed files, pointers and receipts. Anything else opens/updates the PR with the QA report and stops (`HELD_*`). Merging to `main` then follows the repository's existing publication (e.g. Pages) — formal asset adoption, canon change, protected originals, new public distribution and added cost still need their separate approvals.
- No added cost: public-repo Actions are free; private-repo runs are short (≤20 min timeout) and only on `.binreg/**` pushes. Release assets have no storage charge. Git LFS is **not** used (LFS storage/bandwidth can be billed).

## 4. QA performed

- Client: gate, size limits, format checks (PNG chunk CRC + IEND, WebP/WAV RIFF length, GLB/VRM header length, ZIP CRC via `testzip`, MP4/MOV `ftyp`, OGG/FLAC/MP3 magic).
- Action (`binreg-qa`): same checks on the PR/branch diff; receipt SHA-256 must match committed bytes; uncovered binaries are reported (WARN; `--strict` makes them FAIL).

## 5. Incident record

2026-12-02: during the first live test an earlier build of `serve` defaulted the PR base to `main` and auto-merged PR #722 (12 additive files: tool, workflows, 7 original fixtures, receipt; no existing file changed; Pages deployed normally). Root cause: auto-merge did not require an explicit base nor a receipt-only diff. Fixed by `automerge_decision` (unit-tested) before any further use.

Independent review (2026-12-02, read-only reviewer agent) found and this version fixes: receipts listing non-binary code could auto-merge (now only receipt-listed `BINARY_EXT` files whose committed SHA-256 was measured equal by QA, plus exact new receipt JSONs/pointers; `gate()` re-run per entry); arbitrary files under `.binreg/` skipped QA (now FAIL); renames skipped QA (`--no-renames --diff-filter=ACMRT`); an existing PR to another base could be merged (PR lookup filtered by base and base re-checked); checker code taken from the branch under test (now always the trusted `main` tool and reusable workflow); inbox chunk paths/symlinks (now contained, part names `part-NNNNN.(bin|b64)` only). The `binreg-selftest` job runs branch code with the job token by design; only repository writers can trigger it.
