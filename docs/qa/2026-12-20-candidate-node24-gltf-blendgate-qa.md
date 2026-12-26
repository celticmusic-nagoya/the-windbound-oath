# Candidate QA record: Node 24 artifact action, GLTFLoader bone names, BlendGate

Date: 2026-12-20 (Asia/Tokyo)
Status: candidate only. No main merge, no external publication, no formal adoption, no added charge.
Scope lane: UI / system / scenario verification feed.

## 1. GitHub Actions Node 24 migration (candidate)

Conclusion: `actions/upload-artifact@v6` and `actions/download-artifact@v7` both exist in the official `actions` organization, so the candidate change is limited to raising only `.github/workflows/two-parallel-lanes.yml` from `upload-artifact@v4` to `upload-artifact@v6`.

Evidence (checked 2026-12-20):

- Official tags: https://github.com/actions/upload-artifact/tags lists `v6` (Verified, `b7c566a`, Dec 13, 2025). A newer `v7` also exists; it is NOT selected in this candidate because the assignment specifies v6 only.
- Official tags: https://github.com/actions/download-artifact/tags lists `v7` (Verified, `37930b1`, Dec 13, 2025). A newer `v8` also exists; no download step is added, because `two-parallel-lanes.yml` has no download-artifact step and the prior main inspection found download-artifact count 0 (upload-artifact@v4 count 19, reported by Louise; not re-counted in this lane).
- Unchanged in this candidate: `retention-days: 1`, artifact name/path, `if-no-files-found: error`, and the 50 MB guard (`test "$bytes" -lt 52428800`). `actions/checkout@v4` is also unchanged (out of scope).
- Artifact handoff check: the real pull-request run for this branch is the evidence. Record run URL, artifact presence/size, and any Node-version or deprecation warnings in the Draft PR comment after the run. Until that comment exists, the run result is NOT_RUN in this document.

## 2. GLTFLoader bone-name QA gate (M3 acceptance criterion)

Conclusion: add this as a pre-connection acceptance gate for M3 real-game integration. It is a QA gate only; it must not change SAVE data or SAVE compatibility.

Acceptance criteria:

1. Before connecting a GLB/GLTF asset to gameplay/animation code, extract the actual bone/joint names (skin joints and named nodes used by animation) and diff them against the canonical expected bone map for that character/rig. Fail closed on any mismatch; do not silently rename at runtime.
2. The diff must explicitly catch punctuation/case variants such as expected `handR` vs actual `hand.R`, and likewise `hand.L` vs `handL`, dots, underscores, spaces, and case differences. Report expected name, actual name, and node path for every mismatch, plus missing, extra, and duplicate-after-normalization names.
3. Also verify left/right are not swapped and that parent hierarchy for gated bones matches the canonical map; a name-only pass with swapped L/R is a FAIL.
4. Fixtures required before M3 connection is accepted: (a) a synthetic asset containing `hand.R` where `handR` is expected must FAIL the gate with the mismatch named; (b) the corrected `handR` asset must PASS; (c) a duplicate-after-normalization case (e.g. both `hand.R` and `handR`) must FAIL. Attach gate output to the M3 acceptance record.
5. SAVE compatibility: the gate reads asset metadata only. It must not rename save keys, change the save schema/version, or require save migration. Existing saves must load unchanged whether or not the gate has run. Any future asset-side rename needs a separate versioned alias decision; it is not authorized by this record.

NOT_RUN: no real GLB/GLTF asset was run through GLTFLoader in this lane, and no gate code was added. This section records the acceptance criterion only.

## 3. BlendGate license and read-only .blend QA procedure

Conclusion: BlendGate may be evaluated as a candidate, no-charge, read-only inspection aid only. It is not formally adopted by this record.

Evidence (checked 2026-12-20):

- Repository: https://github.com/waterdolphinkiller/blendgate (deterministic, local-first 3D asset quality gate; .blend/.fbx/.glb/.gltf/OpenUSD/3DGS).
- License original: https://github.com/waterdolphinkiller/blendgate/blob/main/LICENSE is the Apache License, Version 2.0. Section 2 grants a "perpetual, worldwide, non-exclusive, no-charge, royalty-free" copyright license; Section 3 grants a matching no-charge, royalty-free patent license (with patent-litigation termination). Redistribution conditions in Section 4 (license copy, notices, change marking) apply if it is ever redistributed; internal evaluation use must still keep the LICENSE/NOTICE with any copy.
- README statements (vendor claims, not independently executed here): "Open-source (Apache-2.0), strictly read-only", "100% offline, zero cloud, zero telemetry", SHA-256 before/after validation, `use_scripts=False`, and "Free for commercial and non-commercial use". No paid tier is required for the read-only inspection procedure below; do not purchase, subscribe, or send assets to any cloud service.

QA procedure (candidate):

1. Never run BlendGate (or Blender) against an original .blend. Copy the .blend into an isolated working directory first; the original stays untouched and preferably read-only.
2. Record SHA-256 of both the original and the isolated copy before inspection; they must match.
3. Run read-only inspection only on the isolated copy. Do not use repair/write modes (including any R2 repair workbench flow), do not enable auto-execution of embedded scripts (`use_scripts=False` equivalent), and keep the run offline.
4. After inspection, recompute SHA-256 of the original and the copy; both must be unchanged and equal to the pre-run hash. Any hash change is a FAIL: quarantine the copy and report it; do not overwrite the original.
5. File the inspection report together with the before/after hashes, tool version/commit, command line, and date in the QA record for that asset.

NOT_RUN: BlendGate was not installed or executed, and no real .blend file was inspected in this lane. License text was verified from the official repository only.

## NOT_RUN summary

- Real-run artifact/warning result: NOT_RUN in this document; to be recorded in the Draft PR comment from the actual run.
- GLTFLoader execution on a real asset and gate implementation: NOT_RUN.
- BlendGate installation/execution and real .blend inspection: NOT_RUN.
- Main merge, formal adoption, external publication, added charge: not done and not authorized here.

## Next step

Review the Draft PR run evidence (artifact handoff and warnings). Decide separately whether to proceed beyond candidate, whether newer action majors (upload v7 / download v8) should supersede the specified v6/v7, and when to implement the GLTF bone-name gate fixtures and an isolated-copy BlendGate trial.
