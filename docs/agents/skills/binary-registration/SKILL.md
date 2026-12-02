---
name: binary-registration
description: Register binary deliverables (PNG/WebP/JPG, video, audio, GLB, VRM, Blender/VRoid originals, ZIP, >95 MiB files) into any celticmusic-nagoya GitHub repository automatically with SHA-256 verification, receipts, QA, PR and safe auto-merge, without asking the user to upload. Use whenever an agent must hand a binary file to GitHub or to another AI.
---

# Binary registration (binreg) — agent-neutral procedure

Policy: [BINARY_REGISTRATION_AUTOMATION_V1_20261202](../../../policy/BINARY_REGISTRATION_AUTOMATION_V1_20261202.md). Tool: `tools/binary_registry/twoput.py` in `celticmusic-nagoya/the-windbound-oath` (stdlib Python; copy the single file anywhere, or fetch `https://raw.githubusercontent.com/celticmusic-nagoya/the-windbound-oath/main/tools/binary_registry/twoput.py`).

## 1. Decide the destination first

- Public repo → only `approval: approved` (or `studio-wip-authorized` in Production Studio) with `approval_ref` + `rights`. No native originals (`.vroid/.blend/.psd`) without `public_native_approval_ref`.
- Anything unapproved, candidate-private, canon, editable original or uncertain rights → a **private** repo (e.g. `celticmusic-nagoya/the-windbound-oath-handoff`). The tool refuses the public route before uploading.

## 2. Measure what this environment can do

```bash
python3 twoput.py probe --repo OWNER/REPO --write-test   # prints checks + route_order
```
Use the first route in `route_order`. Never report a route as used unless the command returned `REGISTERED`/`ALREADY_REGISTERED`/`INBOX_SUBMITTED`.

## 3. Write a request (`binreg/1`)

```json
{"schema": "binreg/1", "repo": "celticmusic-nagoya/the-windbound-oath",
 "base": "main", "branch": "asset/<task-id>", "agent": "<claude-code|codex|chatgpt|gemini|work>", "task": "<task-id>",
 "message": "<commit subject>", "trailer": "Co-Authored-By: ...",
 "pr": {"open": true, "automerge": false, "title": "<PR title>"},
 "files": [{"src": "out/hero.webp", "dest": "assets/approved/hero.webp",
            "approval": "approved", "approval_ref": "<decision/PR/comment URL>", "rights": "<license/provenance>"}]}
```
`base` = the branch the PR merges into (must be explicit for auto-merge). `release://TAG/NAME` as `dest` stores a >95 MiB file as a draft-release asset plus a committed pointer.

## 4. Run the route

| Environment capability (from probe) | Command |
|---|---|
| shell + git push (`git_push: true`) | `python3 twoput.py push req.json` (auto = git) |
| shell + REST write only (`api_create_blob: true`) | `python3 twoput.py push req.json --transport api` |
| large file, or transfer may be interrupted | `python3 twoput.py inbox-push req.json` (resumable; rerun to resume) |
| **no shell/network but a GitHub file-write connector** (e.g. chat-only AI) | §5 manual-connector inbox |
| nothing above | ask the user to upload, stating which probe checks failed |

Output must show `readback[].ok == true` for every file. The receipt (`.binreg/receipts/...json`) is the handoff record: cite its path and the commit/PR in your report.

## 5. Connector-only agents (AI-to-AI handoff)

1. In any sandbox you have: `python3 twoput.py chunk-out FILE parts/ --b64 --part-size 524288 --dest assets/...` (no sandbox: compute SHA-256 + size of the whole file and each ≤512 KiB part yourself and Base64 each part).
2. With the GitHub connector, on a new branch `binreg/inbox/<id>` (created from the target base), write `.binreg/inbox/<id>/f000/part-00001.b64` …, then `.binreg/inbox/<id>/f000/chunks.json`, and **last** `.binreg/inbox/<id>/request.json` — same as §3 but each file has `"sha256"`, `"size"`, `"chunks": ".binreg/inbox/<id>/f000"` instead of `src`.
   `chunks.json` (as written by `chunk-out`): `{"schema":"binreg/1","kind":"chunked","encoding":"base64","final":{"name":..,"dest":..,"size":..,"sha256":..},"parts":[{"n":1,"file":"part-00001.b64","size":<raw bytes>,"sha256":<raw sha256>}]}`.
3. The `binreg` Action assembles, verifies every part and the final SHA-256, gates, commits to `branch`, opens the PR with the QA report and deletes the inbox branch. On failure its log names missing/bad parts: re-send only those, then re-write `request.json`.

## 6. After registration

- The `binreg` Action on the branch runs QA, opens/updates the PR and posts the report. Auto-merge happens only for `pr.automerge: true` + all files approved + QA PASS + explicit matching `base` + PR containing nothing but registered files/receipts; otherwise the PR waits (`HELD_*`).
- Verify any time: `python3 twoput.py verify --repo R --ref BRANCH --receipt .binreg/receipts/<file>.json`.
- Do not re-upload on retry: identical bytes are deduplicated (`ALREADY_REGISTERED`).

## Other repositories

Each production repo needs only this caller (`.github/workflows/binreg.yml`):
```yaml
name: binreg
on:
  push:
    branches-ignore: [main, master, gh-pages]
    paths: ['.binreg/**']
  pull_request:
    paths: ['.binreg/**']
permissions:
  contents: write
  pull-requests: write
concurrency:
  group: binreg-${{ github.ref }}
  cancel-in-progress: false
jobs:
  binreg:
    uses: celticmusic-nagoya/the-windbound-oath/.github/workflows/binreg-reusable.yml@main
```
